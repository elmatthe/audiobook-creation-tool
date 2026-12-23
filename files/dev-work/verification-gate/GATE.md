# ACT verification gate — policy and command reference

This is the authoritative ACT-specific verification policy. General verification guidance (the AI Workspace's, kept
local-only) defers to this file; the module docstring and `--help` of `verify.py` describe what each mode *does*, this
file says which of them an agent may *start*. Root `AGENTS.md` (Application-First) wins over this file. Active plan:
`files/plans/ACT-v0.9.0-Architecture-and-Codebase-Simplification.md` (section 10; P07 finishes the minimal gate).

**Status: v0.9.0 P01-A verification diet (2026-12-02).** The gate is an accident-prevention and verification tool for
trusted repository tests and cooperating coding agents, run by agents; the owner never operates it. It is not a security
sandbox. P01-A retired the owner-operated heavyweight admission (`helpers/admission.py`, `posix_stage.py`,
`posix_hold.py`, `--admission-*`), the incremental evidence ledger (`--evidence`), the guarded runner
(`guarded_pytest.py`, `guarded_groups.json`), the fresh-windows, optional-engines and fresh-macos qualifications with
their exact and semantic contracts and offline-repair arms, and `coverage.json`'s per-file review stamps (`restamp`).
Git history and `md-instructions/Decisions.md` hold them. The v0.8.2 simplification (2026-11-27) had already retired
Phase 1A-1's universal routine envelope.
v0.9.0 P07-A (2026-12-18) removed the guarded-group split that P01-A had left inert in the plan, moved the routine marker contract into `tests/support/` and made `changed` routing canonical (see "Changed routing" below); the
native journeys, adapters, qualification scenarios and modes are retained pending the owner decisions listed in plan 16.61. v0.9.0 P07-C (2026-12-18) made the source and test correspondence the one-hop import, identified a
deleted test by its test functions and reconciled the 37 census ids that no longer resolve (`coverage.json` `macos.census_reconciliation`; plan 16.63).

## Modes

| Request | Plan (resolved before anything runs) | Executes |
|---|---|---|
| `--mode quick` | The fixed static checks of `verification.json` `quick.checks`: docnames, docs, doc-links, json-validity, deps, config, import-smoke. | **Yes, routine.** No pytest. |
| `--mode focused --test <id> [...]` | The named selectors plus the required guard. A declared heavyweight node asked for by name, or held by a module asked for whole, is withheld and the plan is INCOMPLETE; a nonexistent module or node is a `missing` gap. | **Yes, routine.** |
| `--mode focused --feature <id> [...]` | The feature's routine tests plus the guard; its journeys, media, qualification and owner checks are listed as obligations, never run. | **Yes, routine.** |
| `--mode changed [--base REV]` | HEAD against staged, unstaged and untracked work (with `--base`, also the committed side since the merge base), routed tests, static checks, guards, gaps and obligations. An unresolved path is a gap: the plan is INCOMPLETE and nothing runs. No relevant change is NOT RUN. | **Yes, routine.** |
| `--mode regression --component <id> [...]` | The reviewed components of `verification.json` `regression.components`, expanded through their features. No unnamed or `all` regression. | **Yes, routine.** |
| `--mode qualification --scenario <name>` | One named scenario: `m4b-scaling`, `edge-low-memory` or `close-during-work` (Windows), `macos-native-dialogs`, `macos-visual`, `macos-kx10` or `macos-close-during-work` (macOS); `--network <policy>` only where the scenario declares it. | **Yes, a deliberate agent run** (below); refused under routine verification. |
| `--mode qualification --journey <id> [...]` | A set of registered native journeys. | No: plan only. |
| `--mode full` | The complete release partition: every journey, the whole ordinary suite, the static gates, the collection partition, the inventory and the self-tests. | **Yes, a deliberate agent run** (below); refused under routine verification. |
| any of the above `--plan` | Resolve and print the plan as JSON; run nothing, write nothing. Exit 3 (2 for another platform). | Data only. |
| `--status`, `--audit-scratch`, `--help` | Read-only readers. | Data only. |

Refused before anything exists (exit 64): `--mode focused --journey`, an empty or unknown selector, an unknown feature,
component, journey or scenario, `--component` outside regression, `--base` outside changed, qualification with neither or
both of `--scenario` and `--journey`, `--plan` with `--preflight-only`/`--collect-only`.

**Plan status:** COMPLETE, INCOMPLETE (a requested test withheld, an unresolved gap, or only a guard would run), NOT RUN
(nothing relevant), BLOCKED (another native platform). A plan is never a PASS; a plan that is not COMPLETE runs nothing.
Selection (`helpers/execution_plan.py`, `helpers/selection.py`, `helpers/git_changes.py`, `helpers/repo_files.py`) is
unchanged by the simplification: canonical selectors against a no-follow inventory, rename-aware Git change collection,
reverse-import routing, gaps instead of widening, and `execution_plan.admit` re-resolving the plan at the execution
boundary. The plan carries no guarded-group split: the guarded runner was retired in P01-A, and v0.9.0 P07-A removed the
inert `guarded` plan key, the group membership in the planner and the group arguments of the partition check. Run records
sealed before P07-A hold an always-empty `guarded` map, which every reader treats as absent.

**Changed routing (v0.9.0 P07-A, P07-C, P07-B).** `changed` routes each path by what it is, and keeps four things apart: the tests it runs,
the static checks it runs, the obligations it lists but never runs (native journeys, component regressions, qualification,
archive evidence) and the gaps that make it INCOMPLETE.

- A test runs itself. A deleted one is found by the test functions it defined (read from Git): the current modules that define
  them, wherever they are now and whatever they are called, run. **Finding is not resolving (v0.9.0 P07-B).** Each function of the
  deleted module is accounted for one by one and the plan says which way: *verified* (a successor of the same name keeps at least
  70% of its body, or 50% in the module Git's own rename detection paired the old path with; the real P04-D relocation kept 9,930 of
  9,967 functions this way), *retired* (`coverage.json` `macos.census_reconciliation` records it with a retiring category: the one
  place a retirement is recorded), or *unresolved* (no successor, the same name over another body, or a name more than three
  modules define). An unresolved function is a `deleted-test` gap: the plan is INCOMPLETE and names it, and every module that carries
  any of the names still runs (a truthful partial selection, never COMPLETE). A name or a module name never resolves anything. Where
  Git's text cannot be read only the module name is left; Git's own rename pairing with a current test module is the one credible
  corroboration then, else the gap stays. A reviewed feature that names the deleted module and still has tests keeps verifying what
  it verified (the same authority production source uses), so its surviving tests run and that resolves the plan. A base older than
  P04-D shows the suite's old `files/tests/` paths.
