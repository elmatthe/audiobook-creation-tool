# ACT verification gate — policy and command reference

This is the authoritative ACT-specific verification policy. General verification guidance (the AI Workspace's, kept
local-only) defers to this file; the module docstring and `--help` of `verify.py` describe what each mode *does*, this
file says which of them an agent may *start*. Plan: `files/plans/Developer-Experience-Upgrade.md` (§5 and the
"Verification simplification" amendment of 2026-11-27).

**Status: v0.8.2 verification simplification (2026-11-27).** The gate is an accident-prevention and verification tool for
trusted repository tests and cooperating coding agents. It is not a security sandbox. Phase 1A-1's universal routine
envelope (launch interception, child bootstrapping, per-child effect ledgers, explained-stop accounting, exact fixture
profiles) was retired by owner directive; its R1-R3 review history and FAIL verdicts stay in the record. The routine modes
now execute. Heavyweight work still needs the owner's authorization for each run.

## Modes

| Request | Plan (resolved before anything runs) | Executes |
|---|---|---|
| `--mode quick` | The fixed static checks of `verification.json` `quick.checks`: docnames, docs, doc-links, json-validity, deps, config, import-smoke. | **Yes, routine.** No pytest. |
| `--mode focused --test <id> [...]` | The named selectors plus the required guard. A declared heavyweight node asked for by name, or held by a module asked for whole, is withheld and the plan is INCOMPLETE; a nonexistent module or node is a `missing` gap. | **Yes, routine.** |
| `--mode focused --feature <id> [...]` | The feature's routine tests plus the guard; its journeys, media, qualification and owner checks are listed as obligations, never run. | **Yes, routine.** |
| `--mode changed [--base REV]` | HEAD against staged, unstaged and untracked work (with `--base`, also the committed side since the merge base), routed tests, static checks, guards, gaps and obligations. An unresolved path is a gap: the plan is INCOMPLETE and nothing runs. No relevant change is NOT RUN. | **Yes, routine.** |
| `--mode regression --component <id> [...]` | The reviewed components of `verification.json` `regression.components`, expanded through their features. No unnamed or `all` regression. | **Yes, routine.** |
| `--mode qualification --scenario <name>` | One named scenario (with `--network <policy>` only where the scenario declares it). | Only with the **owner's authorization for that run**. |
| `--mode qualification --journey <id> [...]` | A set of registered native journeys. | No: plan only. |
| `--mode full` | The complete release partition: every journey, the whole ordinary suite, every guarded group, the static gates, the collection partition, the inventory and the self-tests. | Only with the **owner's authorization for that run**. |
| any of the above `--plan` | Resolve and print the plan as JSON; run nothing, write nothing. Exit 3 (2 for another platform). | Data only. |
| `--status`, `--evidence`, `--audit-scratch`, `--help` | Read-only readers. | Data only. |

Refused before anything exists (exit 64): `--mode focused --journey`, an empty or unknown selector, an unknown feature,
component, journey or scenario, `--component` outside regression, `--base` outside changed, qualification with neither or
both of `--scenario` and `--journey`, `--plan` with `--preflight-only`/`--collect-only`.

**Plan status:** COMPLETE, INCOMPLETE (a requested test withheld, an unresolved gap, or only a guard would run), NOT RUN
(nothing relevant), BLOCKED (another native platform). A plan is never a PASS; a plan that is not COMPLETE runs nothing.
Selection (`helpers/execution_plan.py`, `helpers/selection.py`, `helpers/git_changes.py`, `helpers/repo_files.py`) is
unchanged by the simplification: canonical selectors against a no-follow inventory, guarded membership by canonical path,
rename-aware Git change collection, reverse-import routing, gaps instead of widening, and `execution_plan.admit`
re-resolving the plan at the execution boundary.

Exit codes: 0 PASS for the requested scope, 1 FAIL, 2 BLOCKED, 3 NOT RUN or incomplete, 64 invalid invocation, 130
interrupted.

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
requires an exact match to one of those pytest node IDs. The darwin exception for the Windows fresh-install harness
covers ten named tests. The Windows harness checks and native macOS qualification still apply. A second exact darwin
rule, `windows-dialog-containment` (v0.8.2 Phase 9, owner-approved), covers the nine Windows-native tests of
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

