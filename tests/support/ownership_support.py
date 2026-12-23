"""v0.9.0 P02-B-R2: lay out and record a test's synthetic base environment the way this copy's own setup does.

Since P02-B-R2 nothing about a folder makes it this copy's environment -- not its ``pyvenv.cfg``, its uv or Python, a
receipt, a working interpreter or successful imports -- only the ownership record of the very folder setup made
(``act.runtime.bootstrap.ownership.OWNERSHIP_FILE``; conftest points it at a scratch file for every test). A test whose subject is an
environment this copy made records it here once it has laid the folder (and its interpreter) out; a test about a folder
this copy did not make simply does not.

The interpreter must also be what this copy's uv makes before anything may run it (``bootstrap.interpreter_problem``):
on Windows a file, whose identity the record keeps; on macOS the link uv makes, ending at this copy's own managed
Python. A test never relies on the real managed Python, and a macOS test never links to it -- something written
through the link would change it -- but to a stand-in in its own folder (:func:`stand_in_app_python`).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from act.runtime.bootstrap import common, ownership
from act.runtime.env import uv as uv_runner

# The checkout itself, never ``bootstrap.REPO_ROOT`` (tests move that into their own folder).
_REAL_REPO_ROOT = Path(__file__).resolve().parents[2]


def stand_in_app_python(monkeypatch, tmp_path: Path) -> Path:
    """A stand-in for this copy's managed Python (``python.exe`` on Windows, ``python3.12`` on macOS) in the test's own
    folder, laid out like the real one, which ``bootstrap.APP_PYTHON`` names for the test: an environment's interpreter
    is judged against it (and on macOS linked to it) without the real one being needed or reached. Returns it."""
    root = tmp_path / "stand-in-app"
    python = uv_runner.managed_python(root, "win32" if sys.platform == "win32" else "darwin")
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_bytes(b"#!/bin/sh\nexit 1\n")
    python.chmod(0o755)
    monkeypatch.setattr(common, "APP_PYTHON", python)
    monkeypatch.setattr(common, "APP_PYTHON_ROOT", root)
    return python


def make_interpreter(path: Path, content: bytes = b"not a real interpreter") -> Path:
    """An interpreter at *path* in the form this copy's uv makes on this host: Windows, a file holding *content*; POSIX,
    the link to ``bootstrap.APP_PYTHON`` (a stand-in: :func:`stand_in_app_python`)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        path.write_bytes(content)
    else:
        assert not Path(common.APP_PYTHON).resolve().is_relative_to(_REAL_REPO_ROOT), \
            "a test linked an environment to the real managed Python: use stand_in_app_python first"
        if os.path.lexists(path):
            path.unlink()
        os.symlink(common.APP_PYTHON, path)
    return path


def record_environment() -> dict:
    """Record the folder at ``bootstrap.VENV_DIR`` as the environment this copy made, with its interpreter file as it is
    now (Windows; macOS judges the interpreter by its link to this copy's own Python). Returns the entry."""
    identity = ownership.directory_identity(common.VENV_DIR)
    assert identity is not None, f"{common.VENV_DIR} cannot be identified"
    entry = {"id": identity, "reserved": None,
             "interpreter": ownership._file_identity(common.venv_python()) if common.IS_WINDOWS else None}
    ownership._write_record(entry, None)
    return entry
