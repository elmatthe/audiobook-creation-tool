# Audiobook Creation Tool — README release notes and verification records, v0.7.3 to v0.8.1

Moved verbatim from the repository README in v0.8.2 Phase 7 (from commit 5859c8609bc9aecad684ed9d2e3e317f0eddf786), when the README became a user guide. These sections describe those releases as they were published; they are kept here as history and are not updated. Links inside them that point within the old README (`#...`) no longer resolve; the README of any earlier commit still holds them in place.

## What's new in v0.8.1

v0.8.1 is one shared version for Windows and macOS (it follows the published Windows v0.8.0; the macOS-only revision prepared after it was never published). Which voices each platform offers is unchanged: **34 registered voices on Windows**, and **20 on a Mac** (Edge 5, Kokoro 9, OmniVoice 6; Chatterbox and Qwen3 stay Windows only).

- **File dialogs remember where you were.** Add Files, Add Folder, the M4B Maker's custom-destination Browse and the Preferences output-location Browse each reopen in the folder you last used, per tool and per action. The remembered folder changes only when a selection is accepted; an unreachable folder opens your home folder and is kept for when it returns. **Reset Preferences** clears every remembered folder (no file or folder is deleted). Add Files and Add Folder refuse while an import is already running.
- **Outlined buttons by meaning.** Buttons show one of four colours in their text and outline only, in Light and Dark: red for Cancel, Clear, Remove and Reset; green for Start, Build, Save and Install; yellow for Pause, Resume and Retry Failed; blue for the Book controls, repair and review. Other buttons stay as they were. A coloured button never floods with its colour.
- **The same look on macOS.** The outlined buttons are drawn on a Mac's native (Aqua) buttons too, in Light and Dark, with a visible disabled state and focus halo; Reset Preferences repaints them with the stored appearance.
- **OmniVoice and empty paragraphs.** A paragraph with nothing to say (only "...", or a lone unreadable character) no longer fails the chapter: it becomes a 0.2-second pause, and everything else sounds as before. A failure now says where it happened (chunk and worker batch), and its technical details (never the narrated text) are kept beside the engine's last-failure file.
- **Fixes from the independent review.** Three findings from the independent Codex review were fixed and re-reviewed: a cancelled second import dialog could discard the running import's remembered folder; Reset Preferences left the Aqua outlined buttons with the previous theme's images; and the test suite's write guard was too permissive about bundled-Python bytecode (tests only).
- **Voice samples are unchanged:** the published gallery still has **28 previews**. The six OmniVoice rows listed there as "To Be Added" are placeholders; they are not previews and are not an authorisation to publish any.

