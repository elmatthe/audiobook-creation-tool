# Launcher, shared workflows, setup and repair

Part of the ACT feature map (`README.md`). Written in v0.7.2 Phase 4 from the source, the live widget trees of a running instance, the registered journeys and the existing tests. Each feature is named by its stable id; how it is verified (exact tests, journeys, qualification, owner checks and planned gaps) lives only in `files/dev-work/verification-gate/coverage.json`. A "known gap" below names an open issue in that file's ledger. Nothing here claims a feature passed: a run's `coverage-report.md` says what it satisfied.

**Environment places (v0.9.0 P03-C, 2026-12-06).** Where this map says `.venv`, `.venv-engines/<engine>`, `.venv.replaced` or `.venv.discarded` for the current version, read `env/.venv`, `env/.venv-engines/<engine>`, `env/.venv.replaced` and `env/.venv.discarded`: the generated environments and the base repair's transaction folders moved into `env/` beside the dependency projects (`scripts/shared/env_paths.py`). The same names at the top of the app's folder are earlier versions' and are never used, recovered or cleaned. Nothing else in these features changed.

## Launcher and shared UI

The launcher (`scripts/launcher.py`) is the one window of the Audiobook Creation Tool: a TOOLS rail on the left, the selected tool's panel on the right, and a status bar with Light/Dark, Preferences & Data… and Open log folder. Each of the six tools is built into its own container the first time it is chosen and is only hidden afterwards, so its state survives switching. Underneath, every tool uses the same shared pieces in `scripts/shared/`: one importer (`importing.py`, `import_coordination.py`), one run model (`job_control.py`, `cancellation.py`), one set of Tk adapters for lists, run buttons, progress and the Summary/Details log (`job_ui.py`), one multi-Book workspace for MP3 Tool, M4B Maker and the Metadata Editor (`book_workspace.py`, `book_workspace_ui.py`), one output-folder service (`output_paths.py`), the settings and configuration layers (`settings.py`, `config.py`), the appearance and shell theme (`appearance.py`, `ui_theme.py`), the Preferences & Data dialogs (`preferences_ui.py`), and helpers for tags, numbering, FFmpeg, child processes, image formats and logging.

### Open each tool from the sidebar
`ACT.LAUNCHER.OPEN-TOOLS`

- Purpose: reach any of the six tools — TTS Audiobook, M4B Converter, MP3 Tool, M4B Maker, Cover Image, M4B Metadata — in that order.
- How: click a name in the TOOLS rail. On Windows these are real buttons, so Tab, Enter and Space work too.
- States: one tool is current. Windows marks it "selected" and keeps it enabled (it stays in the Tab order); the classic Linux shell disables it; macOS highlights a list row. M4B Metadata appears only when its module is present.
- Result: the panel, the header title and description, and the status line "‹Tool› — ready."
- Failure: a tool that cannot load shows an error panel instead (see below); the others still work.
- Persistence: the choice is saved as `last_tool`.

### Switch tools while idle or while a job runs
`ACT.LAUNCHER.SWITCH-DURING-WORK`

- Switching only hides the current panel. Typed values, imported lists and a running job survive, and a run keeps going while you look at another tool and finishes with complete output.
- Switching never creates an output folder.
- Switching does not pause or cancel anything; Pause and Cancel stay with the tool that owns the run.

### Remember the last tool across launches
`ACT.LAUNCHER.SETTINGS`

- The selected tool is written to `settings.json` on every selection and again on close; the next launch reopens it.
- An unknown or unavailable saved tool quietly falls back to TTS Audiobook.
- Remembered: the last tool and the Light/Dark choice. Deliberately not remembered: window size and position, and anything typed into a panel.

### Window opens at 1024x720 and stays usable down to 920x600
`ACT.LAUNCHER.WINDOW-SIZE`

