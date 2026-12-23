# Audiobook Creation Tool — Feature Map

> Navigation only: where a feature lives, which source implements it and which tests establish it. One of the five permanent documents.
> The detailed maps stay where the verification gate reads them (`files/dev-work/feature-map/`) and nothing here repeats them; the ledger of
> features and how each is verified is `coverage.json` and is not copied here either.

**Authority.** `files/dev-work/verification-gate/coverage.json` is the only machine-readable record of feature ids, their source and how each is
verified (270 features, 267 release-required). The detailed maps hold prose and name features by those ids. To see how a feature is verified,
look its id up in `coverage.json`. Which verification an agent may run is `files/dev-work/verification-gate/GATE.md`, not this document.
What the application is, and what it must not do, is `Briefing.md`; the history of each feature's changes is in the archive named below.

## 1. Find a tool, its source, its map and its verification

| Tool (launcher) | Source package (`src/act/features/…`) | Detailed map | `coverage.json` tool id | `--component` | Features (required) |
|---|---|---|---|---|---|
| TTS Audiobook | `tts/` (`panel.py`, `plan.py`, `preparation.py`, `dispatch.py`, `worker.py`, `publication.py`, `voices.py`, engines under `tts/engines/`) | `tts-audiobook.md` | `tts-audiobook` | `tts` | 53 (51) |
| M4B Converter | `m4b_converter/` (`panel.py`, `plan.py`, `worker.py`, `processing.py`, `continuous.py`, `commands.py`, `naming.py`) | `m4b-converter.md` | `m4b-converter` | `converter` | 26 (26) |
| MP3 Tool | `mp3/` (`panel.py`, `plan.py`, `workflow.py`, `attempt.py`, `processing.py`, `artwork_control.py`) | `mp3-tool.md` | `mp3-tool` | `mp3` | 28 (28) |
| M4B Maker | `m4b_maker/` (`panel.py`, `plan.py`, `workflow.py`, `preparation.py`, `batch.py`, `processing.py`) | `m4b-maker.md` | `m4b-maker` | `maker` | 29 (29) |
| Cover Image Converter | `cover_image/` (`panel.py`, `plan.py`, `processing.py`, `browser.py`, `browser_model.py`) | `cover-image.md` | `cover-image` | `cover` | 29 (29) |
| M4B Metadata Editor | `m4b_metadata/` (`panel.py`, `plan.py`, `workflow.py`, `preparation.py`, `batch.py`, `processing.py`) | `m4b-metadata-editor.md` | `m4b-metadata-editor` | `metadata` | 31 (31) |
| Launcher | `src/act/app/` | `shared-workflows.md` | `launcher` | `launcher` | 8 (8) |
| Shared machinery (jobs, import, Book workspace, outputs, settings, appearance, Preferences) | `src/act/core/`, `ui/`, `media/` | `shared-workflows.md` | `shared` | `shared` | 31 (31) |
| Installation, launch, repair, engines, packaging | `src/act/runtime/` | `shared-workflows.md` | `setup` | `setup` | 24 (23) |
| The verification gate's own features (`ACT.GATE.*`) | `files/dev-work/verification-gate/` | `README.md` | `verification-gate` | `gate` | 11 (11) |

The component `m4b` runs the Converter, Maker and Metadata Editor together. The launcher lists exactly the first six tools (`src/act/app/launcher.py`, entries
`act.features.tts.panel`, `act.features.m4b_converter.panel`, `act.features.mp3.panel`, `act.features.m4b_maker.panel`, `act.features.cover_image.panel`,
`act.features.m4b_metadata.panel`). The six side by side: `consistency-matrix.md`. The package map and what each layer may import: `Briefing.md` §4 and §6.

## 2. From a source file to its tests, and back

**Feature to source to tests.** In `coverage.json` a feature names its `source` (files and symbols), its `selection` (test modules the router runs when its source
changes or `focused --feature` asks for it) and its `verification` (the exact test ids, journeys and scenarios the full gate requires). Only `verification` is
what satisfies a feature; `selection` is routing.

**Source to tests (`src/act/…`).** The correspondence that holds is the import, one hop, not the file name (`src/act/x/y.py` and `tests/x/test_y*.py` agree for only 18
of 166 modules, and the whole reverse closure reaches 197 or more of the 330 test modules from every module). A change to a module runs:

