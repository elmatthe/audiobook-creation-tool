"""v0.8.x P2 -- the macOS local-engine worker: protocol, validation, Cancel, recovery, release, parity (plan 11.2.1).

These run the REAL worker program (``tts/local_engine_worker.py``: its protocol channel, requests, events and errors)
started by the REAL host through a containment owner (class A: its own group, ``child_entry.py`` and the lifeline),
with a stand-in engine in place of the model (``local_engine_stub.py``), so they need no model and run anywhere the
POSIX containment does. The real model's own proofs (CX-1 with a 3,000-character chunk in flight, KX-1(a), KX-2(a),
KX-3(a), the phoneme and seeded-PCM parity) are ``test_macos_p2_kokoro_real.py``.

* CX-2: a worker that ignores SIGTERM while blocked inside a native call is ended by SIGKILL within the route's bound.
* No new work after the latch: a request is never sent once Cancel is latched.
* CX-7 (route): after a Cancel the next request starts a new worker, which loads again and says so.
* Failures: an exit mid-chunk, a hang, a broken message, and audio that is not what was reported (float64, not finite,
  another rate, short) each end the worker and fail with an accurate message; nothing waits beyond its bound.
* Release: an engine switch closes an idle worker (off the caller's thread) and never one serving a run.
* Windows (v0.8.2 Phase 5C, superseding D17 for Kokoro): Kokoro always renders in its worker, started from the
  Kokoro environment's own interpreter inside a Job Object of its own; Cancel terminates that job -- the worker and
  everything it started, nothing else -- the runtime-use lock goes with it, and the next request starts a new worker.
* The runtime-use lock (v0.8.2 Phase 5D, correcting 5C): a worker that cannot have it -- another worker holds it, the
  environment is being changed, or it cannot be checked -- refuses before it loads anything and is retired; a build
  is refused while a worker runs; a released lock lets the next operation run.
* Temporary files (v0.8.2 Phase 8): a worker's temporary folder is one the host made for that worker alone, and it is
  removed once the worker is confirmed ended -- by Cancel, a kill or an orderly close -- so a library copy the engine
  left there (the phonemizer's eSpeak library) never outlives the worker; nothing else in the temp folder is touched.
* Parity: the parent's flow is the same on both routes -- the same prepared chunks (``v1`` and ``off``), in the same
  order, the same pauses, the same assembled PCM.
"""

from __future__ import annotations

import collections
import json
import os
import signal
import sys
import threading
import time
from pathlib import Path

import numpy as np
import pytest

from act.runtime.process import ownership as child_ownership
from act.core.cancellation import ConversionCancelled
from act.features.tts.engines import local_host as hosts

NATIVE_P2 = "native macOS only (P2): the local-engine worker, POSIX containment and real Kokoro"
POSIX = pytest.mark.skipif(not child_ownership.supported(), reason=NATIVE_P2)

HERE = Path(__file__).resolve().parent
STUB = HERE.parents[1] / "support" / "local_engine_stub.py"  # tests/support/ (v0.9.0 P04-D)
CANCEL_BOUND_S = 2.0  # plan 11.2.1: the local-engine worker's T_stop


@pytest.fixture
def stub(monkeypatch, tmp_path):
    """A factory of hosts whose worker is the real worker program serving the stand-in engine."""
    made: list[hosts.WorkerHost] = []
    record = tmp_path / "requests.jsonl"

    import act.features.tts.engines.kokoro as ks

    # v0.8.2 Phase 5C: these hosts run the stand-in on this interpreter, never the Kokoro environment's.
    monkeypatch.setattr(ks, "_kokoro_python", lambda: None)

    def make(mode: str = "ok", *, seconds: float = 0.0, owner=None, root=None, tempcopy: bool = False,
             **kwargs) -> hosts.WorkerHost:
        behaviour = {"mode": mode, "seconds": seconds, "record": str(record), "tempcopy": tempcopy}
        if root is not None:
            behaviour["root"] = str(root)
        monkeypatch.setenv("ACT_STUB_BEHAVIOUR", json.dumps(behaviour))
        host = hosts.WorkerHost("kokoro", sample_rate=24000, argv=[sys.executable, "-I", "-B", str(STUB), "kokoro"],
                                owner=owner or child_ownership.Owner(), log=lambda _s: None, **kwargs)
        made.append(host)
        return host

    make.record = record  # type: ignore[attr-defined]
    make.requests = lambda: ([json.loads(x) for x in record.read_text().splitlines()]  # type: ignore[attr-defined]
                             if record.exists() else [])
    yield make
    for host in made:
        host.close("test over")


def _request(text: str = "Hello there.") -> dict:
    return {"text": text, "voice": "af_heart", "speed": 1.0, "split_pattern": r"\n+", "seed": None}


def _gone(pid: int, start) -> bool:
    return child_ownership.process_start_time(pid) != start


def _latch_after(seconds: float):
    """A Cancel latch that closes ``seconds`` from now (a Timer, as the panel's button sets the controller's latch)."""
    state = {"set": False, "at": None}

    def close() -> None:
        state["at"] = time.monotonic()
        state["set"] = True

    threading.Timer(seconds, close).start()
    return state, (lambda: state["set"])


# --------------------------------------------------------------------------- where the route runs
def test_the_worker_serves_kokoro_alone_on_every_platform():
    """D17 kept Windows in-process; v0.8.2 Phase 5C superseded it for Kokoro, whose packages live in an environment of
    its own, so the host serves Kokoro on every platform (5D did the same for Chatterbox Turbo, removed in v0.9.0 P01-D).
    v0.9.0 P01-E removed the per-platform ``isolation_enabled``/``WORKER_EVERYWHERE`` answer no caller asked: the
    engines served are the registry's ``local_host`` engines, and Kokoro's synthesis always goes through the host."""
    from act.features.tts.engines import kokoro as kokoro_synth
    from act.runtime import engines as registry

    assert hosts.ENGINE_NAMES == {"kokoro": "Kokoro"} == registry.TABLES.local_host_names
    assert not hasattr(hosts, "isolation_enabled") and not hasattr(hosts, "WORKER_EVERYWHERE")
    source = Path(kokoro_synth.__file__).read_text(encoding="utf-8")
    assert 'hosts.host_for("kokoro"' in source


