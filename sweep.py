#!/usr/bin/env python3
"""THE SWEEP — no branch is left unmerged. Deterministic: git's API only, never a model.

Runs on a schedule in the reviewer's own (public, free-minutes) repo, over every repository the owner has (its own
sources, not forks, not archived). For every branch that is not the default branch, not a STANDING branch
(`om-is-the-base`, the one branch kept beside the default) and not the branch the repository's GitHub Pages site is
built from (the live site: deleting it, or merging it with the branch deleted, takes the site down):

  - its tip is already in the default branch, or a MERGED pull request has exactly that tip ⇒ the work is on the
    default branch: the branch is deleted.
  - it has an OPEN pull request ⇒ when the reviewer's last verdict on that exact tip is CLEAN — or UNREVIEWED, the model
    having been down — and the request has no conflict, its repo is handed to the merge queue (merge_queue.py), which
    merges; with a conflict, it is listed STUCK; with no verdict on that tip, a review is dispatched.

Every pull request merged while the reviewer's model was down (labelled `review-owed`) is sent to the reviewer again,
merged, so the AI reads it once it answers; a defect it finds opens a "Fix owed" issue (outage.py close-late).
  - it has no open pull request ⇒ one is opened (title: the branch, body: its commits) and a review dispatched.

What it cannot move is listed in ONE tracking issue on the canonical home (`UNMERGED WORK`), rewritten every run; the
oldest open one is kept and any other closed as its duplicate.
It never force-pushes, never touches a default, standing or Pages source branch, skips a repository whose Pages site
it cannot read, deletes only a branch whose exact tip is on the default branch, and dispatches at most `--max-reviews`
reviews a run (each costs a model run).

  python3 sweep.py --owner sancovp [--repo owner/name ...] [--dry-run] [--max-reviews 20]
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

STANDING = {"om-is-the-base"}
TRACKING_REPO = "sancovp/sanctuary-revolution-alpha"
TRACKING_TITLE = "UNMERGED WORK"
VERDICT_CLEAN = "VERDICT: CLEAN"
VERDICT_BLOCKING = "VERDICT: BLOCKING"
VERDICT_UNREVIEWED = "VERDICT: UNREVIEWED"   # the model was down at this tip: merged on the automatic checks, reviewed after
BLOCKING_MARK = "- BLOCKING"                 # a review's finding line that blocks (DESIGN §11); ci_agent's own copy
OWED_MARK = "- OWED"                         # a review's finding line owed to a project's board, never blocking
NEW_PATTERN_MARK = "- NEW PATTERN:"          # a review's line naming a pattern the library lacks, never blocking
REVIEW_OWED = "review-owed"                  # the label on a pull request merged UNREVIEWED, until its late review lands
REVIEW_SPACING = 180   # seconds between dispatched reviews: the model refuses (429) reviews fired all at once


def gh(args: List[str], input_text: Optional[str] = None) -> str:
    """One `gh` call; its stdout. A failure raises with gh's own message."""
    r = subprocess.run(["gh", *args], input=input_text, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args[:3])}…: {r.stderr.strip() or r.stdout.strip()}")
    return r.stdout


def gh_json(args: List[str]):
    out = gh(args)
    return json.loads(out) if out.strip() else None


def gh_lines(args: List[str]) -> List[dict]:
    """A paged `gh api … --paginate --jq '.[]'`: one JSON object per line, every page."""
    return [json.loads(line) for line in gh(args).splitlines() if line.strip()]


def gh_strings(args: List[str]) -> List[str]:
    """A `gh api … --jq '.[].field'` whose values are strings: `--jq` prints a string RAW (no quotes), one per line,
    so these lines are not JSON and are never parsed as such — reading a sha or a filename through gh_lines crashed."""
    return [line.strip() for line in gh(args).splitlines() if line.strip()]


def verdict_of(body: str) -> Optional[str]:
    """The verdict line a review ends with, or None when it has none. A review that ends CLEAN while a finding line of it
    still says BLOCKING (DESIGN §11) is read BLOCKING: the finding lines and the verdict must agree, and the safe reading
    of two that do not is the one that merges nothing."""
    lines = [l.strip() for l in (body or "").strip().splitlines()]
    for line in reversed(lines):
        if line in (VERDICT_CLEAN, VERDICT_BLOCKING, VERDICT_UNREVIEWED):
            if line == VERDICT_CLEAN and any(l.startswith(BLOCKING_MARK) for l in lines):
                return VERDICT_BLOCKING
            return line
        if line:
            return None
    return None


