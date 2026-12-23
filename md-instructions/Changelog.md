# Changelog

All notable changes to the Audiobook Creation Tool are recorded here.

Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Version numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

**Convention:**
- During active development, log work-in-progress under `[Unreleased]` with one entry per session.
- When a plan checkpoint is complete, record it under the version's entry in a few lines: what changed for a person, what changed for a developer, and the release status. Run ids, measurements and reports belong in `Handoff.md` and `Decisions.md`, not here.
- On release, rename `[Unreleased]` to `[X.Y.Z] - YYYY-MM-DD` and start a new `[Unreleased]` section above it.
- Categories: **Added** / **Changed** / **Fixed** / **Deprecated** / **Removed** / **Security**.

---
### Release-history index (navigation only; added by Phase 0B on 2026-11-25)

Nothing is rewritten. Since DOC-1 (v0.8.2 Phase 2, 2026-11-27) this file keeps the 0.8.x sections; the sections from `[0.7.3]`
down moved unchanged, byte for byte, to [v0.6.7 to v0.7.3](../files/documentation-history/changelog/Changelog-v0.6.7-to-v0.7.3.md) and
[v0.1.0 to v0.6.6](../files/documentation-history/changelog/Changelog-v0.1.0-to-v0.6.6.md). Find a section with its heading text.

- `[Unreleased]` — nothing yet.
- `[0.9.0]` — published 2026-12-23 (UTC), Windows and macOS; tag `v0.9.0` at `40e20ac8` (archives built from `ec2df9af`). Work from P01-C (2026-12-03) to P09. The per-checkpoint entries as they stood through P07-B are word for word in the archive named in its status paragraph.
- `[0.8.2]` — published 2026-12-02 (UTC), Windows and macOS; tag `v0.8.2` at `7f7ffc9` (archives built from `2aadeaa`).
- `[0.8.1]` — published 2026-11-21 (UTC), Windows and macOS; shipped on a maintainer exception.
- `[0.8.0+macos.1]` — macOS-only revision; never tagged separately, it shipped inside 0.8.1 (its heading still reads as a candidate, as written then).
- `[0.8.0]` — 2026-11-14, OmniVoice; Windows release on maintainer-accepted evidence.
- `[0.7.3]` — 2026-11-12 hotfix; then `v0.7.2 release-readiness history` and the `[Unreleased] — v0.7.2 Phase …` blocks (Phases 3 to 9), then one plain
  `[Unreleased]` block holding the v0.7.0-era and v0.6.7-era work before `[0.7.0]` (2026-11-02).
- `[0.6.6]` — 2026-09-30 (the v0.6.x checkpoint history is inside and below it).
- `[0.5.0]` 2026-07-06, `[0.4.0]` 2026-06-05, `[0.3.2]` and `[0.3.1]` 2026-06-04, `v0.2.0 — Installer Hardening (macOS)`, `[0.1.3]` to `[0.1.0]` 2026-05-29/30.
- The file ends with early planning residue (`Decisions (Phase 0)`, `Open Questions`, `Session Log`); treat it as history.

## [Unreleased]

Nothing yet.

## [0.9.0] - 2026-12-23

**Published (2026-12-23).** GitHub release https://github.com/elmatthe/audiobook-creation-tool/releases/tag/v0.9.0 (stable, latest), tag `v0.9.0` at `40e20ac81adfae6b7d2817f102cc1b0adf66ac53`. Attached: `AudiobookTool-Windows-v0.9.0.zip` (5,004,593 bytes, SHA-256
`2068c8de8263010a18df7805a19482e1c7b26d349d78b47902037b0acff282bc`) and `AudiobookTool-MacOS-v0.9.0.zip` (5,005,112 bytes, `e5cc1d6e939c1ff3e600e7fabcbc8bb8d478aacceb1d707f2282ac132c3f22f7`), exactly the accepted pair built from `ec2df9af`. v0.9.0 is a structural refactor and simplification, not a feature release: the six tools and v0.8.2's user experience stay, two engines go, installation is fresh-only, the
code is one `src/act` package and the developer workflow is smaller. P08-A (the Windows compatibility investigation) and P08-B (native Windows acceptance) were accepted with qualifications, as was P08-C (native macOS acceptance with coordinated Windows verification); P08-D (the performance comparison) was accepted with qualifications; P08-E (final regression) and the P08 milestone were accepted with qualifications; P09-A to P09-D (release
preparation) were accepted with qualifications, and P09-E, which integrated and promoted the candidate, was accepted. Planning accepted P09 and v0.9.0 as a whole with qualifications on 2026-12-23. Where the project stands and what is open: `Handoff.md`; why: `Decisions.md`. The per-checkpoint entries of this section as they stood through P07-B, with
their run ids and measurements, are word for word in
[the archive](../files/documentation-history/changelog/Changelog-v0.9.0-checkpoints-through-P07-B.md); each is dated and cites its Decisions entry.

