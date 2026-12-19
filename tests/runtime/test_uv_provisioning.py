"""v0.8.2 Phase 4 — the base environment's uv provisioning: pins, containment, targets, commands, the interpreter
resolver and the sync / proof / repair sequence in ``shared/bootstrap.py``.

uv is the base environment's only installer. Everything here is a fake under ``tmp_path`` or a recorded command: no uv
runs, nothing is downloaded, the real ``.venv`` and runtime data are never touched (the conftest refuses a real uv).
The one exception is section H (v0.9.0 P07-B): the developer profile's pinned Ruff is started as a program, read-only
and without its cache, over the tracked tree and over files under ``tmp_path``; it is skipped where Ruff is not installed.
"""

from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest

import gate_locator
import source_probe
from ownership_support import make_interpreter, record_environment
from act.runtime.env import python as app_python, uv as uv_runner
from act.runtime.bootstrap import common, ownership, processes, dialogs, base_env, repair, first_run, cli
from act.runtime.env import integrity as venv_integrity

REPO_ROOT = Path(__file__).resolve().parents[2]
SOURCE_ROOT = REPO_ROOT / "src"
#: Stage 0 and ACT's download metadata (P04-B/C: moved from scripts/shared).
STAGE0 = SOURCE_ROOT / "act" / "runtime" / "stage0"
PLATFORMS = ("win32", "darwin")


# --------------------------------------------------------------------------- #
# A. One set of pins
# --------------------------------------------------------------------------- #
def test_the_download_metadata_names_exactly_the_pinned_archives():
    downloads = json.loads((STAGE0 / "python-downloads.json").read_text(encoding="utf-8"))
    assert set(downloads) == {uv_runner.WINDOWS.python_key, uv_runner.MACOS.python_key}
    for pins in (uv_runner.WINDOWS, uv_runner.MACOS):
        entry = downloads[pins.python_key]
        assert entry["url"] == pins.python_url and entry["sha256"] == pins.python_sha256
        assert entry["build"] == uv_runner.PYTHON_BUILD
        assert (entry["major"], entry["minor"], entry["patch"]) == (3, 12, 15)
        assert entry["url"].startswith("https://github.com/astral-sh/python-build-standalone/releases/download/")


def test_the_macos_stage_zero_carries_the_same_pins():
    text = (STAGE0 / "bootstrap_host_macos.sh").read_text(encoding="utf-8")
    pins = uv_runner.MACOS
    for line in (f'UV_VERSION="{uv_runner.UV_VERSION}"', f'UV_ARCHIVE_NAME="{pins.uv_archive}"',
                 f"UV_SIZE={pins.uv_size}", f'UV_SHA256="{pins.uv_sha256}"', f'UV_EXE_SHA256="{pins.uv_exe_sha256}"',
                 f'PY_VERSION="{uv_runner.PYTHON_VERSION}"', f'BUILD_TAG="{uv_runner.PYTHON_BUILD}"',
                 f'PY_KEY="{pins.python_key}"', f'PY_MINOR_KEY="{pins.python_minor_key}"',
                 f"ARCHIVE_SIZE={pins.python_size}", f'ARCHIVE_SHA256="{pins.python_sha256}"',
                 f'PY_SYS_VERSION="{pins.python_sys_version}"'):
        assert f"\n{line}\n" in text, line