def last_verdict(reviews: List[dict], head_sha: str) -> Optional[str]:
    """The newest verdict a review gave on exactly this tip; a verdict on an older tip does not count."""
    for rv in sorted(reviews, key=lambda r: r.get("submitted_at") or "", reverse=True):
        if rv.get("commit_id") == head_sha:
            v = verdict_of(rv.get("body") or "")
            if v:
                return v
    return None


@dataclass
class Branch:
    name: str
    sha: str


@dataclass
class Plan:
    """What the sweep decided for one branch."""
    repo: str
    branch: str
    action: str            # delete · merge · review · open · stuck · keep
    why: str
    pr: Optional[int] = None


@dataclass
class Facts:
    """Everything decide() needs about one branch, read beforehand — so decide() is pure."""
    repo: str
    default: str
    branch: Branch
    in_default: bool                       # its tip is an ancestor of the default branch
    merged_pr_tips: List[str] = field(default_factory=list)
    open_pr: Optional[dict] = None         # {number, mergeable, head_sha, draft}
    verdict: Optional[str] = None          # the last verdict on the open PR's tip
    publish_source: Optional[str] = None   # this repo is a PUBLISH TARGET of that subdir of the canonical home
    pages_branch: Optional[str] = None     # the branch this repo's GitHub Pages site is built from


def decide(f: Facts) -> Plan:
    b = f.branch
    if b.name == f.default or b.name in STANDING:
        return Plan(f.repo, b.name, "keep", "the default or a standing branch")
    if f.pages_branch and b.name == f.pages_branch:
        return Plan(f.repo, b.name, "keep", "the branch its GitHub Pages site is built from — the live site, never "
                    "merged or deleted")
    if f.in_default:
        return Plan(f.repo, b.name, "delete", "its tip is already on the default branch")
    if b.sha in f.merged_pr_tips:
        return Plan(f.repo, b.name, "delete", "a merged pull request has exactly this tip")
    if f.publish_source:
        n = f.open_pr["number"] if f.open_pr else None
        return Plan(f.repo, b.name, "stuck", f"a publish target: the next publish overwrites a merge here — port the "
                    f"work into `{f.publish_source}` of the canonical home", n)
    if f.open_pr:
        n = f.open_pr["number"]
        if f.open_pr.get("draft"):
            return Plan(f.repo, b.name, "parked", "a draft: parked or in progress — never reviewed or merged", n)
        if f.open_pr.get("mergeable") == "CONFLICTING":
            return Plan(f.repo, b.name, "stuck", "conflicts with the default branch", n)
        if f.verdict == VERDICT_CLEAN and f.open_pr.get("mergeable") == "MERGEABLE":
            return Plan(f.repo, b.name, "merge", "the reviewer's verdict on this tip is CLEAN — handed to the merge queue", n)
        if f.verdict == VERDICT_UNREVIEWED and f.open_pr.get("mergeable") == "MERGEABLE":
            return Plan(f.repo, b.name, "merge", "the reviewer's model was down at this tip — handed to the merge queue, "
                        "which merges on the automatic checks; it is reviewed after it merges", n)
        if f.verdict == VERDICT_BLOCKING:
            return Plan(f.repo, b.name, "stuck", "the reviewer's verdict is BLOCKING — fix and push", n)
        return Plan(f.repo, b.name, "review", "no verdict yet on this tip", n)
    return Plan(f.repo, b.name, "open", "no pull request")


# ── reading the facts (gh) ──────────────────────────────────────────────────────────────────────

def repos_of(owner: str) -> List[dict]:
    return gh_json(["repo", "list", owner, "--limit", "1000", "--source", "--no-archived",
                    "--json", "nameWithOwner,defaultBranchRef"]) or []


def branches_of(repo: str) -> List[Branch]:
    rows = gh_lines(["api", f"repos/{repo}/branches", "--paginate", "--jq", ".[] | {name, sha: .commit.sha}"])
    return [Branch(r["name"], r["sha"]) for r in rows]


