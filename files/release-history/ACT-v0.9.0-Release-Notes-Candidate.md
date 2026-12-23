# Audiobook Creation Tool v0.9.0 — release notes (CANDIDATE; NOT PUBLISHED)

> Prepared by P09 and completed in P09-E (2026-12-23). v0.9.0 has not been released. There is no publication date, tag or download link here on purpose; they are added
> only if and when the owner authorizes publication. The published release is v0.8.2.

**A simpler app: one fresh installation, three voice engines, the same six tools.**

## Before you install
- v0.9.0 is a **new installation, not an update**. Extract it into a new, empty folder; never over an earlier version. An earlier
  version's folder is not used, moved, changed or deleted; keep it or delete it yourself. Finished audio is not in the app folder.
- The voices you want are downloaded again, and settings start from their defaults.

## What changed
- **Removed:** the Qwen3 voices (8) and the Chatterbox Turbo voices (6), migration from earlier versions, and Remove Earlier-Version Files….
- **Voices:** Windows and Mac now offer the same 20 voices: Edge 5, Kokoro 9, OmniVoice 6. Steffan stays the default.
- **Voice samples:** all 20 voices now have a short sample in the repository's [voice previews](../voice-previews/README.md), the six OmniVoice ones new. The samples are not part of the download. The README inside the
  download was written before them: it still says the OmniVoice voices have no samples, and its link opens an older page.
- **M4B Converter:** a damaged or cut-short audiobook is refused instead of being published as complete, and every finished file is
  measured against its source. This makes conversions somewhat slower (about 4 to 6% on the usual route, 11 to 19% on Windows' faster
  one-decode route); the owner accepted that cost for the protection.
- **MP3 Tool, M4B Maker, M4B Metadata Editor, Cancel and Quit:** the corrections listed in the Changelog.
- **Setup:** everything the app builds is under `env`; download sizes are shown as estimates; a repair asks before it goes online.
- **Mac:** in Dark mode, the "Install & Continue" and "OmniVoice licence terms" windows are readable while the app is set to Light, and the licence
  window's buttons and scrolling work when it is opened from "Install & Continue".
- Importing one file now says "Added 1 file."

## Known limitations
- **OmniVoice on Windows** needs an NVIDIA card. Its PyTorch package holds a file without a publisher's signature; Smart App Control refused it once
  in testing and has allowed it since on the same computer, a completely fresh installation of this version included (installed, repaired and narrated with Smart App Control on, nothing blocked).
  That is one computer; it may be refused on yours. The app says so and other voices are unaffected.
- **Kokoro on Windows** works when the app is started normally. Started by a program that runs with fewer rights than you have (a "low integrity" sandbox), the app cannot use Kokoro and says that it is in use. One of our automatic tests
  starts the app that way and fails for this reason; the owner accepted that for this release.
- **M4B Converter:** the check for a cut-short book reads the end twice. If both readings came back empty, a complete book would be refused; this has not
  been seen. Convert it again.
- **macOS M4B Converter** uses its seeking route only; the one-decode route is not qualified on macOS.
- **macOS:** after a crash or power loss, a run's temporary work folder may stay behind until it is cleaned later (work-area recovery limit).
- **macOS:** if the app's setup is stopped in the first moment of a repair, the next start can show the first-time setup again. Choose Begin Setup: the app puts its previous environment back and finishes the repair without a download.
  If you choose Cancel, a message may say that nothing is installed; that would be wrong.
- **Voice engines:** damage to some of Kokoro's or OmniVoice's files is noticed when a narration fails, not when the app starts. For Kokoro, start the app
  again and it repairs itself. For OmniVoice, press Start again and agree to the installation in the "Install & Continue" window; its packages are then downloaded again (about 3.7 GB on
  Windows, 0.25 GB on a Mac). The Summary may cut a long reason short; look in the Detailed page or the log for all of it.
- **Disk space on Windows:** the app keeps the package files of its own setup and of Kokoro for repairs without the internet. For Kokoro that is about 1.6 GB beside
  the "about 2.3 GB" that the README names. Setup checks that there is enough space, this included.
- **Repairing the app itself:** close the app before you agree to a repair; the repair does not check whether the app is still open. The question names a download of "about 500 MB at most" (350 MB on a Mac). That figure is too high and is not a
  limit: the packages are about 54 MB (51 MB on a Mac), and files already kept are used again.
- **OmniVoice:** stopping it in the middle of a narration can each time leave a small folder (about 8 KB, no book text or audio) inside the app's folder. They go when you delete the app's folder.
- Edge voices need the internet. The Mac app is not notarized by Apple. Intel Macs and Linux are not supported.
- Tested on one Windows 11 PC and one Apple Silicon Mac, not on other hardware.

## How it was tested
- Both downloads were installed from the ZIP files into empty folders and used as a person would: all six tools, narration with each engine, repairs after deliberate damage, and work without the internet.
  On the Mac, live Edge was tried with an earlier candidate only; with this one, Edge played recorded speech there.
- The owner approved the narration samples and the pictures of the app from both systems (2026-12-23). The six new OmniVoice samples in the repository are not part of that approval.
- **Not tested:** a ZIP downloaded with a browser (SmartScreen, Gatekeeper); a Windows account without administrator rights; other graphics cards, PCs, Macs or system versions; a computer whose network is really off (the app's connections were blocked instead); a restart or power loss
  during a repair.
- **Left for a later version, with the owner's agreement:** engine damage noticed only by a failed narration, reasons cut short in the Summary, the first-time setup after an interrupted repair on a Mac, the README's figure for Kokoro's disk space, the
  repair that does not check for an open app, OmniVoice's small leftover folder, and the repair question's download figure.

## Licensing
GPL-3.0. OmniVoice's model weights are **CC-BY-NC: non-commercial use only**; its audio tokenizer has the Boson Higgs Audio 2 Community License.

## Archives
Built from `ec2df9af2f3859a1c9e5d3dec45639d28efd1441`, promoted unchanged and attached to the owner's draft release on 2026-12-23; not published by this.

| File | Bytes | SHA-256 |
|---|---|---|
| `AudiobookTool-Windows-v0.9.0.zip` | 5,004,593 | `2068c8de8263010a18df7805a19482e1c7b26d349d78b47902037b0acff282bc` |
| `AudiobookTool-MacOS-v0.9.0.zip` | 5,005,112 | `e5cc1d6e939c1ff3e600e7fabcbc8bb8d478aacceb1d707f2282ac132c3f22f7` |