`files/tests/conftest.py` installs `files/tests/routine_effects.py` before any test module is imported, in every pytest
process of this checkout (gate stage or direct run):

- **Marker.** `ACT_VERIFY_CONTEXT=routine` is set in the process environment, so every ordinary child inherits it. The
  maintained heavyweight entrypoints check it themselves and refuse (`helpers/routine_context.py`
  `refuse_under_routine` in their `__main__`, `check_operation` inside the callables that start real work: the gate's
  acceptance and scenario stages, the scaling programs, the native adapters, the real test drivers). The check is in their
  own bytes, so a copy anywhere refuses as the original does.
- **Scrub.** `ACT_*_REAL` opt-ins and the destination overrides `ACT_P2_EVIDENCE`, `ACT_XHE_PROOF_APPLE_CAF`,
  `ACT_MAC_FFMPEG` are removed.
- **In-process refusals** (one audit hook): a non-loopback network connection or lookup, a model library reading a weight
  file outside the session's basetemp, resolving a native input function outside the gate's input adapter, `os.startfile`.
- **Declared boundaries.** A test calls `routine_effects.require(effect, ...)` immediately before real heavyweight work;
  `admitted()` is False everywhere except a declared node in an owner-admitted full run's pytest stage (Phase 9B-2). Such
  tests are declared statically (`ACT_EFFECTS`) and routine plans withhold them.
- **Refusals fail.** A refusal raises `EffectRefused`; `conftest.py` fails the test that caused it even if the test
  caught it, and fails the session. `expected_refusals(effect)` marks a synthetic negative control's own refusals as
  expected; it grants nothing.
- **Synthetic gate fixtures.** A disposable tree inside the session's basetemp, declared in `act-synthetic-fixture.json`,
  may run its own copy of `verify.py` and start that tree's stand-ins (`files/tests/routine_recipes/`). A real runner copied
  there still refuses itself. The scripted acceptance stand-in creates every journey folder exclusively under a non-linked
  evidence folder and accepts only plain identifiers (R3-02).

Not covered, by design: a test that gives its child a replacement environment without the marker, native code, a shell
program's internals, a hostile process. Child processes are not intercepted, bootstrapped or accounted one by one: a test
asserts its own child's behaviour (exit codes, cancellation, cleanup), and the gate supervises the stage's whole tree.

## Guarded groups

`files/tests/guarded_groups.json` lists the guarded modules: since v0.8.2 Phase 6 one group, `v3-planning`, holding
`test_p05b_isolation.py` (the name is kept as a stable selector; the v3 optional-setup stack it was named after, and the
`v3-supervisor` group, were retired with it). It runs only through the gate, once, under `files/tests/guarded_pytest.py`:
process-site pins by SHA-256, `ProcessPolicy` exact profiles, write tripwire, network/model guard and the lifetime report
through teardown. A guard finding fails the group even when its tests passed. The guarded runner no longer stacks the
routine envelope or a ledger verdict on top (simplification); `conftest.py` still installs the routine guard inside it.

## Heavyweight operations: owner authorization required

