# Audiobook Creation Tool — Briefing

> **Audience:** a new AI session or contributor. **Purpose:** what ACT is today, what must not change, where the authoritative detail
> lives. Live state and the next action are in `Handoff.md`; history in `Changelog.md`; standing decisions in `Decisions.md` (start at its
> index); the application's feature inventory in `Feature-Map.md`.
>
> **Earlier text.** This Briefing was compacted in v0.8.2 Phase 0B. The previous 1,794-line version (per-version histories, the old
> architecture narrative, retained follow-ups) is recoverable with
> `git show 85462005bc203e6b33fd975e2709fe3d9014b7b3:md-instructions/Briefing.md`. Open items from it moved to `Handoff.md` (open issues) and to
> "Known limits" below; decisions to `Decisions.md`.

Status words used below: **Implemented** (in the shipped code), **Approved future** (owner-approved, not built), **Pending decision**
(feasibility or owner choice unresolved), **Retired** (history; no longer in production).

## 1. What ACT is

A desktop application for Windows and Apple Silicon Macs that turns PDF and TXT books into narrated MP3 audiobooks and prepares audiobook
files: combining, converting, tagging and building M4B. Its users are **non-technical**: they download a ZIP, extract it, double-click one
setup/launch file and use one window. No terminal, no console flashes, no manual installs, nothing silently overwritten. The current release is
**v0.8.2** (published 2026-12-02, Windows and macOS ZIPs; tag `v0.8.2` at `7f7ffc9`, archives built from `2aadeaa`; merged into `master`).
**v0.9.0 is in progress on branch `0.9.0`** (P00 planning and P01-A verification diet done 2026-12-02; P01-B moved Qwen3's shared infrastructure into engine-neutral
modules 2026-12-03, no behaviour change; **P01-C removed Qwen3-TTS completely 2026-12-03 and P01-D Chatterbox Turbo 2026-12-04;
P01-E, 2026-12-04, consolidated the three remaining engines, completing P01 (QUALIFIED PASS on review); P02-A, 2026-12-04, retired cross-version migration (QUALIFIED PASS on review); P02-B, 2026-12-04, retired mandatory offline-first installation gating (awaiting review); P02 paused 2026-12-04 for two corrective checkpoints, FIX-MP3-01 (MP3 length checks; no defect in real outputs) and P02-B-R1 (installation ownership made specific to this copy), both done; P02-B-R1's review findings A-K corrected by P02-B-R2 (2026-12-05: one external ownership record by directory identity; both launchers on the app's own exact managed Python); qualified natively on macOS and Windows the same day; P02-B accepted with qualifications, FIX-MP3-01 and P02-B-R2 accepted; P02-C, 2026-12-05, simplified current-version repair: a voice engine's folder is the app's only by its ownership record (`files/runtime-data/<engine>/environment.json`), anything else there is preserved and refused (accepted with qualifications); P02-D, 2026-12-05, closed the installation phase (QUALIFIED PASS / ACCEPTED, with all of P02); P03-A, 2026-12-06, made `scripts/shared/env_paths.py` the one environment path authority and moved the six dependency manifests and locks into `env/` (QUALIFIED PASS / ACCEPTED); P03-B, 2026-12-06, moved the app's own uv, managed Python and package cache into `env/` (`env/uv`, `env/python`, `env/cache/uv` and the verified archive `env/cache/mirror` beside it) with stage 0 and both launchers (reviewed FAIL / HOLD on one macOS stage-0 defect, corrected by P03-B-R1 the same day; P03-B QUALIFIED PASS / ACCEPTED, P03-B-R1 PASS / ACCEPTED); P03-C, 2026-12-06, moved the generated environments into `env/` (`env/.venv`, `env/.venv-engines/<engine>`, the repair's transaction folders) as a path change only, with provisional long-path constants until P03-D measures (QUALIFIED PASS / ACCEPTED); P03-D Windows, 2026-12-06, accepted the env/ layout natively on Windows (a fresh install with all three engines, independent repairs and refusals, offline narration), measured the path depths (app folder limits 82/116, OmniVoice 79/115) and moved the canonical development checkout onto `env/.venv` (QUALIFIED PASS / ACCEPTED); P03-D macOS, 2026-12-07, accepted the env/ layout natively on Apple Silicon (a fresh install from an extracted candidate with all three engines, OmniVoice on MPS, offline narration under a deny-network sandbox, independent repairs, interrupted- and failed-repair recovery, refusals and Clear Downloaded Data) and moved the canonical Mac checkout onto `env/.venv` with the developer profile (QUALIFIED PASS / ACCEPTED, as is P03)**; P04, the `src/act` package, and P05's six shared-service checkpoints since; see §11): this Briefing describes the branch's code
where a checkpoint has landed (the engine roster, §§3-6) and otherwise the v0.8.2 code, which is the v0.9.0 baseline. The source is GPL-3.0; it credits epub2tts-edge, edge-tts and Kokoro-82M.

Owner ground rules: every dependency exactly pinned; the repository root stays minimal; Tkinter/ttk is the only GUI toolkit; commits carry no AI
co-author trailer (Decisions, 2026-07-07).

## 2. The six tools (Implemented; `src/act/app/launcher.py` lists exactly these)

| Tool | Module | Job |
|---|---|---|
| TTS Audiobook | `src/act/features/tts/` (`panel.py` and four modules: `plan`, `preparation`, `dispatch`, `worker`) | PDF/TXT to MP3 through one unified file-and-folder queue; output `<stem>-<voice label>.mp3`; Pause, Cancel, Retry Failed; whole-file concurrency. Its GPL provenance is kept; EPUB input was retired in v0.6.1 |
| M4B Converter | `src/act/features/m4b_converter/` | M4B to MP3, whole book or split by chapter on the complete timeline; metadata Preserve, Replace or write none over a five-field allowlist |
| MP3 Tool | `src/act/features/mp3/` (`panel.py` and five modules) | Multi-Book workspace: Write ID3 Tags, Combine MP3s into one MP3 (fast or safe route), artwork, numbering |
| M4B Maker | `src/act/features/m4b_maker/` (`panel.py` and five modules) | MP3s to a chaptered M4B with series tags and an optional custom destination |
| Cover Image Converter | `src/act/features/cover_image/` (`panel.py` and four modules) | Pad or crop artwork to a square (JPG, PNG, HEIC); numbered copies by default, replace-originals only by toggle, radio and per-run confirmation |
| M4B Metadata Editor | `src/act/features/m4b_metadata/` | Edit `.m4b/.m4a/.mp4` tags without re-encoding; Save Tags, Clear All Tags, Remove Series Numbering |

MP3 Tool, M4B Maker and Metadata Editor share the multi-Book workspace (`src/act/core/book_workspace.py`, `src/act/ui/book_workspace_ui.py`): blank means blank on the first two and
preserve on the Editor. Job, log, import, output-folder and Preferences machinery is shared (`src/act/core/`, `src/act/ui/`). The package map and
developer workflows are in §4. The six tools side by side: `files/dev-work/feature-map/consistency-matrix.md`.

## 3. Platforms and TTS engines (Implemented)