- A Git rename follows the move only when it keeps what the file is (v0.9.0 P07-B). The old side's `unmapped` gap is discharged by the
  new path's routes only for the same classification (`selection.classification`: test, test support, gate, developer tool, production
  source, static) and, for code, only by tests: source renamed into a test module or a test helper, or into a document that is
  statically checked, keeps its gap, with why. A deleted test's functions are never discharged by the new path running.
- Production source (`src/act`) runs the reviewed feature tests of `coverage.json` that name it plus the test modules that import
  it themselves (one hop), within `changed.max_routed_modules` (40). The correspondence is the import, not the name: the whole
  reverse closure reaches 197 or more of the 330 test modules (median 317) from every module and discriminates nothing, `src/act/x/y.py` and
  `tests/x/test_y*.py` agree for 18 of 166 modules, while a module is imported by 11 test modules at the median and by more than
  40 only for nine hubs (the launcher, the job and output layers, the process and FFmpeg utilities), which run their reviewed tests
  only. Every production change **owes `component:<id>`** for each tool it serves, spelled as `--mode regression --component <id>`
  accepts it (`mp3`, not the coverage tool name `mp3-tool`): what reaches the module through other modules is owed, never dropped.
  A source no reviewed test names is a gap (even when tests import it), so is a tool without a component of its own. A heavyweight
  test reached only because it imports a changed module is the qualification obligation the classifier names, not a gap; a test
  that itself changed and cannot run here is a gap.
- Collection and test infrastructure every test depends on (`changed.suite_wide`: `conftest.py`, `pytest.ini`, the routine
  guard and the helpers every test loads) selects representative controls and stays INCOMPLETE by design until a broader run is
  made.
- Documents and configuration run static checks; `README.md`, the launchers and the environment manifests list the archive or
  qualification evidence they owe. An unknown path is a gap, never a pass. `scripts/` is one directory route to the layout
  canary: a legacy folder reappearing is the only thing a path there can mean.

