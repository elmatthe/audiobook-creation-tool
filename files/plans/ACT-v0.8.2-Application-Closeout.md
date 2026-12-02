# ACT v0.8.2 — Application-focused release closeout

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

### Minor observations (not fixed; owner may decide)

1. At the minimum window width the Activity **Summary** lines are cut at the right edge (no wrap, no horizontal scroll).
   The full text is in Detailed and shows at wider windows.
2. A cancelled TTS run shows "2/2 100%" and an internal id ("occ-000004") under the bar.
3. A failed or cancelled TTS run leaves its empty numbered folder (e.g. `TTS-Audiobook-2`).
4. A failed file's Summary line gives no reason; the reason is only in Detailed and the session log.
5. M4B Maker does not prefill Artist/Album from the MP3 tags and names chapters by file name; the MP3 Tool uses the tags.
6. The Metadata Editor embeds a HEIC cover at full size (a 4000×3000 PNG), not downscaled.

## Verification-infrastructure limitations (not application defects)

- **macOS admission console reader** (`files/dev-work/verification-gate/helpers/admission.py` `_console_answer`) imports
  Windows-only `msvcrt`, so an admitted macOS full run cannot be authorized. Not corrected (Revision 52 withdrawn).
- Heavyweight tests (`routine_effects`) refuse to run outside an admitted gate run; the first-run force-quit test
  (9A-03) and the opt-in Kokoro/OmniVoice real modules are therefore unexecuted by the gate. Their application behaviour
  is covered above by real use where it matters (Pause, Cancel, Quit).
- The macOS M4B continuous route's 17 build proofs stay deferred to v0.9.0 (owner, Revision 49). Production is unchanged.

## Remaining owner checks (product decisions only)

- Optional: listen to the Edge and Kokoro samples in `~/Downloads/Audiobook-Creation-Tool-Outputs/TTS-Audiobook-Outputs/`.
- Decide whether any minor observation above should be fixed in v0.8.2 or later.
- Approve the final-candidate ZIP first run on the Mac (new copy plus downloads) in Phase 9C.

## HOME-PC handoff (Windows; Claude Code on HOME-PC; the agent runs everything)

Work in the canonical HOME-PC repository after `git pull` of `0.8.2` (or `C:\ACT-Dev` until the merge). Point the
local `.claude/CLAUDE.md` at the committed `AGENTS.md` first.

1. **Launcher.** Start the app with the `.bat` (double-click route) and confirm it reaches "ready". Close the console
   window if it stays, then run an **Edge** narration (APP-1's Windows counterpart: confirm a child started after the
   console is gone still works; Windows' launch path was not changed).
2. **Engines.** Small TXT through Edge, Kokoro, Chatterbox Turbo, Qwen3 (CustomVoice and a cloned voice) and OmniVoice,
   each installed already; check each MP3 decodes and has speech. Pause, Resume and Cancel once on a local engine.
3. **Tools.** The six tools with the same small inputs as here (MP3 Tool combine + ID3, M4B Maker, M4B Converter split,
   Metadata Editor, Cover Image letterbox/crop); verify outputs by probing, and source hashes unchanged.
4. **The owner's 3,282-track, 13-book MP3 workload.** Run
   `files/tests/test_mp3_preparation.py -k "owners_13_book_workload"` (both parametrizations and the Cancel case). Then,
   if the owner's library is on the PC, load it in the MP3 Tool and confirm the window stays responsive while
   preparation runs and that Cancel is offered throughout; do not write outputs unless the owner asks.
5. **Distributable ZIP.** Build the candidate pair with `scripts/shared/release.py` from the final commit, extract the
   Windows ZIP to a short path, run the launcher (consented downloads), Begin Setup with Kokoro, one Edge and one Kokoro
   narration, then remove the extracted copy.
6. Record results in this file's matrix as a Windows column; fix genuine application defects with directly relevant tests.

## Merge and cleanup

When the Windows checks pass or their limits are written down here: the owner merges `0.8.2` into `master` (the root
`AGENTS.md` goes with it). Then, separately authorized: update the canonical HOME-PC repository
`C:\Users\ematthew\Desktop\Apps\Coding\Repository_Workspaces\MyProjects\Home-PC\Audiobook-Creation-Tool` to the merged
`master`, verify it launches, and do the storage cleanup under the existing preservation rules (Handoff, "After merge").
