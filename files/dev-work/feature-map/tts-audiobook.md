# TTS Audiobook

Part of the ACT feature map (`README.md`). Written in v0.7.2 Phase 4 from the source, the live widget trees of a running instance, the registered journeys and the existing tests. Each feature is named by its stable id; how it is verified (exact tests, journeys, qualification, owner checks and planned gaps) lives only in `files/dev-work/verification-gate/coverage.json`. A "known gap" below names an open issue in that file's ledger. Nothing here claims a feature passed: a run's `coverage-report.md` says what it satisfied.

## TTS Audiobook (core)

The TTS Audiobook tool turns PDF and TXT files into one MP3 per file. The person builds a single queue (Sources),
chooses a voice, bitrate and worker count (Voice & Audio), and presses Start (Output & Run); progress, failures and the
engines' own output appear in Activity. Each run writes into its own numbered folder under
`TTS-Audiobook-Outputs`. A file added directly is narrated by the Edge chapter engine and lands flat; a file found under
an added folder is narrated by the Edge chunked route and mirrors its folder. Kokoro, Chatterbox, Qwen3 and (v0.8.0)
OmniVoice voices use the same run, queue and output rules, with their own synthesis (described in the tts-engines section). The panel lives in
`scripts/tts/epub2tts_gui.py` (`TtsPanel`, `_RunContext`, `RunPublisher`); the Edge routes in
`scripts/tts/epub2tts_edge/` and `scripts/tts/batch_convert.py`; run safety in `publication.py`, `worker_limits.py`,
`disk_assembly.py`, `ffmpeg_watch.py`, `edge_requests.py` and `edge_failures.py`; naming in `output_names.py`; text in
`pdf_extractor.py` and `scripts/tts/speech/`; the voice list in `voice_registry.py`.

### Import PDF and TXT sources into the one queue
`ACT.TTS.IMPORT`

- **Purpose:** build the one queue a run converts, through the shared importer.
- **How to reach it:** Sources section: Add Files..., Add Folder..., Move Up, Move Down, Remove, Clear All; options
  Include subfolders (on), Include hidden folders (off), Allow duplicate files (off), and the PDF document / Text file
  type boxes; Cancel Import while a folder scan runs.
- **States:** queue editing locks during a run; Cancel Import stays live and only stops a scan.
- **Inputs/outputs:** .pdf and .txt only (EPUB was retired). A very broad folder (a drive or the home folder) is
  confirmed before scanning; a large result is confirmed before it is added.
- **Failure/cancel:** a cancelled dialog, a declined confirmation or a cancelled scan adds nothing. Removing or clearing
  never touches files on disk. Import cancel and conversion cancel never affect each other.
- **Persistence:** the queue is not saved. Add Files and Add Folder open in one remembered folder (v0.8.1, `tts.input_dir`), remembered only once the import commits (Cancel, or a refused, empty or declined selection, leaves it); a folder that is unreachable today opens the home folder and stays saved (v0.8.1).
- **Difference:** how a file was added (directly or by folder) decides which Edge route narrates it.

### Choose a voice; registered is not the same as available
`ACT.TTS.VOICE`

- **Purpose:** one dropdown for all 34 voices (5 Edge, 9 Kokoro, 6 Chatterbox, 8 Qwen3 and, appended in their own group
  in v0.8.0, 6 OmniVoice), with an honest answer about whether the chosen one can run on this computer.
- **How to reach it:** Voice dropdown in Voice & Audio. It starts on "Edge Male - Steffan (en-US)".
- **States:** selecting a voice shows its engine line, the one speed or rate control its engine supports (Edge rate,
  Kokoro speed, or none), any notice, and a red status line when it cannot run here. Availability is asked again at
  Start.
- **Inputs/outputs:** a voice's identity is its engine plus voice id; the label is only shown and used in file names.
  A broken voice list refuses to load with a message naming the problem.
- **Failure:** a label that names no registered voice is refused ("Voice not recognised"); a voice that cannot run and
  cannot be installed is refused ("Voice unavailable"). Nothing falls back to another voice or engine.
- **Persistence:** the voice is never saved.
- **macOS (v0.8.x P4C):** the dropdown lists the 20 voices a Mac offers (Edge 5, Kokoro 9, OmniVoice 6) under
  their three engines' headings; Chatterbox Turbo and Qwen3 are not listed. A restored or imported Chatterbox or
  Qwen3 selection becomes Steffan and the log says so; Start refuses one ("Voice unavailable") (`ACT.TTS.ENGINE-POLICY`).

### MP3 bitrate
`ACT.TTS.BITRATE`

- **How to reach it:** MP3 bitrate dropdown: 128k, 192k (default), 320k.
- **Behaviour:** frozen per run and passed to every route (Edge direct, Edge folder, Kokoro, Chatterbox, Qwen3).
- **Persistence:** not saved; each panel build starts at 192k.
- Every voice makes 24 kHz speech (measured on real output of each engine), where an MP3 can be at most 160 kbit/s:
  192k and 320k are written at 160k, and the run's Summary says so at Start; nothing is resampled (ACT72-021,
  fixed in v0.7.2 Phase 6).

### File workers: requested versus effective
`ACT.TTS.WORKERS`

- **Purpose:** convert several Edge files at once where the machine and the service allow.
- **How to reach it:** File workers (requested), 1 to 100, default 2.
- **Behaviour:** one worker owns one whole file. The run uses the smallest of: the request, the number of queued files,
  the engine's limit (Kokoro, Chatterbox and Qwen3: one file at a time), the Edge service ceiling of 32, the number of
  logical processors, and what free memory fits for the queued files' estimated sizes. The Detailed log always says
  "Requested workers: N | Effective workers: M" and, when lower, why.
- **Failure:** a file that cannot be sized is counted as nothing and the log says so; sizing never fails a run.
- **Persistence:** not saved.

### Edge speech rate for folder-imported files
`ACT.TTS.EDGE-RATE`

- **How to reach it:** Edge speech rate field (shown only for Edge voices), with the hint "e.g. +0%, -10%".
- **Behaviour:** frozen per run and sent with every folder-route Edge request; directly added Edge files always use
  Edge's natural pace.
- **Persistence:** reset to the voice's preset (+0%) whenever a voice is selected.
- **Checked at Start (v0.7.2 Phase 5, ACT72-044):** a rate the Edge voices refuse (anything but a sign, a whole number
  and %, for example "10%") is refused with "Edge speech rate" before anything is frozen or reserved, whenever
  folder-imported files would send it; a queue of directly added files never uses it, so it is not judged there.
- Locked during a run, like every other option the run freezes (ACT72-014, fixed in v0.7.2 Phase 6).

### Numbered run folder and Open Output Folder
`ACT.TTS.OUTPUT-FOLDER`

- **How to reach it:** the read-only Output field and Open Output Folder in Output & Run; the base folder is changed in
  Preferences & Data.
- **Behaviour:** opening the panel, importing or switching tools creates nothing. A validated Start reserves exactly one
  numbered folder (TTS-Audiobook-N) for the whole queue and shows it. Open Output Folder shows this run's folder, or the
  tool's parent folder before any run.
- **Failure:** a folder that cannot be made is reported in an "Output folder" message.
- **Persistence:** only the shared output base.

### Skip MP3s already in this run
`ACT.TTS.RESUME`

- **How to reach it:** Skip MP3s already in this run, in Output & Run, ticked by default (labelled "Resume (skip existing MP3s)" until v0.7.2 Phase 6, ACT72-046).
- **Behaviour:** on a first attempt a folder-imported file whose planned MP3 already exists is skipped. It never applies
  to directly added files or to Retry Failed.
