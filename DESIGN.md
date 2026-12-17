# cicd-reviewer — DESIGN

## READ ORDER

The CI: this one design, with no child design beneath it.

- for its release versions, in order → ITS VERSIONS
- for what it is, its law, and a pull request's life (the flow, the PR watch, the states) → §0 · §1 · §2
- for what calls it and what that costs → §3 · for the reviewer, the late review and the coordinator → §4
- for the merge queue and the queue by hand → §5 · for the sweep and the tracking issue → §6 · §7
- for each repository's policy, the rule harvest, where it runs, its laws → §8 · §9 · §10 · §11
> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

- for the failures seen and their guards, what is built and owed, and how to change it → §12 · §13 · §14

> **END OF STATE FENCE**
- the session's side of the flow → the rule `top-level-session-worktree` (THE GIT LOOP)
- the CI's notes of undone work → [`workspace/cicd_reviewer_scratchpad.md`](workspace/cicd_reviewer_scratchpad.md), in
  its own `workspace/`, which the publisher never copies ([`workspace/CLAUDE.md`](workspace/CLAUDE.md))
- doc-mirror's generated view of this project, compiled from its journal and never hand-edited or published →
  [`DESIGN.docmirror.md`](DESIGN.docmirror.md)
- ARCHIVE AND PROGRAM FOLDERS: `cicd_aios/` · `tests/` · `context/` · `docs/` · `.github/`

## ITS VERSIONS

- **1.0.0** — work reaches the default branch through the CI alone: the verdict line on the exact tip, the merge queue
  with its coordinator, the daily sweep and its one tracking issue, drafts firing nothing, the PR watch, merges that
  never wait on the model or on Actions, and the Pages source kept
- **1.1.0** — a review converges: BLOCKING only for a defect the pull request's own change adds, every other finding
  owed to its project's board, a new tip reviewed only for what changed since the last reviewed one, and the PR watch
  naming the owed findings and waiting for the tip it was told to expect
- **1.2.0** — the CI is the library of our patterns: every review reads the design of what it reviews, says "this is
  wrong and should be using pattern X" for a pattern we have and the change did not use, and harvests every pattern we
  do not have into the library when its pull request merges; and nothing reaches the default branch by itself: a branch nobody handed off opened as a parked draft, parked
  work reaching every session, the publisher's work guard before every merge, and a failed review shown failed on the
  pull request and to the PR watch
- **2.0.0** — the CI covers every repository at the pace of the canonical home: the review trigger in every active
  repository, the rule harvest drafting its rule pull requests on free minutes, and a cost meter of reviews and model
  spend per day

## 0. This document

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

The one design of the CI: how work gets from a session's branch onto the default branch, every trigger, every
workflow, both AI tiers, the merge queue, the sweep, what each costs, what is built and what is owed. It covers both
halves: the reviewer (this directory, published to the public `sancovp/cicd-reviewer`, whose free Actions minutes run
it) and the one trigger in the canonical home (`.github/workflows/cicd-review-on-pr.yml`). Work state: the board
`.claude/rules/cicd_reviewer_states.md` (its `## OPEN` table is what waits on *USER*). The stack:
`.claude/rules/21-architecture-diagrams.md`. History: `CHANGELOG.md` beside this file (publishing never copies it).
The session's side of the flow is also a rule every session carries: `top-level-session-worktree` (THE GIT LOOP).

> **END OF STATE FENCE**

## 1. What it is, and the one law