def test_kokoro_never_loads_in_the_apps_process_and_asks_for_its_environments_interpreter(monkeypatch, tmp_path):
    """No in-process route remains on any platform: the host is asked for on the Kokoro environment's interpreter,
    and the chunk goes to it with the released pipeline arguments."""
    import types

    import act.features.tts.engines.kokoro as ks

    monkeypatch.setattr(hosts.sys, "platform", "win32")
    monkeypatch.setattr(ks, "_kokoro_python", lambda: "C:/copy/.venv-engines/kokoro/Scripts/python.exe")
    monkeypatch.setattr(ks, "_get_pipeline", lambda lang_code: pytest.fail("Kokoro was loaded in the app's process"))
    asked: list = []

    class Host:
        release_when_idle = False

        def load(self, request, cancel_check=None):
            return {"reused": True}

        def synthesize(self, request, cancel_check=None):
            asked.append((request["text"], request["voice"], request["speed"], request["split_pattern"]))
            return types.SimpleNamespace(pcm=np.full(2400, 0.1, dtype=np.float32))

    def host_for(engine, *, sample_rate, log, python=None):
        asked.append((engine, python))
        return Host()

    monkeypatch.setattr(hosts, "host_for", host_for)
    written: dict = {}
    monkeypatch.setattr(ks, "_export_mp3", lambda arr, rate, out, bitrate=None, log=None: written.update(pcm=arr))
    source = tmp_path / "w.txt"
    source.write_text("One sentence here. Another one there.", encoding="utf-8")
    ks.kokoro_file_to_mp3(str(source), str(tmp_path / "w.mp3"), voice_id="af_heart", log=lambda s: None)
    assert asked == [("kokoro", "C:/copy/.venv-engines/kokoro/Scripts/python.exe"),
                     ("One sentence here. Another one there.", "af_heart", 1.0, r"\n+")]
    assert written["pcm"].size == 2400


def test_without_its_environment_kokoro_refuses_before_starting_anything(monkeypatch, tmp_path):
    import act.features.tts.engines.kokoro as ks
    from act.runtime.env import kokoro_env
    from act.runtime.setup import model_assets

    monkeypatch.setattr(ks, "_repo_root", lambda: tmp_path)
    monkeypatch.setattr(hosts, "host_for", lambda *a, **k: pytest.fail("a worker was asked for"))
    assert kokoro_env.assess(tmp_path).state == kokoro_env.ABSENT
    with pytest.raises(model_assets.AssetsUnavailable, match="Kokoro voice engine"):
        ks.synthesize_text_to_mp3("Hello.", str(tmp_path / "out.mp3"), voice_id="af_heart", log=lambda s: None)


# --------------------------------------------------------------------------- protocol
@POSIX
def test_a_worker_is_a_contained_class_a_child_that_loads_once_and_returns_validated_pcm(stub):
    owner = child_ownership.Owner()
    host = stub(owner=owner)
    first = host.load({"lang_code": "a"})
    assert first["reused"] is False and first["worker_start"] == 1
    child = owner.child(host._proc)
    assert child is not None and child.kind == child_ownership.CLASS_A, "registered with its owner as class A"
    assert os.getpgid(host.pid) == host.pid, "it leads its own process group"
    assert host.hello["pgid"] == host.pid and host.hello["engine"] == "kokoro"
    # Every record of the worker's identity names the real process (a record without it once sent a containment test
    # after process 0, which ``killpg`` reads as the caller's own group).
    identities = [e.detail for e in host.history if e.name in ("hello", "ready")]
    assert identities and all(d.get("pid") == host.pid for d in identities), identities
    assert [e.detail.get("pgid") for e in host.history if e.name == "ready"] == [host.pid]
    assert host.load({"lang_code": "a"})["reused"] is True, "a warm worker answers a repeated load at once"
    result = host.synthesize(_request("Hello there."))
    assert result.pcm.dtype == np.float32 and result.pcm.size == 240 * len("Hello there.")
    assert result.phonemes == [".ereht olleH"]
    assert not list(Path(host._scratch).glob("*")), "the chunk's file is removed once read"
    assert [r["op"] for r in stub.requests()] == ["load", "synth"]


def _assert_library_output_isolated(host, monkeypatch):
    reader_at_chatter = threading.Event()
    allow_append = threading.Event()
    observed = threading.Event()
    protocol = []
    parse = hosts.parse_event

    class DelayedTail(collections.deque):
        def append(self, line):
            if "chatter" in line:
                reader_at_chatter.set()
                allow_append.wait()
                super().append(line)
                observed.set()
            else:
                super().append(line)

    def parse_protocol(line):
        protocol.append(line)
        return parse(line)

    monkeypatch.setattr(host, "_stderr", DelayedTail(maxlen=host._stderr.maxlen))
    monkeypatch.setattr(hosts, "parse_event", parse_protocol)
    try:
        host.load({"lang_code": "a"})
        result = host.synthesize(_request())
        assert reader_at_chatter.wait(5), "the stderr reader reached the library's noise"
        assert result.pcm.dtype == np.float32 and result.pcm.size == 240 * len(_request()["text"])
        assert not observed.is_set() and not any("chatter" in line for line in host._stderr)
    finally:
        allow_append.set()
    assert observed.wait(5), "the stderr reader appended the noise"
    assert any("chatter" in line for line in host._stderr)
    assert protocol and not any("chatter" in line for line in protocol)


@POSIX
def test_library_output_never_reaches_the_protocol(stub, monkeypatch):
    _assert_library_output_isolated(stub("noise"), monkeypatch)


@POSIX
@pytest.mark.parametrize("mode, words", [("float64", "float64"), ("nan", "not finite"), ("wrong-rate", "22050 Hz"),
                                          ("short-file", "samples, not the")])
def test_audio_that_is_not_what_was_reported_fails_the_chunk_and_ends_the_worker(stub, mode, words):
    host = stub(mode)
    host.load({"lang_code": "a"})
    pid = host.pid
    start = child_ownership.process_start_time(pid)
    with pytest.raises(hosts.LocalEngineFailed, match=words):
        host.synthesize(_request())
    assert not host.alive() and _gone(pid, start)


