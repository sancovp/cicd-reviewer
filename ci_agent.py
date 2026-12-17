#!/usr/bin/env python3
"""CICD Reviewer — headless heaven review agent (one-shot, CI).

Runs inside the CI container. Its process cwd MUST be the cicd_aios AIOS directory
(the entrypoint chdir's there) so heaven-framework's resolve_devdirs auto-loads the
AIOS's .claude/rules + .claude/skills into the system prompt. The repo under review is
checked out at /repo (its own git repo); the agent operates on it via bash `-C /repo`.

Pattern mirrors integration/observatory-sdna/container/grug_agent.py (BaseHeavenAgent +
UnifiedChat + History, tools=[BashTool], provider=ANTHROPIC, model=CICD_MODEL — the model the model's check chose,
`DEFAULT_MODEL` when none is named; the run's log names the one it used). MiniMax
is auto-selected by unified_chat.py when model starts with "minimax" (needs MINIMAX_API_KEY).

Env:
  MODE               review | review-merged | pr | harvest | coordinate   (which task to run; review-merged = the late
                     review of a pull request merged while the model was down)
  COORD_INPUT        (coordinate mode) JSON list of the overlapping CLEAN pull requests
  REPO_DIR           checked-out repo path (default /repo)
  GITHUB_REPOSITORY  owner/name
  PR_NUMBER          (review mode) the PR to review
  BASE_REF HEAD_REF  branch refs
  MINIMAX_API_KEY    model credential (required)
  GITHUB_TOKEN       for gh (required for posting)
  HEAVEN_DATA_DIR    heaven state dir (required by heaven; fresh in container)
"""
import asyncio
import logging
import os
import re
import sys

# THE AGENT RUNS IN HEAVEN'S AGENT MODE — one conversation, ITERATIONS rounds of at most ROUND_STEPS tool calls each,
# ending when the agent declares its goal accomplished (heaven's TaskSystemTool). A plain prompt would run ONE round,
# so a large job stopped half-way; `agent goal=…, iterations=N` is heaven's own form for running until done.
ROUND_STEPS = int(os.environ.get("CICD_ROUND_STEPS", "15"))
ITERATIONS = int(os.environ.get("CICD_ITERATIONS", "100"))

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s %(levelname)s cicd_reviewer: %(message)s"
)
log = logging.getLogger("cicd_reviewer")

BASE_SYSTEM_PROMPT = (
    "You are running as the CICD Reviewer in a CI container. Your full identity, rules, "
    "and skills are provided in the <DEVDIR_CONTEXT> and <AVAILABLE_SKILLS> sections that "
    "follow — read them and follow them exactly. Use your BashTool to inspect the repo at "
    "/repo (always with an explicit path, e.g. `git -C /repo ...`) and to post results with "
    "`gh`. When the deliverable is produced, end your final message with DONE."
)


# A REVIEW CONVERGES (DESIGN.md §11): a finding is BLOCKING only when the PR's own change adds it or makes it worse, in
# what the PR is for; every other finding is OWED to the board of the project it belongs to and never blocks. Each is
# one line of the review, so the PR watch and the next review read them without the model.
BLOCKING_MARK = "- BLOCKING"
OWED_MARK = "- OWED"
FIXED_MARK = "- FIXED"   # a finding the last review blocked on, fixed since: never written with the BLOCKING mark
STILL_MARK = "still:"    # a finding the last review blocked on and this tip keeps: the cited line as it reads at this tip
NEW_PATTERN_MARK = "- NEW PATTERN:"   # a pattern the library lacks, never blocking, harvested when the PR merges (§11)
NEW_PATTERN_SHAPE = (f"{NEW_PATTERN_MARK} <where> — <NAME> — <the thing it is for> — <its implementation>")
# the findings an earlier review blocked on, carried into the review of the next tip, are cut to this many characters
PRIOR_FINDINGS_MAX = 6000


