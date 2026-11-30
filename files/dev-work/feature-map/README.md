# ACT feature map

What the Audiobook Creation Tool does, tool by tool, written for the owner and for any agent that changes the application. Built in v0.7.2 Phase 4 from the source, the live widget trees of a running instance, the registered journeys and the existing tests.

**One inventory.** `files/dev-work/verification-gate/coverage.json` is the only machine-readable record of features, their source, their contracts and how each is verified. These documents explain the features in prose and name each by its stable id in backticks. They hold no test ids and no mapping table, so nothing here can drift from the inventory. To see how a feature is verified, look its id up in `coverage.json`, or print its execution plan with `verify.py --mode focused --feature <id> --plan`.

## The documents

| Document | Covers |
|---|---|
| `README.md` | This index, how the inventory is kept honest, and the verification gate's own features (`ACT.GATE.*`) |
| `tts-audiobook.md` | TTS Audiobook: sources, voices and engines, Edge narration, local engines and their setup, publication, Cancel, Pause, Retry |
| `mp3-tool.md` | MP3 Tool: Books, tracks, shared and per-Book metadata, Write ID3 Tags, Combine, artwork, numbering |
| `m4b-converter.md` | M4B Converter: whole book or by chapter, metadata modes, quality, decoding routes, naming and collisions |
| `m4b-maker.md` | M4B Maker: Books, ordering, chapters, metadata, artwork, Build M4B(s), naming and destinations |
| `m4b-metadata-editor.md` | M4B Metadata Editor: Save Tags, Clear All Tags (keep chapters), Remove Series Numbering, chapter titles, artwork |
| `cover-image.md` | Cover Image: browsing, size, crop or letterbox, numbered copies or replacement, corrupt inputs |
| `consistency-matrix.md` | The six tools side by side where a person expects them to behave alike, and the differences left for the owner (v0.7.2 Phase 6) |
| `shared-workflows.md` | The launcher, the shared job, log, import, Book and output machinery, settings, appearance, Preferences, and installation, launch, repair and optional assets |

## How the inventory is kept honest

The gate holds `coverage.json` to account in every full run, and `files/tests/test_verification_coverage.py` runs the same check whenever it is selected. Each of these stops a clean run until someone has reviewed the mapping:

- **A new control, dialog, binding or tool.** Static discovery (`helpers/surface_discovery.py`) reads every application file the suite's registry names. It finds each control a file builds directly, each standard dialog it raises, each event it binds and each tool the launcher registers. Live discovery (the `inventory.live-surfaces` journey) opens a real isolated instance and reads every interactive widget of the shell, the six tools, Preferences & Data, and each speech engine chosen in the TTS voice list. Each finding must be in the reviewed index (`surfaces` in `coverage.json`) and mapped to a feature. A control nobody mapped fails, and so does an indexed control that is no longer there.
- **A changed source file.** Every application source file, and the two `Setup_and_Run` launchers, carries a review stamp: the digest the file had when its features were last reviewed. A change, a new file, a removed file, or a file no feature names fails until the features are reviewed and the file is restamped.
- **A dead reference.** A deleted or renamed test is seen at once from the test source, and a full run also checks every test id against its exact collection. A dead scenario or journey, a symbol that no longer exists, an id this inventory does not have (in the surface index, the issue ledger or any of these documents), and a registered journey that no feature maps are all refused.
- **A weakened requirement.** An exception needs the owner's approval and must cite where it was given; none exists. A `planned` gap must name an open issue in the ledger and a phase after the last one completed against the inventory (5 since v0.7.2 Phase 5). None is left since v0.7.2 Phase 8. A unit test cannot stand in for native or real-media evidence. The policy pin `coverage.require_reviewed_inventory` is itself tested.

The negative controls that prove each detection are in `test_verification_coverage.py`, `test_surface_discovery.py` and `test_verification_gate_contract.py`, and on a real running instance in the `control.unmapped-live-control-is-caught` journey.

## Four measures, kept apart

1. **Inventoried and reviewed.** The features registered, with every discovered surface and source file accounted for. This says the inventory is complete as far as discovery can see. It does not say anything works.
2. **Mapped.** A required feature has at least one routine verification: an exact test, or a registered journey that gives native, real-media, control or discovery evidence. A 100% figure here proves only that the registered entries have targets.
3. **Satisfied.** Every routine verification of a required feature passed in this run. Only a full run is held to all of them. Release-pending evidence is never satisfied by a routine run, so `release_ready` stays false: `qualification` (real Edge online, real local engines, fresh Windows, 1,000-plus chapters), `owner` (listening, visual baselines, display scaling) and `planned` (a known gap, tied to an issue and a later phase).
4. **Line coverage.** Optional, and not collected.