@POSIX
def test_a_worker_that_dies_mid_chunk_fails_the_file_with_its_last_words(stub):
    host = stub("crash")
    host.load({"lang_code": "a"})
    began = time.monotonic()
    with pytest.raises(hosts.LocalEngineFailed) as raised:
        host.synthesize(_request())
    assert time.monotonic() - began < 5.0
    text = str(raised.value)
    assert "Kokoro voice engine stopped unexpectedly" in text and "exit code 3" in text
    assert "last words before it fell over" in text


@POSIX
def test_a_worker_that_stops_answering_is_stopped_at_its_bound(stub):
    host = stub("hang", chunk_timeout_s=1.0)
    host.load({"lang_code": "a"})
    pid, start = host.pid, child_ownership.process_start_time(host.pid)
    began = time.monotonic()
    with pytest.raises(hosts.LocalEngineFailed, match="stopped answering"):
        host.synthesize(_request())
    assert time.monotonic() - began < 1.0 + CANCEL_BOUND_S
    assert _gone(pid, start)


@POSIX
def test_a_missing_model_is_refused_as_assets_unavailable_not_a_pipeline_failure(stub, monkeypatch, tmp_path):
    import act.features.tts.engines.kokoro as ks
    from act.runtime.setup import model_assets

    host = stub("assets")
    monkeypatch.setattr(hosts, "_HOST", host)
    with pytest.raises(model_assets.AssetsUnavailable, match="Nothing was downloaded"):
        ks._worker_host("a", log=lambda s: None)


# --------------------------------------------------------------------------- Cancel (C1-C3 on the worker route)
@POSIX
def test_cx2_a_worker_ignoring_sigterm_inside_a_native_call_is_killed_within_the_bound(stub):
    host = stub("ignore-term")
    host.load({"lang_code": "a"})
    pid, start = host.pid, child_ownership.process_start_time(host.pid)
    latch, cancelled = _latch_after(0.4)
    with pytest.raises(ConversionCancelled):
        host.synthesize(_request(), cancel_check=cancelled)
    stopped = time.monotonic()
    names = [e.name for e in host.history]
    assert names.index("started") < names.index("cancel-seen") < names.index("killed")
    assert stopped - latch["at"] <= CANCEL_BOUND_S, f"stopped {stopped - latch['at']:.3f} s after the latch"
    assert _gone(pid, start), "the worker is gone (and reaped: it is no longer even a zombie of ours)"
    assert host._proc is None and host.history[-2].detail["returncode"] == -signal.SIGKILL


@POSIX
def test_cx1_route_cancel_mid_chunk_does_not_wait_for_the_chunk(stub):
    """A chunk whose "inference" takes 30 s inside a native call: Cancel ends it in well under the bound."""
    host = stub("ok", seconds=30.0)
    host.load({"lang_code": "a"})
    latch, cancelled = _latch_after(0.5)
    began = time.monotonic()
    with pytest.raises(ConversionCancelled):
        host.synthesize(_request("x" * 3000), cancel_check=cancelled)
    assert time.monotonic() - latch["at"] <= CANCEL_BOUND_S
    assert time.monotonic() - began < 5.0, "never after the chunk"


@POSIX
def test_nothing_is_asked_of_the_worker_once_cancel_is_latched(stub):
    host = stub()
    host.load({"lang_code": "a"})
    with pytest.raises(ConversionCancelled):
        host.synthesize(_request("Never to be spoken."), cancel_check=lambda: True)
    assert [r["op"] for r in stub.requests()] == ["load"], "no chunk request after the latch"


@POSIX
def test_cx7_route_after_a_cancel_the_next_request_cold_starts_a_new_worker(stub):
    host = stub("ok", seconds=10.0)
    host.load({"lang_code": "a"})
    first = host.pid
    latch, cancelled = _latch_after(0.3)
    with pytest.raises(ConversionCancelled):
        host.synthesize(_request(), cancel_check=cancelled)
    os.environ["ACT_STUB_BEHAVIOUR"] = json.dumps({"mode": "ok", "record": str(stub.record)})
    again = host.load({"lang_code": "a"})
    assert again["reused"] is False and again["worker_start"] == 2, "the model is loaded again, in a new worker"
    assert host.pid != first
    assert host.synthesize(_request()).pcm.size > 0


@POSIX
def test_cancel_while_the_worker_is_starting_is_seen_within_the_poll(stub, monkeypatch):
    """Cancel during the worker's own start (before it has said hello) stops it at once too."""
    host = stub("ok")
    began = time.monotonic()
    with pytest.raises(ConversionCancelled):
        host.load({"lang_code": "a"}, cancel_check=lambda: time.monotonic() - began > 0.0)
    assert time.monotonic() - began <= CANCEL_BOUND_S and not host.alive()


# --------------------------------------------------------------------------- lifecycle and release
@POSIX
def test_an_engine_switch_closes_an_idle_worker_and_never_one_serving_a_run(stub, monkeypatch):
    host = stub()
    host.load({"lang_code": "a"})
    pid, start = host.pid, child_ownership.process_start_time(host.pid)
    monkeypatch.setattr(hosts, "_HOST", host)
    hosts.engine_selected("kokoro")
    assert host.alive(), "the same engine keeps its warm worker"
    with host._request():  # a run is using it
        hosts.engine_selected("edge")
        assert host.release_when_idle and host.alive(), "never released under a running file"
    host.release_when_idle = False
    hosts.engine_selected("edge")
    deadline = time.monotonic() + 3.0
    while not _gone(pid, start) and time.monotonic() < deadline:
        time.sleep(0.02)
    assert _gone(pid, start) and hosts.current_host() is None


@POSIX
def test_host_for_another_engine_closes_the_previous_worker(stub, monkeypatch):
    host = stub()
    host.load({"lang_code": "a"})
    pid, start = host.pid, child_ownership.process_start_time(host.pid)
    monkeypatch.setattr(hosts, "_HOST", host)
    other = hosts.host_for("another-engine", sample_rate=24000, log=lambda s: None)  # (Chatterbox until v0.9.0 P01-D)
    assert other is not host and _gone(pid, start)
    monkeypatch.setattr(hosts, "_HOST", None)


@POSIX
def test_a_closing_owner_refuses_a_new_worker_with_an_accurate_failure(stub):
    owner = child_ownership.Owner()
    owner.begin_closing()
    host = stub(owner=owner)
    with pytest.raises(hosts.LocalEngineFailed, match="could not be started under the app's control"):
        host.load({"lang_code": "a"})