def _classify(pr, gh_repo):
    return (
        f"First read what the pull request is for — `gh pr view {pr} --repo {gh_repo} --json title,body` and the board "
        f"of the project it changes (its `.claude/rules/*_states.md`): the version it carries is what it is for. Then "
        f"classify every finding: BLOCKING only when the pull request's own change adds the defect or makes it worse, in "
        f"what the pull request is for; every other finding — a defect that was there before, one in a part the pull "
        f"request only touches in passing, a wording, a note — is OWED and never blocks. Write each finding on one line, "
        f"{BLOCKING_MARK}: <path:line> — <failure>   or   {OWED_MARK} (<the folder of the project it belongs to>): "
        f"<path:line> — <finding>. "
    )


def _review_prompt(repo, gh_repo, pr, base, head, prior=None):
    """The review of one tip. `prior` — the reviewed tip `prior_tip` reads on from — makes it the review of what changed
    since that tip, together with the findings that review blocked on."""
    since = ""
    if prior:
        since = (
            f"This pull request was already reviewed at `{prior['commit_id']}` ({prior['verdict']}). Review ONLY what "
            f"changed since that tip: `git -C {repo} diff {prior['commit_id']} HEAD` — no merge of the default branch "
            f"came in since it, so every line of that diff is the pull request's own. Do not review the rest of the pull "
            f"request again: a defect you see outside what changed is OWED, never BLOCKING. Check every finding that "
            f"review blocked on, reading the file it cites at this tip: fixed ⇒ one line `{FIXED_MARK}: <path:line> — "
            f"<what fixed it>`, its path the one the finding cited; not fixed ⇒ one line `{BLOCKING_MARK}: <path:line> — {STILL_MARK} `<the cited line as it "
            f"reads at this tip>` — <failure>`, its path and line where the defect stands now, and, when the defect moved "
            f"to another file, `was <the path:line it cited>` after the failure. A line copied word for "
            f"word from that review, one whose quoted line the file at this tip holds nowhere within three lines of the "
            f"line cited, or a finding that review blocked on left out, neither FIXED nor written again, makes the "
            f"review no result. The "
            f"findings it blocked on:\n{blocked_findings(prior)}\n"
        )
    return (
        f"MODE=review. Review pull request #{pr} on {gh_repo}: head `{head}` against base "
        f"`{base}`. The repo is checked out at {repo}. Follow the `review-pr-diff` skill. {_classify(pr, gh_repo)}"
        f"{since}Read the diff{' (only what changed since that tip)' if prior else ''}, "
        f"{OUR_PATTERNS}find real correctness/security/contract issues per your review-discipline rule (cite path:line, trace each to an exact symptom, drop vague ones), and post your "
        f"review with `gh pr review {pr} --repo {gh_repo} --comment --body-file <file>`. The review's LAST LINE must be "
        f"exactly `VERDICT: CLEAN` (no BLOCKING finding; OWED findings may sit above it) or `VERDICT: BLOCKING` (at least "
        f"one BLOCKING finding) — the merge queue merges the pull request on CLEAN. "
        f"End with DONE."
    )


# Every review checks the change against the library of our patterns (cicd_aios/.claude/rules/our-patterns.md) before
# anything else; this is the clause both review prompts carry.
OUR_PATTERNS = ("first follow your our-patterns rule: when the change can add or use a pattern, read the DESIGN.md of "
                "each project it touches before anything else; name every pattern the change adds; for each, when we already "
                "have a pattern for that thing and the design states no reason not to use it, the finding is: this is wrong "
                f"and should be using pattern X; when we have none, harvest it as one line, {NEW_PATTERN_SHAPE}; then ")