Never start, without the owner's explicit authorization for the named run (mode or scenario, platform, candidate): `--mode
full`; `--mode qualification --scenario`; any native GUI journey; real-engine synthesis or model loads; setup, installers,
optional-engine installs or repair against a real environment; network downloads; scaling, benchmarks and multi-hour
runs; release builds and packaging of distributable archives. Authorization covers the named run only, never a later one.
An agent never treats a failure of the cheaper checks as a reason to escalate on its own. Printing any plan is always
allowed.

**Admission (v0.8.2 Phase 9B-2, `helpers/admission.py`, `ACT.GATE.ADMISSION`).**
Full and named qualification runs require one owner-supervised console confirmation covering the clean Git SHA and tree,
fingerprint, policy and resolved plan, platform, scenario contract and expectation, stage programs and selections, effects,
network policy and budgets. The gate displays those values before accepting `ADMIT <challenge>`. The prompt expires after
ten minutes even if idle. The gate checks the revalidated identity and expiry again at exclusive record creation. A console
establishes an interactive endpoint for cooperating agents. Agents never answer the challenge.

The machine-wide mutex `Global\ACT-Dev-Heavyweight-Admission-1` and the protected control directory
`C:\ACT-Dev\files\dev-work\heavyweight-admission` are verified before use. The owner creates the directory once at an
interactive console with `--admission-init`. An unresolved record blocks another attempt. Windows starts an admitted child
suspended, assigns it to a global kill-on-close Job Object, records ownership, then resumes it. The supervisor caps the
execution window and reserves cleanup time. The stage's selection, checkout, effect and live membership determine child
permissions. Production authority is refused in routine verification.

The run stays incomplete until the sealed result, terminal attempt record and checked mutex release agree. Manual recovery
weighs committed and interrupted records, verifies the exact global jobs, and retains interrupted evidence. A missing job
cannot resolve a suspended launch whose assignment or cleanup was never proved. `--status --require-current` and `--evidence`
require `act-admission/2` for a current heavyweight PASS on Windows. Earlier records keep their historical semantics. Phase 9B-2 and finding 9A-07 are independently closed at Windows source and inert-verification scope.

**macOS (A5-M, Revision 47; corrected in Revision 48, independently accepted in Revision 49).** The authority is a non-blocking `flock` on
`/Users/Shared/ACT-Dev/heavyweight-admission` for one developer account and cooperating agents. Its device, inode and
owner are recorded at `--admission-init` and checked through held no-follow descriptors on every use. There is no
elevation, and same-account hostility is outside the model. An admitted stage starts held in its own session and is
released only after its identity is durably recorded. A child it launches in another session on purpose goes through
`admission.launch_detached`: reserved, started held, identified, registered and acknowledged before it runs. At the end,
everything owned is ended by identity and confirmed gone. An unregistered detachment, an unattributable orphan in the
gate's coalition, an unfinished reservation or an observer failure is a doubt, and a doubt keeps the attempt unresolved.
Admitted runs need a quiet machine, because unrelated orphans in the same terminal or IDE coalition also read as doubts.
Revision 48: a process observation that cannot be read is unknown, never an end or an absence (the census then fails and
known identities are still ended); a recycled session number is never owned. Each stage records its gate's coalition and
boot when it is bound, so recovery after a killed gate takes its own census and refuses while a possible unregistered
descendant survives; after a restart every recorded process has ended. Records use `act-admission-posix/2`, never Windows
facts; Revision 47's `act-admission-posix/1` records are refused, and no earlier macOS run is eligible. Revision 49
(independently accepted in Revision 50): every POSIX cleanup wait (leader stop, observer close, drain, SIGTERM, SIGKILL
rounds, census-failure fallback) shares one monotonic deadline, the execution end plus exactly the admitted reserve
(drain + 3 x kill-wait); past it owned identities are sent SIGKILL once and nothing waits, and a survivor is recorded with
a doubt naming the exhausted budget, so the attempt is unresolved. The deadline bounds the explicit waits, not the latency
of an individual kernel or file-system call. On Windows the 29 A5-M test events are excused only by the exact win32 rule
`a5m-posix-stage-darwin-only`; every Windows admission test runs.
[Revision 48](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-a5-m-independent-review-and-corrections-revision-48-claude-code-2026-12-01),
[Revision 49](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-final-admission-review-and-release-scope-closeout-revision-49-claude-code-2026-12-01),
[Revision 50](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-admission-closeout-and-native-macos-acceptance-revision-50-claude-code-2026-12-01)

`tts.kokoro-local` (Revision 50) is applicable only when the candidate itself could synthesize: its own managed
`.venv-engines/kokoro` READY by `shared.kokoro_env.assess`, the pinned model and Heart voice READY by
`tts.model_assets.assess`, and spaCy's English model ready in that environment. An isolated `-I -B` child asks the
candidate's own production modules; nothing is loaded, written or downloaded. A `kokoro` package in the gate's interpreter
or the base `.venv` never counts.

The owner deferred the Windows OS-enforced offline boundary, AppContainer feasibility, lifecycle, B2 and the dependent
strict qualification evidence to v0.9.0. The real `fresh-windows/4` and `optional-engines/4` scenarios remain BLOCKED.
The full gate runs its entire native/routine partition and reports separate qualification obligations as pending. A
required in-full stage that is BLOCKED still prevents a full PASS. Separate Windows scenario refusals satisfy nothing.
Normal application checks continue through supported launchers and admitted gate entrypoints with their exact scope
recorded. [Release verification manifest](../../plans/ACT-v0.8.2-Phase9A-Review.md#application-focused-release-verification-manifest)

Routine scenario fixtures run a declared, byte-matching recipe at one of four exact runner paths. The recipe records its
actual arguments for the five Phase 8 routing cases and the M4B scaling case. Their BLOCKED reasons come from test data.
Separate controls verify gate and direct-entry refusal of copied real runners. The fixture-only counts policy isolates
verdict routing, while separate checks enforce the production optional-engines expectation before supervision.

## Privacy and evidence identity

- **D-5 local-only paths** (`verification.json` `changed.local_only`: `.ai/`, `AI-WORKSPACE.md`, `AGENTS.md`, `CLAUDE.md`,
  `.claude/`, `.codex/`, `scripts/project-status.py`, `files/run-temp/`) are filtered out before any read, hash, rename
  detection or diagnostic. A tracked local-only path, or an in-scope path through a link, stops the run (`privacy`
  BLOCKED) with a count only; names are never written. `.codex/` was added on 2026-11-27 (R3-04).
- **Candidate identity.** Every run records HEAD, the tree fingerprint by digest class and the environment, compared at
  start and finish; a source edit during the run is not a PASS. Routine evidence never qualifies a different commit
  automatically; `--status --require-current` says `exact`, `docs-only` or `stale`.
- **Documentation does not invalidate executable evidence.** `md-instructions/`, `files/plans/`, `files/release-history/`,
  `README.md`, this `GATE.md` and the published review summaries in `files/codex-summary-for-remote-access/` are the
  `docs` digest class: publishing a report or editing this policy text makes a run `docs-only`, never `stale` (R3 evidence
  finding).

## Commands

Run from the repository root with the checkout's own interpreter (`.venv\Scripts\python.exe`; macOS `.venv/bin/python`).

| Command | What it does |
|---|---|
| `verify.py --mode quick` | Static checks and the import smoke. |
| `verify.py --mode focused --test files/tests/test_x.py [--test files/tests/test_y.py::test_name]` | The routine gate run of named tests. |
| `verify.py --mode focused --feature ACT.X.Y` | A feature's routine tests. |
| `verify.py --mode changed [--base REV]` | What the current change owes, run. Use `--plan` first to see gaps. |
| `verify.py --mode regression --component <id>` | A reviewed component set. |
| `verify.py --mode <any> ... --plan` | Prints the execution plan; runs and writes nothing. |
| `verify.py --status <run> [--require-current]` | Reads a finished run back, read-only. |
| `verify.py --evidence [--test ID]` | Bookkeeping over recorded runs; prints EVIDENCE, never RESULT. |
| `verify.py --audit-scratch` | Lists the scratch root's children; changes nothing. |
| `verify.py --admission-status` | Reads the admission authority and each attempt's state; changes nothing. |
| `verify.py --admission-init` | At the owner console, creates the protected admission control directory once under the lock. |
| `verify.py --admission-recover <attempt>` | At the owner console, confirms disposition after verifying the committed and interrupted stage records and global jobs (macOS: the recorded leader, sessions and registered identities). |
| `python -m pytest files/tests/test_x.py -q -p no:cacheprovider --basetemp files/run-temp/<short>` | A direct targeted run (rules below). |

**Direct pytest.** Allowed for modules that need no guarded runner, from the repository root so `pytest.ini` and
`conftest.py` load (never `--noconftest`, never `-p no:` a repository plugin). The routine guard is active; a direct run is
a developer check, the gate run is the verification evidence. Modules in `guarded_groups.json` run only through the gate.
Keep the basetemp short and under `files/run-temp/`. Include `test_application_source_boundary.py` when application
source changed. Count results from pytest's own summary or JUnit XML, never from a pipeline's exit code.

## Known limitations

- The gate needs the checkout's own real `.venv` (`guarded-specification` resolves a pinned numpy source inside it); a
  junction is refused by design. Real-environment work ran in `C:\ACT-Dev` (D-1) until 2026-12-02; it now runs in the
  canonical HOME-PC checkout (`AGENTS.md` §10), which has the dev profile. The Windows admission control directory above
  still names `C:\ACT-Dev\...`; it was never initialized on HOME-PC, so no attempt record or control state existed or was
  removed. Moving it is verification-infrastructure work and needs explicit owner approval (`AGENTS.md` §4).
- **Development environment (v0.8.2 Phase 4).** The checkout's `.venv` is uv's, built on the managed CPython 3.12.15 in
  `files/runtime-data/uv/python` with the **dev** profile: `python scripts/shared/bootstrap.py --profile dev` records the
  choice (it is never inferred from pytest) and every later sync keeps it. The gate's one pytest pin is the `dev` dependency
  group of the root `pyproject.toml` (`verify.py` `_pinned_pytest`, the interpreter preflight). Since v0.8.2 Phase 5C the
  `deps` check holds every uv project (the root and each registered engine's under `scripts/tts/engines/`) to exact pins and
  runs `uv lock --check --offline` through the copy's own uv. Since Phase 6 there is no switch for it: only a tree that
  declares itself a synthetic gate fixture (`helpers/routine_context.py`), which has no uv, reports the check as not run;
  a real checkout always runs it. The frozen v0.8.1 requirement files are retired; `files/tests/test_dependency_locks.py`
  pins each project's qualified set (count and digest per platform) and the app's own lock reader against an independent
  walk. The workflow for changing a package is in `scripts/README.md`. Since 5C this checkout's `.venv` carries no Kokoro and since 5D
  no Chatterbox Turbo (re-sync with `--profile dev` after a lock change): `C:\ACT-Dev` has a Kokoro environment (5D) but no
  Chatterbox environment, so the real-wheel Chatterbox contract tests (`files/tests/chatterbox_wheel.py`) skip here (owner
  decision, Handoff). `C:\ACT-Dev` was migrated through the repair transaction on
  2026-11-27 (Handoff, Phase 4). macOS (Phase 4 macOS acceptance): a new uv dev environment
  (`cpython-3.12.15-macos-aarch64-none`) runs quick and focused gate runs; `conftest.py` excuses that interpreter's own first-import
  standard-library bytecode (`lib/python3.12`, tag from `lib/libpython3.12.dylib`) as it does on Windows. The macOS real-uv stage 0 test
  needs the pinned uv and CPython archives in `files/temp/bootstrap/` (policy `macos-pinned-archives-not-downloaded`).
- A changed plan that touches suite-wide test infrastructure (`changed.suite_wide`: `conftest.py`, the guard, the runners)
  selects representative controls and records a gap: it is INCOMPLETE by design and owes a component regression or named
  focused runs.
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
- **Gate evidence.** `outputs/` run folders and the guarded basetemps under `files/dev-work/p05b-stage4c/` are kept while a
  permanent document, the plan or a review cites them, and the newest run of each mode is always kept. Any other run folder
  is eligible for manual removal after 7 days. Soft budget: 2 GiB for those two folders together (about 0.93 GiB at
  Phase 2); over budget, report it at the checkpoint and remove only eligible folders of finished runs.
- **Never removed by an agent:** `dist/`, `files/Archives/`, `.venv/`, `files/runtime-data/`, `files/bin/`, user data and
  outputs, `files/test-files/`, the old worktree `files/dev-work/wt082` and the owner's listening evidence, another agent's
  scratch, an unknown path, an unreadable (ACL-locked) folder, a link or junction target. Unknown or unreadable means leave
  it and report it.
- **External locations.** Never create `C:\t\` scratch or another external basetemp without approval. The historical
  `C:\t\` folders (D-2) and the ACL-locked folders (D-3) wait for the owner. Check free disk space before an expensive run.

Phase 2 removed the four obsolete `files/dev-tools/*` programs that nothing imports; the other 13 the entrypoint table calls
obsolete stay, because a maintained tool or a test that runs production code imports them.

Still open from earlier phases: `coverage.require_reviewed_inventory` and the `source_review` stamps (moved off the
routine path; Phase 2 or later). (`scripts/requirements.txt`, whose comment named the retired gate path, went in Phase 6.)

Consumers of the five-document contract: `verify.py` `CANONICAL_DOCS` and `check_doc_names`;
`files/tests/test_repository_contract.py`; `files/tests/test_plan3_boundaries.py`; the synthetic tree of
`files/tests/test_verification_gate_contract.py`; `files/tests/test_verify_evidence.py`; Briefing's contract paragraph.

## Next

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
