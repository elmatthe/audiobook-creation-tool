## [Unreleased] — v0.9.0 (branch `0.9.0`; work in progress, not released)

**P07-B conservative Ruff tooling and the consolidated P07-C correction (2026-12-18).** Decisions: 2026-12-18 "v0.9.0 P07-B".

**Developers**
- Added: Ruff 0.17.8, a developer-only linter. It is pinned in the `dev` group of `env/pyproject.toml` (installed by `bootstrap --profile dev`, never by a user profile or a release), locked with `win_amd64` and `macosx_11_0_arm64` wheels (`env/uv.lock` gains only ruff), and configured in one place, the `[tool.ruff]` table of `env/pyproject.toml`. Run it from the repository root: `env\.venv\Scripts\ruff.exe check --config env/pyproject.toml src tests files/dev-tools files/dev-work/verification-gate` (macOS `env/.venv/bin/ruff`). The rule set is conservative (syntax errors, undefined names, misused comparisons and format strings, real Pylint errors, Bugbear less nine noisy codes); it passes on all 638 tracked Python files, and a test fails if a tracked file falls outside the targets. Nothing is reformatted or auto-fixed. The wider default set (2,299 findings, mostly test-fixture parameters) and the nine ignored Bugbear codes (239) are a recorded backlog, not hidden.
- Fixed: the sixteen real findings the first Ruff run found, with no behaviour change: a missing import in the base bootstrap and in the TTS panel, three test modules' missing imports or annotations, three callbacks that use an exception name after its handler (annotated with the reason), a bare expression and an import shadowed by a loop name in tests, and a zero-width space in a docstring.
- Fixed: a deleted or renamed test module is resolved function by function. Each function it defined is verified by a similar body in a surviving test, retired as `coverage.json` records, or left unresolved and said so; a file or function name only finds candidates; an unresolved module with no surviving reviewed test is a gap, and the surviving tests still run. A rename clears the old path's gap only for the same kind of file. Verified on 321 renamed modules in this repository's history (9,967 functions: 9,930 verified, 27 without a successor, 10 under half a body).
- Fixed: a P07-C test that wrote CRLF on Windows and compared it to LF now writes exact bytes.
- Collection 16,731 to 16,749 on Windows (the baseline derived from macOS's 16,734); all 270 features and 267 required ids and every reviewed feature test id preserved. `changed` `…210515_changed_2de0`: 7,165 passed, 358 skipped, 0 failed; `regression --component gate` 852 passed; focused contracts 717 passed; `quick` passes except `doc-links`, which fails only on the owner's local plan deletions. Native macOS confirmation of the dev install and the Ruff command is owed. No application file changed, nothing was released.

**P07-C source and test correspondence, the census ids and collection protections (2026-12-18).** Decisions: 2026-12-18 "v0.9.0 P07-C".

**Developers**
- `changed` verification of a `src/act` module now runs its reviewed feature tests and the test modules that import it (one hop; the nine hubs imported by more than 40 run their reviewed tests only), and always owes the regression component of what reaches it through others. A change to `core/paths.py` now runs `test_paths_authority.py`; a heavyweight test reached only by import is an owed qualification, not a gap.
- A deleted test is found by the test functions it defined, not by sharing a file name. Guards on the real tree hold the correspondence and that every test module is selectable.
- `coverage.json` gains `macos.census_reconciliation`: what became of each of the 37 census ids that no longer resolve (10 retired product, 15 retired installer or migration, 5 renamed, 6 renumbered, 1 unresolved: engine packages fetched by uv are not bounded by the consent's byte budget). The census itself is not edited.
- Collection 16,723 to 16,734 (12 added, 1 renamed away; unique ids; all reviewed feature test ids kept); all 270 features and 267 required ids preserved. P07-A's owed native macOS confirmation passed (gate component 717 passed; the 42 reconstructed selectors 2,212 passed). No application file changed.

**P07-A verification gate simplification and changed-file routing (2026-12-18).** Decisions: 2026-12-18 "v0.9.0 P07-A".

**Developers**
- The gate's execution plan no longer carries the guarded-group split (retired with the guarded runner in P01-A); the routine guard's marker contract moved into `tests/support/` beside `routine_effects.py` and every loader names that one file.
- `changed` verification now runs a changed source's reviewed feature tests and owes its component regression instead of ending INCOMPLETE for every source change; relocated, renamed and deleted tests and sources route, the legacy `scripts/` layout routes
  to the layout canary, and unresolved paths stay visible gaps. A guard holds that every coverage tool maps to exactly one regression component.
- Collection 16,714 to 16,720 (16 gate-only tests removed, 22 routing, loader and reader tests added); all 270 features and 267 required ids are preserved.

**Removed**
- Dead gate code: `git_changes.require_untracked_private` and `admit_index`, `verify.coverage_problems`, `RUNNER_SUPPORT`, a legacy launch root, an unused routing rule and 22 per-file routes of paths that no longer exist. No application file changed.

**P06 closeout, native Windows (2026-12-18).** Decisions: 2026-12-18 "v0.9.0 P06 closeout, native Windows".

**Developers**
- The Windows full gate on the P06 tree ran 16,714 tests with 16,067 passed, 647 skipped within policy and 0 failed, 55 of 56 native journeys and 267 of 267 required features; its verdict is FAIL for one journey only,
  `tts.kokoro-local`, whose application at Low integrity is refused Kokoro's engine lock (the documented, unchanged restricted-Windows condition; ordinary-integrity narration works). No application source, test or gate
  changed, and the accepted macOS full gate ran the same source and tests.
- A first Windows attempt was stopped when another project's native GUI tests shared the desktop and took the foreground from two journeys; the gate's refusals reported it as designed. A native gate run now waits for a desktop of its own.

**P06 closeout, native macOS (2026-12-18).** Decisions: 2026-12-18 "v0.9.0 P06 closeout, native macOS".

**Developers**
- The macOS full gate passes on the P06 tree (16,717 tests, 0 failed, 49 journeys, 267 of 267 required features), and the TTS Audiobook was checked natively on this Mac: real Kokoro and OmniVoice narration read back
  by a separate FFmpeg, Cancel in preparation, in synthesis and while paused, Pause and Resume, Retry Failed keeping its frozen voice, bitrate and folder, real mouse and keyboard in the Aqua window, a real Cmd+Q during
  narration, and the root `.command` with macOS's own Quit. No application source changed.

**Fixed**
- Three macOS-only tests (`test_macos_p5i_r3_remediation3`, `5`, `6`) patched `LOCAL_ENGINE_STOP_S` on the TTS panel after P06-F had moved it to `worker.py`; they never ran on a Mac until now and failed with `AttributeError`.
  They patch the worker now. Tests only; Windows skips them.

**P06-F TTS Audiobook refactor (2026-12-18).** Decisions: 2026-12-18 "v0.9.0 P06-F".

**Developers**
- The TTS Audiobook's panel is five modules: `features/tts/plan.py` (the frozen run options and the destination planner), `preparation.py` (the worker
  side of a Start; no Tk; the one module that reserves its run folder), `dispatch.py` (which engine converts one item), `worker.py` (one attempt's pool,
  its reporting and its settlement) and `panel.py` (4,221 lines before, 2,721 now). A Start prepares through the shared `act.core.preparation`; the tool's
  private copy of it is gone. Two unused worker-limit aliases and an unreachable timing fallback were removed. The tool looks, behaves, narrates and
  writes the same files as before (Edge, Kokoro and OmniVoice, 20 voices; real Kokoro and OmniVoice narration checked at ordinary integrity).
  P06-E's native Windows confirmation was run. The restricted-Windows `tts.kokoro-local` journey is still the documented FAIL.

**P06-E M4B Metadata Editor refactor (2026-12-18).** Decisions: 2026-12-18 "v0.9.0 P06-E".

**Fixed**
- Remove Series Numbering works on books whose series name is only their album, the way tone and Libation rips are tagged (the album is the
  name and the track number the position). Until now such a book failed with "lost its Series Name", and Retry Failed failed it again. The
  track number goes, the album stays, and the copy is published; a series name stored in a series or movement tag is still kept.

**Developers**
- The Editor's worker side of an action press is `features/m4b_metadata/preparation.py` (no Tk; the one module that reserves its run folder);
  `TOOL_KEY` and `ACTION_LABELS` are `plan.py`'s. Behaviour is otherwise unchanged. A macOS-only guard test that still read the Converter's panel for moved code reads its worker. P06-D's strict decoding, tail read and length check were
  confirmed on macOS's seeking route.

**P06-D M4B Converter refactor and audio integrity (2026-12-17).** Decisions: 2026-12-17 "v0.9.0 P06-D".

**Fixed**
- The M4B Converter no longer publishes a damaged or cut-short audiobook as if it were complete (ACT72-083). A file that ends before
  the audio it declares (an unfinished download or copy) is refused before anything is written, with a message that says so; a book
  whose audio FFmpeg cannot decode in part is refused at the file holding the damage, nothing of it is kept, and Retry Failed stays
  available; every finished file is measured by decoding it and must hold the audio the source holds, at any length. Until now one bad
  frame, a 2.9% truncation or any chapter of a second or less went through and the run said it succeeded. Sound books convert to
  exactly the same files as before.

**Developers**
- The Converter's worker side is `features/m4b_converter/worker.py` (no Tk; the one module that reserves its run folder), and
  `naming.py`, `commands.py` and `continuous.py` moved from `act.media.m4b` into the feature; `act.media.m4b.chapters` holds the
  segment times. The 3% drift guard (`DRIFT_TOLERANCE`) is replaced by `processing.length_problem`.

**P06-C M4B Maker refactor (2026-12-17).** Decisions: 2026-12-17 "v0.9.0 P06-C".

**Developers**
- The M4B Maker's worker side of a Build (reserving the run folder, planning it, releasing what a cancelled or refused run held) is
  `features/m4b_maker/preparation.py`, which loads no Tk; `plan.py` owns `TOOL_KEY`. The tool looks, behaves and writes the same files as before.

**P06-B MP3 Tool refactor (2026-12-17).** Decisions: 2026-12-17 "v0.9.0 P06-B".

**Developers**
- The MP3 Tool's run worker is `features/mp3/attempt.py` and its artwork widget `features/mp3/artwork_control.py`; the panel prepares a
  run through the shared `act.core.preparation`. The tool looks, behaves and writes the same files as before.

**P06-A Cover Image refactor (2026-12-17).** Decisions: 2026-12-17 "v0.9.0 P06-A".

**Developers**
- Cover Image's one 4,037-line panel file is five modules (`plan`, `processing`, `browser_model`, `browser`, `panel`); the tool looks and
  behaves as before. Its private preparation hand-off is the shared `act.core.preparation`; `next_version_path`, which nothing called, is gone.

**P05 closeout on macOS (2026-12-17).** Decisions: 2026-12-17 "v0.9.0 P05 final macOS closeout".

**Developers**
- Verification and documents only: the application, its tests and the gate are as P05-F left them. The full gate passes on macOS.

**P05-F reusable window code and appearance (2026-12-16).** Decisions: 2026-12-16 "v0.9.0 P05-F".

**Developers**
- Internal only, nothing a person sees. The shared window code is arranged by what it is for: who may touch Tk and the one
  update loop (`act.ui.main_thread`), the import controls (`act.ui.import_ui`), the run controls (`act.ui.job_ui`), the small
  helpers they and every panel share (`act.ui.widgets`) and the read-only output-folder lines (`act.ui.destination_hints`).
  `act.ui.theme` is the launcher's own look; every control's look is `act.ui.appearance`.
- Cover Image stops listening for the Light/Dark toggle when it closes, as the other five tools do.

**Removed**
- The Windows-only `ACT.*` styles for tool controls, unused since v0.6.6, and `act.core.output_paths`' registry of the
  panels' output-folder lines (`register_destination_hint`, `refresh_destination_hints`, `forget_destination_hints`).

**P05-E media, metadata, artwork and FFmpeg (2026-12-16).** Decisions: 2026-12-16 "v0.9.0 P05-E".

**Fixed**
- macOS: pressing Cancel while the M4B Converter was still examining its last (or only) book reported that book as
  unreadable and the run as finished with failures. It is now a cancelled run.
- macOS: pressing Cancel while the M4B Metadata Editor or the M4B Maker was checking a finished file could report that book as
  failed and offer Retry Failed for it. It is now Not attempted, like any other cancelled book.
- macOS: pressing Cancel at the moment the Converter asked whether an xHE-AAC book can be decoded made it refuse every xHE-AAC
  book until the app was restarted. The question is now asked again.
- M4B Maker and M4B Metadata Editor: starting a new run right after cancelling one could fail one of its books. The cancelled
  run's clean-up could remove the new run's working folder, because both had the same number. Finished books and source files
  were never touched.
- Command line only (`epub2tts-edge --format m4b --cover`): a PNG cover was stored labelled as JPEG. It now goes through the
  same cover writer as the app, and a picture that cannot be used is named with the reason.

**Developers**
- Shared media code no longer imports a tool. Reading and editing an M4B's tags (`act.media.m4b.tags`) and its chapter titles
  (`act.media.m4b.chapter_titles`) left `act.media.metadata`, loading a cover image is `act.media.artwork.images` for both
  containers, and the Converter's work on one output is `act.features.m4b_converter.processing`. FFmpeg commands, outputs,
  quality, speed, readiness checks and the pinned FFmpeg are unchanged.

**P05-D importing, Book workspace and output services (2026-12-16).** Decisions: 2026-12-16 "v0.9.0 P05-D".

**Developers**
- Internal only, nothing a person sees: the private staging and whole-Book publication the M4B Maker and Metadata Editor
  use (`act.core.staging`) and their press-to-worker hand-off (`act.core.preparation`) moved from `act.media.m4b` to
  `act.core`, unchanged. The MP3 Tool now removes its staging folder through the same bounded removal instead of its own
  copy. One link rule (`act.core.links.is_link`) serves outputs, importing and cleanup, so importing no longer loads the
  environment layer. Output folders, names, numbering, collision handling and what is removed are unchanged.

**Removed**
- `act.core.paths.next_output_dir` and `avoid_input_overwrite`, unused since v0.6.0 (outputs use `act.core.output_paths`).

**P05-C jobs, cancellation and process ownership (2026-12-16).** Decisions: 2026-12-16 "v0.9.0 P05-C".

**Fixed**
- Pressing Cancel could, very rarely, freeze the window for good if Preferences & Data or Clear Downloaded Data had been
  opened and closed earlier in the session. Both windows now clean up after themselves as they close. (Found by
  examination and reproduced on a Mac; Windows shares the code.)
- macOS: starting the app from `Setup_and_Run-audiobook-creation-tool.command`, and closing the app, ended about a second
  later than they needed to: the app waited that second for programs it had already seen end. What happens to running
  programs at a close, a crash or a force quit is unchanged.

**Developers**
- `act.core.jobs` (what a run is, and the controller that owns it) and `act.core.job_reporting` (its events, log, progress
  and time estimate) are two modules, one depending on the other one way. Nothing a person sees changed.

**P05-B bootstrap and runtime provisioning (2026-12-16).** Decisions: 2026-12-16 "v0.9.0 P05-B".

**Changed**
- Internal only, nothing a person sees: the start-up code (`src/act/runtime/bootstrap/`) is split from one 5,438-line
  file into eleven focused modules (shared places and log, environment ownership, setup's processes, dialogs, the base
  environment, optional engines, FFmpeg, repair, launch, first-run setup, the command line). Setup, launch, repair,
  ownership checks, messages, options and exit codes are unchanged; a healthy launch takes the same fast path (its
  health check measured no slower).

**P05-A shared paths, settings and configuration (2026-12-16).** Decisions: 2026-12-16 "v0.9.0 P05-A".

**Fixed**
- Windows: how deep the app's folder may be with Windows long paths switched on is now 107 characters (106 for
  OmniVoice), not 116 (115). Windows loads a program library by its full path only up to 250 characters, not 259, so
  in a folder of 108 to 116 characters setup used to offer to switch long paths on and then refused the folder anyway
  ("a program library could not be loaded"), and OmniVoice could be installed in folders of up to 115 characters,
  although from 111 one of its libraries cannot load there. Such a folder is now told plainly, before anything is changed or downloaded, to move
  somewhere shorter. The limit with long paths off (82, OmniVoice 79) is unchanged. README updated.