def _late_review_prompt(gh_repo, pr):
    return (
        f"MODE=review-merged. Pull request #{pr} on {gh_repo} was MERGED while the reviewer's model was down, so nobody "
        f"has reviewed it. Review it now: read its diff with `gh pr diff {pr} --repo {gh_repo}` (the default branch is "
        f"checked out at /repo for context), {OUR_PATTERNS}find real correctness/security/contract issues per the "
        f"`review-pr-diff` "
        f"skill and your review-discipline rule (cite path:line, trace each to an exact symptom, drop vague ones). "
        f"{_classify(pr, gh_repo)}Post "
        f"your review as a comment with `gh pr comment {pr} --repo {gh_repo} --body-file <file>`. Its LAST LINE must be "
        f"exactly `VERDICT: CLEAN` or `VERDICT: BLOCKING` — a BLOCKING verdict opens a fix issue, and every finding line "
        f"is carried into the issue the CI opens. End with DONE."
    )


VERDICT_UNREVIEWED = "VERDICT: UNREVIEWED"


def _verdict(body, lines_allowed=None):
    """A review's verdict, read as `sweep.verdict_of` reads it: a CLEAN one under a standing BLOCKING line is BLOCKING."""
    lines = [l.strip() for l in (body or "").strip().splitlines() if l.strip()]
    if not lines or lines[-1] not in (lines_allowed or VERDICT_LINES):
        return None
    if lines[-1] == "VERDICT: CLEAN" and any(l.startswith(BLOCKING_MARK) for l in lines):
        return "VERDICT: BLOCKING"
    return lines[-1]


def last_reviewed(reviews, head_sha, usable=None):
    """The newest review that gave a verdict on a tip other than this one, as its `commit_id`, `verdict` and `body`; None
    when no earlier tip was reviewed, or when this very tip already carries a verdict, UNREVIEWED included — a tip sent
    for review again is the queue's (its files changed on the default branch, or it overlaps what just merged), which
    reads the whole pull request against the new default branch. `VERDICT: UNREVIEWED` is never a reviewed tip: the
    model did not read it. With `usable`, the newest reviewed tip it accepts (an older one when the newest is not)."""
    if not head_sha:
        return None   # the head could not be read: nothing says which tips are earlier, so the review reads it whole
    best = None
    for rv in reviews or []:
        if rv.get("commit_id") == head_sha and _verdict(rv.get("body"), VERDICT_LINES + (VERDICT_UNREVIEWED,)):
            return None
        verdict = _verdict(rv.get("body"))
        if not verdict or not rv.get("commit_id") or rv.get("commit_id") == head_sha:
            continue
        if usable is not None and not usable(rv["commit_id"]):
            continue
        if best is None or (rv.get("submitted_at") or "") > (best.get("submitted_at") or ""):
            best = dict(rv, verdict=verdict)
    return best


def blocked_findings(prior):
    """What the earlier review blocked on: its BLOCKING lines; a BLOCKING review written before those lines existed gives
    its whole body; a CLEAN one blocked on nothing."""
    if prior.get("verdict") != "VERDICT: BLOCKING":
        return "(none — that review was CLEAN)"
    lines = [l.strip() for l in (prior.get("body") or "").splitlines()]
    marked = [l for l in lines if l.startswith(BLOCKING_MARK)]
    text = "\n".join(marked) if marked else "\n".join(l for l in lines if l and l not in VERDICT_LINES)
    return text[:PRIOR_FINDINGS_MAX]


def _pr_prompt(repo, gh_repo, head):
    # MANUAL ONLY (DESIGN.md §3): nothing triggers MODE=pr. Sessions open their own pull requests and the sweep opens
    # one for a branch left without one; a caller dispatching this checks first that no PR exists (git's API, never
    # the model), so the agent spends its tokens only on summarizing the diff.
    return (
        f"MODE=pr. Branch `{head}` on {gh_repo} has no open PR — this has ALREADY been verified "
        f"against the GitHub API by the caller, so do NOT spend a tool call re-checking it. The "
        f"repo is checked out at {repo}. Follow the `open-pr-for-branch` skill: find the default "
        f"branch, summarize what this branch changes against it from the actual diff, then open "
        f"the PR with `gh pr create --repo {gh_repo} --head {head}` giving it a real title and "
        f"body. Print the PR URL. End with DONE."
    )