**Removed** (what a user loses)
- **Qwen3-TTS** (P01-C, 2026-12-03): its eight voices (Aiden and Ryan, six cloned), its two setup components, and the reference-transcript workflow behind `developer_mode` (an old `[development]`
  entry is an unknown key, mentioned once and ignored).
- **Chatterbox Turbo** (P01-D, 2026-12-04): its six cloned voices and its setup component. Both retired engines and their fourteen voice identities are refused everywhere and never run as another voice.
- **Migration from an earlier version** (P02-A, 2026-12-04; owner decision D-90-2): the app installs fresh and never adopts, moves or deletes an earlier version's environment, interpreter or models;
  Preferences & Data › Remove Earlier-Version Files… is gone. Mandatory offline-first setup and repair was withdrawn (P02-B).

**Changed** (what a user sees)
- Edge, Kokoro and OmniVoice are offered with the same 20 voices on Windows and macOS (Edge 5, Kokoro 9, OmniVoice 6); Steffan stays the default.
- Install and repair ask for the download first and then run one locked sync; a healthy launch never downloads. An environment is the app's only when its ownership record names that very folder; a foreign,
  moved or copied one is preserved and refused (P02-B, P02-B-R2, P02-C). Both launchers run only the app's own managed Python.
- Everything the app builds lives under `env/`: the environments, its own uv and managed Python 3.12.15, and the package cache (P03). The shipped configuration is `files/config/config.toml` (P04-E1).
- The first-run setup window calls its voice download figures estimates: "about N" rather than "up to about N", and "Estimated download sizes are shown for your review" rather than a promise of exact downloads (P08-E, owner-approved). The figures, the consent and the checks on every downloaded file are unchanged.
- macOS: the M4B Converter uses its seeking route; continuous-route qualification is deferred beyond v0.9.0 (owner decision, P04-F26).
- The README in the download describes v0.9.0: a fresh installation in a new, empty folder (never over an earlier version), 20 voices from three engines, current sizes and limits (P09-A).
- The code is one package, `src/act`, with each shared service and each tool in modules of its own and no change in behaviour (P04 to P06).

**Fixed** (what a user sees)
- The M4B Converter no longer publishes a damaged or cut-short audiobook as if it were complete (ACT72-083, P06-D): a file that ends early is refused before anything is written, a book FFmpeg cannot decode in
  part is refused at the file holding the damage, and every finished file is measured against its source. Sound books convert to exactly the same files.
- MP3 Tool: lengths are validated to one MPEG frame, an output whose length header disagrees with its audio is not published, and a timestamp that rounds up to a whole minute or hour carries (FIX-MP3-01, P02).
- Cancel: no Edge request starts once Cancel is accepted (D-90-1-R2); a rare permanent window freeze after Preferences & Data or Clear Downloaded Data was opened is gone (P05-C); on macOS Cancel while the
  Converter, Editor or Maker was examining a book or asking about xHE-AAC no longer reports failures; and in the Maker and the Editor a new run started right after a cancelled one no longer loses a book to the old
  run's clean-up (P05-E).
- M4B Metadata Editor: Remove Series Numbering works on books whose series name is only their album, as tone and Libation rips are tagged (P06-E).
- Windows: how deep the app's folder may be with long paths on is 107 characters (106 for OmniVoice), measured against Windows' own 250-character library limit; a deeper folder is told to move before anything
  is changed or downloaded (P05-A). macOS: starting and closing the app from the `.command` file no longer wait a second for programs already ended (P05-C).