**Developers**
- One place spells the app's own folders: `act.core.paths` (`files/`, `files/runtime-data` with its logs, models and
  Hugging Face cache, `files/bin`, the settings file and `files/config/config.toml`). The bootstrap, the FFmpeg modules,
  the launcher, Kokoro, the setup probes and records, the engine records and locks, the asset stores, Clear Downloaded
  Data and the long-path probe take them from it instead of spelling them again; `act.runtime.env.env_paths` stays the
  one place for the environments and gains the one spelling of an environment's interpreter. Windows' path limits are
  spelled once, in `act.runtime.long_paths`. No folder moved.

**P04-F1 transitional cleanup (2026-12-14).** Decisions: 2026-12-14 "v0.9.0 P04-F1".

**Changed**
- OmniVoice's messages about choosing the processor or the GPU on a Mac, and the setup plan's note, now name the settings
  file where it is: `files/config/config.toml`.

**Developers**
- No tracked file remains under `scripts/`. The speech QA corpus is `files/dev-tools/quality_corpus.py`; the developer
  guidance from the old READMEs is in `Briefing.md` §4.

**D-90-1-R4 Windows closeout and pre-migration baseline (2026-12-09).** Decisions: 2026-12-09 "v0.9.0 D-90-1-R4".

**Developers**
- The close-during-work qualification no longer reports PASS when one of its arms' records could not be kept: that record
  stays on disk with the run's scratch instead of being removed with it. No application change.

