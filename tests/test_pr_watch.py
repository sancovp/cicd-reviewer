#!/usr/bin/env python3
"""Tests for pr_watch.py — the watch against a fake GitHub and a fake clock. No network, no sleeping.
Each test is a failure a hand-written watch loop had. Run: python3 tests/test_pr_watch.py"""
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
for name in ("sweep", "pr_watch"):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
import pr_watch as pw  # noqa: E402

CLEAN = "Looks fine.\n\nVERDICT: CLEAN"
BLOCK = "A defect.\n\nVERDICT: BLOCKING"


def pr(state="OPEN", mergeable="MERGEABLE", head="aaaa1111", reviews=(), comments=0, run=None):
    return {"state": state, "mergeable": mergeable, "headRefOid": head,
            "reviews": [{"commit": {"oid": oid}, "body": body, "submittedAt": f"2026-10-11T0{i}:00:00Z"}
                        for i, (oid, body) in enumerate(reviews)],
            "comments": [{"body": "c"}] * comments, "reviewRun": run}


def run(status="completed", conclusion="success", id=42):
    return {"id": id, "status": status, "conclusion": conclusion}


class World:
    """A fake GitHub answering a script of states (the last repeats), and a clock that advances by each sleep."""
    def __init__(self, *answers):
        self.answers, self.i, self.t, self.lines = list(answers), 0, 0.0, []

    def fetch(self):
        a = self.answers[min(self.i, len(self.answers) - 1)]
        self.i += 1
        if isinstance(a, Exception):
            raise a
        return a

    def run(self, **kw):
        return pw.watch(7, self.fetch, sleep=lambda s: setattr(self, "t", self.t + s), now=lambda: self.t,
                        out=self.lines.append, **kw)


def t_already_merged_exits_at_once():
    # the #1599 watch: started after the merge, its baseline was MERGED, nothing ever changed, it ran all night
    w = World(pr(state="MERGED"))
    assert w.run() == 0 and w.i == 1 and "MERGED" in w.lines[-1]


def t_already_conflicting_or_blocked_exits_at_once():
    assert World(pr(mergeable="CONFLICTING")).run() == 2
    assert World(pr(reviews=[("aaaa1111", BLOCK)])).run() == 2


def t_conflict_appearing_exits():
    # the #1561 watch printed CONFLICTING three times and kept looping
    w = World(pr(), pr(), pr(mergeable="CONFLICTING"))
    assert w.run() == 2 and "CONFLICT" in w.lines[-1]


def t_clean_verdict_and_unknown_flicker_keep_waiting_then_merge_exits():
    # the #1566 watch treated CLEAN as a change and had to be patched by hand to keep going
    w = World(pr(), pr(mergeable="UNKNOWN"), pr(reviews=[("aaaa1111", CLEAN)]), pr(state="MERGED", mergeable="UNKNOWN"))
    assert w.run() == 0 and w.i == 4 and "MERGED" in w.lines[-1]


def t_verdict_on_an_older_tip_does_not_count():
    w = World(pr(head="bbbb2222", reviews=[("aaaa1111", BLOCK)]), pr(head="bbbb2222", state="MERGED"))
    assert w.run() == 0


def t_new_comment_and_a_push_exit():
    assert World(pr(), pr(comments=1)).run() == 2
    w = World(pr(), pr(head="cccc3333"))
    assert w.run() == 2 and "PUSHED" in w.lines[-1]


def t_a_deploy_previews_comment_keeps_waiting():
    # every pull request got the Cloudflare preview's status comment, and every watch exited on it for nothing
    bot = {"author": {"login": "cloudflare-workers-and-pages"}, "body": "Deploying Preview"}
    w = World(pr(), dict(pr(), comments=[bot]), pr(state="MERGED"))
    assert w.run() == 0 and w.i == 3 and "MERGED" in w.lines[-1]
    person = {"author": {"login": "sancovp"}, "body": "held: wait for #12"}
    assert World(pr(), dict(pr(), comments=[bot, person])).run() == 2


def t_merged_at_another_tip_than_expected():
    assert World(pr(state="MERGED", head="aaaa1111")).run(expect="aaaa1111ffff") == 0
    w = World(pr(state="MERGED", head="aaaa1111"))
    assert w.run(expect="dddd4444") == 4 and "new PR" in w.lines[-1]


def t_never_runs_past_its_cap():
    w = World(pr())
    assert w.run(interval=60, max_hours=1) == 3 and "TIMEOUT" in w.lines[-1] and w.t <= 3600 + 60