def pages_branch(repo: str) -> Optional[str]:
    """The branch the repository's GitHub Pages site is built from, or None when it has no site. The site itself is
    asked for only when the repository's own metadata says it has one (`has_pages`), so a token that cannot read Pages
    can pause only the repositories that have a site; for those, any failure but a 404 raises — skipped, never swept
    blind."""
    if gh(["api", f"repos/{repo}", "--jq", ".has_pages"]).strip() != "true":
        return None
    try:
        out = gh(["api", f"repos/{repo}/pages", "--jq", ".source.branch // empty"])
    except RuntimeError as e:
        if "HTTP 404" in str(e):
            return None
        raise
    return out.strip() or None


def publish_targets() -> Dict[str, str]:
    """public repo → its source subdir in the canonical home, from the publishing manifest (a merge into a target is
    overwritten by the next publish, so a target's unmerged work belongs in the canonical home instead)."""
    import base64
    try:
        raw = gh(["api", f"repos/{TRACKING_REPO}/contents/scalable-publishing/publish-manifest.json", "--jq", ".content"])
        m = json.loads(base64.b64decode(raw))
    except (RuntimeError, ValueError) as e:
        raise RuntimeError(f"the publishing manifest is unreadable, so publish targets cannot be told apart: {e}")
    units = m if isinstance(m, list) else m.get("units", m)
    return {u["public_repo"]: u["subdir"] for u in units if u.get("public_repo")}


COMPARE = ("query($o:String!,$n:String!,$b:String!,$h:String!){repository(owner:$o,name:$n){"
           "ref(qualifiedName:$b){compare(headRef:$h){aheadBy}}}}")


def ahead_by(repo: str, default: str, branch: str) -> int:
    """How many commits the branch has that the default branch lacks. GraphQL's comparison counts without building
    the diff — REST's compare answers 500 on a large one, which left those branches unread."""
    owner, name = repo.split("/", 1)
    out = gh_json(["api", "graphql", "-f", f"query={COMPARE}", "-f", f"o={owner}", "-f", f"n={name}",
                   "-f", f"b=refs/heads/{default}", "-f", f"h=refs/heads/{branch}"])
    cmp = (((out or {}).get("data") or {}).get("repository") or {}).get("ref") or {}
    if not cmp.get("compare"):
        raise RuntimeError(f"no comparison for {branch} against {default}")
    return int(cmp["compare"]["aheadBy"])


def gather(repo: str, default: str, b: Branch, publish_source: Optional[str] = None,
           pages: Optional[str] = None) -> Facts:
    in_default = ahead_by(repo, default, b.name) == 0
    prs = gh_json(["pr", "list", "--repo", repo, "--head", b.name, "--state", "all", "--limit", "50",
                   "--json", "number,state,headRefOid,mergeable,isDraft"]) or []
    merged_tips = [p["headRefOid"] for p in prs if p["state"] == "MERGED"]
    open_pr = next(({"number": p["number"], "mergeable": p["mergeable"], "head_sha": p["headRefOid"],
                     "draft": p.get("isDraft", False)}
                    for p in prs if p["state"] == "OPEN"), None)
    verdict = None
    if open_pr:
        reviews = gh_lines(["api", f"repos/{repo}/pulls/{open_pr['number']}/reviews", "--paginate", "--jq",
                            ".[] | {commit_id, submitted_at, body}"])
        verdict = last_verdict(reviews, open_pr["head_sha"])
    return Facts(repo, default, b, in_default, merged_tips, open_pr, verdict, publish_source, pages)


# ── acting ──────────────────────────────────────────────────────────────────────────────────────

_last_dispatch = [0.0]


def _space_out(wait: Callable[[float], None], now: Callable[[], float]) -> None:
    """Hold each review dispatch REVIEW_SPACING seconds after the last, so the reviews run one after another."""
    gap = REVIEW_SPACING - (now() - _last_dispatch[0])
    if _last_dispatch[0] and gap > 0:
        wait(gap)
    _last_dispatch[0] = now()