**D-90-1-R2 Windows verification and an Edge Cancel correction (2026-12-08).** Decisions: 2026-12-08 "v0.9.0 D-90-1-R2".

**Fixed**
- Cancel during Edge narration: a Cancel clicked just as a sentence was about to be sent could still let that one
  request reach the voice service (it was abandoned a quarter of a second later and nothing was saved). Now no request
  is started once Cancel has been accepted, in both Edge routes and on retries.

**Developers**
- New tests prove two things only the Converter's native journeys checked before: a typed MP3 quality really changes
  the encoded file, and Cancel during a late chapter finishes within 5 seconds.
- A verification wording correction and a gate fix: the close-during-work check keeps its diagnostic records when it
  times out.

**P04-A package skeleton and process-entry contract (2026-12-08).** Decisions: 2026-12-08 "v0.9.0 P04-A". The app still
starts and runs exactly as before, from the same launchers.

**Developers**
- New `src/act/` package: the future home of the app's code, empty for now apart from its folder structure. Running it
  directly (`python -m act`) says it is not the way to start the app yet and names the launchers.
- Every program the app starts will find its own code the same way, from its own location, whichever Python runs it and
  wherever it is started from; this was proved on the app's own Python and both installed voice engines' Pythons.
- Clear Downloaded Data can never reach the new `src/` folder.
- The checks that guard the app's code now also cover `src/act/`, and a Windows skip limit that P03-C left too low was
  corrected (56 to 58).