def t_gh_failures_retry_then_give_up():
    w = World(RuntimeError("502"), RuntimeError("502"), pr(state="MERGED"))
    assert w.run() == 0
    w = World(RuntimeError("401"))
    assert w.run(max_failures=3) == 5 and w.i == 3


def t_a_failed_review_run_exits_at_once():
    # #2435: the first attempt of the trigger's run at its tip failed before any job started, so no review came, and a
    # watch reading only the reviews waits toward its cap; Actions refusing jobs for billing left every watch the same way
    w = World(pr(run=run(conclusion="failure", id=77)))
    assert w.run() == 2 and w.i == 1 and "REVIEW-FAILED" in w.lines[-1] and "gh run rerun 77" in w.lines[-1]
    for ended in ("startup_failure", "timed_out", "action_required"):
        assert World(pr(run=run(conclusion=ended))).run() == 2


def t_a_review_run_failing_while_watched_exits():
    w = World(pr(run=run(status="in_progress", conclusion=None)), pr(run=run(conclusion="failure")))
    assert w.run() == 2 and w.i == 2 and "REVIEW-FAILED" in w.lines[-1]


def t_a_running_or_rerun_review_keeps_waiting_until_it_lands():
    w = World(pr(run=run(status="queued", conclusion=None)), pr(run=run(status="in_progress", conclusion=None)),
              pr(run=run(), reviews=[("aaaa1111", CLEAN)]), pr(state="MERGED", run=run()))
    assert w.run() == 0 and w.i == 4 and "MERGED" in w.lines[-1]


def t_a_verdict_a_cancelled_run_or_a_draft_skip_is_no_failure():
    w = World(pr(run=run(conclusion="failure"), reviews=[("aaaa1111", CLEAN)]), pr(state="MERGED"))
    assert w.run() == 0 and w.i == 2
    # the trigger's concurrency group cancels a run a newer one superseded: no news about the review
    for ended in ("cancelled", "skipped"):
        w = World(pr(run=run(conclusion=ended)), pr(state="MERGED"))
        assert w.run() == 0 and w.i == 2


def t_review_run_decides_by_every_run_at_the_tip():
    def runs(*rs):
        return lambda args: {"workflow_runs": [
            {"name": pw.REVIEW_TRIGGER, "id": i, "status": st, "conclusion": c, "created_at": f"2026-11-09T18:0{i}:00Z"}
            for i, (st, c) in enumerate(rs)] + [
            {"name": "Publish on main (path-gated)", "id": 99, "status": "completed", "conclusion": "failure",
             "created_at": "2026-11-09T19:00:00Z"}]}
    done = lambda c: ("completed", c)
    # #2423's tip: a draft's skipped run, then a ready_for_review run the next push cancelled — the latest decides
    assert pw.review_run("o/r", "abc", runs(done("skipped"), done("cancelled")))["conclusion"] == "cancelled"
    # a run that dispatched the review outranks a later cancelled one, and a running one outranks both
    assert pw.review_run("o/r", "abc", runs(done("success"), done("cancelled")))["id"] == 0
    assert pw.review_run("o/r", "abc", runs(done("success"), ("in_progress", None)))["id"] == 1
    assert pw.review_run("o/r", "abc", runs(done("failure")))["conclusion"] == "failure"
    calls = []
    def api(args):
        calls.append(args)
        return {"workflow_runs": []}
    assert pw.review_run("o/r", "abc", api) is None and "repos/o/r/actions/runs?head_sha=abc&event=pull_request" in calls[0][1]
    assert pw.review_run(None, "abc", api) is None and "repos/{owner}/{repo}/" in calls[1][1]
    assert pw.review_run("o/r", "", api) is None and len(calls) == 2


def t_a_review_run_stalled_in_the_queue_exits_naming_the_re_trigger():
    # #2497: two trigger runs sat queued four hours with no job and could not be cancelled; the watch waited to its cap
    w = World(pr(run=run(status="queued", conclusion=None, id=81) | {"queued_min": pw.STALL_AFTER_MIN}))
    assert w.run() == 2 and w.i == 1 and "REVIEW-STALLED" in w.lines[-1]
    assert "gh pr ready 7 --undo" in w.lines[-1] and "gh run view 81" in w.lines[-1]
    # a run queued a short while is still coming, and one that waited long but left a verdict on the tip needs nothing
    w = World(pr(run=run(status="queued", conclusion=None) | {"queued_min": pw.STALL_AFTER_MIN - 1}), pr(state="MERGED"))
    assert w.run() == 0 and w.i == 2
    w = World(pr(run=run(status="queued", conclusion=None) | {"queued_min": 600}, reviews=[("aaaa1111", CLEAN)]),
              pr(state="MERGED"))
    assert w.run() == 0


