#!/usr/bin/env python3
"""THE LIBRARY OF OUR PATTERNS GROWS FROM THE REVIEWS (DESIGN.md §11). Deterministic: no model call.

Every review names each pattern a change adds that the library does not hold, as one line
`- NEW PATTERN: \`path:line\` — <NAME> — <the thing it is for> — <its implementation, by path>` (the reviewer's rule
`our-patterns`). When that pull request merges, the merge queue calls `harvest`: each such line on the merged tip's
review becomes `pattern-<name>.md` in the library folder of the canonical home, all of them opened as ONE draft pull
request, so they reach the owner as PARKED work and never merge themselves. A name the library already holds — a
`pattern-<name>.md`, or a `**NAME**` entry of `our-patterns.md` — is not written again.

  python3 patterns.py harvest <repo> <pr>     write the merged pull request's new patterns into the library
"""
from __future__ import annotations

import base64
import json
import re
import sys
from typing import Callable, Dict, List, Optional

from sweep import NEW_PATTERN_MARK, gh, gh_json

HOME = "sancovp/sanctuary-revolution-alpha"
LIBRARY = "automation/cicd-reviewer/cicd_aios/.claude/rules"
LAW = "our-patterns.md"


def new_patterns(body: str) -> List[Dict[str, str]]:
    """every well-formed `- NEW PATTERN:` line of a review: where · name · the thing it is for · its implementation"""
    out = []
    for line in (body or "").splitlines():
        line = line.strip()
        if not line.startswith(NEW_PATTERN_MARK):
            continue
        parts = [p.strip() for p in line[len(NEW_PATTERN_MARK):].split(" — ")]
        if len(parts) == 4 and all(parts):
            out.append(dict(zip(("where", "name", "thing", "impl"), parts)))
    return out


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def render(p: Dict[str, str], repo: str, pr: str) -> str:
    """one pattern's file, in the library's entry shape"""
    return (f"# Pattern {p['name']} — {p['thing']}\n\n"
            f"Part of the library of our patterns (`{LAW}` beside this file, its law and how the library is read).\n\n"
            f"- **{p['name']}** — {p['thing']} · {p['impl']} · missing: the same thing built some other way, with no "
            f"reason stated in its project's design\n\n"
            f"## Provenance\n\nHarvested by the review of {repo}#{pr}, first seen at {p['where']}.\n")


def held_names(home: str, base: str, ask: Callable = gh) -> set:
    """the names the library holds: every `pattern-<name>.md` and every `**NAME**` entry of the law's file"""
    names = set()
    for f in gh_strings_via(ask, ["api", f"repos/{home}/contents/{LIBRARY}?ref={base}", "--jq", ".[].name"]):
        if f.startswith("pattern-") and f.endswith(".md"):
            names.add(f[len("pattern-"):-3])
    law = ask(["api", f"repos/{home}/contents/{LIBRARY}/{LAW}?ref={base}", "--jq", ".content"])
    text = base64.b64decode(re.sub(r"\s", "", law) or b"").decode("utf-8", "replace")
    names |= {slug(n) for n in re.findall(r"\*\*([A-Z][A-Z0-9-]*)\*\*", text)}
    return names


def gh_strings_via(ask: Callable, args: List[str]) -> List[str]:
    return [line.strip() for line in ask(args).splitlines() if line.strip()]


def harvest(repo: str, pr: str, body: str, ask: Callable = gh, log: Callable[[str], None] = print,
            home: str = HOME) -> Optional[str]:
    """the merged pull request's new patterns, written into the library as one draft pull request; its URL, or None"""
    found = new_patterns(body)
    if not found:
        return None
    base = json.loads(ask(["repo", "view", home, "--json", "defaultBranchRef"]))["defaultBranchRef"]["name"]
    held = held_names(home, base, ask)
    fresh, seen = [], set()
    for p in found:
        s = slug(p["name"])
        if s and s not in held and s not in seen:
            seen.add(s)
            fresh.append((s, p))
    if not fresh:
        log(f"{repo}#{pr}: every new pattern it names is already in the library")
        return None
    branch = f"cicd-patterns/{slug(repo.split('/')[-1])}-{pr}"
    sha = ask(["api", f"repos/{home}/git/ref/heads/{base}", "--jq", ".object.sha"]).strip()
    ask(["api", "-X", "POST", f"repos/{home}/git/refs", "-f", f"ref=refs/heads/{branch}", "-f", f"sha={sha}"])
    for s, p in fresh:
        content = base64.b64encode(render(p, repo, pr).encode()).decode()
        ask(["api", "-X", "PUT", f"repos/{home}/contents/{LIBRARY}/pattern-{s}.md", "-f",
             f"message=the library of our patterns: {p['name']}, harvested from {repo}#{pr}", "-f",
             f"content={content}", "-f", f"branch={branch}"])
    names = ", ".join(p["name"] for _, p in fresh)
    url = ask(["pr", "create", "--repo", home, "--base", base, "--head", branch, "--draft",
               "--title", f"The library of our patterns: {names}",
               "--body", f"The review of {repo}#{pr} found patterns the library does not hold: {names}. Each is one "
                         f"`pattern-<name>.md` in `{LIBRARY}`. Merged, every later review checks against them."]).strip()
    log(f"{repo}#{pr}: {len(fresh)} new pattern(s) harvested into the library — {url}")
    return url


def main(argv: Optional[List[str]] = None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) == 3 and a[0] == "harvest":
        reviews = gh_json(["api", f"repos/{a[1]}/pulls/{a[2]}/reviews"]) or []
        body = (sorted(reviews, key=lambda r: r.get("submitted_at") or "")[-1:] or [{}])[0].get("body") or ""
        harvest(a[1], a[2], body)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
