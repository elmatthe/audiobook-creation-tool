"""Interpreter selection: the app's own Python, and nothing else (PRE-PLAN-6 Phase 1; v0.8.2 Phases 4 and 6).

**History.** PRE-PLAN-6 Phase 1 fixed ``find_suitable_python`` shattering a spaced path such as
``C:\\Program Files\\Python312\\python.exe`` into two argv elements while it walked the py launcher, python.org's folders
and PATH. v0.8.2 Phase 4 (owner decision D-6) retired that discovery: the environment is built by uv on the app's own
managed CPython 3.12.15 only, which stage 0 installs into the copy. v0.8.2 Phase 6 removed the candidate walk that was
left around that one interpreter. What these tests keep is the behaviour: an argv sequence (a spaced folder is one
token), only the app's own Python is ever started, a missing or non-running one is reported truthfully, the version
contract, and the GUI-less fallback.

**The version contract.** The project's full-feature range is ``>=3.11,<3.13``; an interpreter outside it is never
reported as the preferred fully-compatible result. Note this is *not* the same predicate as ``_is_kokoro_compatible``,
whose floor is Kokoro's own ``>=3.10``.

Nothing here installs, uninstalls or modifies a real interpreter. Every interpreter is a file in ``tmp_path`` plus a
stubbed version probe.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from act.runtime.bootstrap import common, processes, base_env  # noqa: E402
import shutil
from act.runtime.env import uv as uv_runner
import source_probe  # noqa: E402


class _Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def line(self, text: str) -> None:
        self.lines.append(text)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@pytest.fixture
def probe(monkeypatch):
    """A fake interpreter world: what version each argv reports, whether Tk works. ``seen`` holds every argv probed.

    The running interpreter is taken without a probe when it is the app's own, so these tests make ``sys.executable``
    falsy to exercise the probe; monkeypatch restores it."""
    versions: dict[tuple[str, ...], tuple[int, int] | None] = {}
    seen: list[list[str]] = []
    tk = {"ok": True}

    def fake_version(argv):
        seen.append(list(argv))
        return versions.get(tuple(argv))

    monkeypatch.setattr(sys, "executable", "")
    monkeypatch.setattr(base_env, "_interp_version_argv", fake_version)
    monkeypatch.setattr(base_env, "_tcl_tk_ok", lambda argv: tk["ok"])
    monkeypatch.setattr(shutil, "which", lambda name: f"/path/{name}")

    from types import SimpleNamespace
    return SimpleNamespace(versions=versions, seen=seen, tk=tk)


def _install(directory: Path, name: str = "python.exe") -> Path:
    """Create a file that stands in for an installed interpreter."""
    directory.mkdir(parents=True, exist_ok=True)
    exe = directory / name
    exe.write_bytes(b"")
    return exe


def _own(monkeypatch, tmp_path, folder="ACT") -> Path:
    own = _install(tmp_path / folder / "env" / "python" / "cpython-3.12.15-windows-x86_64-none")  # v0.9.0 P03-B
    monkeypatch.setattr(common, "APP_PYTHON", own)
    return own


# --------------------------------------------------------------------------- #
# The app's own Python and nothing else
# --------------------------------------------------------------------------- #
def test_the_apps_own_python_is_the_managed_one():
    assert common.APP_PYTHON == uv_runner.managed_python(common.REPO_ROOT)


def test_the_apps_own_managed_python_is_found_even_in_a_spaced_folder(probe, monkeypatch, tmp_path):
    """One argv token, however many spaces its folder holds (the PRE-PLAN-6 M1 defect)."""
    own = _own(monkeypatch, tmp_path, "My Apps/ACT C1")
    probe.versions[(str(own),)] = (3, 12)

    assert base_env.find_suitable_python(_Log()) == [str(own)]
    assert probe.seen == [[str(own)]]


def test_no_python_on_the_computer_is_ever_probed(probe, monkeypatch, tmp_path):
    """A Program Files 3.12, a per-user 3.12, the py launcher and PATH's python are all present -- none is used."""
    progfiles, local = tmp_path / "Program Files", tmp_path / "John Smith" / "AppData" / "Local"
    machine = _install(progfiles / "Python312")
    user = _install(local / "Programs" / "Python" / "Python312")
    monkeypatch.setenv("ProgramFiles", str(progfiles))
    monkeypatch.setenv("LOCALAPPDATA", str(local))
    for argv in ((str(machine),), (str(user),), ("py", "-3.12"), ("python",), ("python3",)):
        probe.versions[argv] = (3, 12)
    monkeypatch.setattr(common, "APP_PYTHON", tmp_path / "ACT" / "no-managed-python" / "python.exe")
    log = _Log()

    assert base_env.find_suitable_python(log) is None
    assert probe.seen == [], "nothing was started: the app's own Python is absent, and nothing else is a candidate"
    assert "no suitable python" in log.text.lower()


