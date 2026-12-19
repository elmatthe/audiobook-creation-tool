# Audiobook Creation Tool — Decisions

What governs the code and the process **now**, who decided it and what is still open. Nothing in sections 2 to 4 is history: where an
older record says otherwise, section 4 says which rule wins. The complete earlier record (every entry from 2026-11-13 to the P07-C
close, with its index) is kept word for word in
[`files/documentation-history/decisions/Decisions-v0.8.0-to-v0.9.0-P07-C.md`](../files/documentation-history/decisions/Decisions-v0.8.0-to-v0.9.0-P07-C.md);
entries before 2026-11-13 are in the two older files of that folder (DOC-1, v0.8.2 Phase 2). Section 5 maps checkpoints to where their record is.

**Reading rules.** Each line below names its record as *(date, id)*: find it with `grep -n "^## <date> — .*<id>"` in the archive above (for a
decision made on 2026-12-18 after the consolidation or later, in section 6 of this file; a date before 2026-11-13 is in one of the two older files named in §5). A decision stays here only while it governs; one that a later
checkpoint overtook is listed in section 4, not here. New decisions are added to section 6, newest first, with their date, who decided,
why and what they supersede; when one changes a line of section 2 or 3, that line is edited in the same commit and the entry says so.
Verdict words (PASS, FAIL, ACCEPTED WITH QUALIFICATIONS) are recorded as they were given; a qualification lives in section 3 until it is discharged.

## 1. Who decides

- **The owner** decides product scope, release, deletion of owner-local resources, the retirement of any verification mechanism, and every
  exception to a verification verdict. An agent never reduces required coverage, waives a failure or restores a deleted owner file.
- **Planning** (the owner's planning session) sets objectives and acceptance criteria and reviews completed work; only planning advances the
  accepted progress figures. An agent's report is never self-acceptance.
- **The implementing agent** owns its assignment to verified completion (`AGENTS.md` §9a, owner, 2026-12-16), including defects, outdated
  fixtures and import problems it finds on the way, and stops only for a genuine blocker, a product or architecture decision, a consequential action
  needing authorization, or an unavailable native machine.

## 2. Controlling decisions

### A. Product and scope

1. **v0.9.0 is a structural refactor and simplification, not a feature release.** The six tools and v0.8.2's user experience stay; no new features;
   narrow corrections to genuine defects only. Deferred beyond it unless the owner asks: M4B Maker metadata prefilling, Metadata Editor artwork
   optimization, new engines or voices, other operating systems. *(2026-12-02, v0.9.0 approved direction; plan §1.)*
2. **Three engines, twenty voices, one roster on both platforms:** Edge (5), Kokoro (9), OmniVoice (6, its own hardware readiness). Qwen3-TTS and
   Chatterbox Turbo are removed; their fourteen voice identities, both engines and their setup components are refused at every entry point and
   never run as another voice; so is every identity that is not a registered voice. A voice's identity is (backend, voice_id). *(2026-12-03, P01-C;
   2026-12-04, P01-D, P01-E.)*
3. **Fresh installation only.** Nothing is adopted or migrated from an earlier version or another folder; an earlier version's environments,
   engines, interpreter and models are never used, moved or deleted by the app. "Remove Earlier-Version Files…" is removed (owner, D-90-2, Option A).
   *(2026-12-04, P02-A.)*
4. **Supported platforms:** Windows 11 (HOME-PC, 100% scaling) and Apple Silicon macOS. Linux is neither qualified nor distributed.
5. **macOS M4B Converter is seeking-only for v0.9.0.** Continuous-route qualification on macOS is deferred beyond v0.9.0 (owner, D11c); route selection
   is unchanged and no build is qualified. *(2026-12-15, P04-F26.)* **macOS work-area recovery (D11b)** is an accepted platform limitation (owner, Option A):
   the exact 36-node rule `work-area-recovery-windows-only` is platform-exclusive on macOS. *(2026-12-15, P04-F21 and F21-R1.)*
6. **Private artifacts.** Clone transcripts, approved selections and listening packs are never opened, copied or committed by an agent. OmniVoice
   weights are non-commercial (CC-BY-NC). Acquisition only from a pinned identity (commit, size, SHA-256) under consent; inference loads only verified
   local copies and never downloads. *(2026-10-25; 2026-12-02.)*

### B. Architecture (the rules live in `Briefing.md` §4 to §7; these are the decisions behind them)

1. **One package, one import root.** Program code is `src/act/` imported as `act.*` (`app/`, `core/`, `media/`, `runtime/`, `ui/`, `features/<tool>/`,
   `resources/`); tests are `tests/` by area with `tests/pytest.ini`; every dependency project, environment and managed tool is under `env/`; the
   shipped configuration is `files/config/config.toml`. `scripts/` is retired. *(2026-12-08, P04-A; 2026-12-13, P04-D, P04-E1; 2026-12-14, P04-F1.)*
2. **One authority per concern:** the app's places (`act.core.paths`), the environments and tools (`env_paths`), Windows' path limits (`long_paths`),
   the engines (`act.runtime.engines`, the one explicit list) and the voice roster (`engine_policy`). A second spelling is refused by a test. *(2026-12-06, P03-A;
   2026-12-16, P05-A.)*
3. **A one-way dependency direction is the rule, held by tests.** The bootstrap is eleven modules each importing only those before it (P05-B); a run
   (`act.core.jobs`) and what it says (`act.core.job_reporting`) are two modules, one way (P05-C); `act.core` imports nothing from `act.runtime`, and
   `act.media` imports `core` and `runtime` but never a tool (P05-D, P05-E); only a tool's panel may import `act.ui`, and the shared window adapters
   depend one way (P05-F). *(2026-12-16, P05-B to P05-F.)*
4. **Every tool is the same shape** (P06, 2026-12-17 and 2026-12-18): a Tk-free plan, a worker side that never imports the panel and alone reserves the
   run folder (`preparation`, `attempt` or `worker`), a `processing` engine and a panel. The M4B Converter's worker side is `worker.py`; the TTS Audiobook's
   panel is five modules. Package guards name the modules.