def _harvest_prompt(repo, gh_repo):
    return (
        f"MODE=harvest. You are running your scheduled rule-harvest over your own past reviews "
        f"on {gh_repo}. The repo is checked out at {repo}. Follow the `harvest-rules-from-reviews` "
        f"skill EXACTLY: gather your recent posted reviews with gh, read your current rules, and "
        f"look for a RECURRING finding class (>=2 distinct reviews) not already covered. Either "
        f"(a) author ONE new rule-candidate file under "
        f"automation/cicd-reviewer/cicd_aios/.claude/rules/ on a cicd-rules/<slug> branch and "
        f"open a PR for it (the maintainer's merge is the approval gate — never approve or merge "
        f"it yourself), or (b) if nothing recurs or it is already covered, add nothing and say "
        f"so plainly. Your ONLY tool is bash: write the rule file with a quoted heredoc "
        f"(cat > path <<'EOF' ... EOF). Never call WriteBlockReportTool unless you are truly "
        f"blocked — it HALTS the run; it is not a progress note. End with DONE."
    )


def _coordinate_prompt(gh_repo, prs_json):
    return (
        f"MODE=coordinate. You are the MERGE COORDINATOR for {gh_repo}. Each of these open pull requests was reviewed "
        f"CLEAN on its own, and they touch overlapping files, so they cannot all merge without someone judging them "
        f"together: {prs_json}. Follow the `coordinate-merges` skill: read every one's diff with `gh pr diff <n> --repo "
        f"{gh_repo}`, decide the ORDER to merge them in and which (if any) must be HELD because it contradicts another, "
        f"undoes another, or would break combined with another — each hold with a one-sentence reason naming the other "
        f"pull request. Write ONLY the JSON {{\"order\": [numbers], \"hold\": [{{\"pr\": n, \"reason\": \"...\"}}]}} "
        f"to /out/decision.json with a quoted heredoc. You do not merge, push, comment or review. End with DONE."
    )


# The model a run uses when the workflow names none (the coordinator, the harvest); a review is handed the one the
# model's check chose (`outage.choose`). The same name as `outage.MODEL`, which `tests/test_outage.py` holds them to.
DEFAULT_MODEL = "MiniMax-M4"


def build_agent():
    from heaven_base import BaseHeavenAgent, HeavenAgentConfig, UnifiedChat, ProviderEnum
    from heaven_base.memory.history import History
    from heaven_base.tools import BashTool

    config = HeavenAgentConfig(
        name="cicd_reviewer",
        system_prompt=BASE_SYSTEM_PROMPT,
        tools=[BashTool],
        provider=ProviderEnum.ANTHROPIC,
        model=os.environ.get("CICD_MODEL") or DEFAULT_MODEL,
        temperature=0.3,
        max_tokens=8000,
        use_uni_api=False,
        enable_compaction=True,
    )
    # max_tool_calls high enough for a real review loop (git diff, cat context, gh post).
    return BaseHeavenAgent(
        config, UnifiedChat, history=History(messages=[]), adk=False, max_tool_calls=ROUND_STEPS
    )


def extract_text(result):
    if not isinstance(result, dict):
        return str(result)
    if result.get("prepared_message"):
        return result["prepared_message"]
    hist = result.get("history")
    if hist is not None and getattr(hist, "messages", None):
        for msg in reversed(hist.messages):
            if msg.__class__.__name__ == "AIMessage" and getattr(msg, "content", None):
                return msg.content if isinstance(msg.content, str) else str(msg.content)
    return ""


VERDICT_LINES = ("VERDICT: CLEAN", "VERDICT: BLOCKING")


def _agrees(body):
    """A review's verdict line and its finding lines agree: a BLOCKING line stands only under `VERDICT: BLOCKING`."""
    lines = [l.strip() for l in (body or "").strip().splitlines() if l.strip()]
    if not lines or lines[-1] not in VERDICT_LINES:
        return False
    return lines[-1] == "VERDICT: BLOCKING" or not any(l.startswith(BLOCKING_MARK) for l in lines)