# --------------------------------------------------------------------------- parity of the parent's flow
SOURCE = ("Title: Parity\n\nChapter 1\n\nDr. Smith paid $3.50 on 12/03/2024 at 5 p.m. for 2 items.\n\n"
          + " ".join(f"Sentence number {n} keeps going for a while so the chunker has work to do." for n in range(90)))


def _run_route(monkeypatch, tmp_path, *, worker: bool, speech_prep, stub_factory=None) -> dict:
    import act.features.tts.engines.kokoro as ks

    texts: list[str] = []
    logged: list[str] = []
    if worker:
        host = stub_factory()
        monkeypatch.setattr(hosts, "_HOST", host)
    else:
        class Pipeline:
            def __call__(self, text, voice=None, speed=1.0, split_pattern=None):
                texts.append(text)
                length = 240 * max(1, len(text))
                yield ("g", text[::-1], (0.25 * np.sin(2 * np.pi * 220 * np.arange(length) / 24000)).astype(np.float32))

        # The pipeline call in this process (the worker's half, as before Phase 5C), so the two parents compare.
        monkeypatch.setattr(ks, "_worker_renderer", lambda lang_code, voice_id, speed, log, cancel_check: (
            lambda chunk: ks.render_with_pipeline(Pipeline(), chunk, voice_id, speed)))
    written: dict = {}
    monkeypatch.setattr(ks, "_export_mp3", lambda arr, rate, out, bitrate=None, log=None: written.update(pcm=arr))
    source = tmp_path / f"parity-{worker}-{getattr(speech_prep, 'setting', speech_prep)}.txt"
    source.write_text(SOURCE, encoding="utf-8")
    ks.kokoro_file_to_mp3(str(source), str(tmp_path / "out.mp3"), voice_id="bm_george", speed=1.1, chunk_pause_ms=50,
                          log=logged.append, speech_prep=speech_prep)
    if worker:
        texts = [r["text"] for r in stub_factory.requests() if r["op"] == "synth"]
        voices = {(r["voice"], r["speed"], r["split_pattern"], r["seed"]) for r in stub_factory.requests()
                  if r["op"] == "synth"}
        assert voices == {("bm_george", 1.1, r"\n+", None)}
        loads = [r for r in stub_factory.requests() if r["op"] == "load"]
        assert loads == [{"pid": loads[0]["pid"], "op": "load", "id": loads[0]["id"], "lang_code": "b"}]
    monkeypatch.setattr(hosts, "_HOST", None)
    return {"texts": texts, "pcm": written["pcm"], "log": [line for line in logged if "worker" not in line]}


@POSIX
@pytest.mark.parametrize("speech_prep", ["v1", "off"])
def test_the_parent_flow_is_identical_on_both_routes(monkeypatch, tmp_path, stub, speech_prep):
    """Speech preparation once in the parent, the same chunks in the same order with the same settings, the same
    pauses, the same assembled PCM: only where the model call runs differs."""
    from act.features.tts.speech.pipeline import build_snapshot

    prep = build_snapshot(speech_prep, user_dir=None)
    assert prep.enabled is (speech_prep == "v1")
    # The worker route first: the in-process route replaces ``_worker_renderer`` for the rest of this test, so run
    # after it the "worker" route would never reach the stub worker (seen natively on macOS, 5C/5D acceptance).
    via_worker = _run_route(monkeypatch, tmp_path, worker=True, speech_prep=prep, stub_factory=stub)
    in_process = _run_route(monkeypatch, tmp_path, worker=False, speech_prep=prep)
    assert len(in_process["texts"]) >= 2, "a multi-chunk text"
    assert via_worker["texts"] == in_process["texts"]
    assert np.array_equal(via_worker["pcm"], in_process["pcm"])
    assert via_worker["log"] == in_process["log"]


@POSIX
def test_speech_preparation_v1_and_off_reach_the_worker_as_the_parent_prepared_them(monkeypatch, tmp_path, stub):
    """The worker is handed exactly ``split_into_chunks(prepare(...))`` of the parent, for ``v1`` and for ``off``; the
    worker never prepares text itself (one pipeline, in the parent: plan 13 item 5)."""
    import act.features.tts.engines.kokoro as ks
    from act.features.tts.speech.document import read_source_text
    from act.features.tts.speech.pipeline import build_snapshot, prepare
    from act.features.tts.speech.profiles import KOKORO

    sent: dict = {}
    for mode in ("v1", "off"):
        stub.record.unlink(missing_ok=True)
        snapshot = build_snapshot(mode, user_dir=None)
        got = _run_route(monkeypatch, tmp_path, worker=True, speech_prep=snapshot, stub_factory=stub)
        source = tmp_path / f"parity-True-{snapshot.setting}.txt"
        expected = ks.split_into_chunks(prepare(read_source_text(source), snapshot, KOKORO).text)
        assert got["texts"] == expected, mode
        sent[mode] = " ".join(got["texts"])
    assert sent["v1"] != sent["off"], "v1 really prepared the text the worker was given"
    assert "Dr. Smith paid $3.50" in sent["off"], "off leaves the source's words as they are"


@POSIX
def test_cancel_of_a_run_ends_its_idle_worker_and_leaves_a_busy_one_to_its_own_poll(stub, monkeypatch):
    """Cancel while paused (the worker loaded and idle) ends it, so the next run cold-loads; Cancel of another engine's
    run leaves it; a worker answering a request is never touched by this hook (its request ends it within the poll)."""
    host = stub()
    host.load({"lang_code": "a"})
    pid, start = host.pid, child_ownership.process_start_time(host.pid)
    monkeypatch.setattr(hosts, "_HOST", host)
    hosts.cancel_requested("edge")
    time.sleep(0.3)
    assert host.alive(), "another engine's Cancel leaves it"
    held = threading.Event()
    release = threading.Event()

    def hold() -> None:
        with host._request():
            held.set()
            release.wait(5)

    holder = threading.Thread(target=hold)
    holder.start()
    held.wait(5)
    hosts.cancel_requested("kokoro")
    time.sleep(0.3)
    assert host.alive(), "never killed under a request from this hook"
    release.set()
    holder.join(5)
    began = time.monotonic()
    hosts.cancel_requested("kokoro")
    while not _gone(pid, start) and time.monotonic() - began < CANCEL_BOUND_S:
        time.sleep(0.01)
    assert _gone(pid, start), "the idle worker ends within the bound"
    assert host.load({"lang_code": "a"})["worker_start"] == 2, "the next run cold-starts a new worker"


