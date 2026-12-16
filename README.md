# Audiobook Creation Tool

A free desktop app for Windows and Apple Silicon Macs that turns PDF and TXT books into narrated MP3 audiobooks, and builds, converts, tags and finishes audiobook files and their cover images. Everything it installs stays inside its own folder.

This README describes **v0.8.2**, the current published release (2026-12-02). Its downloads and release notes are on the [v0.8.2 release page](https://github.com/elmatthe/audiobook-creation-tool/releases/tag/v0.8.2); earlier versions are on the [Releases page](https://github.com/elmatthe/audiobook-creation-tool/releases). The README inside the v0.8.2 ZIPs was frozen before publication and still calls the version unpublished; this one is current.

> **In development (branch `0.9.0`, not released).** The next version removes the Qwen3 voices (Aiden, Ryan and the six Qwen3 cloned voices) and the six Chatterbox Turbo voices, with their setup choices. On this branch (its first phase reviewed and accepted) Windows and a Mac both offer the same 20 voices from three engines (Edge 5, Kokoro 9, OmniVoice 6), and setup offers two optional choices, Kokoro and OmniVoice. v0.9.0 is installed in a new, empty folder: it no longer moves or reuses an earlier version's environments, voice engines or Python (an earlier copy's folder is left exactly as it is, to keep or delete yourself), and Preferences & Data no longer offers Remove Earlier-Version Files…. Installing or repairing may need the internet: the app asks first, reuses the package files it already keeps, and changes nothing if you say No; an installed app still starts without the internet, and its installed local voices never download anything while they narrate. The rest of this README still describes v0.8.2 and is brought up to date when v0.9.0 is released.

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
| Voices offered | 34 voices from five engines | 20 voices from three engines |

Linux is not supported. The app needs no Python, Git or other developer tool on the computer: it downloads and checks its own copies.

## Voices

The app itself, with the online Edge voices, works without any of the optional local voice engines. Each local engine is a separate, optional installation in its own folder inside the app; you choose them at first run or later.

| Engine | Platforms | Voices | Runs on | Notes |
|---|---|---|---|---|
| **Edge TTS** | Windows, Mac | 5 | Microsoft's online service | Part of the app itself. Needs an internet connection while it narrates. |
| **Kokoro** | Windows, Mac | 9 | The processor (CPU) | Checked by default at first run. Natural English voices that work offline once installed. |
| **Chatterbox Turbo** | Windows only | 6 | The processor (CPU) | Expressive voices cloned from six recordings that come with the app. |
| **Qwen3** | Windows only | 8 | An NVIDIA graphics card when there is one, otherwise the processor | Two preset voices (Aiden, Ryan) and six cloned voices; the two choices share one engine. Slower than real time: on the tested RTX 5070 narration took about 1.4 to 1.9 times as long as the audio, on the tested processor about 2.2 times. |
| **OmniVoice** | Windows with an NVIDIA graphics card; Mac | 6 | Windows: the NVIDIA graphics card only. Mac: the Mac's graphics (or its processor, if you choose that in `config.toml`) | Six cloned voices. **Non-commercial model weights** (below). Tested on one RTX 5070 and one M4 Pro Mac with 24 GB of memory; 16 GB or more is recommended on a Mac. |

Optional engines and their models are downloaded only when you choose them. Before anything is downloaded, a review screen lists what each choice will download and how much disk space it takes, shows any licence terms, and waits for **Install Selected Components**; **Skip** opens the app without them. Every downloaded file is checked against a fixed SHA-256 before it is used. Approximate sizes (the review screen shows the exact figures for your computer):

| Choice | Windows: download / on disk | Mac: download / on disk |
|---|---|---|
| The app itself (always) | about 0.2 GB of Python packages, plus FFmpeg (about 0.25 GB) unless a working FFmpeg is already installed | about 0.2 GB, plus the app's own FFmpeg (about 0.05 GB download / 0.13 GB on disk) |
| Kokoro | about 0.7 GB / 2.3 GB | about 0.5 GB / 1.3 GB |
| Chatterbox Turbo | about 3.4 GB / 5.1 GB | not offered |
| Qwen3 CustomVoice (Aiden, Ryan) | about 7.6 GB / 9.8 GB, including the shared Qwen3 engine (3.1 GB / 5.3 GB) | not offered |
| Qwen3 Cloned Voices | about 6.9 GB / 9.8 GB, including the shared Qwen3 engine | not offered |
| OmniVoice | about 6.9 GB / 11.6 GB | about 3.5 GB / 4.5 GB |