**THE CI IS THE SELF-IMPROVING LIBRARY OF ALL OUR PATTERNS.** Every change to our code is sent to it, so over time it
reads all of our code, and it is the one agent that can harvest what only reading all the code finds. Every review reads
the design of what it reviews first, when the change can add or use a pattern; names every pattern the change adds; and
for each asks whether we already have a pattern for that thing. When we do, the change must use it unless its design
states a reason not to, and the review says `this is wrong and should be using pattern X`. When we do not, the review
harvests it, and when the pull request merges the queue writes it into the library, so every later review checks against
it (§11, the library's law).

**WORK IS DONE ONLY WHEN IT IS ON THE DEFAULT BRANCH, AND ONLY THE MERGE QUEUE MERGES.** Sessions write the work and
hand it off as a pull request; the CI reviews it, merges it one at a time, and sweeps every repository so no branch is
left holding work that is not on its default branch. **MERGES NEVER WAIT ON THE MODEL:** when the reviewer's model does not
answer, a pull request merges on the checks its repository's own workflows run and is reviewed after it merges (§2), so one model provider running
out never stops every session's work from reaching the default branch. **MERGES NEVER WAIT ON ACTIONS EITHER:** when GitHub
Actions starts no job at all — the account's billing refused — nothing of the CI runs, so the session is the CI: it takes
every ready pull request through the queue's steps by hand (§5 THE QUEUE BY HAND), and each one it merges is labelled
`review-owed` and read by the reviewer once jobs start again. No human does git, and while the CI runs no session merges. Git's API decides
everything git's API can decide; the model is called only for what needs judgment — reading a change (the reviewer),
and reading several changes together (the coordinator).

## 2. The flow — a pull request's life

```
 session works on a branch, pushes as it goes ──────────────────────────────── nothing fires
        │
        ▼  the work is done: branch brought up to date with the default branch, no conflict
 PR opened READY by the session ───────────────────────────────────────────── one review
        │                     (a DRAFT is parked or in progress: nothing fires, ever)
        ▼
 first: is the model answering? (one one-token question to the newest model, three tries a minute apart, then one to
        │         the model before it, whose answer up reviews this tip on it — outage.py)
        ├─ no ──▶ VERDICT: UNREVIEWED on the tip, posted without the model ──▶ the merge queue, which merges it once every
        │         own-workflow check passed and labels it `review-owed` ──▶ the sweep sends it to the reviewer, merged, once the
        │         model answers ──▶ its late review: CLEAN takes the label off · BLOCKING opens a "Fix owed" issue
        ▼ yes
 REVIEWED — the review's last line is the verdict, on the PR's exact tip
        ├─ VERDICT: BLOCKING ──▶ the session fixes and pushes ──▶ one review of the new tip
        └─ VERDICT: CLEAN ──▶ the merge queue (one run at a time per repo)
                 ├─ not fresh (main changed its files since the verdict) ──▶ reviewed again
                 ├─ conflicts with main ──▶ one comment; the session merges main in, pushes ──▶ reviewed again
                 ├─ shares files with another ready PR ──▶ the coordinator orders them / holds one
                 └─ ready, fresh, alone or first in order ──▶ MERGED (squash at the reviewed tip, branch deleted)
 the session waits while it runs — through the PR watch (`pr_watch.py`), never a loop of its own — and confirms MERGED;
 if it ends first, the work is listed in UNMERGED WORK and the next session in that repository clears it before anything else
```

**The PR watch** (`python3 automation/cicd-reviewer/pr_watch.py <n> --expect-head <your last pushed sha>`, run in the
background) is how a session waits. The harness wakes a session only when a background task exits, so the watch exits
— once, with one line naming what to do — when the pull request is MERGED (at the expected tip, or exit 4: carry the
rest in a new PR) or CLOSED, CONFLICTING, BLOCKING on its tip, gets a new comment (a deploy preview's status comment, posted on every
pull request, is not one), or has its tip moved, or when the review trigger failed at its tip and no
verdict is on the tip (REVIEW-FAILED: no run of the trigger at the tip succeeded or is still running, and the last one
failed, timed out, failed to start or waits for approval — never one cancelled, which is the trigger's concurrency group
superseding it; no review is coming, so re-run it when GitHub failed to start it, or, when its jobs were refused for the
account's billing, be the CI by §5); it reads those runs beside the reviews because a failed run posts no verdict, so a
watch reading the reviews alone waited on it until its cap. It also exits when the trigger's run at the tip has sat queued twenty minutes with no job
started and no verdict is on the tip (REVIEW-STALLED): GitHub stalls a run in the trigger's concurrency group this way
and answers a cancel that it is completed, so no review comes from it; marking the pull request draft, then ready, starts
a fresh run. And it exits when a ready pull request, in a repository that holds the review trigger, has no verdict and
no run of the trigger at its tip for twenty polls (REVIEW-MISSING), a run that ended `skipped` counting as none, since
the trigger skips a draft's job and dispatches nothing: GitHub started none — a push made while it was a draft is
skipped, and marking it ready can start none — so no review is coming, and marking it draft, then ready, starts
one; a draft, a repository without the trigger, whose pull requests the sweep reviews, and a run appearing at the tip
each keep it waiting. Every line it prints names how many OWED findings (§11) the newest verdict on the tip carries, and MERGED's
line says to record each as a row on the board of the project it names, as work on the default branch. OWED findings are
never an exit of their own: a CLEAN verdict merges at once, so a push to carry them would race the merge, and a watch
started again on the same tip would stop on them again. With `--expect-head` it judges nothing about the pull request — a
verdict, a conflict, a review run — until GitHub shows that commit as its tip: right after a push GitHub can still show
the old tip, whose verdict is not about the push. It still exits MERGED or CLOSED whatever the tip, exits PUSHED when the
tip moves to a third commit, and exits TIP-UNSEEN once ten polls still show another tip, since the push may never have
landed, so the wait never hides the pull request for hours. It checks before it waits, so a pull request already in one
of those states exits at once. A CLEAN verdict and a
mergeable state of UNKNOWN are not actions (the queue moves a CLEAN pull request; UNKNOWN is GitHub computing). It
never runs past `--max-hours` (default 4): it exits TIMEOUT saying where the pull request stands. Exit codes: 0 done ·
2 act (REVIEW-STALLED, REVIEW-MISSING and TIP-UNSEEN among them) · 3 timeout · 4 merged at another tip · 5 gh down.

**While GitHub Actions starts no job** (a review job that fails in seconds with no steps, its annotation naming the
account's payments or spending limit — the PR watch exits REVIEW-FAILED on it), nothing above moves a pull request: the
session hands its own off ready as always, then lands it — and every other ready pull request the stop holds up — by §5's
queue by hand.

| state | what it means | who moves it |
|---|---|---|
| DRAFT | parked, or still being worked on | a session marks it ready |
| READY | asking for a review | the reviewer |
| BLOCKING | a real defect that the PR's own change adds or makes worse, in what the PR is for (§11) | the session that owns the work: fix, push |
| CLEAN | reviewed and fine on this exact tip | the merge queue |
| UNREVIEWED | the model did not answer at this tip; merged once its own workflows' checks pass, then labelled `review-owed` | the merge queue; after the merge, the sweep and the late review |
| STALE | CLEAN, but main has since changed its files | the queue sends it for review again |
| CONFLICT | GitHub cannot merge it | the session: merge the default branch in, both sides kept, push |
| HELD | the coordinator found it contradicts or breaks with another | the session, with the coordinator's reason |
| MERGED | on the default branch — done | — |

## 3. The triggers — what calls the CI, and what it costs

| event | workflow (repo) | what runs | model? |
|---|---|---|---|
| a PR opened ready, marked ready, reopened, or pushed to while ready — never a draft, never `om-is-the-base` | `cicd-review-on-pr.yml` (the canonical home — private, billed, ~1 min: the SkillTree structure gate, then a dispatch) → `review.yml` (here) | one review | yes, one review |
| a review finishes | `review.yml` hands off → `merge-queue.yml` (here) | the merge queue | only if PRs overlap (the coordinator) |
| daily, 07:17 UTC | `sweep.yml` (here) | the sweep over every source repo, and the late reviews owed | only in the reviews it dispatches, ≤10 a run, 3 min apart |
| the newest model refuses (429 · 5xx · no answer · 401/403), three tries a minute apart, and the model before it refuses once more | `review.yml`'s first step (`outage.py probe`) | `VERDICT: UNREVIEWED` posted on the tip, the queue handed it | no — one-token questions only |
| the default branch moves | the absorber's job file on the APC, the calendar SANCREV OPERA runs, every fifteen minutes, on our own machine (`scalable-publishing/DESIGN.md` §1) — not a GitHub workflow | publishing — not the CI | no |
| a push to the default branch touching `application/lamai-saas`'s code — not only its documents (its `.md` files, `.claude/`, `records/`, `docs/`), its `workspace/` or its `vec/chain/` | the canonical home's `deploy-lamai-on-main.yml` | LAMAI's deploy (path-gated; a run that fails keeps one open issue, `LAMAI DEPLOY FAILED`, until one succeeds; `application/lamai-saas` DESIGN §4) — not the CI | no |

A commit does not call the CI. A push to a branch with no ready PR does not call it. Nothing fires when a branch is
created: a session opens its own PR, and the sweep opens one for a branch left without one.

## 4. The two AI tiers

| tier | reads | decides | skill |
|---|---|---|---|
| **THE REVIEWER** (`MODE=review`) | one PR's diff — on a new tip, only what changed since the last reviewed tip, with the findings that review blocked on (§11) — and what the PR is for: its title, its description, its project's board | each finding on a line of its own, `- BLOCKING: …` or `- OWED (<project>): …`, then its verdict: the review's last line, `VERDICT: CLEAN` or `VERDICT: BLOCKING`, posted with `--comment` (GitHub refuses approve / request-changes from the account that owns the PR) | `cicd_aios/.claude/skills/review-pr-diff` |
| **THE LATE REVIEW** (`MODE=review-merged`) | one PR merged `UNREVIEWED`, its diff, and what it is for | its findings and its verdict the same way, as a comment on the merged PR ending `VERDICT: CLEAN` or `VERDICT: BLOCKING`; BLOCKING opens a "Fix owed" issue and OWED findings alone an "Owed findings" issue, each holding the finding lines, for the session next working in that repository (`outage.py close-late`) | `cicd_aios/.claude/skills/review-pr-diff` |
| **THE COORDINATOR** (`MODE=coordinate`) | every ready, fresh PR that shares files with another | their merge order, and which to HOLD (contradicts, undoes or breaks with another), each with a one-sentence reason — written to `/out/decision.json` | `cicd_aios/.claude/skills/coordinate-merges` |

Both tiers run in heaven's AGENT MODE: one conversation, up to 100 rounds (`CICD_ITERATIONS`) of at most 15 tool calls
each (`CICD_ROUND_STEPS`), ending when the agent declares its goal accomplished — so a large PR is read in as many rounds
as it needs; there is no step limit on the run. A run succeeds only when its result exists in the world — a review
ending in a verdict line on the PR's tip, posted during the run (`ci_agent.verdict_posted`); the coordinator's
`/out/decision.json` — never because of what the agent said; a run without its result gets one more attempt. A review never merges. The coordinator never merges,
comments or reviews; the queue acts on its file, and with no decision falls back to oldest first, nothing held.

An agent that halts of its own accord — heaven's block report, written when it cannot finish and will not make up a
result — opens a GitHub issue holding that report (`cicd_aios/.claude/hooks/block_report_to_issue.py`, registered on
heaven's `ON_BLOCK_REPORT` by heaven's hook loader, which reads the hooks folder of the AIOS the agent runs in; on the
repository named by `BLOCK_REPORT_ISSUE_REPO`, else the one under review), so a blocked run becomes an item to triage
rather than a line in a CI log; it never fails the run.

## 5. The merge queue (`merge_queue.py` · `.github/workflows/merge-queue.yml`)

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

One run at a time per repository (the workflow's concurrency group). A PR is **ready** when it is open into the default
branch, not a draft, not from the standing branch or from the branch the repository's GitHub Pages site is built from
(every merge deletes its branch, and that branch is the live site), its verdict on its exact tip is CLEAN — or UNREVIEWED with every check its
repository's own workflows ran passed (none failed, none still running; `checks_state`) — GitHub calls it mergeable, and it is not held at this tip. It is **fresh** when no commit has landed on the default branch since that verdict touching any of
its files (more than 100 commits since ⇒ not fresh). Ready-and-fresh PRs are grouped by shared files: a group of one
merges; a larger group goes to the coordinator, the first in its order merges, the rest are reviewed again against the
new main, each held one gets one comment; a group holding an UNREVIEWED PR skips the coordinator (it is the model, which
was down) and goes oldest first. A PR merged UNREVIEWED is labelled `review-owed`. A CONFLICT gets one comment. Every merge is a squash at the reviewed tip
(`--match-head-commit`), the branch deleted. Never a force push. ASPIRATIONAL: before a merge, the queue runs the
publisher's work guard (`scalable-publishing/bin/publish_unit.sh --check`, `scalable-publishing/DESIGN.md` §2) at the
PR's tip on every published unit its changed paths select (`select_units_for_paths.py`), and a refusal holds the PR
STUCK, naming each path and its remedy, so a scratchpad or a hosted-only mark never reaches the default branch, where
it would block every publish of its unit; the queue by hand runs the same check.

> **END OF STATE FENCE**

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

**The checks it counts** are those the repository's own workflows run — GitHub gives each a workflow name. An outside
app's check (a hosting provider's preview build, a commit status) carries none and is not counted: Cloudflare's preview
build of the business site runs on every pull request in the canonical home, whatever it touches, and fails on every one.
In the canonical home the own checks are the review trigger's SkillTree structure gate (§3) and, for the inner app's
source, `validate-inner-app.yml`; no workflow runs a project's tests, so a pull request merged UNREVIEWED is read only by
its late review.

> **END OF STATE FENCE**

**THE QUEUE BY HAND.** While GitHub Actions starts no job, the session does the queue's work itself, by the same tests
and in the same order, in every repository the CI covers (§8). A pull request is ready when it is open into the default
branch, not a draft, not from the standing branch or the Pages source branch, and GitHub calls it mergeable; the checks
that never started are not counted. The session reads first every review already on its exact tip: a verdict the reviewer gave there stands, and a
BLOCKING one is answered in writing — fixed on a new tip, or shown wrong — before anything else. Then it reads the diff
whole and posts its verdict on that tip as the reviewer would, as a review comment (`gh pr review <n> --comment`, the
channel the sweep and the queue read; an issue comment is invisible to them) — `VERDICT: CLEAN` or `VERDICT: BLOCKING`,
each with its reason. A CLEAN one that is fresh merges as a squash at that tip
(`gh pr merge <n> --squash --match-head-commit <sha>`, alone in its call), its branch then deleted in a call of its own
(`gh api -X DELETE repos/<owner>/<repo>/git/refs/heads/<branch>`; the harness refuses `--delete-branch` on the merge),
and is labelled `review-owed`, so the reviewer reads it once jobs start again, and its late review's close harvests
the NEW PATTERN lines that review names into the library (§11), as the queue harvests after its own merges; ready pull
requests sharing files go
oldest first, each next one read again against the new default branch. A BLOCKING one gets its reason, and a CONFLICT one
comment; the session that owns it fixes it or merges the default branch in, and when that session has ended, the
session holding the CI does. The session's own pull request goes the same way, its verdict and its label included; one
the harness will not let the session that opened it merge is merged by the next session that holds the CI. No merge, no
held pull request and nothing about the stop is ever put to the owner. A
pull request that §8 never merges is not merged by hand either: a publish target's or a frozen copy's gets the comment
that sends its work to its source in the canonical home, and one whose repository keeps its branch unmerged by design —
a Pages source branch among them — is parked as a draft with its reason.

## 6. The sweep (`sweep.py` · `.github/workflows/sweep.yml`)

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

Daily over every source repository the owner has (not forks, not archived), every branch except the default, the
standing branch and the branch the repository's GitHub Pages site is built from (`pages_branch`: `repos/…/pages` is
asked only where the repository's own `has_pages` says it has a site, so a token that cannot read Pages pauses only
those repositories; a 404 means no site, and a repository whose site cannot be read is skipped that run, never swept
blind): its tip already on the default branch (GraphQL's comparison — never the REST diff, which fails on large
ones) ⇒ deleted · a draft PR ⇒ PARKED · a ready PR with a CLEAN or UNREVIEWED verdict ⇒ its repo handed to the merge queue ·
no verdict ⇒ a review dispatched · no PR ⇒ one opened, ready (ASPIRATIONAL: opened as a DRAFT, so PARKED, since only a
session hands work off and a branch nobody handed off never merges by itself; it waits on the way PARKED work reaches every
session, pushed up the hierarchy into what the host AIOS keeps loaded, the board's OPEN row, and both are built
together) · a CONFLICT or BLOCKING ⇒ STUCK · a branch of a PUBLISH TARGET (a repo
the publishing pipeline overwrites, read from `scalable-publishing/publish-manifest.json`) ⇒ STUCK, to be ported into its
source in the canonical home, never merged there. Then every merged PR labelled `review-owed`, in any repository the
owner has, is sent to the reviewer, merged (its default branch checked out), within the same review budget: its late
review runs once the model answers, and the label stays until a verdict lands. Those pull requests are found by a
search, which can still list one seconds after its label came off, so two late reviews of one pull request can run, one
after the other or at once (the review workflow has no concurrency group); taking the label off is therefore the claim:
the late review removes it by number before it acts, GitHub removes a label once and answers a second removal 404, and a
review whose removal is refused opens nothing and changes nothing. A "Fix owed" issue that then fails to open puts the
label back, so the next sweep sends the review again (`outage.py close-late`).

> **END OF STATE FENCE**

## 7. The tracking issue — `UNMERGED WORK`

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

One issue on the canonical home, rewritten by every sweep: **STUCK** (work the CI cannot move — conflicts,
BLOCKING verdicts, publish targets; each with why), **PARKED** (drafts), and **REVIEW OWED** (merged while the model was
down, their late reviews pending). Every sweep keeps the OLDEST open one and closes any other as its duplicate: GitHub's
listings — search, label and REST alike — miss an issue made seconds before (the REST listing missed one for seven
seconds, #2495), a run on Actions keeps no state to hold the issue's number, and the workflow's concurrency group never
runs two sweeps at once, so every run keeps the same one, and a second opened by two sweeps close together lasts until
the next run. A late review that finds a defect opens its own "Fix owed" issue in its repository. A session starting
work in a repository reads that repository's STUCK rows and clears them before anything else.

> **END OF STATE FENCE**

## 8. Repositories and their policy

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

| repository | how work reaches its default branch |
|---|---|
| the canonical home (`sanctuary-revolution-alpha`) | the full flow (§2) — the only repo that triggers reviews on its own PRs |
| `host-aios-dev` · `aisaac` | committed straight to the default branch, no PR (their own rules); a PR the sweep opened for a branch there is parked as a draft, its branch's work reaching the default branch only by that repository's own loop |
| every other source repo | PRs, reviewed and merged only through the daily sweep — a day per round (ASPIRATIONAL: the one-step trigger of §3 in each active repo) |
| publish targets (`cave`, `chaincompiler`, `carton-mcp` …) | never merged into: their source is the canonical home |
| frozen copies — a standalone repository whose project was folded into the canonical home (`onionmorph`, `agent-rts`, `twi-jobworld`, `gas_bootstrap_depth_system`, `map` — MAP at `base/crystal-ball-alpha/MAP/map`) or kept for reference only (`matrix`) | never merged into: a branch's work missing from the canonical home is ported there (union, zero deletes), by the project's own lane |

> **END OF STATE FENCE**

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

The standing branch `om-is-the-base` (the mind_of_god machine's own line of work) is never reviewed, queued, swept or
merged; its PR #165 is a draft. A repository's GitHub Pages source branch is the live site, so it is never queued, swept,
merged or deleted either; of the owner's 15 Pages sites one is built from a branch other than its default —
`director-cinematic-site`'s `gh-pages` — and the pull request the sweep once opened for it is parked as a draft.

> **END OF STATE FENCE**

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

## 9. Self-maintenance — the rule harvest (OFF)

`cicd-rule-harvest.yml` (the canonical home) ran the reviewer in `MODE=harvest` weekly: read its own past reviews, turn
a recurring finding into a candidate rule, open a PR. Every run since at least 2026-09-21 failed — the agent spent its 40
tool calls and never finished — on billed minutes, so it is manual only. Owed before it runs again: it moves to this repo
(free minutes) and opens its rule PRs as DRAFTS, because the queue merges any ready PR with a CLEAN verdict and the
reviewer must not approve a rule it wrote; who marks a rule PR ready is OPEN (the board).

> **END OF STATE FENCE**

## 10. Where it runs and what it holds

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

The reviewer's image `ghcr.io/sancovp/cicd-reviewer` (built by `build-image.yml` when `ci_agent.py`, `cicd_aios/`,
`entrypoint.sh` or the `Dockerfile` change) runs on this public repo's runners with two secrets: `MINIMAX_API_KEY` (the
model) and `PUBLISH_TOKEN` (reads the private canonical home, posts reviews and comments, merges, deletes branches,
edits the issue). **Our one MiniMax key runs the reviewer, on a subscription with a cap, so nothing can spend past it.**
No box holds it: the one other use is the test business's JobWorld box, during a proof that needs its agent to answer,
its loop off, the key unset when the proof ends — so a proof is kept to its minutes, since every minute it runs is the
reviewer's plan too. GHL's reviewers never reach that box: the add-on's review videos are filmed on it during such a proof (`application/jobworld`
DESIGN §9 THE LAUNCH GATE).
The HealthWorld box's model is the board's OPEN, the box off until then. This directory is authored in the canonical home at `automation/cicd-reviewer/` and mirrored here by
`scalable-publishing` on every push to the default branch that touches it — never edited here.

> **END OF STATE FENCE**

## 11. Laws

- Only the merge queue merges — or, while GitHub Actions starts no job, the session doing its steps by hand (§5);
  nothing merges without a verdict on the exact tip — CLEAN, or UNREVIEWED with every check of the repository's own
  workflows passed — and a verdict counts only while fresh.
- Merges never wait on Actions: while it starts no job, every pull request the session merges is `review-owed`.
- Merges never wait on the model: a PR merged UNREVIEWED is reviewed after it merges, and a defect found then opens a fix.
- A review converges. A verdict is BLOCKING only for a defect the PR's own change adds or makes worse, in what the PR
  is for — the version it carries, as its description and its project's board name it. Every other finding — a defect
  that was there before, one in a part the PR only touches in passing, a wording, a note — is written in the review as
  OWED and never blocks: the review names the project it belongs to, and the session records it on that project's board
  — a row for the fix it owes, at the first state of the table its kind of work belongs to — as work on the default
  branch, by its own paths, once the PR's watch names it: a CLEAN verdict merges at once, so a row pushed into the PR
  would race the merge, and a board is work, which reaches the default branch that way in any case. A late review's
  findings reach an issue instead (§4), since a merged PR has no session watching it. Every finding is one line of the
  review — `- BLOCKING: …`, `- OWED (<project>): …`, and on a new tip `- FIXED: …` for one it blocked on before — and the
  lines and the verdict agree: a CLEAN verdict under a standing BLOCKING line is read BLOCKING by every reader
  (`sweep.verdict_of`), and the reviewer's run counts such a review as no result and runs again. A finding the last
  review blocked on is checked at the new tip, never carried: one the tip still holds is written again,
  `- BLOCKING: <path:line> — still: <the cited line as it reads at this tip> — …`, and the run counts as no result a
  BLOCKING line word for word one the last review blocked on, one whose quoted line the file at this tip holds nowhere
  within three lines of the line cited, or a review answering fewer of the findings the last review blocked on, as its prompt showed them, than it
  was shown, one answer to one finding, counted as a maximum matching so the order of the lines never decides it
  (`ci_agent.carried_unchecked`): a BLOCKING line written again with `still:`, its quote read at this tip, answers a
  finding that names a path it cites — its own, or the one it names after `was` when the defect moved to another file, so
  a line about a defect elsewhere answers no finding it does not name; which of two findings in one file a line answers
  is the reviewer's judgment, read by the next review; a FIXED line answers a finding that names the path it cites, and a finding that
  names no path, which no path can tie an answer to, so such a finding is answered by any answer; a FIXED line citing a
  path that no finding naming a path names answers none of those; and so
  the reviewer's run never takes as its result a verdict its tip does not earn, and tries again. A review of a new tip
  reads only what changed since the last reviewed tip, together with the findings that review blocked on, so a fix opens
  no fresh review of the whole PR (`ci_agent.prior_tip`: the newest verdict on another tip that is an ancestor of this
  one and has the same merge base with the default branch, so `git diff <tip> HEAD` holds the PR's own change and nothing
  else). A tip the queue sends back — the default branch changed its files, or it overlaps what just merged — is read
  whole, against the new default branch, since what changed is around the PR, not in it; so is a PR whose reviewed tips
  are none of them ancestors of its head, one that merged the default branch in since its last reviewed tip, and one
  whose head cannot be read.
- The library of our patterns, and its law: code is always wrong when we have a pattern for the thing it does and it
  does not use it, unless its design states a reason not to. The library is the reviewer's rule `our-patterns` and every
  `pattern-*.md` beside it (`cicd_aios/.claude/rules/`). Every review, before anything else: reads the design of each
  project the change touches when the change can add or use a pattern (a small edit inside existing code needs none);
  reads the whole files it touches and searches the codebase for what it builds; names every pattern it adds. A pattern
  we already have and the change did not use is one line, `this is wrong and should be using pattern <NAME> (<its
  implementation>)`, BLOCKING for the pull request's own change and OWED for code that was there before. A pattern we
  have none for is harvested as one line, `- NEW PATTERN: <where> — <NAME> — <the thing it is for> — <its
  implementation>`, which never blocks. When the pull request merges, the queue (`merge_queue.harvest_patterns`), or for one merged before its review — the
  queue by hand's merges among them, each `review-owed` (§5) — the late review's close (`outage.close_late`), hands
  those lines to `patterns.harvest`,
  which writes each name the library does not hold as `pattern-<name>.md` and opens them as one draft pull request on
  the canonical home: they reach the owner as PARKED work and never merge themselves. Then the review reviews as it
  always has.
- Our one MiniMax key, on a capped subscription, runs the reviewer; no box holds it but the test business's during a proof, its loop off, unset after.
- The reviewer runs on MiniMax's newest model — one name, `outage.MODEL`, which `ci_agent.DEFAULT_MODEL` matches and a
  test holds them to — and the model's check hands the run the model it reviews on (`CICD_MODEL`). When the newest does
  not answer up, the model before it (`outage.FALLBACK`) is asked once, and an answer up reviews the tip on it, the switch
  named in the run's log: a plan that cannot call the newest model, or the newest down alone, is never an outage. Only
  when neither answers is the tip UNREVIEWED, by the newest model's own answer.
- Nothing fires on a draft or on the standing branch.
- A GitHub Pages source branch is the live site: never merged, never deleted.
- The model never does what git's API can do.
- No fork-reachable trigger on any workflow here: this public repo holds a token that reads the private canonical home.
- Never a force push, anywhere.

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

## 12. Failures seen, and the guard each now has

| failure | guard |
|---|---|
| every review was a comment nothing read, so nothing merged (415 branches piled up) | the verdict line; the queue |
| a PR merged before its review ran, so the review failed on a deleted branch | sessions never merge; the review skips a closed or draft PR |
| 14 reviews at once, all refused by the model (429) | reviews dispatched 3 min apart, ≤10 a sweep |
| the agent said "Done." / a "done" inside an error, and the run's result was misread | the run checks GitHub for the posted verdict |
| on a large PR the reviewer spent its 40 tool calls in ONE round and stopped before posting (#1500) — a plain prompt runs heaven's single round | heaven's agent mode: up to 100 rounds of 15 calls, one conversation, until the goal is accomplished |
| independent CLEAN verdicts wrong together (#1465 / #1470) | freshness; one merge at a time; the coordinator |
| a merge into a publish target would be overwritten by the next publish | the sweep lists those branches for porting |
| REST compare answered 500 on large diffs | GraphQL's comparison |
| the freshness check read `gh api --jq '.[].sha'` through the JSON-per-line reader; `--jq` prints a string raw, so the first sha after any commit on main crashed the run — nine queue runs failed in a row and nothing merged for hours while every verdict was CLEAN | `gh_strings` reads `--jq` string output raw; the tests' fake GitHub answers those calls raw, as gh does, so the crash fails a test |
| sessions waited on hand-written loops: one baselined CONFLICTING and looped four hours (#1561), one started after its merge and ran all night (#1599), one had to be patched to keep going past CLEAN (#1566) — each a deploy or a fix hours late | the PR watch (`pr_watch.py`): checks before it waits, exits on every state the session must act on, never past its cap; a test per failure |
| the first attempt of the review trigger's run at a pull request's tip failed before any job started (#2435), so no review came, and the PR watch, reading only the reviews, waited toward its cap — as every watch did while Actions refused jobs for billing | the PR watch reads every trigger run at the tip and exits REVIEW-FAILED when none succeeded or still runs and the last failed (a cancelled run is the trigger superseding itself, never a failure) while no verdict is on the tip; its tests fail with either half of the guard removed |
| #2497's two review-trigger runs sat queued four hours with no job while later pull requests' runs completed; GitHub answered a cancel of either that it was completed, and the PR watch, reading a queued run as a review still coming, waited to its cap | the watch exits REVIEW-STALLED once the trigger's run at the tip has sat queued twenty minutes with no verdict on the tip, naming the re-trigger (draft, then ready); a test of each half fails with it removed |
| #3159 was pushed while a draft, so its trigger run skipped, then marked ready, and GitHub started no run; the PR watch read the skipped run at the tip as a review coming and waited toward its cap | the watch exits REVIEW-MISSING once a ready pull request in a repository with the trigger has no verdict and no trigger run at its tip for twenty polls, naming the re-trigger; a test of each guard fails with it removed |
| every push to a PR re-reviewed half-finished work | reviews only for ready PRs; drafts fire nothing |
| a test JobWorld box's heartbeat, left on, spent the whole MiniMax plan the reviewer runs on, and no pull request from any session could merge for days | no box holds the key between proofs, and a proof runs with the box's loop off (§10); the model's check marks a tip UNREVIEWED and the queue merges it on its own workflows' checks, the review after the merge (§2) |
| the first queue built to merge UNREVIEWED pull requests counted every check, and Cloudflare's preview build of the business site fails on every pull request in the canonical home, so it would have merged none | the queue counts only the checks the repository's own workflows run (§5); a test pins Cloudflare's own shape, and fails with the guard removed |
| an AI opening PRs on branch creation raced the sessions' own | removed; sessions open their own, the sweep catches the rest |
| GitHub Actions started no job — the account's billing refused — so the trigger, the reviewer, the queue and the sweep all stopped, and 23 ready pull requests across 12 repositories waited with no verdict | the queue by hand (§5): while jobs do not start the session is the CI, and everything it merges is `review-owed` |
| working the queue by hand, the session read `cyberneticircus` #4's diff but not the review already on its tip — the reviewer's BLOCKING, a stored XSS (a page title breaking out of a `data-title` attribute) — and merged it CLEAN; the hand verdicts also went out as issue comments, which the sweep and the queue never read | the queue by hand reads every review on the tip first and answers a standing BLOCKING in writing before judging; its verdict is a review comment (§5); the XSS fix is `cyberneticircus` #5 |
| the absorber's notice, found by a listing as the tracking issue is, opened two issues for one failure (#2488, #2489): GitHub's listings — search, label and REST alike — miss an issue made seconds before, so two sweeps close together could each open an `UNMERGED WORK`, and a late review sent by a search that still listed its pull request could open a second "Fix owed" | every sweep keeps the oldest open tracking issue and closes the rest as its duplicates (§7); the late review takes the `review-owed` label off as its claim, and only the review whose removal GitHub accepts acts (§6); a test of each fails with its guard removed, the late review's with two reviews that both read the label before either took it |
| the sweep opened a pull request from `director-cinematic-site`'s `gh-pages`, the branch its GitHub Pages site is built from, and every way of merging it hurt the site: the queue's squash deletes the branch, a merge commit puts its tip on the default branch where the sweep deletes it, and a squash alone leaves it ahead, reopened daily | the sweep and the queue read each repository's Pages source (`pages_branch`) and keep it as they keep the standing branch; a repository whose site cannot be read is skipped; a test of each fails with the guard removed |

> **END OF STATE FENCE**

> **WARNING: STATE MENTIONED IN DESIGN.MD -- NOT ALLOWED IN DESIGN. THIS MUST MOVE TO STATE FILE WHEN WORKED ON. DO NOT REMOVE THIS FENCE UNTIL THE STATE IS RECONCILED AND EVERY INTENDED THING IS BUILT AS INTENDED. DO NOT SKIP THIS.**

## 13. Built, and owed

BUILT and proven live: the verdict line · the merge queue (#1486, #1487, #1488, #1490, #1491 merged with nobody
touching them) · the coordinator (asked about #1476 and #1477, it held #1477 with the exact reason) · the sweep (389 merged
branches deleted, 23 PRs opened) · the tracking issue · draft parking · the outage path up to the merge (with the model
down, every reviewed tip was marked UNREVIEWED and the queue merged video-aios#27, #1985, #1986, #1987 and #1996 on their
own workflows' checks, each labelled `review-owed`). BUILT, tests green, to prove once the model answers: the late review
and its "Fix owed" issue. ASPIRATIONAL: the review trigger in every active repo (§8) · the harvest moved here, drafting
its rule PRs (§9) · a cost meter (reviews and model spend per day) · a failed review shown failed on the pull request (the
canonical home's check is the trigger's dispatch, green whatever the review then does).

> **END OF STATE FENCE**

## 14. How to change it

Edit here, in the canonical home, never in the public repo. A change opens a ready PR like any other — the reviewer
reviews its own code and the queue merges it — except a change to the merge path itself, which cannot review itself
before it is published: merge it after a CLEAN verdict by hand, then prove the published version live. **While the model
is down, or GitHub Actions starts no job, the owner's word covers every merge until it returns:** the session that holds
the CI merges a merge-path change by hand, lands every pull request the stop holds up by §5's queue by hand (resolving
their conflicts too) and never raises a merge, a held pull request or the stop itself with the owner. Prove such a change against real pull requests' data and under the runner's own shell (`bash -e`)
before it merges, so that one merge carries the whole fix. Run before every push: `python3 tests/test_merge_queue.py` · `python3 tests/test_sweep.py` · `python3 tests/test_ci_agent.py` ·
`python3 tests/test_pr_watch.py` · `python3 tests/test_outage.py` · `python3 tests/test_patterns.py` (the harvest of new
patterns into the library, `patterns.py`), all green;
a guard added gets a test that fails with the guard removed. After a publish, prove the changed path live on a real PR.