_CARRIED = re.compile(r"^- BLOCKING:\s*`?([^`\s:]+):(\d+)(?:-(\d+))?`?\s*—\s*" + re.escape(STILL_MARK) + r"\s*`([^`]+)`")


def carried_unchecked(body, prior, read_lines):
    """Each BLOCKING line of this review that carries a finding of the review it reads on from without checking it at
    this tip: one word for word a BLOCKING line that review blocked on, and one saying its cited line `still` reads a
    quoted text that the file at this tip (`read_lines(path)`, its lines or None) holds nowhere within three lines of
    the line cited; and the findings that review blocked on which this review leaves out: of those the prompt showed
    (`blocked_findings`), as many as this review does not answer, since a finding dropped unchecked is carried as surely
    as one copied. An answer is a FIXED line or a BLOCKING line written again with `still:`, one answer to one finding,
    counted as a maximum matching so the order of the lines never decides it: a `still:` line whose quote is read at this
    tip (`_CARRIED`) answers a finding that names the path it stands at or the one it names after `was` when the defect
    moved to another file; a FIXED line answers a finding that names the path it cites; either answers a finding that
    names no path. Which of two findings in one file a line answers is the reviewer's judgment, read by the next review.
    A review of a first tip, or after a CLEAN one, carries nothing."""
    if not prior or prior.get("verdict") != "VERDICT: BLOCKING":
        return []
    blocked = {l.strip() for l in (prior.get("body") or "").splitlines() if l.strip().startswith(BLOCKING_MARK)}
    out = []
    for line in (l.strip() for l in (body or "").splitlines()):
        if not line.startswith(BLOCKING_MARK):
            continue
        if line in blocked:
            out.append(f"copied unchecked from the last review: {line}")
            continue
        m = _CARRIED.match(line)
        if m:
            lines = read_lines(m.group(1)) or []
            lo, hi = int(m.group(2)), int(m.group(3) or m.group(2))
            if not any(m.group(4).strip() in x for x in lines[max(0, lo - 4):hi + 3]):
                out.append(f"its quoted line is not at this tip: {line}")
    shown = [_cited_files(l) for l in blocked_findings(prior).splitlines() if l.strip().startswith(BLOCKING_MARK)]
    answers = []
    for l in (x.strip() for x in (body or "").splitlines()):
        if l.startswith(FIXED_MARK):
            answers.append((False, _cited_files(l)[:1]))
        elif l.startswith(BLOCKING_MARK) and STILL_MARK in l:
            m = _CARRIED.match(l)
            answers.append((True, [m.group(1)] + _WAS.findall(l) if m else []))
    left = len(shown) - _answered(answers, shown)
    if left:
        out.append(f"{left} of the {len(shown)} findings the last review blocked on left out, neither "
                   f"FIXED nor written again with `{STILL_MARK}`")
    return out


def _can_answer(answer, finding):
    """Whether one answer can answer one shown finding: a `still:` line whose quote is read at this tip answers one that
    names a path it cites, its own or the one after `was`; a FIXED line one that names the path it cites; either one that
    names no path."""
    still, files = answer
    return bool(files) and (not finding or any(f in finding for f in (files if still else files[:1])))


def _answered(answers, shown):
    """How many of the shown findings the answers answer at once, one answer each: a maximum matching between them, so
    the count never depends on the order the review wrote its lines in."""
    owner = [None] * len(shown)

    def take(a, seen):
        for f in range(len(shown)):
            if f not in seen and _can_answer(answers[a], shown[f]):
                seen.add(f)
                if owner[f] is None or take(owner[f], seen):
                    owner[f] = a
                    return True
        return False

    return sum(1 for a in range(len(answers)) if take(a, set()))


_CITED_PATH = re.compile(r"`?([^`\s:—]+):\d+")
_WAS = re.compile(r"\bwas\s+`?([^`\s:—]+):\d+")          # a `still:` line's own word for where its finding stood