def t_review_run_says_how_long_a_queued_run_has_waited():
    made = "2026-11-11T20:27:14Z"
    from datetime import datetime
    t0 = datetime.fromisoformat(made.replace("Z", "+00:00")).timestamp()
    stalled = lambda args: {"workflow_runs": [
        {"name": pw.REVIEW_TRIGGER, "id": 1, "status": "queued", "conclusion": None, "created_at": made},
        {"name": pw.REVIEW_TRIGGER, "id": 0, "status": "queued", "conclusion": None, "created_at": "2026-11-11T20:23:10Z"}]}
    assert pw.review_run("o/r", "abc", stalled, clock=lambda: t0 + 4 * 3600)["queued_min"] == 240
    # a fresh run started after them is the one that decides, and it is running
    fresh = lambda args: {"workflow_runs": stalled(args)["workflow_runs"] + [
        {"name": pw.REVIEW_TRIGGER, "id": 2, "status": "in_progress", "conclusion": None, "created_at": "2026-11-12T00:29:45Z"}]}
    r = pw.review_run("o/r", "abc", fresh, clock=lambda: t0 + 4 * 3600)
    assert r["id"] == 2 and "queued_min" not in r


def t_a_failed_run_with_no_id_names_the_commit_not_none():
    w = World(pr(run={"status": "completed", "conclusion": "failure"}))
    assert w.run() == 2 and "None" not in w.lines[-1] and "gh run list --commit aaaa1111" in w.lines[-1]


OWED = "Fine for what it is for.\n- OWED (base/x): `a.py:3` — an old defect\n- OWED (base/y): `b.md:9` — a wording\n\nVERDICT: CLEAN"


def t_owed_findings_are_named_on_every_line_and_recorded_after_the_merge():
    # a review converges (DESIGN §11): its OWED findings never block, so they are never an exit of their own — a CLEAN
    # verdict merges at once, a push to carry them would race the merge, and a watch started again on the same tip would
    # stop on them again — but a watch that waited through them to MERGED left the session never reading them
    w = World(pr(), pr(reviews=[("aaaa1111", OWED)]), pr(state="MERGED", reviews=[("aaaa1111", OWED)]))
    assert w.run() == 0 and w.i == 3 and "MERGED" in w.lines[-1]
    assert "record the 2 OWED findings" in w.lines[-1] and "as work on the default branch" in w.lines[-1]
    # another exit still shows the count; a newer review on the tip decides it
    w = World(pr(reviews=[("aaaa1111", OWED)]), pr(mergeable="CONFLICTING", reviews=[("aaaa1111", OWED)]))
    assert w.run() == 2 and "CONFLICT" in w.lines[-1] and "· 2 OWED ·" in w.lines[-1]
    w = World(pr(state="MERGED", reviews=[("aaaa1111", OWED), ("aaaa1111", CLEAN)]))
    assert w.run() == 0 and "record the" not in w.lines[-1] and "· 0 OWED ·" in w.lines[-1]


def t_with_expect_head_the_old_tips_verdict_is_not_about_the_push():
    # #2772: started right after a push, the watch read the pull request before GitHub showed the new tip and exited
    # BLOCKING on the old tip's verdict
    w = World(pr(head="05503cf112", reviews=[("05503cf112", BLOCK)]), pr(head="1bcf2abb2a"),
              pr(head="1bcf2abb2a", reviews=[("1bcf2abb2a", CLEAN)]), pr(head="1bcf2abb2a", state="MERGED"))
    assert w.run(expect="1bcf2abb2a") == 0 and w.i == 4 and "MERGED" in w.lines[-1]
    assert any("waiting for tip 1bcf2abb2a" in l for l in w.lines)
    # the tip already there: its verdict counts at once; merged at another tip still exits 4
    assert World(pr(head="1bcf2abb2a", reviews=[("1bcf2abb2a", BLOCK)])).run(expect="1bcf2abb2a") == 2
    assert World(pr(head="05503cf112", state="MERGED")).run(expect="1bcf2abb2a") == 4
    # a tip past the one expected exits PUSHED at once, never hiding the pull request behind a wait
    w = World(pr(head="05503cf112"), pr(head="99999999aa", mergeable="CONFLICTING"))
    assert w.run(expect="1bcf2abb2a") == 2 and w.i == 2 and "PUSHED" in w.lines[-1]
    # a tip that never arrives ends the wait after a bound, naming both tips
    w = World(pr(head="05503cf112", reviews=[("05503cf112", BLOCK)]))
    assert w.run(expect="1bcf2abb2a") == 2 and w.i == pw.EXPECT_WAIT_POLLS and "TIP-UNSEEN" in w.lines[-1]
    assert "05503cf112" in w.lines[-1] and "1bcf2abb2a" in w.lines[-1]


