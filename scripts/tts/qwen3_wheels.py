"""qwen3_wheels.py — what installing the Qwen3 engine downloads, and the earlier versions' wheel store.

v0.8.2 Phase 5A: the engine is installed by uv from its locked project (``scripts/tts/engines/qwen3/uv.lock``, through
``tts.qwen3_setup``), which downloads and hash-checks exactly the locked artifacts itself, keeping no package cache.
v0.8.2 Phase 6 retired the reviewed v0.8.1 manifest that stood beside the lock (``scripts/qwen3-artifacts.json`` and
``qwen3-requirements.txt``): the download a person is shown before anything is fetched is now read from the lock
(``shared.engine_env.lock_download_bytes``), with the three file sizes the lock cannot state named here -- the PyTorch
index publishes none for torch and torchaudio, and sox is ACT's own derivative wheel.

What v0.7.0 to v0.8.1 did here -- fetch every wheel into ``files/runtime-data/qwen3/cache/wheels/`` and install them with
pip -- is retired; :func:`discard_earlier_store` gives the space of such a store back once uv has installed the engine.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from shared import engine_env
from tts import qwen3_runtime as rt
from tts import runtime_support

#: The record file the earlier wheel store kept beside its wheels (how that store is recognised as this app's).
EARLIER_RECORD_NAME = "verified.json"

#: The sizes of the locked files the lock itself cannot state, as the reviewed v0.8.1 manifest measured them (the same
#: files, by name and SHA-256). A lock change that brings another unsized file makes :func:`total_bytes` refuse until
#: its size is added here (``files/tests/test_qwen3_uv_project.py``).
UNSIZED_BYTES = {
    "torch-2.10.0+cu128-cp312-cp312-win_amd64.whl": 2_867_409_626,
    "torchaudio-2.10.0+cu128-cp312-cp312-win_amd64.whl": 1_952_021,
    "sox-1.5.0-py3-none-any.whl": 40_164,
}


def total_bytes() -> int:
    """What installing the engine downloads: every locked artifact, every time (no Qwen3 package cache is kept)."""
    return engine_env.lock_download_bytes(runtime_support.repo_root(), rt.ENGINE_KEY, "win32", UNSIZED_BYTES)


def earlier_store() -> Path:
    """``files/runtime-data/qwen3/cache/wheels/``: where v0.7.0 to v0.8.1 kept verified wheels between attempts."""
    return rt.cache_root() / "wheels"


def discard_earlier_store() -> bool:
    """Remove that store -- only when it is this app's (its ``verified.json`` record is there) and reached through no
    link -- after uv has installed the engine: nothing reads it any more. Best effort; True when it was removed."""
    folder = earlier_store()
    try:
        if runtime_support.is_link(folder) or rt.link_below_root(folder) is not None or not (folder / EARLIER_RECORD_NAME).is_file():
            return False
    except OSError:
        return False
    shutil.rmtree(folder, ignore_errors=True)
    return not folder.exists()
