"""
kokoro_synth.py — Local Kokoro TTS synthesis helpers for epub2tts-edge v1.1.

Since v0.7.0 P05B Stage 2 nothing here downloads anything. The Kokoro-82M model,
each roster voice and spaCy's English model are acquired only by the consented
optional setup; synthesis loads exactly the pinned, verified local files
(``tts.model_assets``: ``KModel(config=, model=)`` and each voice's own ``.pt``) and
refuses with ``model_assets.AssetsUnavailable`` when one is missing or is not the
approved file -- before ``kokoro`` could call ``hf_hub_download`` or misaki could
run ``spacy.cli.download``. The bootstrap/launcher redirect the HuggingFace cache
into the project tree (``files/runtime-data/models/huggingface/``); the fallback
below covers the standalone CLI/debug path where neither set ``HF_HOME`` first.

Since v0.8.2 Phase 5C Kokoro's packages live in their own environment
(``env/.venv-engines/kokoro``, ``shared.kokoro_env``) and the model runs only in the
local-engine worker started from it (``tts.local_engine_host``), on every platform:
the app's process prepares the text, sends each chunk and assembles and encodes the
PCM it gets back; the pipeline functions below run inside that worker.
"""

from __future__ import annotations

import os
from pathlib import Path

# Belt-and-suspenders: if no parent process set HF_HOME (e.g. this module is run
# directly for debugging), point the HuggingFace cache at the project tree before
# kokoro is ever imported (the kokoro import is lazy, inside the functions below,
# so this module-load-time setup runs first). Walk up to the repo root — the
# folder that contains both 'scripts/' and 'files/'.
if "HF_HOME" not in os.environ:
    _here = Path(__file__).resolve()
    for _parent in _here.parents:
        if (_parent / "scripts").is_dir() and (_parent / "files").is_dir():
            _hf = _parent / "files" / "runtime-data" / "models" / "huggingface"
            os.environ["HF_HOME"] = str(_hf)
            os.environ.setdefault("HUGGINGFACE_HUB_CACHE", str(_hf / "hub"))
            break

import sys
import tempfile
import time
from typing import Callable

import numpy as np
import soundfile as sf

try:
    from pydub import AudioSegment
except ImportError:  # v0.8.2 Phase 5C: the Kokoro worker's own environment has no pydub -- only the app encodes
    AudioSegment = None  # type: ignore[assignment,misc]

from shared import espeak_data
from shared import ffmpeg_utils
from tts import audio_tail
from tts import model_assets
from shared import work_area
from tts.speech.document import read_source_text
from tts.speech.pipeline import prepare
from tts.speech.profiles import KOKORO as KOKORO_ROUTE

#: Kokoro's model rate. Fixed by the model, not a choice made here.
SAMPLE_RATE = 24000

#: What to do when the Kokoro stack itself will not load (v0.7.0 acceptance D3). Never "pip install": since v0.8.2
#: Phase 5C the Kokoro voice engine has its own environment (``env/.venv-engines/kokoro``, ``shared.kokoro_env``), and the
#: app's launcher checks and repairs it from the package files kept on this computer; the voice setup reinstalls it.
PIPELINE_REPAIR_HINT = ("The Kokoro voice engine's environment may be damaged. Close the app and start it again with "
                        "Setup_and_Run-audiobook-creation-tool, which checks the Kokoro engine and repairs it from the "
                        "files kept on this computer; if it still fails, choose Install & Continue for a Kokoro voice "
                        "to reinstall it.")
#: The Kokoro voice engine (its own environment) is not installed or not ready (v0.8.2 Phase 5C).
ENGINE_NOT_READY = ("The Kokoro voice engine is not installed or needs to be installed again ({detail}). Nothing was "
                    "downloaded. Install it from the optional voice setup (Install & Continue; it asks first).")