def t_a_ready_pr_with_no_review_run_at_its_tip_exits_naming_the_re_trigger():
    # #3159: a push made while it was a draft skipped its run, marking it ready started none, and the watch waited on
    # nothing until its cap
    ready = dict(pr(), hasTrigger=True, isDraft=False)
    w = World(ready)
    assert w.run(max_hours=4) == 2 and "REVIEW-MISSING" in w.lines[-1] and "gh pr ready 7 --undo" in w.lines[-1]
    assert w.i == pw.MISSING_AFTER_POLLS, w.i                          # after the bounded wait, not at once
    # a draft, a repository without the trigger, a run at the tip, a verdict on the tip: each keeps waiting
    for quiet in (dict(ready, isDraft=True), dict(ready, hasTrigger=False), dict(ready, reviewRun=run(status="in_progress")),
                  dict(ready, reviews=[{"commit": {"oid": "aaaa1111"}, "body": CLEAN, "submittedAt": "2026-10-11T01:00:00Z"}])):
        w = World(quiet)
        assert w.run(max_hours=1) == 3 and "TIMEOUT" in w.lines[-1], (quiet, w.lines[-1])
    # a run appearing before the bound resets the count: the review is coming
    w = World(*([ready] * (pw.MISSING_AFTER_POLLS - 1) + [dict(ready, reviewRun=run(status="queued"))] + [ready] * 5
                + [dict(ready, state="MERGED")]))
    assert w.run() == 0 and "MERGED" in w.lines[-1], w.lines[-1]
    # the review of #3213: #3159's tip held the draft push's run, completed `skipped`, so a run was found and the guard
    # never fired; a skipped run dispatches nothing and is no run
    skipped = {"workflow_runs": [{"id": 49931462202, "name": pw.REVIEW_TRIGGER, "status": "completed",
                                  "conclusion": "skipped", "created_at": "2026-12-16T23:26:13Z"}]}
    assert pw.review_run("o/r", "38c6c9fdf4", lambda a: skipped) is None
    w = World(dict(ready, reviewRun=pw.review_run("o/r", "38c6c9fdf4", lambda a: skipped)))
    assert w.run() == 2 and "REVIEW-MISSING" in w.lines[-1], w.lines[-1]
    # the same tip once marked draft then ready: run 49939291983 succeeded beside the skipped one, a review came, and
    # the watch reads that run and keeps waiting for its verdict
    both = {"workflow_runs": [{"id": 49939291983, "name": pw.REVIEW_TRIGGER, "status": "completed",
                               "conclusion": "success", "created_at": "2026-12-17T00:13:52Z"}] + skipped["workflow_runs"]}
    assert pw.review_run("o/r", "38c6c9fdf4", lambda a: both)["id"] == 49939291983
    w = World(dict(ready, reviewRun=pw.review_run("o/r", "38c6c9fdf4", lambda a: both)))
    assert w.run(max_hours=1) == 3 and "TIMEOUT" in w.lines[-1], w.lines[-1]
    # has_trigger reads the repository's workflows by name
    assert pw.has_trigger("o/r", lambda a: {"workflows": [{"name": pw.REVIEW_TRIGGER}]})
    assert not pw.has_trigger("o/r", lambda a: {"workflows": [{"name": "something else"}]})


def run_all():
    tests = [v for k, v in sorted(globals().items()) if k.startswith("t_")]
    passed = 0
    for t in tests:
        try:
            t()
            passed += 1
            print(f"PASS {t.__name__}")
        except AssertionError as e:
            print(f"FAIL {t.__name__}: {e}")
        except Exception as e:   # a crash is a failure of the case it happened in, never of the whole suite
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
    print(f"\n{passed}/{len(tests)} passed")
    return passed == len(tests)


if __name__ == "__main__":
    sys.exit(0 if run_all() else 1)
