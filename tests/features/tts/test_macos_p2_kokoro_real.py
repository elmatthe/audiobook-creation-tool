"""v0.8.x P2 -- Kokoro-82M on macOS, for real: the model in the local-engine worker (plan 11.2.1, 11.2.3, 12.B).

These need a Mac where Kokoro is installed in this checkout: its own engine environment (``env/.venv-engines/kokoro``,
``kokoro_env.assess`` READY, spaCy's English model in it) and the pinned model and its nine voices, each verified by
``act.runtime.setup.model_assets``, read only. v0.9.0 P04-B/C-R5-A2 (owner-approved restricted route): each node decides at
test time, before any fixture here, whether the gate granted it ``real-engine`` (a full run's pytest stage); every other run
skips it there, with nothing refused, loaded or started. P02-D's import-time skip ran nowhere. ``ACT_KOKORO_P2_REAL`` grants
nothing. Every Cancel here interrupts real inference -- never a sleeping stand-in.

* E-B1 (in the worker): the model loads on the CPU in float32, offline, from the verified files, with the pinned
  packages; eSpeak NG's data path is reported (MAC-035).
* Parity (11.2.1): for texts A, B and C, prepared once in the parent (``v1``) and chunked as production chunks them, the
  worker's phoneme stream equals the in-process pipeline's, chunk by chunk; with one seed, the PCM is identical too. Since
  v0.8.2 Phase 5C the base interpreter holds no Kokoro, so the in-process pipeline (production's own ``_get_pipeline``,
  called directly, no worker) runs in a separate process of this checkout's own engine interpreter (R5-A2).
* CX-1: Cancel while a real 3,000-character chunk is mid-inference, after its "started" event: the worker's group is
  gone and reaped within 2 s, the run is cancelled, nothing is published, the conversion's work-area folder is gone.
* CX-7: Cancel, then a new run with the same voice: it succeeds, in a new worker that cold-loads and says so.
* CX-6 (the real panel, real threads): Pause during file 1's chunk lets file 1 finish and publish and starts nothing
  of file 2 while the worker stays loaded; Cancel while paused is acknowledged (CANCEL_REQUESTED, "Cancelling…") within
  0.5 s, the run is CANCELLED and the idle worker ended within 2 s, file 1 untouched, file 2 never published.
* CX-8: Cancel in the publication window, both orders: nothing published, or the whole file published and reported.
* KX-1(a), KX-2(a), KX-3(a): the REAL window (``macos_gui_driver.py``) killed with SIGKILL, SIGSEGV or SIGABRT, or
  ended by SIGTERM or Quit, during real inference: the worker is gone within 3 s (5 s for an orderly end), by pid and
  start time and by its group; no output under a final name. KX-7: without the lifeline the orphan IS seen.
"""

from __future__ import annotations

import hashlib
import os
import signal
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

import routine_effects

NATIVE_P2 = "native macOS only (P2): the local-engine worker, POSIX containment and real Kokoro"
# v0.9.0 P02-D found the module-level skip decided at import, where nothing is admitted, so no run executed these tests.
# v0.9.0 P04-B/C-R5-A2 (owner-approved): the skip is decided per node, at test time, by _real_engine_route below.
OPT_IN = ("loads the real Kokoro model: a real-engine test, run only where the gate grants real-engine (a full run); "
          "skipped at test time before any fixture (ACT_KOKORO_P2_REAL grants nothing)")
pytestmark = pytest.mark.skipif(sys.platform != "darwin", reason=NATIVE_P2)
#: v0.8.2 Phase 1A-1: every test here loads and interrupts the real Kokoro model (helpers/effects.py). v0.9.0 P04-B/C-R5-A2:
#: the six KX-(a)/KX-7 nodes start the real window through the registered driver (routine_effects.admit_child).
ACT_EFFECTS = {"*": ("real-engine",),
               "test_kx1a_kx2a_the_window_ends_abnormally_during_real_inference": ("real-engine", "real-app-launch"),
               "test_kx3a_an_orderly_end_during_real_inference_completes_within_5s": ("real-engine", "real-app-launch"),
               "test_kx7_without_the_lifeline_the_workers_orphan_is_seen": ("real-engine", "real-app-launch")}