- macOS: "Install & Continue" and "OmniVoice licence terms" are readable on a Mac in Dark mode while the app is set to Light (P09-C, `05af7f36`), and the licence window's Close and Open buttons and its
  scrolling work when it is opened from "Install & Continue"; on both systems View licence terms brings a minimised licence window back (P09-C, `ec2df9af`). v0.8.2 has these faults too.
- Importing one file says "Added 1 file.", and the OmniVoice download note no longer runs two sentences together (P09-C, `ec2df9af`).
- The message about an engine folder the app did not make no longer pushes Start, Pause and Cancel off the smallest window (P02-D).

**Security**
- Setup, repair and Clear Downloaded Data refuse `env` or any of its tool folders reached through a link, before they write, download or run anything (P03-B, P03-C). On a Mac, first-time setup and repair now
  install the app's Python into `env/python` (a missing space in the stage-0 script ran two settings together; corrected before any release, P03-B).
- The app never makes its runtime-data folder, nor writes its environment record, through a folder that is a link, and a damaged environment record is a malformed record, never an exception (P02-B-R2).

**Developers**
- Layout: program code in `src/act/` (imported as `act.*`), tests in `tests/` by area with `tests/pytest.ini`, dependency projects in `env/pyproject.toml`, `env/uv.lock` and `env/projects/<engine>/`, `scripts/` retired
  (P03, P04). The bootstrap is eleven one-way modules, jobs and what they report are two, and every tool has the same shape: plan, worker side, processing and panel (P05, P06).
- Verification (P07, 2026-12-18). **P07-A:** the inert guarded-group split is gone, the routine guard is self-contained in `tests/support/`, and `changed` routing is canonical: a source change runs its reviewed
  tests and owes its component regression instead of being INCOMPLETE. **P07-C:** a `src/act` module's tests are its reviewed tests plus the test modules that import it (one hop), a deleted test is found by the
  test functions it defined, the 37 historical census ids that no longer resolve are each accounted for in `coverage.json` (`macos.census_reconciliation`; one unresolved requirement, the OmniVoice download consent),
  and real-tree guards hold the correspondence. **P07-B:** Ruff 0.17.8, a developer-only linter pinned in the `dev` group of `env/pyproject.toml` (never installed by a user profile or a release), one configuration
  in `[tool.ruff]`, one documented command, a conservative rule set that passes on all 638 tracked Python files; a deleted or renamed test is resolved function by function (the P07-C correction C-R1, C-R2). The
  wider default set (2,299 findings) and nine ignored Bugbear codes (239) are a recorded backlog, not fixed. *Correction to the archived P07-B entry, which says "No application file changed": four application
  source files changed, by lint annotations, comments and documentation only (an import added in `bootstrap/base_env.py` and one in `features/tts/panel.py` for names their annotations use, an inline `noqa` in
  `features/tts/panel.py` and `features/tts/worker.py`, one zero-width character removed from a docstring in `media/ffmpeg/portable.py`); no application behaviour was intentionally changed.*
  The inclusion guard holds that every tracked Python file is included; which further Python files inside the four target folders are linted is Ruff's own decision and is not asserted (narrowed by P07-E; P07-D had said an untracked file inside them is linted too).
- **P07-D (2026-12-18, accepted with qualifications):** the five documents are current-only (the superseded text of Decisions, Handoff, Briefing, Feature Map and this section is kept word for word under
  `files/documentation-history/`), P07-B's native macOS confirmation is done (Ruff 0.17.8 on Apple Silicon, the documented command passes over 638 of 638 tracked Python files, the production profile unchanged),
  and `media/ffmpeg/macho` is mapped to the test that genuinely tests it. Verified on macOS: `quick` PASS; `regression --component gate` 737 passed, 116 skipped, 0 failed (on `93caf1d2`, and again on the code commit `4d822fcb`); focused runs of 87 modules (5,213 passed) and of 14 modules with `tests/repository` (1,640 passed), 0 failed; collection 16,752 tests in 330 of 330 modules, one test renamed and none added or removed; `inventory.py check` 0 problems, 270 features.