**PRE-P04-WIN native Windows regression closeout (2026-12-08).** Decisions: 2026-12-08 "PRE-P04-WIN". Nothing in the
app or its tests changed; documents only.

**Developers**
- The P03-D-R1 and PRE-P04-R1 test corrections were run on Windows: 0 failures. The run still fails one skip limit
  that P03-C left too low on Windows (58 skips against 56); a correction is proposed for review.

**PRE-P04-R1 verification contract correction (2026-12-08).** Decisions: 2026-12-08. Nothing in the app changed.

**Fixed (developers)**
- Three verification self-tests that failed on a Mac now expect the run record as it has been since the retired
  heavyweight admission was removed.

**P03-D-R1 macOS verification closeout (2026-12-07).** Decisions: 2026-12-07 "v0.9.0 P03-D-R1". Nothing in the app
changed.

**Fixed (developers)**
- The test that clears the app's environment beside an installed voice engine now builds that engine the way a Mac does,
  and passes there; a companion test shows an engine on a foreign or redirected Python is still refused.
- Four Windows-only tests that a Mac skips are now named in the Mac's skip policy.

**P03-D macOS native acceptance and canonical Mac transition (2026-12-07).** Decisions: 2026-12-07 "v0.9.0 P03-D
macOS". On an Apple Silicon Mac a fresh copy installed the app, Kokoro and OmniVoice into `env/` through its `.command`,
narrated real speech with Edge, Kokoro and OmniVoice (OmniVoice on the Mac's GPU; Kokoro and OmniVoice also with the network
denied), repaired the app and each engine on its own, recovered from an interrupted and from a failed repair, and refused,
without changing anything, environments, records and folders it could not prove were its own; nothing in the app needed a
fix.