1. the reviewed feature tests that name it in `coverage.json` (`selection` and `verification`), plus
2. the test modules that import it themselves, within a budget of 40 (a hub imported by more runs its reviewed tests only: `app/launcher`, `core/jobs`,
   `core/output_paths`, `core/importing/importing`, `core/book_workspace`, `core/cancellation`, `core/config`, `media/ffmpeg/utils`,
   `runtime/process/subprocess_utils`), and it always owes
3. the regression `--component` of every tool it serves, listed as an obligation (never run by the change and never dropped).

A module no feature names is a gap, so the plan is INCOMPLETE and nothing is called a pass. To see exactly what a change selects, owes and cannot route, ask the planner:
`env/.venv/bin/python files/dev-work/verification-gate/verify.py --mode changed --plan` (Windows `env\.venv\Scripts\python.exe`); `--base REV` includes commits. A plan is
data, never a PASS. Gate, test-support and developer-tool Python is still routed by the reverse import closure, which finds consumers of a deleted module (Decisions Q10).

**The four modules reached as programs or through others** (exact table in `test_the_real_source_and_test_correspondence_holds_for_every_production_module`):
`features/tts/engines/local_worker`, `runtime/macos/close_terminal`, `runtime/process/entry` and `runtime/process/launch_gate`: their reviewed tests start them as a
child or reach them through other modules, and the tests that mention their path only list it. `media/ffmpeg/macho` used to be a fifth: `test_macos_foundation.py`
tests it directly, so `ACT.SETUP.FFMPEG.HEALTH` now selects that module.

**A deleted or renamed test** is resolved function by function: a successor with a similar body, a recorded retirement (`coverage.json` `macos.census_reconciliation`, the 37
ids that no longer resolve), an owner's redefinition (one, Q2) or unresolved and named. A reviewed feature that still has other tests accounts for what a deleted module verified; that is routing, not proof
that every historical assertion survives (Decisions Q12).

## 3. Detailed maps

| Map | Covers |
|---|---|
| `files/dev-work/feature-map/README.md` | The maps' own index, how the inventory is kept honest, and the verification gate's own features (`ACT.GATE.*`) |
| `files/dev-work/feature-map/tts-audiobook.md` | TTS Audiobook: sources, voices and engines, Edge narration, local engines and their setup, publication, Cancel, Pause, Retry |
| `files/dev-work/feature-map/mp3-tool.md` | MP3 Tool: Books, tracks, metadata, Write ID3 Tags, Combine, artwork, numbering |
| `files/dev-work/feature-map/m4b-converter.md` | M4B Converter: whole book or by chapter, metadata modes, quality, decoding routes, naming and collisions |
| `files/dev-work/feature-map/m4b-maker.md` | M4B Maker: Books, ordering, chapters, metadata, artwork, Build M4B(s), naming and destinations |
| `files/dev-work/feature-map/m4b-metadata-editor.md` | M4B Metadata Editor: Save Tags, Clear All Tags, Remove Series Numbering, chapter titles, artwork |
| `files/dev-work/feature-map/cover-image.md` | Cover Image: browsing, size, crop or letterbox, numbered copies or replacement, corrupt inputs |
| `files/dev-work/feature-map/consistency-matrix.md` | The six tools side by side where a person expects them to behave alike |
| `files/dev-work/feature-map/shared-workflows.md` | Launcher, shared job/log/import/Book/output machinery, settings, appearance, Preferences, installation, launch, repair and optional assets |

## 4. Where the history is

Each v0.9.0 checkpoint's note on what it did to the features and maps (P01-B to P07-C: the removal of Qwen3-TTS and Chatterbox Turbo, the ownership and environment moves, the
`src/act` relocation, the shared services and the six tool packages) is word for word in
`files/documentation-history/feature-map/Feature-Map-v0.9.0-checkpoint-notes-through-P07-C.md` (its cutoff and every other retained record: `files/documentation-history/README.md`). The verification gate's own features: the detailed maps' README.

## 5. Keeping it current

A new or renamed detailed map is added to the table above in the same commit (`tests/repository/test_repository_contract.py` holds this index to the folder's real
contents and the six launcher entries to the real tools). Feature changes are recorded in the detailed map and in `coverage.json`, as `files/dev-work/feature-map/README.md`
describes. This document changes only when the set of tools, maps or the correspondence rule changes; a checkpoint's own note goes in its record, not here.