- **P07-E (2026-12-19, accepted with qualifications):** retained history has one index, `files/documentation-history/README.md` (what every historical record is, its source commit and path, its cutoff, its status and what fixes it in place); the superseded v0.8.2 plan
  `Developer-Experience-Upgrade.md` moved unchanged (the same Git blob) to `files/documentation-history/plans/`; the archives named `…P07-C` are stated to hold the record through commit `93caf1d2`, P07-B included; the ignored local evidence is classified and its cleanup
  candidates are listed, none removed or authorized; GATE.md says a gate is started in the foreground and what the Ruff inclusion guard holds. Documents and one test docstring only: no application behaviour, verification policy, dependency or ledger changed.
- **P07-F (2026-12-19, accepted with qualifications):** the final developer-experience closeout. P07-D's small code change is confirmed on Windows (the documented Ruff command over all 638 tracked Python files, the Ruff and lock contracts and the correspondence guard pass; the five macOS-only tests are not applicable there). A cold-start read of `AGENTS.md` and the five documents found and fixed small defects, among them a stray regex artifact in the Briefing, a layout block that listed a private folder as tracked, macOS-only commands in the Handoff and the history index's cutoff wording. `quick` still FAILs on `doc-links` on HOME-PC's working tree only because of the owner's two deleted plans; the committed tree has no broken link. Documents only: no application source, test logic, ledger, gate, dependency or environment changed, and nothing was cleaned or retired.
- Not changed by P07: the application's behaviour, the 270 features and 267 required ids, every journey, adapter, scenario and gate mode (all registered and runnable; retirement is the owner's), and `test_real_clone_proof`.
- Verification state: macOS full gate `0bd7` PASS on `6ddc6ec` and Windows full gate `e5dc` FAIL on the one restricted `tts.kokoro-local` journey on `f31376c` (P06 closeout, 2026-12-18); no full gate has run since
  (`Handoff.md`, `Decisions.md` §3).