The final independent Codex review of v0.8.1 concluded **PASS WITH LIMITATIONS**; the limitations are listed below, and the full record is [`files/release-history/ACT-v0.8.1-Windows-MacOS-Release-Acceptance.md`](https://github.com/elmatthe/audiobook-creation-tool/blob/master/files/release-history/ACT-v0.8.1-Windows-MacOS-Release-Acceptance.md). See the [Changelog](https://github.com/elmatthe/audiobook-creation-tool/blob/master/md-instructions/Changelog.md) for the complete list.

## What's new in v0.8.0: OmniVoice

v0.8.0 adds a fifth optional voice engine. The app now has **34 registered voices across five engines**: Edge TTS 5, Kokoro 9, Chatterbox 6, Qwen3 8 and OmniVoice 6. The owner listened to and approved all 12 OmniVoice listening tracks (two for each of the six voices).

- **Six OmniVoice cloned voices:** OmniVoice - Female 1, Female 2, Male 1, Male 2, Male 3 and Male 4, each cloned from its own bundled recording (at most 10 seconds; Male 1's is 10.2 seconds) and the owner's transcript of it. They follow the other voices in TTS Audiobook. They have no preview samples yet.
- **A fifth first-run choice, unchecked:** *OmniVoice — Six Cloned Voices* (about 6.9 GB to download and about 11.6 GB on disk, in its own environment, `.venv/engines/omnivoice`, held inside the app's one `.venv` folder beside the Qwen3 engine; each of the three keeps its own Python packages). It can also be added later with **Install & Continue**. Nothing is downloaded until you press **Install Selected Components**, and the review screen shows the licence terms first (**View licence terms** opens each licence text).
- **Hardware (Windows):** an NVIDIA graphics card (GPU) only; on Windows it does not run on the processor alone. It was tested on one computer (an RTX 5070), where narration used about 2 to 2.5 GB of graphics memory (up to about 4.6 GB the first time each voice is used) and ran several times faster than real time. Other cards are not promised.
- **Hardware (macOS revision):** a Mac with Apple Silicon, on its GPU by default (processor optional). Tested on one MacBook Pro (M4 Pro, 24 GB), where a 43-minute narration ran at about real time and used up to about 11 GB of memory.
- **Non-commercial:** the OmniVoice model weights are licensed CC-BY-NC, **non-commercial use only**. Installing OmniVoice does not give you the right to make commercial audiobooks or to sell or monetise audio made with these voices. The program code is Apache-2.0. The audio tokenizer it needs has its own licence, the Boson Higgs Audio 2 Community License, based on the Meta Llama 3 Community License: the Llama 3 Acceptable Use Policy applies, its outputs may not be used to improve any other large language model, and a product or service with more than 100,000 annual active users in the preceding calendar year needs an expanded licence from Boson AI. The model card also forbids unauthorised voice cloning, impersonation and fraud. This app never ships the weights or the tokenizer: your own installation downloads them, with their licence files, from one pinned revision. This summary is not legal advice.
- **Speech preparation:** OmniVoice uses the app's existing speech preparation (`tts.speech_prep`, default `v1`), with every number, date, time, currency, unit, title, Roman-numeral and symbol rule expanded, as heard in the listening tracks the owner approved; `off` still reads the text as written.
- **Nothing changes for the other engines:** Edge, Kokoro, Chatterbox and Qwen3 keep working without OmniVoice and need no new download. Each cloned engine now has its own six bundled recordings (`files/Cloned-Voice-Uploads/Chatterbox`, `Qwen3` and `OmniVoice`); Qwen3 keeps its original recordings unchanged.
- **Also in v0.8.0:** one `.venv` folder holds the app's environment and both optional engines; the app's path limit with Windows long paths on is corrected to 123 characters (was 131); setup can offer to switch on Windows long paths with your approval; a damaged engine is recognised and offered a repair. See the [Changelog](https://github.com/elmatthe/audiobook-creation-tool/blob/master/md-instructions/Changelog.md) for the full list.

Attribution required by the audio tokenizer's licence (section 1.b.i, quoted as the pinned licence words it): "Built with Higgs Materials licensed from Boson AI USA, Inc., Copyright Boson AI USA, Inc., All Rights Reserved and Meta Llama 3 licensed under the Meta Llama 3 Community License, Copyright Meta Platforms, Inc., All Right Reserved".

## Release verification and what is not yet qualified

### v0.8.1

v0.8.1's one full automated verification run (Windows) **failed**: its 56 of 56 native acceptance journeys passed, but 30 tests failed and one errored, all of them out-of-date test and gate expectations or Windows-versus-macOS test differences rather than application faults. Two bounded remediation commits corrected them; a later focused re-run of the original 30 reported 18 passes, 12 Windows skips and no failures, and the original teardown trigger was not reproduced. The independent review then raised three findings, all fixed and independently re-reviewed (verdict **PASS WITH LIMITATIONS**). **No passing final canonical full run exists.** The owner declined a second full run and accepted the combined evidence for this release. Skips are not passes. The details are in [`files/release-history/ACT-v0.8.1-Windows-MacOS-Release-Acceptance.md`](https://github.com/elmatthe/audiobook-creation-tool/blob/master/files/release-history/ACT-v0.8.1-Windows-MacOS-Release-Acceptance.md).

Not yet qualified for v0.8.1:

- On a Mac: the native Preferences Reset confirmation, remembered folders in the Finder's file dialogs, and Full Keyboard Access (Tab) traversal of the outlined buttons.
- On Windows: the remaining manual folder-dialog checks and the conditional first-run (setup) visuals.
- Windows rejection of a real symbolic link, on an account that holds the privilege to create one (this account could not; that test skips).
- A first installation of this exact release on a fresh Mac or a fresh Windows computer; a fresh Mac has not been qualified by any separate evidence. Everything listed for v0.8.0 below that was not re-tested still applies.

### v0.8.0

v0.8.0's one full automated verification run **failed** on five out-of-date checks in the test and verification tools (no fault in the app was found). Those five were corrected and their focused checks passed. The owner accepted the combined evidence (the passing parts of that full run, the corrected focused checks, an independent code review whose three findings were fixed, real installations in disposable copies on HOME-PC and the owner's approval of the 12 OmniVoice listening tracks) for this Windows release, and decided not to repeat the full run. The details are in [`files/release-history/ACT-v0.8.0-Windows-Release-Acceptance.md`](https://github.com/elmatthe/audiobook-creation-tool/blob/master/files/release-history/ACT-v0.8.0-Windows-Release-Acceptance.md).

Not yet qualified for v0.8.0:

- Setup's offer to switch on Windows long paths, for real, on a computer where the setting is off (approving or declining Windows' administrator prompt, the "restart Windows" step), and an installation on a computer with long paths off or in a folder exactly at a limit.
- A standard (non-administrator) Windows account, or a computer managed by an organisation that blocks the change.
- Windows 10, other computers and display scaling other than 100%.
- OmniVoice on any graphics card other than the one RTX 5070 it was tested on.
- A complete first-time installation of all five voice choices from this exact release (it was run on earlier v0.8.0 code; the later steps were rerun on the final code in disposable copies).

### macOS (revision prepared as v0.8.0 Revision 1, never published; carried into v0.8.1): what was checked and what is not yet qualified

The macOS revision was developed and tested natively on the one Mac named above: automated tests and the app's own automated checks of all six tools on the real window, long narrations with Kokoro (a whole 6.3-hour book), Edge (37 minutes) and OmniVoice (43 minutes), and Cancel, Pause and closing the app during work. Not yet qualified for the macOS revision:

- A first installation on a Mac that has never had Homebrew, Apple's developer tools or another Python installed (the release archive's own clean-Mac installation check), and Macs other than the one tested, including Macs with 8 or 16 GB of memory.
- The real Force Quit window (Activity Monitor or Option-Command-Escape) during work; it was checked with equivalent signals, not by hand.
- Very long single text files with the local voices on Macs with less memory: Kokoro and OmniVoice assemble a file's whole narration in memory, and the 6.3-hour book above used up to about 7.3 GB with Kokoro. Splitting a very long book into several text files keeps each narration smaller.
- Some rare failures of macOS itself while a job is being stopped (for example the system refusing to end a process); the app then reports the run as failed instead of cancelled.

## Earlier: v0.7.3

- Fixed M4B Converter failures caused by conflicting QuickTime and Nero chapter metadata.
- When normal chapter validation fails, ACT can recover a separately stored Nero chapter table only when its provenance and timeline are demonstrably valid.
- Recovery preserves chapter ordering, titles and complete audio coverage.
- Ordinary correctly structured M4B files retain their existing behavior.
- Invalid or ambiguous metadata still fails safely.

That focused hotfix retained the v0.7.2 Windows improvements and installation workflow, which v0.8.0 keeps.
