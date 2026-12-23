# M4B Converter

Part of the ACT feature map (`README.md`). Written in v0.7.2 Phase 4 from the source, the live widget trees of a running instance, the registered journeys and the existing tests. Each feature is named by its stable id; how it is verified (exact tests, journeys, qualification, owner checks and planned gaps) lives only in `files/dev-work/verification-gate/coverage.json`. A "known gap" below names an open issue in that file's ledger. Nothing here claims a feature passed: a run's `coverage-report.md` says what it satisfied.

## M4B Converter

The M4B Converter turns M4B audiobooks into MP3s, either one MP3 per book (Whole book) or one MP3 per chapter (Split by chapter). The user imports `.m4b` files or folders, picks the output structure, MP3 quality and metadata mode, optionally turns on track numbering, and presses **Convert M4Bs → MP3s**. The run first reads every source (preflight), freezes one immutable plan for the whole run, then encodes each output with FFmpeg (or, for xHE-AAC books FFmpeg cannot decode, with Windows' own decoder feeding FFmpeg) into a numbered run folder. Pause, Resume, Cancel and Retry Failed come from the shared job controls.

Source: the panel is `src/act/features/m4b_converter/panel.py` (`M4BConverterUI`, the window); beside it are `worker.py` (the run's worker side: preflight, plan, attempts, settlement; no Tk, and the one module that reserves the run folder; in the panel until v0.9.0 P06-D), `plan.py`, `destinations.py`, `metadata.py` (the metadata modes), `processing.py` (one output: its passes, the length check, publication; `m4b_execution.py` until v0.9.0 P05-E), `commands.py` (FFmpeg argument lists), `naming.py` and `continuous.py` (the one-decode split route, v0.7.2 Phase 7B) (these three under `src/act/media/m4b/` until v0.9.0 P06-D); under `src/act/media/m4b/` are `probe.py` (one FFprobe read per source, and where its audio really ends) and `source.py` (what it reports), `chapters.py` (chapter model, validation, timeline, segment times), `nero.py`, `execution.py` (running and stopping one FFmpeg) and `winaudio.py` (Windows Media Foundation decoding); the success-only numbering is `src/act/core/numbering.py`. The private staging the Maker and the Metadata Editor use is `src/act/core/staging.py` (in `act.core` since v0.9.0 P05-D).

### Converter panel, layout and appearance

`ACT.CONVERTER.LAYOUT`

- **Purpose:** the panel the launcher embeds, plus a standalone `main()` for running the tool on its own.
- **How to reach it:** choose M4B Converter in the launcher.
- **Layout:** four sections: 1. Sources, 2. Conversion & Metadata, 3. Output & Run, and Activity on the right. The arrangement (wide, split or stacked) is chosen from the widgets' measured sizes; there is no whole-panel scrollbar. At the launcher's sizes from 920x600 up, every required control stays on screen and the list and log keep usable heights. On macOS (v0.8.2 Revision 51, owner decision) a larger window never shrinks the list: the vertical workflow is used only once its list is at least as tall as the split arrangement shows it in the 1120x800 minimum window.
- **Appearance:** Light/Dark switches in place; imports, selections, options, log text and a running job are untouched.
- **Persistence:** only the shared appearance setting.

### Import M4B audiobooks

`ACT.CONVERTER.IMPORT`

- **Purpose:** build the queue of books to convert with the shared importer.
- **How to reach it:** section 1: Add Files…, Add Folder…, Move Up, Move Down, Remove, Clear All; options M4B audiobook, Include subfolders, Include hidden folders, Allow duplicate files; Cancel Import while a scan runs.
- **Inputs:** only `.m4b`. Other extensions are refused by the shared validator, not just hidden by the dialog filter. Add Files keeps the dialog's order; Add Folder recurses by default.
- **Safety prompts:** scanning a whole drive or the home folder asks first (declining starts nothing); a very large result asks before anything is added.
- **States:** the list and options lock while a conversion runs; Cancel Import stays usable and cancels only the scan.
- **Persistence:** the last folder chosen in either dialog (`m4b_converter.input_dir`). The queue is not saved.

### FFmpeg readiness check

`ACT.CONVERTER.FFMPEG-READY`

- **Purpose:** show the FFmpeg state when the tool opens and refuse to start when FFmpeg is not verified.
- **Behaviour:** the shared status line is written to both log panes on opening. Convert requires a *verified* FFmpeg (one this machine has actually run), not merely a found one; otherwise an "FFmpeg is not ready" error appears and no run starts.
- Convert with an FFmpeg pair nobody proved shows "FFmpeg is not ready" and starts no worker, reserves no folder and runs no command (ACT72-051, v0.7.2 Phase 6).

### Whole book: one MP3 per audiobook

`ACT.CONVERTER.WHOLE`

- **Purpose:** one MP3 of the entire book.
- **How to reach it:** section 2, Output structure → Whole book (the default).
- **Output:** `<source stem>.mp3` per usable book, covering the source from 0 to its full duration, encoded in one FFmpeg pass with no seek. The chapter map, chapter titles and cover are kept unless Write none is chosen.
- **States:** the mode is one choice for the whole run, frozen at Start, and locked while running.
- **Failure:** a failed or cancelled book leaves no MP3 under its final name.

### Split by chapter: one MP3 per chapter

`ACT.CONVERTER.SPLIT`

- **Purpose:** one MP3 per chapter so each chapter is a track.
- **How to reach it:** section 2, Output structure → Split by chapter.
- **Output:** a folder per book named for the source file's stem, holding `NN - <chapter title>.mp3` (at least two digits; order restarts at 01 per book). The outputs tile the whole book: audio before the first chapter belongs to chapter 1, any gap belongs to the chapter before it, and the last output ends at the source's end. Each output has its own chapter title and track number and never carries the book's chapter map.
- **Failure:** if any chapter of a book fails or is cancelled, that book's finished chapters are removed so a partial book never looks complete; other books are untouched.
- **Difference:** per-book folders were a maintainer ruling after a flat 12-book split proved unusable; Whole book stays flat.

### Books without chapters

`ACT.CONVERTER.CHAPTERLESS`

- A book that is read correctly and simply has no chapters is a success in both modes.
- In Split by chapter it becomes one file, `<stem>/<stem>.mp3`, with a log note that it had no chapters. It is treated as a whole book, not a fragment: no structural track, no whole-run number.
- A book that could not be read is never treated as "chapterless".

### MP3 VBR quality

`ACT.CONVERTER.QUALITY`

- **How to reach it:** section 2, MP3 quality spinbox ("VBR 0–9, lower is better"); default 2 (about 190 kbps).
- **Output:** every output of the run is encoded with libmp3lame at `-q:a <quality>`, on both decode routes. Never a constant bitrate.
- **Invalid values:** a typed value outside 0–9 is clamped at Start and a non-number becomes 2.
- **Persistence:** not saved; each session starts at 2.
- A typed quality outside 0-9 is held to the nearest end and anything that is not a number becomes 2, as the encoder's own command line shows; it is corrected without a word, unlike the other tools, which refuse (see the consistency matrix; ACT72-051, v0.7.2 Phase 6).
- **The typed value reaches the encoded file (v0.9.0 D-90-1-R2).** On the journey's own book (`book-m4b`, mono tones, 15.691 s) through the real panel and FFmpeg 9.0.1 (Windows): typed 5 encodes at 51,956 bit/s, the default 2 at 78,524 bit/s, both below the journey `converter.whole-book-replace-metadata`'s 160 kbit/s criterion, which therefore cannot tell a typed value from an ignored one on that book. `test_m4b_converter_journey_equivalents.py` keeps the journey's criterion and adds the comparison that can (typed at most 0.80 of the default on the same audio). FFmpeg's encoder writes no quality value in the file's Xing header (its quality field is 0), so the bit rate is the evidence. Native macOS (D-90-1-R3, FFmpeg 9.0.1 Riedl build): typed 5 at 51,930 bit/s (101,855 bytes), the default at 78,538 bit/s (154,043 bytes), ratio 0.66; with the typed value ignored by the command builder both are 78,538 and the comparison fails.

### Metadata mode: Preserve, Replace, Write none

`ACT.CONVERTER.METADATA`

- **How to reach it:** section 2, Metadata → Preserve source / Replace with the values below / Write none, and the Title, Artist, Album Artist and Album fields.
- **Preserve (default):** carries only the source's title, artist, album artist, album and a bare track number; a filled field overrides its own value.
- **Replace:** writes only what was typed; blank fields stay absent.
- **Write none:** no tags, no chapter map, no cover. FFmpeg's own encoder tag always remains.
- **Always:** no other source tag reaches an MP3 (no Audible IDs, MP4 brands, genre, comment, narrator). Split outputs never carry the book's title, only their own chapter title and track. Every tagged output is ID3v2.3, which Windows Explorer reads.
- **Fields:** disabled (never hidden) under Write none and during a run; typed text is kept.
- **Persistence:** not saved; each session starts on Preserve with empty fields.
- The Title field is labelled "Title", like its neighbours: blank keeps the source title under Preserve and writes none under Replace; no filename is substituted (the label promised one until v0.7.2 Phase 6, ACT72-028).

### Chapter markers and titles in whole-book MP3s

`ACT.CONVERTER.CHAPTER-MAP`

- Whole book under Preserve or Replace keeps the source's chapter map with unchanged timing, and writes every chapter title back explicitly (the metadata allowlist would otherwise strip them).
- Write none and all split outputs carry no chapter map.
- An output with a chapter map is ID3v2.3 even when it has no text tags.
- Non-ASCII chapter titles are read and written exactly; an untitled chapter stays untitled.

### Embedded cover art

`ACT.CONVERTER.ARTWORK`

- Follows the metadata mode; there is no separate artwork control.
- The cover is the one stream marked as an attached picture; ordinary video is never treated as artwork. It is copied, never re-encoded.
- Preserve and Replace keep it; Write none drops it. A book with no cover converts normally. A book with more than one cover is refused at preflight in every mode rather than guessing.
- Whole book: the cover rides in the single encode, read from a second opening of the same file (reading it from the same input truncated long books). Split: each chapter is encoded first, then the cover is stream-copied on in a second pass that leaves the audio bit-identical.

### Auto-number tracks

`ACT.CONVERTER.NUMBERING`

- **How to reach it:** section 2, Auto-number tracks and Start #.
- **States:** off by default, Start # 1. Applies only to Whole book; no effect in Split by chapter or under Write none.
- **Behaviour:** each successfully written book takes the next number; a failed, refused or cancelled book consumes nothing, so there are no gaps. A retry continues from where the run got to. Filenames are never numbered.
- **Persistence:** not saved.
- A typed Start # below 1, or one that is not a number, becomes 1 in the frozen run, without a word (ACT72-051, v0.7.2 Phase 6).

### Run output folder and Open Output Folder

`ACT.CONVERTER.OUTPUT-FOLDER`

- **How to reach it:** section 3, the read-only Output field and Open Output Folder. The base folder is set in Preferences & Data.
- **Behaviour:** each run gets `<output base>/M4B-Converter-Outputs/M4B-Converter-N/`, reserved only after preflight finds something usable; a run where every book is refused creates no folder. A run keeps the base it started with even if Preferences change mid-run; the next run uses the new base. A finished or cancelled run asks Explorer to show its folder without waiting for it: the closing line is written and the controls are released first, and a folder that cannot be opened is said in the Activity log (v0.7.2 Phase 8, ACT72-062).
- **Open Output Folder:** reveals the last run's folder, or the tool folder before any run; shows an "Output folder" error if it cannot be created. It never locks.
- Before any run it reveals the tool's own folder, made so the person lands somewhere real; after a run, that run's folder; a folder that cannot be made shows "Output folder" and reveals nothing else (ACT72-051, v0.7.2 Phase 6).

### Output names, book folders and collisions

`ACT.CONVERTER.NAMING`

- Whole: `<stem>.mp3`. Split: `NN - <title>.mp3`; slashes in a title become " - ", a blank title becomes "Chapter N", and the shared sanitiser handles illegal characters, reserved names and length.
- Directly added files land flat in the run folder; a folder import mirrors its sub-folders; several imported roots get separate containers.
- One collision domain per run: same-named books or folders get `-1`, `-2` suffixes, and an existing file is never overwritten. No output can be one of the run's sources, including a book refused at preflight, the same file in other letter case or reached through a folder link (checked through one index per plan and per attempt since v0.8.2 Checkpoint 5, `ACT.CONVERTER.SCALING`).
- Names are frozen at Start; a retry reuses them exactly.

### Start a conversion: preflight and a frozen plan

`ACT.CONVERTER.START`

- **How to reach it:** section 3, Convert M4Bs → MP3s. An empty queue shows "No files".
- **Behaviour:** the queue and every option are read once at Start; changing them afterwards cannot affect the run. Every source is then read on a background thread ("Examining the imported audiobooks…", no progress total yet). Only after that is the run folder reserved and every destination planned, and the progress total becomes the number of planned outputs.
- **States:** inputs and options lock while running and unlock when the run settles (Succeeded, Completed with failures, Failed or Cancelled), even after an unexpected internal error, which is logged as "The run did not complete."
- **Failure:** one book failing never stops the others.

### Exact chapter boundaries (output-side seek, or the same samples from one decode)

`ACT.CONVERTER.PRIMING`

- **Seeking route** (every book the continuous route does not take): each split chapter is cut with `-ss` placed after `-i` and the length given as `-t`. Seeking before `-i` is about a hundred times faster but was measured to drop or fade audio at chapter starts (AAC decoder priming) while still reporting correct durations.
- Boundaries are the chapter starts copied exactly, written to the microsecond; adjacent chapters neither lose nor repeat audio, and chapter 1 starts at the very beginning.
- **Continuous route** (v0.7.2 Phase 7B, eligible books only; see `ACT.CONVERTER.SCALING`): there is no seek. Chapter *k* is exactly the decoded samples the output-side seek selects, from the same `-ss`/`-t` strings: first sample `half_up(S × rate)`, count `half_up(D × rate)`, cut at absolute positions, never by adding up rounded durations. Neighbours whose rounding overlaps or gaps by a sample are reproduced as the seek does (FFmpeg's own seek was checked at exact half-sample ties). Every output is byte-identical to the seeking route's.
- **Cost of the seeking route:** about 1.3–1.6 s of extra decoding per hour of audio before each chapter (Phase 7A); the continuous route removes it where it applies.

### Codec compatibility: FFmpeg AAC and the Windows xHE-AAC decoder

`ACT.CONVERTER.DECODE-COMPAT`

- Ordinary AAC books are decoded by FFmpeg and never take the Windows route. A split AAC-LC book may be decoded by FFmpeg once rather than per chapter (`ACT.CONVERTER.SCALING`); the Windows route and every other codec are not touched by that.
- xHE-AAC books that this FFmpeg cannot decode completely (it silently lost about 24% of a measured book) are decoded by Windows Media Foundation when the machine can: once per book, with split chapters cut from the decoded audio and piped into the same encoder, quality, metadata, chapters and cover. The log notes that Windows decoded it.
- With no capable decoder (for example a Windows N edition without media components) the book is refused at preflight, nothing is created, and it is not retryable.
- A decoder failure fails the output even if FFmpeg exits 0. A wrong-length output names xHE-AAC as the cause only when the plan established it.
- **The real decoder (v0.7.2 Phase 8, ACT72-048):** the production reader decodes real books in the suite, held to the container's own frame count and to FFmpeg's decode of the same file, and the whole Windows route runs on a real book through the real panel. Those books are AAC-LC, the one codec both decoders read, because no xHE-AAC file can be generated here. The reader now reports the format of the bytes it delivers and refuses a later change (ACT72-065).
- **Still the owner's:** an xHE-AAC book cannot be made by any tool available here, so a real xHE-AAC conversion is a recorded qualification on the owner's own file and a listening check, never a routine test.

### Malformed chapter lists are refused

`ACT.CONVERTER.CHAPTER-VALIDATION`

- Chapter starts must be finite, not negative, before the end of the audio and strictly increasing. Otherwise the book is refused at preflight, in either output structure, before any folder exists. Nothing is sorted, clamped or dropped to make a list pass.
- The Summary gives one sentence; Details names the offending chapter. Not retryable in place; a corrected file needs a new run.
- The refusal says only that the chapter list is not usable: Whole book refuses the same file, so no mode is offered (ACT72-026, fixed in v0.7.2 Phase 6).
- Since v0.7.3 a refused list can be replaced by an independently validated Nero table (next section), which must pass these same rules.

### Recover an independently validated Nero chapter table (v0.7.3)

`ACT.CONVERTER.NERO-RECOVERY`

- When strict validation refuses a book's chapter list, the Converter may read one separately stored Nero chapter table (`moov/udta/chpl`) tied to the probed QuickTime audio track. The table must pass the same validator, start at zero and give every chapter a positive sample span. Valid lists and chapterless books never take this path.
- Anything ambiguous, corrupt or truncated, a missing or contradictory duration, or more than one audio stream keeps the original refusal, and Details adds why recovery was refused.
- The log says "Using the independently validated Nero chapter table." The original probe answer and the recovery diagnostic are kept. Split and Whole both use the recovered timeline; Whole writes it as chapter navigation without moving the audio payload.
- Cancel after the navigation write publishes nothing; a failed navigation write leaves the destination and the Retry Failed plan as they were.
- The module is `src/act/media/m4b/nero.py`, read only by the probe and the segment executor.

### Unreadable or corrupt sources

`ACT.CONVERTER.CORRUPT`

- A file FFprobe cannot read, a file with no audio and a file with no usable length are each refused at preflight with their own reason; the rest of the run continues.
- **A damaged or cut-short book is never published short (v0.9.0 P06-D, ACT72-083).** A file whose audio stops before the end it declares (an unfinished download or copy: it opens, declares the whole book, and FFmpeg converts it to the cut without a word) is refused at preflight: "This file ends before the audio it declares, so it is incomplete (it may not have finished downloading or copying). Nothing was converted from it." Not retryable; nothing is reserved for it. A book whose audio FFmpeg's own decoder rejects in part (`-max_error_rate 0`) is refused at the output holding the damage: "<name> was not written: part of the source's audio could not be decoded, so the source is damaged or incomplete." Nothing of that book is published, it consumes no number, and it stays a Retry Failed candidate. A route with a chosen decoder (macOS `aac_at` for xHE-AAC) is not made strict. Until P06-D one bad frame or a 2.9% truncation went through and the run said it succeeded.
- If nothing is usable, nothing is converted and no run folder is created ("Nothing could be converted, so no output folder was created.").
- Refused books count as failures but are not offered for Retry Failed. Sources are never modified.

### Safe output writing: temporary file, length check, rollback

`ACT.CONVERTER.SAFE-PUBLISH`

- Each output is written to a temporary file beside its destination and moved onto its final name only after FFmpeg (and any cover pass) succeeded and the finished file, measured by decoding it (an owned child the run's Cancel stops), holds what the plan froze from the source: its chapter span, or for a whole book the audio the stream declares. It may be short by at most 2,048 samples at the source's rate once and once more per minute of audio (a book joined by stream copy declares about that much more than decodes at each join, with no audio missing), and long by that and 0.5 s, at any length; an output that cannot be measured is refused. (v0.9.0 P06-D, ACT72-083; until then a 3% allowance on the header's duration, with spans of a second or less not judged.)
- A failed, cancelled or wrong-length output leaves nothing; an existing file at the planned name is never overwritten (the output fails instead). The finished file gets its name by one operation that itself refuses a name that is taken (`output_paths.publish_new`: Windows' rename without replacement), so a file that takes the name after the Converter looked, even in the instant before the move, is kept byte for byte and that output fails with "already exists, so it was not replaced." (v0.7.2 Phase 9, ACT72-074; until then the look was followed by a replace). The frozen plan is not renumbered, and Retry Failed lands at the same name once it is free.
- One failed chapter removes that book's already-written chapters; other books are untouched.
- FFmpeg's messages go to a temporary file, and only a bounded tail reaches Details.
- **Difference:** this is the Converter's own publication path; it does not use the Maker/Metadata Editor staging folder.

### Activity transcript and Clear Log

`ACT.CONVERTER.ACTIVITY`

- Summary shows the run's progress and results; Detailed shows the per-file transcript and every FFmpeg command line, which never appear in Summary.
- A failure is named by book and output in Summary (for example "A.m4b: A.mp3 could not be written."), with the exit code and FFmpeg's last lines in Detailed.
- The FFmpeg status line on opening and the run's closing line appear in both panes.
- Clear Log clears the visible text only and never locks. History is capped at 400 lines per pane.
- After a run, Summary shows the run's lines, its end once, then "All done." (ACT72-018, fixed in v0.7.2 Phase 6). Log following is the shared view's (ACT.SHARED.LOG-VIEW).

### Pause and Resume

`ACT.CONVERTER.PAUSE`

- Pause is a request: the status reads "Pause requested." until the run reaches the next boundary (between books while reading sources, between outputs while converting), then "Paused". The FFmpeg encode in progress is never suspended or killed by Pause.
- Resume continues the same run. Cancel works while paused. Pause is offered only while a run is going.
- A paused run does not survive closing the application.

### Cancel a conversion

`ACT.CONVERTER.CANCEL`

- The shared Cancel button. Cancel takes effect at once: a running FFmpeg is asked to stop, killed after 5 seconds if it refuses, and always reaped.
- The interrupted output and the rest of that book are removed; books already finished stay. No further book starts. Cancelling while sources are still being read reserves no folder.
- The run shows Cancelled only after cleanup; books never reached are "not attempted", not failures.
- **Cancel and the last step have one order (v0.7.2 Phase 9, ACT72-071).** Once an output's last FFmpeg pass has ended there is no process left to stop, so Cancel is asked again before the finished file is measured and after; then the commit is authorized in one step under the lock the Cancel latch is taken under, and only an authorized commit gives the file its name. The panel's own Cancel latch is set under the lock the worker holds while it reads that latch and asks for the authorization, so a Cancel is wholly before or wholly after each decision and the latch can never be set between a clear reading and a granted commit (v0.7.2 Phase 9 remote re-review, ACT72-071); the lock is held for no file operation, so Cancel stays immediate. A Cancel that came first publishes nothing, that book is taken back and the run settles Cancelled, on the last book as on any other (until this phase a Cancel pressed while the last file was being measured was followed by that file being published and the run reported as succeeded). An authorization that came first has won: that one output is published whole and stays, like every output finished before a Cancel, and nothing after it starts.
- **Same as:** the M4B Maker and MP3 Tool, which also stop a running FFmpeg step since v0.7.2 Phase 6C (ACT72-023); the Converter keeps its own runner. The commit authorization is the one narration publishes through (`ACT.TTS.CANCEL.PUBLICATION`).
- The log says "Cancelling… stopping the file being converted now; its book is taken back, and books already finished are kept." (ACT72-027, fixed in v0.7.2 Phase 6; it used to promise to stop after the current file). (A cancelled or failed split book's empty folder is removed since v0.7.2 Phase 6, ACT72-029.)
- **The 5 s budget from the click (v0.9.0 D-90-1-R2).** `test_m4b_converter_journey_equivalents.py` holds the journey `converter.cancel-during-encode`'s budget: the run's own Cancel control clicked on the Tk thread while its worker thread encodes a late chapter must reach CANCELLED within 5 s, with every FFmpeg of the run already reaped. Measured on Windows: at most 0.11 s on both routes. The journey's books stay on the seeking route in production (too little to gain), and the journey's looped long book is refused by the continuous route ("timestamps not proven"), so the continuous case uses `test_m4b_continuous`'s recipe with 90 s chapters, decoder and encoder both running at the click. `test_m4b_continuous.py`'s late-chapter test keeps its own 10 s bound unchanged. Native macOS (D-90-1-R3): 0.11 s and 0.12 s, a seeking encoder working at the click, nothing left running; this Mac's FFmpeg build is not qualified for the continuous route, so its `[continuous]` case proves the seeking fallback there, not the continuous route.

### Retry Failed

`ACT.CONVERTER.RETRY`

- Offered only after a run completed with failures that happened while converting. Books refused at preflight are never retryable; they need a new run.
- A retry repeats only the failed books from the original plan, at the original names in the original run folder, whatever has changed in the list, options or Preferences since.
- Results add up across attempts: earlier successes stay, a book that fails again keeps being offered, numbering continues.
- If a retryable book somehow has no plan entry, a "Retry Failed" error asks for a new run and nothing is re-read or re-planned.
- Pause and Cancel work during a retry.

### Closing the Converter while it works

`ACT.CONVERTER.CLOSE-DURING-WORK`

- Closing the window during a run (including a paused run or a retry) behaves like Cancel: the running FFmpeg is stopped and reaped, the worker is waited on for up to 5 seconds, and the importer, job controls and scheduling are shut down.
- The application exits cleanly with no window and no FFmpeg of its own left running. The launcher-wide backstop is `ACT.SHARED.CLOSE-DURING-WORK`.
- A split chapter's encoder reads its audio from the application through a pipe, so it reaches the end of its input and ends when the application does, even without either stop (measured in v0.9.0 D-90-1). Its partial chapter is never published.

### Long books and many chapters

`ACT.CONVERTER.SCALING`

- Long split runs must produce every chapter with exact boundaries; the Windows decoder route streams in small chunks and never writes the decoded audio to disk; the ETA is based on measured time per output.
- **The continuous route (v0.7.2 Phase 7B, ACT72-012).** The seeking route decodes everything before each chapter again (1.3–1.6 s per hour of prefix, per chapter: chapters × book length). An eligible split book is instead decoded once by FFmpeg, to its own float samples, and each chapter's samples are cut from that stream and piped into the same per-chapter encoder (`pcm_argv` through `run_argv_streaming`, the Windows route's seams). The cover pass, the measurement and drift guard, staging, refusal and publication are the seeking route's, unchanged; every output is byte-identical.
- **Which books.** Decided once at preflight and frozen into the plan (a retry keeps it): split mode; a chaptered book; FFmpeg's own decoder (not the Windows route, no other decoder); one AAC-LC audio stream in float planar samples; a sample rate LAME takes as it is (8–48 kHz); mono or stereo with that standard layout; time base 1/rate, start 0, priming of one AAC frame by edit list or none; a packet scan (one ffprobe, cancellable, between sources) proving every timestamp is the running sample count and the total is the declared one; an FFmpeg build the route is qualified on (by SHA-256: today gyan.dev 9.0.1 full_build, the portable pin); and enough to gain: the prefix (every chapter's start added up) less twice the book's length, because moving the whole book through a pipe costs about 1.4 decodes per second of book (measured), must reach the calibrated threshold, so a short book, or a long book of a few long chapters, keeps the seeking route. Anything else, or anything that cannot be proven, takes the seeking route, byte for byte.
- **Bounded.** At most a 256 KiB block and one second of already-read audio are held (under 1 MiB); nothing is written to disk; the pipes are the back-pressure.
- **Never a quiet shortfall.** End of stream counts only if the decoder exited 0 with exactly the declared samples. A short feed, a stream ending part-way through a sample, a failed or killed decoder fail the chapter, and the book is taken back as for any failed chapter; Retry Failed starts a fresh decoder. A book whose audio frames are damaged (FFmpeg skips them and still exits 0) therefore fails on this route, where the seeking route had no such check.
- **Cancel** stops the encoder and the decoder and reaps both; Pause waits between outputs as before (the decoder simply waits on its pipe).
- **Measured and qualified:** the m4b-scaling qualification (`files/dev-work/verification-gate/scaling/`) with the frozen budgets T1–T8 and T1b passed on HOME-PC on 2026-11-10 (79 of 79 checks, 207 runs; 6 h/48 chapters 2.16× faster, 1,000 chapters 2.88×, every output identical to the pinned reference); baseline, design and results: `files/plans/ACT-v0.7.2-Phase7A-M4B-Converter-Baseline-and-Design.md` section 13. Phase 8 corrected how that scenario measures T4 (memory, no PCM on disk) and T5 (staged bytes), not what it requires: the harness no longer reads its own open handles as the job's memory, counts the console host Windows starts with the decoder, and reads staged bytes exactly instead of sampling them (`files/dev-work/verification-gate/scaling/README.md`; ACT72-068, ACT72-069). Phase 9 corrected that exact reading after the independent review (ACT72-073): it is now taken before every removal, rename, truncation and writing-open the Converter's process makes, not before two helper functions only, and is held to Windows' own report of the output base; and T5 is judged as it was frozen, the exact peak of everything staged no higher than the seeking route's, with no allowance (Phase 8 had allowed FFmpeg's diagnostics files 5 % apart from the media). The scenario's result on the release candidate is recorded in `md-instructions/Handoff.md`.
- **Many books, many outputs: the input check is one lookup (v0.8.2 Checkpoint 5).** Every planned output is checked never to be one of the run's books. That check used to read every book's location again for every output, twice while planning (`m4b_destinations.plan_outputs`, then `m4b_plan.assemble_plan`'s final check) and once more as each output was written (`convert_segment`, the Converter's `processing.py` since v0.9.0 P05-E): D outputs from N books cost 3·D·(N+1) path resolutions (measured at fee286f: 250 whole books planned in 20.9 s, 1,000 in 348 s; 100 books × 20 chapters in 64.5 s). Now `assemble_plan` builds one `act.core.output_paths.InputIndex` over every frozen occurrence (usable or not) before the run folder is reserved, both planning checks use it, and each attempt builds one more for execution; the checks are one lookup each. Measured after (HOME-PC, median of 3): 1,000 whole books 0.93 s, 5,000 whole books 5.4 s, 250 books × 20 chapters (5,000 outputs) 5.7 s, 117 books in sub-folders × 20 chapters 3.6 s; normalisations about 5 per output plus one per book. Destinations, chapter order, book folders and every refusal are exactly the one-shot check's (byte-identical mappings in eight scenarios against fee286f; a one-shot oracle in `test_m4b_converter_input_index.py`). Planning still runs on the Converter's worker after preflight, as before.
- **Ending a run** that has an output folder asks for it to be shown (`_pump_queue`, "done", `_reveal`) on both routes. Until v0.7.2 Phase 8 that call was `os.startfile` on the Tk thread, and a slow or restarting Explorer held the window until it answered (36.9 s measured under an Explorer flood in Phase 7B; ACT72-062). The shared helper now makes the call on a background thread, one folder at a time.

### Intentional differences from other tools

- The Converter writes variable-bitrate MP3 (`-q:a`, user-chosen 0–9), not the TTS tool's constant bitrate.
- It imports only `.m4b`.
- Pause waits for the next output boundary; Cancel interrupts the running FFmpeg, as the Maker and MP3 Tool now also do (ACT72-023).
- Auto-number is off by default and applies only to Whole book; split outputs use chapter order as the track.
- Preserve is an allowlist (title, artist, album artist, album, track); narrator, genre and other true but unsupported fields are dropped on purpose.
- Books refused at preflight are not retried in place; only conversion failures are.
- The run folder appears only after preflight; a run of unreadable books leaves no folder.
- Outputs are published from temporary files in the destination folder, not through the Maker/Metadata Editor staging pattern.

### Not verified here

- Real Windows Media Foundation decoding of a real xHE-AAC book (owner's real-book check; no automated coverage).
- 1000+ chapter and multi-hour split runs, and the continuous route's speed and output identity at scale (the m4b-scaling qualification, run on its own, not by the routine gate; it passed on HOME-PC on 2026-11-10 and must run again for another machine, FFmpeg build or route change).
- The continuous route is qualified per FFmpeg build. The Riedl 9.0.1 macOS build is not qualified: the macOS Converter is seeking-only for v0.9.0 (owner, P04-F26). The fallback and FFmpeg's own seek are proved there on real media; the 14 continuous-route proofs are required on Windows only. HE-AAC and xHE-AAC keep their existing routes. [Independent review](../../plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-independent-review-revision-39)
- Visual approval of the captured screenshots and display scales other than 100% (owner).
- macOS behaviour, including the aac_at xHE-AAC route (not a qualified platform).
- No native journey yet presses Pause/Resume, Retry Failed, Auto-number tracks or Open Output Folder in the Converter, or converts a chapterless or malformed-chapter book; those rely on automated tests only.

The Maker and Metadata Editor's private staging and whole-Book publication (`ACT.SHARED.M4B-STAGING`) lives in `src/act/core/staging.py` (until v0.9.0 P05-D `src/act/media/m4b/staging.py`), which the Converter does not use; it is described in `shared-workflows.md`.
