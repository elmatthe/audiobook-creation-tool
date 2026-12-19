# Audiobook Creation Tool — Feature Map

> The permanent entrypoint to what the application does (one of the five permanent documents since v0.8.2 Phase 0A).
> It is an index only. The detailed maps stay where the verification gate reads them, `files/dev-work/feature-map/`,
> and nothing here repeats them.

**Authority.** `files/dev-work/verification-gate/coverage.json` is the only machine-readable record of feature ids,
their source and how each is verified. The detailed maps hold prose and name features by those ids; they hold no test
ids or mapping tables. To see how a feature is verified, look its id up in `coverage.json`. Which verification an agent
may run is `files/dev-work/verification-gate/GATE.md`'s policy, not this document's.

**Baseline (v0.9.0 planning, 2026-12-02).** The maps describe the published v0.8.2 application, which is the v0.9.0 baseline:
Chatterbox Turbo and Qwen3-TTS were mapped there and are removed in v0.9.0 P01 (Qwen3 in P01-C, Chatterbox in P01-D, below); every other
feature is protected. When a
v0.9.0 checkpoint removes, moves or changes a feature, its map changes in the same commit. Planned layout, relocation map and the
regression inventory: [the v0.9.0 plan](../files/plans/ACT-v0.9.0-Architecture-and-Codebase-Simplification.md) (sections 6 and 9).
In v0.9.0 P07 this document becomes the feature → source → test navigation map and the detailed maps fold into it.

**v0.9.0 P01-B (2026-12-03): no feature changed; shared code moved.** The engine-neutral parts of the four `qwen3_*`
modules now live in `src/act/runtime/process/job.py` (it was `tts/qwen3_process.py`), `src/act/runtime/support.py`,
`src/act/runtime/setup/downloads.py` and `src/act/features/tts/engines/local_synthesis.py`; OmniVoice, the Kokoro host, the optional setup and Qwen3
itself call them. Their tests moved with them (`test_process_containment`, `test_runtime_support`, `test_setup_support`,
`test_local_synthesis`, `test_engine_lease_locks`, `test_venv_layout_nested`), and `coverage.json` maps each moved symbol to
its new module. The TTS map's engine paragraph names them.

**v0.9.0 P01-C (2026-12-03): Qwen3-TTS removed.** Seven features went with it (`ACT.TTS.ENGINE.QWEN3`,
`-WORKER-CONTROL`, `-EXCLUSIVE`, `ACT.TTS.SETUP.QWEN3`, `-REPAIR`, `-ENVIRONMENT`, `-CLONE`; 273 remain), with their
surfaces, and every retained feature's text, sources and tests were rewritten for four engines on Windows (26 voices) and
three on macOS (20). Two retained features gained a contract: a retired Qwen3 voice or setup component is refused at every
entry point, never run as another voice (`ACT.TTS.VOICE`, `ACT.TTS.ENGINE-POLICY`), and the environment lease takes only the
common setup lock and OmniVoice's locks (`ACT.SETUP.ENGINE-LEASE`). `developer_mode` and the reference-transcript tools went
too (`ACT.SHARED.CONFIG`, `ACT.SETUP.PACKAGING`).

**v0.9.0 P01-D (2026-12-04): Chatterbox Turbo removed.** Three features went with it (`ACT.TTS.ENGINE.CHATTERBOX`,
`ACT.TTS.SETUP.CHATTERBOX`, `-ENVIRONMENT`; 270 remain), and every retained feature's text, sources and tests were rewritten
for three engines and the same 20 voices on Windows and macOS (two optional components, Kokoro and OmniVoice). The refusal
contracts of `ACT.TTS.VOICE` and `ACT.TTS.ENGINE-POLICY` now cover the fourteen voices, both engines and three components
v0.9.0 removed. Shared assertions that only the deleted Chatterbox suites held moved with their features
(`test_voice_roster`, `test_voice_samples`, `test_bootstrap_base_setup`, `test_omnivoice_gui`). The detailed maps
(`tts-audiobook.md`, `shared-workflows.md`) follow.

