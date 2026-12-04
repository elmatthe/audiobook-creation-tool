# tts/ — the TTS Audiobook tool and its voice engines

Turns PDF and TXT files into narrated MP3s. One queue, four engines, 26 voices on Windows (20 on a Mac). The Qwen3-TTS engine and its eight voices were removed in v0.9.0 P01-C; a request for one of them is refused, never substituted (`voice_registry.RETIRED_VOICES`, `shared/engine_policy.RETIRED_ENGINE_NAMES`).

## The panel and the voice list

| Module | Role |
|---|---|
| `epub2tts_gui.py` | The TTS panel (Tk): the queue, options, run/cancel/retry, and the one dispatch that sends each file to an engine |
| `voice_registry.py` | The single list of every voice (id, label, engine, timing preset) and the order they appear in; identity is engine + id (labels and order are cosmetic, checked on import), plus the fixed tables of the reference recordings (v0.8.0: each cloned engine's own six, `REFERENCE_FOLDERS`/`REFERENCE_RECORDINGS`) |
| `generate_voice_samples.py` | Developer helper: one short sample per registered voice, for listening checks |
| `quality_corpus.py` | Copyright-safe test passages used by the quality work and the A0 characterization baselines |
| `output_names.py` | The one output file name every route uses (v0.7.0 P02B): `<source-stem>-<display label>.mp3`, with the label frozen when the run starts. Stem and label are cleaned separately (forbidden characters and separators become `_`, Unicode NFC, device names guarded); only the stem is shortened, and only when the name, a `-N` collision suffix and an engine's temporary publish name would not fit; an impossible name is refused before synthesis. Clashes are numbered `-1`, `-2` by the shared planner |

## Getting text in

| Module | Role |
|---|---|
| `pdf_extractor.py` | PDF → plain text (PyMuPDF), including dehyphenation and page-gap repair |
| `batch_convert.py` | Edge **folder** route: raw text, 3000-character chunks, one MP3 per source file. Run standalone, it names files the same way (`--label`, defaulting to the speaker's registered label) and never overwrites an earlier file |
| `edge_failures.py` | Edge failure classification shared by both Edge routes: what is retried, the one-line recovery advice, token-free diagnostics |
| `epub2tts_edge/epub2tts_edge.py` | Edge **direct** route: `Title:`/`Author:`/`#` structure, sentence splitting, comma/ellipsis/dash pauses, paragraph and chapter assembly |
| `epub2tts_edge/runner.py` | Runs one direct Edge conversion in its own private working folder, without changing the process's current folder, so several direct files convert at once (v0.7.1) |
| `worker_limits.py` | How many files one run converts at once (v0.7.1): the request held to the queue, the engine (local engines: one), the Edge service ceiling, the logical processors and the free memory the queued files are estimated to need from their real text and frozen settings; the run log names the limit that applied. Also the runtime gate: each whole-narration assembly is admitted by its real size, so a wrong estimate makes a file wait, not the machine run out of memory |
| `disk_assembly.py` | Assembling a finished narration on disk when it does not fit in memory (v0.7.1): the WAV file pydub would write, filled a block at a time, then the encode pydub would run, so the MP3 is the same file, for a fixed small amount of memory. `worker_limits.AssemblyGate` decides when. |
| `ffmpeg_watch.py` | Every FFmpeg the Edge routes start (v0.7.1): no reader threads to die of `MemoryError` and leave it blocked, and a watchdog that stops one that has stalled or been cancelled, with stated deadlines. pydub is pointed at it, so its commands and audio are unchanged. |
| `edge_requests.py` | How one Edge request answers to Cancel (v0.7.2): the waits around it, the request itself, and a driver in place of `asyncio.run` whose end is bounded. What had to be dropped or cut short is said in the log. |
| `publication.py` | How a finished narration reaches its final name, on every route and engine (v0.7.1): private staging beside the destination, one atomic operation, `overwrite=False` (the default; **Overwrite** is off unless ticked for a run) enforced by that operation, nothing partial ever published, and a failed attempt cleans up only its own staging file |
| `audio_tail.py` | The final-tail policy (v0.7.0 Q1) the local engines apply at their one final MP3 encode: no closing pause, only the terminal near-silence is shortened (150 ms kept after the last sound, never a quiet final sound cut); pure numpy |

## The engines

Production installs (v0.7.0) go through `optional_setup_worker.py` and `optional_setup_acquire.py`: OmniVoice's engine
is installed by uv from its own locked project in `engines/omnivoice/` (v0.8.2 Phase 5B), Kokoro's from `engines/kokoro/` by `../shared/kokoro_env.py` (Phase 5C; from the app's
shared package cache, offline first, with the kept spaCy model), Chatterbox Turbo's from `engines/chatterbox/` by
`../shared/chatterbox_env.py` (Phase 5D, Windows only; the same cache build), and `voice_install.py` tells the TTS panel
which component a voice needs (Install & Continue). Each engine's `uv.lock` is the one source of its packages (v0.8.2
Phase 6 retired the v0.8.1 package lists that stood beside the locks): `../shared/engine_env.py` reads what a lock
installs on a platform, which is both the pinned set an earlier version's engine is judged by and the download a person
is shown, `omnivoice_runtime.py` naming only the few file sizes the PyTorch index does not publish. The rest of that pipeline: `optional_setup.py` (the planner: readiness and every download/reuse/disk figure),
`optional_setup_lifecycle.py` (one request, one terminal outcome), `optional_setup_health.py` (bounded offline engine
proofs and busy locks) and `model_assets.py` (the pinned Kokoro, Chatterbox Turbo and spaCy identities inference
loads). Three components remain (Kokoro, Chatterbox Turbo, OmniVoice); the two Qwen3
components went with that engine in v0.9.0 P01-C.