# --------------------------------------------------------------------------- Windows (v0.8.2 Phase 5C: D17 superseded)
WINDOWS = pytest.mark.skipif(sys.platform != "win32", reason="the Windows worker route: a Job Object of its own")


def _running(pid: int) -> bool:
    """Windows: whether *pid* names a running process (opened for a zero-length wait only; nothing is signalled)."""
    import ctypes
    from ctypes import wintypes

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    handle = k.OpenProcess(0x00100000 | 0x1000, False, pid)  # SYNCHRONIZE | PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        return k.WaitForSingleObject(handle, 0) == 0x102  # WAIT_TIMEOUT: still running
    finally:
        k.CloseHandle(handle)


def _until(condition, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.02)
    return bool(condition())


@WINDOWS
def test_windows_the_worker_runs_in_a_job_of_its_own_loads_once_and_returns_validated_pcm(stub, monkeypatch):
    host = stub()
    first = host.load({"lang_code": "a"})
    assert first["reused"] is False and first["worker_start"] == 1
    job = getattr(host._proc, "act_job", None)
    assert job is not None and job.accounting()[0] >= 1, "admitted only inside a Job Object of its own"
    assert host.hello["engine"] == "kokoro" and host.hello["pgid"] is None and _running(host.hello["pid"])
    assert host.load({"lang_code": "a"})["reused"] is True, "a warm worker answers a repeated load at once"
    result = host.synthesize(_request("Hello there."))
    assert result.pcm.dtype == np.float32 and result.pcm.size == 240 * len("Hello there.")
    assert result.phonemes == [".ereht olleH"]
    assert not list(Path(host._scratch).glob("*")), "the chunk's file is removed once read"
    host.close("check stderr on a new worker")
    _assert_library_output_isolated(stub("noise"), monkeypatch)


@WINDOWS
def test_windows_cancel_mid_chunk_ends_the_workers_whole_job_within_the_bound_and_nothing_else(stub, tmp_path):
    """A chunk blocked in a native call while a child process of the worker's own runs: Cancel terminates the worker's
    job -- the worker (its venv launcher and interpreter) and that child -- within the bound, never waits for the chunk,
    and leaves a process outside the job running."""
    import subprocess

    bystander = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(60)"],
                                 creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        host = stub("grandchild", root=tmp_path)
        host.load({"lang_code": "a"})
        worker = host.hello["pid"]
        seen: dict = {}

        def cancelled() -> bool:  # latched once the worker's own child runs, mid-chunk
            if "at" not in seen and any(r["op"] == "grandchild" for r in stub.requests()):
                seen["at"] = time.monotonic()
            return "at" in seen

        began = time.monotonic()
        with pytest.raises(ConversionCancelled):
            host.synthesize(_request("x" * 3000), cancel_check=cancelled)
        stopped = time.monotonic()
        assert stopped - seen["at"] <= CANCEL_BOUND_S, f"stopped {stopped - seen['at']:.3f} s after the latch"
        assert stopped - began < 10.0, "never after the chunk"
        child = next(r["child"] for r in stub.requests() if r["op"] == "grandchild")
        assert _until(lambda: not _running(worker) and not _running(child), 2.0), "the whole job is ended"
        assert not host.alive() and "killed" in [e.name for e in host.history]
        assert bystander.poll() is None, "a process outside the worker's job is never touched"
    finally:
        bystander.kill()
        bystander.wait(10)


@WINDOWS
def test_windows_after_a_cancel_the_lock_is_released_and_the_next_request_starts_a_new_worker(stub, tmp_path,
                                                                                            monkeypatch):
    from act.runtime.env import leases as engine_lease, kokoro_env

    lock = engine_lease.FileLock(kokoro_env.engine_lock_path(tmp_path))
    host = stub("ok", seconds=30.0, root=tmp_path)
    host.load({"lang_code": "a"})
    assert not lock.acquire(), "the worker holds the Kokoro runtime-use lock while it runs"
    latch, cancelled = _latch_after(0.3)
    with pytest.raises(ConversionCancelled):
        host.synthesize(_request(), cancel_check=cancelled)
    assert time.monotonic() - latch["at"] <= CANCEL_BOUND_S
    assert _until(lock.acquire, 2.0), "the lock goes with the worker (an install or repair may proceed)"
    lock.release()
    monkeypatch.setenv("ACT_STUB_BEHAVIOUR", json.dumps({"mode": "ok", "record": str(stub.record),
                                                         "root": str(tmp_path)}))
    again = host.load({"lang_code": "a"})
    assert again["reused"] is False and again["worker_start"] == 2, "the model is loaded again, in a new worker"
    assert host.synthesize(_request()).pcm.size > 0


# --------------------------------------------------------------------------- the runtime-use lock (v0.8.2 Phase 5D)
# Phase 5C let a worker that could not have the lock run on unprotected. Since 5D it refuses before it loads anything,
# says why, and is retired at once (Windows: its job); nothing is left running or held. These run on Windows (a Job
# Object) and on a Mac (POSIX containment) alike.
LOCK_ROUTE = pytest.mark.skipif(sys.platform != "win32" and not child_ownership.supported(), reason=NATIVE_P2)


def _refusal_bound_s() -> float:
    from act.runtime.env import leases as engine_lease

    return engine_lease.RUNTIME_LOCK_WAIT_S + 10.0  # its brief wait for a predecessor's lock, plus an interpreter start


@LOCK_ROUTE
def test_a_second_worker_is_refused_while_the_first_holds_the_lock_and_runs_once_it_is_released(stub, tmp_path):
    first = stub("ok", root=tmp_path)
    first.load({"lang_code": "a"})
    second = stub("ok", root=tmp_path)
    began = time.monotonic()
    with pytest.raises(hosts.EngineBusy, match="in use by another window"):
        second.load({"lang_code": "a"})
    assert time.monotonic() - began < _refusal_bound_s()
    assert not second.alive() and second._proc is None and "refused" in [e.name for e in second.history]
    assert [r["pid"] for r in stub.requests() if r["op"] == "load"] == [first.hello["pid"]], \
        "the refused worker loaded nothing"
    assert first.synthesize(_request()).pcm.size > 0, "the first worker keeps working"
    first.close("done")
    assert second.load({"lang_code": "a"})["reused"] is False, "once released, the next worker runs"
    assert second.synthesize(_request()).pcm.size > 0


