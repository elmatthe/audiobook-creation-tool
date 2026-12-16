"""v0.9.0 P02-C -- an engine's place (``.venv-engines/<engine>``): what this copy made is repaired, anything else is
preserved and refused.

The policy (owner-authorized): a folder at an engine's place that this copy cannot show it made is never run, synced,
moved aside, deleted or adopted. Not its name, an empty folder, its ``pyvenv.cfg``, uv's line, a version, a copied
receipt or a working interpreter is evidence -- only this copy's record of the very folder it made. Each refusal is
proved on the folder itself: the same folder (its file id), the same bytes, no uv command, nothing set aside.

Every environment here is a stand-in under ``tmp_path``; uv and the proofs are recorded fakes; nothing is installed.
"""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest

from act.runtime.bootstrap import common, dialogs, optional_engines
from act.runtime.env import engine_env, kokoro_env, uv as uv_runner, venv_layout

SENTINEL = b"somebody else's data -- never changed by the app"
KEY = kokoro_env.KEY


def link_folder(link: Path, target: Path) -> None:
    """A folder link the host allows without privilege: a junction on Windows, a symbolic link elsewhere."""
    link.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def snapshot(folder: Path) -> tuple:
    """The folder's own file id and every byte under it."""
    if not folder.is_dir():
        return (os.lstat(folder).st_ino, folder.read_bytes())
    inside = tuple((p.relative_to(folder).as_posix(), p.read_bytes() if p.is_file() else None)
                   for p in sorted(folder.rglob("*")))
    return (os.lstat(folder).st_ino, inside)