Exit codes: 0 PASS for the requested scope, 1 FAIL, 2 BLOCKED, 3 NOT RUN or incomplete, 64 invalid invocation, 130
interrupted (Ctrl-C); on POSIX also 143 interrupted by SIGTERM and 129 by SIGHUP (128 plus the signal's number).

**Interruptions (v0.9.0 P04-E2).** Ctrl-C, and on POSIX SIGTERM and SIGHUP, stop a run the same way: the supervised stage's
tree is stopped (TERM, then KILL after `kill_wait_seconds`), the run is INCOMPLETE with lifecycle `interrupted` and reason
`interrupted (KeyboardInterrupt)`, `(SIGTERM)` or `(SIGHUP)`, its partial logs are kept and so is its scratch
(`--audit-scratch` lists it as abandoned once the gate has ended). Before P04-E2 SIGTERM and SIGHUP ended a POSIX gate at
once and its stage's process group, a session of its own, worked on. A second SIGTERM or SIGHUP while a stop is under way,
or after the result is sealed, is noted in `verify.log` and ignored, so the stop and the record finish; a second Ctrl-C
behaves as it always has. The handlers are the gate's only while a run executes on the main thread. **SIGKILL** cannot be
handled by any process: a gate killed that way still leaves its POSIX stage's process group running (Windows: the
kill-on-close Job ends it). A stage process that is itself running a gate in-process (the gate's own self-tests) takes the
stop's TERM as an interruption of that inner run, so stopping such a stage can take until the KILL.

**Start a gate in the foreground.** A command started as a background job (`&`, `nohup`, a wrapper script) from a non-interactive shell inherits an *ignored* SIGINT on POSIX, so
the gate and its pytest never see Ctrl-C and the three tests that send one fail (`test_a_signalled_gate_stops_its_tree_records_the_interruption_and_spares_a_stranger[SIGINT]`,
`test_an_interrupted_run_stops_its_child_and_is_recorded_as_incomplete`, `test_a_signal_arriving_while_the_tree_is_stopped_never_cuts_the_stop_short[SIGINT]`; the SIGTERM
variants pass). That is a launch artifact, not a gate or application defect: run the same selection in the foreground (or restore the default SIGINT disposition before
starting it) and keep the failed record. Observed on macOS in v0.9.0 P07-D (`…230736_regression_8380` FAIL as a background job, `…231746_regression_37f8` PASS in the foreground).

## What a PASS requires

Each stage runs under `helpers/winproc.py` `run_supervised`: a stage deadline and stall limit, a Windows kill-on-close Job
(macOS: a process group), the owned tree stopped at the end, and any remaining or surviving owned process reported as a
`cleanup` FAIL. Ordinary pytest starts as `python -u -s -m pytest` in a scrubbed environment: no `PYTHONPATH`,
`PYTHONHOME`, `PYTHONSTARTUP`, `PYTHONINSPECT`, `PYTHONUSERBASE`, user site, `PYTEST_*` overrides, real-engine opt-ins or
destination overrides (R3-01: the stage's interpreter starts clean). A pytest stage passes only when its exit status, its
JUnit report and the session probe (token, pid, collected, deselected and executed items) agree; a session whose initial
collection does not reconcile with what it kept and deselected fails. After a passing run, `requested-scope` reconciles
every requested item with the node ids that actually executed: a missing requested node never passes on a guard alone.
A skip must match its platform rule's reason and stay within the rule's count. A rule with `nodeids` also
requires an exact match to one of those pytest node IDs. The exact darwin
rule `windows-dialog-containment` (v0.8.2 Phase 9, owner-approved) covers the nine Windows-native tests of
`test_dialog_containment.py`; its two portable checks run on macOS and are not excused.
The owner-approved Darwin rule `work-area-process-creation-time-windows-only` covers exactly two stale uv
scratch tests that need Windows process creation times, with a two-event limit. ACT72-076 remains open.
Since v0.8.2 Revision 51 every Darwin rule is exact: the whole macOS partition was run module by module (Review,
"Revision 51"), each rule's `nodeids` are the node ids it matched in that inventory and its `max` is their count, with no
headroom. A new macOS skip therefore fails the run until its rule names it; a Windows-only test must say so in its reason
and be added to its rule by node id, never by widening a pattern.
[Disposition and exact IDs](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-windows-routine-closeout-revision-44).
Unexpected skips, a timeout, a stall, an interruption or a missing stage outcome are visible non-passing results. Each run
records platform, interpreter, command, plan, candidate identity, results and cleanup in its own folder under `outputs/`.

## The routine guard

`tests/conftest.py` installs `tests/support/routine_effects.py` before any test module is imported, in every pytest
process of this checkout (gate stage or direct run). The guard is self-contained in `tests/support/` (v0.9.0 P07-A): the
marker contract it enforces is its sibling `routine_context.py`, the one authority of the marker, the effects and the
entrypoint checks, and nothing of the gate folder is needed to install it. The gate, its adapters, the scaling and
qualification programs and the developer tools load that same file by path:

- **Marker.** `ACT_VERIFY_CONTEXT=routine` is set in the process environment, so every ordinary child inherits it. The
  maintained heavyweight entrypoints check it themselves and refuse (`tests/support/routine_context.py`
  `refuse_under_routine` in their `__main__`, `check_operation` inside the callables that start real work: the gate's
  acceptance and scenario stages, the scaling programs, the native adapters, the real test drivers). The check is in their
  own bytes, so a copy anywhere refuses as the original does.
- **Developer tools (v0.9.0 P04-E3).** The two tools P04-E moved into `files/dev-tools/` refuse themselves too:
  `release.py` (`release-build`) and `generate_voice_samples.py` (`real-engine`, `external-network`) call
  `refuse_under_routine` first in their `__main__` (`--help` stays usable; a `-h`/`--help` after a standalone `--` is
  an ordinary argument, not a help request, and is refused, P04-E5), and the packager's imported build and
  promotion may write only inside the session's disposable roots (`check_disposable_operation`; a build judges its
  `candidates/` staging folder too, so a link there cannot lead it out, P04-E5), so a routine process
  can never build into or promote within the real `files/releases`. The folder's other programs are classified
  `refused` in the entrypoint table but do not check the marker themselves (the self-guard contract still exempts them,
  as before P04-E); the samples tool's in-process synthesis stays under the audit hook below.
- **Scrub.** `ACT_*_REAL` opt-ins and the destination overrides `ACT_P2_EVIDENCE`, `ACT_XHE_PROOF_APPLE_CAF`,
  `ACT_MAC_FFMPEG` are removed.
- **In-process refusals** (one audit hook): a non-loopback network connection or lookup, a model library reading a weight
  file outside the session's basetemp, resolving a native input function outside the gate's input adapter, `os.startfile`.
- **One real-engine skip is unreachable (v0.9.0 P02-D).** `test_omnivoice_phase1.py::test_real_clone_proof` decides its
  skip at collection, where nothing is admitted, so no mode executes it, a full run included. Its skip is evidence of
  nothing; native synthesis is owed at plan P03-D, P08 and P09.
- **The 12 real-Kokoro tests run in a full run (v0.9.0 P04-B/C-R5-A2, owner-approved restricted route).**
  `test_macos_p2_kokoro_real.py` decides each node's skip at test time, in its first fixture, before any fixture that checks
  readiness, starts a worker or a window, or loads a model: not granted `real-engine` (every run but a full run), it
  skips with nothing refused (`kokoro-p2-real-opt-in`, max 12). Granted, it requires this checkout's own Kokoro: its
  engine environment READY (`kokoro_env.assess`, spaCy's pinned English model in it) and the pinned model and voices
  READY, read only; anything else FAILS the node, never skips it. The six KX nodes declare `real-app-launch` too and start
  the real window through the registered driver. Offline: the routine audit hook covers the pytest process only, not the
  engine worker or any child; the worker loads only the verified local files, and a separate network-denied run
  (`sandbox-exec`) of the same worker route is the evidence that it needs no network (Handoff, R5-A2). No acquisition,
  install or download happens in any of them.
- **The sealed `e12e` readback test is retired (owner decision D-90-6).** `test_r3_privacy.py` read that run from
  `outputs/`, which no longer holds it, so a Windows full run recorded its skip as unexpected. The run is not recreated.
  v0.9.0 P04-F5 retired that one test and its macOS allowance (`local-fixture-absent`, 8 -> 7). The reader is pinned on a
  synthetic sealed run instead (`test_a_reader_that_brings_no_environment_cannot_read_current`): a privacy problem reads
  stale without changing the recorded status, and reading alters nothing in the run folder. No test asserts that the
  historical run itself stayed readable.
- **Declared boundaries.** A test calls `routine_effects.require(effect, ...)` immediately before real heavyweight work;
  `admitted()` is False everywhere except inside a test of a pytest session `verify.py` granted, whose own module declares
  that effect for it in `ACT_EFFECTS`. `verify.py` sets `ACT_VERIFY_GRANTED_EFFECTS` on two stages alone and scrubs it
  from every other: a full run's pytest stage (v0.9.0 P01-A), and a qualification scenario whose policy names
  `pytest_nodes` (v0.9.0 D-90-1-R1, "Closing the application during work" below). Collection and imports get nothing.
  Routine plans withhold declared tests.
- **The grant is captured once (v0.9.0 P04-B/C-R5-A2).** `install` takes `ACT_VERIFY_GRANTED_EFFECTS` out of the
  environment into the process; `admitted()` reads only that captured grant, so a variable set later expands nothing.
  A child started on this process's own environment while a grant variable is set again, or while a grant-holder
  declaration it did not publish is set, is refused (the variable is taken out first), so the test that set it fails.
- **Registered drivers (v0.9.0 P04-B/C-R5-A, D-R4-7; corrected in R5-A2).** The grant holds in its own pytest process
  only, and the marker reaches every child, so a real test driver refused itself in every route, a full run included. A
  granted test may now start the one registered driver of its effect as its own direct child (`tests/support/routine_context.py`
  `ADMISSIBLE_DRIVERS`: `tests/support/macos_gui_driver.py`, `real-app-launch`).
  - **Holder.** A pytest process granted an admissible effect publishes `ACT_VERIFY_GRANT_HOLDER=<its pid>:<those
    effects>` at installation, and nothing more; every other routine process drops an inherited declaration, and the gate
    scrubs it from every stage. It grants nothing by itself.
  - **Issue.** `routine_effects.admit_child(effect, driver, tmp_path)` refuses unless `require` admits that effect for that
    very test. It writes a one-time admission into the test's disposable folder, naming the marked checkout's own driver,
    the effect, a random token and the issuing process.
  - **Consume.** The driver's own `refuse_under_routine` admits it only as the direct child of a parent that declares
    itself the holder of that effect and issued the admission, within `ADMISSION_TTL_S` (120 s, never dated ahead). It
    then claims the token: an exclusive `mkdir` of `act-admission-claims/<token>` in the session's first disposable root.
    Of contenders racing for one token exactly one creates it, and a copy of the record anywhere is the same token, so
    one admission starts one driver. (On APFS two simultaneous `unlink`s of one file both report success, so the file's
    removal could not be the claim: R5-A1.) The driver then drops the holder declaration from its own environment.
  - The marker stays on, so everything the driver starts is routine; the grant itself is never passed on, and nothing
    else is admitted. Controls: `test_routine_guard.py` (a genuinely granted nested session, forged, copied, raced,
    expired, misdirected and mutated admissions; inert stand-ins only).
  - **Limits.** This is accident prevention, not authentication. A process that writes the holder declaration and a
    record for its own child on purpose, or a test of a granted session that writes a record by hand for its own direct
    child, is outside it; so is anything that replaces its child's environment (below).
- **Refusals fail.** A refusal raises `EffectRefused`; `conftest.py` fails the test that caused it even if the test
  caught it, and fails the session. `expected_refusals(effect)` marks a synthetic negative control's own refusals as
  expected; it grants nothing.
- **Synthetic gate fixtures.** A disposable tree inside the session's basetemp, declared in `act-synthetic-fixture.json`,
  may run its own copy of `verify.py` and start that tree's stand-ins (`tests/support/routine_recipes/`). A real runner copied
  there still refuses itself. The scripted acceptance stand-in creates every journey folder exclusively under a non-linked
  evidence folder and accepts only plain identifiers (R3-02).

Not covered, by design: a test that gives its child a replacement environment without the marker, native code, a shell
program's internals, a hostile process. Child processes are not intercepted, bootstrapped or accounted one by one: a test
asserts its own child's behaviour (exit codes, cancellation, cleanup), and the gate supervises the stage's whole tree.

## Heavyweight runs (v0.9.0 P01-A)

Under routine verification (`ACT_VERIFY_CONTEXT=routine`) every heavyweight root and operation refuses itself. Outside it,
`--mode full`, `--mode qualification --scenario`, native GUI journeys, the scaling programs and the real-engine test
drivers are **deliberate agent runs**: an agent starts one when it is the proportionate check (`AGENTS.md` §5), supervises
it to the end and reports it honestly. There is no admission prompt, no control directory and no owner console step.

Still needed first, because they are consequential actions and not verification steps: the owner's consent for network
downloads, installs or repairs against a real environment, deleting data, and release publication (`AGENTS.md` §2).
Native journeys drive real input on the desktop and scaling runs load the machine: start them only on a quiet machine,
never while the owner's application or work is running from the checkout, and never disturb the owner's application.
Printing any plan is always allowed.

`tts.kokoro-local` (Revision 50) is applicable only when the candidate itself could synthesize: its own managed
`.venv-engines/kokoro` READY by `shared.kokoro_env.assess`, the pinned model and Heart voice READY by
`tts.model_assets.assess`, and spaCy's English model ready in that environment. An isolated `-I -B` child asks the
candidate's own production modules; nothing is loaded, written or downloaded. A `kokoro` package in the gate's interpreter
or the base `.venv` never counts.

Real installation, repair and local-engine synthesis are no longer gate scenarios: a native check of an extracted copy
owes them before the v0.9.0 release (plan P03-D, P08, P09; `coverage.json` issue ACT72-082).

Routine scenario fixtures run a declared, byte-matching recipe at one of the two exact Windows runner paths. The recipe
records its actual arguments for the Edge routing cases and the M4B scaling case; their BLOCKED reasons come from test
data. Separate controls verify gate and direct-entry refusal of copied real runners.

## Closing the application during work (v0.9.0 D-90-1-R1)

The heavy nodes of `test_close_during_work.py` (Windows) and `test_macos_close_during_work.py` (macOS) start the real
application, so routine verification refuses them. Run them with:

```
env\.venv\Scripts\python.exe files/dev-work/verification-gate/verify.py --mode qualification --scenario close-during-work
env/.venv/bin/python files/dev-work/verification-gate/verify.py --mode qualification --platform macos --scenario macos-close-during-work
```

- **What runs:** exactly the scenario's `pytest_nodes`, as an ordinary pytest session with this checkout's `conftest.py`
  and routine guard, started by `qualification/close_during_work.py`. The gate grants the scenario's effects to that stage
  alone; the runner started any other way is BLOCKED, and under routine verification it refuses.
- **Admission:** a logged-in desktop and the acceptance runner's desktop lease; start it only on a quiet machine
  ("Heavyweight runs" above). Application windows appear for about a minute.
- **Evidence:** `outputs/<run>/qualification/`: `verdict.json` with one check per node id, `pytest.xml`, `pytest.log`,
  `identity.json`, and under `evidence/` each arm's `facts.json`, status lines, standard error and forced-collection record,
  kept on every path, a session that timed out (30 minutes) or was interrupted included (D-90-1-R2). Such a session is
  FAIL, never PASS. A record that cannot be copied is named in `progress.log` with the reason, and the runner's own scratch
  is then retained, its path logged, rather than removed (D-90-1-R3); the gate's scratch rule decides the rest (kept after a
  run that is not a PASS). Such a run cannot pass (D-90-1-R4): it gets the failing check "evidence: every arm's record was
  kept", because the runner's scratch lies inside the gate's and a PASS removed it with the uncopied record. A run whose
  records were all kept has exactly the checks it had before.
- **What it is not:** a person's click. Windows posts `WM_CLOSE` from outside; macOS runs the red button's command inside
  the process, or has macOS deliver an application Quit from outside. The native shutdown journeys stay registered.

## Privacy and evidence identity

- **D-5 local-only paths** (`verification.json` `changed.local_only`: `.ai/`, `AI-WORKSPACE.md`, `AGENTS.md`, `CLAUDE.md`,
  `.claude/`, `.codex/`, `scripts/project-status.py`, `files/run-temp/`) are filtered out before any read, hash, rename
  detection or diagnostic. A tracked local-only path, or an in-scope path through a link, stops the run (`privacy`
  BLOCKED) with a count only; names are never written. `.codex/` was added on 2026-11-27 (R3-04).
- **Candidate identity.** Every run records HEAD, the tree fingerprint by digest class and the environment, compared at
  start and finish; a source edit during the run is not a PASS. Routine evidence never qualifies a different commit
  automatically; `--status --require-current` says `exact`, `docs-only` or `stale`.
- **Documentation does not invalidate executable evidence.** `md-instructions/`, `files/plans/`, `files/release-history/`,
  `README.md`, this `GATE.md` and the review summaries once in `files/codex-summary-for-remote-access/` (deleted by the owner) are the
  `docs` digest class: publishing a report or editing this policy text makes a run `docs-only`, never `stale` (R3 evidence
  finding).

## Commands

Run from the repository root with the checkout's own developer interpreter (`env\.venv\Scripts\python.exe`; macOS
`env/.venv/bin/python`; since v0.9.0 P03-C/P03-D the environments live under `env/`, and an earlier top-level `.venv` is
never used).