def test_an_own_python_that_does_not_run_is_reported_truthfully(probe, monkeypatch, tmp_path):
    """The Store-redirector shape: the file is there, it starts, it reports no usable version."""
    own = _own(monkeypatch, tmp_path)
    probe.versions[(str(own),)] = None
    log = _Log()

    assert base_env.find_suitable_python(log) is None
    assert probe.seen == [[str(own)]] and "no suitable python" in log.text.lower()


def test_a_candidate_that_cannot_execute_yields_no_version_instead_of_raising(tmp_path, monkeypatch):
    """The real probe, not a stub: a non-executable file must not raise."""
    monkeypatch.setattr(sys, "executable", "")
    broken = _install(tmp_path / "broken")
    assert base_env._interp_version_argv([str(broken)]) is None


def test_a_running_interpreter_that_is_not_the_apps_own_is_not_chosen(monkeypatch, tmp_path):
    """A developer's ``python bootstrap.py`` on another 3.12 must not become the environment's base."""
    monkeypatch.setattr(common, "APP_PYTHON", tmp_path / "absent" / "python.exe")
    monkeypatch.setattr(base_env, "_tcl_tk_ok", lambda argv: True)
    monkeypatch.setattr(base_env, "_interp_version_argv", lambda argv: None)
    assert base_env.find_suitable_python(_Log()) is None
    monkeypatch.setattr(common, "APP_PYTHON", Path(sys.executable))
    assert base_env.find_suitable_python(_Log()) == [sys.executable], "the app's own one, running, is used"


def test_creating_the_environment_refuses_any_other_base(monkeypatch, tmp_path):
    monkeypatch.setattr(common, "VENV_DIR", tmp_path / ".venv")
    monkeypatch.setattr(uv_runner, "uv_problem", lambda root, platform=None: "")
    monkeypatch.setattr(processes, "_uv", lambda *a, **k: pytest.fail("uv must not run for a foreign base"))
    log = _Log()
    assert base_env.create_venv([r"C:\Program Files\Python312\python.exe"], log) is False
    assert "is not the app's own Python" in log.text


def test_the_retired_discovery_walk_is_gone():
    """v0.8.2 Phase 6: no candidate list, no PATH/launcher probe filter, no preferred-version table is left behind."""
    for name in ("_candidate_interpreters", "_candidate_is_worth_probing", "_is_path_like", "PREFERRED_PY"):
        assert not source_probe.bootstrap_defines(name), name


# --------------------------------------------------------------------------- #
# The version contract and the GUI-less fallback
# --------------------------------------------------------------------------- #
def test_an_own_python_outside_the_range_is_a_degraded_fallback_never_the_preferred_result(probe, monkeypatch, tmp_path):
    own = _own(monkeypatch, tmp_path)
    probe.versions[(str(own),)] = (3, 13)
    log = _Log()

    assert base_env.find_suitable_python(log) == [str(own)]
    assert common.is_full_feature_python((3, 13)) is False
    assert "degraded" in log.text.lower()


def test_an_own_python_without_tk_is_still_returned_for_the_command_line(probe, monkeypatch, tmp_path):
    own = _own(monkeypatch, tmp_path)
    probe.versions[(str(own),)] = (3, 12)
    probe.tk["ok"] = False
    log = _Log()

    assert base_env.find_suitable_python(log, prefer_tk=True) == [str(own)]
    assert "gui may be unavailable" in log.text.lower()
    log = _Log()
    assert base_env.find_suitable_python(log, prefer_tk=False) == [str(own)]
    assert "gui may be unavailable" not in log.text.lower(), "the headless path does not ask for Tk"


def test_the_full_feature_range_is_311_to_312_inclusive():
    assert common.is_full_feature_python((3, 11)) is True
    assert common.is_full_feature_python((3, 12)) is True
    assert common.is_full_feature_python((3, 13)) is False
    assert common.is_full_feature_python((3, 14)) is False
    assert common.is_full_feature_python(None) is False


def test_the_project_floor_is_311_and_is_not_widened_to_310():
    """Kokoro's wheels start at 3.10; the *project* does not.

    These are two different questions and must not collapse into one predicate.
    """
    assert common.is_full_feature_python((3, 10)) is False
    assert common._is_kokoro_compatible((3, 10)) is True