def _cited_files(line):
    """Every file a finding line cites as `<path>:<line>`, in order; empty when it cites none."""
    return _CITED_PATH.findall(line.strip())


def verdict_posted(reviews, head_sha, since_iso, unchecked=None):
    """True when a review on exactly this tip, posted since the run began, ends in a verdict line that its finding lines
    agree with, and carries no finding of the last review unchecked (`unchecked(body)`, its lines, `carried_unchecked`).
    The deliverable is checked on GitHub, never inferred from the agent's last words; a review whose lines disagree, or
    that restates a finding without checking it at this tip, is no result, and the run is tried again."""
    for rv in reviews or []:
        if rv.get("commit_id") != head_sha or (rv.get("submitted_at") or "") < since_iso:
            continue
        stale = unchecked(rv.get("body")) if unchecked else []
        for line in stale:
            log.error("the review carries a finding unchecked — %s", line)
        if _agrees(rv.get("body")) and not stale:
            return True
    return False


def _head(gh_repo, pr):
    import subprocess
    return subprocess.run(["gh", "pr", "view", str(pr), "--repo", gh_repo, "--json", "headRefOid", "-q", ".headRefOid"],
                          capture_output=True, text=True).stdout.strip()


def _reviews(gh_repo, pr):
    import json
    import subprocess
    out = subprocess.run(["gh", "api", f"repos/{gh_repo}/pulls/{pr}/reviews", "--paginate", "--jq",
                          ".[] | {commit_id, submitted_at, body}"], capture_output=True, text=True).stdout
    return [json.loads(l) for l in out.splitlines() if l.strip()]


def _read_lines(repo, path):
    """The lines of a file of the checked-out tip, or None where it holds none."""
    try:
        with open(os.path.join(repo, path), encoding="utf-8", errors="replace") as f:
            return f.read().splitlines()
    except OSError:
        return None


def _review_landed(gh_repo, pr, since_iso, prior=None, repo="/repo"):
    return verdict_posted(_reviews(gh_repo, pr), _head(gh_repo, pr), since_iso,
                          lambda body: carried_unchecked(body, prior, lambda path: _read_lines(repo, path)))