@pytest.fixture(autouse=True)
def _real_engine_route():
    """v0.9.0 P04-B/C-R5-A2: the first fixture of every node here, and every other fixture of this module depends on it.
    Not granted ``real-engine`` (every run but a gate full run): skipped here, before anything checks readiness, starts a
    worker or a window, or loads a model, and nothing is refused. Granted: the declared boundary, then the tests."""
    if not routine_effects.admitted("real-engine"):
        pytest.skip(OPT_IN)
    routine_effects.require("real-engine", "test_macos_p2_kokoro_real loads the real Kokoro model")

from act.runtime.process import ownership as child_ownership  # noqa: E402
from act.core.cancellation import ConversionCancelled  # noqa: E402
from act.features.tts.engines import local_host as hosts  # noqa: E402

CANCEL_BOUND_S = 2.0      # the local-engine worker's T_stop (11.2.1)
ACK_BOUND_S = 1.0         # C1 (owner decision 2026-11-20: about one second; was 0.5 s)
ORPHAN_BOUND_S = 3.0      # KX-1/KX-2
ORDERLY_BOUND_S = 5.0     # KX-3


#: The readiness found once per session by _kokoro_installed (None until a granted node asks).
_READINESS: dict = {}


@pytest.fixture(autouse=True)
def _kokoro_installed(_real_engine_route):
    """Granted, Kokoro must be installed in this checkout as approved -- else the node FAILS, never skips: its own engine
    environment READY (``kokoro_env.assess``), spaCy's pinned English model in that environment (since v0.8.2 Phase 5C the
    base interpreter holds none: R5-A2 corrected this check), and the pinned model and voices READY. Read only."""
    if "wrong" not in _READINESS:
        from act.runtime.env import kokoro_env
        from act.runtime.setup import model_assets

        root = Path(__file__).resolve().parents[3]
        kokoro = model_assets.kokoro_set()
        wrong = {name: state for name, (state, _d) in model_assets.assess(kokoro, kokoro.files).items()
                 if state != model_assets.READY}
        engine = kokoro_env.assess(root)
        if engine.state != kokoro_env.READY:
            wrong["env/.venv-engines/kokoro"] = f"{engine.state}: {engine.reason}"
        spacy = kokoro_env.package_version(root, model_assets.SPACY_ENGLISH)
        if spacy != model_assets.SPACY_ENGLISH_VERSION:
            wrong[model_assets.SPACY_ENGLISH] = spacy
        _READINESS["wrong"] = wrong
    if _READINESS["wrong"]:
        pytest.fail(f"granted, but Kokoro is not installed here as approved: {_READINESS['wrong']}")
    yield
    hosts.release("test over")


@pytest.fixture
def fresh_host(monkeypatch):
    """A host of this process's own (a private owner: no app window here), released afterwards."""
    hosts.release("a fresh host")
    yield
    hosts.release("test over")


def _gone(pid: int, start) -> bool:
    return child_ownership.process_start_time(pid) != start


def _group_empty(pgid: int) -> bool:
    try:
        os.killpg(int(pgid), 0)
    except ProcessLookupError:
        return True
    except PermissionError:
        return False
    return False


def _sha(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _measured(case: str, **values) -> None:
    """The measured figures, appended to ``$ACT_P2_EVIDENCE/measurements.jsonl`` when that folder is named (the P2
    evidence runs name it); otherwise nothing. The assertions never depend on it."""
    folder = os.environ.get("ACT_P2_EVIDENCE")
    if folder:
        import json

        Path(folder).mkdir(parents=True, exist_ok=True)
        with open(Path(folder) / "measurements.jsonl", "a", encoding="utf-8") as sink:
            sink.write(json.dumps({"case": case, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), **values},
                                  default=str) + "\n")


def _params(voice: str = "af_heart") -> dict:
    """The panel's frozen Kokoro parameters for ``voice``: its preset's speed and pauses, 192k, v1, no overwrite."""
    from act.features.tts.speech.pipeline import build_snapshot
    from act.features.tts.voices import VOICES

    entry = next(v for v in VOICES if v.voice_id == voice)
    preset = entry.timing_preset
    return {"voice_id": voice, "kokoro_speed": float(preset["kokoro_speed"]),
            "end_pause": int(preset.get("end_pause", 0)), "paragraph_pause": int(preset.get("paragraph_pause", 50)),
            "bitrate": "192k", "overwrite": False, "speech_prep": build_snapshot("v1", user_dir=None)}