def test_the_base_project_requires_the_pinned_uv_and_python_and_is_this_version():
    from act.core import version

    project = tomllib.loads((REPO_ROOT / "env" / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["project"]["version"] == version.VERSION
    assert project["project"]["requires-python"] == "==3.12.*", "the exact 3.12.15 is every command's --python"
    tool = project["tool"]["uv"]
    assert tool["required-version"] == f"=={uv_runner.UV_VERSION}"
    assert tool["package"] is False and tool["default-groups"] == []
    assert tool["python-preference"] == "only-managed" and tool["python-downloads"] == "manual"
    assert "workspace" not in tool, "no uv workspaces"
    lock = tomllib.loads((REPO_ROOT / "env" / "uv.lock").read_text(encoding="utf-8"))
    assert lock["requires-python"] == "==3.12.*"


def test_the_gate_reads_its_one_pytest_pin_from_the_base_projects_dev_group():
    """The dev group holds exactly the two developer tools, each pinned once: pytest (read by the gate) and, since v0.9.0 P07-B,
    Ruff (section H). Neither is named anywhere else, not even as a constraint."""
    verify = gate_locator.load_gate("act_verify_uv_pin")
    text = (REPO_ROOT / "env" / "pyproject.toml").read_text(encoding="utf-8")
    project = tomllib.loads(text)
    assert project["dependency-groups"]["dev"] == [f"pytest=={verify._pinned_pytest()}", f"ruff=={_ruff_pin()}"]
    assert text.count('"pytest==') == 1, "one pytest pin, nowhere else (not even as a constraint)"
    assert text.count('"ruff==') == 1, "one Ruff pin, nowhere else (not even as a constraint)"


# --------------------------------------------------------------------------- #
# B. Everything uv writes stays inside the copy
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("platform", PLATFORMS)
def test_every_uv_path_is_inside_the_copy(tmp_path, platform):
    root = tmp_path / "ACT C1"
    tools = root / "env"  # v0.9.0 P03-B (files/runtime-data/uv and uvc before)
    assert uv_runner.uv_exe(root, platform).parent == tools / "uv"
    assert uv_runner.managed_python_home(root, platform) == tools / "python" / uv_runner.pins(platform).python_key
    assert uv_runner.cache_dir(root) == tools / "cache" / "uv", "short on purpose: the path budget"
    assert uv_runner.mirror_archive(root, platform).parent == tools / "cache" / "mirror" / uv_runner.PYTHON_BUILD
    # uv's cache prune removes whatever it does not know in its own folder: the mirror is beside it, never inside.
    assert not uv_runner.mirror_dir(root).is_relative_to(uv_runner.cache_dir(root))
    assert uv_runner.mirror_dir(root).parent == uv_runner.cache_dir(root).parent
    assert uv_runner.base_env(root) == tools / ".venv"  # v0.9.0 P03-C (.venv and .venv-engines at the top before)
    assert uv_runner.engine_env(root, "omnivoice") == tools / ".venv-engines" / "omnivoice"
    with pytest.raises(ValueError):
        uv_runner.engine_env(root, "../escape")


def test_the_environment_drops_every_inherited_steering_and_confines_uv(tmp_path):
    root = tmp_path / "ACT C1"
    inherited = {"PATH": "x", "UV_INDEX_URL": "https://egress.invalid", "uv_cache_dir": "C:/elsewhere",
                 "PIP_INDEX_URL": "x", "PYTHONPATH": "x", "PYTHONHOME": "x", "VIRTUAL_ENV": "x", "CONDA_PREFIX": "x",
                 "XDG_CONFIG_HOME": "x", "SSL_CERT_FILE": "x", "__PYVENV_LAUNCHER__": "x", "KEEP_ME": "1"}
    with uv_runner.Operation(root) as operation:
        env = uv_runner.environment(root, operation, offline=True, env_dir=root / ".venv", base=inherited)
        assert env["KEEP_ME"] == "1" and env["PATH"] == "x"
        for dropped in ("UV_INDEX_URL", "uv_cache_dir", "PIP_INDEX_URL", "PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV",
                        "CONDA_PREFIX", "XDG_CONFIG_HOME", "SSL_CERT_FILE", "__PYVENV_LAUNCHER__"):
            assert dropped not in env, dropped
        assert env["UV_NO_CONFIG"] == "1" and env["UV_NO_ENV_FILE"] == "1" and env["UV_OFFLINE"] == "1"
        assert env["UV_PYTHON_PREFERENCE"] == "only-managed" and env["UV_PYTHON_DOWNLOADS"] == "manual"
        assert env["UV_PYTHON_INSTALL_BIN"] == "0" and env["UV_PYTHON_INSTALL_REGISTRY"] == "0"
        assert env["UV_PYTHON_NO_REGISTRY"] == "1"
        assert env["UV_PYTHON_DOWNLOADS_JSON_URL"] == str(STAGE0 / "python-downloads.json")
        assert env["UV_PROJECT_ENVIRONMENT"] == str(root / ".venv")
        assert env["UV_LINK_MODE"] in ("copy", "clone")
        for key in ("UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "UV_PYTHON_CACHE_DIR", "UV_PYTHON_BIN_DIR", "UV_TOOL_DIR",
                    "UV_TOOL_BIN_DIR", "UV_CREDENTIALS_DIR", "TEMP", "TMP", "TMPDIR"):
            assert Path(env[key]).is_relative_to(root), key
        assert Path(env["UV_PYTHON_CACHE_DIR"]).is_relative_to(operation.path), "a refused archive never sticks"
        assert Path(env["TEMP"]).is_relative_to(operation.path)
    assert "UV_OFFLINE" not in uv_runner.environment(root, operation, base={})


def test_an_operations_scratch_is_its_own_and_is_removed_alone(tmp_path):
    root = tmp_path / "ACT"
    sibling = uv_runner.scratch_root(root) / "someone-else"
    sibling.mkdir(parents=True)
    with uv_runner.Operation(root) as operation:
        assert operation.tmp.is_dir() and operation.python_cache.is_dir()
        assert operation.path.parent == uv_runner.scratch_root(root)
        (operation.tmp / "partial.whl").write_bytes(b"x")
    assert not operation.path.exists() and sibling.is_dir()


@pytest.mark.skipif(sys.platform != "win32", reason="a process's creation time is read on Windows only (work_area)")
def test_only_the_scratch_of_a_provably_gone_operation_is_cleared(tmp_path):
    """v0.8.2 Phase 5A: an operation records its owner; a killed one's folder (partial downloads of a ``--no-cache``
    engine install) is cleared later, never a live one's, one without an owner record, or anything not an operation's."""
    from act.core import work_area

    root = tmp_path / "ACT"
    with uv_runner.Operation(root) as live:
        owner = json.loads((live.path / uv_runner.OWNER_NAME).read_text(encoding="utf-8"))
        assert owner["pid"] == os.getpid() and owner["created"] > 0
        assert work_area.owner_state(owner) == work_area.ALIVE
        parent = uv_runner.scratch_root(root)
        gone = parent / "0123abcd"  # this pid, another creation time: the process that wrote it has ended
        (gone / "tmp").mkdir(parents=True)
        (gone / "tmp" / "torch.whl.partial").write_bytes(b"x" * 1024)
        (gone / uv_runner.OWNER_NAME).write_text(json.dumps({"pid": os.getpid(), "created": 1}), encoding="utf-8")
        unowned = parent / "4567cdef"  # an operation of Phase 4, before owners were recorded
        unowned.mkdir()
        foreign = parent / "not-an-operation"
        foreign.mkdir()
        (foreign / uv_runner.OWNER_NAME).write_text(json.dumps({"pid": os.getpid(), "created": 1}), encoding="utf-8")

        assert uv_runner.clear_stale_scratch(root) == ["0123abcd"]
        assert not gone.exists() and live.path.is_dir() and unowned.is_dir() and foreign.is_dir()
    assert not live.path.exists()
    assert uv_runner.clear_stale_scratch(tmp_path / "nothing-here") == []


# --------------------------------------------------------------------------- #
# C. Only this copy's own environments, only its own project
# --------------------------------------------------------------------------- #
@pytest.fixture
def project(tmp_path):
    root = tmp_path / "ACT C1"
    for folder in (root / "env", root / "env" / "projects" / "omnivoice"):
        folder.mkdir(parents=True)
        (folder / "pyproject.toml").write_text("[project]\n", encoding="utf-8")
        (folder / "uv.lock").write_text("version = 1\n", encoding="utf-8")
    return root


def test_a_sync_targets_only_the_base_or_an_engine_environment(project, tmp_path):
    uv_runner.check_target(project, project / "env" / ".venv")
    own = project / "env" / "projects" / "omnivoice"
    uv_runner.check_target(project, project / "env" / ".venv-engines" / "omnivoice", project=own)
    with pytest.raises(uv_runner.TargetRefused):  # never the base project into an engine's environment (P03-A)
        uv_runner.check_target(project, project / "env" / ".venv-engines" / "omnivoice")
    for wrong in (project / "env" / ".venv" / "engines" / "omnivoice", project / "venv", tmp_path / "elsewhere" / ".venv",
                  project / "env" / ".venv-engines" / "Bad Name", project / "env" / ".venv-engines",
                  # v0.9.0 P03-C: the places of earlier versions, at the top of the app's folder
                  project / ".venv", project / ".venv-engines" / "omnivoice"):
        with pytest.raises(uv_runner.TargetRefused):
            uv_runner.sync_command(project, wrong, profile="user", offline=True)
    (project / "env" / "uv.lock").unlink()
    with pytest.raises(uv_runner.TargetRefused):
        uv_runner.check_target(project, project / "env" / ".venv")


@pytest.mark.parametrize("platform, mode", [("win32", "copy"), ("darwin", "clone")])
def test_the_sync_is_locked_exact_and_profile_explicit(project, platform, mode):
    user = uv_runner.sync_command(project, project / "env" / ".venv", profile="user", offline=True,
                                  reinstall_packages=("kokoro",), platform=platform)
    assert user[1:4] == ["sync", "--project", str(project / "env")]
    for token in ("--locked", "--no-python-downloads", "--compile-bytecode", "--no-config", "--no-dev", "--offline"):
        assert token in user, token
    assert user[user.index("--python") + 1] == "3.12.15"
    assert user[user.index("--link-mode") + 1] == mode
    assert user[user.index("--reinstall-package") + 1] == "kokoro"
    dev = uv_runner.sync_command(project, project / "env" / ".venv", profile="dev", offline=False,
                                 refresh_packages=("numpy",), platform=platform)
    assert dev[dev.index("--group") + 1] == "dev" and "--no-dev" not in dev and "--offline" not in dev
    assert dev[dev.index("--refresh-package") + 1] == "numpy"
    for command in (user, dev):
        assert "hardlink" not in command and "--managed-python" not in command and "--frozen" not in command
    with pytest.raises(ValueError):
        uv_runner.sync_command(project, project / "env" / ".venv", profile="test", offline=True)


def test_the_interpreter_is_installed_from_acts_own_archive_and_never_registered(project):
    command = uv_runner.python_install_command(project, reinstall=True)
    assert command[1:4] == ["python", "install", "3.12.15"]
    assert command[command.index("--mirror") + 1] == uv_runner.mirror_dir(project).resolve().as_uri()
    assert command[command.index("--python-downloads-json-url") + 1] == str(STAGE0 / "python-downloads.json")
    assert {"--no-bin", "--no-registry", "--no-config", "--reinstall"} <= set(command)
    venv = uv_runner.venv_command(project, project / "env" / ".venv")
    assert venv[1:3] == ["venv", str(project / "env" / ".venv")] and "--no-python-downloads" in venv
    assert venv[venv.index("--python") + 1] == "3.12.15"


# --------------------------------------------------------------------------- #
# D. Whose interpreter is it?
# --------------------------------------------------------------------------- #
def _cfg(env: Path, home: Path | None, *, uv: bool) -> Path:
    env.mkdir(parents=True, exist_ok=True)
    lines = ([f"home = {home}"] if home else []) + ["include-system-site-packages = false", "version_info = 3.12.15"]
    if uv:
        lines.append("uv = 0.13.10")
    (env / "pyvenv.cfg").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return env


@pytest.mark.parametrize("platform", PLATFORMS)
def test_an_environment_on_the_exact_managed_folder_passes_and_nothing_else_does(tmp_path, platform):
    root = tmp_path / "ACT C1"
    env = root / ".venv"
    _cfg(env, uv_runner.managed_venv_home(root, platform), uv=True)
    assert uv_runner.built_by_uv(env) and uv_runner.home_problem(root, env, platform) == ""
    minor = uv_runner.python_install_dir(root) / uv_runner.pins(platform).python_minor_key
    _cfg(env, minor if platform == "win32" else minor / "bin", uv=True)
    assert "not on this copy's managed Python" in uv_runner.home_problem(root, env, platform), "never the link"
    _cfg(env, None, uv=True)
    assert uv_runner.home_problem(root, env, platform) == "it has no readable pyvenv.cfg home"
    _cfg(env, root / "files" / "runtime-data" / "python", uv=False)
    assert not uv_runner.built_by_uv(env)


def _historical_python(root: Path, platform: str) -> Path:
    """Where v0.7.0 to v0.8.1 placed the app's interpreter (``files/runtime-data/python``), retired in v0.9.0 P02-A."""
    home = root / "files" / "runtime-data" / "python"
    return home / "python.exe" if platform == "win32" else home / "bin" / "python3.12"


@pytest.mark.parametrize("platform", PLATFORMS)
def test_the_resolver_names_only_the_managed_interpreter(tmp_path, platform):
    """v0.9.0 P02-A: the one base interpreter is the managed one, whatever ``.venv`` names; the historical
    ``files/runtime-data/python`` is never this copy's own any more, and the resolver's legacy half is gone."""
    root = tmp_path / "ACT C1"
    assert app_python.is_own_base(root, app_python.managed(root, platform), platform)
    assert not app_python.is_own_base(root, _historical_python(root, platform), platform)
    assert not app_python.is_own_base(root, tmp_path / "python.exe", platform)
    for retired in ("LEGACY_PARTS", "legacy", "legacy_home", "own_homes", "app_env_base"):
        assert not hasattr(app_python, retired), retired


def test_every_remaining_base_interpreter_user_asks_the_one_resolver():
    """The engines are built by uv on the managed CPython (OmniVoice since 5B); what still needs the app's base
    interpreter (cleanup, the setup protocol) asks app_python. (v0.9.0 P01-C: Qwen3's sealed-package seam, the third
    user, left with that engine.)"""
    import inspect

    from act.runtime.maintenance import cleanup_state
    from act.runtime.setup import protocol as optional_setup_protocol
    from act.features.tts.engines.omnivoice import runtime as omnivoice_runtime

    for function in (cleanup_state.app_base_python, optional_setup_protocol.app_python):
        assert "managed" in inspect.getsource(function), function.__qualname__
    assert not hasattr(omnivoice_runtime, "app_owned_python") and not hasattr(omnivoice_runtime, "app_base_python")


# --------------------------------------------------------------------------- #
# E. The sync sequence in bootstrap
# --------------------------------------------------------------------------- #
class _Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def line(self, text: str) -> None:
        self.lines.append(text)

    __call__ = line

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


@pytest.fixture
def uv_env(monkeypatch, tmp_path):
    """bootstrap against a disposable copy whose .venv is uv's, on the copy's managed interpreter; uv recorded."""
    root = tmp_path / "ACT C1"
    root.mkdir()
    (root / "env").mkdir()
    for name in ("pyproject.toml", "uv.lock"):
        (root / "env" / name).write_text("x = 1\n", encoding="utf-8")
    monkeypatch.setattr(common, "REPO_ROOT", root)
    monkeypatch.setattr(common, "VENV_DIR", root / "env" / ".venv")  # v0.9.0 P03-C
    monkeypatch.setattr(common, "PYPROJECT_FILE", root / "env" / "pyproject.toml")
    monkeypatch.setattr(common, "UV_LOCK_FILE", root / "env" / "uv.lock")
    monkeypatch.setattr(base_env, "PROFILE_FILE", root / "files" / "runtime-data" / "environment-profile.json")
    managed = uv_runner.managed_python(root)
    monkeypatch.setattr(common, "APP_PYTHON", managed)
    monkeypatch.setattr(common, "APP_PYTHON_ROOT", root)
    managed.parent.mkdir(parents=True)
    managed.write_bytes(b"python")
    _cfg(root / "env" / ".venv", uv_runner.managed_venv_home(root), uv=True)
    make_interpreter(common.venv_python(), b"python")
    record_environment()  # v0.9.0 P02-B-R2: only the record makes it this copy's own
    monkeypatch.setattr(uv_runner, "uv_problem", lambda root, platform=None: "")
    monkeypatch.setattr(base_env, "_SYNCED", [False])  # module state: never leaks into another test
    monkeypatch.setattr(base_env, "_REINSTALLS", [0])
    calls: list[SimpleNamespace] = []
    outcomes: list[tuple[int, list[str]]] = []

    def fake_uv(command, *, offline, log, env_dir):
        calls.append(SimpleNamespace(command=list(command), offline=offline, env_dir=env_dir))
        return outcomes.pop(0) if outcomes else (0, [])

    monkeypatch.setattr(processes, "_uv", fake_uv)
    asked: list[str] = []
    monkeypatch.setattr(dialogs, "_ask_download_consent", lambda log, why: asked.append(why) or allowed[0])
    allowed = [False]
    return SimpleNamespace(root=root, calls=calls, outcomes=outcomes, asked=asked, allowed=allowed)


def test_a_sync_asks_first_and_then_runs_once_through_the_repair_cache_with_no_offline_trial(uv_env):
    """v0.9.0 P02-B retired the mandatory offline trial: the person is asked first, then one locked sync runs that may
    use the internet; uv reuses every package file the repair cache holds (no ``--no-cache``)."""
    uv_env.allowed[0] = True
    assert base_env.sync_base_packages(_Log()) is True
    [call] = uv_env.calls
    assert call.offline is False and "--offline" not in call.command and "--no-cache" not in call.command
    assert "--locked" in call.command and "--no-dev" in call.command
    assert call.env_dir == common.VENV_DIR and len(uv_env.asked) == 1


def test_a_no_runs_nothing_and_downloads_nothing(uv_env):
    log = _Log()
    assert base_env.sync_base_packages(log) is False
    assert uv_env.calls == [] and len(uv_env.asked) == 1
    assert "downloading them was not allowed, so nothing was installed or downloaded" in log.text


def test_a_yes_syncs_online_once(uv_env):
    uv_env.allowed[0] = True
    assert base_env.sync_base_packages(_Log()) is True
    [online] = uv_env.calls
    assert not online.offline and "--offline" not in online.command


@pytest.mark.parametrize("said", [
    "error: Failed to build `something`",
    # uv 0.13.10's "not in the cache" answer (Phase 4 fresh-copy run): since v0.9.0 P02-B it is never read as a reason
    # to try again or to go online -- the one consented sync already was online.
    "error: `tqdm` was not found in the cache",
], ids=["build-failure", "not-in-the-cache"])
def test_any_other_failure_is_not_a_reason_to_go_online(uv_env, said):
    uv_env.allowed[0] = True
    uv_env.outcomes.append((1, [said]))
    log = _Log()
    assert base_env.sync_base_packages(log) is False
    assert len(uv_env.calls) == 1 and len(uv_env.asked) == 1, "a failed sync is reported, never retried"
    assert "[!!] uv could not install the packages (exit 1)" in log.text
    assert not source_probe.bootstrap_defines("_OFFLINE_MISSING_MARKERS")


def test_the_developer_profile_is_kept_by_every_sync(uv_env):
    uv_env.allowed[0] = True
    base_env.select_profile("dev")
    base_env.sync_base_packages(_Log(), reinstall=("kokoro",))
    command = uv_env.calls[-1].command
    assert command[command.index("--group") + 1] == "dev" and "--no-dev" not in command


@pytest.mark.parametrize("damage", ["legacy", "foreign-home", "no-interpreter"])
def test_uv_never_syncs_an_environment_it_could_delete_with_its_engines(uv_env, damage):
    """uv recreates an environment it cannot use -- deleting everything in it, engines included. Only uv's own
    environment on exactly this copy's managed interpreter is synced where it stands."""
    if damage == "legacy":
        _cfg(common.VENV_DIR, uv_env.root / "files" / "runtime-data" / "python", uv=False)
    elif damage == "foreign-home":
        _cfg(common.VENV_DIR, uv_env.root.parent / "ACT A1" / "env" / "python" / uv_runner.pins().python_key,
             uv=True)
    else:
        common.APP_PYTHON.unlink()
    log = _Log()
    assert base_env.sync_base_packages(log) is False
    assert uv_env.calls == [] and "was not synced where it stands" in log.text


def test_damaged_files_are_reinstalled_from_the_cache_then_fetched_again_then_refused(uv_env, monkeypatch):
    reports = [{"numpy": "x is missing"}, {"numpy": "x has changed (SHA-256)"}, {"numpy": "x has changed (SHA-256)"}]
    monkeypatch.setattr(venv_integrity, "record_damage", lambda venv, **kw: reports.pop(0))
    uv_env.allowed[0] = True
    assert base_env.prove_installed_files(_Log()) is False
    cache, clean, refresh = uv_env.calls
    assert not cache.offline and cache.command[cache.command.index("--reinstall-package") + 1] == "numpy"
    # The damaged kept files are removed first: --refresh-package alone revalidates metadata and installs the same
    # damaged unpacked archive again (Phase 4 cache-damage scenario, real uv 0.13.10).
    assert clean.command[1:4] == ["cache", "clean", "numpy"] and clean.env_dir is None
    assert not refresh.offline and refresh.command[refresh.command.index("--reinstall-package") + 1] == "numpy"
    assert uv_env.asked[-1] == "Some of the app's kept package files are damaged and must be downloaded again."


def test_a_no_to_fetching_damaged_kept_files_again_removes_nothing(uv_env, monkeypatch):
    reports = [{"numpy": "x is missing"}, {"numpy": "x has changed (SHA-256)"}]
    monkeypatch.setattr(venv_integrity, "record_damage", lambda venv, **kw: reports.pop(0))
    assert base_env.prove_installed_files(_Log()) is False
    assert uv_env.calls == [] and len(uv_env.asked) == 1, "asked, refused: nothing reinstalled, cleaned or downloaded"


def test_cleaning_the_cache_always_names_its_packages():
    with pytest.raises(ValueError):
        uv_runner.cache_clean_command(Path("R"), ())
    assert uv_runner.cache_clean_command(Path("R"), ("tqdm",))[1:4] == ["cache", "clean", "tqdm"]


def test_files_repaired_from_the_cache_are_proved_before_anything_is_recorded(uv_env, monkeypatch):
    reports = [{"tqdm": "its RECORD is missing"}, {}]
    monkeypatch.setattr(venv_integrity, "record_damage", lambda venv, **kw: reports.pop(0))
    uv_env.allowed[0] = True
    assert base_env.prove_installed_files(_Log()) is True
    [call] = uv_env.calls
    assert not call.offline and "tqdm" in call.command


def test_a_targeted_repair_withdraws_the_receipt_and_names_the_damage_too(uv_env, monkeypatch):
    base_env.requirements_state_path().write_text("{}", encoding="utf-8")
    seen = []
    monkeypatch.setattr(venv_integrity, "record_damage", lambda venv, **kw: {"scipy": "x is missing"})

    def fake_sync(log, reinstall=(), refresh=()):
        seen.append((base_env.requirements_state_path().exists(), tuple(reinstall)))
        return False

    monkeypatch.setattr(base_env, "sync_base_packages", fake_sync)
    assert base_env.repair_base_packages(("kokoro", "misaki"), _Log()) is False
    assert seen == [(False, ("kokoro", "misaki", "scipy"))]


def test_a_successful_install_tidies_the_cache_once_and_only_after_a_real_sync(uv_env):
    uv_env.allowed[0] = True
    assert base_env.install_requirements(_Log()) is True
    commands = [call.command[1:3] for call in uv_env.calls]
    assert commands == [["sync", "--project"], ["cache", "prune"]]
    base_env._prune_cache(_Log())
    assert len(uv_env.calls) == 2, "nothing synced since the last prune"


def test_creating_the_environment_uses_uv_on_the_managed_python_only(uv_env):
    assert base_env.create_venv([str(common.APP_PYTHON)], _Log()) is True
    [call] = uv_env.calls
    assert call.command[1:3] == ["venv", str(common.VENV_DIR)] and call.command[call.command.index("--python") + 1] \
        == "3.12.15"


def test_the_spacy_model_is_installed_by_uv_into_the_kokoro_environment_not_the_base():
    """v0.8.2 Phase 5C: the base holds no spaCy; ``act.runtime.env.kokoro_env`` installs the kept model by uv after each sync of
    the Kokoro environment (held in detail by test_spacy_restore.py)."""
    import inspect

    from act.runtime.env import kokoro_env

    assert not source_probe.bootstrap_defines("restore_kept_spacy_model")
    assert "uv_runner.pip_install_command(" in inspect.getsource(kokoro_env.install_kept_spacy_model)
    assert "install_kept_spacy_model(" in inspect.getsource(kokoro_env._build)


# --------------------------------------------------------------------------- #
# F. No second installer, no second wrapper
# --------------------------------------------------------------------------- #
def test_bootstrap_runs_uv_only_through_the_one_wrapper():
    source = source_probe.bootstrap_source()
    assert len(re.findall(r"uv_runner\.Operation\(", source)) == 1, "one place builds uv's environment"
    assert "astral.sh/uv/install" not in source and "pip install uv" not in source
    from source_probe import application_python_files, pre_move_id

    subjects = [path for path in application_python_files()
                if pre_move_id(path.relative_to(SOURCE_ROOT).as_posix()).startswith("shared/")]
    # Every *.py of scripts/shared was a subject; release.py stays one in files/dev-tools/ (v0.9.0 P04-E moved it).
    subjects += [path for path in source_probe.RETAINED_SCRIPT_SOURCES if path.name == "release.py"]
    assert SOURCE_ROOT / "act/runtime/env/env_paths.py" in subjects
    assert REPO_ROOT / "files/dev-tools/release.py" in subjects
    for module in subjects:
        if module == SOURCE_ROOT / "act/runtime/env/uv.py" or module.parent == SOURCE_ROOT / "act/runtime/bootstrap":
            continue
        text = module.read_text(encoding="utf-8")
        assert "UV_PYTHON_INSTALL_DIR" not in text and '"sync", "--project"' not in text, module.name


def test_the_profile_switch_is_explicit_and_never_inferred_from_pytest():
    source = source_probe.bootstrap_source()
    writers = re.findall(r"select_profile\(", source)
    assert len(writers) == 2, "the definition and the --profile handler"
    assert "pytest" not in source[source.index("def selected_profile"):source.index("def select_profile")]


def test_the_path_budget_covers_what_python_opens_and_only_uv_touches_the_deeper_cache():
    """Measured 2026-11-27 on this exact lock (bootstrap.DEEPEST_FILE_CHARS): a uv-built .venv reaches 155 characters
    below the app's folder, the managed Python 164; both fit the 172 budget the long-path check applies. The repair
    cache reaches 171, which only uv (Rust: \\\\?\\ paths past MAX_PATH by itself) reads or writes -- so no module of the
    app's Python may name it except the path authority the wrapper asks for the place it hands to uv (P03-A).
    v0.9.0 P03-B: the cache is env/cache/uv (10 characters shorter than files/runtime-data/uvc), still named only by the
    authority; the earlier name is spelled by no module at all, so nothing falls back to it."""
    assert base_env.DEEPEST_FILE_CHARS >= 164 + 1
    assert uv_runner.cache_dir(Path("R")).relative_to("R").as_posix() == "env/cache/uv", "kept short"
    assert len("env/cache/uv") < len("files/runtime-data/uvc")
    def code(path: Path) -> str:  # comments may describe it
        return "\n".join(line for line in path.read_text(encoding="utf-8", errors="replace").splitlines()
                         if not line.lstrip().startswith("#"))

    naming = sorted(path.name for path in source_probe.application_python_files()
                    if re.search(r"""["'/\\]env/cache\b""", code(path)))
    assert naming == ["env_paths.py"], naming
    historical = sorted(path.name for path in source_probe.application_python_files()
                        if re.search(r"""["'/\\]uvc\b""", code(path)))
    assert historical == [], historical


# --------------------------------------------------------------------------- #
# G. The download question is never asked with Tk off the main thread
# --------------------------------------------------------------------------- #
def test_a_worker_thread_never_creates_tk_and_asks_through_the_window_that_owns_the_main_thread(monkeypatch):
    """Launch-time self-heals run on show_repair_dialog's worker thread. A Tk root made there while the main thread
    runs Tk ends the process inside Tcl, so the question goes to the window (or is a No without one)."""
    import threading

    import tkinter

    monkeypatch.setattr(dialogs, "_DOWNLOAD_ALLOWED", None)
    monkeypatch.setattr(tkinter, "Tk", lambda *a, **k: pytest.fail("Tk was created on a worker thread"))
    answers: dict = {}

    def ask(asker):
        monkeypatch.setattr(dialogs, "_CONSENT_ASKER", asker)
        worker = threading.Thread(target=lambda: answers.setdefault(
            asker, dialogs._ask_download_consent(lambda line: None, "why")))
        worker.start()
        worker.join(10)

    ask(None)
    seen = []
    ask(lambda question: seen.append(question) or True)
    assert list(answers.values()) == [False, True]
    assert "Allow downloading what is needed" in seen[0] and "already kept on this computer are reused" in seen[0]
    assert "work offline" not in seen[0], "v0.9.0 P02-B: no promise that later repairs work offline"
    monkeypatch.setattr(dialogs, "_DOWNLOAD_ALLOWED", True)
    assert dialogs._ask_download_consent(lambda line: None, "why") is True, "setup itself already consented"


def test_a_persons_answer_is_asked_once_per_process_and_a_no_without_anyone_to_ask_is_not_kept(monkeypatch):
    """Found natively on HOME-MacOS (Phase 4, damaged-cache repair with downloads refused): the in-place repair asked,
    the rebuild route that followed asked the same question again. A person's answer now stands for the process; a No
    given only because no window could ask is not remembered, so a later window still asks."""
    import threading

    monkeypatch.setattr(dialogs, "_DOWNLOAD_ALLOWED", None)
    asked: list[str] = []

    def on_worker(asker):
        monkeypatch.setattr(dialogs, "_CONSENT_ASKER", asker)
        result: list[bool] = []
        worker = threading.Thread(target=lambda: result.append(dialogs._ask_download_consent(lambda line: None, "x")))
        worker.start()
        worker.join(10)
        return result[0]

    assert on_worker(None) is False and dialogs._DOWNLOAD_ALLOWED is None, "nobody answered: nothing is kept"
    assert on_worker(lambda question: asked.append(question) or False) is False
    assert on_worker(lambda question: asked.append(question) or True) is False, "the person's No stands"
    assert len(asked) == 1, "asked exactly once"


# --------------------------------------------------------------------------- #
# H. A damaged package is reinstalled in place before anything is rebuilt
# --------------------------------------------------------------------------- #
@pytest.fixture
def repair_route(uv_env, monkeypatch):
    monkeypatch.setattr(base_env, "install_path_problem", lambda *a, **k: None)
    monkeypatch.setattr(base_env, "long_path_runtime_problem", lambda log: None)
    monkeypatch.setattr(repair, "_take_engine_lease", lambda log, refusal: (None, None))
    monkeypatch.setattr(repair, "recover_interrupted_replacement", lambda log, **k: None)
    rebuilt: list[str] = []
    monkeypatch.setattr(repair, "_create_validated_venv", lambda *a, **k: rebuilt.append("rebuild") or False)
    damaged = base_env.VenvHealth(base_env.VENV_REPAIRABLE, "damaged-packages", "numpy is not installed",
                                  version=(3, 12), ssl=True, tk=True, executes=True)
    healthy = base_env.VenvHealth(base_env.VENV_HEALTHY, "ok", "ok", version=(3, 12), ssl=True, tk=True,
                                  executes=True)
    verdicts: list = []
    monkeypatch.setattr(base_env, "assess_venv_health", lambda **k: verdicts.pop(0))
    repaired: list[tuple] = []
    outcome = [True]
    monkeypatch.setattr(base_env, "repair_base_packages",
                        lambda names, log: repaired.append(tuple(names)) or outcome[0])
    uv_env.allowed[0] = True  # the person allows the download (v0.9.0 P02-B: every repair asks first)
    return SimpleNamespace(rebuilt=rebuilt, verdicts=verdicts, damaged=damaged, healthy=healthy,
                           repaired=repaired, outcome=outcome, asked=uv_env.asked, allowed=uv_env.allowed)


def test_damaged_packages_are_reinstalled_in_place_and_nothing_is_rebuilt(repair_route):
    repair_route.verdicts += [repair_route.damaged, repair_route.healthy]
    ok, message = repair.repair_venv(_Log(), headless=True)
    assert ok is True and "reinstalled" in message
    assert repair_route.repaired == [()] and repair_route.rebuilt == []


def test_a_targeted_repair_that_does_not_make_it_whole_falls_back_to_the_rebuild(repair_route, monkeypatch):
    monkeypatch.setattr(base_env, "find_suitable_python", lambda log, prefer_tk=True: [str(common.APP_PYTHON)])
    monkeypatch.setattr(base_env, "_interp_version_argv", lambda argv: (3, 12))
    repair_route.verdicts += [repair_route.damaged, repair_route.damaged]
    ok, _message = repair.repair_venv(_Log(), headless=True)
    assert ok is False and repair_route.repaired == [()] and repair_route.rebuilt == ["rebuild"]


@pytest.mark.parametrize("reason", ["repair-requested", "interpreter-dead", "interpreter-ineligible"])
def test_other_reasons_go_straight_to_the_rebuild(repair_route, monkeypatch, reason):
    monkeypatch.setattr(base_env, "find_suitable_python", lambda log, prefer_tk=True: [str(common.APP_PYTHON)])
    monkeypatch.setattr(base_env, "_interp_version_argv", lambda argv: (3, 12))
    repair_route.verdicts.append(base_env.VenvHealth(base_env.VENV_REPAIRABLE, reason, "x", executes=True))
    repair.repair_venv(_Log(), headless=True)
    assert repair_route.repaired == [] and repair_route.rebuilt == ["rebuild"]
    assert repair_route.asked == [repair.REPAIR_DOWNLOAD_WHY], "asked once, before anything was set aside"


@pytest.mark.parametrize("route", ["in-place", "rebuild"])
def test_a_repair_asks_before_it_changes_anything_and_a_no_changes_nothing(repair_route, monkeypatch, route):
    """v0.9.0 P02-B: a repair may need the internet, so it asks first -- before a package is touched or anything is
    set aside -- and a No (or nobody to ask) changes nothing and says so truthfully."""
    monkeypatch.setattr(base_env, "find_suitable_python",
                        lambda *a, **k: pytest.fail("no interpreter is looked for once the download is refused"))
    repair_route.allowed[0] = False
    verdict = repair_route.damaged if route == "in-place" else base_env.VenvHealth(
        base_env.VENV_REPAIRABLE, "repair-requested", "x", executes=True)
    repair_route.verdicts.append(verdict)
    log = _Log()
    ok, message = repair.repair_venv(log, headless=True)
    assert ok is False and message == repair.DOWNLOAD_DECLINED and "Nothing was changed." in message
    assert repair_route.repaired == [] and repair_route.rebuilt == []
    assert repair_route.asked == [repair.REPAIR_DOWNLOAD_WHY]


def _tree_state(folder: Path) -> dict:
    return {str(p.relative_to(folder)): (p.is_dir(), None if p.is_dir() else p.read_bytes())
            for p in sorted(folder.rglob("*"))}


@pytest.mark.parametrize("held", ["unowned", "held-engines", "engines-is-a-file"])
def test_a_repair_never_replaces_an_environment_it_cannot_own(repair_route, monkeypatch, held):
    """v0.9.0 P02-A: an environment this app's uv did not build (pip/venv: an earlier version's, or someone else's) and
    one holding anything under ``engines/`` (an earlier version's engines) are refused before anything is set aside:
    nothing is rebuilt, moved or deleted, and the refusal says why -- never the pip-era "rebuilt" route."""
    venv = common.VENV_DIR
    if held == "unowned":
        _cfg(venv, venv.parent / "files" / "runtime-data" / "python", uv=False)  # a pip-era home: never trusted
        ownership.OWNERSHIP_FILE.unlink()  # v0.9.0 P02-B-R2: one this copy never recorded
        expected = ownership.UNRECORDED_ENVIRONMENT_DETAIL
    else:
        engines = venv / "engines"
        if held == "held-engines":
            (engines / "omnivoice" / "Lib").mkdir(parents=True)
            (engines / "omnivoice" / "pyvenv.cfg").write_text("home = x\n", encoding="utf-8")
        else:
            engines.write_bytes(b"not a folder")  # a file in its place is held too
        expected = ownership.HELD_ENGINES_DETAIL
    monkeypatch.setattr(base_env, "find_suitable_python",
                        lambda *a, **k: pytest.fail("no interpreter is looked for once the replacement is refused"))
    before = _tree_state(venv)
    repair_route.verdicts.append(base_env.VenvHealth(base_env.VENV_REPAIRABLE, "repair-requested", "x",
                                                     executes=True, ssl=True))
    ok, message = repair.repair_venv(_Log(), headless=True)
    assert ok is False and message == f"{repair.REPLACE_REFUSED} {expected}"
    assert "new, empty folder" in message and "not replaced" in message
    assert repair_route.rebuilt == [] and repair_route.repaired == []
    assert repair_route.asked == [], "a refusal asks nothing: it would download nothing"
    assert _tree_state(venv) == before, "the environment was changed"
    assert not (venv.parent / ".venv.replaced").exists() and not (venv.parent / ".venv.discarded").exists()


def test_a_pip_built_environment_is_unowned_never_legacy_and_is_not_synced_in_place(uv_env):
    """v0.9.0 P02-A retired the pip-era "legacy-environment" classification: an environment this copy did not make is
    *unowned* -- repairable in name only, since its repair refuses -- and uv never syncs into it.

    v0.9.0 P02-B-R2: only the ownership record decides, never ``pyvenv.cfg``. One this copy never recorded is unowned
    whatever its ``pyvenv.cfg`` says; one it did record stays its own when that file loses uv's line or disappears
    (ownership survives damage), but is never synced in place until its files match this version's tools again."""
    ownership.OWNERSHIP_FILE.unlink()
    _cfg(common.VENV_DIR, uv_runner.managed_venv_home(common.REPO_ROOT), uv=False)
    assert ownership.ownership_problem() == ownership.UNRECORDED_ENVIRONMENT_DETAIL
    assert base_env.in_place_sync_problem() == "this copy of the app's record does not show that it made it"
    assert ownership.replacement_refusal() == ownership.UNRECORDED_ENVIRONMENT_DETAIL
    _cfg(common.VENV_DIR, uv_runner.managed_venv_home(common.REPO_ROOT), uv=True)
    assert ownership.ownership_problem(), "uv's line in pyvenv.cfg is no evidence of ownership"
    record_environment()
    _cfg(common.VENV_DIR, uv_runner.managed_venv_home(common.REPO_ROOT), uv=False)
    assert ownership.ownership_problem() == "" and ownership.replacement_refusal() == ""
    assert base_env.in_place_sync_problem().startswith("it was made by uv of no stated version")
    (common.VENV_DIR / "pyvenv.cfg").unlink()
    assert ownership.ownership_problem() == "", "ownership survives a damaged or missing pyvenv.cfg"
    assert base_env.in_place_sync_problem() == "it has no readable pyvenv.cfg"
    _cfg(common.VENV_DIR, uv_runner.managed_venv_home(common.REPO_ROOT), uv=True)
    assert base_env.in_place_sync_problem() == "" and ownership.replacement_refusal() == ""
    assert "legacy-environment" not in source_probe.bootstrap_source()


# --------------------------------------------------------------------------- #
# Small Phase 4 corrections found on HOME-PC, closed on HOME-MacOS
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("argv, expected", [
    (["uv", "--", "run", "--", "python", "-V"], ["run", "--", "python", "-V"]),
    (["uv", "run", "--", "python", "-V"], ["run", "--", "python", "-V"]),
    (["uv", "--", "--version"], ["--version"]),
])
def test_the_developer_passthrough_drops_only_the_separator(monkeypatch, argv, expected):
    """Minor finding 3: every "--" used to be stripped once the first was the separator, so `uv run -- cmd` lost the
    one uv needs. Nothing runs: uv's start is recorded, and the operation scratch is a stand-in."""
    started: list[list[str]] = []

    class _Operation:
        def __init__(self, root):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(uv_runner, "uv_problem", lambda root, platform=None: "")
    monkeypatch.setattr(uv_runner, "Operation", _Operation)
    monkeypatch.setattr(uv_runner, "environment", lambda root, operation, **kw: {})
    monkeypatch.setattr(uv_runner, "run", lambda command, env, **kw: started.append(list(command)) or 0)
    assert uv_runner._main(argv) == 0
    assert started[0][1:] == expected


@pytest.mark.parametrize("tk_works", [True, False])
def test_the_headless_summary_says_what_the_environment_really_has(monkeypatch, tk_works):
    """Minor finding 2: headless setup always said the window "needs Tk, which is not available", also on a Python whose
    Tk works (seen natively on HOME-MacOS, Phase 4). The summary now follows a real Tk proof of the environment."""
    lines: list[str] = []
    monkeypatch.setattr(common, "LOG", SimpleNamespace(line=lines.append, close=lambda: None))
    monkeypatch.setattr(first_run, "run_setup", lambda progress, log, headless: (True, "Setup complete."))
    monkeypatch.setattr(base_env, "_tcl_tk_ok", lambda py: tk_works)
    assert cli._run_headless(skip_kokoro=True) == 0
    text = "\n".join(lines)
    assert "Tk is unavailable" not in text
    assert ("needs Tk" in text) is (not tk_works)
    assert ("The app window can start" in text) is tk_works


# --------------------------------------------------------------------------- #
# H. Ruff (v0.9.0 P07-B): a pinned, developer-only lint tool with one configuration
# --------------------------------------------------------------------------- #
#: The four folders that hold every tracked Python file; the documented command names exactly these (``env/pyproject.toml``).
RUFF_TARGETS = ("src", "tests", "files/dev-tools", "files/dev-work/verification-gate")


def _base_project() -> dict:
    return tomllib.loads((REPO_ROOT / "env" / "pyproject.toml").read_text(encoding="utf-8"))


def _ruff_pin() -> str:
    pins = [spec for spec in _base_project()["dependency-groups"]["dev"] if spec.startswith("ruff==")]
    assert len(pins) == 1 and re.fullmatch(r"ruff==\d+\.\d+\.\d+", pins[0]), pins
    return pins[0].partition("==")[2]


def test_ruff_is_one_exact_developer_pin_that_no_runtime_list_names():
    project = _base_project()
    pin = _ruff_pin()
    runtime = [*project["project"]["dependencies"], *project["tool"]["uv"]["constraint-dependencies"]]
    assert not [spec for spec in runtime if re.match(r"\s*ruff\b", spec, re.IGNORECASE)], "a user-profile install never holds Ruff"
    assert project["tool"]["uv"]["default-groups"] == [], "no group, so no developer tool, is installed by default"
    lock = tomllib.loads((REPO_ROOT / "env" / "uv.lock").read_text(encoding="utf-8"))
    root = next(package for package in lock["package"] if package.get("source") == {"virtual": "."})
    assert "ruff" not in {item["name"] for item in root.get("dependencies", [])}, "the lock lists it for no runtime dependency"
    assert {item["name"] for item in root["dev-dependencies"]["dev"]} == {"pytest", "ruff"}
    found = [package for package in lock["package"] if package["name"] == "ruff"]
    assert len(found) == 1 and found[0]["version"] == pin and found[0]["source"] == {"registry": "https://pypi.org/simple"}
    assert "dependencies" not in found[0], "a single self-contained program: nothing else was locked with it"
    wheels = [wheel["url"].rsplit("/", 1)[-1] for wheel in found[0]["wheels"]]
    assert f"ruff-{pin}-py3-none-win_amd64.whl" in wheels and f"ruff-{pin}-py3-none-macosx_11_0_arm64.whl" in wheels, wheels
    assert all(item["hash"].startswith("sha256:") for item in [*found[0]["wheels"], found[0]["sdist"]])
    import lock_pins

    assert lock_pins.direct_pins()["ruff"] == pin == lock_pins.base_lock_versions()["ruff"]


def test_the_ruff_configuration_is_the_one_table_and_every_ignore_has_a_selection_to_ignore_from():
    """One authority: ``[tool.ruff]`` in ``env/pyproject.toml``. No other Ruff configuration is tracked, nothing auto-fixes or
    previews, the cache stays inside the already-ignored ``env/cache`` and each ignored code lies inside a selected family
    (otherwise it would be dead text that hides nothing and says something false)."""
    ruff = _base_project()["tool"]["ruff"]
    assert ruff["target-version"] == "py312" and ruff["force-exclude"] is True and ruff["cache-dir"] == "env/cache/ruff"
    assert {"fix", "unsafe-fixes", "preview", "format"}.isdisjoint(ruff), "nothing is rewritten or previewed automatically"
    lint = ruff["lint"]
    select, ignore = lint["select"], lint["ignore"]
    assert {"fix", "unfixable", "preview", "extend-select", "per-file-ignores"}.isdisjoint(lint), "no second or hidden rule source"
    assert len(select) == len(set(select)) and len(ignore) == len(set(ignore)) and not set(select) & set(ignore)
    assert all(re.fullmatch(r"[A-Z]{1,3}\d{0,3}", code) for code in [*select, *ignore]), "rules are named by code, never by name"
    assert not [code for code in ignore if not any(code.startswith(prefix) for prefix in select)], "an ignore outside every selection"
    tracked = subprocess.run(["git", "ls-files"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.splitlines()
    assert not [path for path in tracked if path.rsplit("/", 1)[-1] in ("ruff.toml", ".ruff.toml")], "a second Ruff configuration"
    others = [path for path in tracked if path.endswith("pyproject.toml") and path != "env/pyproject.toml"
              and "tool.ruff" in (REPO_ROOT / path).read_text(encoding="utf-8")]
    assert others == [], others


_NEEDS_RUFF = pytest.mark.skipif(importlib.util.find_spec("ruff") is None,
                                 reason="Ruff is a developer-profile tool and is not installed in this environment")


def _ruff(*arguments: str) -> subprocess.CompletedProcess:
    """The documented command, run as it is documented (from the repository root, with ``--config``), read-only, without the cache."""
    return subprocess.run([sys.executable, "-m", "ruff", *arguments], cwd=REPO_ROOT, capture_output=True, text=True)


@_NEEDS_RUFF
def test_the_installed_ruff_is_the_pinned_release():
    assert _ruff("--version").stdout.strip() == f"ruff {_ruff_pin()}"


@_NEEDS_RUFF
def test_the_documented_ruff_command_passes_the_tracked_tree():
    """The gate this configuration is: the tree as adopted passes, so any finding is new. The error text names it."""
    done = _ruff("check", "--no-cache", "--config", "env/pyproject.toml", *RUFF_TARGETS)
    assert done.returncode == 0, done.stdout[-3000:] + done.stderr[-1000:]
    assert "All checks passed" in done.stdout


@_NEEDS_RUFF
def test_the_documented_targets_lint_every_tracked_python_file_and_nothing_outside_the_four_folders():
    """The configuration's excludes must not swallow production code. A bare ``env`` pattern matches a folder of that name at any
    depth and silently skipped the eleven modules of ``src/act/runtime/env`` until the excludes were anchored (``./env``).

    What is held: every tracked Python file is included in the command's targets, and nothing is linted outside the four target folders. What is not
    held: which further Python files inside those folders are linted. That is Ruff's decision under the configured excludes and its own defaults
    (it respects ``.gitignore``): an ignored file is normally skipped, an eligible untracked one may be linted, and neither is asserted either way."""
    shown = _ruff("check", "--no-cache", "--config", "env/pyproject.toml", "--show-files", *RUFF_TARGETS)
    assert shown.returncode == 0, shown.stderr[-500:]
    linted = {Path(line.strip()).resolve().relative_to(REPO_ROOT.resolve()).as_posix() for line in shown.stdout.splitlines() if line.strip()}
    tracked = set(subprocess.run(["git", "ls-files", "*.py"], cwd=REPO_ROOT, capture_output=True, text=True, check=True).stdout.splitlines())
    assert tracked - linted == set(), sorted(tracked - linted)
    assert not [path for path in linted - tracked if not path.startswith(RUFF_TARGETS)], "something outside the four folders"
    assert "src/act/runtime/env/uv.py" in linted


@_NEEDS_RUFF
def test_ruff_finds_representative_defects_and_a_clean_file_and_the_files_themselves_are_left_alone(tmp_path):
    """Positive control: one file with the defects the selection exists for. Negative controls: a clean file passes, and a run
    changes no file (no ``--fix`` is ever part of the command)."""
    bad, broken, clean = tmp_path / "defects.py", tmp_path / "syntax.py", tmp_path / "clean.py"
    bad.write_text("def collect(items=[]):\n    try:\n        value = undefined_name\n    except:\n        pass\n"
                   "    if value == None:\n        return {'a': 1, 'a': 2}\n    assert (value, 'message')\n"
                   "    '%s %s' % (value,)\n    for _ in range(3):\n        try:\n            pass\n        finally:\n"
                   "            return 1\n    return items\n", encoding="utf-8")
    broken.write_text("def broken(:\n    pass\n", encoding="utf-8")
    clean.write_text("def fine(value):\n    return value is None\n", encoding="utf-8")
    before = {path: path.read_bytes() for path in (bad, broken, clean)}
    done = _ruff("check", "--no-cache", "--config", "env/pyproject.toml", "--output-format", "concise", str(bad), str(broken))
    assert done.returncode == 1
    for code in ("B006", "F821", "E722", "E711", "F601", "F631", "F507", "B012", "invalid-syntax"):
        assert code in done.stdout, (code, done.stdout)
    assert _ruff("check", "--no-cache", "--config", "env/pyproject.toml", str(clean)).returncode == 0
    assert {path: path.read_bytes() for path in before} == before, "a lint run is read-only"