def _pipeline_failure(error: Exception) -> RuntimeError:
    return RuntimeError(f"The Kokoro voices could not be loaded. {PIPELINE_REPAIR_HINT} (Details: {error})")


def _export_mp3(arr: np.ndarray, sample_rate: int, output_path: str,
                bitrate: str | None = None, log: Callable[[str], None] | None = None) -> None:
    """Write assembled PCM out as the one and only lossy generation.

    The encoding contract comes from :func:`shared.ffmpeg_utils.mp3_export_options`
    rather than from ffmpeg's defaults — see that module for why a defaulted
    export produced files whose advertised duration was half their real length.

    The v0.7.0 final-tail policy (:mod:`tts.audio_tail`) runs here, on the finished
    PCM, so no route through this encoder can publish a closing pause.
    """
    tail = audio_tail.apply_final_tail_policy(arr, sample_rate)
    if log is not None:
        log(f"  {tail.summary()}")
    # The whole narration as a WAV: in the conversion's own work-area folder when there is one (the panel's), so a killed
    # program's is recognised and removed by a later run (v0.7.2, ACT72-009).
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False, dir=work_area.current_folder()) as tmp_wav:
        tmp_wav_path = tmp_wav.name
    try:
        sf.write(tmp_wav_path, tail.pcm, sample_rate)
        AudioSegment.from_wav(tmp_wav_path).export(
            output_path, **ffmpeg_utils.mp3_export_options(bitrate))
    finally:
        Path(tmp_wav_path).unlink(missing_ok=True)

# Fires the single first-load retry (below) only once per process. The first
# KPipeline load can be transiently blocked while Windows Smart App Control / WDAC
# evaluates Kokoro's unsigned native DLLs; subsequent in-process loads that fail
# are real errors and must not be retried/swallowed.
_first_pipeline_load_attempted = False

# The launcher's record of its last Kokoro dependency proof (shared/bootstrap.py, KOKORO_PROOF_NAME), kept inside
# the venv this process runs in. A pipeline that cannot load here is the strongest evidence there is that a recorded
# success is stale, so it is deleted and the next launch proves again (and says what is wrong) instead of trusting it.
KOKORO_PROOF_NAME = ".kokoro-proof.json"


def _forget_kokoro_proof() -> None:
    try:
        (Path(sys.prefix) / KOKORO_PROOF_NAME).unlink(missing_ok=True)
    except OSError:
        pass  # best effort: the record also ages out on its own


# Cached per lang_code. Discovered by the v0.6.5 Phase 1 quality-suite harness:
# without this, every call rebuilt a whole KPipeline from scratch — harmless
# for the ordinary one-conversion-per-run app usage, but a real, measurable
# resource cost (~300+ MB working set, converging rather than growing further)
# for any single process that synthesizes with multiple Kokoro voices, as the
# harness does.
_PIPELINE_CACHE: dict = {}

_KOKORO_LANG_MAP: dict[str, str] = {
    "af_": "a",
    "am_": "a",
    "bf_": "b",
    "bm_": "b",
}


def _lang_code_for_voice(voice_id: str) -> str:
    """Derive the Kokoro pipeline lang_code from the voice prefix."""
    for prefix, code in _KOKORO_LANG_MAP.items():
        if voice_id.startswith(prefix):
            return code
    return "a"


def _local_model():
    """The Kokoro model built from the pinned, verified local files only -- or ``AssetsUnavailable``, never a download.

    Also refuses when spaCy's English model is absent: misaki's English G2P (built with every English pipeline)
    would otherwise pip-install it from an unpinned source. Same device choice as ``KPipeline`` makes for itself.
    """
    config, weights = model_assets.kokoro_model_paths()
    model_assets.require_spacy_english()
    import torch  # type: ignore
    from kokoro import KModel  # type: ignore

    device = "cuda" if torch.cuda.is_available() else "cpu"
    return KModel(repo_id=model_assets.KOKORO_REPO, config=str(config), model=str(weights)).to(device).eval()