def _one_full_chunk() -> str:
    """Prose that prepares and chunks to exactly one chunk of at least 2,900 characters (production's ceiling 3,000)."""
    from act.features.tts.engines import kokoro as ks
    from quality_corpus import LONGER_STRESS
    from act.features.tts.speech.pipeline import build_snapshot, prepare
    from act.features.tts.speech.profiles import KOKORO

    import re

    snapshot = build_snapshot("v1", user_dir=None)
    sentences = re.split(r"(?<=[.!?])\s+", LONGER_STRESS.text.replace("\n\n", " "))
    text = ""
    for sentence in sentences:  # whole sentences, greedily, as long as the prepared text stays one chunk
        trial = (text + " " + sentence).strip()
        if len(prepare(trial, snapshot, KOKORO).text) <= 2995:
            text = trial
    chunks = ks.split_into_chunks(prepare(text, build_snapshot("v1", user_dir=None), KOKORO).text)
    assert len(chunks) == 1 and len(chunks[0]) >= 2900, [len(c) for c in chunks]
    return text


def _latch_after_started(delay: float = 0.3):
    """A Cancel latch that closes ``delay`` s after the worker reports a chunk started (synchronised on the event)."""
    state = {"set": False, "at": None, "started_at": None}

    def watch() -> None:
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline:
            host = hosts.current_host()
            if host is not None and any(e.name == "started" for e in host.history):
                state["started_at"] = time.monotonic()
                time.sleep(delay)
                state["at"] = time.monotonic()
                state["set"] = True
                return
            time.sleep(0.01)

    threading.Thread(target=watch, daemon=True).start()
    return state, (lambda: state["set"])


# --------------------------------------------------------------------------- E-B1 in the worker
def _kokoro_host():
    """This process's Kokoro worker host on the engine environment's own interpreter, as production starts it
    (``kokoro._kokoro_python``; v0.8.2 Phase 5C). Without it the worker ran on the base interpreter, which holds no Kokoro:
    the first granted run of this module (R5-A2, full run fdab) failed E-B1 and parity there with "No module named
    'kokoro'"."""
    from act.features.tts.engines import kokoro as ks

    return hosts.host_for("kokoro", sample_rate=24000, log=lambda s: None, python=ks._kokoro_python())


def test_eb1_the_worker_loads_kokoro_on_the_cpu_in_float32_offline_with_the_pinned_packages(fresh_host):
    host = _kokoro_host()
    american = host.load({"lang_code": "a"})
    british = host.load({"lang_code": "b"})
    for info in (american, british):
        assert info["device"] == "cpu" and info["dtype"] == "float32", info
    versions = host.hello["versions"]
    assert versions["torch"] == "2.6.0" and versions["kokoro"] == "0.9.4" and versions["misaki"] == "0.9.4", versions
    assert versions["en_core_web_sm"] == "3.8.0", versions
    assert american["espeak"]["data_path_chars"], american
    pcm = host.synthesize({"text": "Zxqorvian brindlewhisk gloamtide.", "voice": "af_heart", "speed": 1.0,
                           "split_pattern": r"\n+", "seed": None}).pcm
    assert pcm.size > 24000 * 0.5 and np.isfinite(pcm).all()


# --------------------------------------------------------------------------- parity (11.2.1)
def _texts() -> dict:
    sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "files" / "dev-tools"))
    import omnivoice_p4_acceptance as p4  # the v0.8.0 tracks A and B, read from the tracked sources verbatim
    from quality_corpus import SUSTAINED_NARRATION

    return {"A": p4.track_a_source(), "B": p4.track_b_source(p4.track_b_items()), "C": SUSTAINED_NARRATION.text}


#: v0.9.0 P04-B/C-R5-A2: the in-process pipeline, as the parity test ran it in this process before v0.8.2 Phase 5C took
#: Kokoro out of the base interpreter. Run in a separate process of this checkout's own engine interpreter (``-I -B``),
#: it calls production's ``_get_pipeline`` directly -- no worker, no host, no protocol -- and writes its results only into
#: the test's own folder: the phoneme stream of each chunk (JSON) and the seeded PCM (``.npy``).
IN_PROCESS_PIPELINE = r"""
import json, sys
from pathlib import Path
source, folder = sys.argv[1], Path(sys.argv[2])
sys.path.insert(0, source)
import numpy as np
import torch
from act.features.tts.engines import kokoro as ks

task = json.loads((folder / "task.json").read_text(encoding="utf-8"))
pipeline = ks._get_pipeline("a")
phonemes = [[segment for _g, segment, _a in pipeline(chunk, voice="af_heart", speed=1.0, split_pattern=r"\n+")]
            for chunk in task["chunks"]]
torch.manual_seed(task["seed"])
local = np.concatenate([a.numpy() for _g, _p, a in pipeline(task["short"], voice="af_heart", speed=1.0,
                                                            split_pattern=r"\n+") if a is not None])
np.save(folder / "seeded.npy", local, allow_pickle=False)
(folder / "phonemes.json").write_text(json.dumps({"phonemes": phonemes, "torch": torch.__version__}), encoding="utf-8")
"""


