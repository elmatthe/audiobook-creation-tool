"""v0.8.2 Phase 5C -- ``shared.kokoro_env``: building and judging the Kokoro engine's own environment.

Everything ``shared.engine_env`` already does for every engine (place, identity, RECORD check, receipt, retirement) is
held by test_engine_env.py; this module holds what Kokoro adds: its state from the receipt, the runtime-use lock (a
build never changes an environment a worker is using), the offline-first sync from the app's shared package cache with
a download only by the caller's consent, the RECORD-damage repair ladder, the kept spaCy model after every sync, and a
receipt written only after the proof. uv, the proof and the folders' contents are stand-ins: nothing is installed.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from shared import engine_env, engine_lease, kokoro_env, uv_runner


@pytest.fixture
def copy(tmp_path, monkeypatch):
    """A copy of the app whose uv and managed Python are taken as present, with the Kokoro project in place."""
    root = tmp_path / "copy"
    project = kokoro_env.project_dir(root)
    project.mkdir(parents=True)
    for name in ("pyproject.toml", "uv.lock"):
        (project / name).write_text("# stand-in\n", encoding="utf-8")
    monkeypatch.setattr(kokoro_env, "uv_problem", lambda r: "")
    monkeypatch.setattr(uv_runner, "clear_stale_scratch", lambda r: None)
    return root


class World:
    """uv, the RECORD check, the kept spaCy model and the proof, stood in for and recorded."""

    def __init__(self, root: Path, monkeypatch) -> None:
        self.root = root
        self.commands: list[tuple] = []
        self.sync_answer = (0, [])  # what a sync answers, offline or not (v0.9.0 P02-B: there is only one)
        self.damage: list[dict] = []  # what each RECORD check finds, in order (then nothing)
        self.proofs: list[tuple] = []  # what each proof answers, in order (then success)
        self.receipts: list[dict] = []
        self.invalidated = 0
        monkeypatch.setattr(engine_env, "identity_problem", self.identity_problem)
        monkeypatch.setattr(engine_env, "record_damage", lambda r, k: self.damage.pop(0) if self.damage else {})
        monkeypatch.setattr(engine_env, "write_receipt", lambda r, k, health: self.receipts.append(health) or health)
        monkeypatch.setattr(engine_env, "invalidate_receipt", self.invalidate)
        monkeypatch.setattr(kokoro_env, "install_kept_spacy_model", lambda r, run, log: True)
        self.identity = ""

    def identity_problem(self, root, key, folder=None):
        return self.identity if kokoro_env.python(root).is_file() else "not installed"

    def invalidate(self, root, key):
        self.invalidated += 1

    def run(self, command, offline):
        command = [str(part) for part in command]
        self.commands.append((command[1] if len(command) > 1 else command[0], offline,
                              "--offline" in command, tuple(command)))
        if command[1] == "venv":
            python = kokoro_env.python(self.root)
            python.parent.mkdir(parents=True, exist_ok=True)
            python.write_bytes(b"")
            return 0, []
        if command[1] == "sync":
            return self.sync_answer
        return 0, []

    def prove(self, python):
        assert Path(python) == kokoro_env.python(self.root), "proved in the Kokoro environment's own interpreter"
        return self.proofs.pop(0) if self.proofs else (True, "ok", {"english_model": True, "weights": True})

    def build(self, *, downloads=False, reinstall=()):
        return kokoro_env.build(self.root, self.run, prove=self.prove, downloads=downloads, log=lambda line: None,
                                reinstall=reinstall)

    def steps(self) -> list[tuple]:
        return [(step, offline) for step, offline, _flag, _cmd in self.commands]


@pytest.fixture
def world(copy, monkeypatch):
    return World(copy, monkeypatch)


# --------------------------------------------------------------------------- #
# State
# --------------------------------------------------------------------------- #
def test_no_folder_is_absent_and_anything_not_vouched_for_is_not_ready(copy, monkeypatch):
    assert kokoro_env.assess(copy) == kokoro_env.State(kokoro_env.ABSENT, "the Kokoro voices are not installed")
    kokoro_env.env_dir(copy).mkdir(parents=True)
    monkeypatch.setattr(engine_env, "identity_problem", lambda r, k, folder=None: "")
    monkeypatch.setattr(engine_env, "receipt_problem", lambda r, k: "no receipt")
    assert kokoro_env.assess(copy) == kokoro_env.State(kokoro_env.NOT_READY, "no receipt")
    monkeypatch.setattr(engine_env, "receipt_problem", lambda r, k: "")
    assert kokoro_env.assess(copy).state == kokoro_env.READY


# --------------------------------------------------------------------------- #
# Build
# --------------------------------------------------------------------------- #
def test_a_first_build_is_offline_from_the_cache_then_proved_and_only_then_receipted(world):
    """Without the caller's consent (the launcher's self-heal) only the files kept on this computer are used."""
    result = world.build()
    assert result.ok and result.installed and result.proved is True and result.english_model is True
    assert world.steps() == [("venv", True), ("sync", True)], "nothing was asked of the network"
    sync = next(cmd for step, _o, _f, cmd in world.commands if step == "sync")
    assert "--no-cache" not in sync, "Kokoro uses the app's shared package cache"
    assert world.invalidated == 1 and world.receipts == [{"proof": "ok", "english_model": True, "weights": True}]


def test_a_consented_build_syncs_once_through_the_cache_with_no_offline_trial_first(world):
    """v0.9.0 P02-B: the voice setup's confirmed plan is the consent, so one locked sync runs online straight away
    (uv reuses what the shared cache holds and downloads the rest); nothing is tried offline first."""
    result = world.build(downloads=True)
    assert result.ok and world.receipts == [{"proof": "ok", "english_model": True, "weights": True}]
    assert world.steps() == [("venv", True), ("sync", False)]
    sync = next(cmd for step, _o, _f, cmd in world.commands if step == "sync")
    assert "--offline" not in sync and "--no-cache" not in sync and "--locked" in sync


def test_without_consent_a_build_never_downloads_and_says_so(world):
    """A launch may not download: a sync the kept files cannot satisfy fails as it is, once, and says nothing was
    downloaded (v0.9.0 P02-B: whatever uv printed, it is never read as a reason to go online)."""
    world.sync_answer = (2, ["error: Network connectivity is disabled, but the requested data wasn't found in the "
                             "cache for `misaki==0.9.4`"])
    refused = world.build()
    assert not refused.ok and "nothing was downloaded" in refused.message
    assert [s for s in world.steps() if s[0] == "sync"] == [("sync", True)] and world.receipts == []
    assert not hasattr(refused, "needs_download") and not hasattr(engine_env, "offline_miss")


@pytest.mark.parametrize("downloads", [False, True], ids=["launch", "consented"])
def test_any_other_sync_failure_is_reported_and_never_turned_into_a_download(world, downloads):
    world.sync_answer = (2, ["error: the lock file needs to be updated"])
    result = world.build(downloads=downloads)
    assert not result.ok and "uv could not install" in result.message and "lock file" in result.message
    assert len([s for s in world.steps() if s[0] == "sync"]) == 1, "a failed sync is reported, never retried"
    assert world.receipts == []


def test_files_that_fail_their_record_are_reinstalled_from_the_cache_then_fetched_again_with_consent(world):
    world.damage = [{"torch": "a file changed"}, {"torch": "still changed"}]
    result = world.build(downloads=True)
    assert result.ok
    syncs = [cmd for step, _o, _f, cmd in world.commands if step == "sync"]
    assert "--reinstall-package" in syncs[1] and "torch" in syncs[1], "first: the kept copy, reinstalled"
    assert [cmd[1] for _s, _o, _f, cmd in world.commands][-2:] == ["cache", "sync"], "then: removed and fetched"


def test_damaged_kept_files_are_never_removed_or_fetched_again_without_consent(world):
    world.damage = [{"torch": "a file changed"}, {"torch": "still changed"}]
    result = world.build()
    assert not result.ok and "nothing was downloaded" in result.message and world.receipts == []
    assert "cache" not in [cmd[1] for _s, _o, _f, cmd in world.commands], "no cache entry was removed"
    assert all(offline for step, offline in world.steps() if step == "sync")


def test_a_proof_that_fails_or_cannot_finish_leaves_no_receipt(world):
    world.proofs = [(False, "import: ImportError: no misaki", {})]
    broken = world.build()
    assert not broken.ok and broken.installed and broken.proved is False and world.receipts == []
    world.proofs = [(None, "the Kokoro proof did not finish", {})]
    unverified = world.build()
    assert not unverified.ok and unverified.installed and unverified.proved is None and world.receipts == []


def test_an_application_control_refusal_on_first_load_is_proved_again_a_bounded_number_of_times(world):
    blocked = (False, "import: ImportError: An Application Control policy has blocked this file (4551)", {})
    world.proofs = [blocked, blocked]
    assert world.build().ok
    world.proofs = [blocked] * kokoro_env.PROOF_ATTEMPTS
    assert not world.build().ok


def test_an_environment_in_use_is_never_changed(world):
    lock = engine_lease.FileLock(kokoro_env.engine_lock_path(world.root))
    lock.path.parent.mkdir(parents=True, exist_ok=True)
    holder = engine_lease.FileLock(lock.path)
    # Another process holds it, as a running Kokoro worker does.
    child = subprocess.Popen([sys.executable, "-I", "-c",
                              "import msvcrt, os, sys, time; fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT); "
                              "msvcrt.locking(fd, msvcrt.LK_NBLCK, 1); print('held', flush=True); time.sleep(30)"
                              if sys.platform == "win32" else
                              "import fcntl, os, sys, time; fd = os.open(sys.argv[1], os.O_RDWR | os.O_CREAT); "
                              "fcntl.flock(fd, fcntl.LOCK_EX); print('held', flush=True); time.sleep(30)",
                              str(lock.path)], stdout=subprocess.PIPE, text=True)
    try:
        assert child.stdout.readline().strip() == "held"
        result = world.build()
        assert not result.ok and result.message == kokoro_env.IN_USE_MESSAGE and world.commands == []
        assert world.invalidated == 0, "not even the receipt was touched"
    finally:
        child.kill()
        child.wait(10)
    import time

    deadline = time.monotonic() + 5  # Windows drops a dead process's lock as its handles close
    while not holder.acquire() and time.monotonic() < deadline:
        time.sleep(0.05)
    assert holder.held, "the lock goes with the process that held it"
    holder.release()
    assert world.build().ok


def test_a_foreign_folder_is_set_aside_whole_never_deleted(world, monkeypatch):
    folder = kokoro_env.env_dir(world.root)
    folder.mkdir(parents=True)
    (folder / "something.txt").write_text("not the app's", encoding="utf-8")
    monkeypatch.setattr(uv_runner, "built_by_uv", lambda f: False)
    retired: list = []

    def retire(root, key, path, *, label, note):
        retired.append(label)
        target = root / "set-aside" / "kokoro"
        target.parent.mkdir(parents=True)
        Path(path).rename(target)
        return target / "x"

    monkeypatch.setattr(engine_env, "retire", retire)
    monkeypatch.setattr(engine_env, "identity_problem",
                        lambda r, k, folder=None: "" if kokoro_env.python(r).is_file() else "not made by uv")
    assert world.build().ok
    assert retired == ["foreign-kokoro"] and (world.root / "set-aside" / "kokoro" / "something.txt").is_file()


def test_only_its_own_uv_built_environment_is_removed_and_rebuilt(world, monkeypatch):
    """The one tree kokoro_env deletes: its own uv-built environment that no longer fits (as uv would on recreate)."""
    folder = kokoro_env.env_dir(world.root)
    folder.mkdir(parents=True)
    (folder / "pyvenv.cfg").write_text("home = elsewhere\nuv = 0.13.10\n", encoding="utf-8")
    (folder / "stale.txt").write_text("from before the move", encoding="utf-8")
    monkeypatch.setattr(uv_runner, "built_by_uv", lambda f: Path(f) == folder)
    monkeypatch.setattr(engine_env, "retire", lambda *a, **k: pytest.fail("its own environment was set aside"))
    monkeypatch.setattr(engine_env, "identity_problem",
                        lambda r, k, folder=None: "" if kokoro_env.python(r).is_file() else "built for another place")
    assert world.build().ok
    assert not (folder / "stale.txt").exists() and kokoro_env.python(world.root).is_file()
    assert world.steps()[0] == ("venv", True), "made again from the cache"


def test_the_planner_figures_are_measured_and_the_download_is_only_what_the_base_cache_lacks():
    repo = Path(__file__).resolve().parents[2]
    assert kokoro_env.environment_bytes("win32") == kokoro_env.ENVIRONMENT_BYTES_WINDOWS
    assert kokoro_env.environment_bytes("darwin") == kokoro_env.ENVIRONMENT_BYTES_MACOS
    assert 0 < kokoro_env.download_bytes(repo, "win32") < kokoro_env.ENVIRONMENT_BYTES_WINDOWS