def _contain_voice_loading(pipeline):
    """Make *pipeline* load a voice named by id from its verified local ``.pt`` instead of ``hf_hub_download``.

    ``KPipeline.load_voice`` asks ``self.load_single_voice`` for each voice; a path ending in ``.pt`` is read
    straight from disk, a bare id is fetched from the Hub at ``main``. This instance's ``load_single_voice`` turns an
    id into its verified path first (``AssetsUnavailable`` if it is missing or not the approved file) and caches the
    voice under its id, so callers keep passing ``voice=<id>``.
    """
    load_path = pipeline.load_single_voice

    def load_single_voice(voice: str):
        if voice.endswith(".pt"):
            return load_path(voice)
        pack = load_path(str(model_assets.kokoro_voice_path(voice)))
        pipeline.voices[voice] = pack
        return pack

    pipeline.load_single_voice = load_single_voice
    return pipeline


def _instantiate_pipeline(lang_code: str):
    """Lazy-import kokoro and build a KPipeline (defers loading torch to first use) from verified local files."""
    from kokoro import KPipeline  # type: ignore

    model = _local_model()  # before anything that could fetch: a missing or wrong file is refused, not downloaded

    # Between the import and the construction on purpose. Importing kokoro pulls
    # in misaki, which hands phonemizer the espeak wheel's own data directory;
    # building the pipeline is what first opens that path in native code. On an
    # installation whose paths are too long for eSpeak NG's fixed buffer, that
    # open fails over to the wheel's build-machine path and the library calls
    # exit(), killing the process before any Python handler can run. This
    # re-points it at the same bundled data through a path that fits, and does
    # nothing at all where the real one already does. See shared.espeak_data.
    espeak_data.configure()
    return _contain_voice_loading(KPipeline(lang_code=lang_code, repo_id=model_assets.KOKORO_REPO, model=model))


def _get_pipeline(lang_code: str):
    """Load (once per ``lang_code`` per process) a KPipeline, with a single
    retry on the first load.

    On a fresh Windows install, the very first attempt to load Kokoro's native
    extensions can fail while Smart App Control / WDAC evaluates the unsigned DLLs
    — surfacing as an ``ImportError`` ("DLL load failed while importing
    sparselinear: An Application Control policy has blocked this file"), or
    occasionally an ``OSError``/``RuntimeError``. The OS typically allows the DLL
    on the immediate retry, so we sleep briefly and try once more. The retry only
    fires on the first load per process (guarded by the module flag); any later
    failure is a real error and propagates immediately.
    """
    cached = _PIPELINE_CACHE.get(lang_code)
    if cached is not None:
        return cached

    try:
        pipeline = _load_pipeline(lang_code)
    except (OSError, RuntimeError, ImportError):
        _forget_kokoro_proof()
        raise
    _PIPELINE_CACHE[lang_code] = pipeline
    return pipeline


def _load_pipeline(lang_code: str):
    """The first-load-retry part of ``_get_pipeline``."""
    global _first_pipeline_load_attempted
    if not _first_pipeline_load_attempted:
        _first_pipeline_load_attempted = True
        try:
            pipeline = _instantiate_pipeline(lang_code)
        except (OSError, RuntimeError, ImportError) as exc:
            print(
                "Kokoro pipeline load blocked on first attempt (likely Windows "
                "Application Control evaluating unsigned native DLLs) — retrying in 2s"
            )
            time.sleep(2)
            try:
                pipeline = _instantiate_pipeline(lang_code)
            except (OSError, RuntimeError, ImportError) as exc2:
                raise exc2 from exc
    else:
        pipeline = _instantiate_pipeline(lang_code)
    return pipeline


# --------------------------------------------------------------------------- #
#  The model in the preemptible local-engine worker: macOS since v0.8.x P2, every platform since v0.8.2 Phase 5C
# --------------------------------------------------------------------------- #
#: The pipeline call's one setting besides voice and speed (the worker's call and the released in-process one alike).
SPLIT_PATTERN = r"\n+"


