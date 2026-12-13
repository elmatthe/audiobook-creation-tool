"""Test-only (v0.8.x P2): the REAL local-engine worker (``tts/local_engine_worker.py``: its protocol, its private
protocol channel, its error handling) serving a stand-in engine instead of a model.

    <python> -I -B local_engine_stub.py kokoro          (started by a WorkerHost whose argv names this file)

The host starts it exactly as it starts the real worker -- through its owner, so ``child_entry.py`` runs first and the
lifeline thread is watching before this file is read. Behaviour comes from ``ACT_STUB_BEHAVIOUR`` (JSON):

* ``mode``: ``ok`` (a sine whose length follows the text), ``float64``, ``nan``, ``wrong-rate``, ``short-file``,
  ``crash`` (exits 3 in the middle of a chunk, after a last word on stderr), ``hang`` (never answers),
  ``ignore-term`` (ignores SIGTERM and blocks inside a native call, ``select``, until killed), ``noise`` (prints
  library-like lines to fd 1 and Python's stdout before answering), ``assets`` (load refused as a missing model);
* ``seconds``: how long each chunk's "inference" takes (a native ``select`` wait, so no Python check can interrupt it);
* ``record``: a file each request is appended to (JSON), so a test can prove what was and was not asked;
* ``root`` (v0.8.2 Phase 5C): the copy whose Kokoro runtime-use lock the worker holds (a test's own folder); without
  it the worker holds none, so a test never touches the repository's ``files/runtime-data``.
* ``tempcopy`` (v0.8.2 Phase 8): on load, copy a library-like file into a new ``tempfile.mkdtemp()`` folder and report
  that folder as ``tempdir`` and the copy as ``tempcopy`` -- what Kokoro's phonemizer does with its eSpeak library --
  with no cleanup of its own; also report where eSpeak's temporary fallback root would be (``espeak_temp_root``). On
  Windows the copy is a real library (the interpreter's own ``sqlite3.dll``) loaded from the copy, so it stays mapped
  until the worker's process has really ended (the Phase 8 Windows follow-up).

v0.8.2 Phase 5C: it also runs on Windows, where the host starts it in a Job Object of its own; there ``grandchild``
starts a child process of the worker's own (recorded) and then blocks, so a test can prove the whole job is ended.
Never shipped.
"""

from __future__ import annotations

import json
import os
import select
import signal
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "src"
sys.path.insert(0, str(SCRIPTS))

from act.features.tts.engines import local_worker as worker  # noqa: E402

BEHAVIOUR = json.loads(os.environ.get("ACT_STUB_BEHAVIOUR", "{}"))
MODE = BEHAVIOUR.get("mode", "ok")
_LOADED: list = []  # ``tempcopy`` on Windows: the loaded copy stays mapped for the worker's lifetime


def _record(request: dict) -> None:
    path = BEHAVIOUR.get("record")
    if path:
        with open(path, "a", encoding="utf-8") as sink:
            sink.write(json.dumps({"pid": os.getpid(), **request}) + "\n")


def _native_wait(seconds: float) -> None:
    """Block inside a C call for ``seconds`` (forever when negative): what a torch operation looks like to Python.
    Windows: ``select`` takes sockets only there, so native sleeps stand in."""
    if sys.platform == "win32":
        import time

        deadline = None if seconds < 0 else time.monotonic() + seconds
        while deadline is None or time.monotonic() < deadline:
            time.sleep(0.5 if deadline is None else max(0.0, min(0.5, deadline - time.monotonic())))
        return
    read, _write = os.pipe()
    select.select([read], [], [], None if seconds < 0 else seconds)


class StubAdapter:
    sample_rate = 24000

    def versions(self) -> dict:
        return {"stub": "1"}

    def load(self, request: dict) -> dict:
        _record({"op": "load", **request})
        if MODE == "assets":
            from act.runtime.setup.model_assets import AssetsUnavailable

            raise AssetsUnavailable("Kokoro's model file kokoro-v1_0.pth is missing. Nothing was downloaded.")
        info = {"lang_code": request.get("lang_code"), "cached": False, "load_s": 0.01, "device": "cpu",
                "dtype": "float32", "threads": 1}
        if BEHAVIOUR.get("tempcopy"):
            import tempfile

            folder = tempfile.mkdtemp()
            if sys.platform == "win32":
                # v0.8.2 Phase 8 Windows: a real library copied and LOADED from the copy, as the phonemizer loads its
                # eSpeak library -- Windows cannot delete a file that a process still has mapped, so the copy goes
                # only once every process of the worker (the venv launcher's interpreter included) has really ended.
                import ctypes
                import shutil

                copy = Path(folder, "libstub-espeak.dll")
                shutil.copyfile(Path(sys.base_prefix, "DLLs", "sqlite3.dll"), copy)
                _LOADED.append(ctypes.CDLL(str(copy)))
            else:
                copy = Path(folder, "libstub-espeak.dylib")
                copy.write_bytes(b"\0" * 4096)
            info["tempdir"] = folder
            info["tempcopy"] = str(copy)
            from act.runtime.assets import espeak_data

            info["espeak_temp_root"] = str(espeak_data.candidate_roots()[-1])
        return info

    def synthesize(self, request: dict):
        import numpy as np

        _record({"op": "synth", **{k: v for k, v in request.items() if k != "out"}})
        if MODE == "ignore-term":
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            print("stub: ignoring SIGTERM, blocked in a native call", file=sys.stderr, flush=True)
            _native_wait(-1)
        if MODE == "hang":
            _native_wait(-1)
        if MODE == "grandchild":
            import subprocess

            child = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(120)"],
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            _record({"op": "grandchild", "child": child.pid})
            _native_wait(-1)
        if MODE == "crash":
            print("stub: the engine's last words before it fell over", file=sys.stderr, flush=True)
            os._exit(3)
        if MODE == "noise":
            os.write(1, b"native library chatter on fd 1\n")
            print("python library chatter on stdout")
        seconds = float(BEHAVIOUR.get("seconds", 0.0))
        if seconds:
            _native_wait(seconds)
        text = str(request["text"])
        length = 240 * max(1, len(text))
        pcm = (0.25 * np.sin(2 * np.pi * 220 * np.arange(length) / 24000)).astype(np.float32)
        if MODE == "float64":
            pcm = pcm.astype(np.float64)
        elif MODE == "nan":
            pcm[len(pcm) // 2] = np.nan
        elif MODE == "wrong-rate":
            self.sample_rate = 22050
        return pcm, {"segments": 1, "phonemes": [text[::-1]]}


def _short_file_write(pcm, out: str) -> None:
    import numpy as np

    with open(out, "wb") as handle:
        np.save(handle, pcm[: len(pcm) // 2], allow_pickle=False)


worker.ADAPTERS["kokoro"] = StubAdapter
if BEHAVIOUR.get("root"):
    worker.REPO_ROOT = Path(BEHAVIOUR["root"])  # the lock lives in the test's own copy
else:
    worker._hold_engine_lock = lambda engine: None
if MODE == "short-file":
    worker._write_pcm = _short_file_write

if __name__ == "__main__":
    sys.exit(worker.main(sys.argv[1:]))
