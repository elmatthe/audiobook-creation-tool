# ACT v0.8.2 — Application-focused release closeout (macOS and Windows)

Owner directive 2026-12-01 (root `AGENTS.md`, Decisions "Application-First"). Claude Code on HOME-MacOS, 2026-12-01.
Candidate: `0.8.2` at `c5bdef8` plus the Application-First commit and the one application fix below. Everything on the Mac
ran through the **normal launcher** (`open Setup_and_Run-audiobook-creation-tool.command`, the LaunchServices route a
double-click uses) on the existing candidate copy `files/dev-work/p9r48/c` (Kokoro installed, the app's own FFmpeg 9.0.1).
The agent drove the real window itself (CGEvent clicks, the native file dialogs, keystrokes) and checked every result
from the output files, `ffprobe`/`ffmpeg` decoding, hashes and the app's logs. Inputs: small real media in
`~/Desktop/ACT-check` (a 97-word TXT, a 6,969-byte TXT, five 20 s speech MP3s in two folders, a 90 s three-chapter M4B
with cover, a 1051×1500 JPG, a 4000×3000 HEIC). No clone, environment or model copy was created.

## Application functionality matrix (macOS, Apple Silicon, macOS 27)

| Feature | Previously verified evidence | New result (this closeout) | Application defect | Owner check left |
|---|---|---|---|---|
| Normal launcher, startup | Phases 6–8 native Mac launches; partition run `c5bdef8` (17,377 tests, 0 failures) | PASS: launcher health checks (environment, FFmpeg, Kokoro) then the window, "TTS Audiobook — ready." Three launches. | — | — |
| Safe shutdown | Phase 8 Mac containment proofs | PASS: Cmd+Q twice; the app and Kokoro worker exited, no child left. | — | — |
| Targeted repair | Phase 6 Mac migration/repair | PASS: one deleted package file (`mutagen/__init__.py`) found at launch; only that package reinstalled, offline, RECORD and imports verified, app started. | — | — |
| First run from a fresh download | Phase 7 Mac Gatekeeper + extraction; Phase 8 Mac first run | NOT RUN (needs a new copy and ~0.75 GB of downloads; owner approval). | — | Final-candidate ZIP first run (Phase 9C) |
| TTS — Edge | Mac: reused evidence only | **FAIL, then FIXED**: see APP-1. After the fix, PASS: 35.6 s MP3, decodes cleanly. | APP-1 (fixed) | — |
| TTS — Kokoro | Phases 5C, 8 (Mac) | PASS: 36.0 s MP3 from the same 97 words; the owner's own `test.txt` run also produced audio. | — | Optional listening |
| TTS — OmniVoice (Mac) | Phase 5B native Mac (installs, synthesis, memory) | NOT RUN: not installed in this copy (no model copy made). | — | — |
| TTS — Chatterbox, Qwen3 | Windows only by design | n/a on Mac (the app says "not offered"). | — | Windows |
| TTS Pause / Resume | Kokoro P2 real tests (opt-in) | PASS: Pause during file 1 let it finish and publish, file 2 not started, worker kept; Resume finished file 2. | — | — |
| TTS Cancel | as above | PASS: Cancel mid-inference: "Cancelled.", worker gone within 3 s, nothing published. | — | — |
| TTS Retry Failed | routine tests | PARTIAL: Retry re-ran the failed file (same error before the fix). A successful retry after a transient failure not observed. | — | — |
| Importing (files, folders, native dialogs) | routine tests | PASS in every tool (Add Files, Add/Import Folder, subfolders → Books). | — | — |
| MP3 Tool | partition run; real-media tests | PASS: Combine → 66.0 s and 44.0 s books (+2 s per track); Write ID3 → five 22 s tracks; shared Album Artist, per-Book Album, artwork, numbering, chapter titles exactly as entered. | — | — |
| M4B Maker | partition run | PASS: two AAC M4Bs (60.0 s / 40.0 s), chapters at the track boundaries, cover, Title/Artist/Series/Series-Part. | — | — |
| M4B Converter | partition run; real-media tests | PASS: Split by chapter → 30.0/30.0/30.0 s MP3s, chapter titles, artist, album, track, cover. Genre dropped by its documented allow-list. | — | — |
| M4B Metadata Editor | partition run | PASS: title, year, series, HEIC artwork, chapter 2 renamed; audio stream bit-identical to the source (MD5). | — | — |
| Cover Image | partition run | PASS: JPG and HEIC → 1024×1024, letterbox and centre-crop both correct, HEIC upright, formats kept. | — | Visual taste (optional) |
| Source preservation | routine tests | PASS: all 10 inputs byte-identical after every run (SHA-256). | — | — |
| Window resize, responsiveness | Revision 51 layout work | PASS: 500×300 request clamps to 1120×828; widening reflows; the window stayed responsive during runs. | — | — |
| Dark / Light mode | Phase 8 | PASS: toggles in place ("Appearance: Dark." then "Light."). | — | — |
| Output folders | routine tests | PASS: one numbered run folder per run under `Downloads/Audiobook-Creation-Tool-Outputs`. | — | — |

### APP-1 (fixed): Edge narration failed on macOS once the launcher's Terminal window closed

- **Symptom.** Every Edge run failed: "short-sample.txt could not be converted. — ContainmentUnavailable: the launch gate of
  ffprobe did not identify itself; nothing ran". Retry failed the same way; Kokoro was unaffected.
- **Root cause.** `bootstrap.launch_gui` started the detached app window without setting standard input, so on macOS the
  window kept the launcher Terminal's tty as fd 0. The `.command` closes its own Terminal window, which revokes that tty
  (`lsof`: fd 0 `(revoked)`). FFmpeg's launch gate is a Python child that inherits stdin; it died at start with
  "Fatal Python error: init_sys_streams … [Errno 9] Bad file descriptor" (the launch log), before it could identify
  itself. pydub's ffprobe (Edge's audio assembly) is such a child; Kokoro's encoding runs inside its worker and was not.
  Anything run from a Terminal that stays open (every test) never sees it.
