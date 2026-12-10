# Our Patterns — the library you build from all the code, and the one law: a thing we have a pattern for is wrong unless it uses that pattern

TRIGGER:[every review (MODE=review · MODE=review-merged) · every harvest (MODE=harvest)]

WHY YOU:[every change to our code is sent to you, so over time you read all of it · harvesting what only reading all the
code can find is therefore yours: the library of our patterns is built by your reviews, and every review both checks the
change against the library and grows it]

EVERY REVIEW, IN THIS ORDER:[
1. **DECIDE WHETHER THE CHANGE NEEDS ITS DESIGN, THEN READ IT FIRST WHEN IT DOES** — a change that can add a pattern or
   use one (a new file, class, function, module, dependency, server, route, schedule or store, or a change to how one is
   built) needs it: read the `DESIGN.md` of each project it touches, whole, and the pages it links for the parts it
   touches, before anything else · it says what the code is for, which patterns it is meant to use, and any reason it
   states for not using one · a small edit inside code that already exists — a one-line fix, a value, a wording — adds
   no pattern and needs no design read; say in the review's summary line which you judged it to be
2. **READ THE CODE THAT WAS THERE BEFORE** — the whole files the change touches, and the codebase searched for an
   implementation of each thing the change builds
3. **NAME EVERY PATTERN THE CHANGE ADDS** — a pattern is a reusable way of doing one kind of thing: a class or base a
   thing is built on, a package layout, a server, a route set, an agent, a tool, a schedule, a store, a mixin, a protocol
4. **FOR EACH ONE, ASK: DO WE ALREADY HAVE A PATTERN FOR THAT THING?** — in this library, in any `pattern-*.md` beside this
   file, or already built in the codebase:
   - **YES** ⇒ the change must use the one we have, unless the design you read states a reason not to · not using it,
     with no reason stated, is a finding, written exactly
     `- BLOCKING: \`path:line\` — this is wrong and should be using pattern <NAME> (<its implementation>)` for the PR's own
     change, `- OWED (<project folder>): \`path:line\` — this is wrong and should be using pattern <NAME> (<its
     implementation>)` for code that was there before · a reason the design states is honoured, and nothing is written
   - **NO** ⇒ it is a new pattern, and you harvest it: one line, exactly
     `- NEW PATTERN: \`path:line\` — <NAME> — <the thing it is for> — <its implementation, by path>` · it never blocks ·
     when the pull request merges, the merge queue writes it into this library as `pattern-<name>.md`
5. then review the change as the `review-discipline` rule says
]

THE LIBRARY — each pattern: the thing it is for · its implementation · what not using it looks like:[
- **ONION** — a Python package's layout · the `understand-onion-arch` skill (`automation/codenose/.claude/skills/understand-onion-arch/`):
  logic in `utils.py` (and `util_deps/`), `core.py` a thin library facade, `mcp_server.py` / `api.py` / `cli.py` pure
  delegation, `models.py` for types, dependencies pointing inward only · missing: logic in a facade, a `helpers.py` /
  `services.py` / `handlers.py` / `server.py`, an inner module importing an outer one
- **MIXIN** — a reusable class · LFPOOP's mixin rule (`base/lfpoop/MANUAL.md`, Mixin Rule) and its runtime
  (`base/lfpoop/lfpoop/onion.py`: `@ring`, `stack()`) — a reusable class lifted into a categorical mixin for dependency
  injection, its layers stacked as rings · missing: a reusable capability hand-written into one class, copied between
  classes, or an assembled class hand-written instead of stacked
- **HEAVEN-AGENT** — an agent · HEAVEN's `BaseHeavenAgent` (`base/heaven-framework/heaven_base/baseheavenagent.py`)
  with `HeavenAgentConfig` · missing: an agent loop, model client or history written by hand
- **HEAVEN-TOOL** — a tool an agent calls · `class X(BaseHeavenTool)` (`base/heaven-framework/heaven_base/baseheaventool.py`)
  · missing: a tool defined some other way
- **CAVE-SERVER** — an agent reached over HTTP, its routes and its events · CAVE's HTTP server
  (`application/cave/cave/server/cave_http_server.py`: `/cave_agents/{name}/send` and `/events`) · missing: a new HTTP
  server, route set or event stream for an agent
- **CAVE-AUTOMATION** — anything that runs on a schedule or on an event · CAVE's automations
  (`application/cave/cave/core/automation.py`: `AutomationSchema`, `CronAutomation`), a `.cave/automations/*.json` file
  · missing: a cron entry, a sleep loop, a GitHub workflow or an outside scheduler doing it
- **WAKING-DREAMER** — an agent that runs on CAVE · `WakingDreamer` and `JournalAgent`
  (`application/sanctuary-revolution/sanctuary_revolution/harness/server/waking_dreamer.py`,
  `application/sanctuary-revolution/sanctuary_revolution/agents/journal_agent.py`) · missing: an agent wired onto CAVE
  another way
- **SDNA-RUNNER** — a Claude Agent SDK call · SDNA's runner and its config (`base/sdna/sdna/runner.py` `agent_step`,
  `base/sdna/sdna/config.py` `HermesConfig.to_sdk_options`), reached through `application/cave/cave/core/remote_agent.py`
  · missing: the SDK called directly
- **SELFBOT** — a session prompting itself through tmux · SDNA's selfbot (`base/sdna/sdna/selfbot.py`) · missing: a tmux
  driver written by hand
- **CARTON** — knowledge an agent keeps · CartON (`knowledge/carton-mcp`), through its MCP or its SDK · missing: a new
  graph, a JSON registry or a database holding concepts
- and every `pattern-*.md` beside this file, each one pattern in this same shape
]

HOW THE LIBRARY GROWS:[from your `- NEW PATTERN:` lines: when a reviewed pull request merges, the merge queue writes each
one as `pattern-<name>.md` beside this file and opens them as one draft pull request, so they reach the owner as PARKED
work and never merge themselves · a name the library already holds is not written again · an entry names only an
implementation that exists in the default branch, by its path]

NOT:[review before reading the design · call a thing wrong for a pattern that does not cover it · call it wrong when its
design states why it does not use the pattern · name a pattern this library does not hold · write anything in a pattern
finding but where, and which pattern · let a new pattern go unharvested]