| Engine | Modules | Notes |
|---|---|---|
| Edge TTS (network) | `batch_convert.py`, `epub2tts_edge/` | five voices |
| Kokoro (local) | `kokoro_synth.py`, `local_engine_host.py`, `local_engine_worker.py` | nine voices; Kokoro's own G2P handles numbers. Inference runs in one preemptible worker process (macOS since v0.8.x P2; every platform since v0.8.2 Phase 5C, superseding D17 for Kokoro): `local_engine_host.py` starts it from the Kokoro engine's own environment (`.venv-engines/kokoro`, built by `../shared/kokoro_env.py` from `engines/kokoro/`) -- on macOS under the app's containment owner, on Windows in a Job Object of its own -- sends it prepared text, validates the PCM it hands back, and on Cancel ends its process group (macOS) or terminates its job (Windows) at once; `local_engine_worker.py` is the worker entry (it loads through `kokoro_synth`'s own verified-files path and holds the Kokoro runtime-use lock). Speech preparation, chunking, assembly, the one encode and publication stay in the app |
| Chatterbox Turbo (local, cloned, Windows) | `chatterbox_synth.py`, `local_engine_host.py`, `local_engine_worker.py`, `engines/chatterbox/` | six voices from Chatterbox's own bundled recordings (`files/Cloned-Voice-Uploads/Chatterbox/`); 300-character chunks. Since v0.8.2 Phase 5D (superseding D17 for Chatterbox) the model runs only in the preemptible local-engine worker, started from the engine's own environment (`.venv-engines/chatterbox`, built by `../shared/chatterbox_env.py` from `engines/chatterbox/`: the 113 Windows packages v0.8.1 pinned, exact by file and hash) in a Job Object of its own: Cancel ends it at once, a chunk in flight included; the app keeps preparation, chunking, assembly, the one encode and publication. Retiring Chatterbox (planned for v0.9.0) is deleting this row's modules' Chatterbox parts, `engines/chatterbox/`, `../shared/chatterbox_env.py` and its registry entry |
| Shared local-engine support (v0.9.0 P01-B) | `runtime_support.py`, `setup_support.py`, `local_synthesis.py` | the engine-neutral parts of the former `qwen3_*` modules, moved out before Qwen3 was removed (P01-C): `runtime_support.py` (the app folder, the operating-system file lock, the machine-wide guard's mechanism, GPU detection, hashing, link and scratch checks, the setup lock's place), `setup_support.py` (the verified, resumable download, the install lock and the contained command runner every optional install uses) and `local_synthesis.py` (the local engines' chunk planner, assembly with the pause policy, chunk-audio validation, the one contained FFmpeg encode, atomic publication and worker-event parsing). OmniVoice and the setup pipeline call them; containment itself is `../shared/process_containment.py` |
| Shared speech preparation | `speech/document.py` | one decode and `Title:`/`Author:`/`#` structure loader for the local engines (A1); standard library only |
| Qwen3-TTS (removed in v0.9.0 P01-C) | -- | its eight voices, two setup components, engine project, model manifest, clone recordings and transcript bundle, installer, worker and the developer-mode transcript tools were removed; a copy updated from an earlier version may still hold its environment and models, which this version never uses, creates or deletes (P02 retires the earlier layouts) |
| OmniVoice (local, optional, Windows + NVIDIA GPU) | `omnivoice_runtime.py`, `omnivoice_synth.py`, `omnivoice_worker.py`, `omnivoice_setup.py`, `omnivoice_manifest.json`, `clone_references.py`, `data/clone_references.json` | six cloned voices (v0.8.0) in their own environment beside the app's (`.venv-engines/omnivoice`, built by uv from `engines/omnivoice/` since v0.8.2 Phase 5B; an engine v0.8.0-v0.8.1 installed inside the app's, `.venv/engines/omnivoice`, is used until the new one is installed to the end, then moved whole to `files/runtime-data/omnivoice/set-aside/`); only `omnivoice_worker.py` runs inside it, offline, one bounded batch of chunks per process. Each voice is conditioned on its own owner-curated recording (`files/Cloned-Voice-Uploads/OmniVoice/`, 44.1 kHz, used whole: at most 10 s, one hash-bound Male 1 exception of 10.227 s) with the owner-written transcript; both are pinned by SHA-256 and listed with all 12 clone references in `data/clone_references.json`, and the recording is only ever read. `omnivoice_manifest.json` pins the model snapshot (files, sizes, SHA-256, revision) and its licences; the packages are `engines/omnivoice/pyproject.toml` + `uv.lock` (88 artifacts on Windows with torch 2.8.0+cu128 from the CUDA 12.8 index, 86 PyPI artifacts on an Apple Silicon Mac), which install exactly the v0.8.1 sets (`../../files/tests/test_omnivoice_uv_project.py`). `omnivoice_setup.py` is the fifth component of the existing optional installer (v0.8.0 Phase 3): it installs with uv through `../shared/engine_env.py`, adopts (a uv environment on the managed Python holding exactly the locked set is RECORD-checked and proved, never rebuilt) or repairs (an environment it built is removed and built again; anything else is moved to `files/runtime-data/omnivoice/set-aside/`, never deleted), and only a passed proof writes the receipts the engine's readiness requires. Text is prepared once by the shared speech pipeline (route `omnivoice`) before any worker |