**Fixed (developers)**
- A test module that starts helper processes in their own sessions no longer leaves them running when the test run is
  killed or interrupted.
- Several tests that failed on a Mac since the environments moved into `env/` (a test helper's name clash, a Windows
  simulation that checked the Mac's disk format, a missing project file in a test sandbox) now run there.

**Changed (developers)**
- Developer commands on the Mac checkout run the `env/.venv` environment.

**P03-D Windows native acceptance and canonical environment transition (2026-12-06).** Decisions: 2026-12-06 "v0.9.0
P03-D Windows". On Windows a fresh copy installed the app, Kokoro and OmniVoice into `env/`, narrated real speech
with Edge, Kokoro and OmniVoice (Kokoro and OmniVoice also with the network off), repaired each engine on its own and
refused, without changing anything, environments it could not prove were its own; nothing needed a fix there.

**Changed**
- Windows folder-length limits are now measured on real installs: the app's folder may be 82 characters without Windows
  long paths and 116 with them (79 and 115 when OmniVoice is installed). They replace the provisional limits of P03-C.

**Changed (developers)**
- Developer commands in this repository run the `env\.venv` environment.

**Fixed (developers)**
- The developer `uv` command names an unknown `--engine` in one sentence instead of showing a Python traceback.
- Two packaging tests still looked for the dependency files and the macOS environment at their earlier places.

**P03-C generated environments into `env/` (2026-12-06).** Decisions: 2026-12-06 "v0.9.0 P03-C".

**Changed**
- The app's Python environments now belong in its `env` folder: `env/.venv` (the app's own packages) and
  `env/.venv-engines/kokoro` and `env/.venv-engines/omnivoice` (the voice engines), with a repair's temporary folders beside
  `env/.venv`. Nothing is moved: this version is installed fresh, and the environments an earlier version made at the top
  of its folder are not used, repaired or removed by it.
- Windows folder-length limits are four characters shorter while they are re-measured for the new places (83 characters
  without long paths, 119 with; OmniVoice 79 and 115). A copy extracted twice into Downloads may now need Windows long paths,
  which the first-run window offers.

**Security**
- Setup, repair and Clear Downloaded Data refuse an `env` folder reached through a link before they make, use or remove
  anything; Clear Downloaded Data removes exactly `env/.venv` and never `env` itself, its projects, tools, caches or the
  engines' environments.

**P03-B stage-0 tooling and launcher consolidation (2026-12-06).** Decisions: 2026-12-06 "v0.9.0 P03-B".

**Changed**
- The app's own uv, Python and package cache now live in its `env` folder: `env/uv` (the pinned uv 0.13.10),
  `env/python` (CPython 3.12.15), `env/cache/uv` (the package cache) and `env/cache/mirror` (the verified Python archive,
  kept beside the cache so tidying the cache never deletes it). Both setup launchers and their first steps use these
  places; pinned versions, hashes and the download question are unchanged. What earlier versions kept in
  `files/runtime-data` (`uv`, `uvc`, `python`) is left as it is and no longer used.

**Security**
- Setup refuses a link (junction or symbolic link) at `env` or any of its tool folders before writing, downloading,
  unpacking or running anything there; every uv call checks the same before it starts; the developer `uv` command checks
  the environment it is aimed at.

**Fixed (P03-B-R1, 2026-12-06; found by independent review)**
- On a Mac, first-time setup and repair would not have installed the app's Python into `env/python`: a missing space in
  the setup script ran two settings together, so the package-cache setting was wrong and the install-place setting was
  never given. Corrected before any release; a new test has bash itself check each setting.

**P03-A environment path authority and manifest relocation (2026-12-06).** Decisions: 2026-12-06 "v0.9.0 P03-A".