| Command | What it does |
|---|---|
| `verify.py --mode quick` | Static checks and the import smoke. |
| `verify.py --mode focused --test tests/<area>/test_x.py [--test tests/<area>/test_y.py::test_name]` | The routine gate run of named tests. |
| `verify.py --mode focused --feature ACT.X.Y` | A feature's routine tests. |
| `verify.py --mode changed [--base REV]` | What the current change owes, run. Use `--plan` first to see gaps. |
| `verify.py --mode regression --component <id>` | A reviewed component set. |
| `verify.py --mode <any> ... --plan` | Prints the execution plan; runs and writes nothing. |
| `verify.py --status <run> [--require-current]` | Reads a finished run back, read-only. |
| `verify.py --audit-scratch` | Lists the scratch root's children; changes nothing. |
| `python -m pytest -c tests/pytest.ini tests/<area>/test_x.py -q -p no:cacheprovider --basetemp files/run-temp/<short>` | A direct targeted run (rules below). |
| `env\.venv\Scripts\ruff.exe check --config env/pyproject.toml src tests files/dev-tools files/dev-work/verification-gate` | Lint (v0.9.0 P07-B; macOS `env/.venv/bin/ruff`). Read-only; not a gate mode (below). |

**Direct pytest.** Allowed for every module, from the repository root, naming the tests so `tests/pytest.ini` and
`tests/conftest.py` load (never `--noconftest`, never `-p no:` a repository plugin). Since v0.9.0 P04-D the suite is
`tests/` (area folders mirroring `src/act`, plus `verification/` and `repository/`; helpers in `tests/support/`) and its one
configuration is `tests/pytest.ini`: its folder is pytest's rootdir, so pytest prints `core/test_x.py::t` for the test the
gate, its policy and its records name `tests/core/test_x.py::t`. The gate runs every pytest stage with `-c tests/pytest.ini`
and reads the session probe and JUnit report back under `tests/`. The routine guard is active; a direct run is a developer check, the
gate run is the verification evidence. Keep the basetemp short and outside the repository tree when a test builds Git
fixtures; otherwise under `files/run-temp/`. Include `test_application_source_boundary.py` when application
source changed. Count results from pytest's own summary or JUnit XML, never from a pipeline's exit code.

