# Audiobook Creation Tool

A free desktop app for Windows and Apple Silicon Macs that turns PDF and TXT books into narrated MP3 audiobooks, and builds, converts, tags and finishes audiobook files and their cover images. Everything it installs stays inside its own folder.

This README describes **v0.9.0**. It ships inside the v0.9.0 ZIPs and was written before that version was published, when v0.8.2 (2026-12-02) was the latest published release. The [Releases page](https://github.com/elmatthe/audiobook-creation-tool/releases) shows which versions are published, with their downloads and release notes; a version that is not listed there has not been released.

**v0.9.0 needs a fresh installation.** Extract it into a new, empty folder; never over an earlier version. An earlier version's folder is left exactly as it is, for you to keep or delete ([Coming from an earlier version](#coming-from-an-earlier-version)).

## What it does

| Tool | What it does |
|---|---|
| **TTS Audiobook** | Reads **PDF and TXT only** and narrates them to MP3 with the voice you choose. TXT files must be UTF-8 (with or without a byte-order mark); PDFs must contain selectable text. |
| **M4B Converter** | Converts M4B audiobooks to one MP3 per book, or to one MP3 per chapter, with metadata options. |
| **MP3 Tool** | Writes tags to copies of MP3 tracks, combines tracks into one MP3 per book, and adds or trims time at the ends of tracks. |
| **M4B Maker** | Builds chaptered M4B audiobooks from MP3s, with cover art, metadata and series tags. |
| **Cover Image** | Makes square covers from JPG, PNG or HEIC images by padding or cropping, and corrects phone-photo orientation. |
| **M4B Metadata Editor** | Edits tags, artwork and chapter titles of existing M4B, M4A and MP4 files without re-encoding the audio. |

Finished files go to `Downloads/Audiobook-Creation-Tool-Outputs`, one numbered folder per run (for example `M4B-Maker-Outputs/M4B-Maker-1/`); change the location in **Preferences & Data**. Your original files are never changed, except by Cover Image's **Replace original files** option, which is off by default and asks every time. Each tool shows its progress in **Activity** (Summary or Detailed), and offers **Pause/Resume**, **Cancel** and **Retry Failed** where they apply. The **Light/Dark** switch applies to every tool and is remembered.

## Supported computers

| | Windows | macOS |
|---|---|---|
| Computer | 64-bit Windows. Tested on Windows 11 at 100% display scaling; Windows 10 and other scaling are not separately tested. | A Mac with Apple Silicon (M1 or later). Tested on macOS 27. Intel Macs are not supported. |
| Administrator rights | Not needed | Not needed |
| Internet | For the first setup, for downloading optional voices, and for the Edge voices | The same |
| Voices offered | 20 voices from three engines | The same 20 voices from three engines |

Linux is not supported. The app needs no Python, Git or other developer tool on the computer: it downloads and checks its own copies.

## Voices

Windows and a Mac offer the same 20 voices from three engines. The app starts on Steffan, an Edge voice, and never swaps the voice you choose for another. The app itself, with the online Edge voices, works without either of the optional local voice engines. Each local engine is a separate, optional installation in its own folder inside the app; you choose them at first run or later.

| Engine | Platforms | Voices | Runs on | Notes |
|---|---|---|---|---|
| **Edge TTS** | Windows, Mac | 5 | Microsoft's online service | Part of the app itself. Needs an internet connection while it narrates. |
| **Kokoro** | Windows, Mac | 9 | The processor (CPU) | Checked by default at first run. Natural English voices that work offline once installed. |
| **OmniVoice** | Windows with an NVIDIA graphics card; Mac | 6 | Windows: the NVIDIA graphics card only. Mac: the Mac's graphics (or its processor, if you choose that in `config.toml`) | Six cloned voices. **Non-commercial model weights** (below). Tested on one RTX 5070 and one M4 Pro Mac with 24 GB of memory; 16 GB or more is recommended on a Mac. |

The Qwen3 and Chatterbox Turbo voices of earlier versions are no longer part of the app (retired in v0.9.0).

Optional engines and their models are downloaded only when you choose them. Before anything is downloaded, a review screen lists what each choice will download and how much disk space it takes, shows any licence terms, and waits for **Install Selected Components**; **Skip** opens the app without them. Every downloaded file is checked against a fixed SHA-256 before it is used. The sizes are estimates, not limits:

| Choice | Windows: download / on disk | Mac: download / on disk |
|---|---|---|
| The app itself (always) | about 0.12 GB (its package tool, its own Python, its packages and the Edge voices' sentence data), plus FFmpeg (about 0.25 GB) unless a working FFmpeg is already installed / about 0.6 GB, plus up to about 0.7 GB for that FFmpeg | about 0.15 GB, including the app's own FFmpeg (0.06 GB) / about 0.6 GB |
| Kokoro | about 0.7 GB / 2.3 GB | about 0.5 GB / 1.3 GB |
| OmniVoice | about 6.9 GB / 11.6 GB | about 3.5 GB / 4.5 GB |

While it installs, an engine needs more free space for a time (on Windows about 1.5 GB more for Kokoro and 10 GB more for OmniVoice); the review screen shows the figures for your computer and setup checks the disk first.

To add a voice later, choose it in **TTS Audiobook** and press **Create**: if it is not installed, **Install & Continue** shows the same review screen and starts the narration once the voice is installed and checked. Skip or Cancel starts nothing.

### Model licences

The app's own code is GPL-3.0 (see [Credits and licence](#credits-and-licence)). The voice models are separate works under their own licences, downloaded by your installation from their publishers at a fixed revision; this download contains none of their weights.

- **OmniVoice:** the model weights are licensed **CC-BY-NC: non-commercial use only**. Installing OmniVoice does not give you the right to make commercial audiobooks or to sell or monetise audio made with these voices. The OmniVoice code is Apache-2.0. Its audio tokenizer has its own licence, the Boson Higgs Audio 2 Community License (based on the Meta Llama 3 Community License): the Llama 3 Acceptable Use Policy applies, its outputs may not be used to improve any other large language model, and a product or service with more than 100,000 annual active users needs an expanded licence from Boson AI. The model card also forbids unauthorised voice cloning, impersonation and fraud. The full terms are shown, with **View licence terms**, before anything is downloaded. This summary is not legal advice.
- **Kokoro** ([hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M/tree/f3ff3571791e39611d31c381e3a41a3af07b4987)): see the licence on the model's page at the revision the app installs.

Attribution required by the OmniVoice audio tokenizer's licence: "Built with Higgs Materials licensed from Boson AI USA, Inc., Copyright Boson AI USA, Inc., All Rights Reserved and Meta Llama 3 licensed under the Meta Llama 3 Community License, Copyright Meta Platforms, Inc., All Right Reserved".

## Download

There are two ways to get the app. Both run the same way.

1. **The release ZIP (recommended).** From the [Releases page](https://github.com/elmatthe/audiobook-creation-tool/releases), download `AudiobookTool-Windows-v0.9.0.zip` or `AudiobookTool-MacOS-v0.9.0.zip`. It holds only what the app needs.
2. **The GitHub source ZIP.** On the repository's main page, **Code › Download ZIP** (or the *Source code (zip)* link of a release). It holds the whole project, including the developers' files and tests, and extracts to a folder named like `audiobook-creation-tool-0.9.0`. Use the launcher at the top of that folder.

Download only from this repository. Keep the extracted folder's contents together, and extract each version into its own new, empty folder.

## Windows: unblock, extract and start

Windows marks a file downloaded from the internet ("Mark of the Web"). Remove the mark from the ZIP **before** you extract it, so the files you extract are not marked:

1. In File Explorer, right-click the downloaded ZIP and choose **Properties**.
2. On the **General** tab, under **Security** ("This file came from another computer and might be blocked to help protect this computer."), tick **Unblock**, then press **OK**. If there is no Security line, there is nothing to unblock.

   ![The General tab of a downloaded ZIP's Properties, with the Unblock box under Security](https://github.com/elmatthe/audiobook-creation-tool/raw/9c30a7766841e1dc22eddb045ac055f99f4b4161/files/UI-Tool-Screenshots/windows-unblock-zip-properties.png)

   The same, for that one file only, from PowerShell (change the name if yours differs):

   ```powershell
   Unblock-File -LiteralPath "$HOME\Downloads\AudiobookTool-Windows-v0.9.0.zip"
   ```

3. Right-click the ZIP, choose **Extract All…**, and extract it into a short, new folder you can write to, for example `C:\AudiobookTool` (see the path-length note below). If that folder already holds an earlier version, use another name, for example `C:\AudiobookTool9`.
4. Open the extracted folder and double-click `Setup_and_Run-audiobook-creation-tool.bat`. A window shows what setup is doing; the first run then opens the setup window (below).

If you extracted the ZIP without unblocking it first, Windows may ask before it runs the launcher. With **Smart App Control** on, Windows may instead refuse the launcher outright, with no prompt to continue. Continue at a prompt only for the launcher from the ZIP you downloaded here. To remove the mark, unblock the ZIP and extract it again, or unblock the launcher alone with `Unblock-File -LiteralPath ".\Setup_and_Run-audiobook-creation-tool.bat"`, run in PowerShell in the app folder. Removing the download mark does not override Smart App Control, which decides on its own whether a program may run. If PowerShell itself is not allowed to run scripts on your computer, setup carries on with Windows' own tools (curl, certutil and tar) instead.

The download mark is only one of Windows' protections, and the others are separate from it: **Microsoft Defender SmartScreen** may say "Windows protected your PC" about a program it does not recognise (**More info › Run anyway**, only for this launcher); **Smart App Control** (Windows 11) and an organisation's application-control policies decide on their own whether a program may run, and unblocking a file is not a way around them. The app never asks you to switch off Smart App Control, antivirus or any other protection, and you should not. If one of them blocks a voice engine's files, the app says so; the other voices keep working. OmniVoice is the engine most exposed to this: its PyTorch package contains a program file without a publisher's signature. Smart App Control refused that file once in testing (2026-12-02) and has allowed it since on the same computer; it decides for each file and computer, so it may refuse it on yours.

### Important: Windows Installation Path Length

**Extract the app into a short folder, for example `C:\AudiobookTool`.** This is the recommended way to install: it works without changing any Windows setting, as long as you are allowed to create a folder there.

Windows limits how long a file's full path may be, and the voice engines keep their files many folders deep inside the app's folder. If the app's folder already has a long path (for example several folders deep on the Desktop or in a synced cloud folder), some engines cannot be installed or loaded. How long the path of the app's folder may be (the folder that holds `Setup_and_Run-audiobook-creation-tool.bat`; `C:\AudiobookTool` is 16 characters; Windows counts a few characters, such as emoji, as two):

| Windows setting | The app with the Edge and Kokoro voices | With OmniVoice |
|---|---|---|
| Default Windows (long paths off) | 82 characters or fewer | 79 characters or fewer |
| "Enable Win32 long paths" switched on | 107 characters or fewer | 106 characters or fewer |

These are this app's own limits, enforced by its setup; they are not general Windows limits. They come from the measured depth of the deepest files in real installations, and tests check the rule at each limit; real installations have run only on one Windows 11 computer with long paths switched on. Setup checks the folder before it downloads the app's packages or any voice, and says what to do if the folder is too deep. (Only the app's package tool and its own Python, about 16 MB and 46 MB, may already have been fetched by then.)

**Optional: Windows long paths.** The Windows setting "Enable Win32 long paths" allows longer paths for programs that support them. It does not guarantee that every Python package or program library works at any length, which is why the limits above still apply. Where switching it on would be enough, the first-run setup window offers to do it for you: Windows asks for an administrator's approval first, and setup never changes the setting silently. This offer has not yet been tried for real on a computer where the setting is off (it was tested only with the Windows setting simulated); the short folder above avoids the question. To change the setting yourself:

- **Group Policy** (may need administrator permission; not available on Windows Home, and it may be locked on a computer managed by an organisation): open the Local Group Policy Editor (`gpedit.msc`) → Computer Configuration → Administrative Templates → System → Filesystem → **Enable Win32 long paths** → **Enabled**.
- **Registry (advanced, for information only):** under `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\FileSystem`, the value `LongPathsEnabled` (DWORD) set to `1`. Do it only if you are comfortable administering Windows.

Restart Windows after changing the setting, before relying on it.

**Do not move an app folder that is already set up.** The environments inside it belong to the exact folder they were made in: a copy that was moved, copied or renamed says so and does not use them, and they are not repaired. To use another location, extract a fresh copy there and run the launcher in it; never move or copy an existing `env` folder by hand.

## macOS: extract, open and start

1. **Download** `AudiobookTool-MacOS-v0.9.0.zip` and double-click it in Finder. Archive Utility extracts it to a folder named `AudiobookTool-MacOS-v0.9.0`.
2. **Move the extracted folder out of Downloads**, for example to your Desktop or home folder. Started straight from Downloads, macOS may run the launcher from a temporary read-only copy ("App Translocation"); the launcher then says so and asks you to move the folder.
3. **Open it the first time.** The app is not signed by an identified Apple developer, so macOS blocks the first double-click of `Setup_and_Run-audiobook-creation-tool.command`: "“Setup_and_Run-audiobook-creation-tool.command” Not Opened. Apple could not verify … is free of malware that may harm your Mac or compromise your privacy." Click **Done** (not Move to Trash). Open **System Settings › Privacy & Security** and scroll down to **Security**, where macOS says "“Setup_and_…ol.command” was blocked to protect your Mac" (it shortens the name). Within about an hour, click **Open Anyway** and confirm with your login password (or Touch ID, if it asks): the launcher then starts in Terminal. macOS remembers the choice for that file, so later double-clicks open it directly. (Since macOS 15, Control-click › Open no longer does this.)

   ![The Security section of Privacy & Security on macOS 27, with the blocked launcher and the Open Anyway button](https://github.com/elmatthe/audiobook-creation-tool/raw/d0b04d67ad87f3c839ad223aa4df8218e7c27da6/files/UI-Tool-Screenshots/macos-open-anyway.png)

   *Optional, for people comfortable with Terminal:* in Terminal, `cd` into the app folder (type `cd `, drag the folder onto the window, press Return), then run `xattr -d com.apple.quarantine Setup_and_Run-audiobook-creation-tool.command`. This removes the download mark from **that one file** only and skips Apple's malware check for it; use it only for a ZIP you downloaded from this repository. Do not remove the mark from whole folders, and do not switch Gatekeeper off.
4. **If macOS says the launcher "could not be executed because you do not have appropriate access privileges"** (or it opens as text), its permission to run was lost. Finder (Archive Utility) keeps it for both ZIPs; some other ways of extracting a ZIP drop it. In Terminal, in the app folder, run `chmod +x Setup_and_Run-audiobook-creation-tool.command` and double-click it again.

## First run

The first double-click asks before it downloads the app's package tool (uv) and its own Python 3.12, each checked against a fixed SHA-256 and kept inside the app folder. **Begin Setup** then installs the app's private Python environment and FFmpeg (the Edge voices work as soon as that is done) and shows the voice choices: Kokoro is checked and OmniVoice is not. The download sizes it shows are estimates. Nothing optional is downloaded until you review it and press **Install Selected Components**. Later double-clicks open the app directly.

Nothing is installed on the computer itself: no administrator rights, no change to any Python or FFmpeg already there, no change to PATH or file associations. Everything stays inside the app folder, apart from your finished audio (in your Downloads folder by default), the small temporary folders named under [Removing downloaded data and uninstalling](#removing-downloaded-data-and-uninstalling) and the long-paths setting if you let setup switch it on. The app's own Python, its packages and the voice engines are in the `env` folder (each engine in an environment of its own); the models, your settings and the logs are in `files/runtime-data`. The app changes only what this copy of it made: anything else it finds in those places is left alone, and it says so.

## Coming from an earlier version

v0.9.0 is a new installation, not an update:

1. Close the earlier version.
2. Extract v0.9.0 into a new, empty folder and start it there. Do not extract it over the earlier version's folder.
3. Set it up as on the first run. The voices you want are downloaded again; settings start from their defaults.

v0.9.0 does not use, move, change or delete anything of an earlier version: not its environments, voice engines, models, Python or settings. Your finished audio is not in the app folder, so it is kept. When the new version works, you can delete the old folder yourself; that also frees the space its voices took. The earlier **Remove Earlier-Version Files…** command is gone, because nothing is carried over any more.

## Repair and troubleshooting

- **Something does not start or a voice stopped working:** double-click the launcher again. Starting the app is also its repair: it checks the app's environment, FFmpeg and the installed engines, and repairs what is damaged. **Preferences & Data › Repair App Environment…** asks for the same repair at the next start.
- **What a repair downloads:** a repair asks before it goes online, reuses the package files kept inside the app folder, and changes nothing if you say No. The app's own packages (about 55 MB) and Kokoro's are kept; the question before a repair names a generous ceiling for the app's own packages (500 MB on Windows, 350 MB on a Mac). A start of the app repairs Kokoro only from the kept files, without the internet; if some are missing it says so, and **Install & Continue** offers to download them. The OmniVoice engine does not keep its packages after installing (to save several GB), so repairing or reinstalling it downloads them again (about 3.7 GB on Windows, 0.25 GB on a Mac), after showing you. Downloaded models are kept and are not downloaded again unless they are damaged.
- **Without the internet:** an installed app starts, and the Kokoro and OmniVoice voices narrate, without a connection. The Edge voices need one.
- **A voice engine says it cannot be installed here:** on Windows, usually the app's folder path is too long for that engine; see the path-length note above. OmniVoice also needs an NVIDIA graphics card on Windows, and either engine needs enough free disk space.
- **The app says its folder was moved, copied or renamed, or that its environment is not its own:** nothing was changed. Extract a fresh copy into a new, empty folder and start it there.
- **The M4B Converter says part of a book is missing, but the book plays to its end:** convert it again. The check reads the end of a book twice before it refuses it; a wrong refusal of a complete book has not been seen since that second reading was added, but it is not impossible. A book that really is cut short is refused each time.
- **Windows reports that Application Control or Smart App Control blocked a file:** reinstalling the same files does not change that decision. Use another voice, or ask the computer's administrator. Do not switch the protection off.
- **A Mac launcher says it is running from a temporary copy:** move the whole folder out of Downloads (macOS step 2).
- **Logs:** `files/runtime-data/logs` inside the app folder.

## Removing downloaded data and uninstalling

- **Preferences & Data › Clear Downloaded Data** reviews the models and other downloaded data, lets you choose what to remove, and removes it after the app closes. Nothing is deleted until you confirm.
- **Uninstall:** close the app and delete its whole folder. That removes everything the app installed. Your finished audio stays in its output folder until you delete it. If you let setup switch on Windows long paths, that Windows setting stays as it is. If the app's folder has a very long path, or (on Windows) a name with non-English letters, Kokoro may have left a small link named `act-espeak-ng-…` in the computer's temporary folder, which you can delete. The app also leaves one or two small empty folders there, `act-tts` (where a conversion keeps its work in progress) and, on a Mac, `ACT-permits-` followed by a number; they hold nothing once the app has closed normally, and you can delete them.

## Voice samples

Short samples of the 14 Edge and Kokoro voices, each reading the same sentence and named as in the app, are in the [voice previews](https://github.com/elmatthe/audiobook-creation-tool/blob/f7963c31813a344a92a9f67e6c3af3fc2603f64d/files/voice-previews/README.md) folder of this repository; that page is from an earlier version and also lists 14 voices the app no longer has. The six OmniVoice voices have no samples yet. The samples are not part of the download.

## More information

- [Releases](https://github.com/elmatthe/audiobook-creation-tool/releases): release notes and every published download.
- [Release notes and verification records of v0.7.3 to v0.8.1](https://github.com/elmatthe/audiobook-creation-tool/blob/9c30a7766841e1dc22eddb045ac055f99f4b4161/files/release-history/ACT-README-Release-History-v0.7.3-to-v0.8.1.md), moved here from earlier versions of this README.
- For developers: the project's [Briefing](https://github.com/elmatthe/audiobook-creation-tool/blob/master/md-instructions/Briefing.md) (the code layout, and how to update a package), [Changelog](https://github.com/elmatthe/audiobook-creation-tool/blob/master/md-instructions/Changelog.md) and [Decisions](https://github.com/elmatthe/audiobook-creation-tool/blob/master/md-instructions/Decisions.md).

## Credits and licence

[epub2tts-edge](https://github.com/aedocw/epub2tts-edge) by Christopher Aedo is the basis of the TTS engine. Licensed **GPL‑3.0**. Also uses Edge TTS, Kokoro and other open-source audio/image libraries.

GNU General Public License v3.0 (GPL‑3.0), inherited from the upstream project; derivative works must also be licensed under GPL‑3.0. The complete, unmodified licence text is the [LICENSE](LICENSE) file at the top of this download (it is also at the [GNU project](https://www.gnu.org/licenses/gpl-3.0.html)). The licences of the optional voice models and tokenizers are separate from this one and are not part of it; this download does not contain their weights.
