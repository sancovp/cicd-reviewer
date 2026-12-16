#!/usr/bin/env python3
"""Tests for patterns.py — the library of our patterns grows from the reviews. A fake GitHub records every call; no
network. Run: python3 tests/test_patterns.py"""
import base64
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
for name in ("sweep", "patterns"):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, f"{name}.py"))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
import patterns  # noqa: E402

LAW_TEXT = "- **ONION** — a package's layout\n- **MIXIN** — a reusable class\n"
REVIEW = """Pattern check done.
- NEW PATTERN: `a/b.py:3` — ONION — a package's layout — `x/utils.py`
- NEW PATTERN: `a/c.py:9` — FOO-STORE — a store of foos — `a/c.py`
- NEW PATTERN: `a/d.py:1` — BAR-QUEUE — a queue of bars — `a/d.py`
- NEW PATTERN: malformed line with no parts
- BLOCKING: `a/e.py:2` — this is wrong and should be using pattern MIXIN (`base/lfpoop/lfpoop/onion.py`)
VERDICT: BLOCKING"""


def fake(held_files=("our-patterns.md", "pattern-foo-store.md")):
    calls = []

    def ask(args):
        calls.append(args)
        joined = " ".join(args)
        if args[:2] == ["repo", "view"]:
            return json.dumps({"defaultBranchRef": {"name": "main"}})
        if f"contents/{patterns.LIBRARY}?ref=main" in joined:
            return "\n".join(held_files)
        if f"contents/{patterns.LIBRARY}/{patterns.LAW}?ref=main" in joined:
            return base64.b64encode(LAW_TEXT.encode()).decode()
        if "git/ref/heads/main" in joined:
            return "abc123\n"
        if args[:2] == ["pr", "create"]:
            return "https://github.com/o/home/pull/9\n"
        return ""
    return ask, calls


def t_only_well_formed_new_pattern_lines_are_read():
    found = patterns.new_patterns(REVIEW)
    assert [p["name"] for p in found] == ["ONION", "FOO-STORE", "BAR-QUEUE"], found
    assert found[2] == {"where": "`a/d.py:1`", "name": "BAR-QUEUE", "thing": "a queue of bars", "impl": "`a/d.py`"}


def t_a_new_pattern_becomes_its_own_file_in_one_draft_pull_request():
    ask, calls = fake()
    url = patterns.harvest("o/r", "7", REVIEW, ask=ask, log=lambda s: None, home="o/home")
    assert url == "https://github.com/o/home/pull/9"
    puts = [c for c in calls if c[:3] == ["api", "-X", "PUT"]]
    assert [c[3] for c in puts] == [f"repos/o/home/contents/{patterns.LIBRARY}/pattern-bar-queue.md"], puts
    content = [a for a in puts[0] if a.startswith("content=")][0][len("content="):]
    body = base64.b64decode(content).decode()
    assert "**BAR-QUEUE**" in body and "o/r#7" in body and "`a/d.py`" in body, body
    creates = [c for c in calls if c[:2] == ["pr", "create"]]
    assert len(creates) == 1 and "--draft" in creates[0], creates
    refs = [c for c in calls if c[:4] == ["api", "-X", "POST", "repos/o/home/git/refs"]]
    assert len(refs) == 1 and "sha=abc123" in refs[0], refs


def t_a_pattern_the_library_holds_is_never_written_again():
    ask, calls = fake(held_files=("our-patterns.md", "pattern-foo-store.md", "pattern-bar-queue.md"))
    assert patterns.harvest("o/r", "7", REVIEW, ask=ask, log=lambda s: None, home="o/home") is None
    assert not [c for c in calls if c[:3] == ["api", "-X", "PUT"] or c[:2] == ["pr", "create"]], calls


def t_a_review_with_no_new_pattern_reads_nothing():
    ask, calls = fake()
    assert patterns.harvest("o/r", "7", "No issues found.\nVERDICT: CLEAN", ask=ask, log=lambda s: None) is None
    assert calls == []


def t_a_thing_whose_words_hold_the_separator_is_read_whole_and_an_unread_line_named():
    # the review of #3061: a `- NEW PATTERN:` line whose free text held an em dash was dropped, and nothing said so
    body = "- NEW PATTERN: `a/f.py:4` — BAZ-POOL — a pool of bazzes — one per worker — `a/f.py`\nVERDICT: CLEAN"
    assert patterns.new_patterns(body) == [{"where": "`a/f.py:4`", "name": "BAZ-POOL",
                                            "thing": "a pool of bazzes — one per worker", "impl": "`a/f.py`"}]
    assert patterns.unread_patterns(REVIEW) == ["- NEW PATTERN: malformed line with no parts"]
    said = []
    ask, _calls = fake()
    patterns.harvest("o/r", "7", REVIEW, ask=ask, log=said.append, home="o/home")
    assert any("cannot be read" in s and "malformed line" in s for s in said), said


def t_the_harvest_reads_the_review_on_the_merged_tip_from_every_page():
    # the review of #3061: the command line read the first 30 reviews and took the newest, whatever tip it was on
    calls = []

    def ask(args):
        calls.append(args)
        if args[:2] == ["pr", "view"]:
            return "tip\n"
        rows = [{"commit_id": "old", "submitted_at": "2026-01-03T00:00:00Z", "body": "on an old tip"},
                {"commit_id": "tip", "submitted_at": "2026-01-01T00:00:00Z", "body": "first on the tip"},
                {"commit_id": "tip", "submitted_at": "2026-01-02T00:00:00Z", "body": "newest on the tip"}]
        return "\n".join(json.dumps(r) for r in rows)
    assert patterns.merged_review_body("o/r", "7", ask) == "newest on the tip"
    assert any("--paginate" in c for c in calls), calls
    assert patterns.merged_review_body("o/r", "7", lambda a: "" if a[:2] == ["pr", "view"] else "") == ""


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
        except Exception as e:
            print(f"FAIL {t.__name__}: {type(e).__name__}: {e}")
    print(f"\n{passed}/{len(tests)} passed")
    return passed == len(tests)


if __name__ == "__main__":
    sys.exit(0 if run_all() else 1)