- Each first attempt writes into a newly reserved numbered folder, so in the app there is never an earlier output to skip,
  and a new run never continues an earlier one (no cross-run resume, by the owner's decision). The words now say only that
  (ACT72-046, v0.7.2 Phase 6); the command line's --resume is where skipping existing files matters. It locks during a run (ACT72-014, fixed in v0.7.2 Phase 6).

### Start a conversion run
`ACT.TTS.RUN`

- **How to reach it:** Start (the window's default button).
- **Behaviour:** an empty queue warns "Missing input". Otherwise every setting the run uses is frozen at that moment
  (queue, voice identity and label, bitrate, workers, rate, Resume, Overwrite, the voice's pauses, speech preparation);
  changing anything afterwards cannot affect the run. The run folder is reserved only after validation, every output is
  planned (on a background thread since v0.8.2 Checkpoint 4, `ACT.TTS.PREPARATION`), and one worker thread runs the queue.
- **Endings:** Succeeded, Completed with failures, Cancelled or Failed, reported once. One file failing is a retryable
  item failure and the run continues; a broken run is a non-retryable job failure. The panel always returns to idle.
- **Persistence:** nothing is saved; the last result is kept in memory for Retry Failed.

### Preparing a conversion run
`ACT.TTS.PREPARATION`

- **Purpose:** keep the window responsive between pressing Start and the first file starting, however many files are
  queued (v0.8.2 Checkpoint 4).
- **Behaviour:** the press checks and freezes everything exactly as before (`ACT.TTS.RUN`), including the voice's
  readiness and Install & Continue, takes the output Preferences in force, shows "Preparing job…" with Cancel available
  and Pause disabled, locks the queue and the options, and returns at once. One short-lived background thread then
  reserves the numbered run folder and plans every file's output name, with every containment and link check; it never
  touches the window and waits up to 0.25 s for the window to paint the press first. It asks once more whether the voice
  can still run. When the plan is ready the run starts as before. Output names are exactly the ones the synchronous
  Start chose.
- **Cancel or closing the tool during preparation** starts nothing and leaves no run folder ("Cancelled — nothing was
  started"); Cancel is acknowledged at once ("Cancelling preparation…") and the panel frees itself when the background
  thread reaches its next file. A refused or failed preparation (output folder, naming, a voice no longer available, an
  unexpected error) says why and starts nothing; the previous run's result and Retry Failed stay usable and Start works
  again. A result that arrives after Cancel, after a newer press or twice is released and never run. Changing
  Preferences after the press does not change where the run goes. Retry Failed is not re-planned: it reuses the run's
  frozen destinations.

### Ask before downloading the English sentence data
`ACT.TTS.SENTENCE-DATA`

- **Purpose:** the Edge chapter engine splits sentences with NLTK's English data, kept in
  `files/runtime-data/nltk_data`.
- **When it appears:** Start with a directly added file and an Edge voice while the data is missing or damaged.
  Folder-only Edge runs and local engines never need it.
- **Behaviour:** a question names the size, source and folder. No starts nothing and says so; Yes downloads it in a
  small window with a Cancel button, then starts that same run. A failed or cancelled download starts nothing.
- **Wording:** the not-started messages say "Press Start again", naming the button the person sees (ACT72-045,
  fixed in Phase 5).

### Install a missing voice and continue the same run
`ACT.TTS.INSTALL-AND-CONTINUE`

- **When it appears:** Start with a Kokoro, Chatterbox, Qwen3 or OmniVoice voice whose files are not installed (but
  could be).
- **Behaviour:** the run is frozen first; the modal "Install & Continue" window lists exactly what will be downloaded,
  and only its Install Selected Components button installs anything. After a successful install the voice is checked
  again and the same run starts once. Nothing is reserved before that.
- **Failure/cancel:** Skip, Cancel, a failed install, closing the window, closing the panel, or a source file changed or
  removed during the install all leave nothing created and say "Conversion not started" where the panel is still open.
  A second Start while the window is open does nothing.
- **Wording:** "Press Start again", like every message that asks for another try (ACT72-045, fixed in Phase 5).
- **macOS (v0.8.x P4C):** offered for Kokoro and OmniVoice only; a Chatterbox or Qwen3 voice has no component to
  install on a Mac (`voice_install.component_for` answers none), so it is never offered.

### Narrate a directly added file with the Edge chapter engine
`ACT.TTS.DIRECT`

- **Purpose:** the rich Edge route for a file the person pointed at.
- **Behaviour:** a TXT's `Title:` and `Author:` lines are metadata; `#` lines start chapters; a heading is spoken only
  when it holds speakable text, and two headings in a row are spoken as one title; a UTF-8 BOM is ignored. A PDF's text
  is extracted and, without a `#` heading, its first line becomes the chapter title. Each sentence is requested in
  order; the voice's approved pauses separate sentences, paragraphs, titles and chapters; commas, ellipses and dashes get
  short pauses; Edge padding is trimmed; nothing follows the last word. Several direct files can convert at once, each
  in its own working folder.
- **Output:** `<run folder>/<stem>-<voice label>.mp3`, flat.
- **Difference:** ignores the Edge speech rate.

### Narrate folder-imported files with the Edge chunked route
`ACT.TTS.FOLDER`

- **Behaviour:** text is split into chunks of about 3000 characters at sentence ends; each chunk is one request at the
  frozen rate, 0.8 s apart; chunks are joined with 50 ms between them into one MP3. `Title:` and `#` lines are spoken
  as written on this route.
- **Output:** mirrors the file's folder inside the run folder; several imported roots each get their own container.
  Scratch chunks live in `.tmp_chunks` inside the run folder and are removed when the file ends.

### Local-engine files in the shared run
`ACT.TTS.LOCAL-ROUTE`

- **Behaviour:** a Kokoro, Chatterbox, Qwen3 or OmniVoice run is the same run as an Edge one; only the synthesis call
  differs. A
  PDF goes through the same extractor; a destination that could not be published is refused before any model loads;
  the engine writes to a private scratch file that is then published. One file at a time.
- **Note:** the engines themselves, their installs and their real synthesis belong to the tts-engines features.

### Edge online speech requests, retries and failure advice
`ACT.TTS.ENGINE.EDGE`

- **Purpose:** Edge Read Aloud is Microsoft's unofficial online service; this decides which failures are worth another
  attempt and what to tell the person.
- **Retries:** only network or temporary trouble (and failures not understood) is retried. Direct route: up to 3
  attempts per clip with growing, randomly spread waits (1-3 s, then 2-6 s). Folder route: up to 5 attempts per chunk
  (2, 4, 8, 16 s) and 2 more whole-file attempts after 5 s. A refused connection (HTTP 401/403), a changed service or a
  local file problem is not retried.
- **Advice:** a final failure puts one plain line in the item's failure message (for example check the connection and
  use Retry Failed, or that Microsoft refused and an offline voice is an option); the technical detail, with handshake
  tokens and book text removed, goes to Detailed. edge-tts is pinned at 7.3.1 and a drifted install is named.

### Extract and clean PDF text
`ACT.TTS.PDF-TEXT`

- **Behaviour:** PyMuPDF text with the page's furniture taken out (its printed number, a short running head), words
  broken by hyphens rejoined (across lines and across pages), wrapped lines joined and paragraphs merged across page
  breaks. Nothing else is removed. Only one PDF is read at a time in the process. Every route uses this one extractor,
  and worker sizing cleans a PDF the same way.
- **What counts as page furniture (v0.7.2 Phase 9, ACT72-070).** A line is taken out only when two things hold. Where it
  is: on the top or bottom line of its page, in the page's margin (the outer eighth of its height, top or bottom), clear
  of the page's other text by more than a line and a half of that text's own spacing (or alone on the page), and set no
  larger than that text; a line at the foot that the sentence above it runs into is that sentence's word unless it is a
  bare number (v0.7.2 Phase 9 remote re-review: an emphasised "NOT" a few lines down two pages was taken for a running
  head and deleted from both). What repeats: for a page number, another page
  carries a number that differs from it by exactly the distance between the two pages, and at least one of those numbers
  stands apart from the text (under a finished sentence, alone, at the top, or set smaller than the text): numbers that
  every sentence above them runs into, set as the text is, are read (Phase 9 focused closure: access codes 1984 and 1985
  under "The required access code is" were lost); for a running head of one to four
  capitals, the same word stands at the same height on another page. A bare number or a line of capitals that fails
  either test is text and is read: the year a sentence ends a page with, an acronym or an emphasised word on a line of
  its own, a chapter numeral above its chapter. (Until this phase a line was removed for its shape alone, which deleted
  such text: "The signal is NOT a command" was read as "The signal is a command".)
- **Hyphens.** A hyphen at a line end is dropped when the word carries on in a small letter ("impor-" / "tant"). Before a
  capital or beside a digit it is the text's own and is kept ("Anglo-" / "Saxon", "1939-" / "1945").
- **Capitals inside a sentence.** A line that looks like a heading is joined into the sentence when the line before it is
  unfinished and the line after it carries on in a small letter.
- **Page numbers in a running sentence (v0.7.2 Phase 8, ACT72-063):** a page number is taken out before the page's lines
  are joined, so it is not read out in the middle of a sentence that runs on to the next page, and a word hyphenated at
  the foot of a page is joined to its other half.
- **Checked against expected narration (ACT72-057, ACT72-070):** real PDFs built line by line, each checked before the
  cleaner sees it, are held to text written out by hand, with furniture placed where a book prints it. The Phase 9
  reviewer's own three-page PDF is one of them.
- **Known limits (ACT72-064, open, for the owner). Five lose no word:** a running head longer than four capitals (a
  title on every page) is narrated at each page; furniture that nothing repeats (a one-page document's number, a number
  that does not count with its neighbours) is narrated; a compound word broken at its own hyphen before a small letter
  loses the hyphen ("well-" / "known" is read "wellknown"); capitals that end or begin a page inside a sentence keep a
  line break there; a drop capital set as a line of its own is read as a letter by itself. **Three are layout
  ambiguities** (the Phase 9 final closure review): a bare number alone in the foot margin under a finished sentence,
  set as the text and counting with the next page's (a year, 1984 then 1985), cannot be told from a page number and is
  removed, so it is not read; counting page numbers that every sentence above them runs into, set as the text, are read
  out; in a counting run, one number with page-number evidence makes every member furniture.

### A source with nothing to read fails cleanly
`ACT.TTS.NO-TEXT`

- **Behaviour:** a PDF with no text layer fails with "No readable text found in PDF. File may be scanned/image-based.";
  an empty, header-only, heading-only or punctuation-only TXT fails before any request; a narration that comes out
  silent is refused. Nothing is published and the source is not changed.

### Speech preparation
`ACT.TTS.SPEECH-PREP`

- **Purpose:** rewrite numbers, years, dates, times, currency, units, Roman numerals and symbols into words, and apply
  the owner's pronunciation glossary, before synthesis.
- **How to reach it:** no panel control. The `tts.speech_prep` configuration key (`off` or `v1`, default `v1`); optional
  `glossary.user.json` and `modes.user.json` in `files/runtime-data/speech`.
- **Behaviour:** read and validated once at Start and kept with the run, so edits during a run or before Retry Failed do
  not reach it. Each engine expands only the classes its table cells allow (set from the owner's G1 listening verdicts;
  OmniVoice, added in v0.8.0, has its own route and a provisional all-expand row awaiting the owner's listening);
  protected spans and `Title:`/`Author:`/`#` markers are never changed. Every rewrite is proved to rebuild the source;
  if a proof fails, that file is spoken unchanged and Detailed says so. A broken user file adds one note and nothing
  else. Detailed shows edit counts, tokens left unchanged and examples with line numbers.

### A narration ends with its last sound
`ACT.TTS.FINAL-TAIL`

- **Behaviour:** only the trailing near-silence is shortened, to about 300 ms after the last clearly audible sound,
  keeping at least 150 ms and any quieter decay or breath. Nothing is added at the end. Quiet sound past the budget is
  kept and the log says "please listen to the ending"; a recording that stops while still sounding is flagged, not cut.

### Output names
`ACT.TTS.OUTPUT-NAMES`

- **Behaviour:** every route names its file `<source stem>-<voice label>.mp3` using the label frozen at Start, so a
  later rename of a voice cannot move a run or its retry. Stem and label are cleaned separately; Windows device names
  are guarded. If the path would be too long only the stem is shortened; a label or folder that cannot fit is refused at
  Start ("Output folder") before any synthesis. Clashes, including deliberate duplicates and same-stem PDF/TXT pairs, get
  `-1`, `-2` numbering.
- **Scale (v0.8.2 Checkpoint 3):** the numbering search resumes where it stopped instead of starting again at `-1`, in
  both planning passes (the first pass, which finds each file's folder, gave every file the same placeholder name, so it
  collided even for unique titles). Names are unchanged. Measured on HOME-PC: planning 2,341 identical titles 3.1 s
  (41.1 s before), 5,000 unique titles added directly 6.5 s (135.7 s before). Start still plans on the window's thread:
  the press holds the window 1.6-2.4 ms per file (3.8 s at 2,341, 7.9 s at 5,000, 12.0 s for 5,000 files in 5,000
  sub-folders), almost all of it the per-file containment and link checks of both passes (open, Checkpoint 5).

### Publish each MP3 whole, and Overwrite only when asked
`ACT.TTS.PUBLICATION`

- **How to reach it:** automatic; Overwrite existing outputs without asking (off by default, frozen per run).
- **Behaviour:** an MP3 is finished and checked, copied to a private staging file beside its destination, flushed, then
  given its final name in one operation. With Overwrite off an existing file is never replaced, even one that appears
  while the file is being made, and a doomed file is refused before synthesis. With Overwrite on the old file stays
  valid until the new one replaces it. Empty, silent, over-24-hour, non-MP3, cut-short or wrong-length results are
  refused.
- **Failure:** a failed attempt removes only its own staging file. A destination held by another program is waited on
  briefly, then reported.
- **Note:** because each run gets a fresh folder, Overwrite matters only when a file appears at a planned name during a
  run or before Retry Failed.

### Memory-safe assembly and supervised FFmpeg
`ACT.TTS.LOW-MEMORY`

- **Purpose:** let long books and several workers finish on machines with little free memory.
- **Behaviour:** while synthesising, a file keeps at most about 16 MB of audio in memory. Before a whole narration is
  joined, a gate compares its real size with what is free: join in memory, wait for other files, or join on disk (the
  same MP3, byte for byte). If memory runs out anyway, the same audio is joined on disk without asking the service
  again; if even that fails, the file fails with a reason that names memory and suggests Retry Failed. Every FFmpeg is
  supervised: it cannot deadlock, and one that makes no progress for 300 s is stopped with a reason.
- **macOS (v0.8.x P5):** a narration that reaches the gate (about 5.5 minutes of audio or more) is always joined on
  disk, never in memory; the MP3 is the same, byte for byte. On a Mac the in-memory join kept far more memory than the
  audio it held: with 128 parts cut from a 37-minute Edge file's narration, 4.86 GiB, then about 51 MiB more for each
  further part of 0.79 MiB of audio (10 GiB by 66 minutes), where the disk route took 30 MB. Shorter joins, and every
  other platform, are unchanged.
- **Parts in different formats (v0.8.x P5-H-R1):** one narration can hold Edge's 24 kHz speech and the 11,025 Hz silence
  written for a sentence with nothing to say (for example "É."). The disk join converts them exactly as the in-memory join
  does (the larger rate and channel count; a higher one arriving converts everything joined so far), a block at a time,
  so the MP3 is the same, byte for byte, and memory stays small. Before this, the disk join refused the mix, and on a Mac
  that failed the whole file after its synthesis (independent review of P5-H, HIGH 1).

### Activity log, progress and estimate
`ACT.TTS.ACTIVITY-LOG`

- **How to reach it:** Activity: Summary and Detailed tabs, Clear Log; progress, stage and estimate beside Start.
- **Behaviour:** Summary shows state, progress, failures and the ending; Detailed adds each step and the engines'
  output, one whole line at a time, prefixed with the file name. Clear Log empties the visible panes only. Each run or
  retry adds a divider; history is capped at 400 lines.
- **Following:** each pane follows new lines at the bottom and holds a reader who scrolled up (the shared view,
  ACT72-005, fixed in Phase 5).

### Controls lock while a run is active
`ACT.TTS.LOCK-DURING-RUN`

- **Behaviour:** Start, File workers, Overwrite, Resume, Edge speech rate, Kokoro speed, Install / repair Qwen3 voices,
  the bitrate and voice dropdowns and the queue editing lock during a run, and keep their values; Open Output Folder,
  Clear Log and Cancel Import do not (Resume, rate and speed were added in v0.7.2 Phase 6, ACT72-014).

### Pause and resume between source files
`ACT.TTS.PAUSE`

- **How to reach it:** Pause and Resume beside Start.
- **Behaviour:** files already converting finish; the run shows Paused once the workers stop at the next file boundary;
  nothing new starts until Resume. Pause never interrupts a chapter, chunk, request or PDF extraction.

### Pause and Resume clicked for real
`ACT.TTS.PAUSE.NATIVE`

- The same contract shown with real clicks on Windows: one worker, two files, the active file finishes, Resume completes
  the queue.

### Cancel a running conversion
`ACT.TTS.CANCEL`

- **How to reach it:** Cancel beside Start.
- **Behaviour:** a request to stop. The panel writes "Cancelling..." and wakes everything that is waiting; the run shows
  Cancelled only after the work has really stopped and cleaned up. Files already published stay; nothing unfinished is
  saved. A started file is logged as stopped, a not-started one as skipped; Retry Failed offers neither. The run's
  closing line counts the files finished, stopped and not started (ACT72-004, v0.7.2 Phase 6).
- **macOS Kokoro (v0.8.x P2):** Cancel does not wait for the chunk being rendered: the local-engine worker's whole
  process group is ended and reaped (within 2 s), also when the run is paused or between files; the next run starts a
  fresh worker.
- **macOS worker end (v0.8.x P5-D):** whatever ends the Kokoro or OmniVoice worker -- Cancel (busy, idle or already
  exited), a crash, an engine switch, OmniVoice's `done` -- its whole process group is ended before it is reaped, so
  nothing it started outlives it, and output held open by such a leftover no longer delays or hangs the run. A group
  that cannot be confirmed ended fails the file with a sentence saying so, never a success or a clean Cancel.
  (v0.8.x P5-D-R1) Choosing a voice of another engine also retires a Kokoro worker that has already exited on its own.
  A worker whose identity could not be recorded when it started is never admitted: the file fails saying the engine
  could not be started under the app's control. A Cancel that meets another end of the same worker reports that end's
  answer, so an unconfirmed end is never a clean Cancel -- (v0.8.x P5-D-R2) also when that end had already finished
  before the Cancel was seen.

### Cancel clicked for real with requests in flight
`ACT.TTS.CANCEL.NATIVE`

- The same contract shown with a real click while Edge requests are in flight: the run stops within its budget, makes
  no further request, publishes nothing.

### Cancel ends an Edge request and its waits
`ACT.TTS.CANCEL.EDGE-REQUEST`

- A request in flight is abandoned within a bounded time, its partial clip removed; no back-off or pause between chunks
  is sat out; a request that will not stop is dropped and the log says so.

### Cancel ends a wait at the memory gate
`ACT.TTS.CANCEL.MEMORY-WAIT`

- A file waiting for memory stops waiting at once, even with its narration finished, and nothing is joined or saved.

### Cancel kills the run's FFmpeg within one look
`ACT.TTS.CANCEL.FFMPEG`

- Any FFmpeg the conversion started is killed within about a quarter of a second of Cancel, even while it is making
  progress.
- No FFmpeg starts after Cancel (v0.8.x P5-H-R1, R1 re-review): the run's FFmpeg is created inside a start its
  controller counts, so a Cancel pressed first refuses the start, and a Cancel pressed during it waits only for the
  creations already in progress (each a single spawn, milliseconds) and then kills them. On macOS the containment
  guardian an FFmpeg needs is readied before that: its spawn is ordered the same way (no guardian is made for a cancelled
  run); its wait to be ready holds neither a Cancel nor another worker's start up (it has a lock of its own, so a start
  prepared for the current guardian never waits on another thread's replacement, nor on a lost guardian's programs
  being ended); a Cancel stops a run's wait for a guardian at once, whether that guardian is its own or another
  thread's, and one it was waiting for that never got ready is ended, never kept; a guardian lost in between is
  replaced there, never inside the start; and a guardian that becomes ready after the app began closing is ended, never
  kept. Since v0.8.x P5-I-R3 (macOS) a contained FFmpeg is started as an inert launch gate outside the Cancel
  ordering, and FFmpeg begins executing only inside the run's counted start, through a one-time permit removed before
  that counted start ends: no slow or blocked spawn holds a Cancel, a Cancel that latched first refuses the start, and
  a gate that is late, stopped or unacknowledged can never start FFmpeg after the latch (its conversion thread leaves a
  stalled spawn at the Cancel; the start is still counted in the run's
  settlement). After a Cancel the run waits for its files in progress at most 5 s from the
  click (the largest route bound); a file still converting then fails the run, naming it, never CANCELLED. The
  Qwen3/OmniVoice MP3 encode is a contained FFmpeg too (it used to run in a session of its own). The same holds for a guardian's spawn; a guardian is adopted only inside the run's Cancel ordering
  (a guardian made for a run cancelled meanwhile is ended, never kept); a lost guardian's programs are all marked failed
  the moment the loss is seen and are ended together under one shared deadline by the containment owner, never on the
  conversion's thread. Reading, converting, scanning (the audible check
  and the final-tail search) and the free-space header reads of a narration on disk stop at the next block or file.
- An FFmpeg still running 3 s after being killed (the plan's 4 s stop budget) fails its file, is never retried and never
  counts as a clean Cancel; the run then fails as a whole, offers no Retry Failed, and names the process. It never holds
  the conversion waiting (macOS and Linux), and is killed again and reaped once it ends.
- macOS (v0.8.x P5-I): every process the run starts is in the containment owner's ledger, under that run, from its
  admission until its end is confirmed -- one whose registration or watch failed, or that was created as the Cancel
  latched, included. Before the run is reported finished or cancelled its settlement has the owner end what the run
  left and waits (bounded) for each end to be confirmed; one not confirmed fails the run as above. An FFmpeg whose
  containment guardian was lost while it ran fails its file, however it ended (Retry Failed offers it).

### Cancel and the final rename are ordered
`ACT.TTS.CANCEL.PUBLICATION`

- Cancel and a file's final rename are decided on one lock: if Cancel comes first nothing is published; if the rename
  comes first the file finishes whole and stays, and the run is not reported cancelled until it has. Cancel never waits
  for the disk.

### Retry Failed
`ACT.TTS.RETRY`

- **How to reach it:** Retry Failed, after a run ends with failures.
- **Behaviour:** re-runs only the failed files, with the original run's frozen settings and voice, into the original run
  folder at their original names. A finished file is never overwritten and nothing is re-planned. Changes made to the
  panel since the run are ignored.
- **States:** offered only when there is a retryable failure and no run is active; a job-level failure and cancelled
  files are not offered.

### Working files and leftovers
`ACT.TTS.CLEANUP`

- **Behaviour:** each conversion's temporary folders and files (the Edge engine's folder, the panel's direct and
  local-engine folders, pydub's temporaries and the local engines' encode WAV) are entries of one process's workspace in
  the TTS work area, `%TEMP%\act-tts\<token>\<n>`, listed in a manifest that names the owner by process id and creation
  time before each folder exists. Each entry is removed when its file ends, however it ends; one another program still
  holds is removed at a later start. The folder route's chunks stay in `.tmp_chunks` beside the run.
- **Recovery after a killed program:** at the start of each run, a workspace whose manifest is intact and whose owner
  is provably gone is removed and counted in Detailed. A running owner's work, an unverifiable owner, a damaged or
  foreign manifest, a name the tool does not make, links and files in use are left as they are, and all but a running
  owner are named. Nothing outside the work area is looked at, so loose `epub2tts_*` folders from before v0.7.2 stay
  until the person removes them. Removal never follows a link. It stops at 5 s or at Cancel and finishes at a later
  start. Staging files and chunk folders under the output tree left by a program that is gone and untouched for an hour
  are removed as before.

### Closing the panel or window during work
`ACT.TTS.CLOSE`

- **Behaviour:** closing stops reporting, cancels the run (waking a paused one), waits up to 5 s for it, and closes the
  importer and the scheduler. Alt+F4 during narration should exit cleanly with no leftover process.
- A late garbage collection on a worker no longer touches Tk objects: the launcher finishes them on the main thread once
  the window has gone, and the forced-shutdown case exits at once (about 23 s before; ACT72-017, fixed in v0.7.2 Phase 6).

### Responsive layout and appearance
`ACT.TTS.LAYOUT`

- **Behaviour:** wide windows put Sources, Voice & Audio and Output & Run in a left column and Activity on the right;
  the launcher's 920x600 and 1024x720 sizes split the workflow with Activity still on the right; only a smaller panel
  stacks Activity beneath. Only the queue list and the log scroll. Light and Dark repaint without moving any state.
- **macOS (v0.8.2 Revision 51, owner decision):** a larger window never shrinks the queue list, so on a Mac the panel
  keeps the split arrangement at every size (beside Activity the list is capped at 8 rows, fewer than the 1120x800
  minimum window shows); maximizing grows the list, the log and Activity. Its buttons take their approved outline roles
  on macOS as elsewhere (the earlier Aqua Toolbutton restyle of the import actions and run controls is withdrawn).
- **Optional voices at the minimum:** every Kokoro, Chatterbox and Qwen3 state, installed or not, keeps Start and
  Cancel on screen at 920x600: a Kokoro voice shows one message at a time (ACT72-007, fixed in Phase 5).
- **Qwen3 disclosure at the minimum (v0.7.2 Phase 6, ACT72-058, owner-approved):** the hardware and speed disclosure
  is shown in full wherever it fits, which is 1024x720 and larger (and the whole macOS range, from its 1120x800
  minimum). Only where the split arrangement cannot fit it (the 920x600 Windows minimum) does the notice line step aside
  for a **Hardware and speed...** button on the Install / repair row,
  after it in Tab order, which shows the complete text. The model's own state line and Install / repair stay, the
  queue and the log keep their floors, and resizing or Light/Dark moves between the two presentations.

### Standalone command-line converters (developer only)
`ACT.TTS.CLI`

- **Purpose:** the original `batch_convert` folder converter and the upstream `epub2tts-edge` command line, kept on the
  app's publication contract. Not reachable from the shipped app without a terminal.
- **Behaviour:** `batch_convert` mirrors subfolders, never overwrites an earlier output (it numbers instead) unless
  `--resume` skips it, needs `--label` for an unregistered speaker, and writes failures to `batch_errors.log`.
  `epub2tts-edge` can also make an M4B with chapters and a cover.
- **Interrupting the M4B step (v0.7.2 Phase 6E, ACT72-010, fixed):** both FFmpeg steps of `--format m4b` (the concat
  into FLAC-in-MP4, then the AAC encode with the chapters) run through the shared supervisor
  (`subprocess_utils.run_supervised`). Ctrl+C stops the running step's own FFmpeg at once (any other FFmpeg is
  untouched; further presses cannot cut the stopping short), starts no further step, publishes nothing and ends with
  one line and exit status 130. Each step also has a deadline, the book's playing time (read from the parts' headers)
  plus ten minutes, past which it is stopped the same way and the command line exits 124; both steps measured at
  hundreds of times the playing rate. A failed step still raises (exit 1). However a run ends early, what the output
  folder held and the sources are unchanged and the run's work folder is removed. A Ctrl+C anywhere else in the
  command line ends it the same way (130, one line); how soon it lands during narration is unchanged and not measured.