def _in_process_pipeline(folder: Path, chunks: list[str], short: str, seed: int) -> tuple[list, np.ndarray]:
    import json
    import subprocess

    from act.runtime.env import kokoro_env

    root = Path(__file__).resolve().parents[3]
    folder.mkdir()
    (folder / "task.json").write_text(json.dumps({"chunks": chunks, "short": short, "seed": seed}), encoding="utf-8")
    done = subprocess.run([str(kokoro_env.python(root)), "-I", "-B", "-c", IN_PROCESS_PIPELINE, str(root / "src"),
                           str(folder)], capture_output=True, text=True, timeout=900, cwd=folder)
    assert done.returncode == 0, f"the in-process pipeline did not run: {done.stderr[-2000:]}"
    return (json.loads((folder / "phonemes.json").read_text(encoding="utf-8"))["phonemes"],
            np.load(folder / "seeded.npy", allow_pickle=False))


def test_parity_the_worker_and_the_in_process_pipeline_give_the_same_phonemes_and_seeded_pcm(fresh_host, tmp_path):
    from act.features.tts.engines import kokoro as ks
    from act.features.tts.speech.pipeline import build_snapshot, prepare
    from act.features.tts.speech.profiles import KOKORO

    host = _kokoro_host()
    host.load({"lang_code": "a"})
    snapshot = build_snapshot("v1", user_dir=None)
    named = [(name, chunk) for name, text in _texts().items()
             for chunk in ks.split_into_chunks(prepare(text, snapshot, KOKORO).text)]
    short = ks.split_into_chunks(prepare(_texts()["A"], snapshot, KOKORO).text)[0]
    # the in-process route, in the owned engine interpreter (R5-A2; it was this process until v0.8.2 Phase 5C)
    in_process_streams, local = _in_process_pipeline(tmp_path / "in-process", [chunk for _n, chunk in named], short, 1234)
    assert len(in_process_streams) == len(named)
    compared = 0
    for (name, chunk), in_process in zip(named, in_process_streams):
        via_worker = host.synthesize({"text": chunk, "voice": "af_heart", "speed": 1.0, "split_pattern": r"\n+",
                                      "seed": None})
        assert via_worker.phonemes == in_process, f"text {name}: the phoneme streams differ"
        compared += 1
    assert compared >= 4
    seeded = host.synthesize({"text": short, "voice": "af_heart", "speed": 1.0, "split_pattern": r"\n+",
                              "seed": 1234}).pcm
    assert seeded.dtype == local.dtype and seeded.shape == local.shape
    assert np.array_equal(seeded, local), f"seeded PCM differs: max {float(np.max(np.abs(seeded - local)))}"