@LOCK_ROUTE
def test_a_worker_is_refused_while_its_environment_is_being_changed(stub, tmp_path):
    from act.runtime.env import kokoro_env

    change = kokoro_env.hold_runtime_lock(tmp_path)  # what a build or the spaCy model's install holds
    try:
        host = stub("ok", root=tmp_path)
        with pytest.raises(hosts.EngineBusy, match="being installed or repaired"):
            host.load({"lang_code": "a"})
        assert not host.alive() and not stub.requests(), "nothing was loaded or asked"
    finally:
        change.release()
    assert host.load({"lang_code": "a"})["reused"] is False and host.synthesize(_request()).pcm.size > 0


@LOCK_ROUTE
def test_a_build_is_refused_while_a_worker_uses_the_environment(stub, tmp_path, monkeypatch):
    from act.runtime.env import engine_env, kokoro_env

    monkeypatch.setattr(kokoro_env, "uv_problem", lambda root: "")
    monkeypatch.setattr(engine_env, "check", lambda root, key: None)
    host = stub("ok", root=tmp_path)
    host.load({"lang_code": "a"})
    result = kokoro_env.build(tmp_path, lambda command, offline: pytest.fail(f"uv ran: {command}"),
                              prove=lambda python: pytest.fail("proved"), downloads=False,
                              log=lambda line: None)
    assert not result.ok and result.message == kokoro_env.IN_USE_MESSAGE
    assert host.synthesize(_request()).pcm.size > 0, "the worker was not disturbed"


@LOCK_ROUTE
def test_a_lock_that_cannot_be_checked_is_reported_never_ignored(stub, tmp_path):
    from act.runtime.env import kokoro_env

    kokoro_env.engine_lock_path(tmp_path).mkdir(parents=True)  # a folder where the lock file belongs: it cannot open
    host = stub("ok", root=tmp_path)
    with pytest.raises(hosts.EngineBusy, match="could not be checked"):
        host.load({"lang_code": "a"})
    assert not host.alive() and not stub.requests()


def test_kokoro_reports_a_refused_worker_as_it_is_never_as_a_damaged_engine(monkeypatch):
    import act.features.tts.engines.kokoro as ks

    class Busy:
        def load(self, request, cancel_check=None):
            raise hosts.EngineBusy("The Kokoro voice engine is in use by another window of this app.")

    monkeypatch.setattr(ks, "_kokoro_python", lambda: None)
    monkeypatch.setattr(hosts, "host_for", lambda *a, **k: Busy())
    with pytest.raises(hosts.EngineBusy) as caught:
        ks._worker_host("a", lambda line: None)
    assert ks.PIPELINE_REPAIR_HINT not in str(caught.value), "nothing is damaged, so no repair is suggested"


@WINDOWS
def test_windows_a_cancelled_file_publishes_no_audio(stub, monkeypatch, tmp_path):
    import act.features.tts.engines.kokoro as ks

    host = stub("ok", seconds=30.0)
    monkeypatch.setattr(hosts, "_HOST", host)
    exported: list = []
    monkeypatch.setattr(ks, "_export_mp3", lambda *a, **k: exported.append(a))
    source = tmp_path / "c.txt"
    source.write_text(SOURCE, encoding="utf-8")
    latch, cancelled = _latch_after(1.0)
    with pytest.raises(ConversionCancelled):
        ks.kokoro_file_to_mp3(str(source), str(tmp_path / "c.mp3"), voice_id="af_heart", log=lambda s: None,
                              cancel_check=cancelled)
    assert time.monotonic() - latch["at"] <= CANCEL_BOUND_S
    assert exported == [] and not (tmp_path / "c.mp3").exists(), "nothing is encoded or published"
    assert not host.alive(), "the worker is ended with the file"


# --------------------------------------------------------------------------- temporary files (v0.8.2 Phase 8)
@pytest.fixture
def system_temp(monkeypatch, tmp_path):
    """The app process's temp folder, with an unrelated ``tmp*`` folder in it that must survive everything."""
    import tempfile

    folder = tmp_path / "system-temp"
    folder.mkdir()
    unrelated = folder / "tmpunrelated"
    unrelated.mkdir()
    (unrelated / "keep.txt").write_text("not the app's")
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


def _ended_by(host: hosts.WorkerHost, how: str) -> None:
    if how == "cancel":
        latch, cancelled = _latch_after(0.3)
        with pytest.raises(ConversionCancelled):
            host.synthesize(_request(), cancel_check=cancelled)
    elif how == "kill":
        host.kill("cancel")
    else:
        host.close("orderly")


@pytest.mark.parametrize("how", ["cancel", "kill", "close"])
def test_a_workers_temporary_copy_never_outlives_the_worker(stub, system_temp, how):
    """The phonemizer copies its eSpeak library into a new temporary folder per worker and removes it only at a normal
    exit, which Cancel and the app's exit never give it (Phase 8 finding, both platforms)."""
    host = stub("ok", seconds=10.0 if how == "cancel" else 0.0, tempcopy=True)
    loaded = host.load({"lang_code": "a"})
    copy = Path(loaded["tempdir"])
    assert Path(loaded["tempcopy"]).is_file() and Path(loaded["tempcopy"]).parent == copy
    own = copy.parent
    assert own.parent == system_temp and own.name.startswith("act-kokoro-worker-"), \
        "the worker's temporary folder is a fresh one the host made in the app's temp folder"
    _ended_by(host, how)
    assert not own.exists(), "the worker's own temporary folder is removed once the worker has ended"
    assert (system_temp / "tmpunrelated" / "keep.txt").read_text() == "not the app's", "nothing else is touched"


