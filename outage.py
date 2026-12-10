#!/usr/bin/env python3
"""WHEN THE REVIEWER'S MODEL IS DOWN — merges never wait on it (DESIGN.md §2 · §4). Deterministic: no model call but
the one-token question that asks whether the model answers.

  python3 outage.py probe                                  prints <state> <code> <model>, state up · down · broken
                                                           (exit 0 · 10 · 1), model the one the review runs on
  python3 outage.py mark-unreviewed <repo> <pr> <code>     the UNREVIEWED verdict on the pull request's tip
  python3 outage.py close-late <repo> <pr> <since>         after a late review: BLOCKING opens a "Fix owed" issue, OWED
                                                           findings alone an "Owed findings" issue, each holding the
                                                           finding lines; the `review-owed` label comes off (exit 1
                                                           when no verdict landed)

DOWN is what the model's own answer says: 429 (the plan spent, or a burst), a 5xx, no answer at all (0), or a key it
refuses (401 · 403) — asked three times a minute apart, so a passing burst is not an outage. Any other answer (a 400 for
a model name it does not know) is BROKEN: the run fails loudly and nothing is marked, since a wrong setting is not an
outage and must not let every pull request through unread — unless the model before it answers up, which shows the key
can review on it: a newest model the key's plan cannot call is not a wrong setting of the reviewer's.

THE MODEL is the newest MiniMax model (`MODEL`, or `CICD_MODEL` when set). When it does not answer up, the one before it
(`FALLBACK`, or `CICD_FALLBACK_MODEL`) is asked once: a key whose plan cannot call the newest model, or a newest model
that is down alone, then reviews on the one before it, said in a warning, instead of every tip passing UNREVIEWED or
every run failing. Only when neither answers is the newest model's own answer the verdict.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from typing import Callable, List, Optional, Tuple

from sweep import BLOCKING_MARK, NEW_PATTERN_MARK, OWED_MARK, REVIEW_OWED, VERDICT_BLOCKING, VERDICT_CLEAN, VERDICT_UNREVIEWED, gh, gh_json, gh_lines, verdict_of

ENDPOINT = "https://api.minimax.io/anthropic/v1/messages"
MODEL, FALLBACK = "MiniMax-M4", "MiniMax-M3"
TRIES, APART = 3, 60


def classify(code: int) -> str:
    if code == 200:
        return "up"
    if code in (0, 401, 403, 408, 429) or 500 <= code < 600:
        return "down"
    return "broken"


def ask(key: str, model: str) -> int:
    """one one-token message; the HTTP status (0 when nothing answered)"""
    body = json.dumps({"model": model, "max_tokens": 1, "messages": [{"role": "user", "content": "ping"}]}).encode()
    req = urllib.request.Request(ENDPOINT, data=body, method="POST", headers={
        "content-type": "application/json", "anthropic-version": "2023-06-01", "x-api-key": key,
        "authorization": f"Bearer {key}"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, TimeoutError, OSError):
        return 0


def probe(key: str, model: str, asker: Callable[[str, str], int] = ask,
          sleep: Callable[[float], None] = time.sleep, tries: int = TRIES, apart: float = APART) -> Tuple[str, int]:
    code = 0
    for i in range(tries):
        code = asker(key, model)
        state = classify(code)
        if state != "down":
            return state, code
        if i < tries - 1:
            sleep(apart)
    return "down", code


def choose(key: str, model: str, fallback: str, asker: Callable[[str, str], int] = ask,
           sleep: Callable[[float], None] = time.sleep) -> Tuple[str, int, str]:
    """the model the review runs on: the newest while it answers; else the one before it, asked once, when it does"""
    state, code = probe(key, model, asker, sleep)
    if state == "up" or not fallback or fallback == model:
        return state, code, model
    fstate, fcode = probe(key, fallback, asker, sleep, tries=1)
    if fstate == "up":
        return "up", fcode, fallback
    return state, code, model


def unreviewed_body(code: int) -> str:
    return (f"The reviewer's model did not answer (HTTP {code}; the newest asked {TRIES} times a minute apart, the one "
            "before it once), so this tip was not "
            "reviewed. The merge queue merges it once its automatic checks pass and labels it `review-owed`; the "
            "reviewer reads it after it merges, and a defect it finds opens a \"Fix owed\" issue "
            f"(automation/cicd-reviewer/DESIGN.md §2).\n\n{VERDICT_UNREVIEWED}")


def mark_unreviewed(repo: str, pr: str, code: int) -> None:
    gh(["pr", "review", str(pr), "--repo", repo, "--comment", "--body", unreviewed_body(code)])


def late_review(comments: List[dict], since: str) -> Tuple[Optional[str], List[str]]:
    """the newest CLEAN or BLOCKING verdict among the comments posted since the late review began, and that comment's
    finding lines (BLOCKING and OWED, DESIGN §11)"""
    for c in sorted(comments, key=lambda c: c.get("created_at") or "", reverse=True):
        if (c.get("created_at") or "") < since:
            break
        v = verdict_of(c.get("body") or "")
        if v in (VERDICT_CLEAN, VERDICT_BLOCKING):
            lines = [l.strip() for l in (c.get("body") or "").splitlines()]
            return v, [l for l in lines if l.startswith((BLOCKING_MARK, OWED_MARK, NEW_PATTERN_MARK))]
    return None, []


def late_verdict(comments: List[dict], since: str) -> Optional[str]:
    """the newest CLEAN or BLOCKING verdict among the comments posted since the late review began"""
    return late_review(comments, since)[0]


def close_late(repo: str, pr: str, since: str, log: Callable[[str], None] = print,
               harvest: Optional[Callable] = None) -> int:
    comments = gh_lines(["api", f"repos/{repo}/issues/{pr}/comments", "--paginate", "--jq", ".[] | {created_at, body}"])
    v, findings = late_review(comments, since)
    if v is None:
        if not label_on(repo, pr):
            log(f"#{pr}: no late verdict, and {REVIEW_OWED} is already off — an earlier late review landed; nothing to do")
            return 0
        log(f"#{pr}: the late review posted no verdict — the label stays and the next sweep sends it again")
        return 1
    # Taking the label off IS the claim. The sweep finds owed reviews by a search, which can still list a pull request
    # after its label came off, so two late reviews of one pull request can overlap; GitHub removes a label once and
    # answers the second removal 404, so only the run that took it acts.
    try:
        gh(["api", "-X", "DELETE", f"repos/{repo}/issues/{pr}/labels/{REVIEW_OWED}"])
    except RuntimeError as e:
        if "HTTP 404" not in str(e):
            raise
        log(f"#{pr}: {REVIEW_OWED} is already off — an earlier late review landed; nothing opened, nothing changed")
        return 0
    new = [l for l in findings if l.startswith(NEW_PATTERN_MARK)]
    findings = [l for l in findings if not l.startswith(NEW_PATTERN_MARK)]
    if new:
        # a pull request merged before its review: the patterns its late review names go into the library as one
        # draft pull request, the same as a reviewed pull request's at its merge (patterns.harvest)
        if harvest is None:
            import patterns
            harvest = patterns.harvest
        try:
            harvest(repo, str(pr), "\n".join(new), log=log)
        except (RuntimeError, ValueError, KeyError) as e:
            log(f"#{pr}: its new patterns could not be harvested into the library — {e}")
    owed = [l for l in findings if l.startswith(OWED_MARK)]
    if v == VERDICT_BLOCKING or owed:
        # A merged pull request has no session to record what its late review found, so every finding line goes into
        # the issue that the session next working in this repository reads: a defect to fix, or findings for boards.
        info = gh_json(["pr", "view", str(pr), "--repo", repo, "--json", "title,url"]) or {}
        lines = "\n".join(findings)
        if v == VERDICT_BLOCKING:
            title = f"Fix owed: #{pr} {info.get('title', '')}".strip()
            body = (f"#{pr} merged while the reviewer's model was down. Its review, run after it merged, found a defect: "
                    f"{info.get('url', '')}. The session working in this repository fixes it on a new branch and hands "
                    f"it off as a ready pull request, and records each OWED finding as a row on the board of the project "
                    f"it names.")
        else:
            title = f"Owed findings: #{pr} {info.get('title', '')}".strip()
            body = (f"#{pr} merged while the reviewer's model was down. Its review, run after it merged, found nothing "
                    f"that blocks, and these findings owed to boards: {info.get('url', '')}. The session working in this "
                    f"repository records each as a row on the board of the project it names, as work on the default "
                    f"branch, then closes this issue.")
        try:
            gh(["issue", "create", "--repo", repo, "--title", title, "--body", body + (f"\n\n{lines}" if lines else "")])
        except RuntimeError:
            gh(["pr", "edit", str(pr), "--repo", repo, "--add-label", REVIEW_OWED])   # the next sweep sends it again
            raise
        log(f"#{pr}: {'BLOCKING after the merge — a Fix owed' if v == VERDICT_BLOCKING else 'OWED findings — an Owed findings'} issue is open")
    log(f"#{pr}: late review {v}; {REVIEW_OWED} removed")
    return 0


def label_on(repo: str, pr: str) -> bool:
    """Whether the pull request still carries `review-owed`, read by number; a reply with no label list counts as on,
    so an unreadable answer never lets an owed review be dropped."""
    info = gh_json(["pr", "view", str(pr), "--repo", repo, "--json", "labels"]) or {}
    labels = info.get("labels")
    return labels is None or REVIEW_OWED in {lb.get("name") for lb in labels}


def main(argv: Optional[List[str]] = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    if a[0] == "probe":
        model = os.environ.get("CICD_MODEL") or MODEL
        state, code, used = choose(os.environ.get("MINIMAX_API_KEY", ""), model,
                                   os.environ.get("CICD_FALLBACK_MODEL") or FALLBACK)
        if used != model:
            print(f"::warning::{model} did not answer up; this run reviews on {used}", file=sys.stderr)
        print(f"{state} {code} {used}")
        return {"up": 0, "down": 10, "broken": 1}[state]
    if a[0] == "mark-unreviewed" and len(a) == 4:
        mark_unreviewed(a[1], a[2], int(a[3]))
        return 0
    if a[0] == "close-late" and len(a) == 4:
        return close_late(a[1], a[2], a[3])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