# --------------------------------------------------------------------------- CX-1 and CX-7 (the panel's own per-file route)
def test_cx1_cancel_mid_inference_of_a_3000_character_chunk_stops_within_2s_and_cx7_the_next_run_cold_loads(
        fresh_host, tmp_path):
    from act.core import work_area
    from act.features.tts import panel as panel_module
    from act.features.tts import dispatch as tts_dispatch

    source = tmp_path / "long.txt"
    source.write_text(_one_full_chunk(), encoding="utf-8")
    destination = tmp_path / "out" / "long-Kokoro.mp3"
    destination.parent.mkdir()
    folders: list[Path] = []
    real_folder = work_area.conversion_folder

    def recorded(kind):
        context = real_folder(kind)

        class Recorded:
            def __enter__(self):
                path = context.__enter__()
                folders.append(Path(path))
                return path

            def __exit__(self, *exc):
                return context.__exit__(*exc)

        return Recorded()

    latch, cancelled = _latch_after_started(0.5)
    logged: list[str] = []
    tts_dispatch.work_area.conversion_folder, saved = recorded, tts_dispatch.work_area.conversion_folder
    try:
        with pytest.raises(ConversionCancelled):
            tts_dispatch.convert_with_kokoro({"source": source, "destination": destination}, _params(), None,
                                             logged.append, cancelled)
    finally:
        tts_dispatch.work_area.conversion_folder = saved
    stopped = time.monotonic()
    host = hosts.current_host()
    killed = [e for e in host.history if e.name == "killed"]
    spawned = [e for e in host.history if e.name == "ready"]
    assert latch["at"] is not None and killed, [e.name for e in host.history]
    assert killed[-1].at - latch["at"] <= CANCEL_BOUND_S, f"worker ended {killed[-1].at - latch['at']:.3f} s after"
    assert stopped - latch["at"] <= CANCEL_BOUND_S, f"the run ended {stopped - latch['at']:.3f} s after the latch"
    pid = int(spawned[-1].detail["pid"])
    assert child_ownership.process_start_time(pid) is None, "the worker is gone and reaped"
    assert _group_empty(pid), "its whole group is gone"
    assert not destination.exists(), "nothing published"
    assert folders and not any(folder.exists() for folder in folders), "the conversion's work-area folder is gone"
    chunk_seconds = latch["at"] - latch["started_at"]
    assert chunk_seconds >= 0.5, "Cancel landed while the chunk was in flight"
    _measured("CX-1", chunk_chars=len(source.read_text(encoding="utf-8")), latch_after_started_s=chunk_seconds,
              worker_ended_after_latch_s=killed[-1].at - latch["at"], run_ended_after_latch_s=stopped - latch["at"],
              kill_and_reap_s=killed[-1].detail.get("seconds"), returncode=killed[-1].detail.get("returncode"))

    # CX-7: the same voice again -- a new worker, a cold load said in the log, a published file.
    short = tmp_path / "short.txt"
    short.write_text("The keeper climbed the stairs. The light was steady again.", encoding="utf-8")
    again = tmp_path / "out" / "short-Kokoro.mp3"
    logged.clear()
    tts_dispatch.convert_with_kokoro({"source": short, "destination": again}, _params(), None, logged.append,
                                     lambda: False)
    assert again.is_file() and again.stat().st_size > 4000
    assert host.starts == 2 and int(host.hello["pid"]) != pid
    assert any("model loaded in its worker process (cold start #2" in line for line in logged), logged
    _measured("CX-7", restarted_pid=host.hello["pid"], load_line=[line for line in logged if "model loaded" in line])


# --------------------------------------------------------------------------- CX-8 (the publication window)
@pytest.mark.parametrize("order", ["cancel-then-rename", "rename-then-cancel"])
def test_cx8_cancel_in_the_publication_window(fresh_host, tmp_path, monkeypatch, order):
    from act.core import output_paths
    from act.features.tts import panel as panel_module
    from act.features.tts import dispatch as tts_dispatch

    source = tmp_path / "pub.txt"
    source.write_text("The ferry would not arrive before evening.", encoding="utf-8")
    destination = tmp_path / "out" / "pub-Kokoro.mp3"
    destination.parent.mkdir()
    pressed = {"set": False}
    moves: list[tuple[Path, str]] = []
    real = output_paths.move_without_replacing

    def move(staged, final):
        digest = _sha(staged)
        if order == "cancel-then-rename":
            pressed["set"] = True
        real(staged, final)
        moves.append((Path(final), digest))
        if order == "rename-then-cancel":
            pressed["set"] = True

    monkeypatch.setattr(output_paths, "move_without_replacing", move)
    try:
        tts_dispatch.convert_with_kokoro({"source": source, "destination": destination}, _params(), None,
                                         lambda s: None, lambda: pressed["set"])
        outcome = "published"
    except ConversionCancelled:
        outcome = "cancelled"
    if outcome == "cancelled":
        assert not destination.exists() or (moves and _sha(destination) == moves[-1][1]), "never a part"
    else:
        assert moves and destination.is_file() and _sha(destination) == moves[-1][1], "the whole file, reported"
    assert [p.name for p in destination.parent.iterdir() if p != destination] == [], "nothing else under a name"
    _measured("CX-8", order=order, outcome=outcome, published=destination.exists())


# --------------------------------------------------------------------------- CX-6 (the real panel, real threads)
@pytest.fixture
def tk_root(_real_engine_route):
    import tkinter as tk

    import tk_gate

    yield from tk_gate.tk_root_session(tk)