Each full run writes all four to `coverage-report.md` and `results.json`.

## Keeping it current

When you change application source:

1. Run `python files/dev-work/verification-gate/helpers/inventory.py check`. It names what moved: changed files and the features they serve, new or vanished surfaces, and dead ids.
2. Review those features' entries in `coverage.json` (source symbols, contracts, verification) and their sections in these documents. Map any new surface to a feature, and add a feature when it is a new capability.
3. Restamp only the files you reviewed: `python files/dev-work/verification-gate/helpers/inventory.py restamp <path> ...`. Nothing restamps wholesale.
4. See what the change owes, then run it. `verify.py --mode changed --plan` (or `--mode focused --feature <id> --plan`, or `--mode regression --component <id> --plan`) prints the execution plan: the routine tests and guards that would run, anything withheld as heavyweight, the selection gaps that keep the scope incomplete, and the native, qualification and owner obligations that stay pending. Those modes print their plans only (exit 3) until v0.8.2 Phase 1A-3. Run the listed routine tests with explicitly named selectors: `verify.py --mode focused --test <path or node id>`. Journeys run only as `--mode qualification --journey <id>` (plan only until Phase 1A-3) or within an owner-authorized full run; a focused run never starts one. See `files/dev-work/verification-gate/GATE.md`.
5. A test that reaches a real heavyweight boundary (a native window, the real application, a real engine, the network, an install, a scaling run or a release build) declares it once, at that boundary, with a module-level `ACT_EFFECTS` literal and calls `routine_effects.require(...)` before the real operation (`ACT.GATE.ROUTINE-EFFECTS`). Routine plans withhold it; only an owner-admitted full run's pytest stage grants it, node by node (`ACT.GATE.ADMISSION`). A pytest marker or a file name classifies nothing.

A new journey is added to `verification.json` and mapped by at least one feature, or the gate refuses it. A new live control appears in `surfaces.live` after review: run `inventory.live-surfaces` and map what it reports.

## The verification gate's own features

The gate is development tooling under `files/dev-work/verification-gate/` and is never shipped. It has to be trustworthy for any of the other features' verification to mean something, so its own guarantees are inventoried too.

### The canonical gate

`ACT.GATE.RUNNER`

`verify.py` is the one developer gate, with six modes: quick, focused, changed, regression, qualification and full. Every invocation reserves its own run directory under `outputs/`, writes a start marker, and finalizes `results.json` only after every child has exited and its records have been reconciled. A run that executed nothing, whose exit code and reports disagree, or whose tree changed while it ran is never PASS. A later `--status` read rejects evidence that was copied, edited or made stale by a source change. A qualification scenario is sealed PASS only when its own verdict bears that out (this scenario, its runner exited 0, at least one run, every check passed) and the whole scenario is there (its identity names the run's HEAD, its runs are recorded, and every check `verification.json` requires of that scenario's PASS is present); anything else the gate itself seals FAIL, and the reader derives the same from the sealed evidence (v0.7.2 Phase 9, ACT72-072). The m4b-scaling harness reads what the application stages exactly, before every removal, rename, truncation and writing-open, held to Windows' own report of the output base, and judges T5 as frozen: the exact peak total no higher than the seeking route's (ACT72-073).