**Ruff (v0.9.0 P07-B).** A pinned, developer-only linter: `ruff==0.17.8` in the `dev` group of `env/pyproject.toml`, installed by the developer profile
(`bootstrap --profile dev`, the same re-sync the Briefing's package workflow ends with) and never by a user profile, a release archive's environment or the
repair cache. Its one configuration is the `[tool.ruff]` table of that same file; the command above names it (`--config` is required: nothing above these folders
configures Ruff, and `--config` keeps a user-level file from applying) and the four folders that hold every tracked Python file. The first gate is conservative:
stable rules that find a real defect (undefined names, bare `except`, comparisons with `None`, `%`/`.format()` mistakes, misplaced `break`/`return`, Pylint's
error rules, most of Bugbear) and that pass on the tree as adopted, so a finding is a new finding. It is not a gate mode, adds no check to `quick`, `focused`, `changed`
or `regression`, never formats and never fixes (no `ruff format`, no `--fix`); `tests/runtime/test_uv_provisioning.py` section H holds the pin, the lock, the
configuration and, where Ruff is installed, that the command passes the tree and finds representative defects. The inclusion guard holds that **every tracked Python
file is included**. Which further Python files inside the four target folders are linted is Ruff's own decision under the configured excludes and Ruff's defaults (including its
respect for `.gitignore`), and the guard asserts none of it. Measured on macOS (2026-12-19): the command listed exactly the 638 tracked files and did not list the 1,242 ignored Python files under the gate's
`outputs/`; an eligible untracked file inside the folders may be linted. A rule with historical findings stays unselected
until they are cleared: the backlog and its counts are in the plan's P07-B record (16.65). Promote one rule at a time, never with a blanket ignore or a file-wide
`# ruff: noqa`; an inline `# noqa: CODE - reason` is for one line and names why.

## Known limitations

- The gate needs the checkout's own real developer environment, `env/.venv` (the top-level `.venv` of earlier versions is never used); a junction is refused by design. Real-environment work ran in
  `C:\ACT-Dev` (D-1) until 2026-12-02; it now runs in the canonical checkout of each device (`AGENTS.md` §10), which has the dev
  profile. The admission control directory was never initialized on HOME-PC and the mechanism is retired (P01-A).
- **Tool places (v0.9.0 P03-B).** The app's pinned uv, managed CPython and package cache moved to `env/uv`,
  `env/python` and `env/cache` (`src/act/runtime/env/env_paths.py` since P04-B/C). Both canonical checkouts have them since P03-D, so the `deps` check
  finds the pinned uv.
- **Environment places (v0.9.0 P03-C).** The app's environments are `env/.venv` and `env/.venv-engines/<engine>`
  (`src/act/runtime/env/env_paths.py`). Both canonical checkouts have them since P03-D, and the developer
  interpreter is `env/.venv`; an earlier top-level `.venv`, where one is still on disk, is used by neither the app nor the gate. The session guard watches `env/` (one level), the new environments' markers and stamps
  and, once per session, `env/python` (its own standard library's first-import bytecode excused, nothing else); a test
  that takes the real checkout's environment lease fails. (Switching the developer interpreter to `env/` was P03-D's, done.)
- **Development environment (v0.8.2 Phase 4).** The checkout's developer environment, `env/.venv` (the top-level `.venv` before v0.9.0 P03-C), is uv's, built on the managed CPython 3.12.15 in
  `env/python` (`files/runtime-data/uv/python` before v0.9.0 P03-B) with the **dev** profile: `python src/act/runtime/bootstrap/__main__.py --profile dev` (`scripts/shared/bootstrap.py` before P04-B/C) records the
  choice (it is never inferred from pytest) and every later sync keeps it. The gate's one pytest pin is the `dev` dependency
  group of the base `env/pyproject.toml` (`verify.py` `_pinned_pytest`, the interpreter preflight). Since v0.8.2 Phase 5C the
  `deps` check holds every uv project (the base's in `env/` and each registered engine's under `env/projects/`) to exact pins and
  runs `uv lock --check --offline` through the copy's own uv. Since v0.9.0 P04-E3 those uv processes get a fresh, empty
  private cache inside the check's own uv operation folder (`env/uv/t/<id>/cache`, removed with it; a killed check's is
  cleared like any gone operation's), never the copy's package cache `env/cache/uv`: on an interpreter-cache miss (after
  an OS update re-keys it; HOME-PC's cache holds such entries from 2026-12-09 and 2026-12-11) uv wrote there, and the
  session guard failed focused `3c29` for it. The check needs no package from a cache and passes offline from an empty
  one; setup and repair keep `env/cache/uv`. Since Phase 6 there is no switch for it: only a tree that
  declares itself a synthetic gate fixture (`tests/support/routine_context.py`), which has no uv, reports the check as not run;
  a real checkout always runs it. The frozen v0.8.1 requirement files are retired; `tests/runtime/test_dependency_locks.py`
  pins each project's qualified set (count and digest per platform) and the app's own lock reader against an independent
  walk. The workflow for changing a package is in `md-instructions/Briefing.md` (§4, Developer workflows). Since 5C this checkout's `.venv` carries no Kokoro and since 5D
  no Chatterbox Turbo (re-sync with `--profile dev` after a lock change). (Chatterbox Turbo, its engine project and its real-wheel
  contract tests were removed in v0.9.0 P01-D.) `C:\ACT-Dev` was migrated through the repair transaction on
  2026-11-27 (Handoff, Phase 4). macOS (Phase 4 macOS acceptance): a new uv dev environment
  (`cpython-3.12.15-macos-aarch64-none`) runs quick and focused gate runs; `conftest.py` excuses that interpreter's own first-import
  standard-library bytecode (`lib/python3.12`, tag from `lib/libpython3.12.dylib`) as it does on Windows. The macOS real-uv stage 0 test
  needs the pinned uv and CPython archives in `files/temp/bootstrap/` (policy `macos-pinned-archives-not-downloaded`).
- A changed plan that touches suite-wide test infrastructure (`changed.suite_wide`: `conftest.py`, `pytest.ini`, the routine
  guard, the helpers every test loads) selects representative controls and records a gap: it is INCOMPLETE by design and owes
  a component regression or named focused runs.
- Native macOS verification of the simplified routine path ran in Phase 3B (2026-11-27, HOME-MacOS): marker inheritance,
  stall and total-timeout supervision of the stage's process group, canonical routing on case-insensitive APFS and stage/JUnit
  reporting pass. Three defects found there (Phase 3B report §7) are **corrected in v0.8.2 Phase 4, Windows-verified and
  confirmed natively on HOME-MacOS** (Phase 4 macOS acceptance, 2026-11-27): **D1** Darwin answers `killpg` with EPERM while a killed group is exiting;
  `helpers/winproc.py` now treats `PermissionError` like `ProcessLookupError` around both `killpg` calls and polls
  `_group_alive` up to `kill_wait` before recording POSIX survivors (so no false `cleanup` FAIL and no raise before
  `results.json`). **D2** the exit-code verdict contract test plants the Windows-only `m4b-scaling` qualification and is now
  marked Windows-only (test portability). **D3** `helpers/scratch.py` had no POSIX process creation time; on POSIX an owner
  is now alive unless `kill(pid, 0)` says the process is gone (a reused pid errs towards "alive", never towards cleaning an
  active run's scratch). Native re-check: the ten Phase 3B selectors PASS with `cleanup` PASS (run
  `2026-11-27_192555_focused_5673`; D2's nine parameters skip by a policy-named reason) and `--audit-scratch` taken during that run lists
  it `active`.

## Approved scratch exception

`%TEMP%\act-gate` is the one owner-approved exception to repository-only scratch (2026-11-06, Decisions.md, v0.7.2 Phase
3). It covers gate-run children only: each carries `act-gate-owner.json` naming its run and process, and
`helpers/scratch.py` keeps the owner's conditions (only identified ACT scratch is created or cleaned, never another
application's files or an active run's, failed-run diagnostics copied into repository evidence, no general TEMP sweep).
Direct pytest runs do not use it. The exception is not widened by this policy.

## Retention and cleanup (v0.8.2 Phase 2)

Simple rules, applied by hand; nothing deletes historical evidence automatically and there is no cleanup service.

- **Own work.** Every agent removes its own disposable work (direct-run basetemps, probes, review bundles no longer needed)
  before it stops, and reports what it kept, what it removed and the space freed. The gate already removes its own
  `%TEMP%\act-gate` scratch after a clean run; `--audit-scratch` lists what is left there and changes nothing.
- **Gate evidence.** `outputs/` run folders (and any historical guarded basetemps left under
  `files/dev-work/p05b-stage4c/`) are kept while a permanent document, the plan or a review cites them, and the newest run
  of each mode is always kept. Any other run folder is eligible for manual removal after 7 days. Soft budget: 2 GiB for
  those folders together; over budget, report it at the checkpoint and remove only eligible folders of finished runs.
- **Never removed by an agent:** `dist/`, `files/releases/`, `files/Archives/`, `.venv/`, `.venv-engines/`, `env/.venv/`,
  `env/.venv-engines/`, `env/python/`, `env/uv/`, `env/cache/`, `files/runtime-data/`, `files/bin/`, user data and
  outputs, `files/test-files/`, the old worktree `files/dev-work/wt082` and the owner's listening evidence, another agent's
  scratch, an unknown path, an unreadable (ACL-locked) folder, a link or junction target. Unknown or unreadable means leave
  it and report it.
- **External locations.** Never create `C:\t\` scratch or another external basetemp without approval. The historical
  `C:\t\` folders (D-2) and the ACL-locked folders (D-3) wait for the owner. Check free disk space before an expensive run.

Phase 2 removed the four obsolete `files/dev-tools/*` programs that nothing imports; the other 13 the entrypoint table calls
obsolete stay, because a maintained tool or a test that runs production code imports them.

Still open from earlier phases: `coverage.require_reviewed_inventory` (a full-run requirement). The `source_review`
stamps were retired in v0.9.0 P01-A; `inventory.py check` still requires every application source file to be named by a
feature. (`scripts/requirements.txt`, whose comment named the retired gate path, went in Phase 6.)

Consumers of the five-document contract: `verify.py` `CANONICAL_DOCS` and `check_doc_names`;
`tests/repository/test_repository_contract.py`; `tests/core/test_plan3_boundaries.py`; the synthetic tree of
`tests/verification/test_verification_gate_contract.py`; `tests/verification/test_verify_evidence.py`; Briefing's contract paragraph.

## History (v0.8.2; superseded where it names retired mechanisms)

Everything below records v0.8.2 checkpoints as they stood. The admission, exact Windows scenario contracts, offline
boundary and guarded runner it describes were retired in v0.9.0 P01-A; the record is kept, not current instruction.

Phases 4 to 7 are accepted on both platforms; Phase 8 is done on Windows (2026-11-29: the owed packaging run `5967` PASS; no
native proof needed the gate's heavyweight path, so 1A-2 stays unbuilt) and natively on macOS (2026-11-29: focused `000f` and `e81a`
PASS, the failed `1686` and `0a52` kept; `test_macos_p2_kokoro_real.py` was withheld as real-engine and proved by native drivers
instead, still without the heavyweight path), and its final Windows follow-up is done (2026-11-29: focused `70a1`, `071d` and `92f5`
PASS, the failed `8c0d` kept, quick `3dce` PASS; native proofs again from disposable drivers outside the heavyweight path). The short macOS
regression of `6fd54b7` is done (2026-11-29: focused `8571` and `61dd` PASS, the failed `df8a` and `59a8` kept, quick `72bc` and
`04db` PASS). Phase 9A's review is final. Independent Phase 9B-1 routine verification accepted the Windows worker correction and
narrow adapter checks. Phase 9B-1F implementation (2026-11-29, agent-reported: focused `23e8`, `a1ad`, `647f` PASS, the failed
`6a03` and `3745` kept, quick `639b` PASS) judges `fresh-windows` and `optional-engines` by exact contracts at the gate and for
retained evidence, attributes B's stop to its own operation, routes and proves Scenario C, and holds the optional engines' exact files by
content; both scenarios are BLOCKED until an owner-approved per-run offline boundary exists. The
Phase 9B-1 independent record (`files/plans/ACT-v0.8.2-Phase9A-Review.md`, "Phase 9B-1 independent re-verification"; named
as a path, not a relative link, so the synthetic gate trees that copy this folder resolve every link they hold) gives the exact requirements for the separate Phase 9B-2 admission
checkpoint and the later native scenarios. See the plan's "Verification simplification"
amendment for the consolidated checkpoint dispositions.

Independent Phase 9B-1F review (plan Revision 28) rejects contradictory PASS evidence that the current gate still accepts. The bounded parsing and path fixes have focused regression evidence. Both Windows scenarios remain BLOCKED. The AppContainer direction is approved for a separately assigned inert experiment. Native enforcement and qualification remain unverified. See the independent review by path above.

Phase 9B-1S (plan Revision 29, 2026-11-30, agent-reported, awaiting Codex's re-verification): each exact contract names a semantic identity and `runstore.exact_scenario_problems` applies `helpers/scenario_semantics.validate` to the retained facts in both acceptance paths; the scoped production stop is operation-bound (`bootstrap.SCOPED_STOP_EXIT_CODE`); Scenario C's cache miss and recovery are proved in order and by state; optional-engines keeps both content readings; `runstore._quick_problems` reads a sealed quick PASS from its own static checks. Evidence: focused `aba6` and `b681` PASS (`26ab` RED and `3bdb` FAIL kept), quick `24a0` PASS. Both Windows scenarios remain BLOCKED; 9B-1F-B2 and the boundary lifecycle are owed. See the Phase 9A review by path above ("Phase 9B-1S implementation dispositions").

Independent Phase 9B-1S review (Revision 30) withheld source and routine baseline acceptance over scoped descendant ownership and the protected identity and path defects. The original contradictions were refused. The quick reader requires the fixed static plan, and the corrected Scenario C headless controls passed. Both Windows scenarios remain BLOCKED. See the Phase 9A review by path above ("Phase 9B-1S independent re-verification").

Phase 9B-1T (plan Revision 31, 2026-11-30, agent-reported; Codex's re-verification withheld acceptance, Revision 32): `fresh-windows/2` requires the stopped sync's ownership proved before it executed (created suspended in an operation Job Object that permits no breakaway, proved a member, then resumed) and that job terminated, empty by its own accounting and released; the scoped stop never acts on unproved ownership. `optional-engines/2` names an expectation (`optional-engines-assets/1`): before the scenario starts, and only from a working tree that is exactly its commit, `check_scenario` runs the runner's `--expected-assets` derivation from the candidate's production metadata, binds it to HEAD, tree, policy and semantic identity (`candidate_expectation`) and records it in `qualification.contract.expectation`; without one the scenario is BLOCKED and never started. Both acceptance paths require it bound to the run (`runstore.expectation_problems`) and compare every observed asset with it. Protected readings hold every folder they walk. Both Windows scenarios remain BLOCKED. See the Phase 9A review by path above ("Phase 9B-1T implementation disposition").

Phase 9B-1U (plan Revision 33, 2026-11-30, agent-reported, awaiting Codex's re-verification): `fresh-windows/3` also requires the operation job's evidence to be complete and free of contradiction: no termination error beside success, lifetime accounting, a release checked against the kernel's `CloseHandle` answer and no unresolved cleanup. `optional-engines/3` requires a complete expectation proved to come from the candidate's committed source: `candidate_expectation` holds the effective policy to the committed one, extracts the derivation's scopes blob by blob from the candidate's Git tree into the run's scratch (`helpers/candidate_source.py`) and runs the extracted `helpers/derive_expectation.py` there under `-I -S -B -X pycache_prefix=<an empty folder>` with the gate's own site-packages named explicitly; its report must account for every module, read, open, third-party import and effect. Before the runner is supervised, `check_scenario` applies `runstore.expectation_problems` (complete content and a proved derivation, the same rule the sealed reader applies) and checks the candidate again for drift (`candidate_drift`); otherwise BLOCKED. `/1` and `/2` records stay as sealed and ineligible. Both Windows scenarios remain BLOCKED. See the Phase 9A review by path above ("Phase 9B-1U implementation disposition").

Independent Phase 9B-1T re-verification (Revision 32) withheld acceptance pending checked operation release and cleanup evidence, held receipt and model-record reads throughout the qualification proof, and exact derivation source and complete expectation before launch. Bounded current-code controls verified the owned stop, the directory replacement protection and the substituted-record refusal. Both scenarios remain BLOCKED and native qualification is NOT RUN. See the Phase 9A review by path above ("Phase 9B-1T independent re-verification").

Phase 9B-1U independent closeout (Revision 34) accepts the three source and routine contracts. Fresh-windows/4 requires coherent checked release and refusal evidence. Optional-engines/4 binds the executed driver and consumed metadata to committed blobs before launch. The qualification performs bounded held readiness reads and leaves model and reference content to the approved held reading stages. The public reader judges /1 through /3 under their original rules and current qualification requires /4. Both Windows scenarios remain BLOCKED and native qualification is NOT RUN. See the Phase 9A review by path above ("Phase 9B-1U independent closeout").

Phase 9B-2 (plan Revision 35, 2026-11-30, agent-reported, awaiting Codex's independent verification; finding 9A-07 is not marked resolved): the reduced heavyweight admission above is built (A5-W, A6-R). No heavyweight attempt was made and the production control directory is not initialized. Both Windows scenarios remain BLOCKED, macOS admission is BLOCKED and native qualification is NOT RUN. See the Phase 9A review by path above ("Phase 9B-2 implementation disposition").

Phase 9 macOS routine remediation (plan Revision 38, 2026-11-30, agent-run on HOME-MacOS, awaiting Codex's independent review; 9A-03 is not marked resolved): the dialog-containment module collects on macOS, the own-base fixture follows the uv-managed layout, and two portable contract drifts are corrected (the pre-venv allowlist; `ACT.GATE.ADMISSION`'s macOS standing). The macOS gate ran from an owner-approved offline clone, because the primary macOS checkout's v0.8.1-era environment has no pinned uv. 100 Windows-simulation cases, the 17 M4B continuous-route real-media proofs (FFmpeg build qualification) and one withheld desktop test remain. See the Phase 9A review by path above ("Phase 9 macOS routine remediation disposition").

Phase 9 macOS independent review (Revision 39, 2026-12-01) accepts the collection and fixture corrections at bounded macOS routine scope and closes 9A-05 at native routine scope. The 24 actual Darwin skips match the unchanged rules plus the approved exact nine-node rule. The focused and quick records from the removed clone are historical PASS records, with exact readbacks captured while the clone existed. HOME-PC remains NOT RUN. 9A-03 stays open. [Independent review](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-review-revision-39).

Phase 9 Windows-native follow-up (Revision 40, 2026-12-01) accepts the Revision 38 fixture and policy changes at Windows
routine scope. The exact selection accounted for 399 nodes with 271 passes and 128 approved Windows skips. Neither
Darwin exception applied on Windows. Finding 9A-03 remains open and native qualification remains NOT RUN.
[Windows disposition](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-windows-native-follow-up-revision-40).

Phase 9 macOS routine fixture campaign (Revision 41, 2026-12-01, agent-verified on HOME-MacOS, awaiting Codex's
independent review): 98 of the 100 cases pass after test-only corrections to the Windows-simulating sandbox's native
seams; no skip rule, policy entry or production source changed. Two spaCy interpreter-link variants are BLOCKED for a
planning decision. The run came from the approved offline clone method at a new owned location. Finding 9A-03 remains
open. [Disposition](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-routine-fixture-campaign-revision-41-claude-code-2026-12-01-for-codexs-independent-review).

Phase 9 macOS independent disposition (Revision 42, 2026-12-01): Revision 41's retained seals, candidate blobs,
probe and JUnit independently account for all 98 corrected original cases at macOS routine scope. The literal
focused split is 92 original selectors and 53 adjacent selectors. Six of the 174 additional census passes are in
the sealed focused run, and 24 residual IDs remain open. The approved spaCy ownership correction preserves the two
original node IDs and their Windows skip. Its production change requires separate independent review and the exact
HOME-PC routine selection. The earlier spaCy run remains a historical FAIL. The Revision 42 records candidate
has its own focused and quick runs. [Disposition](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-disposition-and-spacy-ownership-revision-42).