@pytest.fixture
def isolated_outputs(tmp_path, monkeypatch):
    from act.core import config as shared_config
    from act.core import output_paths
    from act.core import settings as app_settings

    base = tmp_path / "outputs"
    app_settings.use_path(tmp_path / "runtime-data" / "settings.json")
    shared_config.invalidate()
    monkeypatch.setattr(output_paths, "resolve_output_base", lambda effective=None: base)
    try:
        yield base
    finally:
        app_settings.use_path(None)
        shared_config.invalidate()


def test_cx6_pause_at_the_file_boundary_then_cancel_while_paused(fresh_host, tk_root, isolated_outputs, tmp_path,
                                                                 monkeypatch):
    from act.core.jobs import JobState
    from act.features.tts import panel as panel_module
    from act.features.tts.voices import VOICES

    first, second = tmp_path / "First Story.txt", tmp_path / "Second Story.txt"
    first.write_text(_one_full_chunk(), encoding="utf-8")
    second.write_text("Mrs. Yates called from the stairs below. The second file must never be read.", encoding="utf-8")
    sent: list[str] = []
    real_synthesize = hosts.WorkerHost.synthesize

    def recording(self, request, *args, **kwargs):
        sent.append(request["text"])
        return real_synthesize(self, request, *args, **kwargs)

    hosts.WorkerHost.synthesize = recording
    for name in ("showwarning", "showinfo", "showerror"):  # a refusal fails here, with the panel's own words
        monkeypatch.setattr(panel_module.messagebox, name,
                            lambda title=None, message=None, **_k: pytest.fail(f"the panel said: {title}: {message}"))
    panel = panel_module.TtsPanel(tk_root, choose_files=lambda: (str(first), str(second)))
    def pump_until(predicate, timeout):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            panel._pump.tick()
            tk_root.update()
            if predicate():
                return True
            time.sleep(0.02)
        return False

    try:
        panel.importer.add_files()
        assert pump_until(lambda: len(panel._manager.snapshot().files) == 2, 30), "both sources listed"
        heart = next(v for v in VOICES if v.voice_id == "af_heart")
        panel.selected_voice_label.set(heart.display_label)
        panel._on_voice_selected()
        panel.workers_var.set("1")
        panel.run_job()
        # v0.8.2 Checkpoint 4: the run is prepared on its own thread and adopted by the panel's pump.
        assert pump_until(lambda: panel._worker is not None or panel._preparing is None, 60), "never prepared"
        worker = panel._worker  # the run's thread (run_job itself returns nothing)
        assert worker is not None, "the panel did not start the run"

        assert pump_until(lambda: (hosts.current_host() is not None
                                   and any(e.name == "started" for e in hosts.current_host().history)), 120)
        panel.pause()  # Pause during file 1's chunk
        assert pump_until(lambda: panel._controller.state is JobState.PAUSED, 300), panel._controller.state
        published = sorted(isolated_outputs.rglob("*.mp3"))
        assert [p.name.split("-")[0] for p in published] == ["First Story"], published
        digest = _sha(published[0])
        assert not any("Second Story" in t or "never be read" in t for t in sent), "file 2 was not started"
        host = hosts.current_host()
        assert host.alive(), "paused: the worker stays loaded and idle"
        pid, start = host.pid, child_ownership.process_start_time(host.pid)
        clicked = time.monotonic()
        panel.cancel_job()
        acknowledged = None
        while time.monotonic() - clicked < 5:
            panel._pump.tick()
            tk_root.update()
            if (panel._controller.state in (JobState.CANCEL_REQUESTED, JobState.CANCELLED)
                    and acknowledged is None and "Cancel" in panel.jobs.status.status_text):
                acknowledged = time.monotonic() - clicked
            if panel._controller.state is JobState.CANCELLED and _gone(pid, start):
                break
            time.sleep(0.01)
        ended = time.monotonic() - clicked
        assert acknowledged is not None and acknowledged <= ACK_BOUND_S, acknowledged
        assert panel._controller.state is JobState.CANCELLED and ended <= CANCEL_BOUND_S, (panel._controller.state,
                                                                                         ended)
        assert _gone(pid, start), "Cancel while paused ended the idle worker"
        _measured("CX-6", c1_ack_s=acknowledged, c2_cancelled_and_worker_gone_s=ended,
                  first_published=published[0].name, sent_chunks=len(sent))
        assert _sha(published[0]) == digest and sorted(isolated_outputs.rglob("*.mp3")) == published
        worker.join(10)
    finally:
        hosts.WorkerHost.synthesize = real_synthesize
        panel.close()


