"""v0.8.2 Phase 6 -- what earlier versions left behind is removed only with consent, and only what is truly superseded.

Every case is a disposable stand-in copy of the app in ``tmp_path`` (synthetic: empty files and folders named as a
v0.8.1 copy names them, ``pyvenv.cfg`` files written by hand); nothing here touches a real environment, interpreter,
store or model.
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pytest

from shared import app_python, engine_lease, legacy_cleanup as lc, uv_runner


def _write(path: Path, data: bytes = b"x" * 1000) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _venv(env: Path, home: Path) -> Path:
    _write(env / "pyvenv.cfg", f"home = {home}\ninclude-system-site-packages = false\n".encode())
    return env


@pytest.fixture
def copy_root(tmp_path):
    """A v0.8.1-shaped copy that has been updated: its base already on the managed interpreter."""
    root = tmp_path / "ACT copy é"
    data = root / "files" / "runtime-data"
    managed_home, legacy_home = app_python.own_homes(root)
    _write(app_python.legacy(root))  # the earlier interpreter
    _venv(root / ".venv", managed_home)
    _write(data / "python-packages" / "pkg-1.0-py3-none-any.whl")
    _write(data / "pip-cache" / "http" / "a")
    _write(data / "qwen3" / "cache" / "wheels" / "verified.json")
    _write(data / "omnivoice" / "cache" / "wheels" / "requirements.txt")
    retired = data / "qwen3" / "set-aside" / "nested-qwen3-20261128T000000Z-abc123"
    _venv(retired / "qwen3", legacy_home)  # an earlier engine the app retired, built on the earlier interpreter
    _write(retired / "RETIRED-READ-ME.txt", b"retired")
    foreign = data / "omnivoice" / "set-aside" / "venv-engines-omnivoice-20261128T000000Z"
    _write(foreign / "someones-file.txt")  # not made by the app: never offered
    _write(data / "models" / "kokoro" / "weights.bin")  # models and voices: never candidates
    _write(root / "files" / "output" / "book.mp3")
    old = uv_runner.scratch_root(root) / "0123abcd"
    _write(old / "tmp" / "partial.whl")
    past = time.time() - 3 * 86400
    os.utime(old, (past, past))
    return root


def _by_id(items):
    return {item.id: item for item in items}


def test_the_survey_offers_only_superseded_app_owned_things_with_their_sizes(copy_root):
    items = _by_id(lc.survey(copy_root))
    offered = {i for i, item in items.items() if item.removable}
    assert offered == {
        "files/runtime-data/python-packages", "files/runtime-data/pip-cache", "files/runtime-data/qwen3/cache/wheels",
        "files/runtime-data/omnivoice/cache/wheels",
        "files/runtime-data/qwen3/set-aside/nested-qwen3-20261128T000000Z-abc123",
        f"{uv_runner.scratch_root(copy_root).relative_to(copy_root).as_posix()}/0123abcd",
        "files/runtime-data/python",
    }
    assert all(items[i].size > 0 for i in offered)
    foreign = items["files/runtime-data/omnivoice/set-aside/venv-engines-omnivoice-20261128T000000Z"]
    assert not foreign.removable and "did not make it" in foreign.reason
    assert not any("models" in i or "output" in i for i in items), "models, voices and outputs are never candidates"
    # The interpreter is offered only together with the retired engine that still names it.
    assert "offered with the earlier engines" in items["files/runtime-data/python"].reason
    text = lc.describe(items.values())
    assert "never removed" in text and "Kept:" in text and "did not make it" in text


def test_the_interpreter_is_never_offered_while_a_working_environment_runs_on_it(copy_root):
    """Active, nested, sibling and recoverable environments alike: the base a repair set aside (``.venv.replaced``)
    and the engines it still holds are restored by the next repair, so they are working environments too."""
    _, legacy_home = app_python.own_homes(copy_root)
    for env in (copy_root / ".venv" / "engines" / "qwen3", copy_root / ".venv-qwen3", copy_root / ".venv-engines" / "kokoro",
                copy_root / ".venv.replaced" / "engines" / "qwen3", copy_root / ".venv"):
        _venv(env, legacy_home)
        item = _by_id(lc.survey(copy_root))["files/runtime-data/python"]
        assert not item.removable and env.relative_to(copy_root).as_posix() in item.reason, env
        outcome = lc.remove(copy_root, ["files/runtime-data/python"], lease=_FreeLease())
        assert outcome.removed == () and app_python.legacy(copy_root).is_file(), env


def _refuse_listing(monkeypatch, folder: Path) -> None:
    """The operating system refuses to list *folder* (its permissions, a failing disk): what it holds is unknown."""
    real_scandir, real_listdir = os.scandir, os.listdir

    def refused(path) -> bool:
        return isinstance(path, (str, os.PathLike)) and os.path.abspath(os.fspath(path)) == os.path.abspath(folder)

    def scandir(path="."):
        if refused(path):
            raise PermissionError(13, "Permission denied", os.fspath(path))
        return real_scandir(path)

    def listdir(path="."):
        if refused(path):
            raise PermissionError(13, "Permission denied", os.fspath(path))
        return real_listdir(path)

    monkeypatch.setattr(os, "scandir", scandir)
    monkeypatch.setattr(os, "listdir", listdir)


def test_an_environment_inventory_that_cannot_be_read_keeps_the_interpreter_and_says_why(copy_root, monkeypatch):
    """Planning review finding A: an unread folder is not proof that nothing in it runs on the earlier interpreter."""
    managed_home, _ = app_python.own_homes(copy_root)
    _venv(copy_root / ".venv-engines" / "kokoro", managed_home)  # even what it holds now would not block
    _refuse_listing(monkeypatch, copy_root / ".venv-engines")
    items = _by_id(lc.survey(copy_root))
    interpreter = items["files/runtime-data/python"]
    assert not interpreter.removable
    assert ".venv-engines" in interpreter.reason and "could not be read" in interpreter.reason
    # Everything unrelated stays offered.
    assert items["files/runtime-data/python-packages"].removable
    retired = "files/runtime-data/qwen3/set-aside/nested-qwen3-20261128T000000Z-abc123"
    assert items[retired].removable

    outcome = lc.remove(copy_root, ["files/runtime-data/python-packages", retired, "files/runtime-data/python"],
                        lease=_FreeLease())
    assert set(outcome.removed) == {"files/runtime-data/python-packages", retired}
    assert app_python.legacy(copy_root).is_file()
    assert "could not be read" in dict(outcome.skipped)["files/runtime-data/python"]


@pytest.mark.parametrize("shape", ["cannot be read", "names no home"])
def test_an_environment_whose_pyvenv_cfg_cannot_be_read_keeps_the_interpreter(copy_root, shape):
    cfg = copy_root / ".venv-qwen3" / "pyvenv.cfg"
    if shape == "cannot be read":
        cfg.mkdir(parents=True)  # there, but not readable as a file (a real refusal on every platform)
    else:
        _write(cfg, b"version = 3.12.15\n")  # it may still run on whatever its own interpreter link reaches
    item = _by_id(lc.survey(copy_root))["files/runtime-data/python"]
    assert not item.removable and ".venv-qwen3" in item.reason and "could not be read" in item.reason
    outcome = lc.remove(copy_root, ["files/runtime-data/python"], lease=_FreeLease())
    assert outcome.removed == () and app_python.legacy(copy_root).is_file()


def test_eligibility_is_decided_again_under_the_lease_before_anything_is_deleted(copy_root, monkeypatch):
    """Offered when surveyed, then an inventory folder becomes unreadable before the removal: nothing is guessed."""
    retired = "files/runtime-data/qwen3/set-aside/nested-qwen3-20261128T000000Z-abc123"
    assert _by_id(lc.survey(copy_root))["files/runtime-data/python"].removable

    class _LeaseThenRefusal(_FreeLease):
        def take(self):
            (copy_root / ".venv-engines").mkdir()
            _refuse_listing(monkeypatch, copy_root / ".venv-engines")

    outcome = lc.remove(copy_root, [retired, "files/runtime-data/python"], lease=_LeaseThenRefusal())
    assert outcome.removed == (retired,) and app_python.legacy(copy_root).is_file()
    assert "could not be read" in dict(outcome.skipped)["files/runtime-data/python"]


def test_a_recent_unowned_scratch_folder_is_not_offered(copy_root):
    fresh = uv_runner.scratch_root(copy_root) / "fedcba98"
    _write(fresh / "tmp" / "x")
    item = _by_id(lc.survey(copy_root))[fresh.relative_to(copy_root).as_posix()]
    assert not item.removable and "recent" in item.reason
    owned = uv_runner.scratch_root(copy_root) / "11112222"
    _write(owned / uv_runner.OWNER_NAME, b"{}")
    assert owned.relative_to(copy_root).as_posix() not in _by_id(lc.survey(copy_root)), "owned: the app's own business"


def _folder_link(target: Path, link: Path) -> None:
    """A link to a folder elsewhere: a junction on Windows (no privilege needed), a symlink anywhere else."""
    link.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link, target_is_directory=True)


def test_nothing_reached_through_or_holding_a_link_to_a_folder_is_offered_or_followed(copy_root, tmp_path):
    outside = tmp_path / "outside"
    _write(outside / "keep.txt")
    _folder_link(outside, copy_root / "files" / "runtime-data" / "pip-cache" / "link")  # held inside a candidate
    elsewhere = tmp_path / "elsewhere-store"
    _write(elsewhere / "pkg-2.0-py3-none-any.whl")
    store = copy_root / "files" / "runtime-data" / "python-packages"
    for child in store.iterdir():
        child.unlink()
    store.rmdir()
    _folder_link(elsewhere, store)  # the candidate itself is a link to another place
    items = _by_id(lc.survey(copy_root))
    for relative in ("files/runtime-data/pip-cache", "files/runtime-data/python-packages"):
        assert not items[relative].removable and "link" in items[relative].reason, relative
    outcome = lc.remove(copy_root, ["files/runtime-data/pip-cache", "files/runtime-data/python-packages"],
                        lease=_FreeLease())
    assert outcome.removed == ()
    assert (outside / "keep.txt").is_file() and (elsewhere / "pkg-2.0-py3-none-any.whl").is_file()


def _file_link(link: Path, target) -> bool:
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(target, link)
    except OSError:  # Windows without the symbolic-link privilege
        return False
    return True


def test_a_python_layouts_own_file_links_are_removed_as_names_and_what_they_point_at_is_kept(copy_root, tmp_path):
    """On a Mac the earlier interpreter holds ``bin/python3 -> python3.12`` (and nine more like it) and every
    environment holds ``bin/python -> <its interpreter>``. Off Windows such a link is removed as a name, never followed;
    on Windows (whose Python layouts hold no links) every link inside a candidate still keeps it."""
    elsewhere = _write(tmp_path / "another-python" / "python3.12", b"another interpreter")
    mode = elsewhere.stat().st_mode
    legacy = app_python.legacy_home(copy_root)
    retired = "files/runtime-data/qwen3/set-aside/nested-qwen3-20261128T000000Z-abc123"
    made = (_file_link(legacy / "bin" / "python3", "python3.12")
            and _file_link(copy_root / retired / "qwen3" / "bin" / "python", elsewhere))
    if not made:
        _folder_link(tmp_path / "another-python", legacy / "lib" / "linked")
    items = _by_id(lc.survey(copy_root))
    if sys.platform == "win32":
        assert not items["files/runtime-data/python"].removable and "link" in items["files/runtime-data/python"].reason
        return
    assert items["files/runtime-data/python"].removable and items[retired].removable
    outcome = lc.remove(copy_root, [retired, "files/runtime-data/python"], lease=_FreeLease())
    assert set(outcome.removed) == {retired, "files/runtime-data/python"}, outcome.skipped
    assert not os.path.lexists(legacy) and not os.path.lexists(copy_root / retired)
    assert elsewhere.read_bytes() == b"another interpreter" and elsewhere.stat().st_mode == mode


def test_a_failed_removal_never_changes_what_a_link_points_at(tmp_path):
    """The removal's retry for a read-only file must not reach through a link (``os.chmod`` follows one)."""
    elsewhere = _write(tmp_path / "elsewhere" / "python3.12", b"another interpreter")
    mode = elsewhere.stat().st_mode
    link = tmp_path / "candidate" / "python"
    if not _file_link(link, elsewhere):
        _folder_link(elsewhere.parent, link)
    with pytest.raises(OSError):
        lc._retry_writable(os.unlink, str(link), PermissionError(13, "Permission denied"))
    assert elsewhere.stat().st_mode == mode and elsewhere.read_bytes() == b"another interpreter"