To add a voice later, choose it in **TTS Audiobook** and press **Create**: if it is not installed, **Install & Continue** shows the same review screen and starts the narration once the voice is installed and checked. Skip or Cancel starts nothing.

### Model licences

The app's own code is GPL-3.0 (see [Credits and licence](#credits-and-licence)). The voice models are separate works under their own licences, downloaded by your installation from their publishers at a fixed revision; this download contains none of their weights.

- **OmniVoice:** the model weights are licensed **CC-BY-NC: non-commercial use only**. Installing OmniVoice does not give you the right to make commercial audiobooks or to sell or monetise audio made with these voices. The OmniVoice code is Apache-2.0. Its audio tokenizer has its own licence, the Boson Higgs Audio 2 Community License (based on the Meta Llama 3 Community License): the Llama 3 Acceptable Use Policy applies, its outputs may not be used to improve any other large language model, and a product or service with more than 100,000 annual active users needs an expanded licence from Boson AI. The model card also forbids unauthorised voice cloning, impersonation and fraud. The full terms are shown, with **View licence terms**, before anything is downloaded. This summary is not legal advice.
- **Qwen3:** the Qwen3-TTS models are licensed Apache-2.0.
- **Kokoro** ([hexgrad/Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M/tree/f3ff3571791e39611d31c381e3a41a3af07b4987)) and **Chatterbox Turbo** ([ResembleAI/chatterbox-turbo](https://huggingface.co/ResembleAI/chatterbox-turbo/tree/749d1c1a46eb10492095d68fbcf55691ccf137cd)): see the licence on each model's page at the revision the app installs.

Attribution required by the OmniVoice audio tokenizer's licence: "Built with Higgs Materials licensed from Boson AI USA, Inc., Copyright Boson AI USA, Inc., All Rights Reserved and Meta Llama 3 licensed under the Meta Llama 3 Community License, Copyright Meta Platforms, Inc., All Right Reserved".

## Download

There are two ways to get the app. Both run the same way.

1. **The release ZIP (recommended).** From the [Releases page](https://github.com/elmatthe/audiobook-creation-tool/releases), download `AudiobookTool-Windows-v0.8.2.zip` or `AudiobookTool-MacOS-v0.8.2.zip`. It holds only what the app needs.
2. **The GitHub source ZIP.** On the repository's main page, **Code › Download ZIP** (or the *Source code (zip)* link of a release). It holds the whole project, including the developers' files and tests, and extracts to a folder named like `audiobook-creation-tool-0.8.2`. Use the launcher at the top of that folder.

Download only from this repository. Keep the extracted folder's contents together.

## Windows: unblock, extract and start

Windows marks a file downloaded from the internet ("Mark of the Web"). Remove the mark from the ZIP **before** you extract it, so the files you extract are not marked:

1. In File Explorer, right-click the downloaded ZIP and choose **Properties**.
2. On the **General** tab, under **Security** ("This file came from another computer and might be blocked to help protect this computer."), tick **Unblock**, then press **OK**. If there is no Security line, there is nothing to unblock.

   ![The General tab of a downloaded ZIP's Properties, with the Unblock box under Security](https://github.com/elmatthe/audiobook-creation-tool/raw/9c30a7766841e1dc22eddb045ac055f99f4b4161/files/UI-Tool-Screenshots/windows-unblock-zip-properties.png)

   The same, for that one file only, from PowerShell (change the name if yours differs):

   ```powershell
   Unblock-File -LiteralPath "$HOME\Downloads\AudiobookTool-Windows-v0.8.2.zip"
   ```

3. Right-click the ZIP, choose **Extract All…**, and extract it into a short folder you can write to, for example `C:\AudiobookTool` (see the path-length note below).
4. Open the extracted folder and double-click `Setup_and_Run-audiobook-creation-tool.bat`. A window shows what setup is doing; the first run then opens the setup window (below).

If you extracted the ZIP without unblocking it first, Windows may ask before it runs the launcher. With **Smart App Control** on, Windows may instead refuse the launcher outright, with no prompt to continue. Continue at a prompt only for the launcher from the ZIP you downloaded here. To remove the mark, unblock the ZIP and extract it again, or unblock the launcher alone with `Unblock-File -LiteralPath ".\Setup_and_Run-audiobook-creation-tool.bat"`, run in PowerShell in the app folder. Removing the download mark does not override Smart App Control, which decides on its own whether a program may run. If PowerShell itself is not allowed to run scripts on your computer, setup carries on with Windows' own tools (curl, certutil and tar) instead.

The download mark is only one of Windows' protections, and the others are separate from it: **Microsoft Defender SmartScreen** may say "Windows protected your PC" about a program it does not recognise (**More info › Run anyway**, only for this launcher); **Smart App Control** (Windows 11) and an organisation's application-control policies decide on their own whether a program may run, and unblocking a file is not a way around them. The app never asks you to switch off Smart App Control, antivirus or any other protection, and you should not. If one of them blocks a voice engine's files, the app says so; the other voices keep working.

### Important: Windows Installation Path Length

**Extract the app into a short folder, for example `C:\AudiobookTool`.** This is the recommended way to install: it works without changing any Windows setting, as long as you are allowed to create a folder there.

Windows limits how long a file's full path may be, and the voice engines keep their files many folders deep inside the app's folder. If the app's folder already has a long path (for example several folders deep on the Desktop or in a synced cloud folder), some engines cannot be installed or loaded. How long the path of the app's folder may be (the folder that holds `Setup_and_Run-audiobook-creation-tool.bat`; `C:\AudiobookTool` is 16 characters; Windows counts a few characters, such as emoji, as two):

| Windows setting | The app with the Edge, Kokoro and Qwen3 voices | With OmniVoice | With Chatterbox Turbo |
|---|---|---|---|
| Default Windows (long paths off) | 82 characters or fewer | 79 characters or fewer | 81 characters or fewer |
| "Enable Win32 long paths" switched on | 107 characters or fewer | 106 characters or fewer | 116 characters or fewer |

These are this app's own limits, enforced by its setup; they are not general Windows limits. They come from the measured depth of the deepest files in real installations, and tests check the rule at each limit; real installations have run only on one Windows 11 computer with long paths switched on. *Development note (v0.9.0, not yet released): the environments moved into the app's `env` folder. The first two columns were measured again on two real installations in the new layout (a fresh extracted copy and a rebuilt development copy, Windows 11, 2026-12-06): the deepest Kokoro file is 170 characters below the app's folder and its deepest program library 139; OmniVoice's are 173 and 140. With the margins these limits have always carried, that gives 82/116 for the app and 79/115 with OmniVoice (87/123 and 83/119 before the move). The long-path row was then corrected (2026-12-16): Windows loads a program library by its full path only up to 250 characters, not 259, whatever the long-path setting says (measured on that computer, and the same boundary setup's own check had already shown), so with long paths the limits are 107 and 106. The Chatterbox Turbo column describes v0.8.2, whose engine v0.9.0 removes.* Setup checks the folder before it downloads the app's packages or any voice, and says what to do if the folder is too deep. (Only the app's package tool and its own Python, about 16 MB and 46 MB, may already have been fetched by then.)

**Optional: Windows long paths.** The Windows setting "Enable Win32 long paths" allows longer paths for programs that support them. It does not guarantee that every Python package or program library works at any length, which is why the limits above still apply. Where switching it on would be enough, the first-run setup window offers to do it for you: Windows asks for an administrator's approval first, and setup never changes the setting silently. This offer has not yet been tried for real on a computer where the setting is off (it was tested only with the Windows setting simulated); the short folder above avoids the question. To change the setting yourself:

- **Group Policy** (may need administrator permission; not available on Windows Home, and it may be locked on a computer managed by an organisation): open the Local Group Policy Editor (`gpedit.msc`) → Computer Configuration → Administrative Templates → System → Filesystem → **Enable Win32 long paths** → **Enabled**.
- **Registry (advanced, for information only):** under `HKEY_LOCAL_MACHINE\SYSTEM\CurrentControlSet\Control\FileSystem`, the value `LongPathsEnabled` (DWORD) set to `1`. Do it only if you are comfortable administering Windows.

Restart Windows after changing the setting, before relying on it.

**Do not move an app folder that is already set up.** The environments inside it remember their full paths: the next launch has to repair them, and an engine whose packages are not kept on the computer (Qwen3, OmniVoice) downloads them again. To use another location, extract a fresh copy there and run the launcher in it; never move or copy an existing `.venv` folder by hand.

## macOS: extract, open and start

1. **Download** `AudiobookTool-MacOS-v0.8.2.zip` and double-click it in Finder. Archive Utility extracts it to a folder named `AudiobookTool-MacOS-v0.8.2`.
2. **Move the extracted folder out of Downloads**, for example to your Desktop or home folder. Started straight from Downloads, macOS may run the launcher from a temporary read-only copy ("App Translocation"); the launcher then says so and asks you to move the folder.
3. **Open it the first time.** The app is not signed by an identified Apple developer, so macOS blocks the first double-click of `Setup_and_Run-audiobook-creation-tool.command`: "“Setup_and_Run-audiobook-creation-tool.command” Not Opened. Apple could not verify … is free of malware that may harm your Mac or compromise your privacy." Click **Done** (not Move to Trash). Open **System Settings › Privacy & Security** and scroll down to **Security**, where macOS says "“Setup_and_…ol.command” was blocked to protect your Mac" (it shortens the name). Within about an hour, click **Open Anyway** and confirm with your login password (or Touch ID, if it asks): the launcher then starts in Terminal. macOS remembers the choice for that file, so later double-clicks open it directly. (Since macOS 15, Control-click › Open no longer does this.)

   ![The Security section of Privacy & Security on macOS 27, with the blocked launcher and the Open Anyway button](https://github.com/elmatthe/audiobook-creation-tool/raw/d0b04d67ad87f3c839ad223aa4df8218e7c27da6/files/UI-Tool-Screenshots/macos-open-anyway.png)

   *Optional, for people comfortable with Terminal:* in Terminal, `cd` into the app folder (type `cd `, drag the folder onto the window, press Return), then run `xattr -d com.apple.quarantine Setup_and_Run-audiobook-creation-tool.command`. This removes the download mark from **that one file** only and skips Apple's malware check for it; use it only for a ZIP you downloaded from this repository. Do not remove the mark from whole folders, and do not switch Gatekeeper off.
4. **If macOS says the launcher "could not be executed because you do not have appropriate access privileges"** (or it opens as text), its permission to run was lost. Finder (Archive Utility) keeps it for both ZIPs; some other ways of extracting a ZIP drop it. In Terminal, in the app folder, run `chmod +x Setup_and_Run-audiobook-creation-tool.command` and double-click it again.

## First run

The first double-click asks before it downloads the app's package tool (uv) and its own Python 3.12, each checked against a fixed SHA-256 and kept inside the app folder. **Begin Setup** then installs the app's private Python environment and FFmpeg (the Edge voices work as soon as that is done) and shows the voice choices: Kokoro is checked, every other engine is unchecked. The two Qwen3 choices share one engine, downloaded once. Nothing optional is downloaded until you review it and press **Install Selected Components**. Later double-clicks open the app directly.

Nothing is installed on the computer itself: no administrator rights, no change to any Python or FFmpeg already there, no change to PATH or file associations. Everything stays inside the app folder, apart from your finished audio (in your Downloads folder by default) and the long-paths setting if you let setup switch it on.

## Updating

**The simple way:** close the app, download and extract the new version into a new folder, and start it there. Your finished audio is not in the app folder, so it is kept. When the new version works, delete the old folder; this also removes the voices you installed in it, which the new copy downloads again when you choose them.

**Keeping installed voices and settings:** you can instead extract the new version over a copy of v0.8.1 or later that you have not changed yourself, replacing files with the same names. The next launch moves the earlier version's environments into the new layout and keeps your models, voices and settings; packages the new version needs that are not on the computer yet are downloaded only after you agree (a voice whose packages are missing offers **Install & Continue**). Afterwards, **Preferences & Data › Remove Earlier-Version Files…** lists what the earlier version left and nothing uses any more, with sizes, and removes it only if you say Yes.

## Repair and troubleshooting

- **Something does not start or a voice stopped working:** double-click the launcher again. Starting the app is also its repair: it checks the app's environment, FFmpeg and the installed engines, and repairs what is damaged. **Preferences & Data › Repair App Environment…** asks for the same repair at the next start.
- **Offline repair:** a repair uses the files kept inside the app folder. The app's own packages and those of Kokoro and Chatterbox Turbo are kept, so those repairs work offline. The Qwen3 and OmniVoice engines do not keep their packages after installing (to save several GB), so repairing or reinstalling one of them downloads its packages again. Downloaded models are kept and are not downloaded again unless they are damaged. If the kept package files are missing or damaged, the repair says so and asks before it downloads them again (the app's own packages: at most about 350 MB on a Mac, about 500 MB on Windows; a voice engine's through **Install & Continue**); if you say No, nothing else is changed. Anything that must be downloaded is shown first and needs your agreement.
- **A voice engine says it cannot be installed here:** the app's folder path is too long for that engine; see the path-length note above.
- **Windows reports that Application Control or Smart App Control blocked a file:** reinstalling the same files does not change that decision. Use another voice, or ask the computer's administrator. Do not switch the protection off.
- **A Mac launcher says it is running from a temporary copy:** move the whole folder out of Downloads (macOS step 2).
- **Logs:** `files/runtime-data/logs` inside the app folder.

## Removing downloaded data and uninstalling

- **Preferences & Data › Clear Downloaded Data** reviews the models and other downloaded data, lets you choose what to remove, and removes it after the app closes. Nothing is deleted until you confirm.
- **Preferences & Data › Remove Earlier-Version Files…** removes only what earlier versions left behind and nothing uses (old package stores, retired engine folders and similar), after a Yes. Models, voices, settings, books and your audio are never part of it.
- **Uninstall:** close the app and delete its whole folder. That removes everything the app installed. Your finished audio stays in its output folder until you delete it. If you let setup switch on Windows long paths, that Windows setting stays as it is. If the app's folder has a very long path, or (on Windows) a name with non-English letters, Kokoro may have left a small link named `act-espeak-ng-…` in the computer's temporary folder, which you can delete. The app also leaves one or two small empty folders there, `act-tts` (where a conversion keeps its work in progress) and, on a Mac, `ACT-permits-` followed by a number; they hold nothing once the app has closed normally, and you can delete them.

## Voice samples

Short samples of 28 voices, each reading the same sentence and named as in the app, are in the [voice previews](https://github.com/elmatthe/audiobook-creation-tool/blob/f7963c31813a344a92a9f67e6c3af3fc2603f64d/files/voice-previews/README.md) folder of this repository. The six OmniVoice voices have no samples yet. The samples are not part of the download.

## More information

- [Releases](https://github.com/elmatthe/audiobook-creation-tool/releases): release notes and every published download.
- [Release notes and verification records of v0.7.3 to v0.8.1](https://github.com/elmatthe/audiobook-creation-tool/blob/9c30a7766841e1dc22eddb045ac055f99f4b4161/files/release-history/ACT-README-Release-History-v0.7.3-to-v0.8.1.md), moved here from earlier versions of this README.
- For developers: the project's [Briefing](https://github.com/elmatthe/audiobook-creation-tool/blob/master/md-instructions/Briefing.md) (the code layout, and how to update a package), [Changelog](https://github.com/elmatthe/audiobook-creation-tool/blob/master/md-instructions/Changelog.md) and [Decisions](https://github.com/elmatthe/audiobook-creation-tool/blob/master/md-instructions/Decisions.md).

## Credits and licence

[epub2tts-edge](https://github.com/aedocw/epub2tts-edge) by Christopher Aedo is the basis of the TTS engine. Licensed **GPL‑3.0**. Also uses Edge TTS, Kokoro and other open-source audio/image libraries.

GNU General Public License v3.0 (GPL‑3.0), inherited from the upstream project; derivative works must also be licensed under GPL‑3.0. The complete, unmodified licence text is the [LICENSE](LICENSE) file at the top of this download (it is also at the [GNU project](https://www.gnu.org/licenses/gpl-3.0.html)). The licences of the optional voice models and tokenizers are separate from this one and are not part of it; this download does not contain their weights.