class Copy:
    """A copy of the app with the Kokoro project, a stand-in managed Python, and uv and the proof faked."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.commands: list[str] = []
        project = kokoro_env.project_dir(root)
        project.mkdir(parents=True)
        for name in ("pyproject.toml", "uv.lock"):
            (project / name).write_bytes(b'version = 1\n')
        python = uv_runner.managed_python(root)
        python.parent.mkdir(parents=True)
        python.write_bytes(b"managed interpreter")
        (uv_runner.managed_python_home(root) / "BUILD").write_text(uv_runner.PYTHON_BUILD, encoding="ascii")
        self.folder = kokoro_env.env_dir(root)

    def write_environment(self, folder: Path, *, home: Path | None = None) -> None:
        """What ``uv venv`` leaves at *folder* (built on this copy's managed Python unless *home* says otherwise)."""
        python = uv_runner.venv_python(folder)
        python.parent.mkdir(parents=True, exist_ok=True)
        python.write_bytes(b"environment interpreter")
        (folder / "pyvenv.cfg").write_text(
            f"home = {home or uv_runner.managed_venv_home(self.root)}\nimplementation = CPython\n"
            f"uv = {uv_runner.UV_VERSION}\nversion_info = {uv_runner.PYTHON_VERSION}\n"
            "include-system-site-packages = false\n", encoding="utf-8")

    def run(self, command, offline):
        command = [str(part) for part in command]
        self.commands.append(command[1])
        if command[1] == "venv":
            self.write_environment(Path(command[2]))
        return 0, []

    def build(self, **kwargs):
        options = dict(prove=lambda python: (True, "ok", {}), downloads=True, log=lambda line: None)
        options.update(kwargs)
        return kokoro_env.build(self.root, self.run, **options)

    def installed(self) -> Path:
        """Kokoro installed by this copy's own build."""
        result = self.build()
        assert result.ok, result.message
        self.commands.clear()
        return self.folder

    def set_aside(self) -> Path:
        return self.root / "files" / "runtime-data" / KEY / "set-aside"


@pytest.fixture
def copy(tmp_path, monkeypatch):
    monkeypatch.setattr(kokoro_env, "uv_problem", lambda root: "")
    monkeypatch.setattr(uv_runner, "clear_stale_scratch", lambda root: None)
    return Copy(tmp_path / "copy")


# --------------------------------------------------------------------------- #
# Folders this copy did not make
# --------------------------------------------------------------------------- #
def _another_programs_uv_environment(copy):
    copy.write_environment(copy.folder, home=copy.root / "another-python")


def _a_hand_made_environment_on_this_copys_python(copy):
    copy.write_environment(copy.folder)


def _a_copy_of_its_own_environment_and_receipt(copy):
    """Byte for byte what this copy built and receipted -- but not the folder it made."""
    copy.installed()
    kept = copy.root / "kept-copy"
    shutil.copytree(copy.folder, kept)
    os.rename(copy.folder, copy.root / "the-original-moved-away")
    shutil.copytree(kept, copy.folder)


def _an_empty_folder(copy):
    copy.folder.mkdir(parents=True)


def _an_unknown_folder(copy):
    copy.folder.mkdir(parents=True)
    (copy.folder / "notes.txt").write_bytes(SENTINEL)


def _a_file(copy):
    copy.folder.parent.mkdir(parents=True)
    copy.folder.write_bytes(SENTINEL)


def _its_record_damaged(copy):
    copy.installed()
    (copy.root / "files" / "runtime-data" / KEY / "environment.json").write_text("{not json", encoding="utf-8")


UNPROVEN = {
    "another-programs-uv-environment": _another_programs_uv_environment,
    "hand-made-on-this-python": _a_hand_made_environment_on_this_copys_python,
    "copied-environment-and-receipt": _a_copy_of_its_own_environment_and_receipt,
    "empty-folder": _an_empty_folder,
    "unknown-folder": _an_unknown_folder,
    "a-file": _a_file,
    "damaged-record": _its_record_damaged,
}


@pytest.mark.parametrize("case", list(UNPROVEN))
def test_a_kokoro_build_refuses_what_this_copy_did_not_make_and_changes_nothing(copy, case):
    UNPROVEN[case](copy)
    copy.commands.clear()
    if copy.folder.is_dir():
        (copy.folder / "sentinel.bin").write_bytes(SENTINEL)
    before = snapshot(copy.folder)

    result = copy.build()

    assert not result.ok, "an unproven folder was accepted"
    assert copy.commands == [], "uv ran against a folder this copy did not make"
    assert os.path.lexists(copy.folder) and snapshot(copy.folder) == before
    assert not copy.set_aside().exists(), "unknown data is never moved aside"
    state = kokoro_env.assess(copy.root)
    assert state.state not in (kokoro_env.READY, kokoro_env.ABSENT, kokoro_env.NOT_READY), state
    assert ".venv-engines" in result.message and "delete" not in result.message.lower().replace("never deleted", "")


@pytest.mark.parametrize("case", list(UNPROVEN))
def test_the_launch_check_never_runs_or_changes_what_this_copy_did_not_make(copy, monkeypatch, case):
    UNPROVEN[case](copy)
    copy.commands.clear()
    before = snapshot(copy.folder)
    ran: list = []
    monkeypatch.setattr(common, "REPO_ROOT", copy.root)
    monkeypatch.setattr(optional_engines, "_kokoro_runner", lambda log: copy.run)
    monkeypatch.setattr(dialogs, "show_repair_dialog", lambda work, *a, **k: work())
    monkeypatch.setattr(optional_engines, "prove_kokoro_dependencies", lambda py: ran.append(py) or (True, "ok", {}))
    monkeypatch.setattr(optional_engines, "kokoro_is_healthy", lambda py: ran.append(py) or (True, "ok"))
    notices: list[str] = []

    optional_engines._check_kokoro_engine(notices)

    assert ran == [] and copy.commands == []
    assert snapshot(copy.folder) == before and not copy.set_aside().exists()
    assert len(notices) == 1 and "Kokoro" in notices[0] and ".venv-engines" in notices[0]


@pytest.mark.parametrize("place", ["environment", "environments-folder"])
def test_a_link_on_the_way_is_never_followed(copy, tmp_path, place):
    outside = tmp_path / "somebody-elses"
    link = copy.folder if place == "environment" else copy.folder.parent
    target = outside if place == "environment" else outside / KEY
    copy.write_environment(target)
    (target / "sentinel.bin").write_bytes(SENTINEL)
    link_folder(link, outside)
    before = snapshot(outside)

    result = copy.build()

    assert not result.ok and copy.commands == []
    assert venv_layout.is_link(link) and snapshot(outside) == before and not copy.set_aside().exists()


# --------------------------------------------------------------------------- #
# What this copy made is repaired
# --------------------------------------------------------------------------- #
def test_a_first_build_makes_the_environment_and_a_second_keeps_that_folder(copy):
    folder = copy.installed()
    made = os.lstat(folder).st_ino
    assert kokoro_env.assess(copy.root).state == kokoro_env.READY
    result = copy.build(reinstall=("misaki",))
    assert result.ok and copy.commands == ["sync"] and os.lstat(folder).st_ino == made


def _lose_pyvenv_cfg(folder: Path) -> None:
    (folder / "pyvenv.cfg").unlink()


def _lose_the_interpreter(folder: Path) -> None:
    uv_runner.venv_python(folder).unlink()


def _empty_it(folder: Path) -> None:
    for child in folder.iterdir():
        shutil.rmtree(child) if child.is_dir() else child.unlink()


@pytest.mark.parametrize("damage", [_lose_pyvenv_cfg, _lose_the_interpreter, _empty_it],
                         ids=["no-pyvenv-cfg", "no-interpreter", "emptied"])
def test_its_own_damaged_environment_is_made_again(copy, damage):
    folder = copy.installed()
    damage(folder)
    (folder / "left-over.bin").write_bytes(b"part of the damaged environment")
    assert kokoro_env.assess(copy.root).state == kokoro_env.NOT_READY

    result = copy.build()

    assert result.ok, result.message
    assert copy.commands == ["venv", "sync"] and not (folder / "left-over.bin").exists()
    assert kokoro_env.assess(copy.root).state == kokoro_env.READY and not copy.set_aside().exists()


def test_a_redirected_interpreter_folder_is_never_run_and_the_rebuild_leaves_its_target_alone(copy, tmp_path):
    folder = copy.installed()
    scripts = uv_runner.venv_python(folder).parent
    outside = tmp_path / "somebody-elses-scripts"
    os.rename(scripts, outside)
    (outside / "sentinel.bin").write_bytes(SENTINEL)
    link_folder(scripts, outside)
    before = snapshot(outside)
    assert kokoro_env.assess(copy.root).state == kokoro_env.NOT_READY

    result = copy.build()

    assert result.ok, result.message
    assert snapshot(outside) == before and not venv_layout.is_link(uv_runner.venv_python(folder).parent)


class _Stop(Exception):
    pass


@pytest.mark.parametrize("at", [1, 2], ids=["before-uv-venv", "before-the-sync"])
def test_an_interrupted_first_build_is_this_copys_own_and_is_finished(copy, at):
    calls = []

    def stop():
        calls.append(True)
        if len(calls) == at:
            raise _Stop()

    with pytest.raises(_Stop):
        copy.build(check_cancel=stop)

    result = copy.build()

    assert result.ok, result.message
    assert kokoro_env.assess(copy.root).state == kokoro_env.READY and not copy.set_aside().exists()


def test_a_build_interrupted_while_uv_makes_the_environment_is_finished(copy):
    def dies(command, offline):
        raise _Stop()

    with pytest.raises(_Stop):
        kokoro_env.build(copy.root, dies, prove=lambda python: (True, "ok", {}), downloads=True, log=lambda line: None)

    result = copy.build()

    assert result.ok, result.message


def test_repairing_one_engine_leaves_the_other_engines_folder_alone(copy):
    folder = copy.installed()
    other = folder.parent / "omnivoice"
    other.mkdir()
    (other / "sentinel.bin").write_bytes(SENTINEL)
    before = snapshot(other)
    _lose_pyvenv_cfg(folder)

    assert copy.build().ok
    assert snapshot(other) == before


def test_an_unknown_folder_that_is_moved_out_of_the_way_by_the_person_lets_kokoro_be_installed(copy, tmp_path):
    _an_unknown_folder(copy)
    assert not copy.build().ok
    os.rename(copy.folder, tmp_path / "kept-by-the-person")

    result = copy.build()

    assert result.ok, result.message
    assert (tmp_path / "kept-by-the-person" / "notes.txt").read_bytes() == SENTINEL


# --------------------------------------------------------------------------- #
# OmniVoice: the same policy through its own planner and installer
# --------------------------------------------------------------------------- #
from act.runtime.setup import protocol as proto  # noqa: E402
from act.features.tts.engines.omnivoice import runtime as ov  # noqa: E402
from act.features.tts.engines.omnivoice import setup as ovs  # noqa: E402
from act.runtime.setup import planner as osu  # noqa: E402
from test_omnivoice_setup import ENGINE, OV, PINS, make_env, omni  # noqa: E402,F401
from test_optional_tts_setup import component, sandbox, tiny_assets, tripwire, unit, world  # noqa: E402,F401


def _unrecorded_pinned_environment(omni):
    make_env(ov.engine_venv_dir(), pins=PINS)


def _unrecorded_broken_environment(omni):
    make_env(ov.engine_venv_dir(), pins=PINS[:1])


def _empty_engine_folder(omni):
    ov.engine_venv_dir().mkdir(parents=True)


def _unknown_engine_folder(omni):
    ov.engine_venv_dir().mkdir(parents=True)
    (ov.engine_venv_dir() / "notes.txt").write_bytes(SENTINEL)


def _a_receipted_engine_replaced_by_a_copy(omni):
    """The app's own install and receipts, then the folder replaced by a byte-identical copy of it."""
    code, result = omni.install()
    assert result["state"] == proto.SUCCEEDED, result
    folder = ov.engine_venv_dir()
    kept = omni.root / "kept-copy"
    shutil.copytree(folder, kept)
    os.rename(folder, omni.root / "the-original-moved-away")
    shutil.copytree(kept, folder)


def _an_unfinished_install_whose_folder_was_replaced(omni):
    """The app's receipt says it was making the engine; what stands there now is somebody else's."""
    omni.runner.fail_sync = True
    code, result = omni.install()
    assert result["state"] == proto.FAILED and ov.read_receipt()["stage"] == ov.STAGE_CREATED, result
    omni.runner.fail_sync = False
    os.rename(ov.engine_venv_dir(), omni.root / "the-original-moved-away")
    _unknown_engine_folder(omni)


UNPROVEN_OMNIVOICE = {
    "pinned-set": _unrecorded_pinned_environment,
    "broken": _unrecorded_broken_environment,
    "empty-folder": _empty_engine_folder,
    "unknown-folder": _unknown_engine_folder,
    "copy-with-receipts": _a_receipted_engine_replaced_by_a_copy,
    "replaced-unfinished-install": _an_unfinished_install_whose_folder_was_replaced,
}


@pytest.mark.parametrize("case", list(UNPROVEN_OMNIVOICE))
def test_omnivoice_never_adopts_moves_or_deletes_what_this_copy_did_not_make(omni, case):
    omni.model()
    UNPROVEN_OMNIVOICE[case](omni)
    folder = ov.engine_venv_dir()
    (folder / "sentinel.bin").write_bytes(SENTINEL)
    before = snapshot(folder)
    commands = len(omni.runner.commands)

    assert ov.assess_engine().state == ov.ENGINE_UNVERIFIED, ov.assess_engine()
    assert ".venv-engines" in ov.assess_engine().reason
    assert ov.environment_status()[0] is False and ov.install_would_help() is False
    data = omni.plan()
    assert component(data, OV)["readiness"] == proto.UNVERIFIED and data["acquire_units"] == []
    with pytest.raises(ovs.OmniVoiceSetupError):
        ovs.build_engine(runner=omni.runner, progress=lambda p: None, cancel_check=lambda: False)
    with pytest.raises(proto.ProtocolError, match="unverified"):  # there is nothing a person could consent to
        osu.consent_for(data)

    assert snapshot(folder) == before
    assert len(omni.runner.commands) == commands, "nothing was run for or in a folder this copy did not make"
    assert not (ov.runtime_dir() / "set-aside").exists()


def test_omnivoice_repairs_its_own_damaged_engine_in_place_of_itself(omni):
    omni.model()
    code, result = omni.install()
    assert result["state"] == proto.SUCCEEDED, result
    folder = ov.engine_venv_dir()
    (folder / "pyvenv.cfg").unlink()
    (folder / "left-over.bin").write_bytes(b"part of the damaged engine")
    kokoro = folder.parent / "kokoro"
    kokoro.mkdir(exist_ok=True)
    (kokoro / "sentinel.bin").write_bytes(SENTINEL)
    before = snapshot(kokoro)
    data = omni.plan()
    assert component(data, OV)["consent_scope"] == proto.SCOPE_REPAIR and unit(data, ENGINE)["state"] == proto.DAMAGED

    code, result = omni.install(plan=data)

    assert result["state"] == proto.SUCCEEDED, result
    assert ov.assess_engine().state == ov.ENGINE_READY and not (folder / "left-over.bin").exists()
    assert snapshot(kokoro) == before and not (ov.runtime_dir() / "set-aside").exists()