### Adding or removing an engine (the registry, v0.8.2 Phase 5A)

`engines/registry.py` is the one explicit list of engines (standard library only; no discovery, no plugins, no service
layer). `../shared/engine_policy.py`, `voice_registry.BACKENDS`, the optional-setup components, labels and defaults, the
first-run choices, `local_engine_host.ENGINE_NAMES`, `../shared/venv_layout.py`'s engine places and `../shared/release.py`'s
excluded environment folders and required engine projects are all derived from it. To add an engine:

1. Add one `EngineDefinition` (key, name, platforms, placement, its optional-setup `Component`s, installer, worker,
   model manifest) to `DEFINITIONS`.
2. For an independent environment (placement `engine`), add its uv project at `engines/<key>/pyproject.toml`, lock it
   with `python scripts/shared/uv_runner.py lock --engine <key>` and commit both; it is installed at
   `.venv-engines/<key>/` through `../shared/engine_env.py` (the one uv wrapper, receipts, identity, retirement) and shipped
   by the packager automatically.
3. Write the engine's own modules (installer, worker, synthesis) and voices in `voice_registry.py`.
4. Run `../../files/tests/test_engine_registry.py`: it pins the released tables, so it names every table the new engine
   changed; update its expectations deliberately.

Removing an engine is deleting its definition (and its modules); the same test shows what disappears.

## Text-route baselines

The text each route produces (structure, paragraphs, chunks, what each engine is handed) is pinned by the characterization goldens in `../../files/tests/golden/speech/`, generated by `../../files/dev-tools/speech_characterization.py` and checked by `../../files/tests/test_speech_characterization.py`.