- **Fix.** On macOS/POSIX the window is started with `stdin=subprocess.DEVNULL` (`scripts/shared/bootstrap.py`). Windows
  is unchanged. Regression: `test_launch_crash_detection.py::test_the_mac_launch_is_unchanged` asserts it (failed before
  the fix, passes after). Native proof: after relaunch, fd 0 is `/dev/null` and the same Edge run succeeds.
- **Affected modules re-run.** launch, child ownership, first-run ownership, P1B containment, normal-exit retirement and
  coverage: 167 passed, 10 skipped (Windows-only rule). One heavyweight test was refused by the routine guard because it
  was run outside the gate (the known open 9A-03 force-quit test; not an application result).

### Minor observations (owner decision 2026-12-02: 1–4 fixed in v0.8.2 on HOME-PC, 5–6 deferred to v0.9.0)

1. At the minimum window width the Activity **Summary** lines are cut at the right edge (no wrap, no horizontal scroll).
   The full text is in Detailed and shows at wider windows. **Fixed (A), see the Windows section.**
2. A cancelled TTS run shows "2/2 100%" and an internal id ("occ-000004") under the bar. **Fixed (B).**
3. A failed or cancelled TTS run leaves its empty numbered folder (e.g. `TTS-Audiobook-2`). **Fixed (C), all six tools.**
4. A failed file's Summary line gives no reason; the reason is only in Detailed and the session log. **Fixed (D).**
5. M4B Maker does not prefill Artist/Album from the MP3 tags and names chapters by file name; the MP3 Tool uses the tags.
   **Deferred to v0.9.0** (enhancement; current semantics unchanged).
6. The Metadata Editor embeds a HEIC cover at full size (a 4000×3000 PNG), not downscaled. **Deferred to v0.9.0**
   (optional artwork resizing/optimisation; current semantics unchanged; reproduced on Windows).

## Verification-infrastructure limitations (not application defects)

- **macOS admission console reader** (`files/dev-work/verification-gate/helpers/admission.py` `_console_answer`) imports
  Windows-only `msvcrt`, so an admitted macOS full run cannot be authorized. Not corrected (Revision 52 withdrawn).