def render_with_pipeline(pipeline, text: str, voice_id: str, speed: float) -> list[np.ndarray]:
    """One prepared chunk through a loaded ``KPipeline``: every segment it yields with audio, in order (the released
    call, exactly). Runs where the pipeline is: in the Kokoro worker (``tts.local_engine_worker``)."""
    audio_chunks: list[np.ndarray] = []
    for _, _, audio in pipeline(text, voice=voice_id, speed=speed, split_pattern=SPLIT_PATTERN):
        if audio is not None:
            audio_chunks.append(audio.numpy() if hasattr(audio, "numpy") else np.array(audio))
    return audio_chunks


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _kokoro_python() -> str:
    """The Kokoro engine environment's own interpreter (``shared.kokoro_env``), or ``AssetsUnavailable`` when that
    environment is not installed or not vouched for by its receipt -- nothing is started, imported or downloaded."""
    from shared import kokoro_env

    root = _repo_root()
    state = kokoro_env.assess(root)
    if state.state == kokoro_env.REFUSED:  # v0.9.0 P02-C: never run, and installing changes nothing there
        raise model_assets.AssetsUnavailable(f"The Kokoro voice engine cannot be used. {state.reason}")
    if state.state != kokoro_env.READY:
        raise model_assets.AssetsUnavailable(ENGINE_NOT_READY.format(detail=state.reason))
    return str(kokoro_env.python(root))


def _worker_load_message(info: dict) -> str:
    where = f"{info.get('device') or 'cpu'} {info.get('dtype') or ''}".strip()
    if info.get("cached"):
        return f"Kokoro: the worker's {info.get('lang_code')!r} pipeline was already loaded."
    start = "cold start" if info.get("worker_start") else "load"
    return (f"Kokoro: model loaded in its worker process ({start} #{info.get('worker_start')}, "
            f"{info.get('load_s')} s, {where}).")


def _worker_host(lang_code: str, log: Callable[[str], None], cancel_check: Callable[[], bool] | None = None):
    """The warm Kokoro worker with ``lang_code``'s pipeline loaded, refusing exactly as the in-process load does: an
    approved file missing is ``AssetsUnavailable`` (nothing downloaded); anything else is the pipeline failure."""
    from tts import local_engine_host as hosts

    host = hosts.host_for("kokoro", sample_rate=SAMPLE_RATE, log=log, python=_kokoro_python())
    try:
        info = host.load({"lang_code": lang_code}, cancel_check=cancel_check)
    except hosts.WorkerError as exc:
        if exc.kind == "assets":
            raise model_assets.AssetsUnavailable(str(exc)) from None
        raise _pipeline_failure(RuntimeError(str(exc))) from exc
    except hosts.EngineBusy:
        raise  # v0.8.2 Phase 5D: in use or being changed -- nothing is damaged, so no repair is suggested
    except hosts.LocalEngineFailed as exc:
        raise _pipeline_failure(exc) from exc
    if not info.get("reused"):
        log(_worker_load_message(info))
    return host


def _worker_render(host, text: str, voice_id: str, speed: float,
                   cancel_check: Callable[[], bool] | None) -> list[np.ndarray]:
    """One prepared chunk through the worker: the same pipeline call, its segments' PCM concatenated in order, or an
    empty list when no segment had audio (as the released in-process route returned)."""
    from tts import local_engine_host as hosts

    try:
        result = host.synthesize({"text": text, "voice": voice_id, "speed": float(speed),
                                  "split_pattern": SPLIT_PATTERN, "seed": None}, cancel_check=cancel_check)
    except hosts.WorkerError as exc:
        if exc.kind == "assets":
            raise model_assets.AssetsUnavailable(str(exc)) from None
        raise hosts.LocalEngineFailed(f"Kokoro could not synthesize this text: {exc}") from exc
    return [result.pcm] if result.pcm.size else []