- **P08-A (2026-12-19, accepted with qualifications):** the Windows compatibility investigation and native acceptance preparation, with no application change. OmniVoice's Smart App Control limitation (torch's unsigned `shm.dll`, 2026-12-02) does not currently apply to the installed engine on HOME-PC: it loads today under SAC enforce, and the same engine installed, was proved and narrated on 2026-12-06; its cause is unexplained and it stays a platform risk for a fresh copy. The restricted Windows Kokoro journey's FAIL is classified as a limitation of the Low-integrity journey against a Medium-created lock, not a regression of the supported product; its release disposition is the owner's. The OmniVoice download-consent requirement and the clone proof are prepared as owner choices (plan 16.73), nothing retired or changed. Verified by three `focused` runs (295, 93 and 63 passed, 0 failed) and read-only readings; no full gate, journey, narration or download.
- **P08-B (2026-12-20, accepted with qualifications):** native Windows application acceptance. **Application:** the OmniVoice plan discloses the engine's package download as an estimate that uv fetches and the app neither counts nor caps (Q2 option A; the new "at most" figure, the `incomplete` repair figure as an upper bound, one disclosure paragraph; the consent, the app's byte budget and each file's size and SHA-256 unchanged), a double full stop is gone (F1) and a start check that fails after a complete install is no longer called an incomplete download (F2, OmniVoice); the census entry formerly unresolved is `redefined-by-owner-decision`. **Acceptance:** the six tools by use at ordinary integrity with real Kokoro and live Edge narration (39 scenario results PASS); the first Windows full gate since P06, `2026-12-19_171217_full_4b26`: 16,114 passed, 0 failed, 647 skipped within rule, 55 of 56 journeys, 267 of 267 features, FAIL on the restricted `tts.kokoro-local` journey alone, as `e5dc`; `close-during-work` PASS; `edge-low-memory` 59 of 61 checks and `m4b-scaling` 76 of 79 (all 30 outputs byte-equal to the pinned references), the rest owed with their causes. **Verification gate:** four corrections of its own fixtures (the staging watch's race at `stop()`, the edge qualification child's stale wrap, a cleanup crash on a folder the application gave back, the benchmark's count of the P06-D measurement pass), each with a test that is red without it. The OmniVoice narration was not run (memory). Nothing was merged, tagged or released. Plan 16.75.
- **P08-C (2026-12-21, macOS part, accepted with qualifications):** native macOS acceptance and the first assignment coordinated between the two machines. **Application:** the package-download total no longer calls an estimate added to a ceiling "at most" (an estimate stays an estimate) and the repair figure says it is an estimated ceiling and not a limit on what uv transfers, with the consent, the byte budget, each file's size and SHA-256 and the locks unchanged; a Kokoro engine whose start check fails after a complete install is no longer called an incomplete download. **Acceptance:** Kokoro, OmniVoice (the Mac's GPU) and live Edge narrated through the real TTS panel on the Mac, an offline relaunch, and the four macOS qualifications rerun (all PASS); the first macOS full gate since P06, `2026-12-21_212054_full_b2eb`, FAILS (0 failed tests, 48 of 49 applicable journeys): one first-run window pin that predated the word "about" (corrected in the verification fixture) and four Windows-only tests with no macOS skip rule (the owner's decision). **Process:** `AGENTS.md` 9b, the standing directive that lets the two sessions message each other and coordinate one assignment. The Windows OmniVoice narration, `edge-low-memory`, the T5 correction and the final `m4b-scaling` did not run. Nothing was merged, tagged or released. Plan 16.77.
- **P08-C closeout (2026-12-22, accepted with qualifications):** **Application:** a setup total that holds an estimate and a part with no size reads "about N plus an unknown amount" instead of "at least N"; the first-run plan's note no longer calls an estimate the most a choice could cost; a choice with an unsized part is not called "nothing to download". Consent, budget, hashes and locks unchanged; no shipping plan has an unsized part. **Verification:** the `m4b-scaling` T5 check counts FFmpeg's proven progress records apart and refuses raw totals that are missing or contradictory; six Windows-only tests joined the macOS skip rule (owner decision); a racy guardian-loss test was corrected. On Windows OmniVoice narrated and `edge-low-memory` and `m4b-scaling` (on `f5ed3082`) pass; the macOS full gate passes on `35f8c0b8`. Nothing was merged, tagged or released. Plan 16.79.
- **P08-D (2026-12-22, accepted with qualifications):** the performance comparison against the v0.8.2 baseline, on Windows and macOS, with no application change. On Windows, launch, idle memory, narration, preparing large jobs, responsiveness and Cancel are no worse than v0.8.2 beyond measurement spread. On macOS only launch had a comparable earlier figure (unchanged); the rest are recorded as present values within the absolute limits. **One real slowdown is disclosed, and the owner accepted it for v0.9.0:** the M4B Converter now checks the length of every file it writes before publishing it, which adds about 5% to a split conversion on the normal route and 11 to 19% on the faster one-decode route; it is what stops a damaged book being published as complete. Live Edge speed was not measured.
- **P08-E (2026-12-22, accepted with qualifications):** the phase-wide closeout. **Application:** the first-run download sizes read as the estimates they are (owner-approved wording), and a defect the final Windows gate found is fixed: the M4B Converter could refuse a complete book as cut short, because FFprobe was measured answering its end-of-file check with no packets, exit 0 and no error (2 of 12,744 identical reads). An answer that says audio is missing is now read a second time and the further end decides; a file that is really cut is still refused. The check came with P06-D and was never released. **Final full gates on `c5178bca`:** macOS PASS (16,315 passed, 482 skipped); Windows FAIL on the restricted Kokoro journey alone (16,147 passed, 647 skipped, 55 of 56 journeys); 267 of 267 release-required features on both. Record: plan 16.83.
- **P09-E, E0 to E4 (2026-12-23, accepted by planning):** the voice-preview gallery is complete: six OmniVoice previews, made by the application's own OmniVoice route on Windows and authorized by the owner, stand beside the 14 Edge and Kokoro ones, which are unchanged (20 of 20).
  `files/dev-tools/voice_previews.py` supports the engine, records what made each of the six, and refuses an unregistered voice or a wrong engine; the gallery's links are relative, so they follow the version being read. Neither the gallery nor the tool is part of a release;
  the application and both candidate archives (`ec2df9af`) are unchanged. `focused` `2026-12-23_090512_focused_f278` and `2026-12-23_090509_focused_bdea` PASS. P09 A to D were accepted with qualifications.
- **P09-E5 and E6 (2026-12-23, accepted by planning):** v0.9.0 is merged into `master` with an ordinary merge commit (`12a2ad42`) that keeps the owner's deletion there; the accepted archives, built from `ec2df9af`, are promoted unchanged on both machines (plan 16.91 C) and attached to the owner's draft release, which was published later the same day. No application change.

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
