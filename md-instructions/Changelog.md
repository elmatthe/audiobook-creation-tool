# Changelog

All notable changes to the Audiobook Creation Tool are recorded here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Version numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

**Convention:**
- During active development, log work-in-progress under `[Unreleased]` with one entry per session.
- When a phase from `IMPLEMENTATION_PLAN.md` is complete, note it as a sub-bullet.
- On release, rename `[Unreleased]` to `[X.Y.Z] - YYYY-MM-DD` and start a new `[Unreleased]` section above it.
- Categories: **Added** / **Changed** / **Fixed** / **Deprecated** / **Removed** / **Security**.

---
### Release-history index (navigation only; added by Phase 0B on 2026-11-25)

Nothing is rewritten. Since DOC-1 (v0.8.2 Phase 2, 2026-11-27) this file keeps the 0.8.x sections; the sections from `[0.7.3]`
down moved unchanged, byte for byte, to [v0.6.7 to v0.7.3](../files/documentation-history/changelog/Changelog-v0.6.7-to-v0.7.3.md) and
[v0.1.0 to v0.6.6](../files/documentation-history/changelog/Changelog-v0.1.0-to-v0.6.6.md). Find a section with its heading text.

- `[Unreleased]` — v0.9.0 work in progress on branch `0.9.0` (from P01-C, 2026-12-03; P01-D, P01-E and P02-A 2026-12-04; to P04-A 2026-12-08; not released).
- `[0.8.2]` — published 2026-12-02 (UTC), Windows and macOS; tag `v0.8.2` at `7f7ffc9` (archives built from `2aadeaa`).
- `[0.8.1]` — published 2026-11-21 (UTC), Windows and macOS; shipped on a maintainer exception.
- `[0.8.0+macos.1]` — macOS-only revision; never tagged separately, it shipped inside 0.8.1 (its heading still reads as a candidate, as written then).
- `[0.8.0]` — 2026-11-14, OmniVoice; Windows release on maintainer-accepted evidence.
- `[0.7.3]` — 2026-11-12 hotfix; then `v0.7.2 release-readiness history` and the `[Unreleased] — v0.7.2 Phase …` blocks (Phases 3 to 9), then one plain
  `[Unreleased]` block holding the v0.7.0-era and v0.6.7-era work before `[0.7.0]` (2026-11-02).
- `[0.6.6]` — 2026-09-30 (the v0.6.x checkpoint history is inside and below it).
- `[0.5.0]` 2026-07-06, `[0.4.0]` 2026-06-05, `[0.3.2]` and `[0.3.1]` 2026-06-04, `v0.2.0 — Installer Hardening (macOS)`, `[0.1.3]` to `[0.1.0]` 2026-05-29/30.
- The file ends with early planning residue (`Decisions (Phase 0)`, `Open Questions`, `Session Log`); treat it as history.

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

## [0.8.2] - 2026-12-02

**Published (2026-12-02, owner-authorized).** GitHub release https://github.com/elmatthe/audiobook-creation-tool/releases/tag/v0.8.2 (stable, latest), tag `v0.8.2` at
`7f7ffc900ab5af6f8543accb2aee06228e97c5f6`. Attached: `AudiobookTool-Windows-v0.8.2.zip` (12,794,761 bytes, SHA-256
`bd9683db50faa6c13f2478c566ae8dbb858b624fe3b259cb8af7e442df3ce113`) and `AudiobookTool-MacOS-v0.8.2.zip` (12,795,581 bytes,
`a0882ab3b3eba8c61e6d6b816cdae73f09210cfdc0ada5a83714c6376cd6609d`), exactly the accepted pair built from `2aadeaa`; GitHub's
asset digests match. The ZIPs' own README predates publication and was not rebuilt. The sections below keep their
pre-publication wording as history.

**HOME-MacOS final acceptance and local promotion (2026-12-02; documents only, no application change)**
- The macOS ZIP (`a0882ab3…`) passed its first run on HOME-MacOS. The launcher asked consent, then came setup, the Kokoro
  install and the ready window. Edge and Kokoro narrated, Quit and relaunch were clean, and the four shared corrections
  (Summary wrap, Cancel progress, empty run folders, failure reasons) were confirmed on Aqua. OmniVoice narrated in the
  canonical Mac checkout from its carried v0.8.1 environment.
- The pair was rebuilt on the Mac from `2aadeaa`'s blobs byte-identical to the Windows-accepted SHA-256s, and the
  original manifest (`9528579a…`) was regenerated byte for byte. Both are promoted to the ignored
  `dist/AudiobookTool-v0.8.2/` with `release.py promote`. Not tagged, published or uploaded.
- The Mac's primary checkout moved to `master` and migrated its v0.8.1 environment offline through the normal `.command`.
- v0.9.0 scope recorded for planning only (Decisions, 2026-12-02): Chatterbox Turbo and Qwen3 removed; Edge, Kokoro and
  OmniVoice kept; a simpler repository with environments under one folder.

**Merge and HOME-PC consolidation (2026-12-02; documents only, no application change)**
- `master` fast-forwarded to `e5433d0` (application code `2aadeaa`). The candidate archives built from `2aadeaa` are
  kept unpublished with their original manifest; their contents equal `e5433d0`.
- The canonical HOME-PC checkout runs v0.8.2 after the app's own offline environment migration. `AGENTS.md` gained
  the workspace and storage rules (§10). The development clone `C:\ACT-Dev`, other ACT scratch and redundant copies
  were removed after their records were consolidated.
- Still owed before publication: the macOS ZIP first run and a short check of the four UI corrections on a Mac.
  Known limits are unchanged: Windows OmniVoice under Smart App Control, and one Qwen3 first-attempt crash under memory
  pressure (Retry succeeded). Deferred to v0.9.0: Maker tag prefill and Editor artwork resizing.

**Windows application closeout (2026-12-02, HOME-PC; Application-First rule)**
- Changed: the Activity Summary wraps at word boundaries in every tool, so nothing is cut at the minimum window width;
  Detailed keeps one line per entry.
- Changed: the line under the progress bar shows the file being worked on ("Converting chapter.txt"), never an internal
  id, and is empty once a run has ended; a TTS file stopped or skipped by Cancel no longer counts, so a cancelled run
  never reads "100%".
- Changed: a failed or cancelled run that wrote nothing gives its empty numbered output folder back (at once when nothing
  can be retried; otherwise when a fresh run replaces it or the tool closes). Only the tool's own empty run folder;
  partial outputs, links and other folders are never touched. Open Output Folder then shows the tool's folder.
- Changed: a failed TTS file's Summary line says why, in one short line without folder paths; Detailed keeps everything.
- Fixed: a cancelled M4B Converter run that kept nothing no longer names or opens a folder that no longer exists.
- Verified natively on Windows by the agent through the normal launcher: Edge, Kokoro, Chatterbox Turbo, Qwen3
  (CustomVoice and a cloned voice), Pause/Resume/Cancel, Retry Failed, all six tools, the 13-book 3,282-track MP3
  workload tests. OmniVoice could not start under Smart App Control (a Windows platform limitation, reported by the app).
  [Closeout](../files/plans/ACT-v0.8.2-Application-Closeout.md)
- Verified: the Windows distributable ZIP built deterministically from the committed candidate; its first run
  (consented downloads, Kokoro) reached the window and narrated with Edge and Kokoro.
- Deferred to v0.9.0: M4B Maker prefilling metadata from MP3 tags; optional artwork resizing in the Metadata Editor.