Supported: **Windows 11 (HOME-PC is the qualification machine, 100% display scaling)** and **Apple Silicon macOS**. Linux is neither qualified nor
distributed. The voice roster is decided only by `src/act/runtime/engine_policy.py`: on branch `0.9.0` Windows and macOS offer the same three
engines and the same **20 voices** (Edge 5, Kokoro 9, OmniVoice 6), Steffan the default. Qwen3-TTS (v0.8.2's 8 voices: CustomVoice Aiden and
Ryan, six clones) was removed in v0.9.0 P01-C and Chatterbox Turbo (6 cloned voices, Windows only) in P01-D: their 14 labels and (backend,
voice_id) identities, both engines and their three setup components are refused at every entry point with a clear message, never run as
another voice (Decisions 2026-12-03, 2026-12-04). **Since P01-E there is one roster on every platform** (the per-platform machinery of
macOS P4C is gone; the platform chooses only wording that really differs, such as OmniVoice's Apple Silicon line), and every identity that
is not a registered voice -- an unknown engine, or an unknown voice id of a registered engine -- is refused the same way at selection,
Start, Retry Failed, the worker, model status, Install & Continue and the sample helper (`voice_registry.voice_refusal`/`require_voice`).
Setup components are strict: only Kokoro and OmniVoice are components (Edge needs none).

| Engine | Where it runs | Notes |
|---|---|---|
| Edge TTS | network, in the app process | the only engine with real multi-file concurrency; Kokoro and OmniVoice use one worker |
| Kokoro-82M | the local-engine worker on every platform, from its own environment `env/.venv-engines/kokoro` (uv, its own locked project, since v0.8.2 Phase 5C; on Windows in a Job Object, Cancel ends a chunk at once; D17 superseded for Kokoro) | pinned local model files; spaCy's English model installed into its environment from the kept wheel; espeak data under a short path on macOS |
| OmniVoice | isolated worker process in `env/.venv-engines/omnivoice` (uv, its own locked project, since v0.8.2 Phase 5B; an earlier version's `.venv/engines/omnivoice` or `.venv-omnivoice` is never used since v0.9.0 P02-A) | Windows needs an NVIDIA GPU; macOS uses mps or cpu; offline by audit hook; 300-character chunks, at most 48 per worker; weights are non-commercial (CC-BY-NC) |

The engines are one explicit list, `src/act/runtime/engines.py` (v0.8.2 Phase 5A): the policy, the voice registry's backends, the
setup components and first-run choices, the local engine host, the environment places and the packager derive their tables from it.
Clone voices use 6 shipped reference recordings (OmniVoice's), bound by `src/act/features/tts/engines/clone_references.json` (Qwen3's six recordings and its transcript
bundle went with it in P01-C, Chatterbox Turbo's six in P01-D).
A clone transcript, approved selection or private listening artifact is never opened by an agent. Speech text preparation lives in `src/act/features/tts/speech/`;
an OmniVoice chunk with words that renders silent is re-rendered with derived seeds, at most 24
renderings (Decisions 2026-11-25).

## 4. Repository layout (Implemented)

```
README.md  LICENSE
env/            the dependency projects (v0.9.0 P03-A; shipped in the ZIP): env/pyproject.toml + env/uv.lock (the base
                environment's project and its one lock), env/projects/{kokoro,omnivoice}/ (each engine's own); src/act/runtime/env/env_paths.py
                is the one module that names them. Since P03-B also the app's own tools, generated and ignored folder by
                folder, never shipped: python/ (the managed CPython), uv/ (the pinned uv, its scratch t/ and confined home/),
                cache/uv/ (uv's package cache, the repair cache) and cache/mirror/ (the verified Python archive, beside it).
                Since P03-C also the generated environments, ignored one by one, never shipped: .venv/ (the application
                environment, uv's), .venv-engines/<engine>/ (Kokoro, OmniVoice) and, beside .venv/, the base repair's
                transaction folders (.venv.candidate-<token>, .venv.replaced, .venv.discarded)
Setup_and_Run-audiobook-creation-tool.bat / .command   the only files a user double-clicks
src/act/        all program code, the one package (imported as act.*; src/ is the one import root): __main__.py (the GUI
                entry), app/, core/, media/, runtime/, ui/, features/<tool>/, resources/. Each engine's uv project is in
                env/projects/<engine>/; each pyproject.toml + uv.lock is the only package list
tests/          v0.9.0 P04-D: the pytest suite (never shipped; files/tests/ before): pytest.ini (the one configuration, its
                folder the rootdir), conftest.py, support/ (helpers, stand-ins), golden/, and the test modules by area:
                app/ core/ media/ runtime/ ui/ features/<tool>/ (mirroring src/act), verification/ and repository/
md-instructions/  exactly five permanent documents (below)
files/
  config/config.toml        the shipped defaults (tracked and shipped; the app never writes it)
  dev-tools/                developer-only tools, never shipped: release.py, generate_voice_samples.py, quality_corpus.py, ...
  releases/                 candidate and promoted ZIPs from release.py, local and ignored
  plans/                    implementation plans (current: ACT-v0.9.0-Architecture-and-Codebase-Simplification.md)
  release-history/          durable release qualification records
  dev-work/                 local development workspace: verification-gate/ (verify.py, GATE.md, coverage.json), feature-map/
  bin/  runtime-data/       runtime, ignored (FFmpeg, settings, logs, models; an earlier version's uv/, uvc/ and python/ are left there unused since v0.9.0 P03-B)
  Archives/                 protected, local and ignored (historical archives)
dist/                       the releases folder before v0.9.0 P04-E: its archives stay, local and ignored
  test-files/               owner fixtures, never touched
  UI-Tool-Screenshots/  voice-previews/  Cloned-Voice-Uploads/  tracked supporting assets
.venv/  .venv-engines/  .venv.replaced*/  .venv.discarded*/
                where earlier versions (and v0.9.0 until P03-C) kept the environments: no longer used, looked at, recovered
                or cleaned, never moved or deleted by the app; deleting them is the owner's decision (D-90-3). The
                environments themselves: env/.venv/ (one that holds anything under engines/ or that this copy's record does
                not name is never replaced) and env/.venv-engines/ (owner decision A1, 2026-11-27: omnivoice/, kokoro/)
```

`scripts/` is retired: v0.9.0 P04 moved the application to `src/act/`, and P04-F1 removed the last tracked files. A checkout
may still hold untracked local tools and ignored caches there; it stays protected from cleanup, and a tracked file under it
fails the layout tests.

### Developer workflows (moved here from the retired `scripts/` READMEs, v0.9.0 P04-F1)

**Import root and entries.** Modules import `act.…`, and nothing depends on the current folder. Every process entry
carries the script-entry prologue (see `src/act/__main__.py`), which finds this copy's `src/` from its own file.
`python -m act`, run from `src/`, starts the app for a developer. The app's own places (`files/`, `files/runtime-data`
with its logs, models, Hugging Face cache and settings file, `files/bin`, `files/config/config.toml`) come from
`src/act/core/paths.py`, standard library only, so the modules that run before any environment exists use it too; the
environments, managed Python, uv and caches from `src/act/runtime/env/env_paths.py`; Windows' path limits from
`src/act/runtime/long_paths.py` (v0.9.0 P05-A: one spelling of each; `tests/core/test_paths_authority.py` refuses a
second). `tests/repository/test_layout_canary.py` holds them all to one folder.

**Package map** (`src/act/`). `app/` the window; `core/` paths, configuration, settings, logging, jobs, importing,
workspace, outputs (destinations, the one link rule, staging and publication, the preparation hand-off), numbering,
temporary work areas; `media/` FFmpeg (proof, acquisition, use), metadata values, images and their two cover writers, what an M4B
holds (probe, tags, chapter titles) and the FFmpeg child that can be stopped; `runtime/` stage 0,
bootstrap, environments, processes, optional setup, the engine registry and policy, cleanup; `ui/` theme, job and workspace
widgets, Preferences, the setup panel; `features/{tts,mp3,m4b_converter,m4b_maker,m4b_metadata,cover_image}/` each tool's
panel and workflow; `resources/` the bundled voice recordings. Feature to source to test: `Feature-Map.md` and
`coverage.json`.

**Updating, adding or removing a package.** Every package is pinned exactly (`==`) in a `pyproject.toml`
(`env/pyproject.toml` for `env/.venv`, `env/projects/<engine>/pyproject.toml` for an engine) and locked, with its SHA-256,
in the `uv.lock` beside it.

1. Edit the pin in that `pyproject.toml`: the dependency and, when it has one, its line under `constraint-dependencies`. A
   developer tool (pytest, Ruff) is pinned in the `dev` group of `env/pyproject.toml` only and has no constraint line of its
   own; the user profile (`--no-dev`) never installs it.
2. Re-lock with the copy's own uv: `python src/act/runtime/env/uv.py lock` (`--engine <key>` for an engine); `check-lock`
   confirms the lock matches. Read the `uv.lock` diff: nothing else may have moved.
3. Update the qualified set in `tests/runtime/test_dependency_locks.py` (count and digest; the failing test prints both)
   on purpose. Download sizes are read from the lock; only a file the lock gives no size for is named beside the engine
   (`src/act/features/tts/engines/omnivoice/runtime.py`).
4. Re-sync: the base with `python src/act/runtime/bootstrap/__main__.py --profile dev`, an engine from the voice setup
   (Install / Repair). A changed project or lock is a new identity, so every copy re-syncs that environment the next time
   it is used.
5. Verify as `GATE.md` says; the `deps` check runs `uv lock --check` on every project.

**Linting (v0.9.0 P07-B).** Ruff 0.17.8 is a developer-only tool (the `dev` group of `env/pyproject.toml`, installed by
`bootstrap --profile dev`). Its one configuration is the `[tool.ruff]` table of that file; run it from the repository root
with `env\.venv\Scripts\ruff.exe check --config env/pyproject.toml src tests files/dev-tools files/dev-work/verification-gate`
(`env/.venv/bin/ruff` on macOS). `--config` is required. The rule set is conservative on purpose (syntax errors, undefined
names, misused comparisons and format strings, real Pylint errors and the Bugbear checks that find real defects); it passes on
every tracked Python file, and a test fails if a tracked file falls outside the command's targets. The wider default set and
nine Bugbear codes have a known backlog (plan 16.65 D); nothing is auto-fixed or reformatted, and a new finding in the
selected rules is a defect to fix, not to suppress without a reason.

**Adding or removing an engine.** `src/act/runtime/engines.py` is the one explicit list (standard library only; no
discovery, no plugins). The engine policy, the voice registry's backends, the setup components and first-run choices, the
local engine host, the environment places and the packager derive their tables from it.

1. Add one `EngineDefinition` (key, name, placement, its setup components, project, installer, worker, model manifest) to
   `DEFINITIONS`.
2. For an independent environment (placement `engine`), add `env/projects/<key>/pyproject.toml`, lock it
   (`uv.py lock --engine <key>`) and commit both; it is installed at `env/.venv-engines/<key>/` through
   `src/act/runtime/env/engine_env.py` and shipped by the packager.
3. Write the engine's modules (`src/act/features/tts/engines/`) and its voices (`src/act/features/tts/voices.py`).
4. Run `tests/runtime/test_engine_registry.py`: it pins the released tables, so it names every table the change moved.

Removing an engine is deleting its definition and its modules.

**Text-route baselines.** What each route produces (structure, paragraphs, chunks, what each engine is handed) is pinned by
the goldens in `tests/golden/speech/`, generated by `files/dev-tools/speech_characterization.py` and checked by
`tests/features/tts/test_speech_characterization.py`. The QA passages those tests and the listening samples read are
`files/dev-tools/quality_corpus.py` (developer-only; item names key the goldens, so `structural_stress_chatterbox` keeps
its name).

## 5. Runtime, setup, launch and repair (Implemented)

**v0.9.0 installation behaviour (branch `0.9.0`, P02 closed 2026-12-05, awaiting review):**
- A fresh installation. Nothing is adopted or migrated from an earlier version or another folder.
- An environment is this copy's only when its ownership record names that very folder: `files/runtime-data/base-environment.json`
  for `env/.venv` (`.venv` until P03-C), `files/runtime-data/<engine>/environment.json` for each engine.
- An unknown, foreign, moved or copied environment folder is preserved and refused; nothing deletes or moves it automatically.
- The base and each engine are installed and repaired independently, to the current version only.
- An install or repair may need the internet; the app asks first and downloads nothing without that consent.
- A healthy installation launches offline. Installed local voices (Kokoro, OmniVoice) work offline; Edge needs the internet.

- **Bootstrap modules (v0.9.0 P05-B; `src/act/runtime/bootstrap/`, standard library only, each importing only those
  before it).** `common` (places tests relocate, platform, Python range, setup log, exit statuses 2 cancelled and 3
  repair) → `ownership` (the ownership record and every run/replace refusal) → `processes` (setup's children, the uv/pip
  runner, Stop) → `dialogs` (download question, repair and warning windows) → `base_env` (receipt, import proof, uv
  sync, health, interpreter, depth rule) → `optional_engines` (wizard choices, setup workers, Kokoro proof and offline
  heal) and `ffmpeg_repair` → `repair` (`VenvReplacement`, recovery, `repair_venv`) → `launch` (`--venv-check`,
  `--launch-only` with its hidden hand-off, GUI start, repair route) → `first_run` (`run_setup`, the window) → `cli`
  (`main`). The launchers run `__main__.py`, which keeps the prologue. Cross-module references are `module.name`, so a
  test replaces a seam in its one owner (Decisions 2026-12-16 "v0.9.0 P05-B").
- **Entry.** `Setup_and_Run-audiobook-creation-tool.bat/.command` runs a fast health check (about 150 ms) and launches the GUI; an unhealthy
  environment goes to repair. Windows launches on the venv's `python.exe` with a hidden console; `pythonw.exe` is never started because Smart App
  Control blocks it (Decisions 2026-11-18).
- **Provisioning (v0.8.2 Phase 4; verified natively on Windows and macOS).** Stage 0 (`bootstrap_host.ps1` /
  `bootstrap_host_macos.sh`; when PowerShell cannot run, `bootstrap_host_fallback.cmd` with Windows' own curl, certutil and tar, owner
  decision D-6) obtains, with consent and pinned hashes, uv 0.13.10 and uv's managed CPython 3.12.15 (python-build-standalone 20261009,
  through ACT's own download metadata) into `env/uv` and `env/python` (v0.9.0 P03-B; `files/runtime-data/uv` before, now unused),
  keeping the verified archive in `env/cache/mirror`; nothing is installed on the computer and no Python found on it is used.
  Stage 0 and both launchers refuse a link at `env` or any of its tool folders before writing, downloading or running anything.
  The base environment is `uv sync --locked` of `env/pyproject.toml`/`env/uv.lock` (the repository root until v0.9.0 P03-A; one lock for both platforms, a parity translation of the
  v0.8.1 locks; Kokoro (5C) and Chatterbox Turbo (5D, removed in v0.9.0 P01-D) left it for their own projects, so it holds what the app itself imports: 29
  packages on Windows, 28 on a Mac, about 0.2 GB) through one wrapper, `src/act/runtime/env/uv.py`: exact interpreter,
  an explicit user or dev profile (the bootstrap's `--profile`, never inferred), one locked sync that reuses the repair cache
  `env/cache/uv` (v0.9.0 P03-B; `files/runtime-data/uvc` before) and downloads only what it lacks, after the download question (v0.9.0 P02-B retired the mandatory offline
  trial: first-run setup's Begin is the consent, a repair asks before it changes anything and a No changes nothing; a healthy launch
  never syncs or downloads), link mode copy on Windows and clone on macOS, bytecode at install. The receipt `env/.venv/.act-environment.json`
  is written only after every installed file matches its RECORD and every required module imports. Damaged packages are reinstalled in
  place; this app's own environment that uv could only recreate is rebuilt through the set-aside transaction (a moved or copied
  folder is refused instead, since P02-B-R2). **Since
  v0.9.0 P02-A nothing migrates:** a `.venv` uv did not build (pip or `venv`: an earlier version's, or someone else's) is
  `unowned-environment` and one holding anything under `engines/` is never replaced; the repair and first-run setup refuse with
  nothing changed and say this version is installed in a new, empty folder (`ownership.replacement_refusal`). Nothing is carried
  between environments or moved out of a base; an interrupted repair is put back whole only when there is no `.venv`, and left
  exactly as it is when either side holds anything under `engines/`. The v0.8.1 interpreter `files/runtime-data/python` is never
  used, recognised, moved or deleted, and Remove Earlier-Version Files… is gone (owner decision D-90-2). **Since v0.9.0 P02-B
  ownership is positive evidence only** (`ownership.ownership_problem`), judged before any interpreter in it runs. **Since
  P02-B-R2 that evidence is one external record**, `files/runtime-data/base-environment.json`: this installation folder,
  `.venv`'s directory identity (file id and birth time), its interpreter file's identity (Windows) and any pending
  create/replace/discard, by identity; written atomically and never through a link, read strictly, fail closed (identity and
  the real uv transaction qualified natively on APFS and NTFS, 2026-12-05). Nothing about a folder counts (not
  `pyvenv.cfg`, uv or Python versions, a receipt, an empty folder, a running interpreter, imports), nothing existing is ever
  adopted (the canonical development checkout's own `.venv` included, so the app launched from that checkout refuses it),
  and a record naming another folder means a moved or copied installation; each is refused with the fresh-install advice.
  Ownership, compatibility with the pinned uv (`tools-changed`), interpreter eligibility (no link on the way; Windows: the
  recorded file; macOS: uv's link to this copy's `python3.12`), health and recovery authorization are separate decisions,
  and every child that would run `.venv`'s interpreter is checked first. `VenvReplacement` records each step before it
  happens, reserves the new folder empty, lets the pinned uv make the environment in it, re-checks its identity before
  every probe, sync, retry, restore and deletion, and keeps the previous environment until every proof passes (first-run
  setup too); recovery acts only on recorded folders, checks `engines/` on both sides, keeps unknown folders and reports
  partial deletions. Both launchers run only the app's own exact managed Python (Windows: cmd link checks and the `BUILD`
  stamp, no PowerShell on a healthy launch; macOS: never `env/.venv/bin/python`), and both stage-0 helpers refuse links.
  `src/act/runtime/env/python.py` is the one resolver of the base interpreter: the managed one only. NLTK and Hugging Face caches stay inside the app folder. First run prepares the base app only; the
  optional-component panel then offers two components on both platforms, Kokoro (checked) and OmniVoice (unchecked; the two Qwen3
  components were removed in v0.9.0 P01-C and Chatterbox Turbo's in P01-D) acquired from pinned identities under a one-use
  consent (Decisions 2026-10-25, 2026-10-27).
- **Kokoro environment (v0.8.2 Phase 5C).** Kokoro's packages (99 on Windows, 97 on an Apple Silicon Mac; exactly v0.8.1's, torch
  2.6.0, numpy 1.26.4, transformers 5.2.0, spaCy 3.8.16) are installed by uv into `env/.venv-engines/kokoro` from
  `env/projects/kokoro/` by `src/act/runtime/env/kokoro_env.py`, through `engine_env`, through the app's shared repair cache (one
  sync that reuses what it holds; uv downloads the rest only under Install & Continue's consent, with no offline trial since v0.9.0
  P02-B; a launch never downloads, so its self-heal syncs offline); spaCy's English model goes in from the kept verified wheel (a
  cache: without one the voice setup downloads and verifies it with consent) after each sync; the
  receipt follows the RECORD check and the Kokoro proof in its interpreter. The consented spaCy unit verifies Kokoro's
  environment and intended interpreter before acquiring the wheel and again under the runtime-use lock before uv installation. Since
  v0.9.0 P02-A an update never moves Kokoro out of an earlier `.venv`; a launch makes a not-ready environment whole offline; a running Kokoro worker holds its runtime-use lock, so a build never
  changes an environment in use. The base no longer carries Kokoro. The gate's `deps` check runs `uv lock --check` on every uv project.