def act(p: Plan, default: str, b: Branch, owner: str, dry: bool, log: Callable[[str], None],
        wait: Callable[[float], None] = None, now: Callable[[], float] = None) -> Plan:
    import time
    wait, now = wait or time.sleep, now or time.time
    if dry or p.action in ("keep", "stuck", "parked"):
        return p
    try:
        if p.action == "delete":
            gh(["api", "-X", "DELETE", f"repos/{p.repo}/git/refs/heads/{b.name}"])
        elif p.action == "merge":
            queue_repo(p.repo, owner)
        elif p.action in ("open", "review"):
            if p.action == "open":
                n = ahead_by(p.repo, default, b.name)
                url = gh(["pr", "create", "--repo", p.repo, "--head", b.name, "--base", default,
                          "--title", b.name, "--body",
                          f"Opened by the sweep: this branch has {n} commit(s) not on `{default}` and had no pull "
                          "request. The reviewer reviews it; a CLEAN verdict on its tip with no conflict merges it."
                          ]).strip()
                p.pr = int(url.rstrip("/").split("/")[-1])
            _space_out(wait, now)
            payload = json.dumps({"event_type": "review-pr", "client_payload": {
                "repo": p.repo, "pr_number": str(p.pr), "base_ref": default, "head_ref": b.name}})
            gh(["api", "-X", "POST", f"repos/{owner}/cicd-reviewer/dispatches", "--input", "-"], payload)
    except RuntimeError as e:
        log(f"  ⚠ {p.repo} {b.name}: {p.action} failed — {e}")
        return Plan(p.repo, p.branch, "stuck", f"{p.action} failed: {e}", p.pr)
    return p


_queued: set = set()


def queue_repo(repo: str, owner: str) -> None:
    """Hand a repo's ready pull requests to its merge queue (merge_queue.py, one run at a time per repo) — once per sweep."""
    if repo in _queued:
        return
    _queued.add(repo)
    gh(["api", "-X", "POST", f"repos/{owner}/cicd-reviewer/dispatches", "--input", "-"],
       json.dumps({"event_type": "merge-queue", "client_payload": {"repo": repo}}))


def owed_reviews(owner: str) -> List[dict]:
    """every pull request merged while the reviewer's model was down whose late review has not landed"""
    rows = gh_json(["search", "prs", "--owner", owner, "--merged", "--label", REVIEW_OWED, "--limit", "100",
                    "--json", "number,repository"]) or []
    return [{"repo": r["repository"]["nameWithOwner"], "number": r["number"]} for r in rows]


def tracking_body(plans: List[Plan]) -> str:
    stuck = sorted((p for p in plans if p.action == "stuck"), key=lambda x: (x.repo, x.branch))
    parked = sorted((p for p in plans if p.action == "parked"), key=lambda x: (x.repo, x.branch))
    owed = sorted((p for p in plans if p.action == "owed"), key=lambda x: (x.repo, x.pr or 0))
    lines = ["Rewritten by the sweep (`automation/cicd-reviewer/sweep.py`) on every run. The design: "
             "`automation/cicd-reviewer/DESIGN.md`.", "",
             "## STUCK — work the CI cannot move; the session working in that repo clears these first", ""]
    if not stuck:
        lines.append("Nothing stuck. ✅")
    else:
        lines += ["| repo | branch | pull request | why |", "|---|---|---|---|"]
        lines += [f"| {p.repo} | `{p.branch}` | {'#' + str(p.pr) if p.pr else '—'} | {p.why} |" for p in stuck]
    lines += ["", "## PARKED — drafts: never reviewed or merged until someone marks them ready", ""]
    if not parked:
        lines.append("Nothing parked.")
    else:
        lines += ["| repo | branch | pull request |", "|---|---|---|"]
        lines += [f"| {p.repo} | `{p.branch}` | {'#' + str(p.pr) if p.pr else '—'} |" for p in parked]
    if owed:
        lines += ["", "## REVIEW OWED — merged while the reviewer's model was down; reviewed once it answers", "",
                  "| repo | pull request | where it stands |", "|---|---|---|"]
        lines += [f"| {p.repo} | #{p.pr} | {p.why} |" for p in owed]
    return "\n".join(lines) + "\n"