5. **A refactor moves code verbatim and keeps every protective assertion.** Behaviour, defaults, output names and limits do not change in a move; the
   assertion that found a defect is never weakened to pass.

### C. Environment, installation and release

1. **uv 0.13.10 is the only installer and an ACT-owned CPython 3.12.15 (python-build-standalone 20261009) the only interpreter;** every package is pinned
   `==` in a `pyproject.toml` and locked with its SHA-256 in the `uv.lock` beside it; stage 0 obtains both with consent and pinned hashes; no Python found on
   the computer is used. *(2026-11-27, Phase 3A, Phase 3B, Phase 4; 2026-12-06, P03-A to P03-C.)*
2. **An environment is this copy's only when its ownership record names that very folder** (`files/runtime-data/base-environment.json` for `env/.venv`,
   `files/runtime-data/<engine>/environment.json` for an engine). Ownership is positive evidence only; a foreign, moved or copied environment is preserved and
   refused; a repair keeps the previous environment until every proof passes. *(2026-12-05, P02-B-R2, P02-C.)*
3. **Download consent.** An install or repair asks first, then runs one locked sync that reuses the package cache; a healthy launch never syncs or
   downloads and works offline (installed Kokoro and OmniVoice too; Edge needs the internet). Mandatory offline setup or repair was withdrawn.
   *(2026-12-04, P02-B; plan §2.)*
4. **Profiles.** `user` is the default; `dev` (pytest 9.1.1 and Ruff 0.17.8, the `dev` group of `env/pyproject.toml`) is chosen only explicitly with
   `python src/act/runtime/bootstrap/__main__.py --profile dev` and kept. A developer tool is never a production dependency and a user profile installs none.
   *(2026-11-27, Phase 4; 2026-12-18, P07-B.)*
