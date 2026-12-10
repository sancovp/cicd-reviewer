# automation/cicd-reviewer — the CI

What this dir is FOR: the CI that gets work from a branch onto its default branch — the reviewer (an AI that reviews
one pull request and ends with a verdict), the coordinator (an AI above the reviews, called when ready pull requests
overlap), the merge queue (`merge_queue.py`, the only thing that merges — except while GitHub Actions starts no job, when
a session runs its steps by hand: DESIGN §5 THE QUEUE BY HAND), the PR watch (`pr_watch.py`, how a session waits on
its pull request), the outage path (`outage.py`: when the model does not answer, a pull request is marked UNREVIEWED,
merges on its own workflows' checks and is reviewed after), and the daily sweep (`sweep.py`) over every
repository. `cicd_aios/` is the reviewer agent's own AIOS (its identity, rules and skills, baked into its image);
`.github/workflows/` runs it on the public `sancovp/cicd-reviewer`, where this directory is published.

Canon: [`DESIGN.md`](DESIGN.md) · the board [`.claude/rules/cicd_reviewer_states.md`](.claude/rules/cicd_reviewer_states.md)
(its `## OPEN` table waits on *USER*) · the stack [`.claude/rules/21-architecture-diagrams.md`](.claude/rules/21-architecture-diagrams.md)
· history `CHANGELOG.md`. Edit here, never in the public repo. Tests: `python3 tests/test_merge_queue.py` ·
`python3 tests/test_sweep.py` · `python3 tests/test_ci_agent.py` · `python3 tests/test_pr_watch.py` · `python3 tests/test_outage.py` ·
`python3 tests/test_patterns.py`. The CI is the self-improving library of our patterns (`patterns.py`, the reviewer's rule
`our-patterns`; DESIGN §1 · §11). A session waits on its
pull request with `pr_watch.py` (DESIGN §2), never a loop of its own.
