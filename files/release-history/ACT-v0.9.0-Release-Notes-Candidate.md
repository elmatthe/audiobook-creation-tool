# Audiobook Creation Tool v0.9.0 — release notes (CANDIDATE; NOT PUBLISHED)

> Draft prepared by P09. v0.9.0 has not been released. There is no publication date, tag or download link here on purpose; they are added
> only if and when the owner authorizes publication (P09-E). The published release is v0.8.2.

**A simpler app: one fresh installation, three voice engines, the same six tools.**

## Before you install
- v0.9.0 is a **new installation, not an update**. Extract it into a new, empty folder; never over an earlier version. An earlier
  version's folder is not used, moved, changed or deleted; keep it or delete it yourself. Finished audio is not in the app folder.
- The voices you want are downloaded again, and settings start from their defaults.

## What changed
- **Removed:** the Qwen3 voices (8) and the Chatterbox Turbo voices (6), migration from earlier versions, and Remove Earlier-Version Files….
- **Voices:** Windows and Mac now offer the same 20 voices: Edge 5, Kokoro 9, OmniVoice 6. Steffan stays the default.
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
  in testing and has allowed it since on the same computer, so it may be refused on yours. The app says so and other voices are unaffected.
- **M4B Converter:** the check for a cut-short book reads the end twice. If both readings came back empty, a complete book would be refused; this has not
  been seen. Convert it again.
- **macOS M4B Converter** uses its seeking route only; the one-decode route is not qualified on macOS.
- **macOS:** after a crash or power loss, a run's temporary work folder may stay behind until it is cleaned later (work-area recovery limit).
- **Voice engines:** damage to some of Kokoro's or OmniVoice's files is noticed when a narration fails, not when the app starts. For Kokoro, start the app
  again and it repairs itself. For OmniVoice, press Start again and choose Install & Continue; its packages are then downloaded again (about 3.7 GB on
  Windows, 0.25 GB on a Mac). The Summary may cut a long reason short; the Detailed page has all of it.
- **Disk space on Windows:** the app keeps the package files of its own setup and of Kokoro for repairs without the internet. For Kokoro that is about 1.6 GB beside
  the "about 2.3 GB" that the README names. Setup checks that there is enough space, this included.
- Edge voices need the internet. The Mac app is not notarized by Apple. Intel Macs and Linux are not supported.
- Tested on one Windows 11 PC and one Apple Silicon Mac, not on other hardware.

## Licensing
GPL-3.0. OmniVoice's model weights are **CC-BY-NC: non-commercial use only**; its audio tokenizer has the Boson Higgs Audio 2 Community License.

## Candidate archives (unpromoted)
See the plan, section 16.87, for the source commit, sizes and SHA-256 values.
