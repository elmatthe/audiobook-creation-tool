"""v0.8.2 Phase 5A — ``act.runtime.env.engine_env``: what every independent engine environment (``.venv-engines/<key>``) shares.

Ownership (v0.9.0 P02-C: only this copy's record of the folder it made), identity (an owned uv-built environment on
its managed CPython, at its own place, through no link) and the receipt that binds it to its project's lock and that
interpreter. Every root here is ``tmp_path``; no process is started. (v0.9.0 P02-C retired ``retire``, which moved what
the app did not make out of an engine's place: it is now refused and left exactly where it is.)

v0.9.0 P01-C: the subject is OmniVoice's environment (``.venv-engines/omnivoice``), where it was Qwen3's; the stand-ins
come from ``engine_test_support`` and the invariants are unchanged.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from act.runtime.env import engine_env, env_ownership, uv as uv_runner, venv_layout

from engine_test_support import (make_engine_project, make_managed_python, make_own_engine, make_uv_engine,
                                 record_engine)

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="these tests build Windows-shaped stand-ins of an "
                                ".venv-engines environment and of the managed CPython (Scripts/python.exe)")
KEY = "omnivoice"


@pytest.fixture()
def root(tmp_path, monkeypatch):
    make_managed_python(tmp_path, monkeypatch)
    make_engine_project(tmp_path, KEY)
    return tmp_path


def built(root: Path) -> Path:
    return make_own_engine(root, KEY)


def _cfg(folder: Path, **changes) -> None:
    lines = []
    for line in (folder / "pyvenv.cfg").read_text(encoding="utf-8").splitlines():
        key = line.partition("=")[0].strip()
        if key in changes:
            if changes[key] is not None:
                lines.append(f"{key} = {changes[key]}")
            changes.pop(key)
        else:
            lines.append(line)
    (folder / "pyvenv.cfg").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_the_registry_names_its_place_and_its_project(root):
    assert engine_env.env_dir(root, KEY) == root / "env" / ".venv-engines" / "omnivoice"  # v0.8.2 Phase 5B
    assert engine_env.project_dir(root, KEY) == root / "env" / "projects" / "omnivoice"
    assert engine_env.env_python(root, KEY, "win32") == root / "env" / ".venv-engines" / "omnivoice" / "Scripts" / "python.exe"
    assert engine_env.env_dir(root, "kokoro") == root / "env" / ".venv-engines" / "kokoro"  # v0.8.2 Phase 5C
    assert engine_env.project_dir(root, "kokoro") == root / "env" / "projects" / "kokoro"
    with pytest.raises(ValueError, match="no environment of its own"):  # Edge stays in the app's own environment
        engine_env.env_dir(root, "edge")
    # v0.9.0 P01-C / P01-D: Qwen3 and Chatterbox Turbo (its own place since v0.8.2 Phase 5D) are no engines of the
    # registry any more
    for retired in ("qwen3", "chatterbox"):
        with pytest.raises(KeyError):
            engine_env.env_dir(root, retired)
    engine_env.check(root, KEY)  # this copy's own place and project
    (engine_env.project_dir(root, KEY) / "uv.lock").unlink()
    with pytest.raises(uv_runner.TargetRefused):
        engine_env.check(root, KEY)


def test_a_uv_built_environment_on_the_managed_python_is_its_own(root):
    built(root)
    assert engine_env.identity_problem(root, KEY) == ""


DAMAGES = {
    "not installed": (lambda r, f: None, "not installed"),
    "a file, not a folder": (lambda r, f: f.write_bytes(b"x"), "was not made by this copy"),
    "no pyvenv.cfg": (lambda r, f: (make_uv_engine(f, r), (f / "pyvenv.cfg").unlink()), "no readable pyvenv.cfg"),
    "sees the system's packages": (lambda r, f: (make_uv_engine(f, r), _cfg(f, **{
        "include-system-site-packages": "true"})), "not isolated"),
    "not built by uv": (lambda r, f: (make_uv_engine(f, r), _cfg(f, uv=None)), "not built by uv"),
    "no interpreter": (lambda r, f: (make_uv_engine(f, r), venv_layout.interpreter(f).unlink()), "interpreter is missing"),
    "built on another Python": (lambda r, f: (make_uv_engine(f, r), _cfg(f, home=r / "elsewhere")), ""),
    "the managed Python is gone": (lambda r, f: (make_uv_engine(f, r),
                                                 uv_runner.managed_python(r).unlink()), ""),
    "the managed Python is another build": (lambda r, f: (make_uv_engine(f, r), (
        uv_runner.managed_python_home(r, "win32") / "BUILD").write_text("19990101", encoding="ascii")), ""),
}


@pytest.mark.parametrize("damage", list(DAMAGES))
def test_an_environment_that_cannot_be_shown_to_be_its_own_is_refused_with_a_reason(root, damage):
    harm, words = DAMAGES[damage]
    folder = engine_env.env_dir(root, KEY)
    folder.parent.mkdir(parents=True, exist_ok=True)
    harm(root, folder)
    if folder.is_dir():  # this copy made the folder; what it holds is what is wrong
        record_engine(root, KEY)
    problem = engine_env.identity_problem(root, KEY)
    assert problem and words in problem, problem


def test_a_moved_or_copied_environment_is_never_its_own(root):
    built(root)
    elsewhere = root / "copy-of-engine"
    make_uv_engine(elsewhere, root)
    assert "not at its own location" in engine_env.identity_problem(root, KEY, elsewhere)


def test_an_environment_reached_through_a_link_is_refused(root, tmp_path_factory):
    from test_runtime_support import make_junction

    decoy = tmp_path_factory.mktemp("decoy")
    make_uv_engine(decoy / KEY, root)
    make_junction(root / "env" / ".venv-engines", decoy)
    assert "link" in engine_env.identity_problem(root, KEY)


def test_the_receipt_vouches_only_for_the_lock_and_python_it_was_written_for(root):
    built(root)
    assert engine_env.receipt_problem(root, KEY) == "it has no installation receipt (the last install did not finish)"
    receipt = engine_env.write_receipt(root, KEY, health={"probe": "ok"})
    assert receipt["engine"] == KEY and receipt["manager"] == "uv" and receipt["uv"] == uv_runner.UV_VERSION
    assert receipt["lock"] == engine_env.lock_identity(root, KEY) and receipt["profile"] == uv_runner.PROFILE_USER
    assert engine_env.read_receipt(root, KEY) == receipt and engine_env.receipt_problem(root, KEY) == ""
    assert not list(engine_env.env_dir(root, KEY).glob("*.tmp"))  # written whole, through a temporary file

    lock = engine_env.project_dir(root, KEY) / "uv.lock"
    original = lock.read_bytes()
    lock.write_bytes(original + b"# another lock\n")
    assert "different version of its package lock" in engine_env.receipt_problem(root, KEY)
    lock.write_bytes(original.replace(b"\n", b"\r\n"))  # line endings alone change nothing
    assert engine_env.receipt_problem(root, KEY) == ""

    build = uv_runner.managed_python_home(root, "win32") / "BUILD"
    pinned = build.read_text(encoding="ascii")
    build.write_text("19990101", encoding="ascii")
    assert "Python it was built on has changed" in engine_env.receipt_problem(root, KEY)
    build.write_text(pinned, encoding="ascii")

    engine_env.invalidate_receipt(root, KEY)
    assert engine_env.read_receipt(root, KEY) is None and "no installation receipt" in engine_env.receipt_problem(root,
                                                                                                                 KEY)
    engine_env.invalidate_receipt(root, KEY)  # nothing there: still fine


def test_a_receipt_written_for_another_engine_or_schema_is_no_receipt(root):
    built(root)
    engine_env.write_receipt(root, KEY, health={})
    path = engine_env.receipt_path(root, KEY)
    path.write_text(path.read_text(encoding="utf-8").replace('"engine": "omnivoice"', '"engine": "kokoro"'),
                    encoding="utf-8")
    assert engine_env.read_receipt(root, KEY) is None
    path.write_text("not json", encoding="utf-8")
    assert engine_env.read_receipt(root, KEY) is None


# --------------------------------------------------------------------------------------------------------------------- #
#  Ownership (v0.9.0 P02-C)
# --------------------------------------------------------------------------------------------------------------------- #
def _tree(folder: Path) -> list:
    return sorted((p.relative_to(folder).as_posix(), p.read_bytes() if p.is_file() else None) for p in folder.rglob("*"))


def test_a_new_environment_is_an_empty_folder_the_record_names(root):
    engine_env.new_environment(root, KEY)
    folder = engine_env.env_dir(root, KEY)
    assert folder.is_dir() and list(folder.iterdir()) == []
    assert engine_env.ownership_problem(root, KEY) == ""
    assert not list(folder.parent.glob("*.candidate-*"))
    assert engine_env.ownership_record_path(root, KEY).parent == root / "files" / "runtime-data" / KEY
    with pytest.raises(OSError):
        engine_env.new_environment(root, KEY)  # never over anything


def test_a_folder_that_is_not_recorded_is_never_removed(root):
    folder = make_uv_engine(engine_env.env_dir(root, KEY), root)
    before = _tree(folder)
    assert "was not made by this copy" in engine_env.ownership_problem(root, KEY)
    with pytest.raises(OSError):
        engine_env.remove_environment(root, KEY)
    assert _tree(folder) == before


def test_a_folder_put_where_the_recorded_one_was_is_not_this_copys(root):
    built(root)
    engine_env.env_dir(root, KEY).rename(root / "moved-away")
    folder = make_uv_engine(engine_env.env_dir(root, KEY), root)
    assert "was not made by this copy" in engine_env.ownership_problem(root, KEY)
    with pytest.raises(OSError):
        engine_env.remove_environment(root, KEY)
    assert folder.is_dir()


def test_a_removal_cut_short_stays_this_copys_to_finish_and_never_looks_installed(root, monkeypatch):
    folder = built(root)
    engine_env.write_receipt(root, KEY, health={})

    def in_use(path, *args, **kwargs):
        (Path(path) / "pyvenv.cfg").unlink()
        raise PermissionError(32, "The process cannot access the file because it is being used", str(path))

    monkeypatch.setattr(engine_env.shutil, "rmtree", in_use)
    with pytest.raises(OSError):
        engine_env.remove_environment(root, KEY)
    monkeypatch.undo()
    make_managed_python(root, monkeypatch)
    assert folder.is_dir() and engine_env.ownership_problem(root, KEY) == ""
    assert engine_env.read_receipt(root, KEY) is None
    engine_env.remove_environment(root, KEY)
    assert not os.path.lexists(folder)


@pytest.mark.parametrize("change", [
    {"schema": 2}, {"role": "base-environment"}, {"engine": "kokoro"}, {"name": ".venv-engines/kokoro"},
    {"root": "C:/somewhere/else"}, {"environment": [1, 2]}, {"environment": "x"}, {"extra": 1}, {"written_at": ""},
], ids=["schema", "role", "engine", "name", "root", "identity", "identity-shape", "extra-field", "no-date"])
def test_a_record_that_does_not_name_this_very_folder_vouches_for_nothing(root, change):
    built(root)
    path = engine_env.ownership_record_path(root, KEY)
    data, problem = env_ownership.read_record(path, 3)
    assert not problem and engine_env.ownership_problem(root, KEY) == ""
    path.write_text(__import__("json").dumps({**data, **change}), encoding="utf-8")
    assert engine_env.ownership_problem(root, KEY) != ""
    assert engine_env.identity_problem(root, KEY) != ""


@pytest.mark.parametrize("linked", ["files", "files/runtime-data", "files/runtime-data/omnivoice"])
def test_a_record_folder_that_is_a_link_makes_nothing_and_writes_nothing_through_it(root, tmp_path_factory, linked):
    from test_runtime_support import make_junction

    elsewhere = tmp_path_factory.mktemp("elsewhere")
    real = elsewhere / "real"
    target = root.joinpath(*linked.split("/"))
    if os.path.lexists(target):
        os.rename(target, real)  # what is there already (the stand-in managed Python) goes behind the link with it
    else:
        real.mkdir()
    (real / "sentinel.bin").write_bytes(b"somebody else's")
    target.parent.mkdir(parents=True, exist_ok=True)
    make_junction(target, real)
    before = _tree(elsewhere)
    with pytest.raises(OSError):
        engine_env.new_environment(root, KEY)
    assert _tree(elsewhere) == before and not os.path.lexists(engine_env.env_dir(root, KEY))


def test_the_commands_go_through_the_one_uv_wrapper_for_this_engine_only(root):
    venv = engine_env.venv_command(root, KEY, "win32")
    assert venv[:2] == [str(uv_runner.uv_exe(root, "win32")), "venv"]
    assert venv_layout.same_path(venv[2], engine_env.env_dir(root, KEY))
    sync = engine_env.sync_command(root, KEY, platform="win32")
    assert sync[:2] == [str(uv_runner.uv_exe(root, "win32")), "sync"] and "--no-cache" in sync
    assert sync[sync.index("--project") + 1] == str(engine_env.project_dir(root, KEY))
    offline = engine_env.sync_command(root, KEY, offline=True, no_cache=False, reinstall=["torch"], platform="win32")
    assert "--offline" in offline and "--no-cache" not in offline and "torch" in offline
    # v0.9.0 P02-B retired ``offline_miss`` (uv's "not in the cache" answers read as the gate to a download).
    assert not hasattr(engine_env, "offline_miss") and not hasattr(uv_runner, "OFFLINE_MISSING_MARKERS")