def _end_worker_after_cancel() -> None:
    """Cancel ends the worker wherever it was seen (the next run cold-loads, as after a Cancel mid-chunk)."""
    from tts import local_engine_host as hosts

    host = hosts.current_host()
    if host is not None:
        host.kill("cancel")


def _finish_worker_use() -> None:
    """A voice of another engine was chosen while this file used the worker: release it now that the file is done."""
    from tts import local_engine_host as hosts

    host = hosts.current_host()
    if host is not None and host.release_when_idle:
        hosts.release("engine switched")


def synthesize_text_to_mp3(
    text: str,
    output_path: str,
    voice_id: str,
    speed: float = 1.0,
    log: Callable[[str], None] = print,
    bitrate: str | None = None,
) -> None:
    """Synthesize `text` using Kokoro and save the result as an MP3 file at `output_path`."""
    lang_code = _lang_code_for_voice(voice_id)
    audio_chunks = _worker_renderer(lang_code, voice_id, speed, log, None)(text)
    if not audio_chunks:
        raise RuntimeError(f"Kokoro produced no audio for voice '{voice_id}'.")

    _export_mp3(np.concatenate(audio_chunks), SAMPLE_RATE, output_path, bitrate, log=log)


def split_into_chunks(text: str, max_chars: int = 3000) -> list[str]:
    """Split on sentence boundaries; falls back on whitespace."""
    if not text.strip():
        return []
    chunks: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if n - i <= max_chars:
            chunk = text[i:].strip()
            if chunk:
                chunks.append(chunk)
            break
        window_end = i + max_chars
        segment = text[i:window_end]
        break_at = None
        for punct in ".!?":
            idx = segment.rfind(punct)
            if idx == -1:
                continue
            after = i + idx + 1
            if after < n and text[after].isspace():
                break_at = after
        if break_at is None:
            break_at = window_end
            while break_at < n and not text[break_at - 1].isspace():
                break_at += 1
                if break_at - i > max_chars + 500:
                    break_at = i + max_chars
                    break
        chunk = text[i:break_at].strip()
        if chunk:
            chunks.append(chunk)
        i = break_at
        while i < n and text[i].isspace():
            i += 1
    return chunks


def kokoro_file_to_mp3(
    source_path: str,
    output_mp3_path: str,
    voice_id: str,
    speed: float = 1.0,
    end_silence_ms: int = 0,
    chunk_pause_ms: int = 50,
    log: Callable[[str], None] = print,
    cancel_check: Callable[[], bool] | None = None,
    progress_callback: Callable[[int, int], None] | None = None,
    bitrate: str | None = None,
    speech_prep=None,
) -> None:
    """Read plain text from file → Kokoro TTS → single MP3.

    ``progress_callback(done, total)`` is invoked after each synthesis chunk
    (total = chunk count). It runs on the calling (worker) thread, so a GUI
    caller must enqueue from it, never touch Tk widgets directly.

    **Assembly happens in PCM and the file is encoded exactly once.** The chunks
    are numpy arrays already, so writing each one out as its own MP3 and decoding
    it back only to merge them added a whole lossy generation for nothing.

    **No closing pause (v0.7.0 Q1).** ``chunk_pause_ms`` separates rendered chunks
    and nothing follows the last one. ``end_silence_ms`` is retained only so
    existing callers keep working; whatever is passed, no closing silence is added.
    The final-tail policy then shortens the model's own trailing near-silence.
    """
    src = Path(source_path)
    if not src.exists():
        raise FileNotFoundError(f"Source text file not found: {source_path}")

    # Decoding (utf-8-sig, so a BOM cannot hide a "Title:" line), speech preparation and the Title:/Author:/# rules are
    # the shared stages (Plan 01B A1/A3); this engine keeps its own structure options. ``speech_prep`` is the run's
    # frozen snapshot: None or "off" leaves the text exactly as the structure stage alone produced it.
    prepared = prepare(read_source_text(src), speech_prep, KOKORO_ROUTE)
    for line in prepared.details():
        log(line)
    text = prepared.text

    chunks = split_into_chunks(text)
    if not chunks:
        raise ValueError("No text content found after parsing source file.")

    log(f"Kokoro: synthesizing {len(chunks)} chunk(s) with voice '{voice_id}' speed={speed}...")

    lang_code = _lang_code_for_voice(voice_id)
    # The same chunks, in the same order, each through the same pipeline call -- in the local-engine worker running in
    # the Kokoro engine's own environment, where Cancel ends a chunk in flight instead of waiting for it (plan section
    # 11.2.1; every platform since v0.8.2 Phase 5C). Everything else here stays in this process.
    from shared.cancellation import ConversionCancelled

    try:
        _kokoro_chunks_to_mp3(chunks, output_mp3_path, voice_id, speed, chunk_pause_ms, log, cancel_check,
                              progress_callback, bitrate,
                              _worker_renderer(lang_code, voice_id, speed, log, cancel_check))
    except ConversionCancelled:
        _end_worker_after_cancel()
        raise
    finally:
        _finish_worker_use()