- **Chatterbox Turbo environment (v0.8.2 Phase 5D to v0.9.0 P01-D, Windows only): removed.** Its project
  (`scripts/tts/engines/chatterbox/`), environment module and launch move, check and repair went with the engine. An earlier
  version's `.venv-engines/chatterbox`, its models and `files/runtime-data/chatterbox/` are never used, created, changed or deleted;
  Chatterbox packages still inside an earlier base `.venv` go with that environment when it is rebuilt.
- **Engine environments (v0.8.2 Phases 5A and 5B).** OmniVoice is installed by uv into `env/.venv-engines/omnivoice` (`uv venv`
  on the managed CPython, then `uv sync --locked --no-dev --no-cache --compile-bytecode` of `env/projects/omnivoice/`, no package
  cache kept) through `src/act/runtime/env/engine_env.py` (ownership record, identity, RECORD check, receipt); Qwen3 was too, until v0.9.0 P01-C
  removed it. OmniVoice: the v0.8.1 88 Windows packages exactly (torch
  2.8.0+cu128 from the same index, CUDA float16) and, on an Apple Silicon Mac, its 86 PyPI packages (torch 2.8.0, MPS or CPU float32);
  `omnivoice_manifest.json` pins only the model and its licences. Each engine is the one in use only once its install record is written,
  last, after a RECORD check and the worker's proof. Since v0.9.0 P02-A an earlier version's engine (OmniVoice's nested
  `.venv/engines/omnivoice` or sibling `.venv-omnivoice`, every Qwen3 place, Chatterbox's) and its receipts are never used,
  adopted, moved or deleted. **Since v0.9.0 P02-C** an engine's own place is used only when its ownership record names that very
  folder; anything else there is left exactly as it is and refused (nothing is set aside), and this copy's own damaged
  environment is repaired in place or made again. A base repair never
  touches `.venv-engines`; an install and a repair still refuse each other through the common setup lock,
  `files/runtime-data/locks/setup.lock` since v0.9.0 P01-E (one definition, `engine_lease.setup_lock_dir`, every holder resolves it;
  `files/runtime-data/qwen3/setup.lock` until then, an earlier version's file left untouched and no longer taken).
- **Nested layout (earlier versions).** A `.venv` made by v0.8.0-v0.8.1 may hold `.venv/engines/omnivoice` and `.venv/engines/qwen3`;
  since v0.9.0 P02-A such a `.venv` is never replaced, rolled over or deleted and what it holds is never used; the environment lease
  refuses a repair while an install or an OmniVoice worker runs; set-aside folders (`.venv.replaced*`, `.venv.discarded*`) are
  ignored and never packaged.
- **FFmpeg** is user-scope (winget or Homebrew) or a pinned portable copy under `files/bin/ffmpeg/<version>`, proved by running it; no PATH fallback.
- **Path depth.** Windows paths are counted in UTF-16 (`act.runtime.long_paths`): the app folder may be 82 characters or fewer with long paths off
  (79 with OmniVoice), 107 (106) with the Win32 long-paths switch, from the depths measured on real `env/` installs (v0.9.0 P03-D: deepest
  file 177 / native library 143 for the app, 180 / 144 for OmniVoice) and Windows' own limits, 259 for a file and 250 for a
  native library loaded by its full path whatever the switch says (measured in v0.9.0 P05-A; 116/115 assumed 259 until
  then); README documents the limits.
- **Portability.** A release ZIP holds one commit's files only (README, LICENSE, `files/config/config.toml`, the `env/` projects (`pyproject.toml` and `uv.lock` for the base and each engine), the
  platform launcher and the commit's `src/act/`, which holds the six reference voices), read from Git, never from the working
  tree (v0.8.2 Phase 7); a GitHub source ZIP needs no Git either (no application module runs it); setup self-heals
  Kokoro on every launch; Clear Downloaded Data is a closed four-id catalog run by a post-exit helper.

## 6. Architecture invariants (Implemented; the rules behind the code, with their Decisions entries)

- **Interface.** `act.ui.theme` is the launcher's shell only (Windows dark with its nine `ACT.*` styles, macOS Aqua, classic for Linux); it does not
  follow the Light/Dark choice. `act.ui.appearance` is how every control in every tool and dialog looks (`Compact.*`; on macOS native controls,
  where four outlined role styles draw a same-size outline image): one setting, two palettes, isolated from every generic style. Widgets ask for a
  style by meaning through `act.ui.widgets`, never by a literal. Only a tool's panel may import `act.ui`, and the shared modules depend one way:
  `appearance`, `widgets`, `main_thread` (who may touch Tk, and the one `after` chain), then `import_ui` (importing), `job_ui` (a run),
  `book_workspace_ui` and `artwork_picker`, none of which names another (Decisions 2026-12-16 "v0.9.0 P05-F"). Every tool must fit 920x600 (Windows) or 1120x800 (macOS) with
  no whole-panel scroll. The TTS panel is the visual reference for control language. A Tk object is only touched on the main thread; a closed
  Tk root is never touched by a worker. A window class that makes a Tk variable finishes it as it closes (`act.ui.tk_objects`): left to the
  collector, a worker would hand it to the main loop and wait (Decisions 2026-12-16 "v0.9.0 P05-C").
- **A run.** `act.core.jobs` is what a run is (states, frozen snapshot, failures, retry, lock rules) and `JobController`, its one owner;
  `act.core.job_reporting` is what it says (events, session-log bridge, Summary and Details, progress, estimate) and depends on it one way;
  `act.ui.job_ui` draws both (importing's controls are `act.ui.import_ui`). Workers stop at `checkpoint()` with `act.core.cancellation.ConversionCancelled`; importing a folder has its own,
  separate cancellation. Each tool's batch runner stays in its feature.
- **Outputs.** `act.core.output_paths` is the one destination authority (planning, sanitising, the collision rule, lowest free run
  number, publication primitives). `act.core.staging` owns a staged output and its publication (the Maker and Metadata Editor;
  its bounded removal also the MP3 Tool's), `act.core.preparation` the press-to-worker hand-off, and `act.core.links.is_link`
  is the one link rule of outputs, importing and cleanup (environments keep their fail-closed rules). `output_paths` is pure about where a
  run goes; the read-only lines that show it are `act.ui.destination_hints`' and end with their panel. `act.core` imports nothing from `act.runtime`; FFmpeg and media naming stay in `act.media` (Decisions 2026-12-16 "v0.9.0 P05-D").
- **Media.** `act.media` imports `act.core` and `act.runtime`, never a tool. FFmpeg: `health` proves and pins the one pair, `portable`
  acquires one, `utils` is the only way to run one (the first two load in the bare interpreter before there is an environment).
  `act.media.metadata` is values only; an M4B's tags are `act.media.m4b.tags`, its chapter titles and their structural read-back
  `act.media.m4b.chapter_titles`, what a source says about itself `act.media.m4b.probe` and `source`. `act.media.artwork.images` loads a
  picked image; `artwork.mp3` (`APIC`) and `artwork.m4b` (`covr`) write it. Each tool's engine is its feature's `processing.py`, the
  Converter's one-segment transaction included. A media read that the run's Cancel stopped raises `ConversionCancelled`: it is never an
  answer about the file, and never remembered as one (Decisions 2026-12-16 "v0.9.0 P05-E").
- **Configuration.** Three layers, last wins: code defaults, valid values in `files/config/config.toml`, then the output location chosen in the app
  (`settings.json`). Each `config.toml` value is checked on its own and falls back with a report; unknown keys are mentioned once.
  Outputs go to `<base>/<Tool>-Outputs/<Tool>-N`. `developer_mode` and its `[development]` section were removed with Qwen3's
  reference-transcript tools (v0.9.0 P01-C); an old entry is an unknown key, mentioned and ignored. Voice identity is (backend, voice_id);
  labels and order are cosmetic.
- **Cancellation and containment.** A publication commit is ordered against Cancel (`authorized_commit`); collection never runs on the
  cancelling thread; every FFmpeg step runs under one supervisor and can be stopped; Windows workers sit in Job Objects, POSIX workers are never
  reaped before their process group has ended and an identity that cannot be proved is never signalled (`act.runtime.process.ownership`: one
  ledger per owner, a lifeline and a guardian that end everything however the owner ends; at an orderly end the guardian's 1 s grace is waited
  only while something is left to end); retry staging lives exactly as long as
  Retry Failed can reach it. Cancel acknowledgement target is about 1 s on macOS.
- **Acquisition.** Observation is not permission: a model, wheel or binary is acquired only from a pinned identity (commit, size, SHA-256 in
  `src/act/runtime/setup/model_assets.py` and the manifests), under consent, and inference loads only verified local copies and never downloads.
- **Release (v0.8.2 Phase 7).** `files/dev-tools/release.py` packages both ZIPs from one exact commit's Git blobs, deterministically (fixed
  order, timestamp, modes and DEFLATE level 9: byte-identical for one commit on one Python and zlib, whatever the checkout's line endings;
  batch files CRLF as `.gitattributes` declares), into `files/releases/candidates/<tag>-<commit[:12]>/` with a `manifest.json`; `release.py promote`
  moves the exact qualified pair to `files/releases/AudiobookTool-<tag>/` in one rename and never overwrites. Reference WAVs are the six tracked
  recordings; a release, tag and publication are separate, separately authorized steps (never done by an agent unasked).
- **Private artifacts.** Clone transcripts, approved selections and listening packs are private: never opened, copied or committed.

## 7. User data and output safety (Implemented; never weaken)

Sources are never modified. Outputs are copies published whole-or-nothing from private staging; nothing is silently overwritten (TTS Overwrite
is off unless ticked for a run); the run folder is reserved atomically at validated start. Two opt-in exceptions exist: Cover beside-source
(replace needs toggle, radio and per-run confirmation, uses `os.replace`) and the Maker's custom destination. Output names are sanitised,
case-insensitively collision-checked, contained, and never follow links; importing is read-only. Cancel stops active work promptly (only Pause
drains active files). Settings are written atomically to `files/runtime-data/settings.json`; the GUI never rewrites `files/config/config.toml`; Reset touches
nothing else. Private TTS scratch lives in `%TEMP%\act-tts` with dead-owner recovery. There is no Save Job or session restore (owner decision).
A process killed from outside can leave `.work` residue (documented boundary).

## 8. Verification policy (Implemented; simplified 2026-11-27)

`files/dev-work/verification-gate/GATE.md` is the authoritative policy and command reference; `verify.py` there is the one gate (`scripts/verify.py`
is gone). Exit code 0 alone never passes: a pytest stage passes only when its exit, JUnit, the session probe and the requested scope agree, cleanup
is clean and the tree did not change; skipped, blocked or interrupted work never counts as passing. Routine modes execute: `quick` (static checks
and an import smoke), `focused --test`/`--feature`, `changed` (Git plus reverse-import routing; an unresolved path is a gap and nothing runs) and
`regression --component`. `--mode full` and `qualification --scenario` (native journeys, `m4b-scaling`, `edge-low-memory`, the macOS
scenarios) are deliberate, supervised agent runs, refused under routine verification (since v0.9.0 P01-A; there is no admission); real
engines, installs, downloads and release builds follow `AGENTS.md`; `qualification --journey` is plan only. Every pytest process installs a small
routine guard from `conftest.py` (`tests/support/routine_effects.py`): a routine marker every child inherits (the heavyweight entrypoints refuse
under it), real-engine opt-ins scrubbed, non-loopback network, real model loads and desktop hand-offs refused in-process. Since the v0.8.2
simplification there is no launch interception or per-child accounting; each gate stage is supervised (deadline, kill-on-close Job or process
group, survivors reported). A direct `python -m pytest -c tests/pytest.ini <module>` from the repository root is a developer check; the gate run is the evidence. Ruff (v0.9.0 P07-B, "Linting" in §4) is a separate developer command, not a gate mode or stage; the `deps` check keeps its pin and lock in agreement. `changed` also resolves a deleted or renamed test module function by function and says what has no successor. Since
v0.9.0 P01-A there are no guarded groups, and a full run's pytest stage is granted only its declared nodes' effects. The 56 native journeys take over mouse and keyboard; a locked desktop is BLOCKED. Scratch is
repository-contained (`files/run-temp/`) except the approved `%TEMP%\act-gate`. Feature changes are recorded in `files/dev-work/feature-map/` and
`coverage.json`. Test rules that bite: AST guards, not substring guards; Windows tests must skip, never fail, on macOS. Since v0.8.2 Phase 9 a Windows-only import sits behind its platform check, never behind a module mark alone, so the module still collects on macOS, and POSIX fixtures place a fresh copy's own base Python where `shared.app_python` resolves it (the uv-managed folder). Revision 39 independently accepted these routine corrections and the macOS stderr/protocol stand-in evidence. Revision 40 accepted the Windows routine follow-up. Since Revision 41 a sandbox that answers `win32` meets Windows-only native seams with host-backed stand-ins off Windows (`msvcrt.locking` over `flock`; the machine guard's host answer unless its `_kernel32` seam is steered), imports native-library modules under the real platform, and applies a Windows policy only where it acts (Revision 42 independently accepted the 98 fixture corrections). The two original spaCy cases pass with the owner-approved unit guard. Revision 43 independently accepted the spaCy correction at macOS routine scope. Revision 44 confirmed Windows routine compatibility and independently accepted the final 24 fixture corrections. Revision 45 confirmed the exact Darwin work-area exception natively. Revision 46 independently accepts that result and closes 9A-04 at the tested desktop scope. In the observed full-screen VS Code context, switch to the desktop Space or leave full screen to answer the consent dialog. [Disposition](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9-macos-darwin-confirmation-and-native-9a-04-consent-investigation-revision-45)

**History (retired in v0.9.0 P01-A; Decisions 2026-12-02 "v0.9.0 P01-A verification diet").** The qualifications, contracts and
admission described in this and the next paragraph no longer exist; the real installation, repair and local-engine synthesis they were
meant to prove are owed by native checks (open issue ACT72-082). Since v0.8.2
Phase 9B-1F the `fresh-windows` and `optional-engines` gates check exact names, child outcomes and candidate identity; since Phase
9B-1S both acceptance paths judge the retained facts under versioned semantic contracts. The Phase 9B-1U independent closeout accepted the operation job's checked release and cleanup, optional-engines' bounded held records and readiness, and the complete expectation from the candidate's source and consumed metadata. Current identities are fresh-windows/4 and optional-engines/4. Both Windows scenarios remain BLOCKED and native qualification is NOT RUN. The owner moved the Windows OS-enforced offline boundary, 9B-1F-B2, lifecycle, AppContainer feasibility and dependent proof to v0.9.0. This preserves application verification and the current scenario refusals. [Independent disposition](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9b-1u-independent-closeout) Phase 9B-2 adds single-use Windows verification admission with an interactive confirmation, machine-wide mutex, protected recovery records and owned Job Objects. Current evidence requires act-admission/2. Revision 37 closes the Windows source and inert scope after routine verdict-routing tests and separate real-runner refusal checks. Revision 46 verified the approved APFS authority primitives but found incomplete ownership evidence for separate-session work. Revision 47 implements A5-M (held POSIX stage sessions, a pre-effect detachment handoff, identity-only cleanup with a coalition census). Revision 48 independently reviews it and corrects three integrity gaps (`act-admission-posix/2`); the corrections await a fresh review, and production macOS admission is not initialized. [Independent disposition](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9b-2-independent-disposition)

Independent Phase 9B-1T re-verification withheld acceptance pending checked operation release, held receipt and model-record access throughout the qualification proof, and verified derivation source and completeness before scenario launch. [Independent Phase 9B-1T review](../files/plans/ACT-v0.8.2-Phase9A-Review.md#phase-9b-1t-independent-re-verification)

## 9. Documentation and workspace conventions (Implemented)

- `md-instructions/` holds exactly five permanent documents in exact case and nothing else: `Briefing.md`, `Handoff.md`, `Feature-Map.md`,
  `Decisions.md`, `Changelog.md`. The gate reads real directory entries because path lookups are case-insensitive. Decisions is append-only,
  newest first, with a navigation index at its top; Changelog keeps release history with an index at its top. Entries before v0.8.0 are
  archived unchanged in `files/documentation-history/decisions/` and `files/documentation-history/changelog/` (DOC-1, Phase 2).
- Plans: `files/plans/`. Release qualification records: `files/release-history/`. Protected archives: `files/Archives/`, `dist/`.
- **Two kinds of checkout (D-5).** The repository is public. A fresh public checkout (clone, source ZIP, release ZIP) has no AI Workspace
  files and works fully. A development checkout adds local-only root `CLAUDE.md`, `AI-WORKSPACE.md`, `.ai/`, `.claude/` and `.codex/`
  (gitignored, never staged or pushed); the application and its tests never need them. The root `AGENTS.md` is the one committed exception
  (owner, 2026-12-01). The canonical HOME-PC checkout's local `.claude/CLAUDE.md` and `.codex/CODEX.md` point to it (refreshed 2026-12-02).
- Branches: `master` integrates and, since 2026-12-02, holds v0.8.2 (fast-forward to `e5433d0`, then document-only records
  through the HOME-MacOS final acceptance; application code `2aadeaa`). Tag `v0.8.2` points at `7f7ffc9` and the GitHub release
  is published (2026-12-02, stable, latest); the accepted pair is also kept locally in the Mac checkout's ignored
  `dist/AudiobookTool-v0.8.2/`. `0.8.2` is kept. v0.8.2 is the baseline for v0.9.0 planning.
  The owner's uncommitted work in the canonical checkout is never reset, cleaned or overwritten by an agent. `C:\ACT-Dev` (D-1) and the
  nested worktree `files/dev-work/wt082` were retired on 2026-12-02; their records are in `files/dev-work/v0.8.2-evidence/`.
- **One canonical HOME-PC repository (owner, Revision 49; in force since the v0.8.2 merge, 2026-12-02; rules also in `AGENTS.md` §10).**
  All HOME-PC ACT development happens in, and the application is launched only from,
  `%USERPROFILE%\Desktop\Apps\Coding\Repository_Workspaces\MyProjects\Home-PC\Audiobook-Creation-Tool`. No new external development
  checkouts and no abandoned clones or worktrees; ZIP extraction checks use one bounded ignored repository-local location, cleaned
  afterwards; evidence and scratch retention are bounded; large environments or models are never duplicated without explicit
  authorization; free space is checked before creating a large resource; each assignment cleans the disposable artifacts it
  demonstrably owns. The post-merge consolidation was done on 2026-12-02 (Handoff, "HOME-PC consolidation").
- The main application environment is always `.venv/` directly inside the application root, in development checkouts, source ZIPs and release ZIPs on both platforms (fixed requirement). *Superseded on branch `0.9.0` by the approved v0.9.0 plan (all Python infrastructure under `env/`): since P03-C it is `env/.venv/`, the same in every copy on both platforms.*

## 10. Protected paths

Never modify, clean or reorganize: `dist/`, `files/Archives/`, `.venv/`, `.venv-engines/` and their transaction folders at the top
(earlier versions'), `env/.venv/`, `env/.venv-engines/`, `env/python/`, `env/uv/`, `env/cache/`, `files/runtime-data/`, `files/bin/`, owner fixtures (`files/test-files/`,
`files/test-for-manual-listen-*`), listening evidence and regenerated audio under `files/dev-work/`, active worktrees, other agents' scratch,
unknown paths and ACL-locked folders. Retention rules for agents' scratch and gate evidence: `files/dev-work/verification-gate/GATE.md`
("Retention and cleanup", v0.8.2 Phase 2).

## 11. Direction (Approved future; none of it is built)

**v0.9.0 (approved by the owner 2026-12-02; P00 planning and P01-A verification diet done; P01-B, 2026-12-03, moved the
shared infrastructure out of the four `qwen3_*` modules into `shared/process_containment.py`, `tts/runtime_support.py`,
`tts/setup_support.py` and `tts/local_synthesis.py`, no behaviour change; P01-C, 2026-12-03, removed Qwen3-TTS completely; P01-D,
2026-12-04, removed Chatterbox Turbo completely: both platforms now offer the same 20 voices on three engines; P01-E, 2026-12-04, made
that one engine policy, refused every identity that is not a registered voice and moved the common setup lock to
`files/runtime-data/locks/` -- P01 reviewed: QUALIFIED PASS; P02-A, 2026-12-04, retired cross-version migration and, by owner
decision D-90-2, Remove Earlier-Version Files… -- reviewed: QUALIFIED PASS; P02-B, 2026-12-04, retired mandatory offline-first
installation gating and closed the review's unknown-folder finding; then two corrective checkpoints, FIX-MP3-01 (MP3 length
checks, the timestamp sheet's carry; the owner's real outputs were correct) and P02-B-R1 (installation ownership specific to this
copy, restore-side ownership, the Windows launcher's order; macOS launcher open), whose findings P02-B-R2 corrected; P02-B accepted
with qualifications, FIX-MP3-01 and P02-B-R2 accepted; P02-C accepted with qualifications; P02-D, 2026-12-05, closed the
installation phase (QUALIFIED PASS / ACCEPTED, with all of P02); P03-A, 2026-12-06, made `scripts/shared/env_paths.py` the one environment path authority and moved the six dependency manifests and locks into `env/` -- QUALIFIED PASS / ACCEPTED; P03-B, 2026-12-06, moved uv, the managed Python and the package cache into `env/` with stage 0 and both launchers -- reviewed FAIL / HOLD on one macOS stage-0 defect, corrected by P03-B-R1 -- P03-B QUALIFIED PASS / ACCEPTED; P03-C, 2026-12-06, moved the generated environments into `env/` as a path change only, long-path constants provisional -- QUALIFIED PASS / ACCEPTED; P03-D Windows, 2026-12-06, native Windows acceptance, measured path depths and the canonical checkout on `env/.venv` -- QUALIFIED PASS / ACCEPTED; P03-D macOS, 2026-12-07, native Apple Silicon acceptance of the `env/` architecture (fresh install with all three engines, offline use, independent repairs, recovery and refusals) and the canonical Mac checkout on `env/.venv` -- with P03-D-R1 and PRE-P04-R1, overall P03 QUALIFIED PASS / ACCEPTED (P03 100%, overall 40%); PRE-P04-WIN, 2026-12-08, the native Windows regression -- QUALIFIED PASS / ACCEPTED; P04-A, 2026-12-08, the `src/act` package skeleton and the script-entry contract, with `src/act` verified beside `scripts/` -- QUALIFIED PASS / ACCEPTED (P04 16.7%, overall 40%); D-90-1: retire verification orchestration only selectively, Option A in principle, nothing removed yet; D-90-1-R1, 2026-12-08, native macOS replacement coverage -- QUALIFIED PASS as additive coverage; D-90-1-R2, 2026-12-08, its Windows verification, an Edge Cancel correction (no request admitted after Cancel is accepted) and the Converter's two journey-only assertions in pytest -- QUALIFIED PASS (implementation); D-90-1-R3, 2026-12-09, their native macOS verification, the gate-kill tests' macOS orphan corrected and the close scenario's evidence retention -- QUALIFIED PASS; D-90-1-R4, 2026-12-09, the first clean Windows close-during-work verdict, the Windows `tts` regression baseline before P04-B and an uncopied close record no longer lost after a passing run -- QUALIFIED PASS; D-90-1-R5, 2026-12-09, the macOS `tts` and `shared` regression baselines before P04-B, the native macOS close verdict and the proposed D-90-1 closeout -- awaiting final review). Since then P04 (A to F) moved the application to `src/act/`, its tests to `tests/`
and its configuration to `files/config/`, and retired `scripts/`: ACCEPTED WITH QUALIFICATIONS (P04 100%, overall 50%). P05-A to P05-F,
2026-12-16, gave each shared service one owner, behaviour unchanged (paths and settings; the bootstrap; jobs and process ownership; importing
and outputs; media; window code): 6 of 6 ACCEPTED WITH QUALIFICATIONS. P05 itself awaits its final planning review after the macOS closeout of
2026-12-17, ACCEPTED WITH QUALIFICATIONS (overall 60%). P06-A (2026-12-17) made Cover Image a package of five modules (`plan`, `processing`, `browser_model`, `browser`, `panel`; the first three without Tk): ACCEPTED WITH QUALIFICATIONS (P06 16.7%). P06-B (2026-12-17) moved the MP3 Tool's run worker and artwork widget out of its panel (`attempt`, `artwork_control` beside `workflow`, `plan`, `processing`): ACCEPTED WITH QUALIFICATIONS (P06 33.3%). P06-C (2026-12-17) moved the M4B Maker's worker side of a Build out of its panel (`preparation` beside `workflow`, `plan`, `processing`, `batch`): ACCEPTED WITH QUALIFICATIONS (P06 50%). P06-D (2026-12-17) moved the M4B Converter's worker side out of its panel (`worker`; `naming`, `commands` and `continuous` came into the feature from `act.media.m4b`) and made it publish only complete audio (a cut file refused at preflight, strict decoding, every output measured by decoding it): ACCEPTED WITH QUALIFICATIONS (P06 66.7%), its native macOS confirmation done in P06-E. P06-E (2026-12-18) moved the M4B Metadata Editor's preparation worker out of its panel (`preparation` beside `workflow`, `plan`, `processing`, `batch`) and corrected Remove Series Numbering for album-implied series names: ACCEPTED WITH QUALIFICATIONS (P06 83.3%), its native Windows confirmation done in P06-F. P06-F (2026-12-18) moved the TTS Audiobook's plan, preparation, run worker and engine dispatch out of its panel (`plan`, `preparation`, `dispatch`, `worker` beside `panel`) and put its preparation on the shared `act.core.preparation` hand-off, no behaviour change: ACCEPTED WITH QUALIFICATIONS (P06's six implementation checkpoints 100%), its native macOS confirmation done in the P06 closeout. The P06 native macOS closeout (2026-12-18) ran the canonical macOS full gate on the P06 tree (PASS, 16,717 tests, 0 failed, 267 of 267 required features) after one test-only correction: ACCEPTED WITH QUALIFICATIONS. The P06 native Windows closeout (2026-12-18) ran the canonical Windows full gate on the same tree: FAIL for the one documented restricted `tts.kokoro-local` journey only (16,067 passed, 0 failed, 55 of 56 journeys, 267 of 267 required features), no source changed; planning then accepted P06 as a whole, ACCEPTED WITH QUALIFICATIONS (100%; overall 70%). P07-A (2026-12-18) simplified the verification gate (no guarded-group split, the routine guard self-contained in `tests/support/`) and made `changed` routing canonical (a changed source runs its reviewed tests and owes its component regression); nothing in the native-verification family was retired; planning accepted it with qualifications; P07-C (2026-12-18) then made the router's source and test correspondence the import, one hop (a `src/act` module runs its reviewed tests and the tests that import it and owes its component), identified a deleted test by its test functions, reconciled the 37 census ids that no longer resolve and confirmed P07-A natively on macOS; planning's review found two defects in its deleted and renamed test reconciliation, which P07-B (2026-12-18) corrected (each function a deleted test defined is verified by a similar body, retired as recorded, or left unresolved and visible; a rename keeps what the file is) while pinning Ruff 0.17.8 in the developer group under one conservative configuration (`[tool.ruff]` in `env/pyproject.toml`; all 638 tracked Python files clean); P07-B awaits planning's review and its native macOS confirmation, and P07-D is not begun).** The active plan is
`files/plans/ACT-v0.9.0-Architecture-and-Codebase-Simplification.md` (Decisions, 2026-12-02 "v0.9.0 approved direction"). A
structural refactor and simplification, not a feature release: Chatterbox Turbo and Qwen3-TTS removed (both platforms then offer Edge,
Kokoro and OmniVoice, 20 voices); the six tools and the v0.8.2 user experience kept; **fresh installation only** (no migration from
earlier releases); mandatory offline setup and repair withdrawn (healthy installs still launch offline); production code in `src/act/`
(feature-oriented: `app/`, `features/`, `core/`, `media/`, `runtime/`, `ui/`, `resources/`), tests in root `tests/`, all Python
infrastructure (manifests, locks, environments, managed Python, uv, caches) under `env/`, `config.toml` in `files/config/`, built ZIPs in
`files/releases/`; obsolete verification machinery retired; uv, pytest, Ruff and Git as the toolchain. Phases P01 (engine removal) to P09
(release). Where §§4-10 and 12 describe migration, offline-first repair, root `.venv`/`pyproject.toml` or the five-engine
roster, they describe the v0.8.2 baseline that the plan supersedes step by step.

**v0.8.2 (done and published; historical).** The plan `files/plans/Developer-Experience-Upgrade.md` (Revision 20) set the v0.8.2 direction: Phases 0 to 3 are done (documentation,
the simplified verification gate, cleanup, uv feasibility on Windows and macOS); **Phase 4, base provisioning through uv, is done**
(accepted natively on Windows and macOS); **Phase 5A, the engine registry and Qwen3 in `.venv-engines/qwen3`, and Phase 5B, OmniVoice in
`.venv-engines/omnivoice`, are done on Windows and accepted natively on macOS** (above); **Phase 5C, Kokoro in
`.venv-engines/kokoro` with the worker on every platform, and Phase 5D, Chatterbox Turbo in `.venv-engines/chatterbox` with the
worker, are done on Windows and accepted natively on macOS** (Kokoro installed, repaired and run there; Chatterbox is not offered on a
Mac, so 5D's macOS part is the reduced base and the refusals). **Phase 6, migration and legacy retirement, is done on Windows and
accepted natively on macOS.** **Phase 7, user documentation and deterministic distributions, is done on Windows and followed up natively
on macOS** (VERSION 0.8.2, the committed-tree packager, the user README with both platforms' real security screenshots). **Phase 8,
performance and native qualification readiness, is done on Windows** (measurements against v0.8.1, a GUI journey from a downloaded
source ZIP, the write audit, native Qwen3 and OmniVoice synthesis, an OmniVoice repair; the first-run window's base size corrected)
**and natively on macOS** (measurements and Kokoro throughput against v0.8.1, a GUI journey from the release ZIP, the write audit, a
concurrent launch, a read-only copy and a disk-full image; each local-engine worker's temporary files now go with it), **and its final
Windows follow-up** (the regression of that change, which found and corrected a Windows timing gap in it; Kokoro throughput against
v0.8.1; Chatterbox; read-only, permission, concurrent-launch and FFmpeg-download cases; three owner-approved minor corrections), **and
the final macOS regression of those corrections** (first-run Cancel proved; the read-only dialog, clipped off the screen's left edge,
corrected). **Phase 9**: Codex's independent review (9A) is final; its Windows remediation (9B-1: Job Object retirement proof,
the `fresh-windows` and `optional-engines` qualification adapters) has been independently reviewed. The Windows worker and bounded
adapter corrections passed routine controls; 9B-1U was independently closed. Windows admission has independent source and inert acceptance (9B-2). The strict Windows qualification boundary is
deferred to v0.9.0. The macOS ownership handoff is implemented and independently reviewed (Revisions 47–49); macOS continuous-route
FFmpeg build qualification is deferred beyond v0.9.0 (owner, P04-F26: the macOS Converter is seeking-only for v0.9.0). The in-scope release qualification is
pending. See Handoff and the active plan.

**Pending decisions:** D-2 external scratch, D-3 ACL-locked folders, D-4 the owner's uncommitted plan/release-history archiving (see
`Handoff.md`). D-6 was approved and implemented in Phase 4.

## 12. Known limits (Implemented behaviour; details and evidence in `Handoff.md` and `Decisions.md`)

- **Qualification scope.** Windows is qualified on HOME-PC at 100% scaling only; 125%/150% scaling, Windows 10, other GPUs, a non-admin
  target and a fresh VM are unproven. The app is DPI-unaware by decision. macOS qualification (P7) is pending: `*.PREPARATION` and
  `WORKSPACE-SCALING` features carry a pending macOS standing; no clean Apple Silicon Mac with 16 GB or more has been available.
- **Security software.** Smart App Control blocks unsigned natives (sklearn `.pyd`, FFmpeg, `pythonw.exe`); a fresh venv can pull unsigned
  transitive wheels. With it enforcing, a launcher extracted from a browser-marked ZIP is refused outright until the ZIP is unblocked
  (Phase 8; the README says so since the macOS part). WinError 206 appears on over-deep paths.
  On HOME-PC (2026-12-02) a freshly downloaded OmniVoice environment could not start: SAC blocked torch 2.8.0's unsigned
  `torch\lib\shm.dll` (WinError 4551); the app reports it and changes nothing else (closeout, Windows limitations).
- **Performance and native readiness (Phase 8, HOME-PC and HOME-MacOS).** Windows, against released v0.8.1 on the same machine: base setup about 7 s
  (plus stage 0, 3 s) against 90-98 s, `.venv` 0.2 GB against 2.5 GB, warm launch 1.3 s against 2.0 s, Kokoro warm RTF 0.084 on both
  (worker against in-process). Long paths off and a standard user are BLOCKED (owner). The app's own FFmpeg download works when the
  machine has none (about 239 MB). OmniVoice's first synthesis took commit headroom from about 8.9 GB to 0.3 GB on HOME-PC without
  failing. **macOS (HOME-MacOS):** base setup about 8 s against 57-60 s, `.venv` 172 MB against 1.48 GB, warm launch 1.4 s against
  2.2 s, Kokoro warm RTF 0.065 on both (+0.8 %). Until v0.8.2 Phase 8 each Kokoro worker ended by Cancel or the app's exit left its
  phonemizer's eSpeak library copies in a `tmp*` folder (four on Windows, two on a Mac); each worker now has a temporary folder of its
  own that goes with it (`65c022c`; on Windows only once every process of the worker's Job Object is confirmed ended, `86ebf7d`;
  proved natively on both platforms before the Phase 9B-1 changes. Current Windows retirement holds identities before orderly exit,
  reconciles the final lifetime count, and retains the folder when retirement is unconfirmed. Independent routine controls passed and
  the changed native Windows regression remains owed). A crash or force-quit can still leave that one folder, and the app keeps two small roots in the
  temporary folder (`act-tts/`, `ACT-permits-<uid>/`; the README says so). A read-only app folder stops with one dialog that says to
  move the app (`6fd54b7`; centred on a Mac since `2c46e45`; the Mac `.command` still exits 0 while it is open). In a folder whose name is not ASCII uv 0.13.10 kept little of its install-time bytecode (the app runs; cause not
  established).
- **uv provisioning (Phase 4).** One Mac only (HOME-MacOS, administrator; no standard user, fresh account or real browser-quarantined
  ZIP); a moved Mac copy is repaired on its next start (its environment's interpreter link dangles until then); the PowerShell-blocked fallback's download path and a non-admin Windows account are
  untested; the launch health check samples one file per package, so deep pure-Python damage is found by the import proof (7-day window) or
  Preferences' Check and repair. A repair cache costs about 2 GB beside the environment (2.1 GB before 5C/5D, about 0.2 GB since).
- **Engine uv scratch.** A uv scratch folder left by a killed engine operation is cleared only once its owner is provably gone (folders from
  before owner records are kept). (Qwen3 through uv, Phase 5A, was removed in v0.9.0 P01-C.)
- **OmniVoice through uv (Phase 5B).** Every OmniVoice install or rebuild downloads its packages again (no package cache, A4/D-8: about
  3.7 GB on Windows, about 0.25 GB on an Apple Silicon Mac) and needs about twice the environment's size free while uv unpacks; proved
  on HOME-PC (Windows, one GPU: install, one short synthesis on CUDA fp16 and a damaged environment repaired by a consented download,
  in Phase 8; no quality claim) and natively on HOME-MacOS (one M4 Pro: install,
  cancel, repair, the real model load and one short synthesis smoke on MPS float32; no quality or parity claim).
- **Kokoro through uv (Phase 5C).** Proved on HOME-PC (Windows, CPU float32: migration, repair, cancel, real synthesis against the
  released route) and natively on HOME-MacOS (one M4 Pro, CPU float32 as before: install, migration, repairs, runtime locks, cancel,
  a short synthesis smoke; no quality or parity claim). A v0.8.1 pip-era
  copy has no package cache, so its Kokoro packages are downloaded by Install & Continue (shown first) rather than moved offline. The
  Kokoro environment costs about 1.95 GB on Windows and about 0.93 GB on an Apple Silicon Mac (clones of the cache, so less new disk)
  beside the base; the developer tools that import Kokoro rerun themselves under its interpreter (Phase 6).
- **Chatterbox Turbo through uv (Phase 5D; history: the engine was removed in v0.9.0 P01-D).** Proved on HOME-PC only (Windows, CPU float32: migration, repairs, cancel, real synthesis
  against the released route; Chatterbox is not offered on a Mac, where the reduced 28-package base and the refusals were accepted
  natively). Its environment costs about 2.14 GB; with Kokoro both carry their own
  torch, so a copy with both engines uses about 0.1 GB more than before 5D, and a copy without Chatterbox about 2 GB less. A copy whose
  Chatterbox model is not installed is not migrated (Install & Continue installs the engine, from the cache). Its own depth rule refuses
  an app folder longer than 116 characters with Windows long paths (81 without), stricter than the base's 123/87. The real-wheel contract
  tests need a Chatterbox environment in the checkout (`C:\ACT-Dev` has one since Phase 6, built offline; owner decision); the
  developer tool `chatterbox_colon_matrix.py` reruns its wheel and tokenizer steps under the engine's interpreter.
- **Migration, recovery and cleanup (Phase 6).** Proved on HOME-PC in disposable copies of a genuine v0.8.1 install with downloads
  declined (a uv cache copied in stood for an earlier consented download), and accepted natively on HOME-MacOS (2026-11-29, a
  `710d2a1`-era copy; the GUI agent-observed, not owner-observed); the consented-download path itself is proved by tests only. On Windows,
  when both the app folder's and the temporary folder's paths are not ASCII, the Kokoro voices stay unavailable (eSpeak NG can open
  neither). v0.9.0 P02-A retired that migration: the earlier interpreter, nested and sibling engines are no longer used or moved.
- **Distributions (Phase 7).** Byte identity is proved for repeat builds and LF/CRLF checkouts on Windows (CPython 3.12.15, zlib
  1.3.2) and on macOS (CPython 3.12.15, zlib 1.2.12), and the two machines built the same pair for the same packaged content; another
  toolchain may still compress differently (the manifest records it). The publishing rename never replaces anything, an empty folder
  included (`renamex_np` on macOS, refused off Windows and macOS); members colliding by a folder prefix stop the build. The macOS
  archive, a GitHub source ZIP (Archive Utility keeps the launcher's 0755) and Gatekeeper's Open Anyway are proved natively on macOS
  27. `dist/SHA256SUMS.txt` is stale (v0.6.6 only) and left for the owner.
- **Engines.** OmniVoice outputs can reach full scale; the 900 s worker stall deadline
  was measured only on CUDA.
- **Text and audio.** Narration of about 24.85 hours or more cannot be encoded; a final heading with no text is not spoken; TXT input is UTF-8
  only; xHE-AAC/USAC was never verified on real media; PDF cleaning has five pinned limits (ACT72-064). The M4B Converter refuses
  damaged and cut-short books (v0.9.0 P06-D) but cannot see audio missing without a decoder error or a timestamp gap below its length
  allowance (about 2.8 s per hour); its strict decoding and tail read were confirmed on macOS's seeking route in P06-E (the `aac_at` route used for xHE-AAC is not strict-decoded, and no damaged real xHE-AAC fixture exists).
- **macOS containment.** `setsid` escapees are unreachable, a helper can survive an app kill in a 0.2 s window, a cancel on a hung filesystem
  call cannot be interrupted; repository folders on macOS are created world-writable pending an owner decision.
- **Large workspaces.** Residual Tk work remains: Cover standard Start up to 143 ms at 5,000 images, replace-originals validation 1.3 s at
  5,000, Converter planning not cancellable; the M4B Maker and Editor do not refuse actions during a folder scan (owner call).

## 13. Retired history (not in production)

EPUB input and `ebooklib`/`bs4`/`lxml` (v0.6.1); the root `.venv-omnivoice` and `.venv-qwen3` locations; Qwen3-TTS (8 voices, two setup
components, `developer_mode` and the reference-transcript tools; v0.9.0 P01-C); `scripts/` as the application's root (v0.9.0
P04), `scripts/Universal/` and
`scripts/verify.py`; a four-document contract and the exact-four tests; `pythonw.exe` launching; the macOS-only `0.8.0+macos.1` tag (it shipped
inside v0.8.1); per-version sections of the old Briefing; the pip-era package lists (`scripts/requirements.txt`, the two v0.8.1 hash locks and their
generator, the Qwen3 and OmniVoice reference lists) and the v3 optional-setup groundwork (v0.8.2 Phase 6). Release lineage: v0.6.6 (2026-09-30), v0.7.0 (2026-11-02), v0.7.2, v0.7.3
(2026-11-12), v0.8.0 (2026-11-14, owner exception, Windows), v0.8.1 (2026-11-21 UTC, Windows and macOS); see `Changelog.md`'s index and
`files/release-history/`.

## 14. Where to read next

| Need | Read |
|---|---|
| Live state, open issues, next action | `Handoff.md` |
| Why something is the way it is | `Decisions.md` index, then the dated entry |
| What shipped when | `Changelog.md` index |
| What a feature must do and how it is verified | `Feature-Map.md`, `files/dev-work/feature-map/`, `coverage.json` |
| What verification may run | `files/dev-work/verification-gate/GATE.md` |
| The active plan | `files/plans/ACT-v0.9.0-Architecture-and-Codebase-Simplification.md` (v0.8.2's `Developer-Experience-Upgrade.md` is historical) |
| Release qualification evidence | `files/release-history/` |
