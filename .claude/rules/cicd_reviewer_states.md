# cicd-reviewer — TASKS

TRIGGER:[work in this dir]

N tables, one per WORKFLOW TYPE (rule 28). Prose → [`../../DESIGN.md`](../../DESIGN.md). **§ OPEN = what waits on
*USER*; § THE FLOW = each piece of the CI and how far it has come.**

## OPEN

A question only *USER* can answer moves: **RAISED** (named) → **PUT** (put to *USER*) → **RULED** (answered) →
**CLEARED** (the work it unblocked has moved). `●` = reached.

| question for *USER* | where it is detailed | RAISED | PUT | RULED | CLEARED |
|---|---|:-:|:-:|:-:|:-:|
| who marks the rule harvest's draft pull requests ready — the reviewer must not approve a rule it wrote | [§9](../../DESIGN.md) | ● | | | |
| how fast other repos' pull requests should merge — daily through the sweep, or the review trigger installed in each active repo | [§8](../../DESIGN.md) | ● | | | |
| OM Daily Driver (#1476, parked as a draft) — keep, change or drop | [§8](../../DESIGN.md) | ● | ● | | |
| merges never wait on the model — ruled: when the reviewer's model is down, the queue merges on the automatic checks and the review runs after the merge; our one MiniMax key (a capped subscription) runs it and a test-box proof alone; until it answers, the session holding the CI lands every merge | [§2](../../DESIGN.md) · [§10](../../DESIGN.md) · [§14](../../DESIGN.md) | ● | ● | ● | ● |
| merges never wait on Actions — ruled: while GitHub Actions starts no job (the account's billing), the session handles every pull request by the queue's steps by hand, each merge `review-owed` | [§1](../../DESIGN.md) · [§5](../../DESIGN.md) · [§14](../../DESIGN.md) | ● | ● | ● | ● |
| how PARKED and STUCK work reaches every session, pushed up the hierarchy into what the host AIOS keeps loaded; the sweep's drafts wait on it; ruled designed as the first monitor of SANCREV's control center | [§6](../../DESIGN.md) · SANCREV's `DESIGN.md` §1.1 | ● | ● | ● | ● |
| which model the HealthWorld box runs on (off until then); the test business's box for a proof — ruled: our one MiniMax key (a capped subscription), for that proof alone, loop off, unset after (JobWorld §9) | [§10](../../DESIGN.md) | ● | ● | | |

## THE FLOW

A piece of the CI moves: **SCOPED** (designed) → **BUILT** (the code exists, tests green) → **PROVEN** (run live on a
real pull request) → **LIVE** (what every pull request goes through). `●` = reached.

| piece | where it is detailed | SCOPED | BUILT | PROVEN | LIVE |
|---|---|:-:|:-:|:-:|:-:|
| the verdict line — every review ends `VERDICT: CLEAN` or `VERDICT: BLOCKING` | [§4](../../DESIGN.md) | ● | ● | ● | ● |
| a review run checked on GitHub for its posted verdict, retried once | [§4](../../DESIGN.md) | ● | ● | ● | ● |
| a verdict posted on the tip the run read, never a newer one pushed during the run (pull request 2986: a review reading `53ff783fa4` posted on `1ed42be3d2`) | [§4](../../DESIGN.md) · [§5](../../DESIGN.md) | ● | | | |
| the merge queue — one merge at a time per repo, verdicts counted only while fresh | [§5](../../DESIGN.md) | ● | ● | ● | ● |
| the coordinator — orders overlapping ready pull requests, holds contradictions | [§4](../../DESIGN.md) | ● | ● | ● | ● |
| the sweep — every repo daily: delete merged branches, open missing pull requests, dispatch reviews | [§6](../../DESIGN.md) | ● | ● | ● | ● |
| the `UNMERGED WORK` issue — STUCK and PARKED | [§7](../../DESIGN.md) | ● | ● | | |
| drafts fire nothing — reviews only for ready pull requests; queue and sweep skip drafts | [§2](../../DESIGN.md) · [§3](../../DESIGN.md) | ● | ● | | |
| no AI opener on branch creation — sessions open their own pull requests | [§3](../../DESIGN.md) | ● | ● | | |
| sessions never merge — the session rule hands off and waits | [§2](../../DESIGN.md) | ● | ● | | |
| the PR watch — a session waits through `pr_watch.py`, which exits on every state it must act on | [§2](../../DESIGN.md) | ● | ● | ● | |
| the PR watch reads the review trigger's runs at the tip — none succeeded or running, the last failed, no verdict on the tip: it exits REVIEW-FAILED | [§2](../../DESIGN.md) · [§12](../../DESIGN.md) | ● | ● | | |
| the PR watch reads a trigger run stalled in the queue — twenty minutes queued, no verdict on the tip: it exits REVIEW-STALLED naming the re-trigger | [§2](../../DESIGN.md) · [§12](../../DESIGN.md) | ● | ● | | |
| the PR watch reads a ready pull request with no trigger run at its tip — twenty polls, no verdict, a repository holding the trigger: it exits REVIEW-MISSING naming the re-trigger | [§2](../../DESIGN.md) | ● | ● | | |
| the review trigger in every active repo | [§8](../../DESIGN.md) | ● | | | |
| the rule harvest moved here, its rule pull requests drafts | [§9](../../DESIGN.md) | ● | | | |
| a cost meter — reviews and model spend per day | [§13](../../DESIGN.md) | ● | | | |
| merges never wait on the model — the model's check, the UNREVIEWED mark, the queue merging on its own workflows' checks and labelling `review-owed` | [§2](../../DESIGN.md) · [§5](../../DESIGN.md) | ● | ● | ● | |
| the reviewer on MiniMax's newest model, the model before it asked once when the newest does not answer, and the run handed the model its check chose | [§11](../../DESIGN.md) · [§3](../../DESIGN.md) | ● | ● | | |
| the library of our patterns — every review reads the design first, says "this is wrong and should be using pattern X" for a pattern we have, and harvests one we lack into the library as a draft pull request when its PR merges | [§1](../../DESIGN.md) · [§11](../../DESIGN.md) | ● | ● | | |
| the queue by hand — while Actions starts no job, a session reads each ready pull request, posts its verdict and merges a clean, fresh one `review-owed` | [§5](../../DESIGN.md) | ● | ● | ● | |
| the Pages source guard — the sweep and the queue keep the branch a repository's GitHub Pages site is built from, as they keep the standing branch | [§6](../../DESIGN.md) · [§8](../../DESIGN.md) | ● | ● | | |
| the late review — a merged `review-owed` pull request reviewed once the model answers; BLOCKING opens a fix issue | [§4](../../DESIGN.md) · [§6](../../DESIGN.md) | ● | ● | | |
| one tracking issue and one fix issue however close together runs fall — the oldest open `UNMERGED WORK` kept, any other closed; a late review acting only when its removal of `review-owed` is the one GitHub accepts | [§6](../../DESIGN.md) · [§7](../../DESIGN.md) · [§12](../../DESIGN.md) | ● | ● | | |
| a failed review shown failed on the pull request — today the canonical home's check is the dispatch, green whatever the review does | [§13](../../DESIGN.md) | ● | | | |
| a branch nobody handed off opened as a draft, PARKED, never merged by itself — built with the way PARKED work reaches every session | [§6](../../DESIGN.md) | ● | | | |
| a review converges — BLOCKING only for a defect the PR's own change adds in what it is for, every other finding OWED to its project's board; a new tip's review reads only what changed since the last reviewed tip and the findings it blocked on | [§11](../../DESIGN.md) · [§2](../../DESIGN.md) | ● | ● | | |
| a finding the last review blocked on checked at the new tip, never carried — one it still holds written again quoting the cited line as it reads there; a BLOCKING line copied word for word, or quoting a line the tip lacks, no result (`carried_unchecked`) | [§11](../../DESIGN.md) | ● | ● | | |
| a late review's findings reach an issue — Fix owed holding every finding line, or Owed findings for OWED lines alone | [§4](../../DESIGN.md) · [§11](../../DESIGN.md) | ● | ● | | |
| a review's finding lines and its verdict agree — a CLEAN verdict under a standing BLOCKING line read BLOCKING by every reader, and no result for the reviewer's run | [§11](../../DESIGN.md) | ● | ● | | |
| the PR watch names a review's OWED findings on every line, MERGED's saying to record them; with `--expect-head` it judges nothing until GitHub shows that tip, exiting PUSHED past it and TIP-UNSEEN after ten polls | [§2](../../DESIGN.md) | ● | ● | | |
| the work guard before a merge — the publisher's check run on every published unit a pull request touches, a refusal holding it STUCK | [§5](../../DESIGN.md) | ● | | | |

## THE REVIEWS' OWED FINDINGS

A finding the reviewer named OWED on a merged tip moves, as [§11](../../DESIGN.md) states it: **RAISED** (named on the
merged tip) → **FIXED** (a change answers it) → **MERGED** (that change on the default branch). `●` = reached.

| finding | RAISED | FIXED | MERGED |
|---|:-:|:-:|:-:|
| `patterns.py:36` drops a `- NEW PATTERN:` line whose free text holds an em dash, and nothing logs a line seen but not taken (review of #3061) | ● | ● | ● |
| `ci_agent.py:103` names the NEW PATTERN mark without its field shape and holds no constant for it, while `_classify` spells out BLOCKING's and OWED's (review of #3061) | ● | ● | ● |
| `patterns.py:107`'s command line reads only the first 30 reviews and takes the newest, not the one on the merged tip (review of #3061) | ● | ● | ● |
| `DESIGN.md` §5 THE QUEUE BY HAND merges without the harvest, while §11 says the harvest runs when a pull request merges (review of #3061) | ● | ● | ● |
| `CHANGELOG.md`'s two entries on the library contradict each other on what the review did before it (review of #3061) | ● | ● | ● |
| `21-architecture-diagrams.md` draws the queue's harvest into the library but not the late review's, `outage.close_late` → `patterns.harvest` (review of #3061) | ● | ● | ● |
| `ci_agent.py:88` and the `review-pr-diff` skill say a `still:` quote "not at this tip" makes no result, while `carried_unchecked` refuses one more than three lines from the cited line (review of #3200) | ● | ● | ● |
| `ci_agent.py:276`'s `carried_unchecked` reads only the new review's BLOCKING lines, so a finding the last review blocked on, dropped with no FIXED or `still:` line, counts as a result (review of #3200) | ● | ● | ● |
| `CHANGELOG.md:578`'s entry naming its files leaves out `21-architecture-diagrams.md`, whose edge the same commit adds (review of #3201) | ● | ● | ● |
| `22-seq-the-review.md:22`'s row of a review's readers names neither `unread_patterns` nor `merged_review_body` (review of #3201) | ● | ● | ● |
| `ci_agent.py:295`'s left-out check counts answer lines, so an answer to a finding the last review never blocked on pays for one left out (review of #3202) | ● | ● | ● |
| `CHANGELOG.md:617`'s entry says four mutants were run, #3202's description three (review of #3202) | ● | ● | ● |
| `ci_agent.py`'s matching lets a `still:` line answer any finding, so inside one file a `still:` line about an unrelated defect can stand for a finding dropped beside one fixed (review of #3210) | ● | ● | ● |
| `DESIGN.md:350` §11 says a FIXED line for what was never blocked on answers none, and that a finding naming no path is answered by any answer; the code takes the second, so a pathless finding dropped is paid for by an unrelated FIXED line (review of #3210) | ● | ● | ● |
| `22-seq-the-review.md:57`'s step 4 says a shown finding is answered by a FIXED line citing its file or a `still:` line, true only of a finding that names a path (review of #3210) | ● | ● | ● |
| `CHANGELOG.md:668`'s first entry on REVIEW-MISSING, and `DESIGN.md:409` after it, say the old watch found no run at #3159's tip, where its one run there, skipped, was read as a review coming (review of #3213) | ● | ● | ● |
| `CHANGELOG.md:691`'s entry says the reviews of #3213 misread the tip, where they read it as it stood and blocked because a skipped run counted as a run (review of #3213) | ● | ● | ● |
| `ci_agent.py:307` reads every `path:line` a `still:` line holds, so one whose prose names a dropped finding's path still answers it, where DESIGN §11 says its own path or the one after `was` (review of #3215) | ● | ● | ● |
| inside one file, which finding a `still:` line answers is the reviewer's judgment, held by no code, so a line about an unrelated defect there can stand for one dropped beside one fixed (review of #3215) | ● | | |

## THE VERSIONS

Each release version of the design's ITS VERSIONS. Phases (stated once in
[`22-seq-write-a-readme-from-its-design.md`](../../../../scalable-publishing/.claude/rules/22-seq-write-a-readme-from-its-design.md)):
**DESIGNED** → **BUILT** → **SEEN WORKING** → **RELEASED**. `●` = reached.

| version | where it is detailed | DESIGNED | BUILT | SEEN WORKING | RELEASED |
|---|---|:-:|:-:|:-:|:-:|
| 1.0.0 | [ITS VERSIONS](../../DESIGN.md) · § THE FLOW | ● | ● | | ● |
| 1.1.0 | [ITS VERSIONS](../../DESIGN.md) · [§11](../../DESIGN.md) | ● | ● | | ● |
| 1.2.0 | [ITS VERSIONS](../../DESIGN.md) · [§5](../../DESIGN.md) · [§6](../../DESIGN.md) | | | | |
| 2.0.0 | [ITS VERSIONS](../../DESIGN.md) · [§8](../../DESIGN.md) · [§9](../../DESIGN.md) | | | | |