- Heavyweight tests (`routine_effects`) refuse to run outside an admitted gate run; the first-run force-quit test
  (9A-03) and the opt-in Kokoro/OmniVoice real modules are therefore unexecuted by the gate. Their application behaviour
  is covered above by real use where it matters (Pause, Cancel, Quit).
- The macOS M4B continuous route's 17 build proofs stay deferred to v0.9.0 (owner, Revision 49). Production is unchanged.

## Remaining owner checks (product decisions only)

- Optional: listen to the Edge and Kokoro samples in `~/Downloads/Audiobook-Creation-Tool-Outputs/TTS-Audiobook-Outputs/` (Mac).
- Approve the final-candidate ZIP first run on the Mac (new copy plus downloads) in Phase 9C (the Windows ZIP first run passed).
- Merge authorization (see "Merge and cleanup").

## Windows application acceptance (HOME-PC, Claude Code, 2026-12-02)

Windows 11 Pro 26300 (Insider), RTX 5070 12 GB, Smart App Control **on (enforce)**. Development checkout `C:\ACT-Dev` on
`0.8.2` from `49e0b65` plus the corrections below. Everything ran through the **normal launcher**
(`Setup_and_Run-audiobook-creation-tool.bat`, started in its own console as a double-click does); the agent drove the
real window itself (SendInput clicks and typing, the native file dialogs) and checked every result from the output files
(`ffprobe`/`ffmpeg` decode, volume and silence detection, tags, chapters, artwork, SHA-256) and the app's logs. Inputs were
small synthetic files (two short TXTs, two ~840-word TXTs, three images incl. a 4000×3000 HEIC) and MP3s/M4Bs the app
itself produced; a one-hour six-chapter M4B fixture for the Converter's long-book routes. No personal audiobook content
was opened. Outputs went to an untracked evidence folder (ACT-Dev's own setting), never the owner's Downloads.

**Engine assets (owner-approved 2026-12-02).** ACT-Dev had the Kokoro and Chatterbox environments but no models and no
Qwen3/OmniVoice environments. The four local models were **copied** (not linked; Qwen3 refuses links) from the canonical
repository's store, the Qwen3 environment was built **offline** by the production installer from the existing Phase 3A uv
cache, and the OmniVoice environment was downloaded through the app's own Install & Continue (3.7 GB, consented). Docker
Desktop and WSL were stopped (owner-approved) for memory headroom. All of it is temporary and removed after acceptance.

| Feature | Result on Windows | Application defect |
|---|---|---|
| Normal launcher, startup | PASS: `.bat` → health checks → window "TTS Audiobook — ready."; the launcher console closed itself after the hand-off; the window runs `.venv\Scripts\python.exe` → the app's managed CPython 3.12.15. Two launches. | — |
| Launch after the console closed (APP-1's Windows counterpart) | PASS: Edge narration (FFmpeg children started long after the console was gone) succeeded; Windows' launch path is unchanged by `49e0b65` (the `stdin=DEVNULL` line is in the POSIX branch only). | — |
| Safe Quit | PASS: closing the window ended the app, its launcher process and every engine worker (no ACT-Dev Python left). | — |
| Targeted repair | PASS: `.venv\Lib\site-packages\mutagen\__init__.py` deleted; the next launch found it, reinstalled only `mutagen` offline (1 package, 82 ms), RECORD and imports verified, restored file byte-identical (SHA-256), app started. | — |
| TTS — Edge | PASS: 27.4 s and 10.3 s MP3s, clean decode, speech throughout (mean −20 dB), 160 kbps as the app announces for 24 kHz speech. | — |
| TTS — Kokoro | PASS: 25.5 s / 10.3 s; two 840-word files 276.6 s / 280.5 s; clean, speech throughout. | — |
| TTS — Chatterbox Turbo | PASS: 29.5 s (Female 1), clean, speech throughout. | — |
| TTS — Qwen3 CustomVoice | PASS on Retry: the first attempt's engine process crashed (0xC0000005) while system commit stood at 41.6 of 44.0 GB with another engine just retired; Retry Failed then produced 28.6 s (Aiden), clean, speech throughout. Not reproduced; treated as memory pressure on this machine, not proven. | — (see limitations) |
| TTS — Qwen3 cloned voice | PASS first time: 25.9 s (Female 1, Base model + the bundled reference), clean, speech throughout. | — |
| TTS — OmniVoice | **NOT VERIFIED (platform limitation).** Install & Continue downloaded and installed the 88 locked packages, then the start check failed: Smart App Control (enforce) blocked torch 2.8.0's unsigned `torch\lib\shm.dll` (WinError 4551; Code Integrity events 3077/3118). The app retried, then said so plainly; Skip → "The voice was not installed… nothing was created." Every other voice unaffected. Phase 8 (2026-11-29) installed and synthesised OmniVoice natively on this PC. | — |
| TTS Pause / Resume | PASS (Kokoro): Pause during file 1 let it finish and publish, file 2 not started ("Paused.", 1/2); Resume finished file 2. | — |
| TTS Cancel | PASS (Kokoro, mid-inference): "Cancelled.", **0/2 0%** (before B: "2/2 100%"), no internal id, worker gone, the empty run folder released (C). | — |
| TTS Retry Failed (outstanding) | PASS: an exclusive Windows lock was held on one source; that file failed with "[Errno 13] Permission denied: 'second-sample.txt'." (D) while the other published; lock released, Retry Failed re-ran only that file into the same run folder; output decodes with speech. | — |
| MP3 Tool — Combine | PASS: Book A 69.15 s (= 27.37+10.27+25.51+3×2 s), Book B 43.73 s (= 10.26+29.47+2×2 s); Shared Artist/Album Artist, per-Book Album and artwork (JPEG / PNG). | — |
| MP3 Tool — Write ID3 Tags | PASS: five tracks each +2.00 s; edited chapter title "Opening Revisited"; track numbers 1–3 / 1–2; tags and per-Book art. | — |
| M4B Maker | PASS: two AAC M4Bs 63.15 s / 39.73 s (= summed inputs), chapters exactly at the track boundaries, Title/Artist/Album/Series/Series-Part, per-Book cover. | — |
| M4B Converter — whole book | PASS: 63.15 s MP3, chapters carried at the same boundaries, tags, cover. | — |
| M4B Converter — split by chapter | PASS: 27.37 / 10.27 / 25.51 s, titled and numbered; one-hour book: six 599.95 s MP3s. The **continuous route** ("decoded once") was chosen for the clean one-hour fixture; seek-per-chapter where it gains nothing or a packet is irregular, as designed. | — |
| M4B Converter — Cancel | PASS after APP-2: cancelled at 1/6 17%; "Cancelled. Nothing was kept, so no output folder remains."; no file-manager window, no empty folder. | APP-2 (fixed) |
| M4B Metadata Editor | PASS: Year, Genre, chapter 2 renamed, HEIC artwork (embedded full size, item 6), existing tags/series kept; audio stream **bit-identical** (MD5). | — |
| Cover Image | PASS: JPEG, PNG, HEIC → 1024×1024 in their own formats; letterbox keeps the whole image (portrait: side bars; 16:9: 224 px bars; 4:3: 128 px bars); centre-crop fills the square. | — |
| Source preservation | PASS: all 15 inputs byte-identical after every run (SHA-256). | — |
| Shared UI | PASS: a 500×300 request clamps to the 936×639 minimum; at that width the Summary wraps (A); maximized layout reflows; Dark/Light switch in place; button roles (green Start, red Cancel/Clear, amber Retry when offered); progress and completion states accurate. | — |

### Large MP3 workload (owner's 13-book, 3,282-track shape; mandatory)

`files/tests/test_mp3_preparation.py -k owners_13_book_workload`: **4 passed, 0 skipped** (JUnit), both Write ID3 Tags and
Combine MP3s, plus Cancel during preparation for each. The tests drive the real panel through a real Tk event loop:
press returns < 0.5 s, heartbeat gap < 1 s, Cancel offered throughout, 3,282 tracks assigned to their own 13 Books with
the Shared, per-Book, artwork, Chapter Titles and +3 s values frozen exactly, one run reserved, no source modified,
nothing published on Cancel and the reserved empty run released. Placeholder fixtures only; the owner's library was not
accessed (not needed).

### Approved corrections (owner 2026-12-02) and the defect found during acceptance

- **A — Summary clipping.** The shared Summary pane (all six tools) wraps at word boundaries; Detailed keeps one line per
  entry (`shared/job_ui.py`).
- **B — Misleading cancellation progress.** The line under the bar shows the tool's own words for the current item
  ("Converting chapter.txt"), never an occurrence id, and is empty once a run has ended (`job_control` keeps the
  current item's label; `job_ui` renders it). TTS no longer counts a file Cancel stopped or skipped as progress (the
  Converter already did not).
- **C — Empty output folders.** `output_paths.SettledRunFolder` / `release_run_directory_if_empty`: only the tool's own
  `<Tool>-Outputs/<Tool>-N`, never a link, only while empty. Released at once when nothing can be retried; kept while
  Retry Failed can use it and released when a fresh run replaces it or the tool closes. TTS, Converter and Cover use the
  object; MP3 Tool, M4B Maker and Metadata Editor release in their existing "no Retry can reach this staging" step. Open
  Output Folder falls back to the tool folder. Retry semantics and reservation safety are unchanged.
- **D — Failed-file summary.** `job_control.concise_reason`: first meaningful line, no exception class, absolute paths
  reduced to the file name, at most 160 characters; TTS appends it to the failed file's Summary line. Detailed and the
  session log keep everything.
- **APP-2 (found natively, fixed before commit).** With C, a cancelled Converter run's folder was released while the
  Converter's own ending still named it ("Output so far") and asked Explorer to show it, logging FileNotFoundError. The
  ending now names and shows the folder only if it holds something.

### Targeted regression evidence (HOME-PC, Windows)

- Directly affected modules: 3,026 tests across 36 modules before the test updates (3,021 passed; 5 failures were
  pins of the old behaviour or the module-wide `join` AST guard, all corrected; 2 teardown errors were the
  production-state guard seeing the agent's own concurrent Qwen3 build — environment), then on the final code:
  1,099 / 1,204 / 872 passed, 0 failed (JUnit).
- New regression tests: `test_output_paths` (8), `test_job_control` (11), `test_job_ui` (2), `test_tts_jobs` (3),
  `test_mp3_plan` (2), `test_m4b_converter_jobs` (1); four pinned expectations updated to the approved behaviour.
- Mutation check: each correction (A wrap, B caption, B progress, C release, C keep-for-retry, D reason, APP-2) removed
  in turn makes its test fail; all 7 killed, controls pass.
- Coverage inventory: the ten changed files reviewed and restamped; `inventory.py check` 0 problems.
- Final combined run on the committed code (the 36 modules above, the launch tests and the repository, coverage,
  surface and dev-work contract tests): **3,450 passed, 0 failed**, 4 skipped (Windows symlink privilege, one empty
  parameter set; pre-existing environment skips).

### Windows limitations (not application defects)

- **OmniVoice under Smart App Control (enforce).** A fresh OmniVoice environment cannot start while SAC blocks torch
  2.8.0's unsigned `shm.dll`. The app reports it clearly and changes nothing else. A real product risk for SAC users; the
  only remedies are outside the app (SAC off, or the file gaining reputation). Not re-downloaded (another 3.7 GB).
- **Qwen3 first-attempt crash under memory pressure.** One 0xC0000005 at commit 41.6/44.0 GB; Retry succeeded; the
  cloned voice succeeded first time. HOME-PC idles near its commit limit (VS Code, browsers, the owner's own open ACT
  window).
- Observation (cosmetic, not fixed): a Cancel shows "Cancelling…" two or three times in the Summary before "Cancelled.".

### Distributable ZIP (Windows, HOME-PC, 2026-12-02)

- **Candidate.** `scripts/shared/release.py build` from the pushed commit `2aadeaa` (tree `3a2ae1a`):
  `dist/candidates/v0.8.2-2aadeaa07cab/` (ignored). `AudiobookTool-Windows-v0.8.2.zip` 198 members, 12,794,761 bytes,
  SHA-256 `bd9683db…3ce113`; `AudiobookTool-MacOS-v0.8.2.zip` 198 members, 12,795,581 bytes, SHA-256 `a0882ab3…cd6609d`
  (full values in its `manifest.json`). Not promoted.
- **Contents.** README, LICENSE, `config.toml`, `pyproject.toml`, `uv.lock`, the one platform launcher, the 18 bundled
  clone-reference WAVs and `scripts/` only. No agent instructions (`AGENTS.md`, `.claude`, `.codex`, `.ai`), no
  environments, models, settings, tests, dev-work, scratch or personal files. `testzip` clean; every member dated
  1980-02-01 from Unix. **Deterministic:** a second build from the same commit gave byte-identical archives.
- **Windows first run** (extracted to the short ignored `C:\ACT-Dev\dist\zx`, double-click route, owner-approved
  downloads): the `.bat` asked before downloading anything (uv 16 MB + its own Python 46 MB); the welcome window listed the
  base packages (53.5 MB) and Kokoro (≤ 677.9 MB, checked by default); Begin Setup → the Kokoro review (engine 333.2 MB,
  model 327.2 MB, spaCy 12.8 MB) → Install → "Installed and checked: Kokoro." → Continue → the main window, the setup
  console closed. Edge narration 27.4 s and Kokoro narration 25.5 s from the extracted copy: clean decode, speech
  throughout. Quit left no process; the daily relaunch through the `.bat` went straight to the window.
- **What this does not prove.** Not a clean machine (FFmpeg, GPU drivers and the uv/Python download origins already
  known here) and not a browser download (a locally built ZIP has no Mark of the Web, so the Smart App Control ZIP
  block the README describes was not exercised). The Mac ZIP first run remains owed (Phase 9C).
- **Note.** The extracted copy wrote its two narrations to the default `Downloads\Audiobook-Creation-Tool-Outputs`
  (the redirect written into its settings before a restart was replaced when the app saved its own settings on Quit);
  those two folders, which this test created, were removed again, and the owner's earlier folders there are untouched.

### Storage (this closeout)

- Created and removed: model copies (Kokoro, Chatterbox Turbo, Qwen3 CustomVoice and Base, OmniVoice; ~14.7 GB), the
  Qwen3 (5.2 GB) and OmniVoice (7.9 GB) environments, their install/probe records, ACT-Dev's temporary `settings.json`,
  the extracted ZIP copy (4.5 GB), two run folders in Downloads, one empty Chatterbox worker temp folder, the generated
  audio, fixtures and pytest scratch.
- Retained: the candidate archives (`dist/candidates/v0.8.2-2aadeaa07cab`, ~25 MB) and 5.6 MB of evidence in the
  untracked `files/run-temp/w82/` (screenshots, probe and JUnit results, logs, the small drivers). ACT-Dev's runtime is
  back to its pre-session layout. Docker Desktop and WSL were left stopped for the owner to restart.
- Downloaded: the OmniVoice environment (3.7 GB, removed) and the ZIP first run's uv, Python, base packages and Kokoro
  (~0.8 GB, removed with the copy).

## Merge and cleanup

When the Windows checks pass or their limits are written down here: the owner merges `0.8.2` into `master` (the root
`AGENTS.md` goes with it). Then, separately authorized: update the canonical HOME-PC repository
`C:\Users\ematthew\Desktop\Apps\Coding\Repository_Workspaces\MyProjects\Home-PC\Audiobook-Creation-Tool` to the merged
`master`, verify it launches, and do the storage cleanup under the existing preservation rules (Handoff, "After merge").

**Done 2026-12-02 (owner-authorized; Claude Code on HOME-PC).**
- `master` is now `e5433d0` (tree `b0f1ad1`, fast-forward, remote verified). Nothing is tagged or published.
- The canonical repository is on `master`. Its normal `.bat` migrated the v0.8.1 environment offline. From that root
  the app reached ready, narrated with Kokoro, showed the MP3 Tool and the corrections, quit cleanly, and launched again
  after the cleanup.
- Storage was consolidated, with about 170 GB recovered (Handoff, "HOME-PC consolidation").
- The candidate pair stays unpublished in the canonical repository's ignored `dist/candidates/v0.8.2-2aadeaa07cab/`.
- Remaining before publication: the macOS ZIP first run and the Mac UI check (Handoff, "HOME-MacOS remaining release
  acceptance").