5. **Windows launches on the environment's `python.exe` with a hidden console;** `pythonw.exe` is never started (Smart App Control). *(2026-11-18.)*
6. **A release is one exact commit's Git blobs,** built deterministically by `files/dev-tools/release.py` into `files/releases/candidates/<tag>-<commit[:12]>/` with a
   manifest and a closed allowlist (README, LICENSE, the configuration, `env/`'s manifests and locks, the launcher and `src/act`), promoted whole by one rename
   that never overwrites. A release, a tag and a publication are separate steps, each separately authorized by the owner. *(2026-11-29, Phase 7; 2026-12-13, P04-E1.)*
7. **Both launchers run only the app's own exact managed Python,** and refuse a link at `env` or any of its tool folders before writing, downloading or running.
   *(2026-12-05, P02-B-R2; 2026-12-06, P03-B.)*

### D. Output and data safety (never weaken)

1. Sources are never modified; outputs are copies published whole-or-nothing from private staging; nothing is silently overwritten (TTS Overwrite is off unless
   ticked for a run). *(2026-11-03.)* Output names are sanitised, contained, collision-checked and never follow links (`act.core.links.is_link` is the one rule).
2. **Cancel stops active work promptly** (only Pause drains active files); every FFmpeg step runs under one supervisor and can be stopped; POSIX workers are never reaped
   before their process group has ended and an identity that cannot be proved is never signalled. *(2026-11-04, 2026-11-05, 2026-11-08; 2026-11-17 and 2026-11-18, P5.)*
3. **The M4B Converter publishes only complete audio** (ACT72-083): a file cut short is refused at preflight, FFmpeg decodes with `-max_error_rate 0` and every
   output is measured against what the plan froze from the source. MP3 duration validation is one MPEG frame, never a proportion. *(2026-12-17, P06-D; 2026-12-04, FIX-MP3-01.)*
4. A published or retried output is never reached through a link, a Tk object is touched only on the main thread, and a closed Tk root is never touched by a worker.

### E. Verification

1. **The product is the application; the gate serves it** (`AGENTS.md`, owner, 2026-12-01). Agents, not the owner, select, run and interpret verification, in the
   smallest scope that establishes confidence; infrastructure work needs the owner's approval of its specific scope. *(2026-12-01; §9a, 2026-12-16.)*
2. **The gate** (`files/dev-work/verification-gate/`, policy in `GATE.md`): `quick`, `focused`, `changed` and `regression --component` are routine and agent-run;
   `full` and `qualification` are deliberate agent runs; a plan is never a PASS; an exit code alone never passes; a skipped, blocked or interrupted stage is never
   a pass; every Darwin and Windows skip rule is exact by node id and a ceiling is never raised in a verification-only checkpoint. A native gate or journey run starts
   only when no other session's GUI tests are running on the desktop. *(2026-12-02, P01-A; 2026-12-18, P06 closeout.)*
3. **The routine guard is self-contained in `tests/support/`** (`routine_context.py` beside `routine_effects.py`); the plan carries no guarded-group split. *(2026-12-18, P07-A.)*
4. **`changed` routing is canonical and the correspondence is the import.** A `src/act` module runs its reviewed feature tests and the test modules that import it
   (one hop, within `changed.max_routed_modules` = 40; a hub runs its reviewed tests only), always owes its tools' `component:<id>` regression, and is a gap
   when no feature names it. The name convention (`src/act/x/y.py`, `tests/x/test_y*.py`) holds for 18 of 166 modules and is not the rule. A deleted or renamed test
   is resolved function by function (verified by a similar body, retired in `coverage.json` `macos.census_reconciliation`, or unresolved and named); a name finds
   candidates and is never evidence. *(2026-12-18, P07-A, P07-C, P07-B.)*
5. **Ruff 0.17.8 is the one linter:** developer-only, configured only in `[tool.ruff]` of `env/pyproject.toml`, run by one documented command, a conservative rule
   set that passes on every tracked Python file, no `ruff format`, no auto-fix, no blanket suppression; a rule with historical findings stays unselected until they
   are cleared, one rule at a time. *(2026-12-18, P07-B.)*
6. **D-90-1: Option A in principle** (retire verification orchestration selectively, keep meaningful coverage). **Nothing is retired:** native journeys, adapters,
   `acceptance_runner.py`, qualification scenarios and runners, the `qualification`, `full` and `regression` modes, `coverage.json` as the ledger and the gate's
   self-test campaigns stay, registered and runnable, until the owner authorizes each removal (the list is in section 3, item Q9). *(2026-12-08, D-90-1-R1; 2026-12-18, P07-A.)*
7. **Real-engine verification is deliberate.** No routine mode loads a real engine, downloads a model or installs; `test_real_clone_proof` is never executed by a granted
   gate run (its P08 disposition is open). *(2026-12-05, P02-D; 2026-12-18, P07-A.)*
8. **A failure is corrected at its cause and never by weakening what found it;** a test that needs a platform skips on the other, it does not fail; a native FAIL stays a recorded FAIL.

### F. Process, Git and documents

1. **No AI co-author trailers in commit messages, ever;** the maintainer is the sole author (a harness reminder does not override it). *(2026-07-07.)*
2. **One working checkout per device,** no extra clones, worktrees or extracted copies without the owner's approval; scratch is bounded, repository-local
   (`files/dev-work/<short-name>/`) and removed by the assignment that made it; environments and models are never duplicated. *(2026-12-02; `AGENTS.md` §10.)*
3. **The owner's local state is never reset, cleaned, restored or staged by an agent:** deleted tracked files, untracked `scripts/`, `files/plans/archived-plans/`,
   `files/run-temp/`, the ignored environments, `dist/`, `files/Archives/`, owner fixtures and settings. A document-link failure that comes from the owner's deletions is
   reported against the committed tree and never hidden. *(`Briefing.md` §10.)*
4. **Git.** Working branches and verified checkpoint commits are authorized; merging into `master`, tags, releases, force-pushes, rebasing pushed commits and branch deletion
   need the owner's approval in that conversation. A commit cannot contain its own SHA: documents name the branch and state, and the SHA is read afterwards. *(`AI-WORKSPACE.md`.)*
5. **Five permanent documents** in `md-instructions/`, in exact case and nothing else (`Briefing`, `Handoff`, `Feature-Map`, `Decisions`, `Changelog`), each with the one
   responsibility in `Briefing.md` §9. A superseded record is moved word for word to `files/documentation-history/` and the live document names where; it is not deleted
   and not rewritten. *(2026-11-25, Phase 0A; 2026-11-27, DOC-1; 2026-12-18, P07-D.)*
6. **The AI Workspace stays local** (`AI-WORKSPACE.md`, `.ai/`, `.claude/`, `.codex/`); the root `AGENTS.md` is the one committed exception and a permanent owner directive.
   *(2026-12-01.)* The repository is public: no private machine detail (user, account or host names, absolute home paths) in a tracked file.
7. **Lasting knowledge goes into these documents, not an agent's memory.** An agent does not write to an external agent memory or auto-memory for this project unless the owner authorizes it; what a later session needs belongs in the five documents, `GATE.md` or the plan.
   Two auto-memory notes written at the end of P07-D are Q16. *(2026-12-19, P07-E, from the owner's assignment.)*

## 3. Active qualifications and open owner decisions

A qualification stays here, with its scope, until it is discharged by evidence or decided by its owner. Each is a fact about what was or was not proved; none is a waiver.

| # | What is open | Scope and current standing | Owner / next |
|---|---|---|---|
| Q1 | **Windows `tts.kokoro-local` journey (restricted).** The Low-integrity application cannot write-open the Medium-labelled `engine.lock` (`EngineBusy … Permission denied`). | Recurs in every Windows full gate (`e5dc` on `f31376c`: 16,067 passed, 0 failed, 55 of 56 journeys, 267 of 267 features, verdict FAIL). The owner's P04-F26 exception covered P04 acceptance only; P06 was accepted with it. **Not waived for release.** The journey, its applicability, the locks and every verdict are unchanged. | P08 decides the release disposition |
| Q2 | **OmniVoice download-consent requirement.** `test_the_byte_budget_stops_a_download_larger_than_was_confirmed` resolves to nothing. | The consent's byte budget still bounds what the app's own opener fetches (model files, the approved spaCy wheel), but uv fetches the engine's locked packages itself, so nothing bounds them by the consent. Whether the hash-pinned lock is the bound is a product decision. Recorded in `coverage.json` `macos.census_reconciliation` (the one unresolved of 37). | P08 (owner or planning) |
| Q3 | **OmniVoice clone proof and previews.** | `test_real_clone_proof` is skipped at collection (`skipif(not admitted("real-engine"))`, true at import in every mode), so even a granted full run never executes it. `files/dev-tools/omnivoice_p1.py` still names the retired `.venv-omnivoice` layout. The six OmniVoice previews are deferred. Nothing was acquired, loaded or run. | P08: retire or update the stale tool, then decide the test and the previews (with the engine-use decision) |
| Q4 | **OmniVoice on Windows under Smart App Control** (WinError 4551 on torch's unsigned `shm.dll`). | A platform limitation the app reports without changing anything (the v0.8.2 Application Closeout, [Windows limitations](../files/plans/ACT-v0.8.2-Application-Closeout.md)); the bounded investigation is plan P08 A. | P08 |
| Q5 | **Native compatibility and performance (P08 B to E).** | Native Windows and native Apple Silicon application acceptance; the performance comparison against the P01 baseline; correction of confirmed regressions. Separate qualifications carried from P04-F26: Windows `m4b-scaling`, `edge-low-memory` and `close-during-work`; `macos-native-dialogs`, `macos-kx10`, `macos-visual`. | P08 |
| Q6 | **Release obligations (P09).** | VERSION 0.9.0; deterministic Windows and macOS ZIPs from one commit; fresh-install acceptance from the final extracted ZIPs on both platforms; the owner's listening acceptance (owner check `listen-kokoro`), visual acceptance and ACT72-082 (the real installation, repair and local-engine synthesis a fresh copy owes); the README, whose body still describes v0.8.2. Integration, tag and publication only with separate owner authorization. | P09 and the owner |
| Q7 | **No full native gate since the P06 closeout.** | macOS full gate `0bd7`, PASS on `6ddc6ec`; Windows `e5dc`, FAIL on the one journey (Q1), on `f31376c`. P07-A to P07-D then changed the gate, tests, documents, the dev lock (Ruff) and four application files by annotations and comments only, and ran focused, changed, regression and quick checks, never a full gate. | Release-level full gates are P08 and P09's |
| Q8 | **Manifest qualification (P07-B).** `qualification:env/pyproject.toml` and `qualification:env/uv.lock`: "setup and repair qualification owed, both platforms". | The planner names them for any base dependency or lock change; they were disclosed and not run. What they would re-check, that the user profile's package set is unchanged, is held by the dependency-lock guards and was re-proved on macOS in P07-D (section 6). | P08 and P09; disclosed, not waived |
| Q9 | **D-90-1 retirement candidates** (none authorized, none done; every one is registered, mapped and runnable). | (1) Native journeys, `adapters/{windows,macos}`, `acceptance_runner.py`: retain now; later replace with the smallest native acceptance surface. (2) Qualification scenarios and runners (`m4b-scaling` with its reference digests, `edge-low-memory`, `close-during-work`, `macos-native-dialogs`, `macos-visual`, `macos-kx10`, `macos-close-during-work`): retain through P08. (3) Gate modes `qualification`, `full`, `regression --component`, `--plan`: retain; the Keep/Retire table in plan section 10 is a target for after release acceptance. (4) `coverage.json` as the ledger and `verification.json` beyond `quick`: whether `coverage.json` stays the authority is the owner's. (5) Reverse-import routing: see Q10. (6) The gate's self-test campaigns: retire only with the mechanism each tests. (7) OmniVoice `test_real_clone_proof` and `omnivoice_p1.py`: Q3. Table with the evidence each uniquely holds: plan 16.61 E (its row 7, D-90-6, is stale: Q11). | The owner, each removal separately, mostly after P08 and P09 |
| Q10 | **Remaining reverse-import dependencies.** | For `src/act` the closure decides nothing and is replaced by reviewed tests, one hop and components. It still routes 58 of 68 gate files, 13 of 25 test-support helpers and 9 of 18 developer tools within the budget, finds a deleted module's consumers, holds the gap detectors for unparsed, linked, ambiguous and dynamic imports (26 files import a computed name), and `Closures` is shared with the effect classifier. Retirement is therefore narrowing, not removal. | The owner |
| Q11 | **D-90-6 is decided and done, not open.** | The owner approved retiring the one test that read the missing sealed `e12e` run; it was retired in P04-F5 (`5987c8ec`) and `test_macos_p1b_gate.py` asserts that no node named `sealed_historical_run` remains. Plan 16.61 E row 7, 16.63 H, the Handoff and plan §15 called it pending: stale (corrected in 16.67). Planning independently confirmed it as decided and completed when it accepted P07-D (2026-12-19). Nothing to retire. | None |
| Q12 | **The reviewed-feature fallback for a deleted test (P07-C, narrowed by P07-B).** | A deleted test module with a function no current test carries raises no `deleted-test` gap when a feature that names it still has other reviewed tests; the plan says how many functions have no successor. It is accounting by feature, not proof that every assertion of the deleted test survives. A relocation such as P04-D's keeps 9,930 of 9,967 functions by body similarity (27 without a successor, 10 under half a body). | Held; revisit with the E-list |
| Q13 | **Unmapped importers.** | Three modules (`runtime/process/launch_gate`, `runtime/macos/close_terminal`, `features/tts/engines/local_worker`) have importer tests that only list their path as a string; `runtime/process/entry` has none. They stay in the exact exception table of `test_the_real_source_and_test_correspondence_holds_for_every_production_module`. | None needed |
| Q14 | **A 3-test collection difference** between macOS and Windows (16,717 against 16,714 at the P06 closeout) predates P07 and is not traced to node ids. | Constant since P04; not a defect found. | Open, low |
| Q15 | **Older owner decisions, pending.** D-90-3: the canonical checkouts' earlier `.venv`, `.venv-engines`, `files/runtime-data/{uv,uvc,python}` and earlier models and development copies are deleted only with the owner's explicit approval (Mac inventory: 4,205 MiB of environment, tooling and cache candidates plus 135 GiB logical of earlier copies in `files/dev-work`). D-90-4: `scripts/project-status.py` stays untracked (proposed `files/dev-tools/project-status.py`). D-90-5: `AGENTS.md` §10 still reads "install, repair and migration mechanisms and its offline repair cache"; the proposed one-line amendment (plan §15) is not approved and `AGENTS.md` is unchanged. The same amendment could add `Feature-Map.md`, `GATE.md` and the history index to the orientation paragraph at the top of `AGENTS.md`, which names four of the five documents (P07-F; not applied). v0.8.2's D-2 (external scratch), D-3 (ACL-locked folders) and D-4 (the owner's own plan and release-history archiving, which is the owner-local deletions and `files/plans/archived-plans/`) stay the owner's. P07-E's classified inventory of the cleanup candidates under D-90-3 and of the two abandoned `act-gate` scratch folders is plan 16.69 D; none is authorized. | Pending since P02 to P04 | The owner |
| Q16 | **P07-D's qualifications (planning's acceptance, 2026-12-19).** | (a) *Effort:* the P07-D assignment named reasoning effort High and the session's own `/model` line reported `xhigh`; recorded as found, not reconciled. (b) *Auto-memory writes:* two agent auto-memory notes were written at the end of P07-D (`gate-background-job-ignores-sigint.md` and `documents-archive-doc1-convention.md`, with their two index lines), which planning treats as unauthorized. P07-E left them as found; they are neither altered nor deleted without the owner's authorization, and their lasting content is recorded in `GATE.md` (start a gate in the foreground), in `files/documentation-history/README.md` and in §2 F. (c) *Documentary corrections:* done in P07-E (the archive cutoff and link context, the Ruff inclusion wording, the plan's stale P07 status lines, D-90-6). (d) *Windows confirmation of P07-D's small code change* (one test renamed, one table entry removed, one `selection` line added): done in P07-F on HOME-PC: `test_uv_provisioning`, `test_macos_foundation` (its macOS-only tests not applicable), `test_execution_plan`, `test_dependency_locks` and the documented Ruff command pass (plan 16.71). | (a) (b) the owner |
| Q17 | **Navigation residue the owner decides (P07-F).** | (a) HOME-PC's `.claude/CLAUDE.md` and `.codex/CODEX.md` (refreshed 2026-12-02) still say program code is in `scripts/` and tests in `files/`, that pytest is in `.venv`, and list four of the five documents; the minimal refresh is in `Handoff.md` §5 and was not applied. (b) `AGENTS.md`'s orientation paragraph names four documents (with D-90-5, Q15). (c) `quick`'s `doc-links` FAILs on HOME-PC's working tree because the owner deleted the Phase 9A review and the Application Closeout (18 link occurrences in `Changelog.md`, `Decisions.md` and `GATE.md`); the committed tree has none broken; nothing was restored and no check changed. | The owner for (a) and (b); (c) lasts while those deletions do (D-4) |

## 4. Older text that is no longer current (the rule that wins)

The archive, the plan's older sections and a few owner-local files still say the left column. Follow the right one.

| Older text says | Current rule | Since (record) |
|---|---|---|
| Five engines, 34 voices on Windows, three engines and 20 voices on a Mac; Qwen3 and Chatterbox environments, components and models | Three engines, 20 voices, both platforms; the retired engines are refused and never touched | 2026-12-03/04, P01-C, P01-D, P01-E |
| Existing v0.8.1 and v0.8.2 installations migrate; earlier interpreter, nested and sibling engines are "migration capability"; Remove Earlier-Version Files… | Fresh installation only; nothing earlier is used, moved or deleted | 2026-12-04, P02-A (D-90-2) |
| Setup and repair are offline-first; mandatory offline qualification; AppContainer boundary | Ask for consent, then one locked sync; healthy launch is offline | 2026-12-04, P02-B |
| The application environment is always root `.venv/`; manifests at the root; engine projects in `scripts/tts/engines/<engine>/` | `env/.venv`, `env/.venv-engines/<engine>`, `env/pyproject.toml`, `env/uv.lock`, `env/projects/<engine>/` | 2026-12-06, P03-A to P03-C |
| `scripts/` is the import root (`shared`, `tts`, `mp3`, `m4b`, `artwork`); `scripts/verify.py`; `scripts/Universal` | `src/act`, imported as `act.*`; the gate is `files/dev-work/verification-gate/verify.py` | 2026-12-08 to 2026-12-14, P04 |
| Tests in `files/tests/` with `pytest.ini` at the root | `tests/` with `tests/pytest.ini` | 2026-12-13, P04-D |
| `config.toml` and `dist/` at the root | `files/config/config.toml`; `files/releases/` (the historical `dist/` archives stay where they are) | 2026-12-13, P04-E1 |
| `developer_mode` and the reference-transcript tools | Removed with Qwen3; an old key is an unknown key, mentioned once | 2026-12-03, P01-C |
| Heavyweight admission, evidence ledger, guarded runner, review stamps, the `fresh-windows`, `optional-engines` and `fresh-macos` qualifications | Retired; routine guard and the scenario runners that remain | 2026-12-02, P01-A |
| The guarded-group split in the plan; the routine marker contract in the gate folder | Removed; the contract is `tests/support/routine_context.py` | 2026-12-18, P07-A |
| Source to test correspondence is `src/act/x/y.py` to `tests/x/test_y*.py`; or the whole reverse closure | The import, one hop, plus reviewed feature tests and component obligations | 2026-12-18, P07-C |
| A deleted test is found by its file name or one surviving function; a rename clears the old path | Resolved function by function; a rename keeps what the file is | 2026-12-18, P07-B (C-R1, C-R2) |
| MP3 duration allowances of 2 %; the M4B Converter's 3 % drift guard | One MPEG frame; decode-based measurement against the frozen plan | 2026-12-04, FIX-MP3-01; 2026-12-17, P06-D |
| `C:\ACT-Dev`, `C:\t`, `files/dev-work/wt082`; several checkouts | One canonical checkout per device; those were retired 2026-12-02 | 2026-12-02, `AGENTS.md` §10 |
| `files/plans/Developer-Experience-Upgrade.md` is the active plan | `files/plans/ACT-v0.9.0-Architecture-and-Codebase-Simplification.md`; the older plan is history, moved by P07-E to `files/documentation-history/plans/Developer-Experience-Upgrade.md` | 2026-12-02; 2026-12-19, P07-E |
| An archive named `…-P07-C` ends at P07-C; the Changelog archive ends at P07-B | Each holds the record through commit `93caf1d2`, P07-A, P07-B and P07-C included (P07-C ran before P07-B); `files/documentation-history/README.md` §2 | 2026-12-19, P07-E |
| P07-D's Ruff wording: "nothing outside the four folders is linted; an untracked or ignored file inside them is linted like any other" | Every tracked Python file is included; which further files are linted is Ruff's decision (it respects `.gitignore`) and is not guaranteed either way | 2026-12-19, P07-E |
| "One commit per drop for the entire v0.5.0 sequence" | v0.5.0 only; today verified checkpoint commits on a working branch | 2026-07-06 (historical) |
| D-90-6 is pending; "P02, P03, P04, P05 … awaiting review" in earlier status lines | Decided and done (Q11); each of those checkpoints was reviewed and accepted, see section 5 | 2026-12-14, P04-F5 |

## 5. Where the history is

| Need | Where |
|---|---|
| Any decision entry 2026-11-13 to 2026-12-18 (P07-C), with its old index | `files/documentation-history/decisions/Decisions-v0.8.0-to-v0.9.0-P07-C.md`: `grep -n "^## 2026-12-16 — .*P05-B"` |
| Decisions before 2026-11-13 | `files/documentation-history/decisions/Decisions-v0.5.0-to-v0.6.6.md`, `Decisions-v0.6.7-to-v0.7.3.md` |
| Every checkpoint's own report, verdicts, run ids and evidence (P03 to P07-C) | `files/documentation-history/handoff/Handoff-v0.9.0-P03-to-P07-C.md`, one block per checkpoint, newest first |
| What each checkpoint changed in the feature maps | `files/documentation-history/feature-map/Feature-Map-v0.9.0-checkpoint-notes-through-P07-C.md` |
| Per-checkpoint changelog entries of v0.9.0 | `files/documentation-history/changelog/Changelog-v0.9.0-checkpoints-through-P07-B.md`; older: `Changelog-v0.6.7-to-v0.7.3.md`, `Changelog-v0.1.0-to-v0.6.6.md` |
| The Briefing as it stood through P07-C | `files/documentation-history/briefing/Briefing-v0.9.0-through-P07-C.md` |
| What a retained historical record is, where it came from, its cutoff and what fixes it in place | `files/documentation-history/README.md` (the one index) |
| Plan, checkpoint outcomes P01 to P03, P04-A and D-90-1 (16.1 to 16.59), P07-A, P07-C, P07-B (16.61 to 16.65), P07-D (16.67), P07-E (16.69) and P07-F (16.71) | `files/plans/ACT-v0.9.0-Architecture-and-Codebase-Simplification.md`; P04 to P06 are summarized in its section 12 and recorded in the archives above |
| The v0.8.2 independent review (Phase 9A and its 9B dispositions) and the v0.8.2 Windows application closeout (its limitations, including OmniVoice under Smart App Control) | [`ACT-v0.8.2-Phase9A-Review.md`](../files/plans/ACT-v0.8.2-Phase9A-Review.md), [`ACT-v0.8.2-Application-Closeout.md`](../files/plans/ACT-v0.8.2-Application-Closeout.md) |
| The v0.8.2 developer-experience plan (superseded by the v0.9.0 plan on 2026-12-02) | `files/documentation-history/plans/Developer-Experience-Upgrade.md` (moved there by P07-E; its relative links assume `files/plans/`; at its original path, pinned: `git show 93caf1d2:files/plans/Developer-Experience-Upgrade.md`) |
| Release qualification evidence | `files/release-history/` |
| Anything between, by commit | `git log --oneline -- md-instructions/`; the last commit before the consolidation is `93caf1d2` |

Accepted milestone record: P00 to P06 accepted (P01, P02, P03 QUALIFIED PASS; P04, P05, P06 ACCEPTED WITH QUALIFICATIONS); overall accepted progress 70%; P07-A, P07-B, P07-C, P07-D and P07-E
independently ACCEPTED WITH QUALIFICATIONS (P07 83.3% accepted, five of six); P07-F awaits review. The figures move only on planning's review.

Relative links inside the archived copies are as they were written for `md-instructions/` (the moved plan's, for `files/plans/`) and are not maintained; resolve one from there (`files/documentation-history/README.md` rule 3). The links in this file are checked by `quick`'s `doc-links`.

## 6. Entries (newest first; a new decision is added here, and the line of §2 or §3 it changes is edited in the same commit)

### 2026-12-19 — v0.9.0 P07-F: the final developer-experience closeout. P07-D's code change is confirmed on Windows, the current navigation is corrected, and what is left is sorted by who owns it

**Recorded from planning (the owner's P07-F assignment).** P07-E is independently ACCEPTED WITH QUALIFICATIONS: overall accepted progress 70%, P07 83.3% (P07-A to P07-E, five of six checkpoints). P07-F is authorized; P08 and P09 are not, and no release promotion is. The assignment forbids a full native gate, a GUI campaign, real-engine tests, P08's scenarios and any new installation, writes to external agent memory, moving `scripts/project-status.py`, and edits to the owner-local `.claude/CLAUDE.md` and to `AGENTS.md` (D-90-5 stays pending).

**Decision (Claude Code, P07-F; awaiting review).**
1. **The branch reached HOME-PC by a plain fast-forward** from `93caf1d2` to `5d56c67e` (four commits). The one overlap with the owner's local state, P07-E's rename of `Developer-Experience-Upgrade.md` against the owner's local deletion of that file, raised no conflict: the deletion is superseded by the rename and the file now lives under `files/documentation-history/plans/`. The owner's other 17 deletions, the untracked set and the local `.gitignore` edit were identical before and after.
2. **P07-D's code change is confirmed on Windows (Q16 d).** The documented Ruff command passes over exactly the 638 tracked Python files; `test_uv_provisioning`, `test_macos_foundation`, `test_execution_plan` and the lock contract `test_dependency_locks` (its `win32` and `darwin` parameters: the user profile installs no developer tool and the `dev` group adds exactly Ruff and pytest) pass, with the real-tree correspondence guard (the exception table without `macho`), the renamed Ruff inclusion guard and `ACT.SETUP.FFMPEG.HEALTH`'s selection of `test_macos_foundation.py` in force; the five skipped tests are macOS-only. 270 features, 267 required and 37 reconciliation entries are unchanged, and no application source, test logic, ledger or environment changed.
3. **`quick` FAILs on `doc-links` on this machine, and that FAIL stays.** The cause is the owner's own deletion of the Phase 9A review and the Application Closeout, which `Changelog.md`, `Decisions.md` and `GATE.md` link (18 occurrences, 5 distinct pairs). Resolved against the committed tree, no link is broken. Nothing was restored and no check was weakened (Q17 c).
4. **Navigation corrections, documents only.** Read cold, `AGENTS.md` and the five documents lead a new agent to the six tools, the milestone status, the active plan, the one open list, the source, test and environment paths, the gate's commands and component names, the Ruff command, the feature-to-test rule, the history index and the ownership limits. The defects found along the way were fixed: the Briefing's §13 carried a regex artifact (`\1`) where "Release lineage: v0.6.6 (2026-09-30)" belongs; its layout block listed the private `Cloned-Voice-Uploads/` as tracked, omitted `codex-summary-for-remote-access/` and lost its indentation at `dist/`; the Handoff's environment and commands were macOS-only and its owner-local state the Mac's (it now gives both platforms and HOME-PC's 17 deletions); GATE.md's "Known limitations" still said the HOME-PC checkout had no `env/` yet (P03-D built it); the history index applied the `93caf1d2` cutoff to all nine archives, said "seven phases" for the P00 to P09 roadmap and had nothing on the Windows owner's 17 absent files, and now says what P07-E's review asked and gives a commit-pinned reference to the superseded plan at its original path (`93caf1d2`, blob `42d61980…`, its 42 links resolving as written).
5. **Left for the owner, unedited (Q17).** The local `.claude/CLAUDE.md` and `.codex/CODEX.md` (what is stale and the two-line replacement are in `Handoff.md` §5) and `AGENTS.md`'s orientation paragraph, which names four of the five documents (the same amendment as D-90-5).
6. **Nothing was cleaned and nothing retired.** K1 to K8 are HOME-MacOS's list and were not acted on from HOME-PC; one Windows candidate was encountered, 114 earlier gate scratch folders (2026-12-02 to 2026-12-18; size unmeasured) in the system temporary folder's `act-gate`, the counterpart of K1 and the owner's to decide; the root `.venv` and `.venv-engines` are D-90-3's (plan 16.37). D-90-1, the reverse-import closure, the correspondence, the Ruff rule set and the gate were not touched. The remaining obligations are sorted by destination in `Handoff.md` §3 and plan 16.71 K.
7. **Not decided here.** P07-F's acceptance, any advance of progress and the P07 milestone's closure; P08 and P09; D-90-1, D-90-3 to D-90-5, D-2 to D-4; the manifest qualification (Q8); every cleanup candidate.

**Verified.** On HOME-PC, native Windows: the Ruff command (exit 0, 638 of 638, its listed set equal to `git ls-files '*.py'`); `quick` `…103551_quick_1f10` on `5d56c67e` (every check PASS but `doc-links`); `focused` `…103645_focused_d3e1` (4 modules, 313 passed, 5 skipped within rule, 0 failed); `inventory.py check` 0 problems, 270 features; then on the final documents `quick` `…104931_quick_eeaa` (the same `doc-links` FAIL alone; the final text has 0 broken links against the committed tree) and `focused` `…105001_focused_d68f` (14 modules that read the documents, the history roots, the Decisions record, the locks and the Ruff guard: 1,666 passed, 0 skipped, 0 failed). Not run: a full gate, a journey, a GUI or real-engine test, the manifest qualification, any installation. Not self-accepted.

**Why.** P07 set out to make the repository cheap for the next agent to enter and safe to verify. Its last checkpoint had to prove on the platform the code change had not yet run on that the change holds, and to find by actually using the documents what a cold start still gets wrong. It found small, real defects rather than structural ones, and fixed only those.

### 2026-12-19 — v0.9.0 P07-E: retained history has one index, the superseded v0.8.2 plan is in the history root, local evidence is classified and not cleaned, and P07-D's documentary qualifications are corrected

**Recorded from planning (the owner's P07-E assignment).** P07-D is independently ACCEPTED WITH QUALIFICATIONS and P07-B's bounded native macOS Ruff confirmation is complete: overall accepted progress 70%, P07 66.7% (P07-A to P07-D, four of six checkpoints). D-90-6 was independently confirmed as decided and completed (P04-F5, `5987c8ec`).
P07-E is authorized; P07-F, P08 and P09 are not, and no release promotion is. The assignment forbids writing to external agent memory or auto-memory, and forbids moving `scripts/project-status.py` and editing the owner-local `.claude/CLAUDE.md`.

**Decision (Claude Code, P07-E; awaiting review).**
1. **One index, no second system.** `files/documentation-history/README.md` says what every retained historical record is: reading rules; the nine archives of the five documents with their source commit and path, their exactness and their cutoff; every plan and release-history record with its status (authoritative, historical, superseded, supporting) and what
   fixes it in place; the tracked review folders; and the classes of local evidence. It does not repeat `Decisions.md` §5, which maps a question to its record.
2. **The cutoff of the archives named `…P07-C`.** P07-C ran and was accepted before P07-B, so each of the four P07-D archives holds the record **through commit `93caf1d2`, P07-A, P07-B and P07-C included**; the Changelog archive's `P07-B` is its newest entry. The names stay, because P07-D's accepted commit messages, plan 16.67 and the live documents cite them, and the index states the cutoff.
3. **One tracked move.** `files/plans/Developer-Experience-Upgrade.md` is now `files/documentation-history/plans/Developer-Experience-Upgrade.md` (a rename, the same Git blob). Plan section 12 names it for P07's archive, its first line still reads "Active implementation plan", and nothing a test, the gate or a ledger reads is at its path. Its 42 relative links were written for `files/plans/`; they are not rewritten (the index says so).
   **Nothing else moved:** every other record is read by path by a test, the gate, `coverage.json` or `GATE.md`, is named by an accepted record, is absent from an owner's tree, or is clear by its name (the index lists each dependency). The three history roots the gate routes as documentation are kept.
4. **Local evidence is classified, not cleaned.** Plan 16.69 D classifies the ignored `files/dev-work/` folders (132 entries, 134 GiB allocated) and the gate's 265 run folders (1.59 GiB, under the 2 GiB soft budget) into the classes A to F, and lists the cleanup candidates with path, size, ownership, dependencies, regeneration and risk. **None is authorized and nothing was removed:** they fall under D-90-3 (Q15) and, for the two abandoned `act-gate` scratch folders, the owner's approved scratch exception.
5. **P07-D's documentary corrections.** (a) The Ruff inclusion wording is narrowed: every tracked Python file is included; which further files inside the four folders are linted is Ruff's own decision (it respects `.gitignore`), and no inclusion or exclusion of an ignored or untracked file is guaranteed (GATE.md and the guard's docstring; the P07-D entry below is left as recorded). (b) The plan's "B to F are not begun" and "awaits review" statements for accepted checkpoints are corrected. (c) D-90-6 is shown independently confirmed (Q11). (d) Q16 records P07-D's operational qualifications. (e) The gate must be started in the foreground (a background launch inherits an ignored SIGINT): GATE.md. (f) §2 F item 7 records that lasting knowledge belongs in these documents and not in an agent's memory.
6. **Not decided here.** P07-E's acceptance and any advance of progress; P07-F, P08, P09; D-90-3 to D-90-5, D-2 to D-4 and every cleanup candidate; the D-90-1 retirements; the Windows confirmation of P07-D (a narrow P07-F obligation); the manifest qualification (disclosed for P08 and P09, not waived); the refresh of the owner-local `.claude/CLAUDE.md` (a recommendation for P07-F or the owner).

**Verified.** On HOME-MacOS: the documented Ruff command exits 0; `focused` `…002340_focused_bfc4` (`test_uv_provisioning`: 91 passed, 1 skipped) on the wording-only commit `f80e697e`; `quick` `…002931_quick_0c2c` PASS (`docnames`, `docs`, `doc-links` over 7 documents, `deps`); `focused` `…002953_focused_75b9` PASS (12 modules that read the documents, the history roots, the Decisions record and the Ruff guard: 1,384 passed, 103 skipped within rule, 0 failed); the four whole-file archives are the same Git blobs as `93caf1d2`'s documents, the Changelog archive an exact byte range, the moved plan and the older archives the same blobs as at the start; `coverage.json` is byte-identical (270 features, 267 required, 37 reconciliation entries). No full gate, journey, GUI or Windows run (plan 16.69 F and H).

**Why.** History was findable only by grepping 2 MB of archives or reading a folder listing in which a superseded plan that calls itself active sits beside the real one. An index and one move fix that without touching what the gate, the tests or an accepted record read by path; the cleanup candidates are the owner's to decide with the sizes in front of them.

### 2026-12-18 — v0.9.0 P07-D: the five documents are current-only and the superseded text is archived word for word; a module's genuinely testing importer is mapped; four earlier statements are corrected

**Recorded from planning (the owner's P07-D assignment).** P07-A, P07-B and P07-C are independently ACCEPTED WITH QUALIFICATIONS: overall accepted progress 70%, P07 50%. P07-B's bounded native macOS confirmation was owed and is consolidated into P07-D. P07-D is authorized;
P07-E, P07-F, P08 and P09 are not, and no release promotion is. The owner authorized installing the already-pinned Ruff 0.17.8 into the existing development environment through the established dev-profile workflow, and nothing else.

**Decision (Claude Code, P07-D; awaiting review).**
1. **Responsibilities.** `Briefing` is what ACT is and the current architecture; `Handoff` the current status, the one open list and the next action; `Feature-Map` navigation and the correspondence rule; `Decisions` what governs now and what is open; `Changelog` what changed and the release status (`Briefing.md` §9).
   Each previously mixed all of them: the Handoff was 986 KB of per-checkpoint reports (half of its 361 repository paths no longer exist), the Decisions 965 KB with an index that still listed retired engines and the `scripts/` layout as current, the Feature Map a 200-line checkpoint
   chronology, the Briefing's status and "Direction" a single paragraph of history, the Changelog's v0.9.0 section 549 lines of operational report.
2. **Superseded text is archived, never deleted or reworded** (DOC-1). Their full pre-consolidation text is under `files/documentation-history/` (§5); the Decisions, Handoff, Briefing and Feature Map copies are the very Git blobs of `93caf1d2`, and the Changelog copy is an exact byte range of its old file. Two tests read the Decisions
   record as `Decisions.md` plus `files/documentation-history/decisions/*.md`; both still find their strings. No pre-existing historical resource was moved or deleted (that is P07-E).
3. **Corrections to earlier statements, each found by checking the record against the source.** (a) *D-90-6 is decided and done*, not pending (Q11): P07-A's list (16.61 E row 7), 16.63 H, the Handoff and plan §15 were stale. (b) The P07-B Changelog said "No application file changed": four application source files changed
   by lint annotations, comments and documentation only, with no intentional behaviour change; the live Changelog says so. (c) The Ruff inclusion guard asserted less than its name: it holds that every tracked Python file is linted and that nothing outside the four target folders is, and permits an untracked file inside them; the test is renamed
   (`…_and_nothing_outside_the_four_folders`) with no assertion changed, and GATE.md and the Changelog say so. (d) The plan's section 10 still named the name correspondence as the mechanism; it now says the import, one hop (16.63 D).
4. **Reviewed mapping (plan 16.63 D).** Of the four modules whose importer tests no feature named: `media/ffmpeg/macho` is genuinely tested (two functions of `test_macos_foundation.py` call it), so `ACT.SETUP.FFMPEG.HEALTH` now selects that module and `macho` left the guard's exact table; the importer tests of `local_worker`, `close_terminal` and `launch_gate`
   only list the path as a string, so nothing is mapped for them. A `selection` entry is routing; no `verification` entry was added, so no required coverage changed (270 features, 267 required, the 37 reconciliation entries and every reviewed test id are unchanged).
5. **Not decided here.** P07-D's acceptance, any advance of progress, P07-E, P07-F, P08, P09, the D-90-1 candidates, the reverse-import narrowing, D-90-3 to D-90-5, the restricted-Kokoro release disposition, the OmniVoice download-consent requirement and the clone proof.

**Why.** An agent reading 2 MB of history to find the current state, or finding a retired engine listed as current, pays for it in every session and sometimes acts on it. The record stays; the current state is short and checked against the code.

**Verified.** On HOME-MacOS, native: Ruff 0.17.8 and the documented command (exit 0, 638 of 638 tracked Python files, none missed); the production profile unchanged (`--no-dev` would remove exactly pytest, iniconfig, packaging, pluggy, pygments and ruff); `quick` PASS (`deps`: 3 uv projects exactly pinned, every `uv.lock` matches); `regression --component gate` 737 passed, 116 skipped each within its Darwin rule, 0 failed (on `93caf1d2` and on `4d822fcb`); focused 5,213 passed over 87 modules and 1,640 passed over 14 modules and `tests/repository`, 0 failed; collection 16,752 tests in 330 of 330 modules; `inventory.py check` 0 problems, 270 features. One failed attempt is kept: a regression run started as a background job, which inherits an ignored SIGINT, failed the three gate-signal tests that send Ctrl-C and pass in the foreground; the cause was the launch, not the code (plan 16.67 G). Manifest setup and repair qualification (Q8) was not run. Not self-accepted. Signed: Claude Code.