- Windows: opens at 1024x720 every launch; minimum 920x600. macOS: 1120x800 for both since v0.8.x P1B (native controls are larger; measured on Aqua Tk 9, provisional until the owner's geometry check; the v0.6.4 ruling was 1024x800).
- Every tool's core controls are meant to fit from 920x600 to maximized, Light and Dark, without core scrolling.
- The process is not DPI-aware, so at 125%/150% Windows scales the same 96-DPI layout.
- Persistence: none, on purpose.
- A window resized by the window manager and closed reopens at 1024x720, and no size or position is saved (ACT72-056, v0.7.2 Phase 6). Display scaling above 100% and the screenshot baselines are owner checks.

### A tool that fails to load shows an error panel
`ACT.LAUNCHER.LOAD-ERROR`

- If a tool's module raises while loading, its panel shows "Could not load ‹Tool›." with read-only details; the rest of the app is unaffected.
- An invalid voice list names the entries to fix in `scripts/tts/voice_registry.py` and never blames a missing dependency; any other failure advises running setup again and includes the traceback.
- The tool stays unavailable until the app is restarted after the cause is fixed. Because `last_tool` is still saved, the next launch shows the error panel again.
- The status line says "‹Tool› failed to load." each time a tool that failed to load is selected (ACT72-041, fixed in v0.7.2 Phase 6; it used to be overwritten with "— ready.").

### Open log folder
`ACT.LAUNCHER.OPEN-LOG-FOLDER`

- "Open log folder" at the right of the status bar creates `files/runtime-data/logs` if needed and opens it in Explorer without a console window. Errors are swallowed.
- On Windows it is a real, Tab-reachable button; macOS and Linux use a text link that is not keyboard-reachable.
- Checked since v0.7.2 Phase 4, by a widget-level press rather than a native one: pressing it creates the log folder and reveals exactly that folder, and nothing else.
- The request never waits for Explorer (v0.7.2 Phase 8, ACT72-062): the shared helper asks on a background thread, one folder at a time, never twice for a folder already waiting.

### Start-up sequence and one-time start-up reports
`ACT.LAUNCHER.STARTUP`

- Before any panel exists: hidden-console guard installed, model cache pointed into `files/runtime-data/models/huggingface`, crash diagnostics armed, pydub pointed at the proven FFmpeg.
- After the window exists, each once: configuration warnings and the result of the last downloaded-data cleanup. A failure in either is logged and the launch continues. (v0.9.0 P02-A retired the one-line start-up notice that reported a leftover pre-v0.6.7 `scripts/Universal` folder: a launch no longer looks for that folder, reports it or touches it.)
- Starting the app creates no output folder. A Python without Tk prints install advice and exits.
- **An app folder it cannot write to (v0.8.2 Phase 8, owner-approved):** the session log is the first thing the window writes in the app's folder; when that is refused (EACCES, EPERM or EROFS: a protected or read-only folder, a locked disk image) the window shows one dialog -- the folder, why the app needs it, move the whole folder to a place you can write to -- with the same words on stderr, and exits 1 before anything else runs. Any other failure is raised as before. Found natively in Phase 8: on Windows the window has no console, so a read-only copy failed silently (the `.bat` closed, no window, no message); a Mac's Terminal showed a `PermissionError` traceback. On a Mac the dialog has no parent, so it is centred on the screen: parented to the hidden root it hung off the left edge (Phase 8 final macOS regression, found natively).
- Started directly, the launcher points HF_HOME into the project before any window exists, overriding a user-wide value; an explicit hub cache is left as it is (ACT72-056, v0.7.2 Phase 6).

### The act package and its process-entry contract (v0.9.0 P04-A)
`ACT.LAUNCHER.PROCESS-ENTRY`

- `src/act/` is the application's package from v0.9.0 on, imported as `act.*` with `src/` as the one import root. P04-A creates only its approved boundaries (`app`, `core`, `media`, `runtime`, `ui`, `resources`, `features` and their nested packages); every `__init__.py` holds only a docstring, so importing `act` needs nothing but the standard library and changes nothing. The application itself still lives in `scripts/` until P04-B/P04-C move it.
- Every process entry (the window, the pre-environment bootstrap, the cleanup coordinator, the setup worker, the Kokoro and OmniVoice workers, the guardian and launch gate, the long-path probe) will run as a script file that begins with the same short prologue as `src/act/__main__.py`: it finds `src/` from its own file, never from the working directory, `PYTHONPATH`, an installed package or another copy; puts it first; keeps package folders off the import path; and refuses a file outside an app copy's `src/act` or an `act` that is not that copy's. It works under `-I` and `-B`, in an engine environment that has no `act`, and on the managed Python before `env/.venv` exists.
- Not active yet: `python -m act` (from `src/`) and `src/act/__main__.py` exit with status 2 and name the two `Setup_and_Run` launchers. The launchers, the configured entry point and the release still use `scripts/` only. Native macOS execution of the contract is owed at P04-F.

### Close the app while a tool is working
`ACT.SHARED.CLOSE-DURING-WORK`

- Alt+F4 or the close button at any time: the process ends with status 0, no window remains, no child process the app started remains, and Tcl does not crash.
- Each panel cancels its own run on close; after the main loop ends the launcher terminates only `ffmpeg.exe`/`ffprobe.exe` processes it started itself. Repair and cleanup helpers are deliberately left running.
- Closing during a folder import cancels and joins the scan and adds nothing; Alt+F4 pressed natively while a Cover Image folder scan is still walking ends the process with status 0 within seconds (ACT72-056, v0.7.2 Phase 6; the journey paces the scan so the close lands mid-walk).
- The launcher holds its Tk root for the life of the process so it is never freed on a worker thread.
- After the main loop ends the launcher finishes the closed window's Tk variables, images and fonts on the main thread, so a collection on a worker afterwards makes no Tk call and waits for nothing (ACT72-017, fixed in v0.7.2 Phase 6; the TTS and Cover forced-shutdown paths took about 23 s and 17 s before). The forced-landing scenarios check both. Closing during an import has no native journey yet.
- **macOS, real Converter and Maker work (v0.9.0 D-90-1-R1):** closing three seconds into an encode, by the red button's command or by a Quit delivered by macOS, ended with exit status 0 in about 1.2 s, no process of the application's left (found by a token in its environment and by kernel start time, not by name or process group), no FFmpeg of its own running and nothing published. With a collection then forced onto a worker the closed root was still held by the application. The other four tools' closes rest on their journeys.

### Cooperative cancellation primitive
`ACT.SHARED.CANCELLATION`

- The checkpoint every worker uses: nothing happens unless cancellation was requested, then `ConversionCancelled` unwinds the worker through its own cleanup.
- Old workers written against `raise_if_cancelled` work unchanged with the run controller.
- Import cancellation is a separate flag and never reaches a processing job.
- Cancel is a request honoured at the next checkpoint; the checkpoint itself stops no operating-system process. A tool that runs FFmpeg stops a running step itself: the MP3 Tool and M4B Maker through `subprocess_utils.run_supervised` inside the worker's `cancellable` block, which watches the controller's non-blocking `cancel_check` (ACT72-023, v0.7.2 Phase 6C), the Metadata Editor's chapter-title remux through the same supervisor and block (ACT72-033, v0.7.2 Phase 6D), the M4B Converter through its own runner and TTS through its FFmpeg watchdog. The Edge command line's M4B step has no controller: Ctrl+C stops its running FFmpeg step through the same supervisor, and each step has a deadline from the book's playing time (ACT72-010, v0.7.2 Phase 6E).

### Pause, Resume, Cancel and Retry Failed controls and the run state machine
`ACT.SHARED.JOB-CONTROL`

- Buttons: Pause (yellow), Resume (yellow), Cancel (red), Retry Failed (yellow), above each tool's progress area.
- States: Idle, Running, Pause requested, Paused, Cancel requested, Cancelled, Succeeded, Completed with failures, Failed.
- Running offers Pause and Cancel; Pause requested and Paused offer Resume and Cancel; other states offer nothing, except Retry Failed after "Completed with failures" when a retryable failure exists.
- Pause and Cancel are requests: "Pause requested" is shown until the worker reaches a checkpoint. Cancel outranks Pause and wakes a paused worker. A run ends exactly once; Cancel and a result being made final race under one lock and exactly one wins.
- Retry Failed re-runs only the retryable failures, with the original frozen settings. A run that broke as a whole is Failed and not retryable.
- A child process a run starts under its controller (v0.8.x P5-H-R1: the TTS tool's FFmpeg) is created as a counted start that Cancel orders itself against: started before the latch, Cancel stops it; asked for after, or while a Cancel waits, it never starts. Cancel waits only for the creations already in progress (each a single spawn, milliseconds), never for work or for a containment guardian getting ready. Since v0.8.x P5-I-R3, on macOS with containment, the process is created as an inert launch gate before the counted start, and what is counted is only the program's permission to execute (a one-time permit removed before the counted start ends), so a slow spawn never holds a Cancel and no program begins after the latch; Windows is as released.
- A run's terminal event comes after its settlement (v0.8.x P5-I-R3, macOS): every tool asks `subprocess_utils.containment_problem` first, which retires what the run still owns and waits, bounded from the Cancel click (`JobController.cancel_clicked_at`, from the injected `cancel_clock`), for each end to be confirmed. A process not confirmed ended (or a voice-engine worker recorded as unresolved) makes the run FAILED, naming it, never CANCELLED or finished. Closing the app is one 5 s deadline from the close request: panel worker joins take only what is left of it less the containment's 2.5 s reserve, and the owner's shutdown never waits past it.
- Workers never touch the window directly; their events are drawn on the main thread.
- A job area whose construction fails leaves nothing behind (v0.8.2 R1): its pump drain is removed and its frame destroyed before the error reaches the tool; a log view the tool handed in is left as it was.
- Differences: what Pause and Cancel can actually interrupt is each tool's own contract.

### Locked inputs, disabled controls and keyboard reach during a run
`ACT.SHARED.INPUT-LOCKING`

- While a run is Running, Pause requested, Paused or Cancel requested, the imported list (buttons and shortcuts included) and every option the tool registered are disabled; they come back when the run ends in any way.
- Run buttons, log tabs, progress/status and Open Output are never locked.
- Tab is meant to reach every visible core control in workflow order at 920x600 and 1024x720 and never stop on a hidden one.
- Every option a run freezes is registered for locking in all six tools (audited in v0.7.2 Phase 6, ACT72-014: the TTS Resume, Edge rate and Kokoro speed and the MP3 Chapter Titles box were added).
- The imported list's lock reaches the window only when it changes (v0.8.2 Checkpoint 4): re-sending an unchanged lock made Tk re-measure every row, about 40 ms at 5,000 files. Locked and unlocked mean exactly what they did.

### Progress bar, stage line and time remaining
`ACT.SHARED.PROGRESS`

- Shows "done/total N%", animates when the total is unknown, and never rounds an unfinished, cancelled or failed run up to 100%. It never goes backwards within one stage.
- The stage line names the stage and current item (tools may add context such as "Book 2 of 10 — Track 14 of 32"). It shows the tool's own words for the item ("Converting chapter.txt"), never an internal occurrence id, and is empty once a run has ended. A file Cancel stopped or skipped is not progress, so a cancelled TTS run never reads "2/2 100%" (v0.8.2 application closeout B).
- Time remaining reads "Calculating…" only while a run is working and its estimate is not yet trustworthy; it is empty before a run has reported anything, while paused or cancelling, and after the run ends (v0.8.x P1B remediation, ACT72-079).

### Summary and Details log panes
`ACT.SHARED.LOG-VIEW`

- Two read-only tabs in every tool: Summary (progress, warnings, failures, output location; never technical detail) and Details (every event, timestamped, with technical detail). Some tools rename the second tab.
- Earlier runs and the panel's own lines stay above the live run; clearing empties the visible text without the same run refilling it.
- Ctrl+A selects all in either pane and copying works. Each pane keeps at least one readable line at the smallest window. Summary lines wrap at word boundaries, so nothing is cut at the minimum width; Details keeps one line per entry (v0.8.2 application closeout A).
- A failed file's Summary line says why in one short line (no exception class, folders reduced to the file name); the whole detail stays in Details and the session log (v0.8.2 application closeout D).
- The panes are emptied when the app closes; the session log keeps the technical record.
- Following (v0.7.2 Phase 5, ACT72-005): each pane on its own follows new lines while its newest line is on screen, holds a reader who scrolled up on the same line through new lines, trimmed history, resizes and tab or tool switches, and follows again at the bottom. A render changes only the lines that changed.
- A run that ended says so once: when the stream holds the run's own ending event, the controller's terminal state change adds no line; a panel's own closing line comes after the run's lines (ACT72-018, fixed in v0.7.2 Phase 6).

### Session log files and crash diagnostics
`ACT.SHARED.SESSION-LOG`

- One `session_‹date›_‹time›.log` per launch in `files/runtime-data/logs`; only the newest 30 are kept by default (`logging.max_sessions` in `config.toml`).
- A native crash writes every thread's Python stack into that log; failing to set this up never stops the app.
- Technical job events are written once; rejected events are never logged.

### Add Files and Add Folder importing
`ACT.SHARED.IMPORTING`

- Add Files… keeps the dialog's order. Add Folder… scans in the background, depth first, natural order (1, 2, 10), roots in the order chosen.
- Options where a tool shows them: supported-type tick-boxes (all on), "Include hidden folders" (off), "Allow duplicate files" (off), "Include subfolders" (on).
- A drive or share root, or the home folder, is confirmed before scanning; more than the configured number of files (default 1000) is confirmed before adding. Declining adds nothing.
- An import is added in one step or not at all; a failed, cancelled or declined import leaves the list unchanged; a second import during a scan is refused. Source files are only read.
- Persistence: every tool remembers its own last import folder, shared by its import dialogs, remembered only once the import commits (Cancel, or a refused, empty or declined selection, leaves it); a folder that is unreachable today opens the home folder and stays saved (v0.8.1); the options are not saved.
- Differences: each tool supplies its own file types; MP3 Tool, M4B Maker and the Metadata Editor turn a folder into Books.

### Cancel Import
`ACT.SHARED.IMPORTING.CANCEL`

- During a scan the status reads "Scanning… N files found" (a real count) and Cancel Import is enabled; otherwise "No import running." and disabled.
- Pressing it shows "Cancelling the import…" and adds nothing, even if files were found.
- It never touches a running job, and a job's Cancel never touches an import.

### Imported file list: order, selection, remove and Clear All
`ACT.SHARED.FILE-LIST`

- Rows "‹n›. ‹relative path or name›" under "‹N› files imported — ‹M› selected".
- Shift-click, Ctrl-click and Ctrl+A select; Move Up/Move Down and Alt+Up/Alt+Down move a selected block together; Remove, Delete, BackSpace and Clear All remove rows. Buttons are enabled only when they can act.
- Only rows change; no source file is touched. Selection follows the item, so moved rows stay selected and deliberate duplicates are separate rows. Shortcuts are bound to the list only.
- The list is not saved between launches.

### Confirmation questions: No changes nothing
`ACT.SHARED.CONFIRMATIONS`

- Broad-root scans, large results, Clear All or Remove Book with work in it, clearing or renumbering tags, and Reset Preferences ask a Yes/No question first. No changes nothing and starts nothing.
- A pristine Book is cleared or removed without a question; any file, setting or Shared value makes it ask.
- A question nobody can answer fails closed (the import is declined and says so). No answer is remembered.
- Difference: Cover Image's replace-the-originals question is its own dialog with Cancel as the default.

### Books: navigate, add, duplicate and remove
`ACT.SHARED.BOOK-WORKSPACE`

- In MP3 Tool, M4B Maker and the Metadata Editor: "Book X of Y", ◀ Previous, Next ▶, a Book selector, Add Book, Duplicate Book, Remove Book (the Metadata Editor offers Remove Book only).
- No wrap-around at either end. Add appends an empty Book and selects it; Duplicate copies the settings but not the files and appears right after its source; Remove selects the Book that took its place, and removing the last one leaves one empty Book.
- A folder import makes one Book per folder that directly holds files, in first-appearance order.
- Books are not saved between launches.

### Shared Metadata overrides per-Book fields
`ACT.SHARED.BOOK-WORKSPACE.SHARED-METADATA`

- A filled Shared field applies to every Book and disables the matching per-Book field; clearing it brings the Book's own value back untouched.
- A field of only spaces counts as blank; stored values are never trimmed. Each tool declares its own fields; artwork and other non-text items are handled by the tool.

### Per-Book runs, outcomes and Retry Failed
`ACT.SHARED.BOOK-WORKSPACE.RUN`

- Starting a run freezes each eligible Book; later edits cannot change it.
- Empty and invalid Books are skipped (and say why) without failing the batch.
- Each Book ends succeeded, failed, skipped empty, skipped invalid or not attempted; a Book cancelled part-way is failed.
- Retry Failed re-runs only failed Books with a retryable failure.

### Large workspaces stay responsive
`ACT.SHARED.WORKSPACE-SCALING`

- With thousands of imported files or Books the window keeps answering. MP3 Tool and the Metadata Editor read an import's tags (the Editor also asks FFprobe for each file's chapter titles) in the background: the import line counts "Reading tags… N of M files" (Editor: "Reading tags and chapters… N of M files") and Cancel Import stays available.
- The Books appear only when every file has been read, with the same information as before (readable or not, chapter titles, prefilled fields). Until then Import Folder, Add Files, Clear All Imports and the tool's Start buttons wait, as during a scan.
- Cancel Import or closing the tool while the files are read adds nothing; a reading that fails says so and adds nothing. Source files are only read.
- MP3 Add Files puts the files into the Book it was pressed on, even if another Book is showing when the tags arrive; that Book stays showing, and a Book removed meanwhile receives nothing.
- Import Folder replaces only the Books the user agreed to replace when they pressed it. If a Book is changed while the import is still running (MP3 Tool and the Metadata Editor: the scan and the reading; M4B Maker: the scan) -- a field, pasted Chapter Titles, a track moved or removed, a Book added, duplicated or removed -- the import replaces nothing, every change is kept, and the tool says "Import Folder: the Books were changed while the import was running, so they were not replaced and your changes were kept. Choose Import Folder again to replace them." (status line, Summary and one warning). Switching Books, Shared fields and an edit put back to the same value do not count as a change.
- A folder of thousands of one-file folders becomes thousands of MP3 Tool Books without a pause. Switching Books and typing in Book or Shared fields stay quick with thousands of Books; a Shared keystroke leaves an unchanged track list (and its selection) alone in MP3 Tool and M4B Maker. Select All and moving a large selection in the imported-file list, and Select All in Cover Image's browser, are immediate.
- Not changed: the Summary and Details logs keep every line; progress updates; Cover Image's short pause at 5,000 images.

### Gap-free series numbers for successful Books
`ACT.SHARED.SUCCESS-NUMBERING`

- With auto-numbering on (M4B Maker, Metadata Editor, Converter), only Books that succeed take a number, starting at the chosen start value, so a failure leaves no gap. The start comes from the frozen run.

### Output folders, run folders and safe file names
`ACT.SHARED.OUTPUT-PATHS`

- Each run writes to `‹output base›/‹Tool›-Outputs/‹Tool›-N`; the base defaults to `~/Downloads/Audiobook-Creation-Tool-Outputs`; N is the lowest free number, claimed atomically when a validated run starts. An empty unused run folder is released. A failed or cancelled run that wrote nothing gives its empty folder back once no Retry Failed can use it (at once when nothing is retryable; otherwise when a fresh run replaces it or the tool closes). Only that tool's own `‹Tool›-Outputs/‹Tool›-N` folder, never a link, never one with anything in it; Open Output Folder then shows the tool folder (v0.8.2 application closeout C).
- Starting the app, building or switching panels and opening or saving Preferences create nothing.
- Existing or already-planned names get "-1", "-2"… (case-insensitive). Names are cleaned of characters and device names Windows forbids. A destination equal to an input, inside a source tree, or through a link or junction is refused.
- The "-N" search resumes where the same name's previous search in the same planning operation stopped (v0.8.2 Checkpoint 3), so k outputs with one name cost about 2k candidate checks instead of k(k+1)/2; every tool's names are unchanged. A name freed on disk during planning is not offered again; every number not yet tried is still checked on disk. Pre-existing and unchanged: a dangling Windows junction on a numbered name is not seen as taken, so it is planned and then refused at publication (`DestinationOccupied`; nothing is replaced or written outside).
- "Never one of the inputs" is checked through one `InputIndex` per planning operation (each input normalised once, the destination by one lookup, same key and refusal as the one-shot guard) in every tool that checks many outputs: the MP3 Tool (v0.8.2 Checkpoint 1), M4B Maker and Metadata Editor (Checkpoint 2), and since Checkpoint 5 the M4B Converter (one per plan, one per attempt's execution) and Cover Image's resize worker (one per attempt). The one-shot `assert_not_input` is unchanged; it remains `convert_segment`'s fallback when no index is passed, and no production path now calls it once per output.
- Each tool's read-only output-folder line updates when the base is saved or reset.
- Differences: Cover Image can write beside the sources (next section); M4B Maker can use a custom destination. The old `next_output_dir`/`avoid_input_overwrite` helpers are dormant.

### Safe replacement through a temporary sibling
`ACT.SHARED.OUTPUT-PATHS.REPLACE`

- In-place changes are written to a temporary file beside the original, then swapped in with one atomic replace. Any failure before the swap leaves the original as it was and no temporary file behind.
- Linked, missing or folder sources are refused; numbered copies beside the source never collide.
- A new output that must replace nothing is published by a second operation, `publish_new`: the temporary file is given a name that must be free, by one operation that itself refuses a taken name (v0.7.2 Phase 9, ACT72-074). The M4B Converter publishes through it, and the MP3 Tool and the M4B Maker and Metadata Editor staging publish through its move (`move_without_replacing`) since the Phase 9 remote re-review (ACT72-075). `atomic_replace` stays the deliberate replacement of a file in place; which one a writer means is chosen where it publishes.
- Checked on Windows on a junction, the one link an ordinary account can always create. A file symlink is checked only where the account holds the privilege to make one, which the gate's machine does not, so the gate does not count that case.

### Saved settings file and malformed-file recovery
`ACT.SHARED.SETTINGS`

- User state lives only in `files/runtime-data/settings.json`; `config.toml` is never written.
- Saves are atomic; a failed save leaves the old file intact and the old value in force.
- A missing file means defaults. Broken JSON is ignored with a reason, reported once at launch, and not overwritten, so the user can fix it or Reset.
- Stored: last tool, Light/Dark, custom output folder, and each dialog's own folder history (v0.8.1: per tool, per action: import, artwork, the M4B Maker's custom destination, the Preferences output browser). Not stored: window size.
- A remembered folder that is unreachable (gone, unplugged, refused) makes its dialog open at the home folder and is never erased by that; a file selection remembers its folder, a folder selection the folder itself.

### Configuration defaults, config.toml and the launch warning
`ACT.SHARED.CONFIG`

- Built-in defaults, then valid values from `config.toml`, then the one allowed user override (output folder).
- Each value is checked on its own; nothing in a bad file can stop the app.
- Problems appear once per launch in one "Configuration warnings" window with a plain summary and Continue (Escape closes it); details go to the session log.
- There is no developer mode since v0.9.0 P01-C: an old `[development] developer_mode` key is ignored and reported like any other unknown entry.
- `tts.omnivoice_device` (`mps` or `cpu`, default `mps`; macOS P4B) chooses where OmniVoice runs on an Apple Silicon Mac, read when a run starts; Windows ignores it.

### Light/Dark appearance toggle
`ACT.SHARED.APPEARANCE`

- The status-bar button reads "☾ Dark mode" in Light and "☀ Light mode" in Dark. Pressing it repaints every tool interior and open app dialog in place, with nothing moved or rebuilt and nothing typed lost; the status line says "Appearance: Dark." or "Appearance: Light."
- Saved as `appearance`; first run or an unknown value means Light; a failed save shows the stored value.
- Difference: the Windows outer shell keeps its fixed dark style; on macOS the native window appearance follows the choice, and so does the footer (status line, Open log folder and the surroundings of its two native buttons), so the buttons never sit in a box of another colour (ACT72-081).
- Owner checks: the Light/Dark screenshot baselines (none approved yet) and scaling above 100%.

### Outlined semantic button colours
`ACT.SHARED.BUTTON-ROLES`

- v0.8.1 Checkpoint B, the owner's 146-control matrix (roadmap Appendix A), and since v0.8.2 Phase 6 one more: Remove Earlier-Version Files… in Preferences, red like Clear Downloaded Data (147), which v0.9.0 P02-A (owner decision D-90-2) removed again with the control. Each button takes a role from its stable action in `shared/appearance.py` (`BUTTON_ACTION_ROLES`), never a colour of its own: red for Cancel, Clear, Remove, Reset and Clear Log; green for Start, Build, Save and Install; yellow for Pause, Resume and Retry; blue for Book Previous, Next, Add and Duplicate (MP3 Tool and M4B Maker; Previous and Next in M4B Metadata) and for repair, review and developer tools; everything else, and the application's own navigation, normal.
- A role colours the text and the border only. The background is a neutral grey in every state, Light and Dark; a disabled role button shows the neutral disabled greys; a focused one keeps its role border and the focus ring.
- The shared Import list and status, Job controls, Book navigator and artwork pickers carry the roles for all six tools; Preferences, the Cleanup dialogs, the Cover replacement confirmation and the Install & Continue panel carry theirs. The system file and message dialogs keep the operating system's buttons.
- Not classified, so still normal: the first-run wizard's own buttons, the long-path prompt and the sentence-data download Cancel. On macOS the four role styles draw a same-size outline image; the others stay native (Checkpoint E).
- Owner check: the Windows visual pass in Light and Dark.

### Mouse-wheel scrolling over scrollable regions
`ACT.SHARED.SCROLLING`

- The wheel scrolls whichever region is under the pointer, including over its child controls. Leaving, switching tools or closing releases it; a stale region never steals it.
- A wheel turned over the region or a control inside it moves the region both ways, and once the pointer has left it moves nothing; the real wheel is turned over the Maker's Chapter Titles box natively (ACT72-056, v0.7.2 Phase 6).

### Preferences & Data window
`ACT.SHARED.PREFERENCES`

- Opened by "Preferences & Data…" in the status bar or Ctrl+, (Cmd+, on macOS). Non-modal, one instance; opening again focuses it. Close, Escape or the title-bar close dismiss it.
- Three cards: Output location, Reset preferences, Downloaded data. The Downloaded data card's "Repair App Environment…" and "Clear Downloaded Data" belong to the setup map (`ACT.SETUP.REPAIR`, `ACT.SETUP.CLEAR-DOWNLOADED-DATA`). v0.9.0 P02-A (owner decision D-90-2) removed the card's third control, Remove Earlier-Version Files… (v0.8.2 Phase 6), and everything only it used; what an earlier version left on the computer is never touched by this version.
- Save, Reset, Close and Browse stay reachable at 920x600 without scrolling. Opening it creates no folder.

### Choose the output location
`ACT.SHARED.PREFERENCES.OUTPUT-LOCATION`

- Shows the folder in force and its source (built-in default, `config.toml`, or your saved preference).
- "Use the default Downloads location" disables the path field and Browse…; "Use a custom folder" enables them; Browse… fills the path; cancelling Browse changes nothing.
- Save accepts a full path or one starting with ~. Relative paths, environment variables and an empty path are refused in plain words and nothing is saved. Saving does not create the folder. A failed save keeps the old value and says so.
- Runs already started keep the folder they captured; open tools' output lines update after a successful save.
- Browse… opens in its own remembered folder (v0.8.1, `preferences.output_browse_dir`), set by choosing a folder the output rule accepts. Browsing never saves the output location and Save never moves the browsing folder.

### Reset Preferences
`ACT.SHARED.PREFERENCES.RESET`

- "Reset Preferences…" asks first. No: "Reset cancelled. Nothing was changed." Yes: `settings.json` is emptied; nothing else is touched (no models, logs, outputs, media or `config.toml`). A failed reset says so and leaves the file intact.
- After a reset the fields, open tools' output lines and Light/Dark refresh immediately.
- The question and the card's caption name everything a reset clears: the last tool, remembered folders, the custom output location and Light/Dark, which goes back to Light (ACT72-042, fixed in v0.7.2 Phase 6).
- Kept separate from Clear Downloaded Data.

### Shared M4B tag reading and writing
`ACT.SHARED.M4B-TAGS`

- One field list for the Converter's and Maker's FFmpeg tagging; empty values are left out.
- Writing tags changes only the given keys. Series go to the freeform SERIES / SERIES-PART atoms Audiobookshelf reads, with `trkn` and movement atoms for a numeric part; removing numbering strips them all and can keep the series name.
- Clearing tags keeps chapters and audio; retitling chapters keeps every chapter and boundary by stream copy; a failed remux is reported, even when FFmpeg exits with status 0.

### Use only the proven FFmpeg pair
`ACT.SHARED.FFMPEG`

- Every FFmpeg/ffprobe run uses the pair setup has proven on this machine; an unproven copy is never executed and nothing falls back to PATH. pydub is pointed at the proven pair or at a target that cannot run.
- MP3 exports always use libmp3lame at the requested bitrate (192k default).
- xHE-AAC sources use the AudioToolbox decoder where it exists; elsewhere the caller is told to warn rather than produce sped-up audio.

### No console windows from child processes
`ACT.SHARED.HIDDEN-CONSOLE`

- On Windows every child process — including the FFmpeg runs pydub and edge-tts start themselves — is started hidden, so no console flashes. The guard is installed once at start-up before those libraries load.
- Checked since v0.7.2 Phase 4, in a child interpreter so the test process is untouched: every start gets the hidden-window flag and window state, a caller's own flags are kept, installing twice wraps once, and `launcher.main` installs the guard before anything else. Whether a real console ever flashes is not measured.

### Image formats that can be read and written
`ACT.SHARED.IMAGE-FORMATS`

- JPEG and PNG always work both ways. HEIC/HEIF reading and writing are tested separately on this machine by decoding and encoding one pixel; a read-only build offers HEIC for import but not as an output.
- A HEIC output that cannot be encoded is refused truthfully and is never silently written as JPEG. A missing plugin never stops the app.

### Intentional differences from other tools

- TTS Audiobook, M4B Converter and Cover Image use the shared importer's list directly; MP3 Tool, M4B Maker and the Metadata Editor use Books, Shared Metadata and per-Book track lists with the same shortcuts.
- The Metadata Editor's Book navigator offers Remove Book only (no Add or Duplicate).
- Cover Image can write beside the sources and asks its own replace-the-originals question with Cancel as the default.
- M4B Maker can deliver to a custom destination folder instead of the numbered run folder.
- Each tool registers the options it freezes for locking during a run (all six audited in v0.7.2 Phase 6, ACT72-014) and what Pause and Cancel can interrupt (see the tool sections; ACT72-033 was fixed in v0.7.2 Phase 6D, ACT72-010 in 6E).
- The Windows shell is a dark rail with real buttons; macOS uses a Finder-style list and Linux the classic layout; on both of those, Open log folder is a text link rather than a button.

### Not verified here

- Windows display scaling other than 100% (125%, 150%): HOME-PC runs at 96 DPI; owner check.
- Visual appearance: 68 screenshot candidates await the owner; no visual baseline is approved.
- Closing the window during a running folder import with real input (only closes during runs have native journeys).
- What "Open log folder" actually opens in Explorer.
- The hidden-console guard and the launcher's own model-cache redirect.
- macOS and Linux shells (aqua and classic branches), including Cmd+, and the macOS native window appearance.
- Log following is checked on real widgets in every tool and natively in the MP3 Tool only; the other tools' panes are the same view.

## Shared M4B staging (Maker and Metadata Editor)

### Private staging and atomic publication (M4B Maker and Metadata Editor)

`ACT.SHARED.M4B-STAGING`

- Lives in `scripts/m4b/m4b_staging.py`; the Converter does not use it. The Maker and Metadata Editor engines stage each output in a private folder directly under their work area and publish it onto its planned final name.
- Publication refuses an unstaged file, an existing destination or a link, and is atomic (through a temporary sibling when the work area is on another drive). The move itself refuses a taken name, on either route, so a file another program puts at the planned name after the check is kept byte for byte and nothing is published (v0.7.2 Phase 9 remote re-review, ACT72-075). Discarding removes only the staging folder's own contents and never follows a symlink or junction. The work area is removed only when empty.

## Setup, launch and repair

Everything that gets the Audiobook Creation Tool onto a computer, starts it, keeps its installation healthy and lets a person reclaim space. A person double-clicks `Setup_and_Run-audiobook-creation-tool.bat` (Windows). The first time, a small setup window builds a private Python environment (`.venv`) from the app's own Python, installs the hash-locked packages, sets up FFmpeg and the English sentence data, and then offers the optional local voices through a review-and-consent panel. Every later double-click runs a quick health check and a bounded self-heal (environment, packages, FFmpeg, Kokoro) and opens the launcher; anything still missing is reported in one notice after the window appears. Preferences & Data adds two maintenance actions: Repair App Environment and Clear Downloaded Data. The code lives in the two root launchers, `scripts/shared/bootstrap_host.ps1` (stage 0) and `scripts/shared/bootstrap.py`, with helper modules in `scripts/shared/` (`venv_integrity`, `venv_layout`, `base_packages`, `ffmpeg_health`, `ffmpeg_portable`, `nltk_store`, `spacy_store`, `espeak_data`, `engine_lease`, `maintenance`, `cleanup_state`, `cleanup_worker`, the `optional_setup_*` modules and `release.py`). Everything is kept inside the app's folder; nothing is installed on the computer on Windows. v0.7.x ships for Windows only.

### First-run setup wizard and base install
`ACT.SETUP.FIRST-RUN`

- **Purpose:** install what the app needs on a new copy and hand over to the optional voices and the app.
- **How to reach it:** the first double-click of `Setup_and_Run-audiobook-creation-tool.bat` (no `.venv` yet). The window "Audiobook Creation Tool - Setup" shows two voice checkboxes with sizes, Cancel and Begin Setup.
- **States:** intro (choices) -> progress (step label, bar, live log) -> either a "Setup did not complete" error with Open log folder and Close, or the optional-voices review -> app launch. A headless variant (no working Tk) runs the same base steps with no window and installs no optional voice.
- **Inputs and outputs:** the two choices are Kokoro voices (checked) and, appended last in v0.8.0, OmniVoice — Six Cloned Voices (unchecked); the two Qwen3-TTS choices went with that engine in v0.9.0 P01-C and Chatterbox Turbo's in P01-D; OmniVoice's note says it needs an NVIDIA GPU and that its model weights are non-commercial. Choosing is not consent: nothing optional is downloaded here. The base install is five steps: locate the app's Python, create `.venv`, install the locked packages, set up FFmpeg, fetch the English sentence data. No voice model is downloaded. Progress goes to `files/runtime-data/logs/setup_<date>.log`. A folder too deep for Windows is refused before anything is touched.
- **Base size (v0.8.2 Phase 8, owner-approved correction):** the welcome text states the app's own packages as "about N MB to download, about M MB once installed". The download is every artifact the base project's `env/uv.lock` installs on this platform for the user profile, summed from the sizes the lock states (`optional_setup.base_package_figures` through `engine_env`'s lock reader: 53.5 MB on Windows, 51.1 MB on a Mac at Phase 8); the installed size is the planner's measured `BASE_PACKAGES_INSTALLED_BYTES` (196.5 MB, measured on Windows; a Mac measured about 172 MB). It replaced a fixed "about 2.5 GB" left from before Kokoro (5C) and Chatterbox Turbo (5D; removed in v0.9.0 P01-D) moved out of the base. A lock that cannot be read leaves the download out; nothing falls back to a fixed estimate. The kept repair cache (`env/cache/uv` since v0.9.0 P03-B) is not in the installed figure. Since the Phase 8 planning review (owner-approved) the text says so: the figures are "the packages alone", and a sentence (only when a figure is shown) names what takes more space -- the app's own Python, its package tool, the copy of the packages kept for repairs and the audio tools -- without sizing them.
- **Failure, cancel, retry:** a failed step ends setup with a plain message and the log location; running the launcher again picks up from what is already in place. Cancel and close are described next.
- **Persistence:** the choices are read once, when Begin Setup is pressed, and are not saved.
- **Layout (v0.8.0 P5-F-R1):** every description is a wrapped label whose wrap length follows the window, set to the container's width less 62 px: the container's padding (18 px a side) and a description's indent (22 px) take 58, and Tk lets a wrapped line run up to 4 px past its wrap length. Before this the margin was 48 and a description's widest line lost up to 14 px at its right edge at many widths (found natively on a Mac at the window's 660x600 minimum, where OmniVoice's licence line lost the end of "full"). From 660 px up no label is given less than it asks for, with either roster; no choice, default, description or consent text changed. Measured with a Mac's fonts; Windows' own fonts and scaling are not verified here (the `first-run-scaling` owner check stands).
- **macOS (v0.8.x P4C):** the same two choices, Kokoro voices (checked, with Kokoro's own consent and skip rule) and
  OmniVoice — Six Cloned Voices (unchecked, with its Mac line instead of the NVIDIA GPU line) (`ACT.TTS.ENGINE-POLICY`).
  Until v0.9.0 P01-D Windows also offered Chatterbox Turbo, which a Mac never did.
- **Live log (v0.7.2 Phase 6, ACT72-059):** the progress log follows new lines while its reader is at the bottom. A reader who scrolls up keeps their place, to the pixel, while setup keeps writing, and following resumes once they are back at the bottom. Every line is kept, and only the window's own thread writes the log.
- **Native journeys (v0.7.2 Phase 8, ACT72-055):** `setup.first-run-refuses-a-folder-too-deep` drives the real window and the real `run_setup` on a disposable copy whose folder path is too long for Windows, so the failure is the product's own: Begin Setup, the native "Setup did not complete" box, Open log folder (recorded, not opened), Close, exit status 1, nothing installed. `setup.first-run-choices-and-cancel` reads the choices (four when that journey was written, five from v0.8.0, three from v0.9.0 P01-C, two since P01-D) and their defaults, changes one by a real click, checks every control at the smallest window size and cancels (exit status 2, nothing created). A real base installation is the `fresh-windows` qualification.
- **macOS and the folder-depth journey (v0.8.0 P5-G, owner-approved exception):** `setup.first-run-refuses-a-folder-too-deep` is NOT APPLICABLE ON MACOS under its own reviewed reason `windows-only-installation-path-limit`: its subject is Windows' installation-path limit, and `install_path_problem` returns no problem on any other system, so a Mac has nothing to refuse and the journey must not fabricate a refusal. The reason covers that one scenario only and keeps the mandatory `fresh-macos` qualification (installation, repair and recovery on a clean Mac, P7c). On Windows the journey and the refusal are unchanged and still required.
- **Native journey on macOS (v0.8.0 P5-F, not yet accepted):** `setup.first-run-choices-and-cancel` has a Mac branch that runs the real window (`bootstrap.run_with_gui`) through `adapters/macos/setup_launcher.py` on a disposable copy and the app's own base Python, after an isolation preflight computed by the copy's own code, and judges the two-voice roster (Kokoro ticked, OmniVoice unticked, with their estimates and the OmniVoice licensing text), four click states, the window at 660x600, 760x680 and 900x700, then Cancel before Begin Setup (exit status 2; nothing installed, started or left running). **Known limit it found, fixed in P5-F-R1:** the first-run window wrapped every description to the container's width less 48 although the descriptions have 58 px less than that plus up to 4 px of Tk overshoot (18 px of padding a side and a 22 px indent), so the widest line of OmniVoice's description was cut at the right edge by up to 14 px, at the window's minimum width and at many others. The margin is now 62 (see "Layout" under the first-run wizard); the journey stays pending until its own run passes on the corrected source.

### Cancelling or closing first-run setup
`ACT.SETUP.FIRST-RUN.CANCEL`

- **Purpose:** declining setup is an ordinary outcome, not a reported failure.
- **How to reach it:** Cancel on the intro screen, the window's close control, or "Stop setup?" when the window is closed during the base install or while the optional voices are being checked or installed.
- **States and outputs:** not started exits with code 2, and the launcher prints "Setup cancelled. The app and its voices were not installed." and that the app's own Python from stage 0 stays in the folder for next time, names no log folder (none exists yet) and closes without pausing (v0.8.2 Phase 8, owner-approved: "Nothing was installed" was not true once stage 0 had run; the macOS `.command` now says the same and keeps the status 2). A run that failed or was closed part-way exits 1, and the launcher keeps its window open with the log location. Success exits 0. A cancelled run never writes the "packages installed" stamp. The base-install progress view has no Cancel button.
- **Stop setup?** (v0.7.2 Phase 6): answering **No** keeps whatever is running going and launches nothing (ACT72-038). Closing during the base install asks the same question; **Yes** ends the running pip and everything it started, starts no later step, and closes the window once setup's worker has reported; the exit is 1 and the log says setup finishes the next time the app is started with Setup_and_Run (ACT72-039).
- **One operation (v0.8.2 Phase 9B-1F, developer qualification only):** `request_setup_stop(only=, record=)` can be limited to the pip process its caller observed; one registered in its place is never ended (the stop still stands: no later step starts), and the caller is told what was found and what ending its tree reported. Every existing caller passes nothing and behaves as before. On Windows a scoped stop attempts to terminate the observed operation through its held handle with `SCOPED_STOP_EXIT_CODE`. The independent review found that the subsequent descendant handling still requires operation-owned containment. The qualification check also requires independent Job Object retirement evidence.
- **Differences:** the TTS tool's Install & Continue window cancels on close without asking.
- **macOS (v0.8.x P1A):** setup's children are owned (`child_ownership.py`): pip and its build backends, `-m venv` and the probes lead their own process groups and end through a lifeline when setup ends however it ends (a crash, SIGKILL or a closed Terminal window included); external programs run inside a guardian's group; a guardian that dies on its own makes its programs stop and report a failure. "Stop setup?" ends pip's whole group, identity-checked. Since v0.8.x P5-A, `end_led_group` ends a group whose leader has exited, only while that group's id is proved to be the leader's own (unreaped, under the `Popen`'s waitpid lock, same start time); the optional-voices worker uses it (`ACT.SETUP.OPTIONAL-VOICES`). Since v0.8.x P5-B the first-run window owns the optional-voices workers it starts, as the app window does: before the panel's first check, setup becomes their owner (`bootstrap.own_optional_setup`), so each worker starts on setup's lifeline in a process group of its own, and the pip and engine probes it starts are on the worker's lifeline in groups of their own. Once the window has closed, nothing new starts; each run ends and reaps its own worker first (bounded by `OPTIONAL_SETUP_SETTLE_S`, 30 s; a step that ignores Cancel takes about 12 s), then the orderly end runs (`bootstrap.settle_optional_setup`). A forced Cancel, a time-out, closing the window, SIGKILL, a crash or Force Quit of setup leaves no worker, pip or pip helper of it running. Windows takes no new ownership (Job Objects). Since v0.8.x P5-C a pip or probe that exits normally is never reaped before its process group has been ended, whichever step started it (the base install's pip and probes, `-m venv` and offline pip through `Owner.run_python`; the optional-voices worker's pip and engine probes through `run_command`): its caller waits for its exit, not for the end of its output (`child_ownership.follow_lines`, `communicate_led`), ends its group the P5-A way, hands on the output already written and only then reaps it, so a build backend left in its group ends with it and one holding its output open no longer keeps setup waiting. "Stop setup?" never reaps pip: once pip has exited it still ends what pip left in its group, and the thread following pip reaps it. A group that could not be proved its own, or not confirmed ended, fails the step: never a success. The orderly end (`Owner.shutdown`) checks and signals a child only under its waitpid lock. Since v0.8.x P5-H-R1 a new guardian's wait to be ready holds only a lock of its own (one guardian is made at a time), not the owner's registry lock, so no other start or registry read waits on it; an external program is started in the guardian it was had for or, if that one was replaced meanwhile, has the new one (three tries, then a containment error, nothing started); a lost guardian's programs are ended after that lock is let go; the orderly end is looked at again by whichever thread gets to make a guardian, and a guardian that becomes ready after the orderly end began, or that a Cancel stopped waiting for, is ended, never kept; the orderly end waits (bounded) for a guardian being made and ends any still getting ready. A program whose registration fails is killed and never waited for by its caller: one that does not end at once is kept and killed and reaped by a thread of its own (and by the orderly end), never left running unowned. Since v0.8.x P5-I the owner keeps one ledger of every process it must still clean up (a start in progress, a registered program, a guardian getting ready, a program whose registration failed, a lost guardian's programs, one whose end is not confirmed), each until its end is confirmed: a wait, poll or signal that fails proves nothing and drops nothing. The ledger's lock is never held across a spawn, a wait or a signal, so a slow spawn holds up no other start, Cancel or registry read. Closing, a guardian's spawn and its adoption are decided on that one lock: nothing is admitted after closing began, and a spawn admitted before it is retired as soon as its process exists, never adopted. A guardian is adopted only once its identity is read (one that cannot be identified is ended, never kept alongside a new one), and is reaped only while no program is joining its group. A lost guardian's programs are all marked failed at the moment the loss is recorded -- by whoever sees it first -- and ended together under one shared deadline (SIGTERM, one grace, SIGKILL, confirmed within a second), never on the thread that noticed; a program whose group join failed because its guardian had died is started again in a new guardian (bounded). A setup program whose guardian is found gone once it has ended is a failure (`lost containment`), never a success. The orderly end measures every wait against one 5 s deadline and names, in setup's log, any process it could not confirm ended; such a process stays owned and is still ended.

### App-local Python (stage 0: uv's managed CPython)
`ACT.SETUP.APP-PYTHON`

- **Purpose:** give the app a known Python 3.12 of its own, inside its folder, so setup and repair never depend on or change the computer's Python.
- **How to reach it:** automatic. On first run, on every launch's repair route and before an environment repair, the launcher runs `scripts/shared/bootstrap_host.ps1`, which asks yes/no before any download.
- **States:** a working pinned uv and app Python are used as they are. If either is absent or broken, the download is offered. Declining exits 2 and changes nothing; failure exits 3. If PowerShell itself cannot run (v0.8.2 Phase 4, owner decision D-6), the launcher does the same with Windows' own `curl.exe`, `certutil` and `tar.exe` (`scripts/shared/bootstrap_host_fallback.cmd`, no PowerShell, no Python); it never falls back to a Python that happens to be on the computer.
- **Inputs and outputs (v0.8.2 Phase 4):** the pinned uv 0.13.10 ZIP and the pinned python-build-standalone CPython 3.12.15 (20261009) archive are downloaded to `files/temp/bootstrap` and checked against their pinned size and SHA-256 before use. uv is unpacked to `env/uv` (v0.9.0 P03-B; `files/runtime-data/uv` before) (its `uv.exe` checked against its own SHA-256); the Python archive is kept in `env/cache/mirror/20261009` and uv installs the interpreter from it, offline, using ACT's own download metadata (`scripts/shared/python-downloads.json`), into `env/python/cpython-3.12.15-windows-x86_64-none`, never registering it anywhere. The interpreter is accepted only after it runs at that place (the exact `sys.version`, ssl, venv, ensurepip and a real Tk root, its own path compared inside it so any folder name works), and stage 0 reports it to the launcher as a relative ASCII path. There is no installer, no administrator rights, no registry or PATH change. A moved or copied folder has uv's `cpython-3.12-...` minor-version link refreshed. Bootstrap's only base candidate is that interpreter (one resolver, `shared/app_python.py`), and it rejects one whose Tk cannot initialise.
- **Persistence:** uv, the kept archive and the app Python stay in `env/uv`, `env/cache/mirror` and `env/python` across repairs (v0.9.0 P03-B; the mirror sits beside uv's package cache `env/cache/uv`, never inside it, which uv's cache prune would empty; the earlier `files/runtime-data/uv` is left unused). The v0.7.0-v0.8.1 interpreter in `files/runtime-data/python` is never used, recognised as the app's, moved, changed or deleted (v0.9.0 P02-A: the resolver names only the managed Python; a copy carrying it is an earlier version's, and this version is installed in a new, empty folder).
- **Differences:** macOS (v0.8.x P1A) has the same layout: `bootstrap_host_macos.sh` downloads the pinned standalone CPython 3.12.15 `aarch64-apple-darwin` build (Aqua Tk 9.0.4), lists every archive member and refuses unsafe ones before extracting, checks the program's architecture with `/usr/bin/file` (`lipo` is a developer-tool shim), proves it under a watchdog, and (v0.8.2 Phase 4) installs it with the pinned uv into `env/python/cpython-3.12.15-macos-aarch64-none` (v0.9.0 P03-B), setting a copy that fails its proof aside instead of deleting it. Bootstrap uses that interpreter's `bin/python3.12`, named by stage 0 in a file, and nothing else.

### Install-folder depth check and eSpeak NG data path
`ACT.SETUP.LONG-PATHS`

- **Purpose:** stop a deeply nested extraction from producing a half-built install whose voice engines fail later with cryptic errors.
- **Behaviour:** setup and repair measure the app folder's path against a limit that depends on whether Windows long-path support is on. A folder that is too long is refused with the folder shown and a shorter example; nothing is installed and no Windows setting is changed. Separately, when eSpeak NG's bundled data path is too long for its fixed buffer (counted in the bytes it is given) or, on Windows, holds any character that is not ASCII (eSpeak NG opens it with ANSI calls there; since v0.8.2 Phase 6), the data is linked (never copied) under a short root it can open: the project's own runtime data, else this installation's own folder in the temporary folder of the app (`act-espeak-ng-<10 hex digits>`; a local-engine worker, whose own temporary folder goes with it, is told the app's in `ACT_APP_TEMP_DIR` since v0.8.2 Phase 8, so two copies of the app never re-point each other's link; v0.8.2 Phase 6 macOS acceptance). A link already there is kept only when it leads to this installation's data; one left by a moved or deleted installation is replaced (the link alone), and a real folder in its place is never touched. An installation that already fits is left alone, and when no short root can be used the error says so.

### Optional Windows long paths, with consent, and the proof that they work
`ACT.SETUP.LONG-PATHS.ENABLE`

- **Purpose:** where the app's folder is too deep for Windows as it comes but would fit with "Enable Win32 long paths" on, give the person the choice, and never treat the registry value as proof.
- **How to reach it:** automatic, in the first-run setup window (`shared/long_paths.py`, shown by `bootstrap.run_with_gui`). When the app itself is too deep (88 to 123 characters with long paths off) the path-length page is shown instead of the welcome page. When only OmniVoice is too deep (84 to 87) it is shown once OmniVoice is ticked and Begin Setup is pressed, with **Continue without OmniVoice**.
- **Choices:** **A. Close - I will move the app** (recommended; nothing changes) and **B. Switch on Windows long paths...** The page says the change is for the whole computer, needs an administrator's approval and may need a restart. A folder too long even with long paths (over 123; over 119 for OmniVoice) is never offered the change: the depth check refuses it and says that switching long paths on would not be enough.
- **The change:** only on that button. Windows' own `reg.exe`, found through the system directory Windows reports, is started through Windows' consent prompt with one constant command line that sets `HKLM\SYSTEM\CurrentControlSet\Control\FileSystem\LongPathsEnabled` to 1. Setup stays unelevated; nothing of the app runs elevated; nothing can be passed into the command. The value is read (read only) before and after.
- **States and failures:** already on (nothing run); prompt declined or closed; no administrator or elevation blocked by policy; the registry tool failing; the value put back (a managed computer). Each is a sentence on the page, nothing is retried, nothing else is changed, and both choices stay open.
- **Proof:** a fresh process of the app's base Python must report long paths, write and read a file, install a generated package with pip and load a native library at the installation's real depth, inside its own `files/runtime-data/long-path-check-<id>` folder (removed afterwards; the only thing it deletes). Setup and repair run this before touching anything whenever the folder needs long paths. On success after a change, setup starts again in a new process (Windows applies the setting per process) and passes the same depth check. If the value reads on but new processes do not have it, the answer is "restart Windows" and nothing is installed.
- **Manual way:** README, "Important: Windows Installation Path Length" (Group Policy and the registry value; no script).
- **Not exercised for real:** the elevated write itself. HOME-PC has long paths on and its setting is never changed by tests; every test injects the elevated runner.

### The uv-locked base project and the repair cache
`ACT.SETUP.DEPENDENCY-LOCK`

- **Purpose:** every install and repair produces the same verified packages, reusing package files already kept on the computer (v0.9.0 P02-B: a cache, not a requirement; an install or repair may need the internet and asks first).
- **Behaviour (v0.8.2 Phase 4):** the base environment is installed only by `uv sync --locked` of `env/pyproject.toml` and `env/uv.lock` (the repository root until v0.9.0 P03-A), one lock for Windows x86-64 and Apple Silicon macOS (a parity translation of the v0.8.1 hash locks: the same releases and the same SHA-256s; pytest moved to the `dev` group, whose one pin is the gate's), with the pinned uv on exactly the managed CPython 3.12.15, an explicit user or dev profile (`environment-profile.json`; never inferred), link mode copy on Windows and clone on macOS (never a hard link), and bytecode compiled at install. Every uv call goes through `scripts/shared/uv_runner.py`, which drops inherited `UV_`/`PIP_`/`PYTHON*`/`SSL_CERT_` and activation settings, keeps uv's cache (`env/cache/uv` since v0.9.0 P03-B), Python downloads and scratch inside the app folder, and refuses any target but `.venv` or an engine environment under `.venv-engines`. v0.9.0 P02-B retired the mandatory offline trial: the person is asked first (once per process, on the main thread; first-run setup's Begin is that consent; a repair asks before it touches a package or sets anything aside), and then one locked sync runs that reuses every file the cache holds and downloads only the rest. A healthy environment is never synced at launch. v0.8.2 Phase 6 retired `scripts/requirements.txt`, its two v0.8.1 hash locks and their generator: each project's `pyproject.toml` and `uv.lock` are the only package list, `files/tests/test_dependency_locks.py` pins what every lock installs (count and digest per platform) and keeps every engine package out of the base, and the app reads versions, files and download sizes from the locks itself (`shared/engine_env.py`). Changing a package: `scripts/README.md`.
- **Failure and retry:** a no, or no one to ask, runs and downloads nothing, and says so. A failed sync is reported as one, never retried or read as a reason to go online (v0.9.0 P02-B retired `uv_runner.OFFLINE_MISSING_MARKERS`, uv's "not in the cache" output read as that gate). A package whose kept files are themselves damaged is fetched again only with consent, and only after its cache entries are removed (`uv cache clean <package>`: a revalidation alone reinstalls the same damaged unpacked files, found in the Phase 4 cache-damage scenario); a no removes and downloads nothing, and a file that still fails is refused and nothing is recorded. The cache is tidied (`uv cache prune`) only after a real successful sync.
- **Persistence:** the repair cache survives environment rebuilds, so a rebuild usually downloads little or nothing; it is an efficiency, and offline repair is not guaranteed (a file it does not hold is downloaded, with consent). v0.8.1's `python-packages` store and `pip-cache` are no longer used, and the app never deletes them (v0.9.0 P02-A retired Remove Earlier-Version Files…, which offered them).

### English sentence data for the Edge voices
`ACT.SETUP.SENTENCE-DATA`

- **Purpose:** supply the sentence splitter the Edge voices need, verified and kept in the app folder.
- **How to reach it:** first-run step 5. The wizard's intro discloses the size and source before Begin Setup. Otherwise, a TTS Edge conversion that needs the data asks before downloading it.
- **Behaviour:** one pinned NLTK data commit is used. The archive and every installed file are checked against pinned SHA-256s and installed into `files/runtime-data/nltk_data` with one rename. Anything that does not match installs nothing. NLTK searches only that folder, never the user's profile. A failed fetch during setup is not fatal. Answering No in the TTS prompt starts nothing and downloads nothing.
- **macOS (v0.8.x P2):** the missing-data message and the download question name the folder as `files/runtime-data/nltk_data`; Windows keeps `files\runtime-data\nltk_data` word for word.

### Optional voices: review, consent and install
`ACT.SETUP.OPTIONAL-VOICES`

- **Purpose:** the one consented route for installing the optional local voices (Kokoro and, since v0.8.0, OmniVoice) and their models. A request naming a setup component of the removed Qwen3-TTS (v0.9.0 P01-C) or Chatterbox Turbo (P01-D) engines is refused before anything is downloaded, with a message saying those voices are no longer part of this app.
- **How to reach it:** after the first-run base install, for the voices ticked in the wizard. The TTS tool's Install & Continue embeds the same panel.
- **States:** checking (Cancel) -> review (Skip, or Install Selected Components) or "nothing needs to be installed" (Continue) -> installing (Cancel) -> installed (Continue) or failed (Continue without them, or Try again). Choices that cannot be installed now are listed with the reason.
- **Rules:** a read-only plan is made and shown in full first; nothing is downloaded before the person presses Install Selected Components. That click creates exactly one consent, whose terms match what the worker derives from the plan that was shown. A second click does nothing, and Install is never the Enter-key default. Skip, Cancel and closing download nothing and keep what already works. Try again makes a new plan and needs a new confirmation.
- **Inputs and outputs:** each request and result is a versioned JSON file in `files/runtime-data/optional-setup/<request>/`. The worker runs only in the app's `.venv` (`python -E -s -m tts.optional_setup_worker`) and only if its whole process tree can be contained. A timed-out worker and its children are ended. Each request gets one terminal result, published once.
- **macOS interpreter link (v0.8.x P4C remediation):** `python -m venv` makes `.venv/bin/python` a symlink on a Mac. The launch, the worker's check on itself and the spaCy pip step accept that one link only when the whole chain is this copy's own. Each link sits in `.venv/bin` or beside the bundled Python, with a name `-m venv` gives it, and the chain ends at this copy's own base interpreter (v0.8.2 Phase 4: uv's managed `env/python/<key>/bin/python3.12` (v0.9.0 P03-B), or the legacy `files/runtime-data/python/bin/python3.12` while `.venv` still runs on it; a uv-built `pyvenv.cfg` must name exactly that folder as `home`). No folder on the way is a link. `pyvenv.cfg` names this copy, isolation and CPython 3.12. Every member is this account's, and the folders and files holding the chain cannot be changed by other accounts. Another copy's Python, a moved environment, a loop, a broken or redirected link and a tampered `pyvenv.cfg` are refused. Windows keeps its rule unchanged: no link anywhere. Before this, no Mac could plan or install an optional voice from the app. Since v0.8.x P5-A, `pyvenv.cfg` must also carry `executable`, and both `home` and `executable` must be absolute, with `executable` naming exactly this copy's own `python3.12` (CPython 3.12's `venv` always writes it so).
- **macOS worker end (v0.8.x P5-A):** the worker leads its own process group and is never reaped before that group is ended. Its exit is watched without reaping it, so its id, which is also the group's id, stays reserved; the group is SIGKILLed only while that id is proved to be the worker's (the `Popen`'s waitpid lock held, not yet reaped, same kernel start time), and the kernel then confirms no member is left; only then is the worker reaped. So a grandchild left by a worker that exited normally, crashed or obeyed a Cancel ends with the run, as Cancel and time-out already ended it. A group whose id cannot be proved the worker's is never signalled; the run records why. The worker's own valid result stands only when the kernel confirmed its group empty; one that exits without a result is a failure. Since v0.8.x P5-A-R1, a run whose group was not confirmed empty is never a success, a clean Cancel or a plain time-out: it fails as `containment-unproved` (the id could not be proved the worker's, nothing was signalled) or `containment-incomplete` (signalled, but a member still answered at the 15 s bound, the signal was refused, or the platform cannot tell). The text keeps what the run would otherwise have said, `verified` keeps what the worker proved working, the worker's own result file is never replaced, and `result()` always judges the group first. Windows keeps its Job Object path unchanged. Not reached: a descendant that leaves the group itself (`setsid`). Since v0.8.x P5-B the first-run window is an owner too (`ACT.SETUP.FIRST-RUN.CANCEL`): the gap found in P5-A, where a forced Cancel or time-out from that window ended the worker's group but not the pip and probes it started, is closed, and the window's close, SIGKILL, a crash or Force Quit of setup end them as well. Since v0.8.x P5-C the inherited gap where a pip or probe that exited normally after starting a helper in its own process group was reaped without that group being ended (both windows alike) is closed: `run_command` follows it to its exit, ends its group, then reaps it, and a group it cannot prove or confirm ended is a `SetupError`, which the worker reports as a failed install, never a success.
- **Phase 9 verification:** The routine tests exercise a disposable copy's managed interpreter and the normal-exit and unconfirmed retirement paths for first-run and in-app optional workers. The separate native first-run force-quit test remains blocked. [Independent review](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-review-revision-39)
- **Install log (v0.7.2 Phase 6, ACT72-059):** it follows new steps while its reader is at the bottom and keeps a reader who scrolled up (wheel or scrollbar) where they are.
- **Licence terms (v0.8.0):** when OmniVoice is chosen and something will be installed or repaired for it, the review text carries its licence and hardware terms (Apache-2.0 code, CC-BY-NC non-commercial weights, the audio tokenizer's Boson Higgs Audio 2 Community License and its attribution) before Install, and a **View licence terms** button opens a read-only window with one button per licence text at its pinned revision and a Close button. Opening or closing it is never a consent. The OmniVoice install itself is described in the TTS map.
- **Differences:** the first-run wizard asks "Stop setup?" on close (see the cancel gap above); Install & Continue cancels on close.

### Launch from Setup_and_Run
`ACT.SETUP.LAUNCH`

- **Purpose:** the everyday start.
- **How to reach it:** double-click `Setup_and_Run-audiobook-creation-tool.bat`.
- **Behaviour:** with a `.venv` present, the launcher asks `bootstrap.py --venv-check`, run on the app's own managed Python, never on `.venv`'s interpreter (v0.9.0 P02-B-R1). Since v0.9.0 P02-B-R2 that Python is exactly `files\runtime-data\uv\python\cpython-3.12.15-windows-x86_64-none\python.exe` (never a wildcard: another patch release beside it is never chosen), used only after cmd has checked that no folder on the way to it, nor it or its uv `BUILD` stamp, is a link (`%~a`; no PowerShell on a healthy launch) and that the stamp names the pinned build; a link on the way stops the launcher with a message and nothing changed, and a missing or other build takes the repair route, which starts by preparing it. Before stage 0 the places it writes (`files\temp\bootstrap`, `files\runtime-data\uv`, its `mirror`, `t`, `home` and `python` folders, `files\runtime-data\uvc`) are checked the same way, and both stage-0 helpers refuse to work through a link. bootstrap answers "repair" when that Python's `sys.version` is not the pinned build's. Exit 0 runs `bootstrap.py --launch-only` on that same managed `python.exe` (never `pythonw.exe`: Smart App Control blocks that unsigned launcher, WinError 4551; never `.venv`'s since P02-B-R2: bootstrap starts the window on `.venv`'s interpreter only once its record allows it), which starts the same command again with a hidden console (`CREATE_NO_WINDOW`) and returns at once, so the batch window closes and no console stays open; if that hidden process cannot be started the launch says so and the batch file reports it. Any other exit takes the repair route. The launch then runs a bounded self-heal (environment, packages, FFmpeg, Kokoro), never the full first-run install. Repairs run behind a small progress window whose live log follows new lines at the bottom and keeps a reader who scrolled up in place (v0.7.2 Phase 6, ACT72-059). The launcher window then starts with its output captured in `files/runtime-data/logs/launch_<date>.log`, and if it exits with an error within 1.5 s the launch is reported as failed. Problems that could not be fixed are collected into exactly one "Some features are unavailable" warning, shown only after the app window exists. An environment too broken to carry the app still reports before any window. A leftover pre-v0.6.7 `scripts/Universal` folder is reported once in the launcher's status bar and never deleted. The model cache (`HF_HOME`) points inside `files/runtime-data/models/huggingface`.
- **Early crash (v0.7.2 Phase 8, ACT72-055):** checked with real child processes started by `launch_gui`'s own call: a window that dies inside the 1.5 s grace is a failed launch that quotes the last 25 lines it wrote; one still running, or one that closed cleanly, is not.
- **A log folder it cannot write (v0.8.2 Phase 8):** making the log folder and opening the launch log are both inside the launch's `try`, so an app folder that cannot be written to still starts the window, which then says why it cannot run (`ACT.LAUNCHER.STARTUP`); a failed start names the launch log only when that file exists.
- **Differences:** Windows asks `--venv-check` first because it cannot wait for the detached launch; macOS runs `--launch-only` in the foreground and reads the same exit codes. Since v0.9.0 P02-B-R2 the macOS `.command` never executes `.venv/bin/python`: it runs `--launch-only`, and the Terminal-closing helper `close_terminal.py`, on exactly `env/python/cpython-3.12.15-macos-aarch64-none/bin/python3.12` (v0.9.0 P03-B), after `[ -L ]` checks of every folder on the way and of its `BUILD` stamp; a `.venv/bin/python` in any form (a dangling link included) sends the launch to bootstrap, and 126/127 (that Python cannot run) take the repair route. Native macOS verification of the launcher and stage 0: NOT RUN (checked by `bash -n` and text tests on Windows).

### Environment health assessment
`ACT.SETUP.VENV-HEALTH`

- **Purpose:** decide quickly, without installing anything, whether `.venv` can carry the app.
- **States:**
  - **Healthy.**
  - **Degraded** (launch with limits): Python outside 3.11 to 3.12 or Tk not starting, when no better Python is available; or no display.
  - **Repairable** (exit 3): the interpreter does not run; no ssl; incompatible Python or broken Tk when a better base exists; a repair was requested; a package is damaged (a file missing or changed against its RECORD, or its RECORD missing).
  - **Not this app's** (exit 3, and the repair it hands over to refuses with nothing changed): since v0.9.0 P02-B-R2 any `.venv` that this copy's ownership record (`files/runtime-data/base-environment.json`) does not name by its directory identity -- an earlier version's, another program's, a copied or substituted folder (a byte-for-byte copy of this copy's own included), an empty folder, a link -- whatever its `pyvenv.cfg`, uv or Python version, receipt or imports say (`UNRECORDED_ENVIRONMENT_DETAIL`); a record naming another installation folder means the app was moved or copied (`MOVED_INSTALLATION_DETAIL`); a record that cannot be trusted (unreadable, any field malformed or of another type, nested deeper than the reader takes, oversized, reached through a link) refuses everything (`OWNERSHIP_RECORD_DETAIL`), never an error. The record is never written through a link: its two folders are judged before each is made, one at a time, and all again just before the rename that publishes it (native macOS checkpoint). Nothing existing is ever adopted (the canonical development checkout's own `.venv` included). Judged from the record before anything in it runs. The refusal's advice is a fresh installation in a new, empty folder, never deleting the folder.
  - **This app's but not runnable as it is** (`interpreter-ineligible`, exit 3, rebuilt): its `pyvenv.cfg` names another `home`, this copy's managed Python is missing or reached through a link, or its interpreter is reached through a link (a `Scripts` junction), is not the file this copy's uv made (Windows, by its recorded id, size and time) or not uv's link to this copy's own `python3.12` (macOS). Never run.
  - **This app's, made by another uv** (`tools-changed`): still launches if its rebuild is declined; rebuilt through the transaction, never synced in place.
  - **Absent.**
- **Behaviour:** a healthy check costs one subprocess. Anything that cannot be read counts as not proven, never as healthy.

### Automatic environment rebuild
`ACT.SETUP.VENV-REPAIR`

- **Purpose:** recover a damaged or outdated `.venv` without anyone deleting anything by hand.
- **How to reach it:** automatic when the health check says repairable. The launcher prints "repairing the app environment", prepares the app's Python and runs `--repair-venv` from it, never from the venv being replaced.
- **Behaviour:** v0.8.2 Phase 4: package damage in a uv environment on the exact managed Python is first repaired in place (the damaged distributions reinstalled, reusing the repair cache, then the RECORD and import proof); only if that does not make it whole, and for every other reason, is the environment rebuilt. The rebuild is uv's (`uv venv` on the managed Python, then the locked sync through the repair cache); uv never syncs an environment it could recreate. v0.9.0 P02-B: a repair asks before it may download -- before any package is touched or anything is set aside -- and a no downloads nothing and says so (`DOWNLOAD_DECLINED`); if, before asking, it finished an earlier repair that had stopped part-way (put a set-aside environment back, removed a leftover), the message says what it finished (`DOWNLOAD_DECLINED_AFTER_RECOVERY`, v0.9.0 P02-B-R1) instead of claiming nothing changed. The old `.venv` is renamed aside (`.venv.replaced`) and put back if the new one fails to build, install, import or launch. Since v0.9.0 P02-B-R2 every step is recorded first in the ownership record, by directory identity: the new environment is reserved empty (`.venv.candidate-<token>`), recorded, published at `.venv` and made there by the pinned uv, and its identity is checked again before every probe, sync, retry, restore and deletion (a folder put in its place is never run, accepted or deleted); first-run setup over an existing environment keeps it, too, until packages, files, imports and health have passed. Recovery acts only on a recorded transaction's folders (unknown `.venv.replaced`, `.venv.discarded` or reservation folders are kept, and a healthy launch beside them proceeds), checks `engines/` on both sides of every move and deletion, and reports a deletion it could finish only in part; a new replacement is refused while an unknown folder stands at the aside or discard name or an earlier transaction is unsettled. On Windows, a drive that cannot identify folders (not NTFS or ReFS) makes or changes no environment. v0.9.0 P02-A (fresh-install policy): nothing is carried between environments. A `.venv` that holds anything under `.venv/engines` (where v0.7.0-v0.8.1 kept voice engines), or that this app's uv did not build (pip or `venv` made it), or that nothing shows this app built (v0.9.0 P02-B: ownership is positive evidence only; since v0.9.0 P02-B-R2 that evidence is the ownership record alone -- the very folder this copy made, by its directory identity -- never `pyvenv.cfg`, uv's line, an empty folder or anything else about the folder, and it is judged before any interpreter in it runs), is never set aside, replaced or deleted: the repair and first-run setup refuse it with nothing changed and say this version is installed in a new, empty folder; an interrupted earlier repair with such folders in either environment is left exactly as it is. Recovery never deletes a `.venv` nothing shows this app built to restore an aside, never discards such an aside, and never deletes such a `.venv.discarded` (its name is not proof); since v0.9.0 P02-B-R1 a `.venv.replaced` that is a link or not this copy's own environment is never restored, discarded or run, and never decides anything about `.venv` (both are left as they are, and the log says so), and a rollback never deletes through a `.venv` or `pyvenv.cfg` that became a link, even inside the transaction that built it; every deletion removes `pyvenv.cfg` last, and what a deletion cut short leaves stays recorded (P02-B-R2) and is finished later. The independent engine environments beside it (`.venv-engines`, since v0.8.2 Phase 5A) are outside the repair and never touched by it, and a voice install and a repair still refuse each other whichever starts first. An interrupted repair is finished first on the next start. After a repair, the launch never asks for another one. If the repair failed but the kept environment still runs, the app opens with a notice and the repair is tried again next start; a repair refused because another install, repair or voice of this copy holds the environment says to start again once that has finished (only other failures suggest connecting to the internet).
- **Persistence:** settings, outputs, downloaded models and the separately installed voice engines are untouched.
- **When it cannot finish (v0.9.0 P02-C wording):** a failed repair whose previous environment cannot be put back says where that environment is kept and not to delete it; a set-aside environment that holds `engines/` and blocks a replacement is explained and left untouched.

### Environment receipt, import proof and launch-time package reconcile
`ACT.SETUP.REQUIREMENTS-STATE`

- **Purpose:** keep an existing installation in step with the packages a new release needs, and catch packages that went missing or stopped importing.
- **Behaviour (v0.8.2 Phase 4):** the receipt (`.venv/.act-environment.json`) is withdrawn before anything is installed and written only after uv succeeded, every installed file matched its RECORD (a missing RECORD is damage) and every required module really imported. It records a hash of `pyproject.toml` and `uv.lock` (line endings normalised), the interpreter build, the profile and the health; a v0.8.1 `.requirements-state.json` is not a receipt. A change to any of them is reconciled once, in place, at launch, behind an "Updating the app's components…" window. The environment is never deleted for it and no model is downloaded. A package missing despite a current receipt is found by a cheap presence check and repaired ("Restoring the app's components…"). The real import proof is redone after 7 days or when the interpreter changes. Failures open the app anyway, add one line to the single notice, and are retried next start.
- **Persistence:** both records live inside `.venv`, so a rebuilt environment never inherits them.

### FFmpeg proof and health record
`ACT.SETUP.FFMPEG.HEALTH`

- **Purpose:** one answer to "which FFmpeg does this app use, and does it really run here?" for setup and for every tool.
- **Behaviour:** a usable FFmpeg is an ffmpeg and ffprobe pair from one folder, and it counts only after both actually run (bounded, hidden `-version` calls). The proven pair is pinned in `files/runtime-data/ffmpeg-state.json` and reused while both files are unchanged. A changed or deleted binary invalidates the pin. While the pin holds, a launch runs no other FFmpeg on the computer. Candidates are tried in this order: `files/bin`, the app's versioned builds, PATH, WinGet package folders, Homebrew. On a Mac (v0.8.x P1A, D3) only `files/bin` and the app's versioned builds are candidates, an earlier pin elsewhere is ignored, a binary whose Mach-O header is not arm64 is refused before it runs, and a pair counts only with the `aac_at` decoder. Another copy's `files/bin` is never used. The failure text says running the same launcher again will not help, and never suggests turning protection off.

### FFmpeg repair at setup and on every launch
`ACT.SETUP.FFMPEG.REPAIR`

- **Purpose:** a missing or broken FFmpeg fixes itself on the next ordinary start.
- **Behaviour:** first-run setup and every launch use the same repair. The order is the pinned pair on file, then the app's own verified build (Windows: Gyan 9.0.1; macOS: Riedl 9.0.1). Neither platform runs a package manager. Only a proved pin counts as ready; an installer's exit code never does. On a launch, the repair shows "Setting up the audio tools…" and may download the pinned build without a separate yes/no. If it fails (for example offline), the app opens in limited mode with one notice naming only the routes actually tried; Edge TTS still works. An FFmpeg problem never rebuilds the Python environment, and the launch after a successful repair does no work. In first-run setup, a failed FFmpeg step fails setup.
- **Note:** an older working note said a launch could detect a missing FFmpeg but never install one. The current source repairs it on launch, so that note is out of date.

### The app's own FFmpeg build (Windows)
`ACT.SETUP.FFMPEG.PORTABLE`

- **Purpose:** FFmpeg on Windows without installing anything on the computer. (v0.8.x P1A: a Mac has the same route, `ffmpeg_portable.acquire_macos`, which repeats proofs 1-7 against the adopted Riedl 9.0.1 arm64 build's recorded sizes, digests and signing identity on every install and repair; adopted 2026-11-15 for local qualification, owner listening and release acceptance pending; Homebrew is never used.)
- **Behaviour:** only the pinned download URL (Gyan FFmpeg 9.0.1) is used. The archive's SHA-256 is checked before anything is extracted, and every member is vetted first (no absolute paths, traversal, links or absurd sizes). The pair is proved in staging, moved with one rename into `files/bin/ffmpeg/<version>`, proved again there and only then pinned. Any failure before the pin leaves the previously working pair active, with nothing partial in the final place. An already-promoted build is adopted without a download.
- **Persistence:** the build stays until Clear Downloaded Data's "Portable binaries" item removes it.

### Launch-time Kokoro check and package self-heal
`ACT.SETUP.ENGINE-SELF-HEAL`

- **Purpose:** find a Kokoro install that will not run before the person reaches a Kokoro conversion.
- **Behaviour:** the proof imports Kokoro's synthesis chain offline and builds no model, so it never downloads weights or spaCy's model. Missing Kokoro weights are reported, not downloaded, and are not a failure.
- **States:**
  - **Healthy:** the result is remembered for 7 days.
  - **Broken:** one repair ("Repairing the Kokoro AI voice install…") through the one package installer. If the repair's proof still fails, it is not retried the same day.
  - **Unverified** (the proof could not finish): a notice and no repair.
  - **Blocked by Windows Application Control:** explained in plain words; reinstalling does not help.
  - **Not this copy's** (v0.9.0 P02-C): a Kokoro folder the engine record does not name is not run or repaired; the app opens and a notice says why and what to do.
- **Removed (v0.9.0 P01-D):** the launch no longer probes, repairs or moves Chatterbox Turbo. An earlier version's own Chatterbox environment (`.venv-engines/chatterbox`) and data are never used or changed; its packages inside an earlier base `.venv` stay there (v0.9.0 P02-A: such a pip-built `.venv` is an earlier version's and is never replaced).
- **Failure:** never blocks the launch; the single notice explains what is unavailable.

### Kokoro's spaCy English model from the kept wheel
`ACT.SETUP.SPACY-RESTORE`

- **Purpose:** keep Kokoro usable after an environment rebuild, with no new download or consent, when an earlier consented install kept the model's wheel. The kept wheel is a cache, not a requirement (v0.9.0 P02-B): without a valid one the voice setup's spaCy unit downloads the approved wheel with consent and verifies it (size and SHA-256) before uv sees it.
- **Behaviour:** since v0.8.2 Phase 5C the model lives in the Kokoro engine's own environment (`ACT.TTS.SETUP.KOKORO-ENVIRONMENT`), outside its lock: after every sync of that environment, if the kept wheel in `files/runtime-data/models/spacy` is exactly the approved size and SHA-256, the model is absent and spaCy is compatible, uv installs it offline (no index, no dependencies, hash enforced). A model of another version is never replaced. Otherwise nothing runs here, and Kokoro offers Install & Continue, whose spaCy unit acquires it. These offline, no-index, no-dependency, hash-enforced installs of one verified local file are an integrity safeguard, kept on purpose. The app's own `.venv` holds no spaCy, and its reconcile installs nothing for Kokoro.
- **Consented acquisition:** the optional-setup unit verifies Kokoro's interpreter ownership before wheel acquisition and under its runtime-use lock before uv. See `ACT.TTS.SETUP.KOKORO`.

### Engine lease
`ACT.SETUP.ENGINE-LEASE`

- **Purpose:** an environment repair or cleanup never moves or deletes a voice engine while it is being installed or used.
- **Behaviour:** before changing `.venv`, setup recovery and repair take the environment lease, in one order, or none: the common install lock `setup.lock` that every voice install and repair of this copy takes first (in `files/runtime-data/locks/` since v0.9.0 P01-E, one definition of its place that every holder resolves; `files/runtime-data/qwen3/` from v0.6.7 until then, where an earlier version's file is left untouched and no longer taken), then OmniVoice's `inference.lock` and `engine.lock` in `files/runtime-data/omnivoice/`. It is the same on every platform. (Until v0.9.0 P01-C the lease also took the removed Qwen3-TTS engine's own two locks.) A busy lock is an immediate refusal that says what is running and changes nothing. The lease is held through the whole replacement, including a rollback, and released even if the work fails. Locks held by a process that dies are released by the operating system. Another copy's GPU guard does not block this copy.

### Preferences: Repair App Environment
`ACT.SETUP.REPAIR`

- **Purpose:** an in-app way back from a damaged environment that keeps the separately installed voice engines.
- **How to reach it:** Preferences & Data, "Downloaded data" card, "Repair App Environment…".
- **Behaviour:** asks for confirmation first; declining changes nothing ("Repair cancelled. Nothing was changed."). Confirming writes one request file inside `.venv` and removes nothing; the running app and any conversion are left alone. On the next start, the health check reads it as "repair requested" and the ordinary rebuild runs. If the request cannot be written, the status line says so and tells the person to close the app and start it again with Setup_and_Run.
- **Differences:** unlike Clear Downloaded Data's environment item, this keeps the separately installed voice engines and needs no helper after the app exits. On Windows the confirmation says "Your audiobooks, settings, voice models and the installed voice engines are kept."
- **macOS (v0.8.x P4C):** the confirmation names the OmniVoice voice engine, the separately installed engine a Mac keeps.

### Preferences: Clear Downloaded Data
`ACT.SETUP.CLEAR-DOWNLOADED-DATA`

- **Purpose:** reclaim space used by downloaded data and rebuildable environments, safely and with an honest report.
- **How to reach it:** Preferences & Data, "Downloaded data" card, Clear Downloaded Data. A review dialog opens, then a confirmation, then the app closes.
- **States:** four rows: Private Python environment (`.venv`), Portable binaries (`files/bin`), Downloaded voice models (`files/runtime-data/models`) and Application logs (`files/runtime-data/logs`). Each is present (selectable), missing (disabled) or unavailable (disabled, with the reason). Sizes start as "calculating". Nothing is preselected, and Review stays disabled until a deliberate tick. The confirmation lists only the selected items, with Cancel as the default button.
- **Behaviour:** the request carries item ids only. A helper must acknowledge it (within 20 s) before the app closes. The helper runs on a Python that is not a virtual environment and lies outside everything the cleanup can remove; inside the app folder, only the app's own base Python qualifies (v0.8.2 Phase 4: uv's managed interpreter in `env/python` since v0.9.0 P03-B, or the legacy `files/runtime-data/python` while `.venv` still runs on it). If the helper cannot start or does not answer, the request is withdrawn, the app stays open and nothing changes. After the app exits, the helper removes exactly the selected items (`.venv` itself; the other three are emptied) and writes one result. The next launch shows that result once. A request older than 6 hours is never run. Settings, outputs, sources and config are never offered.
- **Persistence:** selections are never saved; the result record is retired once shown.
- **Native journey (v0.7.2 Phase 8, ACT72-055):** `setup.clear-downloaded-data` runs a disposable copy of the application: Preferences, the dialog and its confirmation by real clicks, the application closing itself, the real helper deleting exactly the three items ticked (the fourth, the code and a second installation beside it untouched), and the result shown once at the next launch.
- **Differences:** Reset Preferences is a separate control and never touches downloaded data.
- **macOS (v0.8.x P4C):** the same four items, targets and rules; the environment item names the OmniVoice voice engine where Windows says "the separately installed voice engines", and the models item says Kokoro's models are installed again through Install & Continue (OmniVoice's model, in `files/runtime-data/omnivoice`, is not part of it).
- **Native journey on macOS (v0.8.0 P5-E):** `setup.clear-downloaded-data` runs on a Mac through the in-process driver on a disposable copy in a Mac's layout. Before anything is launched, the copy's own code must name only the copy (every target, the maintenance folder, the helper script), the helper's interpreter must lie outside the copy and outside every cleanup target of the real checkout, and the only links must be the two seeded inside `.venv`; otherwise the scenario is BLOCKED. Then the same steps: the three items ticked, the confirmation in a Mac's words, the app closing itself (exit 0), the copy's own helper on the preflight's interpreter in a session of its own, exactly the ticked items removed (the links as links, their targets untouched), every other entry byte-identical, only the engine lease's three empty locks new (five before v0.9.0 P01-C), a bystander installation and the real checkout unchanged, the result shown once at the next launch, and no owned process left.

### Clear Downloaded Data target safety
`ACT.SETUP.CLEAR-DOWNLOADED-DATA.SAFETY`

- **Purpose:** the rules that stop the only code in the app that deletes from removing anything but the four listed items.
- **Behaviour:**
  - Each target is re-derived from its fixed id and checked again (inside the app folder, not protected, a real folder, not a link) immediately before removal.
  - A target swapped for a link is refused. A link inside a target is removed as a link and never followed.
  - A `.venv` holding a separately installed voice engine is refused and not offered.
  - `.venv` and the models folder are removed only while the helper holds the engine lease; if a voice install or repair, or OmniVoice, is busy they are left whole, with a message saying why.
  - Nothing is removed if the app does not exit in time.
  - The request is used up before the first deletion, so it can never run twice.
  - Outcomes are removed, missing, refused or failed (for example, a locked file). Refusals say nothing was removed and what to do.

### Application version identity
`ACT.SETUP.VERSION`

- `scripts/shared/version.py` holds the single version string. The release archive name uses it. A disagreeing `project.version` in `config.toml` is warned about and the code version wins.
- **Identity (v0.8.2 Phase 7):** `version.py`, `config.toml`, `env/pyproject.toml` (the root `pyproject.toml` until v0.9.0 P03-A) and its `env/uv.lock` say `0.8.2` (the lock change was metadata only: no dependency moved). `project.version` accepts `X.Y.Z` or `X.Y.Z+build`. The tag and archive name use `release.release_tag` (a build-metadata version such as D16's `0.8.0+macos.1` becomes `v0.8.0-macos.1`: GitHub rewrites `+` in asset names), and a build names its archives after the `version.py` of the commit it packages. VERSION 0.8.2 is not a tag or a release: none exists until the owner approves publication.

### Release packaging
`ACT.SETUP.PACKAGING`

- **Purpose:** defines what a person downloads. The packager runs only on the developer's checkout and is itself excluded from the archive, but its output is the shipped product.
- **Behaviour:** the Windows archive holds only the Windows launcher, `README.md`, `config.toml`, `LICENSE` (the complete, unmodified GNU GPL v3 text, tracked and pinned to LF; v0.8.0 macOS Revision 1; a root file git does not track is refused), `env/pyproject.toml` and `env/uv.lock` (v0.8.2 Phase 4, moved to `env/` by v0.9.0 P03-A: the base project uv syncs, byte for byte as committed), the git-tracked `scripts/` tree (since v0.8.2 Phase 5B-5D with each engine's own uv project, `pyproject.toml` and `uv.lock` under `env/projects/kokoro` and `env/projects/omnivoice` (v0.9.0 P03-A; earlier `scripts/tts/engines/<engine>`) (and `chatterbox` until v0.9.0 P01-D), OmniVoice's beside its model-integrity manifest, byte for byte; a missing or untracked one refuses the build) and exactly 6 named reference WAVs from `files/Cloned-Voice-Uploads/OmniVoice/` (the one cloned engine left; 18 with Qwen3's and Chatterbox Turbo's own six from v0.8.0 until v0.9.0 P01-C, 12 until P01-D). Developer-only entry points, the verification gate, development trees, environments, caches and runtime data never ship. The ordinary build produces the Windows and macOS archives (one shared source since v0.8.1).
- **Committed tree, deterministic (v0.8.2 Phase 7):** one commit, HEAD resolved once, is packaged from Git itself: every member is that commit's blob, never a working-tree file, so a CRLF checkout and an LF one give the same bytes (the old "build from a clean LF checkout" rule is gone; on Git for Windows `core.autocrlf=false` alone still wrote CRLF for `text=auto` files, because `core.eol` defaults to native). The one transformation is the checkout form `.gitattributes` declares for `*.bat`/`*.cmd` (`text eol=crlf`). Members are written in a fixed order with one fixed timestamp (1980-02-01), Unix modes (0755 for the launchers and Git-executable files, 0644 otherwise), DEFLATE level 9, UTF-8 names and no directory entries, extra fields or comment: the same commit on the same Python and zlib gives byte-identical archives (other zlib versions may compress differently; the manifest records the toolchain). A committed link, submodule, unsafe or colliding name (compared component by component as APFS and NTFS see names: the same file twice, a file where another member needs a folder of that name, or one folder spelled two ways; v0.8.2 Phase 7 macOS), missing required file, lock or version, or anything under `scripts/` that must never ship stops the build; a dirty packaged scope is refused.
- **Candidates and promotion (v0.8.2 Phase 7):** `release.py build` (the default) writes both archives into `dist/candidates/.building-*`, checks every member against the commit, writes `manifest.json` (commit, tree, version, names, sizes, SHA-256, member counts, ZIP settings, toolchain) and renames the folder to `dist/candidates/<tag>-<commit[:12]>` in one step. `release.py promote <candidate> --commit <sha>` checks that folder against its manifest and renames it whole to `dist/AudiobookTool-<tag>/`: both archives or neither, exactly the qualified bytes. Nothing in `dist/` is overwritten or deleted (an existing candidate, release folder or same-version archive refuses the step, and the publishing rename itself refuses any destination that appears after the check, an empty folder included: Windows' rename, `renamex_np` with `RENAME_EXCL` on macOS, refused on any other platform; v0.8.2 Phase 7 macOS); an interrupted build leaves only a `.building-*` folder, an interrupted promotion leaves the candidate complete. Historical archives and the stale `dist/SHA256SUMS.txt` at the root of `dist/` are never touched.
- **Source ZIP (v0.8.2 Phase 7):** a GitHub source ZIP is `git archive` output: every runtime file, no `.git`, the `.command` and the macOS stage-0 script recorded 0755, the `.bat` in CRLF. A real browser-downloaded source ZIP of `5859c86` matched a local `git archive` of it member for member. The application finds its own folder where it was extracted and never runs Git; whether a Mac's extractor keeps the launcher's executable bit is a native macOS check.

### macOS launcher
`ACT.SETUP.MACOS-LAUNCH`

- **Purpose:** the macOS counterpart of the Windows launcher. Shipped in the macOS revision `0.8.0+macos.1` (D16); its publication waits for the owner's approval.
- **Behaviour:**
  - Without its `scripts/` folder beside it (Gatekeeper App Translocation, or the `.command` copied out on its own), it explains how to move the folder and keeps the window open.
  - With a runnable `.venv`, it runs `--launch-only` in the foreground. A detached helper (`close_terminal.py`) then closes the Terminal window without the "terminate running processes" prompt.
  - Exit 3, or a present but unrunnable interpreter, takes the repair route. A `.venv/bin/python` link that leads nowhere counts as present: uv links it to the app Python's absolute path, so after the folder is moved or copied it dangles, and the moved copy is repaired rather than set up from scratch (v0.8.2 Phase 4 macOS acceptance).
  - First run and repair (v0.8.x P1A, owner decisions D1/D2; v0.8.2 Phase 4): it runs stage 0, `scripts/shared/bootstrap_host_macos.sh` (bash 3.2), which proves or, with consent, downloads and verifies the pinned uv and the app's own Python archive and installs it with uv into `env/python` (v0.9.0 P03-B), writes that interpreter's path to `files/temp/bootstrap/selected-python.txt`, and then runs setup on it. It never looks for a Python on PATH, never runs Homebrew and never asks for the Mac login password; there is no headless fallback.
- **Cancel (v0.8.2 Phase 8, owner-approved):** exit 2 from the first-run window has its own branch, as on Windows: "Setup cancelled. The app and its voices were not installed.", the app's own Python stays, no log folder is named, and the status stays 2 (Windows' `.bat` closes with 0). Until then a cancelled setup was reported as "did not complete successfully (exit code 2)" with a pointer to a log folder that did not exist yet.

### Optional-setup v3 foundations (retired in v0.8.2 Phase 6)

The groundwork for a v3 optional-setup protocol (consent and wire codecs, the exchange folder, supervision, the Tk harness, the artifact store, transfer ledger and resource budget) had no production caller since the uv installers of Phase 5A-5D. The owner approved its retirement in Phase 6: the modules, their suites and their five features are gone. The guarded `v3-planning` group keeps its name as a stable selector for `test_p05b_isolation.py`.

### Intentional differences from other tools

- Setup has no per-tool job controls. The base install has no Cancel button. The optional-voices panel has its own Cancel, Skip and Try again.
- Recoverable launch problems are never shown as separate dialogs: they are collected and shown once, after the app window exists.
- The launch may download the app's own FFmpeg build behind a progress window without a separate yes/no. Optional voice models are downloaded only after the explicit Install Selected Components click.
- Clear Downloaded Data acts only after the app exits, through a separate helper running outside `.venv`. Every other destructive action in the app runs in-process.
- Windows installs nothing on the computer. macOS may install Homebrew and Homebrew packages.

### Not verified here

- A genuinely fresh Windows install and repair: first run with no assets, offline reuse, and recovery after controlled damage to a disposable copy. The `fresh-windows` qualification that held it was retired in v0.9.0 P01-A; a native check of an extracted copy owes it before the v0.9.0 release (plan P03-D, P08, P09; ACT72-082). Windows 11 evidence does not cover Windows 10.
- Real local-engine health and installs (Kokoro, OmniVoice) through the optional-voices panel: owed by the same native check (the `optional-engines` qualification was retired in P01-A).
- The real first-run window and the launch progress and warning windows, driven by real input: no native journey covers them.
- Display scaling other than 100% for the first-run window and the review panel: an owner check.
- Native macOS (the `.command`, Homebrew routes, Terminal auto-close): not run.
- Real network behaviour of the stage-0 Python download, the FFmpeg build download and the sentence-data download against their live hosts.