**Application-focused closeout (2026-12-01; Application-First rule)**
- Fixed: on macOS, Edge narration failed with "the launch gate of ffprobe did not identify itself" once the launcher's
  Terminal window had closed (the app window kept the revoked tty as stdin, and FFmpeg's launch gate died at start).
  The window now starts with standard input from the null device; Windows is unchanged.
- The six tools, Edge and Kokoro, Pause/Resume/Cancel, resizing, Dark mode, Quit and a targeted repair were verified
  natively through the normal launcher by the agent. [Closeout](../files/plans/ACT-v0.8.2-Application-Closeout.md)
- Added: the committed root `AGENTS.md` with the permanent Application-First rule (D-5 amended for that file only).

**Phase 9 accelerated release closeout (Revision 46, 2026-12-01)**
- The owner deferred strict Windows offline qualification, AppContainer feasibility and the desktop-route boundary
  integration to v0.9.0. Both scenarios remain blocked. Independent review accepted the exact Darwin skip rule and closed
  the consent clipping finding in the tested desktop configuration. A separate-session cleanup gap keeps macOS
  heavyweight admission blocked. [Disposition](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-accelerated-release-closeout-and-macos-admission-revision-46)

**Phase 9 macOS independent disposition and spaCy ownership (Revision 42, 2026-12-01)**
- Independently accepted 98 fixture corrections. The acquisition unit now checks that uv will use this copy's Kokoro
  interpreter before fetching the spaCy wheel and again before installation under the runtime-use lock. Both original
  cases pass on macOS. HOME-PC and separate independent review of the production guard are pending. Finding 9A-03 remains open.
  [Disposition](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-disposition-and-spacy-ownership-revision-42)

**Phase 9 macOS routine fixture campaign (Revision 41, 2026-12-01; agent-verified, awaiting independent review)**
- 98 of the 100 remaining macOS routine cases pass after test-only corrections to the Windows simulation's native
  seams; two spaCy interpreter-link variants await a planning decision. Finding 9A-03 remains open.
  [Disposition](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-routine-fixture-campaign-revision-41-claude-code-2026-12-01-for-codexs-independent-review)

**Phase 9 Windows-native routine follow-up (Revision 40, 2026-12-01)**
- Independent Windows regression accepted the Revision 38 fixture and policy corrections. All 399 requested and guard
  nodes were accounted for, including 128 approved skips. Finding 9A-03 remains open for further macOS proof.
  [Windows disposition](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-windows-native-follow-up-revision-40)

**Phase 9 macOS routine remediation (Revision 39, 2026-12-01)**
- Independent review accepted macOS dialog collection, managed-Python fixtures and two portable test contracts at routine
  scope. The native macOS stderr/protocol regression is closed at stand-in worker scope. The Windows control remains
  due, along with the remaining macOS fixtures, build qualification and force-quit desktop test. [Independent review](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-review-revision-39)

**Phase 9B-2 test-contract closure (2026-11-30)**
- The gate now checks exact scenario recipe bytes before launching a routine fixture. Routine tests exercise BLOCKED verdict
  routing and observed arguments, with separate refusal checks for copied real runners. 9A-07 is independently accepted at
  Windows source and inert-verification scope. Native qualification and real full verification remain NOT RUN.

**Independent verification (Phase 9B-2, 2026-11-30)**
- Tightened the console deadline, supervision and recovery evidence. Windows stages use global Job Objects and a
  completed heavyweight PASS requires agreeing act-admission/2 evidence. The two withheld full-run contracts return
  to planning. Both Windows scenarios and macOS admission remain BLOCKED. Native qualification is NOT RUN.

**Changed (developers: reduced heavyweight admission, v0.8.2 Phase 9B-2, 2026-11-30; HOME-PC, agent-verified with routine and native inert tests, not yet independently verified; the app's behaviour is unchanged for every user path)**
- A full verification run or a qualification scenario now starts nothing heavyweight until the owner authorizes that one
  run at the console, after seeing exactly what it will run. Only one such run can proceed on the machine at a time, the
  authorization is used up when the run is admitted and never given back, and a run that is interrupted or cannot prove
  its cleanup blocks the next one until the owner recovers it by hand. On macOS this kind of run stays blocked.
- Two small development-tool defects already present at the start were fixed: an unclassified gate helper and two
  documentation links the gate's own test copies could not follow.

**Independent verification (Phase 9B-1U, 2026-11-30)**
- Checked Job Object creation cleanup and watcher timeout, removed qualification readiness content fallbacks, and bound optional-engine derivation to the driver and metadata bytes consumed.
- Current qualification evidence uses fresh-windows/4 and optional-engines/4. Earlier records remain readable under their sealed rules. Both Windows scenarios remain BLOCKED and native qualification is NOT RUN.

**Changed (developers: qualification contract closure, v0.8.2 Phase 9B-1U, 2026-11-30; HOME-PC, agent-verified with routine tests, not yet independently re-verified; the app's behaviour is unchanged for every user path)**
- The qualification's own Windows Job Object is released only when Windows says it was, and a step it refused to start
  now records whether that step's process was ended, waited for and its job released. A setup runner that cannot be
  started inside such a job is never run.
- The optional-engines qualification reads the engine receipts and model verification records its readiness checks need
  through the folders it holds, once each, and never again by path; the application itself reads them as before.
- What an optional-engines run must match is now worked out from the exact committed source, in an isolated copy that no
  local file, cached bytecode or start-up setting can influence, and must be complete before the run may start; the
  gate also checks again that nothing changed just before it starts. Older passing records stay as history.

**Independent verification (Phase 9B-1T, 2026-11-30)**
- The routine controls verified the scoped stop, held content reads and candidate asset comparisons. Independent acceptance is pending checked operation cleanup, contained receipt reads and proof of complete derivation from the exact candidate before launch. Both Windows scenarios remain BLOCKED. [Independent review](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9b-1t-independent-re-verification)

**Changed (developers: qualification ownership and evidence anchoring, v0.8.2 Phase 9B-1T, 2026-11-30; HOME-PC, agent-verified with routine tests, not yet independently re-verified; the app's behaviour is unchanged for every user path)**
- The qualification's stop of one package step now starts that step inside a Windows Job Object of its own before it can
  run anything, and ends only that step and what Windows itself counts in its job. When it cannot prove that ownership it
  ends nothing and records why. The window's Stop is unchanged.
- The optional-engines qualification reads every protected file only through folders it holds open from the drive's root,
  so a folder swapped for a link while it reads can never redirect the reading.
- An optional-engines pass must match the six voices, the 38 model and reference files, the engines, receipts, locks and
  model records that the gate derives from the exact candidate before the run; a record naming any other asset is refused,
  however consistent it is. Older passing records stay as history and qualify nothing now.

**Fixed (developer verification, independent Phase 9B-1S, 2026-11-30)**
- Sealed quick evidence requires the complete static plan. The semantic readers reject missing engine project/lock pairs, contradictory scoped-stop delivery or runner answers, and a Scenario C cache miss ascribed to a different sync or download question.
- Independent review withheld baseline acceptance on scoped descendant ownership, candidate pin anchoring and protected path replacement. Both native scenarios remain blocked. [Independent review](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9b-1s-independent-re-verification)

**Changed (developers: qualification evidence and the scoped setup stop, v0.8.2 Phase 9B-1S, 2026-11-30; HOME-PC, agent-verified with routine tests, not yet independently re-verified; the app's behaviour is unchanged for every user path)**
- The `fresh-windows` and `optional-engines` qualifications are judged by what their retained evidence says, not only by its
  shape: the gate and the later reader of a sealed run apply the same checks to every recorded fact, and a record that contradicts
  itself is refused. Older passing records stay as history and qualify nothing now.
- A stop of setup aimed at one observed package step (used only by the qualification) ends that step with an exit code of its own,
  after holding everything it started, so its outcome can be told from the step ending by itself. The window's Stop is unchanged.
- Scenario C's intended failure is credited only when production itself recognized the missing package cache in that step's own
  output and the download question followed it directly, refused; the next start is judged by the state it found.
- `optional-engines` reaches each protected model and reference file only through real folders from the app's folder, keeps both
  full readings and the Chatterbox cache's own inventory before and after, with the receipts' digests and locks.
- A quick verification run reads back as PASS from its own sealed static checks (it previously read INVALID because it runs no tests).
- Both qualifications stay BLOCKED until an approved per-run offline boundary exists; the desktop launch's offline routing is still owed.

**Fixed (developer qualification evidence, v0.8.2 independent Phase 9B-1F review, 2026-11-29)**
- The gate rejects malformed check names, child labels, verdict status and archive binding with diagnostics. Initial and retained verdict readers refuse a junction at the scenario evidence root.
- Independent review found further evidence and containment gaps. Fresh Windows and optional engines remain blocked pending correction and independently proved strict native offline enforcement. The owner approved the direction for a later inert AppContainer feasibility attempt and the subsequent 38-file hash scope. See the [independent review](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9b-1f-independent-re-verification).

**Changed (developers: Windows qualification runners, v0.8.2 Phase 9B-1F, 2026-11-29; HOME-PC, agent-verified with routine tests, not yet independently re-verified; the app's behaviour is unchanged)**
- The `fresh-windows` and `optional-engines` qualifications pass only on exact evidence: every check and every step by name, each
  step's own outcome, and the run's own commit, tree, policy and archive. Older passing records stay as history and qualify nothing now.
- `fresh-windows` stops setup's own package sync by that exact process and names what happened to it; every step's leftovers are read
  from Windows' own job accounting. Its offline steps, and the `optional-engines` samples, need a per-run network block that the owner
  has not approved yet, so both qualifications stop (BLOCKED) before they start anything. Scenario C follows the launcher's own route.
- `optional-engines` checks each voice with the app's own readiness question and reads every model and reference file it uses in full,
  before and after, against the identities the app pins.
- Setup's stop can now be limited to one package operation (used only by the qualification; setup itself behaves as before).

**Fixed (Phase 9B-1 independent re-verification, 2026-11-29)**
- Windows worker retirement checks the final lifetime member count and captures member identities before asking a warm worker to exit.
  A failed launcher wait still releases the Job Object. Uncertain retirement retains the worker's folders.
- Developer verification now rejects malformed archive member lists, unproved managed Python seeds, and contradictory child records.
  Updated the three historical test contracts and the adjacent stage-zero packaging test. The worker stderr test now waits for the reader.
  Windows routine controls passed. Native qualification and the remaining adapter evidence contracts stay pending.

**Fixed (v0.8.2 Phase 9B-1 Windows remediation, 2026-11-29; HOME-PC, agent-verified with routine tests, not yet independently re-verified or proved natively)**
- Windows: when a Kokoro or Chatterbox Turbo conversion is cancelled, or a voice engine is closed, the app now says the engine stopped
  only when it can confirm that every part of it ended. If it cannot confirm that, the file is reported as not confirmed stopped and the
  engine's temporary folder is left in place instead of being removed early. If the folder cannot be removed after a confirmed stop,
  that is recorded as such rather than as a clean-up that happened.

**Changed (developers: Windows qualification runners, v0.8.2 Phase 9B-1; the app is unchanged)**
- The `fresh-windows` qualification follows the uv-based setup and the deterministic packager: it audits its archive against the
  commit's own files, uses the app's own managed Python from the extracted copy, keeps its offline steps offline and stops setup only
  while the copy's own package sync runs. The `optional-engines` qualification runs and checks the voice engine environments the app
  itself uses (`.venv-engines`). Neither has been run natively yet.

**Fixed (v0.8.2 Phase 8 final macOS regression, 2026-11-29; HOME-MacOS, agent-verified)**
- On a Mac, the message that says the app cannot write to its own folder now appears in the middle of the screen. Before, part of it
  was off the left edge and the start of every line could not be read.
- The truthful first-time setup Cancel message was checked on a Mac (exit status unchanged). The two "Mac check is still to come"
  notes in the Windows follow-up below are now done.

**Fixed (v0.8.2 Phase 8 Windows follow-up, 2026-11-29; HOME-PC, agent-verified)**
- Windows: stopping a Kokoro conversion could still leave the voice engine's own temporary folder behind, holding four copies of the
  eSpeak library, because the folder was removed a moment before the engine had fully closed. The app now waits until every part of
  the voice engine has closed before removing its folder, and leaves the folder in place rather than claim it is gone when that cannot
  be confirmed. Proved on Windows for Kokoro and Chatterbox Turbo, after Cancel, after several conversions and when closing the app,
  also from a folder whose name is not plain English letters.
- If the app's folder cannot be written to (for example a read-only folder), the app no longer fails with a technical error or
  silently: it says, in one message, that it cannot write to its own folder and to move the whole folder somewhere you can write to
  (proved on Windows; the Mac check is still to come).
- Cancelling the first-time setup window now says truthfully what happened: the app and its voices were not installed, the app's own
  Python prepared just before stays in the folder for next time, and no log folder is named. On a Mac the launcher no longer reports a
  cancelled setup as a failure (checked by its tests; the native Mac check is still to come).
- The README's uninstall steps now mention the one or two small empty folders the app may leave in the temporary folder.

**Fixed (v0.8.2 Phase 8 macOS, 2026-11-29; HOME-MacOS, agent-verified)**
- Stopping a Kokoro conversion, or closing the app while a Kokoro voice was loaded, no longer leaves copies of the eSpeak library
  behind in the computer's temporary folder (two of about 0.5 MB each time on a Mac; four of about 0.4 MB on Windows). Each voice
  engine now works in a temporary folder of its own that is removed when it stops, and closing the app lets a loaded voice engine
  finish cleanly first (proved on a Mac; on Windows after the follow-up correction above).
- The first-run window now says its download and installed sizes are for the app's packages alone, and that the app's own Python, its
  package tool, the copy kept for repairs and the audio tools need more space.
- The README now says plainly that with Smart App Control on, Windows may refuse the launcher of a downloaded ZIP outright, without
  asking, and that removing the download mark does not override Smart App Control.

**Fixed (v0.8.2 Phase 8, 2026-11-29; Windows, agent-verified)**
- The first window of a new copy no longer says the private Python environment and its packages are "about 2.5 GB" (true of v0.8.1;
  about 0.2 GB since the voices got their own environments). It now states what is really downloaded and installed for your computer,
  read from the app's own package list: about 53.5 MB to download and about 196.5 MB once installed on Windows (51.1 MB and 196.5 MB on
  a Mac).

**Changed (v0.8.2 Phase 7 macOS follow-up, 2026-11-29; HOME-MacOS, agent-verified, the Gatekeeper steps done by the owner)**
- macOS: the README's "open it the first time" steps now quote what macOS 27 really shows (the "Not Opened" message, then
  **Open Anyway** under Privacy & Security › Security, where macOS shortens the launcher's name) and include a real screenshot of it;
  after Open Anyway the launcher starts at once and later double-clicks open it directly.
- The README says v0.8.2 is not published yet (the newest release is still v0.8.1), gives the Mac's FFmpeg size, explains that a repair
  whose kept package files are missing or damaged asks before downloading them again, and names the real message macOS shows when the
  launcher has lost its permission to run (Finder keeps that permission for both ZIPs).

**Fixed (developers: release packaging, v0.8.2 Phase 7 macOS follow-up)**
- On a Mac, `release.py` could publish a candidate or a release over an empty folder that appeared after its check; the rename that
  publishes now refuses anything already there (on macOS through `renamex_np` with `RENAME_EXCL`), and it refuses outright on a platform
  the app does not support.
- A file and a folder whose names differ only by case or Unicode form (`scripts/Example` beside `scripts/example/…`), or one folder
  spelled two ways, now stop the build: such an archive could not be extracted on a Mac or Windows.

**Changed (v0.8.2 Phase 7, 2026-11-29; Windows, agent-verified; the macOS steps followed natively, above)**
- The app's version is now 0.8.2 (still unreleased: nothing is tagged or published).
- The README is now a short guide for people using the app: what it does, which computers and voices it supports with their download
  and disk sizes, how to download, unblock, extract and start it on Windows and macOS, the first run, updating, repair, removing data
  and earlier-version files, and uninstalling. The earlier verification notes moved to
  `files/release-history/ACT-README-Release-History-v0.7.3-to-v0.8.1.md`.
- Windows: the README shows how to unblock the downloaded ZIP before extracting it (with a real screenshot), a one-file `Unblock-File`
  command for a launcher that is still blocked, and how SmartScreen and Smart App Control differ. macOS: Open Anyway, and one-file
  `xattr` and `chmod +x` commands for the launcher. Nothing asks you to turn a protection off.

**Changed (developers: release packaging, v0.8.2 Phase 7)**
- `scripts/shared/release.py` builds both release ZIPs from one exact commit (Git's own copies of the files), never from the working
  folder, so checkouts with Windows or Unix line endings give the same archives; the Windows launcher keeps its CRLF line endings. Two
  builds of one commit on the same Python and zlib are byte-identical.
- A build goes into `dist/candidates/<version>-<commit>/` with a `manifest.json` (commit, version, names, sizes, SHA-256, toolchain);
  `release.py promote <candidate>` moves the exact checked pair to `dist/AudiobookTool-v<version>/` in one step and never overwrites
  anything. A build refuses uncommitted changes, missing files or locks, links, unsafe names and anything that must never ship.

**Added (space back from earlier versions, only with your Yes; v0.8.2 Phase 6, 2026-11-28; Windows, agent-verified; accepted natively on macOS 2026-11-29)**
- Preferences & Data has a new button on the "Downloaded data" card, **Remove Earlier-Version Files…**. It lists what earlier
  versions of the app left behind that nothing uses any more (for example v0.8.1's 0.5 GB package store, earlier engine folders the app
  itself set aside, and the earlier Python once no environment runs on it), with each item's size and the total, and removes them only
  after you say Yes. Models, voices, settings, books and your audio are never part of it. The app still never removes these on its own.

**Fixed (v0.8.2 Phase 6 native macOS acceptance, 2026-11-29; agent-verified on macOS, Windows confirmation owed)**
- Remove Earlier-Version Files… now keeps the earlier Python whenever it cannot check every environment that might still use it (a
  folder or settings file it cannot read, or an engine kept by an unfinished repair), and says which one. On a Mac it can now offer and
  remove the earlier Python and earlier engine folders the app set aside once nothing uses them (their own internal shortcuts are removed
  as shortcuts; what a shortcut points to is never touched).
- The local Kokoro voices: two copies of the app installed in very deep folders no longer redirect each other's English pronunciation
  data in the temporary folder.
- When a repair could not start because another install, repair or voice of the same copy was busy, the app now says to start again once
  that has finished, instead of suggesting an internet connection.

**Fixed (found by rehearsing an update from a real v0.8.1 installation)**
- Updating an older installation no longer loses the Kokoro or Chatterbox Turbo voices: when the app's environment has to be rebuilt,
  their engines are first moved into their own folders from the files already on the computer.
- The Kokoro voices now work when the app is installed in a Windows folder whose name has letters outside plain English (for example
  `Ä`), and keep working after the app's folder is moved.
- An install no longer stops because the size of a download could not be worked out in advance.
- Messages on a Mac name folders with `/`; the first-run long-path page also names Chatterbox Turbo when its files would not fit.

**Removed (developers)**
- The pip-era package lists (`scripts/requirements.txt`, the two v0.8.1 hash locks and their generator, the Qwen3 and OmniVoice
  reference lists) and the never-used v3 optional-setup groundwork. Each `pyproject.toml` and `uv.lock` is now the only package list;
  `scripts/README.md` describes how to update, add or remove a package.

**Changed (the Chatterbox Turbo voices get their own uv-built environment and a Cancel that stops at once, v0.8.2 Phase 5D, 2026-11-28; Windows, agent-verified; on macOS the reduced base and the refusals accepted natively)**
- The Chatterbox Turbo voice engine now lives in its own folder beside the app's environment, `.venv-engines\chatterbox`, installed by
  uv from a locked project that ships with the app (`scripts/tts/engines/chatterbox/`). It holds exactly the 113 packages v0.8.1 used for
  Chatterbox on Windows, the same versions and file hashes (chatterbox-tts 0.1.7, torch 2.6.0, numpy 1.26.4, transformers 5.2.0).
  Chatterbox Turbo is still offered on Windows only.
- The app's own environment is much smaller: it now holds only what the app itself uses (29 packages on Windows, 28 on a Mac, about
  0.2 GB instead of 2.2 GB). Edge narration and every other tool work with no local voice engine installed.
- Chatterbox installs from the packages already kept on this computer whenever it can, so an update or a repair normally downloads
  nothing; anything missing is downloaded only after you confirm it (Install & Continue shows it first). The voice setup now shows the
  Chatterbox engine and its model separately.
- Updating moves Chatterbox into its new environment, from the kept files, before the app's own packages are updated -- where Chatterbox
  was set up (its model is installed). If that cannot finish, the app still updates and starts, and the Chatterbox voices offer Install
  & Continue. A damaged or unfinished Chatterbox environment is made whole again at the next start, from the kept files.
- Chatterbox now narrates in a separate worker process that keeps its model loaded between chunks and files. Cancel stops a Chatterbox
  chunk at once instead of waiting for it to finish (measured: 0.03 s instead of 19.6 s), and nothing of the cancelled file is written.
  Voices, settings and output are unchanged (measured on the same voice and text).
- The Chatterbox engine's files sit deeper in the app's folder than the app's own, so an app folder with a very long path (more than 116
  characters with Windows long paths, 81 without) is told before anything is installed that Chatterbox needs a shorter one.
- Fixed (from 5C): a Kokoro worker now takes the engine's in-use lock before it loads anything, so a second window, an install or a
  repair can never use or change the engine at the same time; a refused worker is reported as busy, never as damaged. The spaCy model's
  install honours the same lock.

**Changed (the Kokoro voices get their own uv-built environment and a Cancel that stops at once on Windows, v0.8.2 Phase 5C, 2026-11-28; Windows and, natively, macOS; agent-verified)**
- The Kokoro voice engine now lives in its own folder beside the app's environment, `.venv-engines\kokoro`, installed by uv from a
  locked project that ships with the app (`scripts/tts/engines/kokoro/`). It holds exactly the packages v0.8.1 used for Kokoro: 99 on
  Windows, 97 on an Apple Silicon Mac, the same versions and file hashes (torch 2.6.0, numpy 1.26.4, transformers 5.2.0, kokoro 0.9.4).
  The app's own environment no longer carries them (40 fewer packages); Edge and the other tools work with Kokoro not installed.
- Kokoro installs from the packages already kept on this computer whenever it can, so an update or a repair normally downloads nothing;
  anything missing is downloaded only after you confirm it (Install & Continue shows it first). Kokoro's English pronunciation model is
  installed into the new environment from the verified copy kept on this computer.
- Updating from an earlier v0.8.2 build moves Kokoro into its new environment, from the kept files, before the app's own packages are
  updated; if that cannot finish, the app still updates and starts, and the Kokoro voices offer Install & Continue. A damaged or
  unfinished Kokoro environment is made whole again at the next start, from the kept files.
- On Windows, Kokoro now narrates in a separate worker process, as it already did on a Mac. Cancel stops a Kokoro chunk at once instead
  of waiting for it to finish (measured: 0.06 s instead of 14 s), and nothing of the cancelled file is written. Narration speed and
  output are unchanged (measured on the same voice and text).
- Internal: the verification gate's dependency check now runs `uv lock --check` on every uv project.
- On a Mac (combined 5C/5D macOS acceptance): the voice setup now states the Kokoro engine's size as measured there, about
  0.94 GB (it estimated 1.0 GB).

**Changed (the OmniVoice voices get their own uv-built environment, v0.8.2 Phase 5B, 2026-11-28; Windows and, natively, macOS; agent-verified)**
- The OmniVoice voice engine is now installed by uv into its own folder beside the app's environment, `.venv-engines\omnivoice`, from a
  locked project that ships with the app (`scripts/tts/engines/omnivoice/`). It installs exactly the same packages as v0.8.1: 88 on
  Windows (torch 2.8.0 with CUDA 12.8 from PyTorch's own index) and 86 on an Apple Silicon Mac (torch 2.8.0 from PyPI), the same versions
  and file hashes. No package cache is kept, so each install downloads about 3.7 GB of packages, as stated before it starts, and needs
  about twice the environment's size free while it runs. The model, its files, licences and voices are unchanged.
- If an earlier version installed the engine (`.venv\engines\omnivoice`), it keeps working, unchanged, until the new one has installed
  completely and passed its checks. It is then moved, whole, into `files\runtime-data\omnivoice\set-aside\` with a note (delete it there
  when you like). An install that is interrupted or fails never replaces a working engine; Install & Continue finishes it.
- Every installed OmniVoice file is checked against its package's record before the engine is used.
- The model's integrity list (`omnivoice_manifest.json`) now holds only the model and its licences; the v0.8.1 package lists stay in
  `omnivoice_packages.json` as a reference the lock is tested against and as the source of the download size.

**Changed (the Qwen3 voices get their own uv-built environment, v0.8.2 Phase 5A, 2026-11-27; Windows, agent-verified)**
- The Qwen3 voice engine is now installed by uv into its own folder beside the app's environment, `.venv-engines\qwen3`, from a locked
  project that ships with the app (`scripts/tts/engines/qwen3/`). It installs exactly the same 89 packages as v0.8.1 (torch 2.10.0 with
  CUDA 12.8, the same versions and file hashes); no package cache is kept, so each install downloads about 3.1 GB, as stated before it starts.
- If an earlier version installed the engine (`.venv\engines\qwen3` or `.venv-qwen3`), it keeps working, unchanged, until the new one has
  installed completely and passed its checks. The earlier `.venv\engines\qwen3` is then moved, whole, into
  `files\runtime-data\qwen3\set-aside\` with a note (delete it there when you like); `.venv-qwen3` is left where it is. An install that is
  interrupted or fails never replaces a working engine; "Check and repair" finishes it.
- "Check and repair" now also checks every installed engine file against its package's record.
- Internal: the app's five voice engines are one explicit list (`scripts/tts/engines/registry.py`) that the voice list, setup choices,
  engine policy and packager read; adding or removing an engine is one entry there.

**Fixed (v0.8.2 Phase 5A)**
- When PowerShell cannot run, the setup fallback (`bootstrap_host_fallback.cmd`) asked for the wrong Python download address (the `+` in it
  was turned into another character) and failed with a 404; found by a real cold run.
- A Qwen3 install that was killed (closed window, power cut) left its partial downloads (about 0.4 GB) in the app's uv working folder;
  the next install now removes them, and only when the process that made them has provably ended.

**Changed (setup and repair install the app with uv, v0.8.2 Phase 4, 2026-11-27; verified natively on Windows and macOS)**
- The app's own Python is now uv's managed CPython 3.12.15, kept in `files/runtime-data/uv` with the pinned uv 0.13.10; setup asks before
  downloading them, checks both against pinned hashes and installs nothing on the computer.
- The app's packages come from one locked project (`pyproject.toml` and `uv.lock`, both now in the release ZIP) and are installed from a
  repair cache kept in the app's folder; anything not kept there is downloaded only after you agree.
- Damaged packages are reinstalled where they are instead of rebuilding the whole environment; damaged kept files are fetched again (with
  your agreement).
- An environment made by v0.8.1 or earlier is rebuilt once, automatically; voice engines installed in it are kept, unchanged.
- When an IT policy blocks PowerShell, setup now uses Windows' own curl, certutil and tar instead of looking for a Python on the computer.

**Fixed (v0.8.2 Phase 4)**
- Windows first-run setup failed in a folder whose name has accented letters (for example `Livres été`).
- macOS: a copy of the app that was moved or copied to another folder ran first-time setup again on its next start; it is now repaired in
  place, keeping its voice engines (Phase 4 macOS acceptance).
- A repair that you allowed no downloads for asked the same download question a second time; your answer now stands for that start.
- A repair whose new environment could not get its packages said the environment "was rebuilt"; it now says the rebuild could not be
  done, and whether the previous environment was put back. A headless setup no longer claims Tk is missing when it works.
- When two required packages fail to import after setup, each one now gets its own targeted reinstall (once each).

**Changed (development, v0.8.2 Phase 4)**
- Developers choose the dev profile with `python scripts/shared/bootstrap.py --profile dev`; the gate reads its pytest pin from
  `pyproject.toml`'s `dev` group. Gate corrections D1-D3 (macOS process-group cleanup, a Windows-only contract test, POSIX scratch ownership), confirmed on macOS.
  The developer `uv` passthrough keeps a later `--` (only the separator is dropped). On macOS a new uv dev environment runs the gate (the
  test guard excuses its interpreter's own standard-library bytecode).

**Changed (repository cleanup, v0.8.2 Phase 2, 2026-11-27; the app is unchanged)**
- The long history documents are split, unchanged: Decisions entries from before v0.8.0 and Changelog sections from 0.7.3 down now live in
  `files/documentation-history/decisions/` and `files/documentation-history/changelog/`; this file and `Decisions.md` link to them.
- Removed from the tree (still in Git history): four development programs nothing used (`files/dev-tools/macos_p2_kokoro_assets.py`,
  `macos_p4b_omnivoice_install_qa.py`, `macos_p4b_omnivoice_setup.py`, `omnivoice_p2_smoke.py`) and eight completed v0.6.7 to v0.7.2 plans.
- `files/dev-work/verification-gate/GATE.md` states simple retention rules for agents' scratch and gate evidence.

**Changed (verification gate simplified, 2026-11-27; tests and tooling only, the app is unchanged)**
- The verification gate is simpler: tests run as standard pytest under a supervised stage, with a small guard that keeps real engines, network
  downloads, installers and desktop automation out of routine runs. The per-process launch interception and accounting of Phase 1A-1 is removed
  (about 5,200 lines of verification code and 2,300 lines of its own tests). `--mode quick`, `--mode changed`, `--mode regression` and
  `--mode focused --feature` now run instead of only printing their plans. Documentation and review reports no longer make earlier test evidence stale.

**Changed (documentation and development process; the app is unchanged)**
- `md-instructions/` now holds exactly five permanent documents (`Briefing.md`, `Handoff.md`, `Feature-Map.md`, `Decisions.md`, `Changelog.md`); active
  plans live in `files/plans/`. The Feature-Map is an index of the maps under `files/dev-work/feature-map/`.
- Handoff and Briefing were compacted to current state (Phase 0B). The full earlier documents are recoverable with
  `git show 85462005bc203e6b33fd975e2709fe3d9014b7b3:md-instructions/Handoff.md` (and `Briefing.md`). Decisions and this file gained navigation indexes only.
- The v0.8.1 release status above was corrected to published. The Tay-mar pronunciation requirement now lives in Decisions.

**Fixed (TTS: OmniVoice chapters that could never convert)**
- Chapters whose text has a cut-off word in its own paragraph (for example a thought that breaks off after two letters and an ellipsis) no longer fail with OmniVoice. On some seeds the voice renders such a fragment so quietly that the engine's own clean-up removes all of it; every chunk's seed is fixed, so those chapters failed the same way every time (four Shadow Slave chapters in the owner's mass run). Such a chunk is now rendered again with further seeds derived from its own, up to 24 renderings, until it speaks. Words are never replaced by silence or another voice, a chunk that speaks at once is rendered exactly as before (every file the app could already make is unchanged), Cancel is honoured between renderings, and a chunk that stays silent on every seed still fails its file, now saying how many renderings were tried (in the detailed log and the failure record). 10 regression tests added.

**Changed (Windows verification policy; the app is unchanged)**
- The Windows skip policy now excuses exactly one more reason, "files/dev-work/ currently holds no colliding test basename" (max 1), which a clean clone produces because it holds no local test copies. Qwen3 absence and every other unreviewed skip remain failures on Windows. One focused policy test added (`test_macos_p1b_gate.py`).

**Fixed (Windows full-gate closeout; tests only, the app is unchanged)**
- A developer test no longer leaves empty folders in the app's runtime data. Four cases of `test_voice_previews` (the voice-preview tool's speech read-back) built the Qwen3 engine's process environment, which creates `files/runtime-data/qwen3/cache/{hf,numba,pip,torch,xdg}` and `qwen3/tmp`, in the checkout's real runtime data; on a computer without Qwen3 the suite's own production-state guard then failed the next test that looked. The test now points the Qwen3 runtime folder at its own temporary folder, and a new test proves nothing appears in the real one and that the engine's caches and scratch lie in the test's folder (it fails, and the guard fires, when the redirect is removed). The tool and the app keep their behaviour: the folders are still prepared, inside the test's folder.
- The tests of Import Folder's edit protection now cover the M4B Maker as fully as the MP3 Tool: pasted Chapter Titles, a track moved or removed, a Book added or duplicated while the folder is scanned, and a paste no key release reported (6 new cases; the protection itself is unchanged).

**Fixed (Windows qualification of Checkpoints 1–6)**
- Import Folder no longer throws away changes you make to the Books while it is still running. It replaces every Book, and you agree to that when you press it; but the Books stay editable while the folder is scanned and (since Checkpoint 6, for minutes with thousands of M4Bs in the Metadata Editor) while the files are read, and whatever you typed, pasted or rearranged in that time was replaced without a word when the import finished. This happened in the MP3 Tool, the M4B Maker and the Metadata Editor. Now, if a Book was changed after you pressed Import Folder (a field, pasted Chapter Titles, a track moved or removed, a Book added, duplicated or removed), the import replaces nothing, keeps every change, and says so: "Import Folder: the Books were changed while the import was running, so they were not replaced and your changes were kept. Choose Import Folder again to replace them." Switching Books, Shared fields and an edit put back to what it was do not count as a change, so an import you only watched goes ahead as before. Add Files is unaffected (it adds to the Books you have; nothing is replaced).

**Fixed (Checkpoint 6, large workspaces)**
- Importing many M4B files into the Metadata Editor no longer freezes the window. The Editor reads every imported file's tags and asks FFprobe for its chapter titles, about 30 ms a file; it did that inside the import, so 2,341 files held the window for over a minute (2.5 minutes at 5,000). Now the files are read in the background: the import line counts "Reading tags and chapters… N of M files" with Cancel Import available, the window stays usable, and the Books appear when every file has been read, with exactly the information as before (readable or not, chapter titles, prefilled fields). Cancel Import or closing the tool while the files are read adds nothing; the files themselves are only read, never changed. The reading itself takes as long as before.
- The MP3 Tool reads imported MP3s' tags the same way, in the background ("Reading tags… N of M files"), instead of pausing the window at the end of a large import. Add Files puts the files into the Book it was pressed on, even if another Book is on screen when the tags arrive; that Book stays on screen, and Chapter Titles pasted there are kept.
- While an import's files are being read, Import Folder, Add Files, Clear All Imports and the tool's Start buttons wait, as they already did during a scan; the Books being imported do not exist yet, so nothing can start from a half-read import.
- Importing a folder of thousands of one-file folders into the MP3 Tool no longer pauses the window when the Books appear: 2,341 Books took half a second and 5,000 Books over four seconds; now a few hundredths of a second. The Books and their prefilled fields are exactly as before.
- Add Files in the Metadata Editor beside thousands of Books no longer pauses the window for about a second after the files are read.
- Switching Books, and typing in a Book or Shared field, no longer slows down with thousands of Books. With 5,000 Books in the Metadata Editor each keystroke or Book switch took 0.16–0.25 s; it now takes about 15 ms. The same work was quadratic in the MP3 Tool and M4B Maker.
- Typing in a Shared field no longer redraws an unchanged track list in the MP3 Tool and M4B Maker, so it stays quick with thousands of tracks in a Book and the tracks you selected stay selected.
- Selecting all (Ctrl+A) or moving a large selection in a long imported-file list (TTS Audiobook, M4B Converter, Cover Image) no longer pauses the window: Select All on 5,000 files took about 0.7 s and is now immediate. Select All in Cover Image's image browser (0.9 s at 5,000 images) is immediate too.
- Measured and not changed: the Summary and Details logs (each line about half a millisecond, nothing hidden or trimmed), progress updates during large jobs, Cover Image's remaining short pause at 5,000 images while a resize is prepared, and the brief pause (about 0.1–0.2 s at 5,000 files) when a folder scan or an Add Files selection is handed over to a tool.

**Fixed (Checkpoint 5, M4B Converter planning and Cover Image Start)**
- The M4B Converter no longer takes minutes to plan a run of many books or many chapters before converting. For every output it planned it checked, path by path, that the output was not one of the books being read, re-reading every book's location each time, and it did that twice while planning and once more as each file was written. Planning 1,000 whole books took 348 s on HOME-PC (almost 6 minutes after the books had been read and before the first one was converted); it now takes under 1 s, and 5,000 chapter files plan in about 6 s. The check itself is unchanged: an output can still never be one of the books being read (including a book that could not be used, the same file spelled with other letter case, or a file reached through a folder link), and output names, book folders, chapter order and numbering are exactly as before.
- Pressing Resize Covers with a large standard-output job no longer freezes the Cover Image window. Start used to reserve the run folder and work out every image's output path, with all of its safety checks, before the window could repaint: about 1.2 s for 2,341 images and 2.4–4.5 s for 5,000. Now "Preparing job…" appears at once with Cancel available and the paths are worked out in the background while the window keeps responding; the resize then starts by itself. Destinations, numbering of duplicates ("-1", "-2"), every safety check and Retry Failed are exactly as before.
- Cancel or closing the tool while a Cover job is being prepared starts nothing and leaves no empty run folder. If the output folder cannot be used or a destination cannot be planned, the same message as before is shown, nothing is created, the previous run's result and Retry Failed stay usable, and Resize Covers works again. The output-folder Preferences in force when Resize Covers was pressed are used, even if they change while the job is prepared.
- While resizing, Cover Image no longer re-checks every image against every other image's location for each image it writes (about 25 million path look-ups over a 5,000-image run); each image is checked once against a list made at the start of the run. An output that would be one of the images being read is still refused.
- Save beside source images is unchanged: numbered copies still start at once and are named beside each source as before, and Replace original files still checks every image and asks for confirmation on the window before anything is replaced; declining still changes nothing. Not changed: with Replace original files, checking a very large selection before the confirmation still holds the window briefly (about 1.2 s at 5,000 images).
- If a new Cover job area cannot be set up, or the resize cannot be started, the panel no longer stays locked and the previous run's Retry Failed stays usable.

**Fixed (Checkpoint 4, TTS Audiobook Start)**
- Pressing Start on a large TTS Audiobook job no longer freezes the window. Start used to reserve the run folder and work out every output file's name, with all of its safety checks, before the window could repaint: about 4 s for 2,341 files and 8–12 s for 5,000. Now "Preparing job…" appears at once (25 ms at 2,341 files, under 70 ms at 5,000) with Cancel available, and the names are worked out in the background while the window keeps responding (its largest pause on HOME-PC was 45 ms at 2,341 files and under 90 ms at 5,000, measured at 1 ms timer resolution; up to 123 ms at Windows' default 15.6 ms timer, see the Handoff). The job then starts by itself; the background work takes about as long as the freeze used to.
- Output names, folders, numbering of duplicates ("-1", "-2"), every safety check, voices and audio settings are exactly as before. Retry Failed still writes each file to the destination its run planned.
- Cancel or closing the tool while the job is being prepared starts nothing and leaves no empty run folder. If the output folder cannot be used, a name cannot be made, or the selected local voice stopped being available while the job was prepared, the reason is shown, nothing is created, the previous run's result and Retry Failed stay usable, and Start works again. The output-folder Preferences in force when Start was pressed are used, even if they change while the job is prepared.
- Starting a TTS job no longer re-measures the whole window layout every time (about 0.2–0.3 s). In every tool, locking or unlocking the list of imported files is no longer sent to the window when nothing changes (each time cost about 40 ms at 5,000 files), and the TTS list is no longer unlocked and locked again as a job starts.
- If a new job area cannot be set up, or the conversion cannot be started, the TTS panel no longer stays locked.

**Fixed (Checkpoint 3, TTS Audiobook output names and the shared collision search)**
- Starting a TTS Audiobook job with many files that share one output name, or many files added directly or sitting in one folder, no longer takes minutes. The "-1", "-2" numbering restarted its search from "-1" for every file, and the first of the two planning passes gives every file the same temporary name, so 2,341 identical titles took 41 s and 5,000 directly added files over 2 minutes even when their names were unique. The search now carries on from where it stopped. Measured on HOME-PC: 2,341 identical titles planned in 3.1 s, 5,000 in 6.7 s (199 s before), 5,000 unique titles in 6.5 s (136 s before).
- File and folder names are exactly what they were, in every tool that uses the shared planner (TTS Audiobook, MP3 Tool, M4B Maker, M4B Metadata Editor, M4B Converter, Cover Image).
- Not changed: TTS Start still plans on the window's thread, so a very large job still holds the window while it is planned (about 4 s for 2,341 files, 8–12 s for 5,000); a later checkpoint moves that work off the window.

**Fixed (Checkpoint 2, M4B Maker and M4B Metadata Editor large jobs)**
- Build M4B(s), Save Tags, Clear All Tags and Remove Series Numbering no longer freeze the window on large workspaces. The tools planned inside the button press and re-checked each Book's outputs against every source (18 s for 250 one-track Maker Books, 15 s for 250 Editor files, about 4.5 minutes for 1,000, with "Ready" still shown). Planning now checks each output against an index of the job's sources built once and runs on a preparation worker. On HOME-PC, 2,341 tracks in seven Books are planned in 0.36 s and 2,341 Editor files in about 2 s, while the window keeps responding (largest heartbeat gap 31 ms for the Maker and 66 ms for the Editor at 5,000).
- The job area shows "Preparing job…" with Cancel as soon as the button is pressed (after the Editor's confirmation). Cancel or closing the tool during preparation starts nothing, removes the empty run folder (or the custom build's own temporary work area) in the background, and leaves every Book, setting, title, original and the previous run (including Retry Failed and its kept staging) as it was. A refused preparation shows its error and also leaves them as they were; the next Start works.
- The output-folder Preferences in force when Start is pressed are used for the whole job, even if they are changed while the job is being prepared.
- A Chapter Titles change made without a key release (for example a mouse paste) is no longer lost when another field is edited, when the box is redrawn, when moving between Books or when a job starts. Ctrl+Z after moving to another Book no longer brings back the previous Book's titles. Remove Series Numbering still applies no pending metadata edit.
- If the job area of a new run cannot be set up, or its worker cannot be started, the tool no longer stays locked (as in the MP3 Tool, Checkpoint 1 R1). Clear All Imports builds its fresh job area first; if that fails, nothing is cleared.
- The previous run's kept staging is removed in the background instead of on the window's thread.
- Not changed: the Metadata Editor still reads each file's tags when it is imported, on the window's thread.

**Fixed (Checkpoint 1 review remediation R1, MP3 Tool)**
- Ctrl+Z in the Chapter Titles box can no longer bring the previous Book's titles into the Book you moved to.
- Pasted Chapter Titles are no longer lost. A paste that was not followed by a keystroke used to be thrown away when a Shared or Book field, artwork, numbering or the track list was changed afterwards, and the run then used the old titles. The titles now stay with the Book they were pasted into through every such change, through moving between Books, duplicating, and both Start buttons.
- If the job area of a new run cannot be set up, the tool no longer stays locked. Before the new run takes over, the previous run, its Retry Failed, its kept staging and every Book and edit stay as they were, the unused empty run folder is removed and the error is shown. After it has taken over, the run is reported as failed instead of appearing to run. Navigation and both Start buttons always come back.
- One output-folder setting per job: the Preferences in force when Start is pressed are used for the whole job and recorded with it, even if Preferences are changed while the job is being prepared.
- A job is refused if its frozen snapshot no longer matches the workspace it is planned from (tracks, their order, settings or titles changed).
- Cancel and closing the window just after a job was prepared no longer wait on the output drive; the empty run folder is removed in the background.
- Clear All Imports builds its fresh job area first; if that fails, nothing is cleared.
- Internal: a job area that fails while being built leaves nothing behind (`shared/job_ui.py`).

**Fixed (Checkpoint 1, MP3 Tool large jobs)**
- Write ID3 Tags and Combine no longer freeze the window on large workspaces. v0.8.1 planned inside the button press and re-checked every output against every source (about 20 minutes for 2,341 tracks with "Ready" still shown); planning now checks each output against an index of the job's sources built once, and runs on a preparation worker. On HOME-PC, 2,341 tracks in seven Books are prepared in about 2.7 s while the window keeps responding (largest heartbeat gap 29 ms).
- The job area shows "Preparing job…" with Cancel as soon as the button is pressed. Cancel during preparation starts nothing, removes the empty run folder and leaves every Book, setting, title and the previous run (including Retry Failed) as it was. A refused preparation shows its error and also leaves them as they were.
- A Chapter Titles change made without a key release (for example a mouse paste) is no longer lost when a run starts or when moving to another Book.
- The previous run's kept staging is removed by the new run's worker instead of on the window's thread.

## [0.8.1] - 2026-11-21 — published (GitHub release `v0.8.1`, Windows and macOS ZIPs; tag at release-preparation commit `6a7be75`)

One shared Windows + macOS version again after the macOS-only `0.8.0+macos.1` revision (which was prepared but never tagged or
published).

**Release status (corrected 2026-11-25, v0.8.2 Phase 0B).** v0.8.1 was published on GitHub on 2026-11-21 at 05:45:50 UTC (2026-11-20 23:45 at
UTC-6) with `AudiobookTool-Windows-v0.8.1.zip` and `AudiobookTool-MacOS-v0.8.1.zip`. It shipped on the maintainer's recorded verification
exception (below): publication does not mean every acceptance item passed. The text under this heading was written while v0.8.1 was a release
candidate and is otherwise unchanged.

**Release preparation (documents only; no application code, no `scripts/` change)**
- Final independent Codex review: **PASS WITH LIMITATIONS** for `f7a0b51e697cf71cf8d51887ed548a10908918ec` (M1, M2 and M3 independently closed).
- README: v0.8.1 download links for `AudiobookTool-Windows-v0.8.1.zip` and `AudiobookTool-MacOS-v0.8.1.zip`, v0.8.1 release notes, and the v0.8.1 verification limits; the Windows v0.8.0 link and history are kept. The never-published `v0.8.0-macos.1` link is no longer given as a download.
- New `files/release-history/ACT-v0.8.1-Windows-MacOS-Release-Acceptance.md`: the maintainer verification exception. The historical Full gate FAILED (56/56 journeys passed); F1/F2 corrected the failures; the targeted re-run of the original 30 reported 18 passes, 12 Windows skips and 0 failures; there is **no passing final canonical Full gate**, and the owner declined a second one.
- The v0.8.1 voice-preview gallery still has 28 published previews; the six OmniVoice placeholders are not previews.


**Fixed (Review R3, Codex M3; tests only)**
- The test guard's bundled-Python bytecode exception no longer covers anything below `python/Lib/site-packages` (third-party code, matched by path component and case-insensitively); only genuine standard-library bytecode is excused.

**Fixed (Review R2, Codex M3 re-review; tests and gate metadata only)**
- The test guard's bundled-Python bytecode exception now requires the bundled interpreter's own cache tag, an existing source module, a `__pycache__` that is not nested, and a location under `python/Lib/`; foreign-tag, source-less and nested-cache entries and links are reported.
- The real-link isolation test has its own skip reason and policy rule (ceiling 1); the generic `no-symlink-privilege` ceiling stays 17.

**Fixed (Review R1, Codex findings M1-M3; focused tests only)**
- Add Files and Add Folder (all six tools, one shared adapter) refuse while an import is already running, before the file dialog opens. A cancelled or rejected second dialog can no longer discard the running import's remembered folder or become the next one.
- Reset Preferences refreshes the Light/Dark bundle through the interpreter root, so the Aqua outlined role buttons repaint with the stored appearance instead of keeping the previous theme's images. Native Mac confirmation is still the owner's.
- The test guard's bundled-Python bytecode exception now covers only regular `*.cpython-NNN[.opt-N].pyc` files in a bundled `__pycache__`; any other file written there is reported.

**Fixed (Checkpoint F2, tests, dev tool and gate metadata only; no application code)**
- `files/dev-tools/voice_previews.py` renders the owner-edited `files/voice-previews/README.md` exactly: an `Availability` column from the application's engine policy and six display-only OmniVoice rows (`To Be Added`) that are not manifest records, are not counted and claim no publication right. `previews.json` (28 authorized previews) and every WAV are unchanged; the four README tests that F1 left failing pass again.
- The Windows no-link-rule test is split: a deterministic test that needs no link, and the real-link test, which now skips only on WinError 1314 (this account cannot create symbolic links) under its own exact skip-policy rule with a ceiling of 1. Real link rejection stays unverified on accounts without the privilege.

**Fixed (Checkpoint F1, tests and gate metadata only; no application code)**
- The Aqua layout pins in five tests (`test_clear_all_imports`, `test_m4b_maker_ui`, `test_m4b_metadata_editor_ui`,
  `test_prototype_regression`, `test_mp3_tool_ui`) asserted that every Aqua button has the native `TButton` layout. Since
  Checkpoint E a role button (red, green, yellow, blue) draws its own outlined image element and a plain button stays
  native; they now say so through one helper (`assert_aqua_button_layout` in `test_button_roles.py`).
- `ACT.SHARED.BUTTON-ROLES` has its macOS standing in `coverage.json` (recorded from the native Checkpoint E run, not
  derived from the P1B census); the four Mac-only native-size comparisons are a `macos-native` owner check instead of
  routine Windows verifications that could never run there.
- The Windows skip policy names each macOS-only reason with its own exact ceiling and reason text instead of leaving 229
  skips unmatched; the P5-D ceiling is 44 (two tests were added after it was set). Unreviewed skips still fail.
- Mac-only tests that failed on Windows now say so: eight `fcntl` simulations, a process-id probe that ended the process
  on Windows, a first-run copy layout, and three assembly and two worker tests made platform-correct. The Mac stop-budget
  timing is asserted on POSIX only.
- `test_stage_zero_rejects_a_python_whose_tk_cannot_initialise` is hermetic (a copy of stage 0 and of the Python, with a
  healthy control); `test_edge_publication` simulates POSIX through the shared primitive; the MP3 hardening version pin is
  0.8.1; the Tk module boundary forgets the application's disarmed indicator images; the production-write guard no longer
  counts the bundled Python's own `__pycache__`.
- Not changed: the four voice-preview documentation tests (the README was edited by hand on 2026-11-16; owner decision
  needed) and the Windows symlink-privilege test.

**Fixed (Checkpoint F, tests only)**
- Two macOS-only test modules (`test_macos_p1b_gui_containment.py`, `test_macos_p2_kokoro_real.py`) no longer stop test
  collection on Windows: their `parametrize` decorators named `signal.SIGKILL`, which Windows does not have, and the
  gate's collection stage failed with two errors. The decorators now look the signal up by name; on a Mac the real
  `SIGKILL` is used and every native assertion is unchanged. A new test (`test_macos_p1b_containment.py`) imports both
  modules wherever it runs.

**Changed (Checkpoint E, macOS)**
- **Outlined button colours on macOS.** The red (Cancel, Clear, Remove), green (Start, Build, Save), yellow (Pause,
  Resume, Retry) and blue (the Book controls, repair and review) buttons now show their colour on a Mac, as on Windows: text and
  a thin outline only, a neutral body in every state, a visible disabled state and a focus halo, in Light and Dark.
  Ordinary buttons stay native. Size and spacing are unchanged. (Aqua cannot colour a native button's outline, so these four styles
  draw a small outline image of the same size.)

**Fixed (Checkpoint D, tests and coverage document only)**
- The cleanup-worker deletion guard now recognises the macOS launch-permit cleanup in `child_guardian.py` and
  `child_ownership.py` (each removes only the permit folder its owner created) and pins that by AST in a new test; the guard's catalog
  assertions are unchanged.
- Two verification coverage ids that went dead when their tests were parametrized now name the exact parametrized ids.
- Eight macOS-simulation tests that import `fcntl` on Windows are classified as a pre-existing Windows-only artefact and
  deferred to the native macOS checkpoint.

**Added**
- **The file dialogs remember where you were, per tool and per action.** TTS Audiobook's Add Files and Add Folder now
  reopen in the folder last used (they remembered none before). The M4B Maker's custom-destination
  Browse… and the Preferences output-location Browse… each remember their own folder. (Checkpoint A)
- **Outlined semantic button colours (Windows).** Buttons now draw one of four colours by what they do, in the
  button's text and border only, in Light and in Dark: red for Cancel, Clear, Remove, Reset and Clear Log; green for
  Start, Build, Save and Install; yellow for Pause, Resume and Retry Failed; blue for the Book Previous, Next, Add Book
  and Duplicate Book buttons (MP3 Tool and M4B Maker; Previous and Next in M4B Metadata) and for repair, review and
  developer tools. Every other button, and the left-hand navigation, stays as it was. The roles apply to all six tools,
  Preferences & Data, the Cleanup dialogs, the Cover replacement confirmation, the Qwen3 install and repair dialog and
  the Install & Continue panel (also in the first-run voices step). The roles follow the owner's 146-control matrix.
  (Checkpoint B)

**Fixed**
- **OmniVoice no longer fails a chapter over a "..." paragraph.** A paragraph with nothing to say (only "...", or a lone
  unreadable character) sometimes came back from OmniVoice as complete silence, which OmniVoice's own clean-up then
  removed, and the whole chapter failed with "the model returned unusable audio (shape (0,))" -- the cause of all 80
  chapters that failed in a long OmniVoice mass test. Such a paragraph now becomes a short pause (0.2 s) and the chapter completes;
  everything else sounds exactly as before, and a passage with words that comes back empty still fails. (Checkpoint C1)
- **All 80 chapters that failed in the long OmniVoice mass test now narrate.** Regenerated with the real engine
  (Male 3, RTX 5070) on this branch: 80 of 80 completed and passed full MP3 decoding, 8,337 of 8,337 passages rendered,
  93 empty "..." paragraphs became 0.2 s pauses. No product code changed. (Checkpoint C2)
- **MP3 Tool artwork dialog** opened in the import folder; it now has its own remembered folder, shared by Shared and
  Book artwork, and choosing artwork no longer changes where Import Folder and Add Files open. (Checkpoint A)

**Changed**
- **An OmniVoice failure says where it happened.** The message ends "(chunk N of M, worker batch B of K)", and each
  failure's technical details (never the narrated text) are kept in the engine's `failures.jsonl` beside
  `last-failure.txt`. (Checkpoint C1)
- **A remembered folder changes only when a selection is accepted**, in every tool: Cancel, a selection that adds
  nothing, a refused file or image, and a declined broad-folder question leave it as it was. A file choice remembers its
  folder; a folder choice remembers the folder itself.
- **An unreachable remembered folder** (deleted, on an unplugged drive or a share that is offline, or not readable)
  makes the dialog open at your home folder, and is kept, so it is used again once it is back.
- Import and artwork folders are separate in every tool that has both; a tool's Shared and Book artwork share one.
  Browsing in Preferences never changes the saved output location; only Save does. Reset Preferences clears every
  remembered folder; no file or folder is deleted. Each installation keeps its own remembered folders.
- Application identity `0.8.1`; the configuration lists Windows and macOS again and the packager builds both archives.
  Which voices each platform offers is unchanged.
- **A coloured button never fills with its colour.** The red Cancel and Clear buttons used to flood red when the pointer
  touched or pressed them; every coloured button now keeps a neutral grey background in every state (resting, hover,
  pressed, focused, default and disabled). A disabled coloured button shows plain grey text and border, and a focused
  one keeps its coloured border and the focus ring. macOS keeps its native buttons for now (Checkpoint E). (Checkpoint B)

## [0.8.0+macos.1] - unreleased (release candidate; publication awaits the owner) — v0.8.0 for macOS, Revision 1

**Release route (D16, owner 2026-11-20; publication not yet approved).** The first macOS release of the v0.8.0
generation, as its own revision: tag `v0.8.0-macos.1`, release "ACT v0.8.0 for macOS — Revision 1", identity
`0.8.0+macos.1`, archive `AudiobookTool-MacOS-v0.8.0-macos.1.zip`. Built from the macOS branch, which is different
source from the published Windows v0.8.0 (`d1701e9`); that release, its tag and its asset are unchanged, and no Windows
archive is built from this source. Qualified on one Mac (MacBook Pro, Apple M4 Pro, 24 GB, macOS 27.0.1). Not
qualified: a REAL CLEAN first installation from the release archive, other Macs and memory sizes, the owner's manual
Force Quit check. v0.8.1 is the next shared Windows + macOS release.

**Added (macOS, Apple Silicon)**
- **Native macOS support for all six tools** on the app's own Python 3.12.15 (python-build-standalone, Tk 9), set up
  by the `.command` launcher and a bash 3.2 stage 0 with consent and SHA-256 checks; no Homebrew, no administrator
  password, nothing outside the app folder. A hash-locked arm64 dependency set
  (`scripts/requirements-lock-macos-arm64-py312.txt`) and the app's own FFmpeg 9.0.1 arm64 build (Martin Riedl
  release build, pinned by SHA-256, `aac_at` for xHE-AAC). (macOS P1A, P1B)
- **Voices on a Mac: Edge TTS (5), Kokoro (9) and OmniVoice (6), 20 in all**, through one platform capability policy
  (`shared/engine_policy.py`); Chatterbox Turbo and Qwen3 are not offered on a Mac at any surface. Kokoro runs in its
  own local-engine worker; OmniVoice on the Mac GPU (MPS fp32) by default with the CPU selectable. (P2, P4A–P4C)
- **Process containment on a Mac:** every helper the app starts (FFmpeg, engine workers, setup's pip and probes) is
  owned by the app and ends with it, including after a crash or a forced quit, through a guardian process and a
  permit-gated launch; a run whose helpers cannot be confirmed ended is reported FAILED, never a clean Cancel or a
  success. (P1A–P5-I-R3)

**Changed**
- **Cancel contract (owner decision 2026-11-20):** Cancel is acknowledged within about one second (was 0.5 s; 0.723 s
  measured and accepted). Cancel still stops the active job at once, ends its workers and subprocesses, publishes
  nothing incomplete and reports FAILED when it cannot confirm their end. Pause and the per-route stop bounds are
  unchanged.
- On a Mac, a narration long enough to reach the assembly gate is joined on disk, never in memory (the same MP3 to the
  byte; a 37-minute Edge book went from 5.2 GiB to 0.34 GiB). (P5-H)
- The version may carry build metadata (`X.Y.Z+build`), and an archive is named after its tag (`release.release_tag`),
  because GitHub rewrites `+` in asset names. The ordinary build makes the macOS archive only.

**Fixed (pre-merge remediation, found by the independent final review)**
- **Cover Image: Cancel is ordered against saving.** A Cancel pressed after the between-images checkpoint could still
  resize an image, install it over the original (Replace Original) and finish as SUCCEEDED. Every image is now written
  to a private staging file first and made final only after `JobController.authorize_commit()` grants it, under the lock
  the Cancel latch is taken under, so exactly one of Cancel and the save wins. A Cancel that wins discards the staging
  file, leaves the original and every earlier result untouched, starts no further image and finishes CANCELLED; a save
  that won is never rolled back. The replacement confirmation, Pause and Resume are unchanged.
- **Cover Image: no unfinished file under a final name.** Standard and numbered-beside-source saves were encoded directly
  to their final name; they now stage and publish by an exclusive new-name rename, so a name taken meanwhile is never
  overwritten and an interrupted save leaves no partial image.
  A run that fails on an image while a Cancel is already latched ends CANCELLED (it used to end "completed with failures"
  and say "All done"). The staging name is short and fixed, so a source name that fits the 255-byte limit still works.
  A publication error now shows the shared helper's reason in the log. **Known limit:** a copy output on an exFAT or FAT
  drive cannot be named exclusively (the same rule as every other tool); it fails with that explanation instead of saving
  directly, so choose an output folder on another drive. A window closed while an image is still being encoded can leave one
  `.act-tmp-cover-*` staging file beside it (the bounded shutdown predates this change).
- **The complete GNU GPL v3 text ships in the archive** as `LICENSE` (the project inherits GPL-3.0 from
  epub2tts-edge). It is the canonical text, byte for byte, tracked and pinned to LF; the packager's root allowlist now
  names it and refuses a root file that git does not track. No model weights are added or redistributed.

---

## [0.8.0] - 2026-11-14 — OmniVoice; Windows release on maintainer-accepted verification evidence (macOS pending)

**Release (Windows only, 2026-11-14).** `AudiobookTool-Windows-v0.8.0.zip`, tag `v0.8.0`. The one canonical
full gate (`2026-11-14_113416_full_c8e8` on `c583d78`) FAILED on five verification pins that predated v0.8.0's
additions, with no product defect; they were fixed in `ee426fd` and their focused checks passed. The owner accepted
the combined evidence for this Windows release as a maintainer exception and decided not to rerun the full gate
(`files/release-history/ACT-v0.8.0-Windows-Release-Acceptance.md`). Qualified: Windows 11 (HOME-PC) at 100% display
scaling. Not qualified: the Windows long-path switch-on on a computer where the setting is off, installations with
long paths off or exactly at a limit, Windows 10, other computers, scaling and GPUs, and the full five-component first
run on the final code. macOS v0.8.0 is not supported or published.

**Added**
- **OmniVoice, a fifth optional local engine (Windows, NVIDIA GPU only):** six cloned voices, *OmniVoice - Female 1*,
  *Female 2*, *Male 1*, *Male 2*, *Male 3* and *Male 4*, after the other voices in TTS Audiobook (34 voices in all). Each
  is conditioned on its own bundled recording (at most 10 s; Male 1 is 10.2 s by the owner's decision) and the owner's
  transcript of it. It runs offline in its own worker environment (`.venv\engines\omnivoice`; see Changed), prepares the
  text once with the existing speech
  preparation (default `v1`, all classes expanded for now), uses bounded workers so GPU memory does not build up over a
  long book, and Cancel stops it mid-chunk or mid-encode without publishing anything. (v0.8.0 Phases 1-2)
- **A fifth first-run choice, unchecked:** *OmniVoice — Six Cloned Voices*, also offered by Install & Continue. The review
  screen shows the licence and hardware terms before Install, and **View licence terms** opens each licence text. An
  existing matching environment is checked and adopted without downloading anything. (v0.8.0 Phase 3)
- **Windows path length: a clear README section and an optional long-path step in first-run setup (owner requirement
  2026-11-13).** The README's new "Important: Windows Installation Path Length" section recommends a short folder
  (`C:\AudiobookTool`), gives the limits the app enforces and explains Windows' "Enable Win32 long paths" setting and how to
  change it by hand. Where the app's folder is too deep for Windows as it comes but would fit with that setting on, the
  first-run window now shows the two ways forward before anything else: move the app (recommended), or switch long
  paths on. The setting is changed only if that button is pressed and Windows' own permission prompt is approved
  (Windows' own registry tool makes the one change; setup is never run as administrator). Setup then checks in a new
  process that long paths really work, says "restart Windows" if they do not yet, and otherwise starts again and
  continues. Declining, cancelling or a managed computer's refusal changes nothing. The README gives the limits as
  measured and enforced, says apart from them what was installed for real (one Windows 11 computer with long paths
  on, folders of 89 and 102 characters), and says that the switch-on itself has not yet been tried on a computer
  where the setting is off (2026-11-14).
- **README:** a v0.8.0 section, including the non-commercial terms (OmniVoice weights are
  CC-BY-NC) and the audio tokenizer licence's attribution. (v0.8.0 Phase 4)

**Changed**
- Every cloned engine has its own six reference recordings: 18 bundled WAVs in
  `files/Cloned-Voice-Uploads/<Engine>/`. Qwen3 keeps its original six byte for byte (renamed); Chatterbox uses the owner's
  new recordings. The release archive carries exactly these 18. (v0.8.0 Phase 2 correction)
- Application identity is 0.8.0 (`scripts/shared/version.py`, `config.toml`). (v0.8.0 Phase 4)
- **One `.venv` folder, three independent environments (owner decision 2026-11-13, unified `.venv` layout):** the
  OmniVoice engine is installed at `.venv\engines\omnivoice`, inside the app's own `.venv` beside the Qwen3 engine
  (`.venv\engines\qwen3`). Each of the three keeps its own Python packages; nothing is merged. Earlier builds of this
  unreleased version installed OmniVoice beside `.venv`, as `.venv-omnivoice`. This version never uses that folder:
  Install & Continue builds the engine again in its new place from the same pinned packages (a model already on the
  computer is reused), checks it there, and only then moves the old folder, whole and never deleted, to
  `files\runtime-data\omnivoice\set-aside`. If anything fails or is cancelled first, the old folder stays exactly where
  it was.
- Repairing the app's own environment waits for OmniVoice as it does for Qwen3 (it is refused while either is
  converting or being installed) and carries both engines across unchanged.
- OmniVoice is not installed in a copy of the app whose folder path is too long for Windows to load the engine from
  inside `.venv` (more than 119 characters, or 83 where Windows long paths are off); it says so before downloading
  anything, and every other voice is unaffected.
- **The app's folder-path limit with Windows long paths on is 123 characters (was 131).** Measured on two real
  installs, Qwen3's deepest program library sits 132 characters below the app's folder since the engine moved inside
  `.venv` (v0.7.0), which the old limit did not allow for: a folder of 128 to 131 characters was accepted although that
  library could not have loaded there. The limit with long paths off stays 87. A copy already installed in a folder of
  124 to 131 characters still starts; its next repair or setup asks for a shorter folder.
- Wherever setup or a repair depends on Windows long paths (a folder longer than 87 characters), it first checks in a
  new process that long paths really work there, and stops with a plain instruction if they do not.
- A "folder too long" refusal now also names the long-path way where that would be enough, and says so where it would
  not.

**Fixed (v0.8.0 unified `.venv` layout)**
- An OmniVoice engine whose files were damaged after it was installed stayed "ready": every conversion failed and no
  repair was offered. The failed conversion now records the damage, the voices say why they are unavailable, and
  Install & Continue repairs the engine (the damaged environment is kept aside, never deleted).
- A repair or cleanup refused because voices were being installed said "Qwen3" whichever voices they were; it now
  names no engine.
- An app environment whose own `python.exe` had been deleted (the `.venv` folder still there) could not be set up
  again: setup kept the folder, had nothing to run and failed on every start. It is now replaced like any environment
  that cannot run: set aside, rebuilt, and the Qwen3 and OmniVoice engines inside it are carried into the new one
  unchanged. (Found during the recovery acceptance on a disposable copy; the behaviour predates v0.8.0.)
- Qwen3's **Check and repair** answered "Everything checks out" for an engine whose package had lost its own files,
  while every Qwen3 conversion failed and pointed back at Check and repair. Its check now imports what a conversion
  imports, finds the damage and rebuilds the engine. (Found during the recovery acceptance; the behaviour predates
  v0.8.0.)

**Fixed (tests and tooling only, v0.8.0 Phase 4)**
- Tests that still pinned 28 voices, four engines or version 0.7.2 now assert the current roster and identity; the 28
  historical voice previews stay a fixed collection of 28. `m4b_nero.py` is documented in the M4B module map. The speech
  A/B dev tool no longer fails to load with five engines. The coverage inventory maps the OmniVoice and Nero features.

**Fixed (v0.8.0 independent review remediation, 2026-11-14)**
- An OmniVoice engine with a damaged or missing program library (for example a PyTorch DLL Windows refuses to load)
  stayed "ready": each conversion failed, but the damage was never recorded and no repair was offered, because Windows
  reports such a library as an `OSError`, not an import error. The engine now records it, says why its voices are
  unavailable, and Install & Continue offers the repair. Running out of memory while the engine starts says so ("close
  other programs and try again") and is never mistaken for damage; Smart App Control and the network guard are not
  either. (Independent review R1)
- A folder name holding characters such as emoji was measured shorter than Windows measures it, so a folder slightly
  too long could pass the path-length checks before a download. Every path-length check, the long-path offer, its
  message and the long-path proof now count as Windows does. The limits themselves are unchanged. (Independent review R2)
- Tests only: the long-path tests no longer create folders at the root of drive C: (an earlier run left two empty
  folders there on the development computer; they are reported, not removed). (Independent review R3)

**Verification only (v0.8.0 Phase 5 gate remediation, 2026-11-14; no program change)**
- The one canonical full gate on `c583d78` (`2026-11-14_113416_full_c8e8`) FAILED on five verification pins that
  predated v0.8.0's additions, with no product defect. Fixed in the gate and tests only: the first-run journeys expect
  the five choices (OmniVoice fifth, off) and take the path limits from the application (F1); the pip guard approves
  the long-path probe's one pip call and pins it whole (F2); the cancel guard names OmniVoice's route (F3); the
  OmniVoice real-clone opt-in skip has its own exact rule (F4); 17 coverage ids name real parametrized tests (F5).
  Focused checks pass; a new full gate has not been run.

**Owner listening:** the owner approved all 12 tracks of the OmniVoice listening pack (the owner's statement, recorded
2026-11-14).

**Independent review:** done (Codex, 2026-11-14): three findings, R1-R3, fixed the same day (see Fixed above).

**Full verification gate:** run once, on `c583d78` (`2026-11-14_113416_full_c8e8`): FAIL; its five findings are
fixed (see Verification only above).

**Not done, released without by the owner's decision (2026-11-14):** a passing full verification gate on the
corrected tree; the Windows long-path switch-on tried for real on a computer where the setting is off, and a
real installation with long paths off (an external Windows qualification). See Release above.

---

Older releases: [v0.6.7 to v0.7.3](../files/documentation-history/changelog/Changelog-v0.6.7-to-v0.7.3.md) (from `[0.7.3]` to `[0.7.0]`) and [v0.1.0 to v0.6.6](../files/documentation-history/changelog/Changelog-v0.1.0-to-v0.6.6.md).