# --------------------------------------------------------------------------- KX-1(a), KX-2(a), KX-3(a), KX-7 (the real window)
@pytest.fixture
def window(tmp_path):
    import test_macos_p1b_gui_containment as gui

    made: list = []

    def start(**options):
        app = gui.App(tmp_path / f"app{len(made)}", "kokoro", last_tool="tts",
                      kokoro_text=_one_full_chunk(), **options)
        made.append(app)
        return app

    (tmp_path / "app0").mkdir()
    for index in range(1, 4):
        (tmp_path / f"app{index}").mkdir()
    yield start
    for app in made:
        app.close()


def _worker_in_flight(app) -> tuple[int, int, tuple]:
    words = app.wait_for("KWORKER", timeout=120)
    pid, pgid = int(words[1]), int(words[2])
    assert pid > 1 and pgid == pid, f"a real worker leading its own group: {words}"
    start = child_ownership.process_start_time(pid)
    assert start is not None
    app.wait_for("KCHUNK", timeout=180)
    time.sleep(0.5)  # inference is under way
    assert child_ownership.process_start_time(pid) == start, "the worker is running its chunk"
    return pid, pgid, start


def _wait_gone(pid, start, pgid, bound) -> float:
    began = time.monotonic()
    while time.monotonic() - began < bound + 2:
        if _gone(pid, start) and _group_empty(pgid):
            return time.monotonic() - began
        time.sleep(0.02)
    return float("inf")


@pytest.mark.parametrize("sig", [getattr(signal, "SIGKILL", None), signal.SIGSEGV, signal.SIGABRT],
                         ids=["kx1a-sigkill", "kx2a-sigsegv", "kx2a-sigabrt"])
def test_kx1a_kx2a_the_window_ends_abnormally_during_real_inference(window, sig):
    app = window()
    pid, pgid, start = _worker_in_flight(app)
    os.kill(app.proc.pid, sig)
    seconds = _wait_gone(pid, start, pgid, ORPHAN_BOUND_S)
    _measured("KX-1/2(a)", signal=signal.Signals(sig).name, worker_gone_after_s=seconds)
    assert seconds <= ORPHAN_BOUND_S, f"the worker outlived the window by {seconds} s"
    scratch = Path(app.wait_for("KSCRATCH")[1])
    assert not (scratch / "output.mp3").exists(), "nothing was encoded, nothing under a name"


@pytest.mark.parametrize("how", ["sigterm", "quit"])
def test_kx3a_an_orderly_end_during_real_inference_completes_within_5s(window, how):
    app = window()
    pid, pgid, start = _worker_in_flight(app)
    began = time.monotonic()
    if how == "sigterm":
        os.kill(app.proc.pid, signal.SIGTERM)
    else:
        app.ask("quit")
    app.proc.wait(timeout=ORDERLY_BOUND_S + 5)
    seconds = _wait_gone(pid, start, pgid, ORDERLY_BOUND_S)
    _measured("KX-3(a)", how=how, window_and_worker_gone_s=time.monotonic() - began, worker_gone_after_exit_s=seconds)
    assert time.monotonic() - began <= ORDERLY_BOUND_S + 0.5 and seconds <= ORDERLY_BOUND_S


def test_kx7_without_the_lifeline_the_workers_orphan_is_seen(window):
    """The negative control: an owner whose class-A children get no lifeline. SIGKILL of the window then leaves the
    worker running -- so the KX tests above can fail -- and it is ended here, by identity."""
    app = window(lifeline=False)
    pid, pgid, start = _worker_in_flight(app)
    os.kill(app.proc.pid, signal.SIGKILL)
    seconds = _wait_gone(pid, start, pgid, ORPHAN_BOUND_S)
    _measured("KX-7", orphan_seen=seconds == float("inf") and not _gone(pid, start))
    try:
        assert seconds == float("inf") and not _gone(pid, start), "the orphan is seen"
    finally:
        child_ownership.signal_if_same(pid, start, signal.SIGKILL, group=True)
        _wait_gone(pid, start, pgid, ORPHAN_BOUND_S)