**Changed**
- The base project's `pyproject.toml` and `uv.lock` moved to `env/`, and each engine's (Kokoro, OmniVoice) from
  `scripts/tts/engines/<engine>/` to `env/projects/<engine>/`, byte for byte: no package, pin or lock changed, so
  nothing is reinstalled and no environment is rebuilt. The environments and the managed Python, uv and package cache stay
  where they were (P03-B and P03-C move them). Release ZIPs carry the six files under `env/`.
- One standard-library module (`scripts/shared/env_paths.py`) now names where those projects, the environments and the
  tooling are; setup, repair, the engine installers, maintenance, release packaging and the developer commands use it.
- Every uv command names its project and its environment; an environment is accepted only with its own project, so a
  command can no longer aim an engine's environment at the base project or create an environment inside `env/`.

**P02-D installation phase closeout (2026-12-05).** Decisions: 2026-12-05 "v0.9.0 P02-D".

**Fixed**
- On the smallest window, the message about a voice engine folder the app did not make no longer pushes Start, Pause,
  Cancel and the output controls off screen. The message is shorter; what happens to the folder is unchanged.

**P02-C current-version setup and repair (2026-12-05).** Decisions: 2026-12-05 "v0.9.0 P02-C unknown engine folders".

**Changed**
- A folder where a voice engine belongs (Kokoro, OmniVoice) that this copy of the app did not make is no longer moved
  aside, adopted or run. It is left exactly as it is, and the app says to move it out of the app's folder (keep it) and
  choose Install & Continue. This includes engines installed by earlier v0.9.0 development builds, and engines in an app
  folder that was moved or copied.
- If a failed repair cannot put the previous environment back, the message now says where it is and not to delete it.

**Removed**
- Unused checks and helpers for situations the ownership record already decides.

**P02-B-R2 native Windows qualification (2026-12-05).** Decisions: 2026-12-05 "v0.9.0 P02-B-R2 native Windows
qualification". No change you would notice: real setup, repair, a failed repair, an interrupted repair, recovery and
launch were checked on Windows; only tests and the developer verification policy changed.

**P02-B-R2 native macOS qualification (2026-12-05).** Decisions: 2026-12-05 "v0.9.0 P02-B-R2 native macOS
qualification".

**Fixed**
- A damaged record of the app's environment (a value of an unexpected kind in it, or one nested far too deeply) is
  refused with the usual message instead of stopping the start with an error.
- The app never makes its runtime-data folder, nor writes its environment record, through a folder that is a link to
  somewhere else.

**P02-B-R2 — environment ownership, recovery and launcher correction (2026-12-05).** Decisions: 2026-12-05 "v0.9.0
P02-B-R2 environment ownership record".

**Changed**
- The app now keeps a small record of the environment folder (`.venv`) it made, in
  `files/runtime-data/base-environment.json`, and uses, repairs or replaces only that very folder. A `.venv` it did not
  make -- including one made by an earlier version, one copied from somewhere else, or this copy's own after the app's
  folder was moved or copied -- is never used, changed or deleted: the message says to extract this version into a new,
  empty folder and start it from there.
- A repair, and first-time setup over an existing environment, keeps the previous environment until the new one has
  installed its packages and passed every check; if anything fails, the previous one is put back.
- Windows: an app folder on a drive that cannot tell folders apart reliably (FAT or exFAT; a USB stick, for example) no
  longer sets the app up there; the message asks for a folder on an NTFS drive.

**Fixed**
- The app no longer runs a Python it cannot show it installed: not through a folder link inside `.venv`, not a
  `python.exe` put in place of the one it installed, and not to decide whether an unknown environment can be trusted.
- Both launchers start only the app's own Python, at its exact version folder (Windows no longer picks any other Python
  release that happens to be in the folder; macOS no longer runs the Python inside `.venv` first). If a folder on the way
  to it is a link to somewhere else, the launcher says so and changes nothing.
- Finishing an interrupted earlier repair acts only on the folders that repair recorded: a `.venv.replaced` or
  `.venv.discarded` folder the app did not record is kept as it is, a folder holding earlier voice engines is never
  moved, and a folder put in place of the one a repair made is never deleted.
- A healthy app no longer turns into a repair because an unrelated `.venv.replaced` folder sits beside it.
- If an earlier repair's leftover could only be partly deleted (a program still had a file open) and you then say No to
  a download, the message says so instead of "Nothing was changed".

**P02-B-R1 — installation safety correction (2026-12-04).** Decisions: 2026-12-04 "v0.9.0 P02-B-R1 installation
ownership".

**Changed**
- The app uses, repairs or replaces its environment folder (`.venv`) only when that folder shows this copy of the app
  built it on its own Python. One built by another program or by another copy of the app, or built before the app's
  folder was moved, is no longer rebuilt automatically: it is left exactly as it is, and the message says to delete the
  `.venv` folder yourself if it holds nothing you need (the app then builds a new one). To use the app somewhere else,
  extract a fresh copy there.