**v0.9.0 P01-E (2026-12-04): one engine policy; every invalid identity refused; the setup lock re-homed.** No feature
was added or removed (270). `ACT.TTS.ENGINE-POLICY` now describes one roster on every platform and the general
identity rule (a retired voice, an unknown engine or an unknown voice id of a registered engine is refused at every
entry point; setup components are strict), with its sources (`voice_refusal`, `require_voice`, `UnregisteredVoice`,
`component_refusal_message`) and tests re-mapped; `ACT.SETUP.ENGINE-LEASE` names `files/runtime-data/locks/setup.lock`
(`setup_lock_dir`, `setup_lock_path`); `ACT.TTS.ENGINE.KOKORO` lost the dead `isolation_enabled`; the Start dialog
surface of the removed engine-offered refusal went (its remaining "Voice unavailable" is `ACT.TTS.VOICE`'s). The detailed
maps' engine-policy section, Kokoro route, lease path and retired-qualification notes were corrected.

**v0.9.0 P02-A (2026-12-04): cross-version migration retired; Remove Earlier-Version Files… removed (owner decision
D-90-2).** One feature went (`ACT.SETUP.EARLIER-VERSION-CLEANUP`, with its Preferences surfaces and macOS standing; 269
remain). Re-mapped: `ACT.SETUP.VENV-HEALTH` (an environment uv did not build is unowned: never run, synced or replaced),
`ACT.SETUP.VENV-REPAIR` (nothing carried; an environment holding anything under `engines/` is never replaced, an
interrupted repair holding such folders is left alone; `replacement_refusal`), `ACT.SETUP.APP-PYTHON` (the resolver names
only the managed Python), `ACT.TTS.SETUP.OMNIVOICE` and `ACT.TTS.ENGINE.OMNIVOICE` (an earlier version's nested or sibling
engine is never used, adopted, moved or deleted; one place, `.venv-engines/omnivoice`), `ACT.TTS.SETUP.KOKORO-ENVIRONMENT`
(no move out of a base), `ACT.SETUP.LAUNCH` and `ACT.LAUNCHER.STARTUP` (the `scripts/Universal` notice is gone) and
`ACT.SHARED.BUTTON-ROLES` (137 controls). The detailed maps' Preferences, launch, repair, Kokoro-update and OmniVoice
earlier-engine passages were rewritten and the Remove Earlier-Version Files section removed.

**v0.9.0 P02-B (2026-12-04): mandatory offline-first installation gating retired; the P02-A review's unknown-folder
finding closed.** No feature added or removed (269). Re-mapped: `ACT.SETUP.DEPENDENCY-LOCK` (ask first, then one locked
sync through the repair cache; no offline trial and no "not in the cache" gate), `ACT.TTS.SETUP.KOKORO-ENVIRONMENT`
(Install & Continue syncs once online under its consent; the launch syncs offline and never downloads),
`ACT.SETUP.VENV-REPAIR` (a repair asks before it changes anything; a folder nothing shows the app built is never set
aside, restored over or deleted; `pyvenv.cfg` deleted last) and `ACT.SETUP.VENV-HEALTH` (ownership is positive evidence,
judged before any interpreter runs; `ownership_problem`, `UNPROVEN_ENVIRONMENT_DETAIL`). The detailed maps' repair-cache,
repair, spaCy and Kokoro-environment passages were rewritten.

**v0.9.0 FIX-MP3-01 (2026-12-04): MP3 length checks tightened; the timestamp sheet's minute and hour carry.** No feature
added or removed. `ACT.MP3.WRITE-ID3`, `ACT.MP3.COMBINE` and `ACT.MP3.UNREADABLE` now hold that a staged track or a prepared
Combine constituent is its source's length plus the Time within one MPEG frame, that a combined Book is the sum of its
constituents within a frame plus a sample per constituent, that a published file's Info/Xing length agrees with its audio,
and that every sheet start is where that track's audio begins (marker-located tests); `_declared_timing` and
`_require_length` are mapped. The investigation found no defect in the owner's real outputs; players' seeking of long
MP3s is listed under the MP3 map's "Not verified here".

**v0.9.0 P02-B-R1 (2026-12-04): installation ownership made specific to this copy; the Windows launcher judges `.venv`
before running it.** No feature added or removed (269). Re-mapped: `ACT.SETUP.VENV-HEALTH` (owned only with this copy's
pinned uv on this copy's exact managed Python; a new "not this app's" state lists what is refused, including copied and
moved folders), `ACT.SETUP.VENV-REPAIR` (an aside is restored only when it is provably this copy's own; no deletion
through a link; a declined download after recovery says what was finished), `ACT.SETUP.LAUNCH` (`--venv-check` on the
app's own Python; the macOS launcher's order is an open gap) and `ACT.SETUP.DEPENDENCY-LOCK` (provenance ids).
`_cfg_values` and `download_was_declined` are mapped.

**v0.9.0 P02-B-R2 (2026-12-05): one external ownership record; both launchers on the app's own exact managed Python.**
No feature added or removed (269). Re-mapped: `ACT.SETUP.VENV-HEALTH` (ownership is the record only; interpreter
eligibility and compatibility are separate states, `interpreter-ineligible` and `tools-changed`; the record, identity,
interpreter and execution checks are mapped), `ACT.SETUP.VENV-REPAIR` (the recorded transaction: reserve, record,
publish, identity checks, first-run ordering, recovery of recorded folders only; the retired `_move_venv_aside`,
`_restore_venv`, `_discard_venv_aside` and `_finish_discarding` replaced by `_move_identified`, `_delete_identified` and
`_discard_recorded`), `ACT.SETUP.LAUNCH` (the exact managed Python, cmd link checks, stage 0's link refusal) and
`ACT.SETUP.MACOS-LAUNCH` (the `.command` never runs `.venv/bin/python`). 77 required test ids added, 4 renamed.

**v0.9.0 P07-A (2026-12-18):** no feature added or removed (270; 267 required), no required test id removed (collection 16,714 to 16,720). `coverage.json` names `ACT.GATE.SELECTION`'s `order` (it was `split`) and `ACT.GATE.ROUTINE-EFFECTS`'s `tests/support/routine_context.py` (it was under the gate's `helpers/`); the changed-routing policy in `verification.json` now routes paths that exist and treats `tests/support/`, `conftest.py` and `pytest.ini` as suite-wide infrastructure.

**v0.9.0 P07-C (2026-12-18):** no feature added or removed (270; 267 required), no required test id removed (collection 16,723 to 16,734: 12 tests added, one two-hop routing test renamed because its meaning changed). `coverage.json` gains `macos.census_reconciliation` (what became of the 37 census ids that no longer resolve; one entry, the engine packages' download bound, is UNRESOLVED) and no feature, source or test mapping changes. Four production modules (`local_worker`, `macho`, `close_terminal`, `process/launch_gate`) have importer tests no feature names; the router runs them, and naming them is recommended for the documents consolidation.

**v0.9.0 P06 closeout, native Windows (2026-12-18):** no feature added or removed (270; 267 required), no required test id removed, no `coverage.json` change, no source or test change. The Windows full gate on the same tree satisfied 267 of 267 (its journeys 55 of 56; the one FAIL is the documented restricted `tts.kokoro-local`).

**v0.9.0 P06 closeout, native macOS (2026-12-18):** no feature added or removed (270; 267 required), no required test id removed, no `coverage.json` change; three macOS-only tests (`test_macos_p5i_r3_remediation3`, `5`, `6`) now patch `act.features.tts.worker`. The macOS full gate satisfied 267 of 267.

**v0.9.0 P06-F (2026-12-18):** no feature added or removed (270; 267 required), no required test id removed. `coverage.json` names the TTS panel's moved symbols under `plan.py`, `preparation.py`, `dispatch.py` and `worker.py` (66 symbols; the retired private hand-off classes `_Preparation` and `_PreparationMessage` are the shared `act/core/preparation.py`'s `Preparation` and `PreparationMessage`), and adds `test_tts_package.py` to `ACT.TTS.RUN`, `PREPARATION`, `DIRECT` and `LOCAL-ROUTE`. The TTS feature map names the five modules by their real paths.

**v0.9.0 P06-E (2026-12-18):** no feature added or removed (270; 267 required), no required test id removed. `coverage.json` names the Editor's
moved symbols under `preparation.py` (`ACT.METADATA.RUN-START`, `PREPARATION`), drops `_remembered_dir` (`ACT.METADATA.REMEMBERED-FOLDERS`) and
adds `test_metadata_package.py` to those two; `ACT.METADATA.REMOVE-SERIES-NUMBERING` gains two required tests (an album-implied series name
publishes with its album kept; a stripped explicit name is still refused) and a contract line. The Editor's feature map names its modules by their
real paths (`workflow.py`, `plan.py`, `processing.py`, `batch.py`, `preparation.py`).

**v0.9.0 P06-D (2026-12-17):** no feature added or removed (270; 267 required), no required test id removed. `coverage.json` names the Converter's worker under `worker.py` and its moved modules under the feature (15 features re-pathed); `ACT.CONVERTER.SAFE-PUBLISH` names the length check (`length_problem`, `allowed_difference`, `decoded_seconds`, `ItemPlan.expected_audio`) in place of `drift_of` and `drift_message`, and `ACT.CONVERTER.CORRUPT` names strict decoding (`STRICT_DECODE`) and the preflight tail read (`missing_tail`, `_audio_tail`), with a contract each; 20 required test ids added (`test_converter_audio_integrity.py`, and the retry module's `incomplete_source` case). Issue ACT72-083 recorded, closed.

**v0.9.0 P06-C (2026-12-17):** no feature added or removed (270; 267 required), no required test id removed. `coverage.json` names the
Maker's moved symbols under `preparation.py` (`ACT.MAKER.IMPORT-FOLDER`, `RUN-FOLDER`, `CUSTOM-DESTINATION`, `PREPARATION`, `STAGING`),
`TOOL_KEY` under `plan.py`, drops `_remembered_dir`, and adds `test_maker_package.py` to those five and one test to `ACT.MAKER.PREPARATION`
(the worker side loads with no window code).

**v0.9.0 P06-B (2026-12-17):** no feature added or removed (270; 267 required), no required test id removed. `coverage.json` names the
MP3 worker's symbols under `attempt.py`, the artwork widget's (and its two static surfaces) under `artwork_control.py`, the shared
preparation under `ACT.MP3.WRITE-AND-COMBINE`, and adds one test there (the worker side loads with no window code).

**v0.9.0 P06-A (2026-12-17):** no feature added or removed (270; 267 required), no required test id removed. `coverage.json` names each
Cover Image symbol under the module that owns it (`plan.py`, `processing.py`, `browser_model.py`, `browser.py`, `panel.py`), indexes the
browser's seven static surfaces under `browser.py`, and adds one contract and test to `ACT.COVER.RUN` (no window code is needed to plan,
resize or preview).

**v0.9.0 P05-F (2026-12-16):** no feature added or removed (270; 267 required), no required test id removed. `coverage.json` names the
module that defines each symbol after the split of `act/ui/job_ui.py` and `act/ui/theme.py` (50 symbols, 37 static surface keys). Added,
15 test ids: an output-folder line follows Preferences in each of the six real panels and ends with its panel
(`ACT.SHARED.PREFERENCES.OUTPUT-LOCATION`, `ACT.SHARED.OUTPUT-PATHS`; `act/ui/destination_hints.py`), and every control's layout, states
and Shared surface in Light and Dark, with Cover Image's listener (`ACT.SHARED.APPEARANCE`).

**v0.9.0 P05-E (2026-12-16):** no feature added or removed (270; 267 required), no required test id changed. `coverage.json` names
the module that defines each symbol after the split of `act/media/metadata.py`, `act/media/m4b/execution.py`,
`act/media/artwork/mp3.py` and the Converter's `metadata.py` (18 source blocks re-pathed). Added: a read that a Cancel stopped is a
Cancel (`ACT.CONVERTER.CANCEL`, `ACT.METADATA.CANCEL`, `ACT.MAKER.CANCEL`), a run that gave its folder back never touches it again (the
last two), only FFmpeg's own answer about its decoders is remembered (`ACT.CONVERTER.DECODE-COMPAT`), one way to measure a decoded
length (`ACT.SHARED.FFMPEG`), the command line's cover goes through the one M4B cover writer (`ACT.TTS.CLI`), and no shared layer
imports a tool (`ACT.LAUNCHER.PROCESS-ENTRY`).

**v0.9.0 P05-D (2026-12-16):** no feature added or removed (270; 267 required). Staging and the preparation hand-off moved
to `act/core/staging.py` and `act/core/preparation.py`, and their test module to `tests/core/test_staging.py`: five
test ids and one selection re-pathed, names unchanged. `ACT.MP3.STAGING-PUBLISH` names the shared
`staging.discard_directory` instead of the MP3 Tool's own removal; `ACT.SHARED.IMPORTING` and
`ACT.SETUP.CLEAR-DOWNLOADED-DATA.SAFETY` add `act/core/links.py` (`is_link`); `ACT.SHARED.M4B-STAGING`,
`ACT.MAKER.PREPARATION` and `ACT.METADATA.PREPARATION` follow the move. Every id `coverage.json` names was collected in the broad run.

**v0.9.0 P05-C (2026-12-16):** no feature added or removed (270; 267 required); no test id that coverage requires
changed. Reporting left `act/core/jobs.py` for `act/core/job_reporting.py`, and `coverage.json` names the module defining
each symbol. Added: `ACT.SHARED.JOB-CONTROL` (Cancel returns although a collection lands in the start it waits for),
`ACT.SHARED.PREFERENCES` and `ACT.SETUP.CLEAR-DOWNLOADED-DATA` (a closed window leaves no live Tk variable;
`act/ui/tk_objects.py`), `ACT.SETUP.FIRST-RUN.CANCEL` (the guardian's grace is waited only for somebody).

**v0.9.0 P05-B (2026-12-16):** no feature added or removed (270; 267 required); no test id that coverage requires
changed. The bootstrap is eleven modules (`src/act/runtime/bootstrap/`, Briefing §5): the 18 `coverage.json` sources
that named `bootstrap.py` now name the module defining each symbol, and the 16 static surface keys of the setup windows
name `first_run.py` or `dialogs.py`. Two per-file guard ids became one per module.

**v0.9.0 P05-A (2026-12-16):** no feature added or removed (270; 267 required). One path authority for the app's own
places (`act.core.paths`) and Windows' native-library loader limit measured (250): the Windows long-path folder limits
of `ACT.SETUP.LONG-PATHS` and `ACT.SETUP.LONG-PATHS.ENABLE` are 107 for the app and 106 for OmniVoice (116/115 before;
82/79 unchanged). Eleven parametrized boundary ids renamed one for one in `coverage.json`; two tests added to
`ACT.SETUP.LONG-PATHS` (the loader limit, Windows only, and the rule-probe agreement). `test_paths_authority.py` is new
and unmapped (a structure guard).

**v0.9.0 P04-B/C:** All 270 features retain their mappings. The production package is `src/act/`, the GUI entry is `src/act/__main__.py`, and both native launchers use `src/act/runtime/bootstrap/__main__.py`. The legacy release and voice sample helpers stay under `scripts/`. The speech quality corpus stays beside the sample helper for tests and developer tools.

**v0.9.0 P04-F1:** no feature added or removed (270). The QA corpus moved to `files/dev-tools/quality_corpus.py` beside the
sample helper (developer-only, content unchanged), and no tracked file remains under `scripts/`; the developer guidance
its READMEs held is in `Briefing.md` §4.

**v0.9.0 P04-A (2026-12-08):** one feature added (270): `ACT.LAUNCHER.PROCESS-ENTRY`, the `src/act` package skeleton and
the script-entry contract every process entry will follow (31 sources under `src/act`, its routine tests in
`test_process_entry_contract.py`, the source-boundary, layout and routing tests). `ACT.SETUP.CLEAR-DOWNLOADED-DATA.SAFETY`
gains a contract: `src/` is protected from every cleanup target. No user-visible feature changed: the application still
runs from `scripts/`. Until P04-F the inventory and the production guards read both `scripts/` and `src/act`.

**v0.9.0 PRE-P04-R1 (2026-12-08):** no feature added or removed (269); no application source changed; `coverage.json`
unchanged. Test only: one assertion in `test_verification_gate_contract.py`.

**v0.9.0 P03-D-R1 (2026-12-07):** no feature added or removed (269); no application source changed; `coverage.json`
unchanged. Test only: `engine_test_support.py`'s stand-ins take a platform, `test_cleanup_engine_lease.py` builds the
host's engine and gains one refusal control, and the Darwin skip policy names four Windows-only tests by exact id.

**v0.9.0 P03-D macOS (2026-12-07):** no feature added or removed (269); no application source changed. The env/ layout
was accepted natively on Apple Silicon (fresh install, three engines, offline use, independent repairs, recovery and
refusals). Test-only corrections: `test_first_run_setup_ownership.py` starts its three detached children under the existing
`child_entry.py` lifeline, so an interrupted pytest leaves none behind, and builds `env/.venv`; Mac portability fixes in
`test_bootstrap_host_macos.py`, `test_optional_tts_setup.py`, `test_engine_policy.py` and
`test_optional_setup_acquisition.py`. No required test id added, removed or renamed. The canonical Mac checkout's
developer commands now use `env/.venv/bin/python`.

**v0.9.0 P03-D Windows (2026-12-06):** no feature added or removed (269). The env/ layout was accepted natively on
Windows and the long-path constants measured: the app's deepest file is 177 characters and native library 143 (the app
folder limits are 82 without and 116 with Windows long paths); OmniVoice's 180/144 stands (79/115). In
`ACT.SETUP.LONG-PATHS.ENABLE` the 15 boundary ids became 13 at the new boundaries and four welcome/limit ids were
renamed. The developer passthrough (`shared/uv_runner.py`, a developer tool, not a feature) now refuses an unknown
`--engine` with a message instead of a traceback (`test_env_tooling.py`). Developer commands now use `env\.venv`.

**v0.9.0 P03-C (2026-12-06):** no feature added or removed (269). The generated environments moved into `env/`
(`env/.venv`, `env/.venv-engines/<engine>` and the base repair's transaction folders), a path change only;
`ACT.SETUP.DEPENDENCY-LOCK`, `ACT.SETUP.LAUNCH`, `ACT.SETUP.VENV-REPAIR`, `ACT.SETUP.ENGINE-LEASE` and
`ACT.SETUP.CLEAR-DOWNLOADED-DATA.SAFETY` gained `test_env_environments.py`; 25 parametrized ids renamed where the
long-path boundaries moved by four. A person sees the folder names in setup's messages change, and a folder of 84 to 87
characters now needs Windows long paths (provisional until P03-D measures).

**v0.9.0 P03-B (2026-12-06):** no feature added or removed (269). The app's own uv, managed Python and package cache moved
into `env/` (`env/uv`, `env/python`, `env/cache/uv`, with the verified archive `env/cache/mirror` beside the cache);
`ACT.SETUP.APP-PYTHON` and `ACT.SETUP.DEPENDENCY-LOCK` gained `test_env_tooling.py` (stage 0 and launcher places,
link refusal, the developer passthrough's target check) and `ACT.SETUP.LAUNCH` a BAT junction case at `env`. No behaviour a person
sees changed beyond the folder names in setup's messages. P03-B-R1 (2026-12-06): `ACT.SETUP.APP-PYTHON` gained two ids for
the macOS stage-0 export (each uv setting its own assignment; a real bash passes each value to a child process).

**v0.9.0 P03-A (2026-12-06):** no feature added or removed (269). The dependency manifests and locks moved to `env/` and
`env/projects/<engine>/` (byte for byte) and `src/act/runtime/env/env_paths.py` became the one place that names them; the
ACT.SETUP.DEPENDENCY-LOCK feature gained that module and `test_env_paths.py`. No behaviour a person sees changed.

**v0.9.0 P02-D (2026-12-05):** no feature added or removed (269). Installation phase closeout: verification data
corrected (stale darwin skip ids, real-engine skip reasons) and the refused-engine-folder message shortened so the TTS
controls stay on screen.

## Detailed maps

| Map | Covers |
|---|---|
| `files/dev-work/feature-map/README.md` | The maps' own index, how the inventory is kept honest, and the verification gate's own features (`ACT.GATE.*`) |
| `files/dev-work/feature-map/tts-audiobook.md` | TTS Audiobook: sources, voices and engines, Edge narration, local engines and their setup, publication, Cancel, Pause, Retry |
| `files/dev-work/feature-map/mp3-tool.md` | MP3 Tool: Books, tracks, metadata, Write ID3 Tags, Combine, artwork, numbering |
| `files/dev-work/feature-map/m4b-converter.md` | M4B Converter: whole book or by chapter, metadata modes, quality, decoding routes, naming and collisions |
| `files/dev-work/feature-map/m4b-maker.md` | M4B Maker: Books, ordering, chapters, metadata, artwork, Build M4B(s), naming and destinations |
| `files/dev-work/feature-map/m4b-metadata-editor.md` | M4B Metadata Editor: Save Tags, Clear All Tags, Remove Series Numbering, chapter titles, artwork |
| `files/dev-work/feature-map/cover-image.md` | Cover Image: browsing, size, crop or letterbox, numbered copies or replacement, corrupt inputs |
| `files/dev-work/feature-map/consistency-matrix.md` | The six tools side by side where a person expects them to behave alike |
| `files/dev-work/feature-map/shared-workflows.md` | Launcher, shared job/log/import/Book/output machinery, settings, appearance, Preferences, installation, launch, repair and optional assets |

The verification gate's own features (`ACT.GATE.*`) are mapped in the detailed maps' README. v0.9.0 P01-A retired heavyweight
admission (`ACT.GATE.ADMISSION`), the guarded runner (`ACT.GATE.GUARDED`), the installation qualifications and the per-file
review stamps; routine scenario verdict routing and copied-runner refusal keep their checks.

## Keeping it current

A new or renamed detailed map is added to the table above in the same commit
(`tests/repository/test_repository_contract.py` holds this index to the folder's real contents). Feature changes are
recorded in the detailed map and in `coverage.json`, as `files/dev-work/feature-map/README.md` describes; this
document changes only when the set of maps changes.
