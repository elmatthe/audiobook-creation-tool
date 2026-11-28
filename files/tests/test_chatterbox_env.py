"""v0.8.2 Phase 5D -- ``shared.chatterbox_env``: building and judging the Chatterbox Turbo engine's own environment.

The build steps are the shared cache build Kokoro uses (``shared.engine_env.build_from_cache``; its ladder -- offline
first, a download only with consent, the RECORD repair, the bounded proof, the receipt last -- is held by
test_kokoro_env.py through Kokoro). What this module holds is what Chatterbox adds or must not lose: its state from the
receipt, the platform refusal (Windows only), its runtime-use lock (a build never changes an environment a worker is
using), the targeted repair set, the cheap model check that decides the move out of an earlier ``.venv``, and the
launcher's two routes (the move before the base sync, the offline self-heal). uv, the proof and the folders' contents
are stand-ins: nothing is installed.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

import pytest

from shared import bootstrap, chatterbox_env, engine_env, engine_lease, engine_policy, uv_runner


@pytest.fixture
def copy(tmp_path, monkeypatch):
    """A Windows copy of the app whose uv and managed Python are taken as present, with the Chatterbox project."""
    root = tmp_path / "copy"
    project = chatterbox_env.project_dir(root)
    project.mkdir(parents=True)
    for name in ("pyproject.toml", "uv.lock"):
        (project / name).write_text("# stand-in\n", encoding="utf-8")
    monkeypatch.setattr(chatterbox_env, "uv_problem", lambda r: "")
    monkeypatch.setattr(chatterbox_env, "install_depth_problem", lambda r, **k: "")  # the test folder is not judged
    monkeypatch.setattr(uv_runner, "clear_stale_scratch", lambda r: None)
    monkeypatch.setattr(engine_policy, "current_platform", lambda: "win32")
    return root


class World:
    """uv, the RECORD check and the proof, stood in for and recorded."""

    def __init__(self, root: Path, monkeypatch) -> None:
        self.root = root
        self.commands: list[tuple] = []
        self.offline_sync = (0, [])
        self.receipts: list[dict] = []
        monkeypatch.setattr(engine_env, "identity_problem",
                            lambda r, k, folder=None: "" if chatterbox_env.python(r).is_file() else "not installed")
        monkeypatch.setattr(engine_env, "record_damage", lambda r, k: {})
        monkeypatch.setattr(engine_env, "write_receipt", lambda r, k, health: self.receipts.append(health) or health)
        monkeypatch.setattr(engine_env, "invalidate_receipt", lambda r, k: None)

    def run(self, command, offline):
        command = [str(part) for part in command]
        self.commands.append((command[1], offline, tuple(command)))
        if command[1] == "venv":
            python = chatterbox_env.python(self.root)
            python.parent.mkdir(parents=True, exist_ok=True)
            python.write_bytes(b"")
            return 0, []
        if command[1] == "sync" and "--offline" in command:
            return self.offline_sync
        return 0, []

    def prove(self, python):
        assert Path(python) == chatterbox_env.python(self.root), "proved in the Chatterbox environment's interpreter"
        return True, "ok", {}

    def build(self, *, ask=lambda why: pytest.fail(f"a download was asked for: {why}"), reinstall=()):
        return chatterbox_env.build(self.root, self.run, prove=self.prove, ask_download=ask, log=lambda line: None,
                                    reinstall=reinstall)


@pytest.fixture
def world(copy, monkeypatch):
    return World(copy, monkeypatch)


# --------------------------------------------------------------------------- #
# Place and state
# --------------------------------------------------------------------------- #
def test_the_environment_and_its_lock_are_the_registry_s_and_the_app_s_runtime_folder(tmp_path):
    root = tmp_path / "copy"
    assert chatterbox_env.env_dir(root) == root / ".venv-engines" / "chatterbox"
    assert chatterbox_env.engine_lock_path(root) == root / "files" / "runtime-data" / "chatterbox" / "engine.lock"
    assert chatterbox_env.project_dir(root) == root / "scripts" / "tts" / "engines" / "chatterbox"


def test_no_folder_is_absent_and_anything_not_vouched_for_is_not_ready(copy, monkeypatch):
    assert chatterbox_env.assess(copy).state == chatterbox_env.ABSENT
    chatterbox_env.env_dir(copy).mkdir(parents=True)
    monkeypatch.setattr(engine_env, "identity_problem", lambda r, k, folder=None: "")
    monkeypatch.setattr(engine_env, "receipt_problem", lambda r, k: "no receipt")
    assert chatterbox_env.assess(copy) == chatterbox_env.State(chatterbox_env.NOT_READY, "no receipt")
    monkeypatch.setattr(engine_env, "receipt_problem", lambda r, k: "")
    assert chatterbox_env.assess(copy).state == chatterbox_env.READY


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #
def test_a_first_build_is_offline_from_the_cache_then_proved_and_only_then_receipted(world):
    result = world.build()
    assert result.ok, result.message
    assert [(step, offline) for step, offline, _cmd in world.commands][:2] == [("venv", True), ("sync", True)]
    assert len(world.receipts) == 1


def test_a_cache_miss_downloads_only_with_consent_and_a_refusal_downloads_nothing(world):
    world.offline_sync = (2, ["error: Network connectivity is disabled, but the requested data wasn't found in the "
                              "cache for `spacy-pkuseg==1.0.1`"])
    asked: list[str] = []
    refused = world.build(ask=lambda why: asked.append(why) or False)
    assert not refused.ok and refused.needs_download and asked and world.receipts == []
    assert "Nothing was downloaded" in refused.message
    assert all(offline for _step, offline, _cmd in world.commands), "nothing ran online without consent"
    allowed = world.build(ask=lambda why: True)
    assert allowed.ok and [(s, o) for s, o, _c in world.commands if s == "sync"][-1] == ("sync", False)


def test_it_is_refused_where_chatterbox_is_not_offered_before_anything_is_touched(world, monkeypatch):
    monkeypatch.setattr(engine_policy, "current_platform", lambda: "darwin")
    result = world.build()
    assert not result.ok and "Nothing was installed" in result.message
    assert world.commands == [] and not chatterbox_env.engine_lock_path(world.root).exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Chatterbox Turbo is offered on Windows only")
def test_its_own_depth_rule_is_stricter_than_the_app_s_and_spares_a_ready_environment(tmp_path, monkeypatch):
    """Measured in 5D: the environment's deepest native library is 139 characters below the app's folder and its deepest
    file 174, past the app's own 136/172; the rule (143/178 with a margin) refuses a too-deep copy before anything is
    installed, says when Windows long paths would be enough, and never refuses an environment already ready."""
    assert chatterbox_env.DEEPEST_NATIVE_LIBRARY_CHARS > bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS
    assert chatterbox_env.DEEPEST_FILE_CHARS > bootstrap.DEEPEST_FILE_CHARS
    with_long = chatterbox_env.WINDOWS_MAX_PATH - chatterbox_env.DEEPEST_NATIVE_LIBRARY_CHARS
    without = chatterbox_env.WINDOWS_MAX_PATH - chatterbox_env.DEEPEST_FILE_CHARS
    monkeypatch.setattr(chatterbox_env, "assess", lambda r: chatterbox_env.State(chatterbox_env.ABSENT))

    def folder(length: int) -> Path:
        return Path("C:/" + "a" * (length - 3))

    assert chatterbox_env.install_depth_problem(folder(with_long), long_paths=True) == ""
    assert chatterbox_env.install_depth_problem(folder(without), long_paths=False) == ""
    deep = chatterbox_env.install_depth_problem(folder(with_long + 1), long_paths=True)
    assert f"needs {with_long} or fewer" in deep and "Nothing was installed" in deep and "long paths" not in deep
    hint = chatterbox_env.install_depth_problem(folder(without + 1), long_paths=False)
    assert f"needs {without} or fewer" in hint and f"limit of {with_long}" in hint
    monkeypatch.setattr(chatterbox_env, "assess", lambda r: chatterbox_env.State(chatterbox_env.READY))
    assert chatterbox_env.install_depth_problem(folder(250), long_paths=False) == ""


def test_a_too_deep_copy_is_refused_before_anything_is_touched(world, monkeypatch):
    monkeypatch.setattr(chatterbox_env, "install_depth_problem", lambda r, **k: "too deep. Nothing was installed.")
    result = world.build()
    assert not result.ok and result.message == "too deep. Nothing was installed."
    assert world.commands == [] and not chatterbox_env.engine_lock_path(world.root).exists()


def test_an_environment_in_use_is_never_changed(world):
    """A running Chatterbox worker holds the runtime-use lock: a build (Install & Continue, Check and repair, the
    launch's self-heal) is refused without touching anything, and goes ahead once the worker is gone."""
    path = chatterbox_env.engine_lock_path(world.root)
    path.parent.mkdir(parents=True, exist_ok=True)
    child = subprocess.Popen([sys.executable, "-I", "-c",
                              "import msvcrt, os, sys, time; fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT); "
                              "msvcrt.locking(fd, msvcrt.LK_NBLCK, 1); print('held', flush=True); time.sleep(30)"
                              if sys.platform == "win32" else
                              "import fcntl, os, sys, time; fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT); "
                              "fcntl.flock(fd, fcntl.LOCK_EX); print('held', flush=True); time.sleep(30)",
                              str(path)], stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == "held"
        result = world.build()
        assert not result.ok and result.message == chatterbox_env.IN_USE_MESSAGE and world.commands == []
    finally:
        child.kill()
        child.wait(10)
    holder = engine_lease.FileLock(path)
    deadline = time.monotonic() + 5  # Windows drops a dead process's lock as its handles close
    while not holder.acquire() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert holder.held, "the lock goes with the process that held it"
    holder.release()
    assert world.build().ok


def test_the_targeted_repair_reinstalls_the_engine_its_watermarker_and_setuptools(world):
    assert chatterbox_env.REPAIR_DISTS == ("chatterbox-tts", "resemble-perth", "setuptools")
    assert world.build(reinstall=chatterbox_env.REPAIR_DISTS).ok
    sync = next(cmd for step, _offline, cmd in world.commands if step == "sync")
    for name in chatterbox_env.REPAIR_DISTS:
        assert name in sync and sync[sync.index(name) - 1] == "--reinstall-package", name


# --------------------------------------------------------------------------- #
# The move out of an earlier version's .venv, and the launch's self-heal
# --------------------------------------------------------------------------- #
def _model_files(root: Path, *, short: str | None = None) -> None:
    from tts import model_assets

    files = model_assets.chatterbox_set()
    folder = (root / "files" / "runtime-data" / "models" / "huggingface" / "hub"
              / ("models--" + files.repo.replace("/", "--")) / "snapshots" / files.revision)
    for name, (size, _sha) in files.files.items():
        target = folder.joinpath(*name.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        with open(target, "wb") as sink:  # sparse where the file system allows: only the size is read
            sink.truncate(size - 1 if name == short else size)


def test_the_model_check_reads_sizes_only_and_needs_every_pinned_file(tmp_path):
    from tts import model_assets

    root = tmp_path / "copy"
    assert chatterbox_env.model_present(root) is False
    name = sorted(model_assets.chatterbox_set().files)[0]
    _model_files(root, short=name)
    assert chatterbox_env.model_present(root) is False, "one file at the wrong size is not the approved model"
    _model_files(root)
    assert chatterbox_env.model_present(root) is True


def test_the_move_is_due_only_where_chatterbox_was_set_up_and_is_not_yet_in_its_own_environment(monkeypatch):
    facts = {"offered": True, "base": True, "model": True, "state": chatterbox_env.ABSENT}
    monkeypatch.setattr(engine_policy, "is_offered", lambda engine: facts["offered"])
    monkeypatch.setattr(chatterbox_env, "base_carries_chatterbox", lambda root: facts["base"])
    monkeypatch.setattr(chatterbox_env, "model_present", lambda root: facts["model"])
    monkeypatch.setattr(chatterbox_env, "assess", lambda root: chatterbox_env.State(facts["state"]))
    assert bootstrap.chatterbox_migration_due() is True
    for fact, value in (("offered", False), ("base", False), ("model", False), ("state", chatterbox_env.READY)):
        changed = dict(facts, **{fact: value})
        monkeypatch.setattr(engine_policy, "is_offered", lambda engine, f=changed: f["offered"])
        monkeypatch.setattr(chatterbox_env, "base_carries_chatterbox", lambda root, f=changed: f["base"])
        monkeypatch.setattr(chatterbox_env, "model_present", lambda root, f=changed: f["model"])
        monkeypatch.setattr(chatterbox_env, "assess", lambda root, f=changed: chatterbox_env.State(f["state"]))
        assert bootstrap.chatterbox_migration_due() is False, fact


def test_the_move_and_the_launch_repair_build_offline_and_never_download(monkeypatch):
    builds: list[dict] = []

    def build(root, run, *, prove, ask_download, log, reinstall=()):
        builds.append({"root": root, "prove": prove, "download": ask_download("why"), "reinstall": tuple(reinstall)})
        return chatterbox_env.Result(True, "ready")

    monkeypatch.setattr(chatterbox_env, "build", build)
    monkeypatch.setattr(bootstrap, "chatterbox_migration_due", lambda: False)
    assert bootstrap.migrate_chatterbox_out_of_base(lambda line: None) is None and builds == []
    monkeypatch.setattr(bootstrap, "chatterbox_migration_due", lambda: True)
    assert bootstrap.migrate_chatterbox_out_of_base(lambda line: None).ok
    assert bootstrap.ensure_chatterbox_installed(Path("python.exe"), lambda line: None) is True
    assert [b["reinstall"] for b in builds] == [(), chatterbox_env.REPAIR_DISTS]
    assert all(b["root"] == bootstrap.REPO_ROOT and b["download"] is False
               and b["prove"] is bootstrap.prove_chatterbox_dependencies for b in builds)


def test_a_failed_or_crashed_repair_returns_false(monkeypatch):
    monkeypatch.setattr(chatterbox_env, "build", lambda *a, **k: chatterbox_env.Result(False, "the proof failed"))
    assert bootstrap.ensure_chatterbox_installed(Path("python.exe"), lambda line: None) is False

    def boom(*a, **k):
        raise OSError("uv could not start")

    monkeypatch.setattr(chatterbox_env, "build", boom)
    assert bootstrap.ensure_chatterbox_installed(Path("python.exe"), lambda line: None) is False


def test_the_proof_runs_the_import_probe_in_the_given_interpreter_with_the_hub_offline(monkeypatch):
    from conftest import stand_in_for_setups_python_children
    from types import SimpleNamespace

    seen: list = []

    def run(cmd, *a, **k):
        seen.append((list(cmd), k.get("env", {}).get("HF_HUB_OFFLINE"), k.get("timeout")))
        return SimpleNamespace(returncode=0, stdout="OK\n", stderr="")

    stand_in_for_setups_python_children(monkeypatch, run)
    assert bootstrap.prove_chatterbox_dependencies(Path("engine-python.exe")) == (True, "ok", {})
    (cmd, offline, timeout), = seen
    assert cmd[0] == "engine-python.exe" and cmd[-1] == bootstrap._CHATTERBOX_PROBE
    assert offline == "1" and timeout == bootstrap.CHATTERBOX_PROOF_TIMEOUT_S


@pytest.mark.parametrize("state, rebuilt", [(chatterbox_env.ABSENT, False), (chatterbox_env.READY, False),
                                            (chatterbox_env.NOT_READY, True)])
def test_the_launch_check_trusts_a_receipt_and_repairs_only_what_it_does_not_vouch_for(monkeypatch, state, rebuilt):
    """A healthy launch starts no process for Chatterbox (no torch import); a not-ready environment is made whole
    offline, and a failed repair becomes a notice, never a blocked launch."""
    monkeypatch.setattr(engine_policy, "is_offered", lambda engine: True)
    monkeypatch.setattr(chatterbox_env, "assess", lambda root: chatterbox_env.State(state, "lock changed"))
    calls: list = []
    monkeypatch.setattr(bootstrap, "rebuild_chatterbox_engine",
                        lambda log, **k: calls.append(k) or chatterbox_env.Result(False, "the proof failed"))
    monkeypatch.setattr(bootstrap, "show_repair_dialog", lambda work, **k: work())
    monkeypatch.setattr(bootstrap, "chatterbox_is_healthy", lambda *a: pytest.fail("the import proof ran on launch"))
    notices: list[str] = []
    bootstrap._check_chatterbox_engine(notices)
    assert bool(calls) is rebuilt
    assert (len(notices) == 1 and "Install & Continue" in notices[0]) if rebuilt else notices == []


def test_the_planner_figures_are_measured_and_the_download_is_only_what_the_base_cache_lacks():
    repo = Path(__file__).resolve().parents[2]
    assert chatterbox_env.environment_bytes("win32") == chatterbox_env.ENVIRONMENT_BYTES_WINDOWS
    assert 0 < chatterbox_env.download_bytes(repo) < chatterbox_env.ENVIRONMENT_BYTES_WINDOWS