### Intentional differences from other tools

- The way a file was added (directly or through a folder) chooses the Edge route, not only the output layout.
- Several files can convert at once (Edge only); the other tools work through their queue one item at a time.
- Cancel stops work inside a file (requests, memory waits and FFmpeg); since v0.7.2 Phase 6C the MP3 Tool and M4B
  Maker also stop a running FFmpeg step (ACT72-023), each through its own supervisor.
- Pause acts only between source files.
- Output names follow `<stem>-<voice label>.mp3`, a TTS-only policy; the output location has no per-run browse
  control.
- The bitrate is a constant MP3 bitrate choice; the M4B Converter uses a VBR quality setting instead.
- Speech preparation and the voice registry exist only here.

### Not verified here

- Real online Edge synthesis, service behaviour and real low-memory runs: only the edge-low-memory qualification talks
  to the real service; routine journeys replay recorded MP3 frames.
- Narration quality (pauses, chapter titles, endings, spoken numbers and glossary words): owner listening.
- Real local-engine synthesis and real component installs through Install & Continue: the optional-engines
  qualification and the tts-engines features.
- The real sentence-data download over the network (the suite closes the network door): fresh-Windows qualification.
- Visual approval of the panel at each size, and Windows display scaling above 100%: owner checks.
- Whether a 24 kHz Edge narration asked for 192k or 320k really comes out at 160 kbps: not measured.
- macOS behaviour of this panel.