def _git(repo, *args):
    import subprocess
    r = subprocess.run(["git", "-C", repo, *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def prior_tip(repo, gh_repo, pr, base, git=None):
    """The last reviewed tip this review reads on from, or None for a whole review. A reviewed tip is read on from only
    when it is an ancestor of the checked-out head AND no merge of the default branch came in since it (both have the
    same merge base with `origin/<base>`): then `git diff <tip> HEAD` is the pull request's own change and nothing
    else, renames and deletions included. Otherwise — no reviewed tip, a rewritten history, the default branch merged
    in, a head or a merge base that cannot be read — the whole pull request is read."""
    git = git or (lambda *a: _git(repo, *a))
    rc, mb_head = git("merge-base", f"origin/{base}", "HEAD")
    if rc != 0 or not mb_head:
        return None

    def usable(sha):
        if git("merge-base", "--is-ancestor", sha, "HEAD")[0] != 0:
            return False
        rc, mb = git("merge-base", f"origin/{base}", sha)
        return rc == 0 and mb == mb_head
    return last_reviewed(_reviews(gh_repo, pr), _head(gh_repo, pr), usable)


def late_verdict_posted(comments, since_iso):
    """True when a comment posted since the run began ends in a verdict line — the late review's deliverable."""
    for c in comments or []:
        if (c.get("created_at") or "") < since_iso:
            continue
        if _agrees(c.get("body")):
            return True
    return False


def _late_review_landed(gh_repo, pr, since_iso):
    import json
    import subprocess
    out = subprocess.run(["gh", "api", f"repos/{gh_repo}/issues/{pr}/comments", "--paginate", "--jq",
                          ".[] | {created_at, body}"], capture_output=True, text=True).stdout
    return late_verdict_posted([json.loads(l) for l in out.splitlines() if l.strip()], since_iso)


def _coordinate_done() -> bool:
    import json
    try:
        with open("/out/decision.json") as f:
            return isinstance(json.load(f), dict)
    except (OSError, ValueError):
        return False


def _pr_opened(gh_repo, head) -> bool:
    import subprocess
    out = subprocess.run(["gh", "pr", "list", "--repo", gh_repo, "--head", head, "--state", "open", "--json", "number",
                          "-q", "length"], capture_output=True, text=True).stdout.strip()
    return out not in ("", "0")


def result_exists(mode, text, gh_repo, started, prior=None, repo="/repo") -> bool:
    """Whether the mode's RESULT is real — checked in the world, never read off the agent's last words (except the
    harvest, whose result may rightly be nothing). A review of a new tip is read against the review it read on from
    (`prior`), at the tip checked out in `repo`."""
    if mode == "review":
        return _review_landed(gh_repo, os.environ.get("PR_NUMBER", ""), started, prior, repo)
    if mode == "review-merged":
        return _late_review_landed(gh_repo, os.environ.get("PR_NUMBER", ""), started)
    if mode == "coordinate":
        return _coordinate_done()
    if mode == "pr":
        return _pr_opened(gh_repo, os.environ.get("HEAD_REF", ""))
    return "done" in (text or "").lower()


def agent_mode(goal: str) -> str:
    """Heaven's agent-mode command: the goal, run for up to ITERATIONS rounds (baseheavenagent._detect_agent_command)."""
    return f"agent goal={goal}, iterations={ITERATIONS}"


def main():
    mode = os.environ.get("MODE", "").strip().lower()
    repo = os.environ.get("REPO_DIR", "/repo")
    gh_repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not os.environ.get("MINIMAX_API_KEY"):
        sys.exit("FATAL: MINIMAX_API_KEY is not set — the review agent has no model credential.")

    prior = None
    if mode == "review":
        pr = os.environ.get("PR_NUMBER", "")
        prior = prior_tip(repo, gh_repo, pr, os.environ.get("BASE_REF", "") or "main")
        log.info("review of %s", f"what changed since {prior['commit_id'][:10]}" if prior else "the whole pull request")
        prompt = _review_prompt(
            repo, gh_repo, pr, os.environ.get("BASE_REF", ""), os.environ.get("HEAD_REF", ""), prior,
        )
    elif mode == "review-merged":
        prompt = _late_review_prompt(gh_repo, os.environ.get("PR_NUMBER", ""))
    elif mode == "pr":
        prompt = _pr_prompt(repo, gh_repo, os.environ.get("HEAD_REF", ""))
    elif mode == "harvest":
        prompt = _harvest_prompt(repo, gh_repo)
    elif mode == "coordinate":
        prompt = _coordinate_prompt(gh_repo, os.environ.get("COORD_INPUT", "[]"))
    else:
        sys.exit(f"FATAL: MODE must be 'review', 'review-merged', 'pr', 'harvest' or 'coordinate', got {mode!r}")

    log.info("mode=%s repo=%s gh_repo=%s model=%s cwd=%s",
             mode, repo, gh_repo, os.environ.get("CICD_MODEL") or DEFAULT_MODEL, os.getcwd())
    from datetime import datetime, timezone
    started = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    agent = build_agent()
    log.info("agent built; agent mode, up to %d rounds of %d steps", ITERATIONS, ROUND_STEPS)
    result = asyncio.run(agent.run(prompt=agent_mode(prompt)))
    text = extract_text(result)
    print("=== CICD Reviewer output ===")
    print(text)
    if not result_exists(mode, text, gh_repo, started, prior, repo):
        # THE RESULT IS CHECKED IN THE WORLD — a verdict on the PR, the decision file, the opened PR — never read off
        # the agent's last words. Missing ⇒ the run failed, and the workflow tries once more.
        log.error("the run ended without its result — incomplete")
        sys.exit(f"FATAL: the {mode} run ended without its result.")
    log.info("run complete")


if __name__ == "__main__":
    main()