def write_tracking(plans: List[Plan], dry: bool, log: Callable[[str], None]) -> None:
    """Rewrites the one open tracking issue, or opens it when none is open. GitHub's listings — search, label and REST
    alike — miss an issue made seconds before, and a run on Actions keeps no state to hold its number, so two sweeps
    close together could each open one; the workflow's concurrency group never runs two at once, so every run keeps the
    OLDEST open one and closes every other as its duplicate, and a duplicate a race opened lasts until the next run."""
    body = tracking_body(plans)
    if dry:
        log("\n--- the tracking issue would read ---\n" + body)
        return
    found = gh_json(["issue", "list", "--repo", TRACKING_REPO, "--state", "open", "--search",
                     f"in:title \"{TRACKING_TITLE}\"", "--json", "number,title"]) or []
    nums = sorted(i["number"] for i in found if i["title"] == TRACKING_TITLE)
    if not nums:
        gh(["issue", "create", "--repo", TRACKING_REPO, "--title", TRACKING_TITLE, "--body", body])
        return
    gh(["issue", "edit", str(nums[0]), "--repo", TRACKING_REPO, "--body", body])
    for n in nums[1:]:
        gh(["issue", "comment", str(n), "--repo", TRACKING_REPO, "--body",
            f"A duplicate of #{nums[0]}, the tracking issue the sweep rewrites every run: two sweeps close together each "
            "opened one, GitHub's listings missing an issue made seconds before."])
        gh(["issue", "close", str(n), "--repo", TRACKING_REPO])
        log(f"closed #{n}, a duplicate of the tracking issue #{nums[0]}")


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--owner", required=True)
    ap.add_argument("--repo", action="append", help="only these repos (owner/name); default: every source repo")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--max-reviews", type=int, default=20)
    a = ap.parse_args(argv)
    log = print

    targets = publish_targets()
    repos = repos_of(a.owner)
    if a.repo:
        repos = [r for r in repos if r["nameWithOwner"] in set(a.repo)]
    plans: List[Plan] = []
    reviews_left = a.max_reviews
    for r in repos:
        repo = r["nameWithOwner"]
        default = (r.get("defaultBranchRef") or {}).get("name")
        if not default:
            continue
        try:
            branches = branches_of(repo)
            pages = pages_branch(repo)
        except RuntimeError as e:
            log(f"⚠ {repo}: branches or Pages site unreadable — {e}")
            continue
        for b in branches:
            if b.name == default or b.name in STANDING or b.name == pages:
                continue
            try:
                p = decide(gather(repo, default, b, targets.get(repo), pages))
            except RuntimeError as e:
                p = Plan(repo, b.name, "keep", f"could not be read this run, tried again next run: {str(e)[:120]}")
            if p.action in ("open", "review"):
                if reviews_left <= 0:
                    p = Plan(repo, b.name, "keep", f"{p.action} deferred to the next run (review budget spent)", p.pr)
                else:
                    reviews_left -= 1
            p = act(p, default, b, a.owner, a.dry_run, log)
            plans.append(p)
            log(f"{p.action:7} {repo} {b.name}{' #' + str(p.pr) if p.pr else ''} — {p.why}")
    try:
        owed = owed_reviews(a.owner)
    except RuntimeError as e:
        owed = []
        log(f"⚠ the merged pull requests owed a review could not be listed — {e}")
    for o in owed:
        default = next(((r.get("defaultBranchRef") or {}).get("name") for r in repos if r["nameWithOwner"] == o["repo"]), "main")
        if reviews_left <= 0:
            plans.append(Plan(o["repo"], f"#{o['number']}", "owed", "its review waits for the next run (review budget spent)", o["number"]))
            continue
        reviews_left -= 1
        p = Plan(o["repo"], f"#{o['number']}", "owed", "its review is sent to the reviewer, merged", o["number"])
        if not a.dry_run:
            try:
                _space_out(time.sleep, time.time)
                gh(["api", "-X", "POST", f"repos/{a.owner}/cicd-reviewer/dispatches", "--input", "-"], json.dumps({
                    "event_type": "review-pr", "client_payload": {"repo": o["repo"], "pr_number": str(o["number"]),
                                                                  "base_ref": default, "head_ref": default}}))
            except RuntimeError as e:
                p.why = f"its review could not be sent — {e}"
        plans.append(p)
        log(f"owed    {o['repo']} #{o['number']} — {p.why}")
    write_tracking(plans, a.dry_run, log)
    counts: Dict[str, int] = {}
    for p in plans:
        counts[p.action] = counts.get(p.action, 0) + 1
    log("\nsummary: " + (", ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "no branches"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