**Fixed**
- Windows: the launcher no longer runs the Python inside `.venv` to decide whether it can be trusted; it asks with the
  app's own Python first. Starting the app is as fast as before.
- Finishing an interrupted earlier repair no longer puts back a set-aside `.venv.replaced` folder the app cannot show it
  made, and the app never deletes anything through a folder link.
- If you say No to a repair's download question just after the app finished an earlier repair that had stopped part-way,
  the message now says what it finished, instead of "Nothing was changed".

**Known issue**
- macOS: the launcher still starts the Python inside `.venv` once before the app checks that folder. A folder the app did
  not build is then refused, and nothing in it is changed or deleted.

**FIX-MP3-01 — MP3 timing investigation and stricter length checks (2026-12-04).** Decisions: 2026-12-04 "v0.9.0
FIX-MP3-01 MP3 timing".

**Fixed**
- MP3 Tool: a track whose length differs from its source's (plus the Time you set) by more than one MP3 frame (about
  26 ms) is no longer published. Before, up to 2 % was accepted: 19 seconds on a 16-minute chapter. Combine now checks
  every prepared track the same way, and the combined file's total to within a frame plus a sample per track.
- MP3 Tool: an output whose length header (the length players show) disagrees with its audio is not published.
- `combined_time-stamps.txt`: a time that rounds up to a whole minute or hour now carries (`16:00.000`, never
  `15:60.000`). Every other time is written exactly as before.

**Investigated, nothing to change**
- Combined MP3s and their timestamp sheets were already correct: in four real 50-chapter Books every chapter starts
  exactly where its sheet says. Existing files do not need rebuilding. Some players seek in a very long MP3 with its
  built-in seek table, which is coarse at that length (one step is about three minutes of audio), so after a seek such a
  player can show a time tens of seconds away from the audio it plays.

**P02-B — mandatory offline-first installation gating retired (2026-12-04).** Decisions: 2026-12-04 "v0.9.0 P02-B
mandatory offline-first installation gating retired".

**Changed**
- Installing or repairing the app's Python packages may need the internet. The app now asks first, before it changes
  anything, and then installs in one step, reusing every package file already kept on this computer and downloading only
  the rest. If you choose No, nothing is changed and it says so. Starting first-run setup is still that agreement.
- Installing the Kokoro voices (Install & Continue) installs their packages in one step under the agreement you gave on
  the review screen, reusing what is kept on this computer. A launch still never downloads anything for Kokoro: it makes
  the Kokoro voices whole only from the files already kept, and otherwise points to Install & Continue.
- The download question, the repair messages and Repair App Environment… no longer promise that later repairs work
  offline: kept package files are reused when they are there.
- spaCy's English model kept on this computer is reused when it is valid; when it is missing or damaged, the voice setup
  downloads the approved file with your agreement and checks it, as before.

**Fixed**
- A folder named `.venv` that the app cannot show it built (no readable `pyvenv.cfg`, or a link) is no longer set aside
  and deleted by a repair or by first-run setup, and the app no longer runs a program inside it to judge it. It is left
  exactly as it is, and the message says to delete it yourself if it holds nothing you need. An interrupted earlier repair
  never deletes such a folder either. (Found by the independent review of P02-A; no data loss was observed.)

**P02-A — cross-version migration retired (2026-12-04).** Decisions: 2026-12-04 "v0.9.0 P02-A cross-version migration
retired" (owner decision D-90-2).

**Removed**
- Preferences & Data › Remove Earlier-Version Files… and everything only it used (owner decision D-90-2). Files an
  earlier version left on the computer are never offered for removal or removed by this version.
- Migration from an earlier version's installation: the earlier interpreter `files/runtime-data/python` is no longer
  used or recognised; an environment pip built is no longer rebuilt in place; Kokoro is no longer moved out of an
  earlier app environment; voice engines kept inside an earlier `.venv` (`.venv/engines/…`) are no longer carried into
  a rebuilt one; OmniVoice's earlier nested (`.venv/engines/omnivoice`) and sibling (`.venv-omnivoice`) engines are no
  longer used, adopted or moved aside (with their two long migration messages).
- The start-up notice about a leftover pre-v0.6.7 `scripts/Universal` folder.

**Changed**
- v0.9.0 is installed in a new, empty folder. An app environment this version's uv did not build, or one that holds an
  earlier version's voice engines, is never replaced, set aside or deleted: the repair and first-run setup leave it
  exactly as it is and say that this version is installed in a new, empty folder. An interrupted earlier repair whose
  environments hold such folders is left as it is. A copy whose only OmniVoice engine is an earlier one shows the
  OmniVoice voices as not installed until OmniVoice is installed (Install & Continue).
- README's in-development note says so.

**P01-E — the three remaining engines consolidated; P01 complete (2026-12-04).** Decisions: 2026-12-04 "v0.9.0
P01-E retained-engine consolidation".

**Changed**
- One engine policy on every platform: Windows and macOS offer the same 3 engines and 20 voices; the per-platform
  roster, its substitution of the default voice for a voice a platform did not offer, and the sample helper's
  "NOT OFFERED" path are gone. Real platform differences (OmniVoice's NVIDIA/Apple Silicon requirements and wording,
  Windows Job Objects and POSIX process groups) are unchanged.