The Windows qualification adapters follow the uv-era application (v0.8.2 Phase 9B-1, independent findings 9A-01 and 9A-06; `files/tests/test_windows_qualification_adapters.py`, inert layouts and stand-ins only, never a qualification PASS). `fresh-windows` builds its archive with the packager's supported interfaces and audits it against an expectation read independently from the commit's own Git tree, with its own rules for what may never ship (environments, caches, models, tests, plans, private files; the engines' projects under `scripts/tts/engines` ship), the commit's version, six sanctioned recordings per cloned engine, the CRLF executable launcher and every registry engine's project and lock; it records the archive's SHA-256 with the commit and binds it to the commit's release candidate when one exists. Stage 0's answer is resolved against the extracted copy and accepted only as the copy's own managed interpreter. The offline arms refuse every connection, download question and uv command without `--offline`, and B stops setup through the production stop only once the copy's own base `uv sync` is seen running as a process setup started. `optional-engines` qualifies the environment the application itself selects for each engine, this version's `.venv-engines/<engine>` ready by the application's own check, BLOCKED for an earlier version's engine, and fingerprints that environment. Each scenario's `pass_requires` names exactly the checks its runner records on a pass (fresh-windows 60, optional-engines 78).

The two Windows qualifications are judged by exact contracts (v0.8.2 Phase 9B-1F; `ACT.GATE.RUNNER`): `verification.json` names every check and child run of `fresh-windows` and `optional-engines`, the result fields each child must show, conditional entries with their condition (a candidate binding, or Scenario C's route read from C-offline's own result) and the identity sections; `runstore.exact_scenario_problems` applies it at the gate and to retained evidence, and an older PASS stays history. `fresh-windows` stops setup's own base sync through the production stop scoped to the observed process and names the outcome; each step is a job-owned child whose leftovers are read from its Job Object's accounting. Offline arms and the optional-engine samples need a proved per-run boundary (`common.offline_boundary`); none is approved, so both scenarios are BLOCKED before they start anything. `optional-engines` asks the panel's own readiness of its six voices and holds the exact pinned files they load by full SHA-256 before and after, apart from the structural inventory of names and sizes.

Independent Phase 9B-1F review verified the exact-name and ordinary child-outcome controls and corrected malformed fields and linked scenario evidence roots. The current contracts still lack required contradiction and content reconciliation. Both Windows scenarios remain BLOCKED pending correction and independently proved and authorized native offline containment.

Phase 9B-1S adds `fresh-windows/1` and `optional-engines/1`. The gate and sealed reader both validate the scenario facts. Historical passes retain their original contract. The independent controls confirmed rejection of the original contradictory records and repaired validation of the archive project pairs, operation result, and Scenario C command and question. A sealed quick PASS requires the complete static plan. Optional-engine production pin anchoring and protected path replacement remain open. Both Windows scenarios are BLOCKED.

Phase 9B-1T (independently re-verified; acceptance withheld) adds `fresh-windows/2` and `optional-engines/2`. The qualification's intended base sync is started suspended in an operation Job Object that permits no breakaway and resumed only once Windows counts it a member (`fresh_copy.launch_owned` through `bootstrap._pip(launch=)`); the scoped stop ends the held root with its own exit code and that job's OS-established members, and nothing when ownership is unproved (no process list, no `taskkill /T`). Every protected reading holds the folders it walks from the volume's root and reads the file through the one descriptor it opened (`optional_engines._read_held`). Before an optional-engines run the gate derives the candidate's six voices, 38 pins, engine environments, receipts, locks and model records from its production metadata (`optional_engines.py --expected-assets`), binds them to HEAD, tree, policy and semantic identity, and both acceptance paths compare every observation with them; `/1` records stay as sealed and qualify nothing now. Both Windows scenarios are BLOCKED.

Phase 9B-1U implementation (Revision 33) added `fresh-windows/3` and `optional-engines/3`. The operation job's release is the kernel's `CloseHandle` answer, and a refused launch reports its own cleanup (kill, wait, accounting, release, each failure unresolved); a runner without the owned-launch seam is never invoked. The qualification's readiness probes read receipts and model records through `shared.record_access` with the qualification's held reader, once each. The optional-engines expectation is derived in an isolated interpreter from the candidate's committed tree extracted into the run's scratch (`helpers/candidate_source.py`, `helpers/derive_expectation.py`), must be complete and proved before the scenario starts, and the candidate is checked again for drift at that boundary. Both Windows scenarios are BLOCKED. See `files/plans/ACT-v0.8.2-Phase9A-Review.md` ("Phase 9B-1U implementation disposition").

The Phase 9B-1U independent closeout (Revision 34) strengthens these rules in fresh-windows/4 and optional-engines/4. The operation proves empty accounting before reporting completed refusal cleanup, checks release after failed initialization and retains ownership on watcher timeout. Qualification readiness requires a current held model record and leaves reference content to the held full readings. Derivation checks the executed driver and metadata bytes consumed. See the same review under "Phase 9B-1U independent closeout".

### Selection

`ACT.GATE.SELECTION`

Every request resolves into one explicit execution plan before anything runs, and the gate validates it again before it executes: what was asked for, the routine tests and required guards that would run, what is withheld and why, the native, qualification and owner obligations left pending, and the selection gaps that keep a scope incomplete. Nothing is selected implicitly; only `--mode full` names the whole release partition. A focused run takes exact test ids or stable feature ids (a feature's journeys are obligations, never run); `--journey` belongs to qualification. A changed run reads HEAD against the staged, unstaged and untracked work (or a `--base`'s merge base to HEAD as well), renames and deletions included and local-only files excluded by policy, and routes each path through the reverse import closure, the reviewed feature mapping and the policy's static checks and routes. A path it cannot route completely is a selection gap: the scope is INCOMPLETE and nothing widens to everything. An unknown id or an invalid combination is an invalid invocation. A changed run is never full acceptance.

### Routine capability classification

`ACT.GATE.ROUTINE-EFFECTS`

Every pytest process of this checkout installs the routine guard (`files/tests/routine_effects.py`) before any test module is imported: the routine marker that every ordinary child inherits, real-engine opt-ins and destination overrides scrubbed, third-party plugin autoload off. A test that reaches a real heavyweight boundary declares it statically (`ACT_EFFECTS`), and routine plans withhold it: requested by name, the scope is incomplete; reached through a feature, a component or a change, it is a qualification obligation. At run time the declared boundary refuses; a non-loopback socket, a model library reading real weights, native input outside the gate's adapter and a desktop hand-off refuse in-process; and every maintained heavyweight entrypoint checks the routine marker itself and refuses, wherever it lies. A refusal fails its test and the session even when the test caught it. Every executable verification entrypoint is classified in `verification.json`. Nothing in a routine session grants a heavyweight effect: that needs the owner's authorization for the run, admitted as below (`ACT.GATE.ADMISSION`). Since the v0.8.2 simplification (2026-11-27) child launches are not intercepted or accounted one by one: each gate stage is supervised (deadline, kill-on-close Job or process group, survivors reported) and judged by its exit status, JUnit, session probe and requested scope. This is accident prevention for cooperating tests, not an operating-system sandbox.

### Reduced heavyweight admission

`ACT.GATE.ADMISSION`

v0.8.2 Phase 9B-2 (`helpers/admission.py`; plan decisions A5-W and A6-R, independent finding 9A-07). `--mode full` and `--mode qualification --scenario` start nothing heavyweight until one owner authorization admits exactly one attempt. After the plan and the metadata-only preparation (a scenario's independent expectation and drift check) the gate displays the bound identity -- clean HEAD and Git tree, tree fingerprint, policy and plan digests, platform, mode and scope, the scenario's contract and expectation, effects, network grant, and each stage with its permitted entrypoints, pytest nodes, starts and budgets -- and reads `ADMIT <challenge>` at a real console (an agent's shell, a pipe or NUL is refused). It then takes the machine-wide `Global\ACT-Dev-Heavyweight-Admission-1` mutex (verified: global kernel name, owner, protected access list), verifies the protected control directory `C:\ACT-Dev\files\dev-work\heavyweight-admission` (created only by `verify.py --admission-init`), refuses while any earlier attempt is unresolved, re-resolves the identity and checks the 10-minute expiry, and consumes the authorization by creating the attempt's record exclusively. Nothing is ever refunded. Every stage of the attempt is recorded before it starts and runs in its own named kill-on-close job; outside routine verification a gate-launched root (the acceptance runner, its adapters, the qualification runners and the scaling programs, judged by the calling code file) and every heavyweight operation proceed only inside that job with a running record that permits their entrypoint and effect before the deadline; the gate's own operations use the attempt it holds. The lock is released after the sealed results are named by a `closed` (verified cleanup) or `unresolved` terminal record. An interruption or crash leaves the attempt blocking until `verify.py --admission-recover <attempt>` proves every recorded stage job gone or empty, never by a pid or image name, and keeps the original record. A full or qualification PASS is current only with agreeing `act-admission/1` evidence; earlier records stay authentic history. Synthetic gate fixtures declare a synthetic authority (the same name with a suffix, a control directory in the session's basetemp) and a closed-vocabulary interaction, recorded `synthetic`, never an owner's. macOS stays BLOCKED until A5-M. Tests: `files/tests/test_heavyweight_admission.py` and the `test_9b2_*` nodes of `test_verification_gate_contract.py`. Implemented in Phase 9B-2 (plan Revision 35), awaiting Codex's independent verification; no real attempt has run and the production control directory is not initialized.

### Guarded suites

`ACT.GATE.GUARDED`

The guarded suite (since v0.8.2 Phase 6 one group, `v3-planning`, holding `test_p05b_isolation.py`; the v3 optional-setup stack it was named after is retired) runs under `files/tests/guarded_pytest.py`, exactly once and never in the ordinary run. The process, network and write policy holds for the life of the process, and a guard finding fails the group even when its tests passed. Their workers keep their production six-name environment under the guarded runner's exact reviewed profiles.

### Real input and the observation channel

`ACT.GATE.NATIVE-INPUT`

Journeys drive the real application with real Windows mouse and keyboard input. Input goes only to the owned process's foreground window, at a target the pointer is shown to hit. A lost foreground, a covered or disabled target, a dead input path or another desktop blocks rather than passes, and a lease keeps two runs from sharing the desktop. The test-only observation channel reports widget identity, geometry and state on the Tk main thread. It has no operation that calls application code.

### Judging journey reports

`ACT.GATE.ACCEPTANCE-REPORT`

The gate judges each journey from its evidence, never from the runner's word. A native claim needs real input and an action log. A media claim needs validated fixtures and inspected outputs. A status that contradicts its own checks, a copied report or a missing screenshot fails. A scenario cannot appear or vanish without a policy edit, and each of the six tools needs a complete journey.

### Shutdown negative controls

`ACT.GATE.SHUTDOWN-CONTROLS`

Three journeys prove the shutdown journeys could fail:

- taking away the application's own hold on its Tk root lets the forced collection's crash be seen;
- removing the media-child stop lets the orphan FFmpeg be seen;
- the forced landing without the fix crashes.

A shutdown journey cannot pass on an unclean exit.

### Media fixtures and the output oracle

`ACT.GATE.MEDIA-ORACLE`

Fixtures are real, deterministic media, built with the pinned FFmpeg and validated before any application sees them. The oracle decodes every sample. It compares intervals against the independently decoded source, and catches truncation, duplication, an attenuated first frame, wrong chapter content, titles, tags and artwork, and an input-side seek, none of which a duration check can see.

### Containment

`ACT.GATE.CONTAINMENT`

Every journey's application is born at Low integrity, so Windows itself refuses it write access to the owner's state, including the file-dialog history. A preflight proves that before any scenario runs, or nothing runs, and a run that added to the history fails.

### Owned scratch

`ACT.GATE.SCRATCH`

A run's disposable scratch lives in `%TEMP%\act-gate` under the owner's conditions (`Decisions.md`). A child folder is disposable only when its owner process has ended and its run names it. A failing test's folder is copied into the run's evidence, and the audit changes nothing.

### Visual baselines

`ACT.GATE.VISUAL-BASELINES`

Journeys capture candidate pictures of the application's own windows. A run lists candidates and never writes or approves a baseline. A baseline that was not approved by the owner stops the run. None is approved yet.

### This inventory

`ACT.GATE.COVERAGE-INVENTORY`

The inventory itself and the checks above: static and live discovery, the review stamps, dead-reference and dangling-id detection, the release-pending kinds, the four measures, and the `restamp` tool that records a review by name only.

## What this map does not establish

- macOS beyond its v0.8.x P1B automated evidence. `coverage.json`'s `macos` block gives each feature's macOS standing, derived from the P1B per-file census on a Mac (native, native with listed failures, pending its phase, or not applicable). Not established here: the owner's P1B manual checks, TTS on macOS (P2 to P4), the macOS first-run window (P5) and a REAL CLEAN install (P7c).
- Windows display scaling other than 100%. HOME-PC runs at 96 DPI, and changing that is a system change.
- Real Microsoft Edge speech. The routine journeys replay real MP3 frames at the service boundary. Real Edge is the `edge-low-memory` qualification.
- Real synthesis on Kokoro, Chatterbox Turbo or Qwen3-TTS (the `optional-engines` qualification), a fresh Windows (`fresh-windows`), or 1,000-plus chapter scaling (`m4b-scaling`). Each is a runner under `verification-gate/` since v0.7.2 Phase 8, run by name and never by a routine mode; a result is for that scenario, this machine and that commit only.
- Listening quality, which only the owner can judge.
- The contents of every dialog. Static discovery indexes each dialog at the place the code raises it. Live discovery opens Preferences & Data, but not every error and confirmation box.