def test_a_reused_worker_keeps_its_temporary_folder_and_the_next_worker_gets_a_new_one(stub, system_temp):
    host = stub("ok", tempcopy=True)
    first = Path(host.load({"lang_code": "a"})["tempdir"]).parent
    assert host.synthesize(_request()).pcm.size > 0
    assert first.is_dir(), "a warm worker keeps its folder between requests"
    host.kill("cancel")
    second = Path(host.load({"lang_code": "a"})["tempdir"]).parent
    assert second != first and second.is_dir() and not first.exists()


# --------------------------------------------------------------------------- #
#  v0.8.2 Phase 9B-1 (independent finding 9A-02): the Windows retirement decision, proved before the folder goes
#
#  The Phase 8 Windows follow-up (found natively) waited for each member of the worker's job before removing its folder,
#  but took a membership it could not read, an empty one and a partial one as "nothing to wait for", and reported the
#  worker ended (GROUP_ENDED) whenever its venv launcher had exited. These run the production host methods
#  (``_reap_quietly`` -> ``_end_job`` -> ``ProcessJob.end_and_confirm`` -> ``_retired``) with the Windows route chosen,
#  a stand-in kernel (job_kernel_standin.py) and a stand-in launcher, on every platform; no real process is touched.
# --------------------------------------------------------------------------- #
import io  # noqa: E402
import subprocess  # noqa: E402

import job_kernel_standin as ks  # noqa: E402


class _Leader:
    """The worker's venv launcher as its ``Popen`` looks to the host: in a (stand-in) job, with its own folder."""

    def __init__(self, job, folder, *, code: int = 1, reaped: bool = True) -> None:
        self.pid, self.returncode, self.stdout, self.stderr = 4242, None, None, None
        self.stdin = io.BytesIO()
        self.act_job, self.act_temp = job, folder
        self._code, self._reaped = code, reaped

    def wait(self, timeout=None):
        if not self._reaped:
            raise subprocess.TimeoutExpired("venv launcher", timeout)
        self.returncode = self._code
        return self._code

    def poll(self):
        return self.returncode

    def kill(self):
        pass


@pytest.fixture
def windows_end(monkeypatch, tmp_path):
    """A host on the Windows route whose worker is a stand-in launcher in a job on a stand-in kernel, with its own
    temporary folder (a library copy inside) and, beside it, a bystander folder that is not the worker's."""
    monkeypatch.setattr(hosts, "_on_windows", lambda: True)
    folder = tmp_path / "act-kokoro-worker-temp-x"
    (folder / "tmpcopy").mkdir(parents=True)
    (folder / "tmpcopy" / "espeak-ng.dll").write_bytes(b"\0")
    bystander = tmp_path / "act-kokoro-worker-temp-bystander"
    bystander.mkdir()
    (bystander / "keep.txt").write_text("not this worker's", encoding="utf-8")

    def make(kernel: ks.StandInKernel, *, job: bool = True, **leader):
        logs: list[str] = []
        host = hosts.WorkerHost("kokoro", sample_rate=24000, owner=object(), log=logs.append)
        proc = host._proc = _Leader(ks.job_with(kernel) if job else None, folder, **leader)
        return host, proc, logs

    make.folder, make.bystander = folder, bystander  # type: ignore[attr-defined]
    return make


def _names(host) -> list[str]:
    return [event.name for event in host.history]


@pytest.mark.parametrize("row", ["query-raises", "empty-but-unverified", "partial-signalled", "unsignalled"])
def test_9a_02_baseline_rows_neither_remove_the_folder_nor_report_the_worker_ended(windows_end, row):
    """The four rows of the independent reproduction (9A-02), now: no removal, no GROUP_ENDED, the folder kept and the
    retirement reported unconfirmed through the existing route (the history, the log and ``Retired.problem``)."""
    kernel = ks.StandInKernel([101, 102, 103])
    if row == "query-raises":
        kernel.query_raises = OSError(5, "stand-in refusal")
    elif row == "empty-but-unverified":
        kernel.report_assigned, kernel.report_listed = 3, 0
    elif row == "partial-signalled":
        kernel.report_assigned, kernel.report_listed = 3, 1
    else:
        kernel.wait_result = {102: ks.WAIT_TIMEOUT}
    host, proc, logs = windows_end(kernel)
    retired = host._reap_quietly()
    from act.runtime.process import ownership as child_ownership

    assert retired.group != child_ownership.GROUP_ENDED and retired.problem()
    assert windows_end.folder.is_dir(), "never removed without proof that every process of the worker has ended"
    assert (windows_end.bystander / "keep.txt").is_file()
    assert "temp-kept" in _names(host) and "unconfirmed" in _names(host) and "temp-removed" not in _names(host)
    cleanup = host.last_cleanup
    assert cleanup is proc.act_cleanup and not cleanup.termination_confirmed and cleanup.termination_problem
    assert cleanup.retained and cleanup.removed is None and cleanup.unresolved
    assert any("could not be confirmed stopped" in line for line in logs)
    assert kernel.terminated == 1 and kernel.every_process_handle_closed_once()
    assert kernel.closed.count(ks.JOB) == 1, "the job is still closed (kill on close stays the ownership protection)"
    assert host._proc is None


@pytest.mark.parametrize("members", [[101, 102, 103], []], ids=["every-member-ended", "job-proved-empty"])
def test_a_confirmed_retirement_removes_only_the_workers_own_folder_and_says_so(windows_end, members):
    kernel = ks.StandInKernel(members)
    host, proc, logs = windows_end(kernel)
    retired = host._reap_quietly()
    from act.runtime.process import ownership as child_ownership

    assert retired.group == child_ownership.GROUP_ENDED and retired.problem() is None and retired.returncode == 1
    assert not windows_end.folder.exists() and (windows_end.bystander / "keep.txt").is_file()
    assert "temp-removed" in _names(host) and "temp-kept" not in _names(host) and "unconfirmed" not in _names(host)
    cleanup = host.last_cleanup
    assert cleanup.termination_confirmed and not cleanup.retained and cleanup.removed is True
    assert not cleanup.unresolved and cleanup.folder == str(windows_end.folder)
    assert proc.act_job_end.confirmed and kernel.every_process_handle_closed_once()
    assert kernel.closed.count(ks.JOB) == 1 and not logs