## TTS Audiobook: local speech engines and their setup

The TTS Audiobook tool can narrate with four optional local engines besides the online Edge voices: **Kokoro** (nine voices, in the app's own Python environment), **Chatterbox Turbo** (six cloned voices, also in-process), **Qwen3-TTS** (two preset voices and six cloned voices, in a separate engine environment, one worker process per file) and, since v0.8.0, **OmniVoice** (six cloned voices, in its own `.venv-omnivoice`, bounded worker processes per file). None of them is installed by default. Their models are acquired only through a consented setup: **Install & Continue** in the TTS panel, the **first-run setup** (setup group), or for Qwen3 also the **Install / repair Qwen3 voices** dialog. Once installed they run offline.

The engines live in `scripts/tts/kokoro_synth.py`, `chatterbox_synth.py` and `qwen3_synth.py` / `qwen3_worker.py` / `qwen3_runtime.py`; since v0.9.0 P01-B the local engines' shared code is `local_synthesis.py` (chunk planner, assembly, chunk-audio validation, the contained FFmpeg encode, atomic publication, worker events), `runtime_support.py` (app folder, file lock, machine-wide guard, GPU, hashing, link checks) and `setup_support.py` (verified download, install lock, contained command runner), with process containment in `scripts/shared/process_containment.py` (it was `qwen3_process.py`). The setup path is `optional_setup.py` (planner), `optional_setup_acquire.py` (acquirer), `optional_setup_lifecycle.py` and `optional_setup_worker.py` (the setup worker), `optional_setup_health.py` (probes), `model_assets.py` (pinned identities) and, for Qwen3, `qwen3_setup.py`, `qwen3_wheels.py`, `qwen3_package_manifest.py`, `qwen3_install_ui.py`, the engine's locked uv project in `engines/qwen3/` and `scripts/shared/engine_env.py` (what every engine under `.venv-engines` shares). The engine list itself is `engines/registry.py`. `voice_install.py` tells the panel whether a voice is installed. The sample harness (`generate_voice_samples.py`, `quality_corpus.py`) is not reachable by users (the v3 modules once listed here were retired in v0.8.2 Phase 6). The TTS panel itself, the Edge engine and the general run workflow belong to tts-core.

### Kokoro local narration
`ACT.TTS.ENGINE.KOKORO`

- **Purpose:** narrates TXT and PDF sources with the Kokoro-82M model on this computer, offline, once installed.
- **How to reach it:** choose a Kokoro voice, optionally set **Kokoro speed** (0.5 to 2.0, 1.0 = normal), press Start.
- **States:** usable only when the model, the voice's `.pt` file and spaCy's English model are present and verified; otherwise the panel offers Install & Continue. Runs on CUDA when available, otherwise the CPU.
- **Inputs and outputs:** text is split into chunks of up to 3000 characters at sentence ends; chunks are rendered in order with a pause (50 ms by default) between them and nothing after the last; the result is encoded once as a 24 kHz MP3.
- **Failure, cancel, retry:** a missing or wrong model file is refused and named, and so is a Kokoro engine environment that is not installed or not vouched for (Install & Continue installs or repairs it). A stack that will not load gives a message pointing to Setup_and_Run (whose launch check repairs the Kokoro environment) or Install & Continue. The first load in a process is retried once after 2 seconds because Windows Application Control may still be checking new DLLs. Cancel is honoured between chunks, inside a chunk (the worker is ended) and just before the encode, and nothing is written.
- **Persistence:** the loaded pipeline is cached per language for the life of the worker; the worker stays warm across chunks and files and is released when another engine is chosen.
- **Differences:** the only engine with a speed control.
- A speed typed outside 0.5 to 2.0, or not a finite number, is refused at Start with "Kokoro speed" before anything is frozen or reserved (ACT72-047, fixed in v0.7.2 Phase 6). The bitrate ceiling is described under the bitrate (ACT72-021).
- **macOS (v0.8.x P2):** inference runs in one preemptible worker process (`local_engine_host.py`, `local_engine_worker.py`) started under the app's containment owner. The app sends each prepared chunk and keeps speech preparation, chunking, assembly, the one encode and publication; the PCM the worker hands back is checked (24 kHz, mono, finite, non-empty) before use. A worker that dies fails the file with an accurate message and the next file starts a fresh one. **Since v0.8.2 Phase 5C this is the only Kokoro route on every platform** (superseding D17 for Kokoro): the worker is started from the Kokoro engine's own environment (`.venv-engines\kokoro`, `ACT.TTS.SETUP.KOKORO-ENVIRONMENT`) and holds its runtime-use lock; on Windows it runs in a Job Object of its own, and Cancel terminates that job -- the worker and everything it started, nothing else -- instead of waiting for the chunk (measured on HOME-PC: 0.06 s after the latch, against 14.1 s in process). Runs on the CPU in fp32. Long books (P5, measured on a Mac): the app holds the whole narration as 32-bit samples until the one encode, about 0.33 GiB per hour of audio (2.3 GiB in all for a 6.3-hour book), as Windows does in its own process; the worker's own footprint does not grow over a book (139 chunks: fitted trend -8.7 %), but its lifetime peak reached 7.29 GiB on that book, above any one chunk's 4.2-5.3 GiB in a fresh worker (cause not established).

- **Phase 9 verification:** The native macOS stand-in worker returned valid PCM while its stderr reader was held. The reader was released, the append was observed and stderr was absent from the protocol parser. Finding 9A-05 is closed at routine scope. Real engine qualification is still due. [Independent review](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-review-revision-39)

### Chatterbox Turbo cloned-voice narration
`ACT.TTS.ENGINE.CHATTERBOX`

- **Purpose:** narrates in one of six locally cloned voices, conditioned on recordings that ship with the app.
- **How to reach it:** choose a "Chatterbox - ..." voice and press Start.
- **States:** usable when its engine environment is ready (`.venv-engines\chatterbox`, `ACT.TTS.SETUP.CHATTERBOX-ENVIRONMENT`; since v0.8.2 Phase 5D the app's `.venv` no longer carries Chatterbox), the pinned Turbo model files are verified and the voice's recording matches its checksum.
- **Inputs and outputs:** Chatterbox's own splitter makes the chunks and refuses any plan that loses, repeats or reorders text. Prose colons get a short pause. Chunks are separated by the chunk pause, nothing is added at the end, and the result is encoded once. The device is chosen at runtime: CUDA, then Apple MPS, then CPU.
- **Failure, cancel, retry:** a chunk with an unnatural silence inside it is drawn again a limited number of times, then the file fails rather than publish it. Other generation failures are not retried. Cancel leaves no output.
- **Where the model runs (v0.8.2 Phase 5D, superseding D17 for Chatterbox):** only in the local-engine worker (`local_engine_worker.py`'s Chatterbox adapter, through `local_engine_host.py`), started from the engine environment's own interpreter, in a Job Object of its own on Windows. The app keeps speech preparation, chunking, the pauses, assembly, the one encode and publication; the worker loads the model once and keeps it, with the voice's conditioning, across chunks, files and voices. Cancel ends the worker at once, a chunk in flight included (measured on HOME-PC: 0.03 s after the latch, against 19.6 s in process), and the next run starts a new one. The worker holds the engine's runtime-use lock, so the environment is never changed while it runs; choosing another engine's voice releases it.
- **Persistence:** the model is cached per device inside the worker. Voice conditioning data is cached under `files/runtime-data` (see the cloned-voice references feature).
- **Differences:** no speed or rate control; no loudness normalisation; the engine's watermark is left in place.

### Qwen3-TTS preset and cloned-voice narration
`ACT.TTS.ENGINE.QWEN3`

- **Purpose:** narrates with Qwen3-TTS: Aiden and Ryan (CustomVoice model) and six cloned voices (Base model).
- **How to reach it:** choose a "Qwen3 - ..." voice. The panel shows where it will run (GPU or CPU) and how fast to expect it, and an **Install / repair Qwen3 voices...** button; at the 920x600 minimum that disclosure sits behind a **Hardware and speed...** button beside it (see the TTS layout). Press Start.
- **States:** Windows only. Ready when the engine environment and the voice's model are installed, and for a clone when its recording and approved transcript check out. Elsewhere the voices say they are not yet available.
- **Inputs and outputs:** each file gets its own worker process in the engine environment. Chunks are whole sentences that never cross a paragraph, and each carries a stable seed. Chunk audio is read back in plan order, checked, joined with pauses between chunks only, encoded once with the app's FFmpeg, and moved into place in one step. The job folder under `files/runtime-data/qwen3/jobs` holds the user's text and is removed after every run.
- **Failure, cancel, retry:** a failure names its stage (loading, generating, out of memory) and leaves any existing output untouched. A damaged engine points to Check and repair. A chunk that runs away is rendered again with the next seed.
- **Differences:** the only engine that runs in a separate process and a separate Python environment.

### Qwen3 worker supervision, cancel and containment
`ACT.TTS.ENGINE.QWEN3-WORKER-CONTROL`

- **Purpose:** makes sure a Qwen3 conversion can always be stopped, including the real interpreter that the engine's `python.exe` launcher starts.
- **How it works:** the worker starts suspended inside a Windows Job Object that kills every member when closed. If it cannot be contained, it never runs and the user is told why.
- **Cancel:** sets a flag the worker checks before loading and before each chunk. A worker that ignores it is killed, with its children, after a grace period.
- **Failure:** a worker that stalls, ends without exactly one result, or reports success and then crashes or hangs is a failed file. Only protocol events count as signs of life, so a flood of library output cannot delay a cancel.
- **Differences:** Kokoro and Chatterbox stop only between chunks. Qwen3 can be stopped in the middle of a chunk.

### Qwen3 one-operation-at-a-time locks
`ACT.TTS.ENGINE.QWEN3-EXCLUSIVE`

- **Purpose:** stops two multi-gigabyte Qwen3 model loads at once on one computer, and stops an install or repair from changing files that a conversion is reading.
- **How it works:** a conversion holds this copy's `inference.lock` and a machine-wide named mutex for its whole run. An install or repair holds `setup.lock` and `inference.lock`. A running worker holds `engine.lock`, so a repair of the app's environment refuses while it runs. All lock files live in `files/runtime-data/qwen3`.
- **States and failures:** a lock is either free or held. A refusal is immediate and comes with a sentence such as "being installed or repaired", "being used by a conversion right now", or the machine-busy or permission-denied message, and nothing is started. The operating system releases every lock if its holder crashes.
- **Differences:** Kokoro and Chatterbox have no lock shared across copies of the app.

### OmniVoice cloned-voice narration (v0.8.0)
`ACT.TTS.ENGINE.OMNIVOICE`

- **Purpose:** narrates in one of six cloned voices ("OmniVoice - Female 1" to "OmniVoice - Male 4") with the OmniVoice model, each conditioned on its own owner-curated recording and owner-written transcript.
- **How to reach it:** choose an "OmniVoice - ..." voice and press Start. There is no speed, rate or engine-specific setting.
- **States:** Windows with an NVIDIA GPU only. Ready when the engine environment (with the installer's receipt), the model and the voice's own recording and transcript check out; otherwise the voices say why, and Install & Continue is offered only where installing would help.
- **Inputs and outputs:** each file is prepared once in the app with the run's speech-preparation snapshot, then planned into whole-sentence chunks of at most 300 characters that never cross a paragraph. A worker process in the engine's own environment (`.venv-engines\omnivoice` since v0.8.2 Phase 5B; an engine an earlier version installed in `.venv\engines\omnivoice` keeps being used until the new one is installed to the end) renders at most 48 chunks and a longer book uses fresh workers, so GPU memory cannot build up over a book. The worker is offline (network refused, no hub, no speech recognizer) and never normalizes the text again. Chunk audio is read back in plan order, checked, joined with the paragraph pause between chunks only, encoded once and moved into place in one step. The job folder under `files/runtime-data/omnivoice/jobs` holds the person's text and is always removed.
- **Failure, cancel, retry:** a failure names its stage (loading, generating, out of GPU memory, a worker that died or stalled) and leaves any existing output untouched; a chunk failure also names the chunk and the worker batch, and each failure's technical record (never the narrated words) is kept in the engine's runtime folder (`last-failure.txt`, the bounded `failures.jsonl`) (v0.8.1 C1). A paragraph with nothing to say ("...", a lone U+FFFD) whose rendering OmniVoice's own post-processing trims away as silence becomes a 0.2 s pause instead of failing the file. A chunk with words that comes back empty (a cut-off word in its own paragraph, such as "'Wh...'", which the model renders below -50 dBFS on some seeds) is rendered again with further seeds derived from its own, up to 24 renderings in all, and the log names how many it took; its words are never replaced by a pause, and one silent on every seed still fails the file, with the rendering count in the message and the record (v0.8.2). A chunk that speaks at once keeps its released seed and audio. Cancel asks the worker to stop and kills its process tree after a short grace period, in the middle of a chunk or during the encode, and between the renderings of a silent chunk; nothing partial is published. A retry renders the same chunks with the same seeds.
- **Differences:** like Qwen3, it runs out of process in its own environment; unlike Qwen3, a long file is split across bounded workers. Its model weights are non-commercial (CC-BY-NC). The six voices have no preview in the 28-voice preview gallery.
- **Known limitation:** two different copies of the app can still run Qwen3 and OmniVoice on the GPU at the same time; each engine guards only its own model.
- **macOS (v0.8.x P4B):** on an Apple Silicon Mac the same six voices run through the same path in the engine's environment (`.venv-engines/omnivoice` since v0.8.2 Phase 5B, built by uv from the same project): on the Mac's GPU (MPS) in float32 by default, or on the processor in float32 when `config.toml` says `[tts] omnivoice_device = "cpu"`. Float16 and every other device are refused, and the app never switches device on its own: the worker refuses a model that did not land on the chosen device, and the MPS fallback switch never reaches it. The clone prompts of the GPU and the processor are cached apart. The worker is a contained child of the app (it ends with the app, however the app ends); Cancel is the same flag, grace and group kill. However a worker ends, its process group is ended before it is reaped, and a group that cannot be confirmed ended fails the file (v0.8.x P5-D). Copies of the app run by one user share one model guard (a lock in the user's own temporary folder). On the Mac's GPU a worker renders at most 16 chunks and the processor keeps 48: on the GPU a worker's memory grows with every chunk of a new length and is given back only when the next worker starts. `torch.mps.empty_cache()` does not stop that growth (it frees one chunk's working space, which the next chunk takes back), so the app does not call it; the accumulating memory is GPU memory outside PyTorch's free pool plus the CPU heap, most likely the MPSGraph resources compiled for each new chunk length (inferred, not proven). Plan P4B memory checkpoint and option B; P4B owner accepted with this memory exception (book-like text peaks at 10.7–11.1 GB). The Mac's voice list is the P4C roster (`ACT.TTS.ENGINE-POLICY`): these six voices with Edge's five and Kokoro's nine.

### Local engines convert one file at a time
`ACT.TTS.ENGINE.LOCAL-ONE-WORKER`

- **Purpose:** keeps the local engines safe and within memory. Their cached model objects cannot be shared, and a second Qwen3 file would double several gigabytes of GPU or RAM use.
- **Behaviour:** whatever the Workers box asks (up to 100), a Kokoro, Chatterbox, Qwen3 or OmniVoice run converts exactly one file at a time. The run log says "Worker limit: <engine> converts one file at a time."
- **Differences:** Edge runs many files at once, limited by its service ceiling, the processor count and memory.
- **macOS (v0.8.x P2):** at most one local-engine worker process exists. It stays loaded between a run's files and while paused; choosing a voice of another engine releases it unless it is serving a run, and closing the app first releases it (an exit request, then its end; v0.8.2 Phase 8, every platform) and then ends whatever is left with the app's other owned children. **Temporary files (v0.8.2 Phase 8):** each worker's `TMPDIR`/`TEMP`/`TMP` is a folder its host made for it (`act-<engine>-worker-temp-*` in the app's temporary folder) and removes once the worker is confirmed ended -- by Cancel, a kill, an engine switch or the app closing -- so the copies of the eSpeak library the phonemizer makes per worker (two of 504 KB on a Mac) and torch's own temporary file never outlive it; a crash or force-quit of the app can still leave that one folder. On Windows (Phase 8 Windows follow-up, found natively: four 419 KB `espeak-ng.dll` copies per Kokoro worker) the folder goes only once every process of the worker's job is proved ended by its own handle -- the job counted its processes ended while the venv launcher's interpreter, which has the copies mapped, was still ending, so the removal used to fail silently and leave the folder; a member not proved ended within the bound leaves the folder, noted in the host's history. **Retirement proof (v0.8.2 Phase 9B-1, independent finding 9A-02):** that wait is now one part of a proof (`process_containment.ProcessJob.end_and_confirm` since v0.9.0 P01-B, one bound for all of it): the job's members are read completely before it is terminated (the OS's two counts agree, each listed process is opened and proved a member by `IsProcessInJob`, and none joined meanwhile), the termination's own result is checked, every member's handle must signal, a process that joined before the termination is found and waited for too, and final accounting must report zero active processes and a stable lifetime count matching the distinct held identities. On orderly Windows exit the host captures before sending the exit request or EOF and releases the Job Object even if the launcher wait fails. Only confirmed retirement permits removal. A membership that could not be read, an empty or partial list the OS did not vouch for, a failed termination, a timeout or a failed wait keeps the folder and reports the worker not confirmed stopped (a Cancel then fails the file and says why), never a clean end because the venv launcher exited. A removal that fails after a confirmed end is noted (`temp-remove-failed`) and logged, never taken for a cleanup that happened (`WorkerHost.last_cleanup`). Independent routine controls used a stand-in kernel and a Windows stub worker. The native Windows regression of the changed retirement is owed.

### Local engines never download at narration time
`ACT.TTS.ENGINE.OFFLINE-USE`

- **Purpose:** choosing a voice and pressing Start never downloads anything.
- **Behaviour:** Kokoro and Chatterbox load only the pinned, verified local files. If one is missing, the wrong size or the wrong checksum, the run is refused and told "Nothing was downloaded" rather than letting the library fetch it. A Kokoro voice with no pinned file is refused. A missing spaCy English model is refused before Kokoro's pronunciation library could install one itself. Chatterbox loads from the pinned commit's folder only. The Qwen3 worker runs with the model hub offline and every cache inside the app folder.
- **OmniVoice (v0.8.0):** its worker closes the network before anything heavy loads (an audit hook refuses any non-loopback access), runs with the hub and transformers offline and every cache inside the app folder, and never loads a speech recognizer.
- **macOS Kokoro worker (v0.8.x P2):** it loads through the same verified-files pipeline, so it reads only the pinned local files and never fetches a model, a voice or spaCy's English model.
- **Recovery:** Install & Continue or the first-run setup.

### Which voice engines a platform offers (macOS P4C)
`ACT.TTS.ENGINE-POLICY`

- **Purpose:** one answer, asked by every TTS surface, to "which voice engines does this computer's platform offer?" (`scripts/shared/engine_policy.py`; owner decisions Q2=A and the P4A acceptance, 2026-11-16).
- **Behaviour:**
  - Windows (and any platform other than macOS) offers every engine, exactly as released: Edge, Kokoro, Chatterbox Turbo, Qwen3-TTS and OmniVoice, 34 voices.
  - macOS offers Edge, Kokoro and OmniVoice: 20 voices (Edge 5, Kokoro 9, OmniVoice 6), in registry order, Steffan first and the default. Chatterbox Turbo and Qwen3-TTS are SKIPPED BY OWNER DECISION there.
  - The platform is the real one (`sys.platform`), read when asked. There is no setting, toggle or compatibility mode.
- **Where it is asked:** the voice list and its engine headings; a restored or imported selection; Start; Retry Failed; the conversion worker before any engine is imported; Chatterbox's file, text and model entry points and Qwen3's file entry point; Install & Continue (`voice_install.component_for`); the first-run choices; optional-setup plans and estimates; the acquirer; the engine health probes; the "Install / repair Qwen3 voices" button; the sample helper's patterns (ordinary samples, `--quality-suite`, `--final-acceptance`) and its evaluation modes; the launcher's TTS line; Clear Downloaded Data and Repair App Environment wording; the wording of an incompatible environment Python, of the repair's and cleanup's engine-lock refusals and of the shared install lock's "already being installed" refusals.
- **On macOS, a voice of an engine not offered:**
  - never appears in the voice list, the first-run window, Install & Continue or a setup plan;
  - as a restored or imported selection, becomes the default voice and the log says so;
  - at Start or Retry, is refused with "<Engine> voices are not available in this app on macOS, so nothing was started, installed or downloaded. Choose a Microsoft Edge TTS, Kokoro or OmniVoice voice instead.";
  - reaching the worker or an engine entry point anyway, is refused the same way (`EngineNotOffered`) before the engine is imported, a model is loaded or anything is written; nothing is published and no other voice is used;
  - in a setup plan, is unsupported (never checked, consented, acquired, repaired or probed);
  - named by a pattern of the sample helper (ordinary samples, `--quality-suite` or `--final-acceptance`), alone, beside offered voices, or through a shared word such as "Female 1": each such voice is reported "NOT OFFERED" and the whole request is refused with exit status 2 before anything is synthesised, published or written (no folder, input or manifest). On every platform, patterns that select no voice exit 1: never a "0/0" success.
- **The engine registry (v0.8.2 Phase 5A):** the five engines are one explicit list, `scripts/tts/engines/registry.py`. The policy's engine lists and names, the voice registry's backends, the setup components and first-run choices, the local engine host's names, the environment places and the packager's excluded folders are derived from it, unchanged. Adding or removing an engine is one definition there plus its own modules (`scripts/tts/README.md`).
- **Nothing is removed:** the registry keeps all 34 `(backend, voice_id)` identities, the 18 recordings, both transcript files, the 28 previews, the manifests and every pin; Windows' choices, texts and behaviour are unchanged. The Chatterbox package stays in the Mac's base environment as a dormant pinned dependency (§12.F: no slimming), and the base install still checks that it imports.
- **Differences:** first-run setup on a Mac shows two choices (Kokoro, checked; OmniVoice, unchecked) instead of five, and no Qwen3 note. The Mac's wording names OmniVoice where Windows names the Qwen3 engine (Repair App Environment, Clear Downloaded Data, and the repair's and cleanup's "could not check whether ... are in use" refusals and "held still" log line), names only Kokoro where Windows says "Kokoro and Chatterbox" (an environment on an incompatible Python), and says "Voices of this copy of the app" where Windows says "The Qwen3 voices" (the shared install lock's "already being installed" refusals, which a Mac's Kokoro and spaCy installs can meet). Windows' words are byte-identical.
- **Tests:** `files/tests/test_engine_policy.py` (both platforms through the policy's seam); Windows-behaviour suites run on a Mac through the `windows_engine_policy` fixture, never as Windows-native evidence.

### Installed or missing: local voice availability
`ACT.TTS.VOICE-STATE`

- **Purpose:** before a run starts, tells the panel whether the selected local voice can run here and, if not, whether installing would fix it.
- **How to reach it:** asked when a voice is selected and again at Start. The answer appears as the voice status line.
- **States:**
  - ready;
  - not installed, which can be fixed by installing one of five components: Kokoro, Chatterbox, Qwen3 CustomVoice, Qwen3 Base or OmniVoice;
  - damaged or partly installed;
  - unavailable for a reason installing cannot fix, such as a missing recording, an unsupported platform or a busy engine.
- **Behaviour:** the checks read files only. They load no model, download nothing, write nothing and never raise an error. Qwen3 and OmniVoice check the platform, then the engine, then the model, then the clone's recording and transcript (OmniVoice also needs an NVIDIA GPU), and each reason names one next step. One unavailable voice never affects another voice or engine, and is never swapped for a different voice.
- **Persistence:** Chatterbox remembers its answer per process until the recording's size or time stamp changes.
- **Differences:** Edge voices are never checked. Kokoro and Chatterbox call any file that is not ready "not installed", while Qwen3 distinguishes missing, partly installed and damaged.
- **Machine state in tests (v0.7.2 Phase 5):** the panel's Kokoro/Chatterbox check (`voice_install.models_status`) runs unreplaced against real stand-in files in every state (ACT72-057's first half), and the Qwen3 panel tests state the installed and fresh-install machine explicitly instead of reading the machine they run on (ACT72-008). Simulated readiness is asset health, never engine qualification.

### Cloned voices' reference recordings and transcripts
`ACT.TTS.VOICE-CLONE-REFERENCES`

- **Purpose:** keeps the cloned voices tied to the exact approved recordings and transcripts that ship with the app.
- **Layout (v0.8.0):** each cloned engine has its own six recordings, exactly 18 tracked WAVs in `files/Cloned-Voice-Uploads/<Engine>/<Engine> - <Voice>.wav`, listed with their checksums, formats, lengths and (for Chatterbox and OmniVoice) owner-written transcripts in `scripts/tts/data/clone_references.json`. Qwen3 keeps the six original recordings byte for byte (only renamed). Nothing sits loose at the folder's root.
- **Behaviour:** a recording is used only if it matches its registered checksum. A missing or changed recording blocks only its own voice, and is never replaced by a download or by another voice. Qwen3 clones narrate with the six approved transcripts shipped with the app. A damaged bundle blocks the six clones and tells the user to extract a fresh copy of the app. It never falls back to a local store.
- **Outputs:** the shipped recordings are never written. Derived clips and cached voice conditioning live under `files/runtime-data` and are rebuilt when their source, engine or settings change. A Qwen3 clone job works from a verified copy of the recording, padded with silence, inside its job folder.
- **OmniVoice:** each voice is conditioned on its own whole recording (at most 10 seconds; the one owner exception is Male 1, 10.227 s, bound to its exact checksum and length) with its owner-written transcript. A recording or transcript that is not the approved pair fails closed, and the cached clone prompt is keyed by every input that shapes it, so a changed recording, transcript or model never reuses an old one.
- **Differences:** since v0.8.0 every cloned engine has its own recordings (earlier, Chatterbox and Qwen3 shared one per speaker). Qwen3 and OmniVoice use a transcript; Chatterbox's is checked metadata only.

### Install the Kokoro voices
`ACT.TTS.SETUP.KOKORO`

- **How to reach it:** select a Kokoro voice that is not installed and press Start. The Install & Continue window shows exactly what will be downloaded, and only its install button installs anything. The other route is ticking Kokoro in the first-run setup.
- **What is acquired:** the Kokoro-82M configuration and weights, one file per voice, and the approved spaCy English wheel. Everything comes from the pinned commit, never a moving branch. The approved wheel is checked for size and hash, installed offline by uv into Kokoro's own environment with no index or dependencies and its hash enforced, then kept for offline reuse.
- **Interpreter ownership:** the consented spaCy step checks this copy's Kokoro environment and the exact interpreter before fetching a wheel and again under the Kokoro runtime-use lock before invoking uv. A POSIX interpreter link must resolve to this copy's managed Python. A pre-existing worker can block installation after transfer, leaving the verified wheel staged.
- **Outcome:** success only after the files are checked again, recorded, and Kokoro is proved to load. From the panel, the conversion the user asked for then starts once, by itself. Skip, Cancel, closing the window or a failure starts nothing and creates nothing.
- **Failure, cancel, retry:** wrong bytes are never installed. Cancel keeps a partial file that a later, newly confirmed install resumes. A retry needs a fresh plan and a fresh confirmation.
- **States:** missing, damaged, ready, unverified, busy, unsupported Python, or engine proved broken. In the last case nothing is downloaded, because the app's own environment repair fixes packages.
- **In the panel (v0.7.2 Phase 5, ACT72-007):** one Kokoro message at a time. While the voice can run, the notice says it runs locally from its installed model files and promises no download; while it cannot, only the setup line naming Install & Continue shows. At 920x600 Start and Cancel stay on screen in both.

### Install the Chatterbox Turbo model
`ACT.TTS.SETUP.CHATTERBOX`

- **How to reach it:** Install & Continue from a Chatterbox voice, or the first-run setup.
- **What is acquired:** exactly the Turbo files the engine loads. The unused `s3gen.safetensors` is not acquired.
- **Behaviour:** the download can never exceed what was confirmed. If a file is lost or changed after the plan was shown, the install fails and asks for a new plan. Success needs a passing import probe.
- **Differences:** no package is installed, only model files. Missing reference recordings cannot be installed. They block only their own voice.

### Install Qwen3 voices (CustomVoice, Base or both)
`ACT.TTS.SETUP.QWEN3`

- **How to reach it:** with any Qwen3 voice selected, press **Install / repair Qwen3 voices...** (refused while a conversion runs), then choose **Install CustomVoice**, **Install Base** or **Install Both**. Each button shows its size. A Qwen3 component can also come through Install & Continue or the first-run setup.
- **Consent:** nothing downloads until the confirmation is answered Yes. It lists the engine, each model, the files the two models share, the total download and the disk space needed.
- **Behaviour:** the two models install independently, and "Both" fetches their shared files once. Every file is accepted only when its size and checksum match. An interrupted download resumes where it stopped. Too little disk space is refused before anything is downloaded.
- **Failure, cancel, retry:** while an install runs, the other buttons and Close are disabled and **Cancel install** is enabled. Cancel keeps what completed, and the next install fetches only the rest. A model is never reported installed half-way. Closing the window cancels the work first. Failures are a result sentence, and the progress bar stays where it was.
- **States:** the dialog text names the engine in use (`.venv-engines\qwen3`, or one an earlier version installed in `.venv\engines\qwen3` or `.venv-qwen3`), where a new engine goes, each model and where Qwen3 will run. On a non-Windows platform nothing is offered.

### Check and repair the Qwen3 voices
`ACT.TTS.SETUP.QWEN3-REPAIR`

- **How to reach it:** **Check and repair** in the same dialog, enabled once an engine or any model folder exists.
- **Behaviour:** the check is read-only. It starts the engine and checksums every installed file. The dialog then shows what is wrong and what a repair would download, and acts only on Yes. No changes nothing. A clean check says so and asks nothing.
- **Repair:** re-fetches only the failing files, and rebuilds an engine that will not start. It removes only the app's own engine folder (`.venv-engines\qwen3`), and refuses to delete a folder it cannot prove is its own. A new engine whose install did not finish is finished by the repair, while the earlier engine stays in use.
- **Refusals:** a repair refuses during a conversion and without enough disk space for its plan.

### Qwen3 engine environment
`ACT.TTS.SETUP.QWEN3-ENVIRONMENT`

- **Purpose:** Qwen3-TTS needs library versions that conflict with the app's own, so it gets its own Python environment. Since v0.8.2 Phase 5A that is `.venv-engines\qwen3`, beside the app's `.venv` and never inside it, built by uv on the app's own managed Python 3.12.15 from the engine's locked project (`scripts/tts/engines/qwen3/pyproject.toml` and `uv.lock`). CustomVoice and Base share it.
- **Behaviour:** the lock installs exactly the 89 packages v0.8.1 reviewed, each by its SHA-256 (pinned by count and digest in `files/tests/test_dependency_locks.py`; v0.8.2 Phase 6 retired the reference lists `scripts/qwen3-requirements.txt` and `scripts/qwen3-artifacts.json`, and the download shown is read from the lock): torch and torchaudio 2.10.0+cu128 only from the CUDA 12.8 PyTorch index, sox as the app's own wheel, nothing built from source. No package cache is kept, so each install downloads the stated size (about 3.1 GB) again. The engine is used only once it is installed to the end: synced, every installed file checked against its record, the worker's probe passed, then its receipt and install record written.
- **Earlier engines:** an engine an earlier version installed (`.venv\engines\qwen3`, or `.venv-qwen3`) keeps working, unchanged, until the new one is installed to the end. The nested one is then moved whole into `files\runtime-data\qwen3\set-aside\` with a note, for the owner to delete (never deleted by the app; left where it is while a file in it is in use). `.venv-qwen3` is never moved or deleted.
- **States:** not installed, installing, installed, out of date (another lock), cannot be confirmed (no current receipt), cannot be used (not this copy's own environment), incomplete.
- **Failure:** a failed or cancelled sync, record check or probe leaves the install incomplete and keeps no packages; the earlier engine, if any, stays in use. An engine folder no record vouches for is left alone until Check and repair rebuilds it.

### Kokoro engine environment
`ACT.TTS.SETUP.KOKORO-ENVIRONMENT`

- **Purpose:** since v0.8.2 Phase 5C Kokoro's packages (kokoro 0.9.4, torch 2.6.0, numpy 1.26.4, transformers 5.2.0, spaCy 3.8.16 and the rest) live in their own environment, `.venv-engines\kokoro`, beside the app's `.venv`, built by uv on the app's managed Python 3.12.15 from `scripts/tts/engines/kokoro/pyproject.toml` and `uv.lock` (`shared/kokoro_env.py`). The app's own `.venv` no longer carries them.
- **Behaviour:** the lock installs exactly the 99 packages (Windows) / 97 (Apple Silicon) the v0.8.1 base locks pinned for Kokoro, by file and SHA-256. Every build syncs from the app's shared package cache, offline first; a file the cache lacks is downloaded only with consent (Install & Continue shows it first; a launch never downloads for Kokoro). spaCy's English model is installed into it from the kept, verified wheel after each sync. The environment is used only once its files match their records and the Kokoro proof passed in its own interpreter, then its receipt is written.
- **Update:** a copy whose `.venv` still holds Kokoro (an earlier v0.8.2 build) gets the new environment first, offline from the cache, before the base update removes the old packages; a move that cannot finish never stops the base update, and the voice then offers Install & Continue.
- **States:** not installed (no finding: Edge and the other voices work; the default first-run choice installs it), ready (receipt current), not ready (no receipt, another lock, moved app folder, unfinished install) -- made whole offline by the next launch.
- **Failure:** a failed or cancelled install leaves no receipt and is retried; an environment in use by a Kokoro worker is never changed (the setup sees Kokoro busy); something the app did not make at that place is moved whole to `files\runtime-data\kokoro\set-aside\`, never deleted.

### Chatterbox Turbo engine environment
`ACT.TTS.SETUP.CHATTERBOX-ENVIRONMENT`

- **Purpose:** since v0.8.2 Phase 5D Chatterbox Turbo's packages (chatterbox-tts 0.1.7, torch/torchaudio 2.6.0 (CPU), numpy 1.26.4, transformers 5.2.0, gradio, diffusers and the rest) live in their own environment, `.venv-engines\chatterbox`, beside the app's `.venv`, built by uv on the app's managed Python 3.12.15 from `scripts/tts/engines/chatterbox/pyproject.toml` and `uv.lock` (`shared/chatterbox_env.py`). Windows only. The app's own `.venv` no longer carries them.
- **Behaviour:** the lock installs exactly the 113 packages the v0.8.1 Windows base lock pinned for Chatterbox, by file and SHA-256. Every build syncs from the app's shared package cache, offline first; a file the cache lacks is downloaded only with consent (Install & Continue shows it first; a launch never downloads for Chatterbox). The environment is used only once its files match their records and the Chatterbox import proof passed in its own interpreter, then its receipt is written. The engine environment (dependency readiness) and the model files (model readiness) are separate units of the voice setup.
- **Update:** a copy whose `.venv` still holds Chatterbox and whose Chatterbox model is installed (Chatterbox was set up there) gets the new environment first, offline from the cache, before the base update removes the old packages; a move that cannot finish never stops the base update, and the voice then offers Install & Continue. A copy where Chatterbox was never set up just loses the unused packages.
- **States:** not installed (no finding), ready (receipt current), not ready (no receipt, another lock, moved app folder, unfinished install) -- made whole offline by the next launch. A healthy launch never runs the torch-importing proof.
- **Failure:** a failed or cancelled install leaves no receipt and is retried; an environment in use by a Chatterbox worker is never changed (the setup sees Chatterbox busy); something the app did not make at that place is moved whole to `files\runtime-data\chatterbox\set-aside\`, never deleted. Its files sit deeper than the app's own (deepest native library 139 characters below the app's folder, deepest file 174), so a copy in too deep a folder is told before anything is installed (`chatterbox_env.install_depth_problem`); the app and the other voices are unaffected.

### Developer tools: Qwen3 reference transcripts
`ACT.TTS.SETUP.QWEN3-CLONE` (developer-only, not required for release)

- **Purpose:** the maintainer's workflow that produced the six clone transcripts.
- **How to reach it:** only exists when `config.toml` sets `developer_mode = true`. The shipped app sets it to false, so in normal mode the button is not created and the dialog cannot be opened. In developer mode, open **Developer tools → Reference transcripts...** from the Qwen3 dialog. The steps are:
  1. Install the speech recognizer, after a confirmation that states its size.
  2. Create drafts.
  3. Listen with Play recording and Stop, edit the text, and tick "I listened...".
  4. Approve ticked voices.
  5. Choose "Narrate with my approved texts..." or "Use the shipped texts".
- **Behaviour:** drafts are made locally and saved unapproved. An approval needs the tick and some text, and is tied to the recording's checksum. Narration keeps using the shipped transcripts unless the developer confirms a choice for a voice.
- **Persistence:** a local, untracked store and a selection file under `files/runtime-data/qwen3`. Neither ships with the app.

### Install, adopt or repair the OmniVoice engine (v0.8.0)
`ACT.TTS.SETUP.OMNIVOICE`

- **How to reach it:** tick **OmniVoice — Six Cloned Voices** (the fifth choice, last and unchecked) in the first-run setup, or choose an OmniVoice voice and press Start for Install & Continue. There is no separate installer, button or launcher.
- **Consent:** the review lists what will be downloaded and the licence and hardware terms (Apache-2.0 code; CC-BY-NC non-commercial model weights; the audio tokenizer's Boson Higgs Audio 2 Community License, its attribution and its 100,000 annual active-user threshold) before Install. **View licence terms** opens each text at its pinned revision; reading them is never a consent.
- **What is acquired (v0.8.2 Phase 5B):** the 11 model files, each by URL, size and SHA-256, and the engine's locked packages: uv builds `.venv-engines\omnivoice` beside the app's `.venv` (never inside it) on the app's own managed Python and installs exactly the locked set of `scripts\tts\engines\omnivoice` (`pyproject.toml` + `uv.lock`: the 88 packages v0.8.1 pinned, torch and torchaudio 2.8.0+cu128 only from PyTorch's CUDA 12.8 index), downloading them (about 3.7 GB; with the model about 6.9 GB to download and 11.6 GB on disk). No package files are kept. Every installed file is checked against its record, and success needs a proof in the new environment: pinned versions, isolation, imports, a CUDA kernel and an offline model load. Only then are the environment's own receipt and, last, `files/runtime-data/omnivoice/uv-engine-receipt.json` written; readiness requires both. The model and its licences are pinned in `omnivoice_manifest.json`; since v0.8.2 Phase 6 the lock is the one package list (what an engine is judged by and the download shown are read from it) and `omnivoice_packages.json` is retired.
- **Adoption:** an environment at `.venv-engines\omnivoice` that uv built on the app's own Python and that holds exactly the locked set is checked file by file and by the same proof, and adopted without downloading, rebuilding or changing anything.
- **Earlier engines:** an engine v0.8.0-v0.8.1 installed in `.venv\engines\omnivoice` keeps working, unchanged, until the new one is installed to the end; it is then moved whole into `files\runtime-data\omnivoice\set-aside\` with a note, never deleted. If it cannot be moved now it stays where it is, unused, and the setup says so. The first builds' `.venv-omnivoice` is never used and is moved aside the same way once the new engine is proved.
- **Failure, cancel, repair:** Cancel at any step records nothing; a cancelled package install leaves an unfinished environment that the next repair completes. A GPU, memory, timeout or busy failure rejects nothing; Smart App Control first-load refusals are retried. A broken environment is replaced only under repair consent: one the app's own receipt says it built is removed and built again; anything else is set aside whole under `files/runtime-data/omnivoice/set-aside`, never deleted. No NVIDIA GPU makes the component unsupported.
- **States:** ready, missing, unchecked (planned as a check-and-adopt that downloads nothing), damaged, unsupported, busy, unverified.
- **macOS (v0.8.x P4B; v0.8.2 Phase 5B):** the same project's Mac set, 86 PyPI packages (plain torch 2.8.0), with the same 11 model files; uv builds the environment on the app's managed `files/runtime-data/uv/python/<key>/bin/python3.12` with clone links (never hard links). The proof loads the model on the configured device (the Mac's GPU by default) instead of CUDA. Apple Silicon is required; any other Mac is unsupported. The hardware and licence terms shown before Install name the Mac's figures. Not yet run natively on a Mac (owed, Handoff).

### Optional voice setup plan and disclosure
`ACT.TTS.SETUP.PLAN`

- **Purpose:** answers, before anything is downloaded, what each of the five components needs here and what it would cost. This is what Install & Continue and the first-run setup show for review.
- **States:** each component is ready, missing, damaged, unsupported, busy, blocked by a bad transcript bundle, or unverified. Only missing (install) and damaged (repair) plan any download.
- **Outputs:** what would be downloaded, reused, copied, occupied and needed as temporary space. Files shared by the Qwen3 models are counted once. Each figure says how it is known, and unknown is never counted as zero.
- **Behaviour:** planning writes nothing and starts no process. The first-run estimate is a stated upper bound that proves nothing.

### Consent-bound acquisition (no silent downloads)
`ACT.TTS.SETUP.CONSENT`

- **Purpose:** makes "nothing downloads unless you agreed to exactly this" a property of the one path every optional-voice byte passes through.
- **Behaviour:** a confirmation is tied to the exact plan shown. A forged, outdated, altered or enlarged confirmation acquires nothing. A confirmation is used once and never replayed. All network access goes through a gate that refuses any address outside the confirmed files and stops at the confirmed number of bytes. Every write is checked to stay inside its own folder.
- **Differences:** the Qwen3 dialog's Yes and the Edge sentence-data prompt are separate consent routes.

### Setup worker operation and its single outcome
`ACT.TTS.SETUP.OPERATION`

- **Purpose:** runs one plan or install request, from a fresh plan to exactly one result.
- **States:** planning, then validating, then acquiring, then verifying, then succeeded; or refused, cancelled or failed at any step.
- **Behaviour:** an install succeeds only when every chosen component is proved to work afterwards. A failure in one component leaves the others' files untouched. Cancel gives one cancelled result at any point and keeps partial files for a later, newly confirmed resume. The worker runs only in the app's own Python 3.12 environment.

### Local engine health probes and busy detection
`ACT.TTS.SETUP.HEALTH`

- **Purpose:** proves whether the Kokoro and Chatterbox packages load, and whether a component is in use.
- **Behaviour:** probes run in a fresh interpreter with the model hub offline, with a time limit, and can be cancelled. The answer is proved, broken or unproved, and a probe that cannot finish is never called broken. A probe is repeated only while Windows Application Control is still evaluating new files, a limited number of times. A component that someone else holds is reported busy and nothing is fetched for it. An engine proved broken gets no download.

### Pinned model identities and offline reuse
`ACT.TTS.SETUP.MODEL-INTEGRITY`

- **Purpose:** "installed" always means these exact bytes.
- **Behaviour:** every model file has a pinned repository, commit, size and checksum. A file with a different size or content is damaged and is fetched again only under a repair confirmation. A verification record never vouches for changed bytes. A moved upstream branch cannot change what is reported, and a linked cache is treated as unverified. Files that are already verified are reused offline: a second install downloads nothing and runs no pip.
- **Differences:** Qwen3's quick status checks sizes only. The full checksum runs in Check and repair.
- **Records (v0.8.2 Phase 9B-1U):** the small records that vouch for what is installed -- engine receipts, the Kokoro and Chatterbox Turbo model verification records, the Qwen3 models' markers -- are read through one read (`shared/record_access.py`): the ordinary read, unless a caller supplies its own reader for a block. The optional-engines qualification supplies its held reader; a refusal is then an unreadable record (not ready), never followed by a read by path. The application supplies none and reads them as before. Revision 34 includes Qwen3's install completion state among held records. Qualification readiness requires a current model record, bounds record reads and leaves reference content to the two held full readings. A receipt's validity is one rule applied to its bytes (`engine_env.parse_receipt`, `receipt_payload_problem`).

### v3 planner and sealed package authority (retired in v0.8.2 Phase 6)

The v3 planner, its read-only workers, the sealed Qwen3 package authority and the disposable spaCy consumer never had a production caller; with the uv installers (Phase 5A-5D) their pip paths were the last use of the v0.8.1 package lists. The owner approved their retirement in Phase 6, with their two features.

### Voice sample and quality harness (developer)
`ACT.TTS.VOICE-QA-SAMPLES` (not required for release)

A command-line tool that is never imported by the app. It makes one sample per voice for manual listening (34 since v0.8.0; on a Mac the 20 it offers, and a Chatterbox or Qwen3 pattern or evaluation mode is refused there, macOS P4C: a pattern naming such a voice refuses the whole request, in every pattern mode, with exit status 2 before anything runs or is written), plus the Chatterbox evaluations, a quality suite over original test text, and final-acceptance measurements. One failing voice never stops the others. Patterns that select no voice fail (exit 1) in every mode and write nothing; an empty quality or acceptance report is never a success. An OmniVoice sample goes through the production source-to-MP3 path with the `v1` speech-preparation snapshot (v0.8.0 Phase 4).

### Intentional differences from other tools

- Only Kokoro has a speed control. Chatterbox, Qwen3 and OmniVoice have neither speed nor rate.
- The local engines are capped at one file at a time. Edge runs many at once.
- Qwen3 and OmniVoice run out of process in their own environments and can be killed mid-chunk. Kokoro and Chatterbox run in-process and stop between chunks.
- Qwen3 has its own install/repair dialog. Kokoro and Chatterbox are installed only through Install & Continue or the first-run setup.
- Kokoro installs the spaCy English model into its own sibling environment.
- Kokoro and Chatterbox report any non-ready model file as "not installed". Qwen3 distinguishes missing, partly installed and damaged.

### Not verified here

- Real synthesis with installed Kokoro, Chatterbox, Qwen3 and OmniVoice models, and real downloads from the pinned sources. These need the optional-engines qualification; routine tests use stand-ins. The `tts.kokoro-local` journey runs only where Kokoro is installed.
- Windows Application Control on a fresh machine blocking the first load of new native files (fresh-windows qualification).
- Listening quality of every local voice (owner), including the six OmniVoice voices (the v0.8.0 Phase 4 listening pack, pending the owner).
- Qwen3 on any platform other than Windows (refused by design), and Chatterbox on Apple MPS.
- Real GPU memory pressure and machine-wide Qwen3 contention between two Windows users.