- A voice identity that is not a registered voice is refused everywhere it can arrive, never substituted: besides the
  14 removed voices, an unknown engine and an unknown voice id of a registered engine (a known engine no longer makes any
  voice id valid). Retry Failed and the conversion worker now check the voice, not only its engine; model status and
  Install & Continue never call such an identity installed or installable; the sample helper refuses it before any
  engine is imported.
- Optional-setup components are accepted only when registered; an engine that needs no install (Edge) is "not an
  optional component".
- The common setup lock every install, repair and cleanup takes moved to `files/runtime-data/locks/setup.lock` for every
  holder at once (it was `files/runtime-data/qwen3/setup.lock`). An earlier version's file there is left untouched.
- Wording: Windows' Clear Downloaded Data line for the voice models now says Kokoro's models are installed again through
  Install & Continue (not "downloads again when needed"); a Mac's repair confirmation and environment line name "the
  installed voice engines" (not OmniVoice alone). The launcher's TTS line and the setup plan's package note are one text
  each (they were already identical).
- `batch_convert` (developer command line): an unregistered `--speaker` is refused even with `--label`.

**Fixed (verification only; no application change)**
- Two tests still expected an empty run folder to stay after a run that wrote nothing; since v0.8.2 such a folder is
  given back, and the tests now say so. The base lock test reads the lock as committed, so a CRLF checkout no longer
  fails it.
- Fifty-two verification-map entries named a parametrized test by its bare name (a full run held to the exact
  collection called them dead); they now list each exact test. A worker test of the sentence data now freezes a
  registered voice.

**P01-D — Chatterbox Turbo removed (2026-12-04).** Decisions: 2026-12-04 "v0.9.0 P01-D Chatterbox Turbo removed
completely".

**Removed**
- Chatterbox Turbo: its six cloned voices (Chatterbox - Female 1, Female 2, Male 1 to Male 4), the `chatterbox` setup
  component, the engine's environment module, synthesis module, worker adapter, launch probe, self-heal and move out of an
  earlier environment, its install-depth rule, pinned model files and health probe, its uv project and lock, the six
  Chatterbox clone recordings, the six Chatterbox voice previews, its speech route, the
  `--chatterbox-eval`/`--chatterbox-candidates` sample modes, and the Chatterbox-only tests and developer tool.

**Changed**
- Windows and macOS offer the same 20 voices from three engines (Edge 5, Kokoro 9, OmniVoice 6). Steffan stays the
  default; the retained voices, presets and narration are unchanged.
- A Chatterbox voice, the engine and its setup component are refused like Qwen3's, never substituted: Start with one
  names it and starts, installs and downloads nothing; selection, Retry Failed, a frozen run, setup requests and the
  acquirer refuse it. Fourteen retired voices in all.
- The first-run window offers two optional voice choices on both platforms (Kokoro checked, OmniVoice unchecked).
- The Windows launcher's TTS line and the setup plan's Windows notes name Kokoro and OmniVoice only.
- The release ships 6 clone reference recordings (OmniVoice's).
- An earlier version's Chatterbox environment, models and data are never used, created, changed or deleted.

**P01-C — Qwen3-TTS removed (2026-12-03).** Decisions: 2026-12-03 "v0.9.0 P01-C Qwen3-TTS removed completely".

**Removed**
- Qwen3-TTS: the two CustomVoice voices (Qwen3 - Aiden, Qwen3 - Ryan) and the six Qwen3 cloned voices, the
  `qwen3-customvoice` and `qwen3-base` setup components, the engine's runtime, installer, worker, wheels, clone setup and
  install dialogs, its uv project and lock, the models manifest, the six Qwen3 clone recordings and their transcript
  bundle, the eight Qwen3 voice previews, its speech route, and the Qwen3-only tests and developer tools.
- `developer_mode` (`[development]` in `config.toml`) and the reference-transcript workflow it gated. An old
  `[development]` entry is now an unknown key: mentioned once and ignored.

**Changed**
- Windows offers 26 voices (Edge 5, Kokoro 9, Chatterbox Turbo 6, OmniVoice 6); macOS 20 (Edge, Kokoro, OmniVoice).
  Steffan stays the default; the retained voices, presets and narration are unchanged.
- A removed voice is refused, never substituted: Start with one names it and starts, installs and downloads nothing;
  a request to install a removed component is refused the same way; the conversion dispatch refuses an unknown local
  engine instead of falling through to Edge.
- The first-run window offers three optional voice choices on Windows (Kokoro, Chatterbox, OmniVoice).
- Installs and the environment lease no longer take the Qwen3 engine's own locks (the common setup lock and
  OmniVoice's stay); the download User-Agent is `ACT-Setup`. Busy, cleanup and repair messages no longer name Qwen3.
- The release ships 12 clone reference recordings (6 OmniVoice, 6 Chatterbox).