def test_confirmed_termination_with_a_folder_that_would_not_go_is_unresolved_cleanup_not_success(windows_end,
                                                                                                monkeypatch):
    """The worker is proved ended, so its retirement is clean -- but the folder's removal failed, and that is reported
    (noted, logged, ``unresolved``), never as a cleanup that happened."""
    import shutil

    def refuse(path, *args, onexc=None, **kwargs):
        onexc(os.unlink, str(path), PermissionError(13, "stand-in: the file is in use"))

    monkeypatch.setattr(shutil, "rmtree", refuse)
    host, _proc, logs = windows_end(ks.StandInKernel([101, 102]))
    retired = host._reap_quietly()

    assert retired.problem() is None, "the worker itself was proved ended"
    assert windows_end.folder.is_dir()
    cleanup = host.last_cleanup
    assert cleanup.termination_confirmed and not cleanup.retained
    assert cleanup.removed is False and "in use" in cleanup.removal_problem and cleanup.unresolved
    assert "temp-remove-failed" in _names(host) and "temp-removed" not in _names(host)
    assert any("could not be removed" in line for line in logs)


def test_final_accounting_disagreement_retains_the_worker_folder(windows_end, monkeypatch, tmp_path):
    kernel = ks.StandInKernel([101, 102])
    host, proc, _logs = windows_end(kernel)
    chunk_scratch = tmp_path / "chunk-scratch"
    chunk_scratch.mkdir()
    host._scratch = chunk_scratch
    accounting = proc.act_job.accounting

    def final_total():
        # Both snapshots are stable. Only the final reported lifetime total changes.
        active, total = accounting()
        return active, total + (kernel._accounting_reads == 5)

    monkeypatch.setattr(proc.act_job, "accounting", final_total)
    retired = host._reap_quietly()
    assert retired.group == child_ownership.GROUP_REMAINING and retired.problem()
    assert proc.act_cleanup.retained and windows_end.folder.is_dir()
    assert "lifetime count" in proc.act_cleanup.termination_problem
    host.close()
    assert chunk_scratch.is_dir() and host._scratch is None
    assert kernel.every_process_handle_closed_once() and kernel.closed.count(ks.JOB) == 1


def test_a_launcher_wait_error_still_releases_the_job_and_retains_the_worker_folder(windows_end, monkeypatch):
    kernel = ks.StandInKernel([101, 102])
    host, proc, _logs = windows_end(kernel)

    def broken_wait(timeout):
        raise OSError(6, "stand-in launcher wait failure")

    monkeypatch.setattr(proc, "wait", broken_wait)
    retired = host._reap_quietly()
    assert retired.group == child_ownership.GROUP_REMAINING and retired.problem()
    assert proc.act_cleanup.retained and windows_end.folder.is_dir()
    assert "stand-in launcher wait failure" in proc.act_cleanup.termination_problem
    assert kernel.every_process_handle_closed_once() and kernel.closed.count(ks.JOB) == 1
    assert proc.act_job is None


def test_a_launcher_not_reaped_in_time_is_not_a_confirmed_end(windows_end):
    host, _proc, _logs = windows_end(ks.StandInKernel([101, 102]), reaped=False)
    retired = host._reap_quietly()
    assert retired.returncode is None and retired.problem()
    assert windows_end.folder.is_dir() and host.last_cleanup.retained


def test_a_worker_with_no_job_is_never_taken_as_ended(windows_end):
    host, proc, _logs = windows_end(ks.StandInKernel([]), job=False)
    retired = host._reap_quietly()
    assert retired.problem() and windows_end.folder.is_dir()
    assert not proc.act_job_end.confirmed and host.last_cleanup.retained


@pytest.mark.parametrize("proved", [True, False], ids=["proved-ended", "not-proved"])
def test_a_cancel_is_clean_only_when_the_retirement_was_proved(windows_end, proved):
    kernel = ks.StandInKernel([101, 102])
    if not proved:
        kernel.open_error[102] = ks.ERROR_INVALID_PARAMETER
    host, _proc, _logs = windows_end(kernel)
    if proved:
        with pytest.raises(ConversionCancelled):
            host._cancel()
    else:
        with pytest.raises(hosts.LocalEngineFailed, match="could not be confirmed stopped"):
            host._cancel()


def test_a_repeated_end_keeps_the_workers_own_answer_and_ends_its_job_once(windows_end):
    kernel = ks.StandInKernel([101, 102])
    kernel.wait_result = {102: ks.WAIT_FAILED}
    host, proc, _logs = windows_end(kernel)
    _seconds, first = host._end("cancel", proc)
    _seconds, second = host._end("cancel", proc)
    assert second is first and first.problem(), "an unconfirmed end never turns into a clean one on a second request"
    assert host.kill("again") == 0.0 and host.last_end is first
    assert kernel.terminated == 1 and kernel.closed.count(ks.JOB) == 1 and kernel.every_process_handle_closed_once()
    assert "could not be waited on" in proc.act_job_end.problem and windows_end.folder.is_dir()


def test_the_espeak_fallback_link_stays_in_the_apps_temp_folder_not_the_workers(stub, system_temp):
    """The installation's own eSpeak fallback link (``act-espeak-ng-<tag>``, v0.8.2 Phases 6-7) is where it always was:
    in the temp folder of the app's own account, never inside a worker's folder that goes when the worker does."""
    from act.runtime.assets import espeak_data

    host = stub("ok", tempcopy=True)
    loaded = host.load({"lang_code": "a"})
    assert Path(loaded["tempdir"]).parent != system_temp
    assert Path(loaded["espeak_temp_root"]) == system_temp / f"{espeak_data.TEMP_ROOT_NAME}-{espeak_data.installation_tag()}"


def test_the_apps_orderly_end_gives_a_warm_worker_its_own_exit_and_removes_its_folder(stub, system_temp, monkeypatch):
    """Closing the app with a warm worker: the launcher's teardown releases it (an exit request, then its end) before
    the containment's shutdown would signal it, so nothing of the worker is left in the temp folder."""
    import act.app.launcher as launcher

    host = stub("ok", tempcopy=True)
    folder = Path(host.load({"lang_code": "a"})["tempdir"]).parent
    monkeypatch.setattr(hosts, "_HOST", host)
    launcher._end_local_engine_worker()
    assert hosts.current_host() is None
    assert [r["op"] for r in stub.requests()] == ["load"], "nothing new is asked of it"
    assert not folder.exists()
    assert (system_temp / "tmpunrelated" / "keep.txt").is_file()