def _worker_renderer(lang_code: str, voice_id: str, speed: float, log: Callable[[str], None],
                     cancel_check: Callable[[], bool] | None) -> Callable[[str], list[np.ndarray]]:
    host = _worker_host(lang_code, log, cancel_check)
    return lambda chunk: _worker_render(host, chunk, voice_id, speed, cancel_check)


def _kokoro_chunks_to_mp3(chunks: list[str], output_mp3_path: str, voice_id: str, speed: float, chunk_pause_ms: int,
                          log: Callable[[str], None], cancel_check: Callable[[], bool] | None,
                          progress_callback: Callable[[int, int], None] | None, bitrate: str | None,
                          render: Callable[[str], list[np.ndarray]]) -> None:
    """The parent's half of ``kokoro_file_to_mp3`` on either route: each chunk rendered in order, the pauses between
    rendered chunks, the Cancel checks, the one assembly and the one encode. ``render`` is the only difference."""
    # Silence built at the model's own rate, so configured pauses are exact sample
    # counts rather than something resampled from another rate on the way in.
    gap = np.zeros(int(SAMPLE_RATE * chunk_pause_ms / 1000.0), dtype="float32")
    rendered: list[np.ndarray] = []
    for idx, chunk in enumerate(chunks, start=1):
        if cancel_check is not None and cancel_check():  # between chunks
            from shared.cancellation import ConversionCancelled

            raise ConversionCancelled("Conversion cancelled by user.")
        log(f"  Kokoro chunk {idx}/{len(chunks)}...")

        audio_chunks = render(chunk)

        if not audio_chunks:
            log(f"  Warning: chunk {idx} produced no audio, skipping.")
            if progress_callback is not None:
                progress_callback(idx, len(chunks))
            continue

        # The pause goes *between* rendered chunks (Q1): a skipped chunk adds none,
        # and nothing follows the last chunk that actually rendered.
        if rendered and gap.size:
            rendered.append(gap)
        rendered.append(np.concatenate(audio_chunks))
        if progress_callback is not None:
            progress_callback(idx, len(chunks))

    if not rendered:
        raise RuntimeError("Kokoro produced no audio segments.")

    if cancel_check is not None and cancel_check():  # before the one encode: nothing unfinished is written (v0.7.2)
        from shared.cancellation import ConversionCancelled

        raise ConversionCancelled("Conversion cancelled by user.")
    log("  Assembling Kokoro audio...")
    _export_mp3(np.concatenate(rendered), SAMPLE_RATE, output_mp3_path, bitrate, log=log)

    log(f"Kokoro: saved → {output_mp3_path}")