class _FreeLease:
    def take(self):
        pass

    def release(self):
        pass


def test_removal_takes_only_what_was_accepted_and_keeps_everything_else(copy_root):
    accepted = ["files/runtime-data/python-packages", "files/runtime-data/qwen3/set-aside/nested-qwen3-20261128T000000Z-abc123",
                "files/runtime-data/python"]
    outcome = lc.remove(copy_root, accepted, lease=_FreeLease())
    assert set(outcome.removed) == set(accepted) and outcome.freed > 0 and not outcome.refused
    for relative in accepted:
        assert not (copy_root / relative).exists(), relative
    for kept in ("files/runtime-data/pip-cache", "files/runtime-data/models/kokoro/weights.bin", "files/output/book.mp3",
                 "files/runtime-data/omnivoice/set-aside/venv-engines-omnivoice-20261128T000000Z/someones-file.txt"):
        assert (copy_root / kept).exists(), kept
    assert "freed" in lc.summary(outcome)


def test_the_interpreter_is_kept_when_its_retired_engine_is_not_removed_with_it(copy_root):
    outcome = lc.remove(copy_root, ["files/runtime-data/python"], lease=_FreeLease())
    assert outcome.removed == () and app_python.legacy(copy_root).is_file()
    assert "still used by files/runtime-data/qwen3/set-aside/nested-qwen3" in dict(outcome.skipped)["files/runtime-data/python"]


def test_something_that_is_not_offered_is_never_removed_even_when_asked(copy_root):
    foreign = "files/runtime-data/omnivoice/set-aside/venv-engines-omnivoice-20261128T000000Z"
    outcome = lc.remove(copy_root, [foreign, "files/runtime-data/models", "../elsewhere"], lease=_FreeLease())
    assert outcome.removed == () and (copy_root / foreign / "someones-file.txt").is_file()
    assert (copy_root / "files" / "runtime-data" / "models" / "kokoro" / "weights.bin").is_file()


def test_an_install_repair_or_running_engine_refuses_the_removal_and_nothing_is_removed(copy_root):
    holder = engine_lease.EnvironmentLease(copy_root)
    holder.take()  # stands for an install, a repair or a Qwen3/OmniVoice worker of this copy
    try:
        outcome = lc.remove(copy_root, ["files/runtime-data/python-packages"])
    finally:
        holder.release()
    assert outcome.refused and outcome.removed == ()
    assert (copy_root / "files" / "runtime-data" / "python-packages").is_dir()
    assert lc.remove(copy_root, ["files/runtime-data/python-packages"]).removed == ("files/runtime-data/python-packages",)
