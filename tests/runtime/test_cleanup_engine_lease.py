"""v0.7.0 P04C Stage 3 — Clear Downloaded Data never races the voice engines of its own copy.

**The race this closes.** The post-exit coordinator (``act.runtime.maintenance.cleanup_worker``) refused a ``.venv`` holding anything
under ``engines/`` -- but only by looking. With no engine there yet, a first install of the same copy (another window,
or one started after the requester exited) could hold ``setup.lock`` and be about to create its engine at the moment
the coordinator looked, found nothing, and began deleting ``.venv``; or the install could start while the deletion was
under way and build its engine inside a half-deleted parent. The models folder had the same gap against a running
conversion, model check or worker.

Now an item marked ``requires_engine_lease`` (``.venv`` and the models folder) is re-authorized and removed only while
the coordinator holds this copy's ``act.runtime.env.leases.EnvironmentLease``, taken first and released last. Busy or
uncheckable leaves the item exactly as it was and says so; every other selected item is handled as before.
``MachineGuard`` (the cross-copy GPU limit) is deliberately not taken.

**v0.8.2 Phase 5A.** A new engine is built beside ``.venv`` (``.venv-engines/<engine>``), outside the environment item:
clearing ``.venv`` leaves it whole and in use. The held-engine protections below still guard an engine an earlier
version built inside ``.venv``, and the lease still orders a cleanup against an install, a conversion and a model check.

**v0.9.0 P01-C.** The Qwen3 engine is gone. The lease is now the ``setup.lock`` every install of this copy takes first
(still in ``files/runtime-data/qwen3/``, its historical folder) and OmniVoice's ``inference.lock`` and ``engine.lock``.
These tests were rebuilt on a plain disposable copy (``tmp_path``) with ``engine_test_support``'s real lock holders:
an install of this copy (``setup_support.InstallLock``, which an install holds before it creates anything) stands
where the stopped Qwen3 installer stood, and OmniVoice's conversion and worker where Qwen3's did. The nested engine is
OmniVoice's; a ``.venv/engines/qwen3`` and a ``.venv-qwen3`` an earlier version left are owner data and stay protected.
Nothing touches the real ``.venv``, ``.venv-engines``, models or runtime folder.
"""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
import textwrap
import time
from pathlib import Path

import pytest

from act.runtime.maintenance import cleanup_state as state
from act.runtime.maintenance import cleanup_worker as worker
from act.runtime.env import engine_env
from act.runtime.env import leases as el
from act.runtime.maintenance import maintenance as mnt
from act.runtime.env import uv as uv_runner
from act.runtime.env import venv_layout as vl

from engine_test_support import (
    SOURCE_ROOT, all_lease_locks_free, held_by_another_process, lease_free, lease_locks, make_engine, make_engine_project,
    make_managed_python, make_uv_engine, omnivoice_lock_dir, record_engine, setup_lock_dir,
)
from test_cleanup_worker import (
    base_python, disposable_copy, exits_immediately, fake_root, make_junction, outcomes_by_id, scheduled, snapshot,
    write, _dead_pid,
)

LEASED = ("virtual_environment", "downloaded_models")
UNLEASED = ("portable_binaries", "application_logs")
REGIONS = {
    "virtual_environment": "env/.venv/",  # v0.9.0 P03-C
    "downloaded_models": "files/runtime-data/models/",
    "portable_binaries": "files/bin/",
    "application_logs": "files/runtime-data/logs/",
}
#: Private records and settings: never a target, never changed by any run here. The second is a record an earlier
#: version kept beside ``setup.lock`` (the Qwen3 engine's own folder): owner data.
PRIVATE = ("files/runtime-data/settings.json", "files/runtime-data/qwen3/transcripts.json")
#: What each real holder of this copy holds, and the sentence that names it.
BUSY_SENTENCE = {
    "install": el.SETUP_BUSY_MESSAGES[el.SETUP_LOCK],
    "lease": el.SETUP_BUSY_MESSAGES[el.SETUP_LOCK],
    "omnivoice-conversion": el.OMNIVOICE_BUSY_MESSAGES[el.INFERENCE_LOCK],
    "omnivoice-worker": el.OMNIVOICE_BUSY_MESSAGES[el.ENGINE_LOCK],
}


def region(root: Path, prefix: str) -> dict[str, str]:
    return {k: v for k, v in snapshot(root).items() if k.startswith(prefix)}


def private(root: Path) -> dict[str, str]:
    return {k: v for k, v in snapshot(root).items() if k in PRIVATE}


def all_free(root: Path) -> dict[str, bool]:
    return all_lease_locks_free(root)


def none_free(root: Path) -> dict[str, bool]:
    return {name: False for name in all_lease_locks_free(root)}


def wait_free(root: Path, timeout_s: float = 10.0) -> dict[str, bool]:
    """``lease_free`` once a holder that ended (or was killed) has let go: Windows drops a dead process's locks a moment
    after its exit."""
    deadline = time.monotonic() + timeout_s
    while True:
        seen = lease_free(root)
        if seen == all_free(root) or time.monotonic() > deadline:
            return seen
        time.sleep(0.05)


@pytest.fixture()
def copy(tmp_path):
    """A disposable copy of the app with no engine inside ``.venv``: data in all four items and private records."""
    root = fake_root(tmp_path, name="copy")
    write(root / "env" / ".venv" / "Lib" / "site-packages" / "app_package.py", b"a" * 400)
    write(root / "files" / "runtime-data" / "models" / "huggingface" / "hub" / "kokoro" / "weights.bin", b"h" * 1024)
    write(root / "files" / "runtime-data" / "qwen3" / "transcripts.json", b'{"private": true}')
    assert not os.path.lexists(root / "env" / ".venv" / "engines")  # no engine is held yet
    return root


# --------------------------------------------------------------------------- #
# Stand-ins for the other users of this copy's locks, each a real separate process
# --------------------------------------------------------------------------- #
_INSTALL = textwrap.dedent("""
    import sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    root, which = Path(sys.argv[2]), sys.argv[3]
    from act.runtime import support as runtime_support
    runtime_support.repo_root = lambda: root
    from act.runtime.setup import downloads as setup_support
    if which == "omnivoice":
        from act.features.tts.engines.omnivoice import setup as omnivoice_setup
        lock, refusals = omnivoice_setup.InstallLock(), (omnivoice_setup.OmniVoiceSetupError,)
    else:
        lock, refusals = setup_support.InstallLock(), (setup_support.SetupError,)
    try:
        lock.acquire()
    except refusals as exc:
        print("REFUSED " + str(exc))
    else:
        print("ACQUIRED")
        lock.release()
""")


def an_install_starts(root: Path, which: str = "voices") -> str:
    """What an install of this copy finds when it begins: every install takes ``setup.lock`` before it creates anything
    (``setup_support.InstallLock``; OmniVoice's ``omnivoice_setup.InstallLock`` takes its own two after it)."""
    proc = subprocess.run([sys.executable, "-c", _INSTALL, str(SOURCE_ROOT), str(root), which], capture_output=True,
                          text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


_GUARDED = textwrap.dedent("""
    import sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    root, guard_name, guard_file, mode = Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]), sys.argv[5]
    from act.runtime import support as runtime_support
    runtime_support.repo_root = lambda: root
    from act.features.tts.engines.omnivoice import runtime as ov
    ov.MACHINE_GUARD_NAME = guard_name
    ov.machine_lock_path = lambda: guard_file
    if mode == "conversion":
        try:
            ov.inference_lease().__enter__()
        except ov.OmniVoiceUnavailable as exc:
            print("REFUSED " + str(exc))
        else:
            print("ENTERED")
        raise SystemExit(0)
    guard = ov.MachineGuard()
    assert guard.acquire(), "the test's own guard name is free"
    print("READY", flush=True)
    sys.stdin.read()
""")


@pytest.fixture()
def test_guard(tmp_path, monkeypatch):
    """OmniVoice's machine-wide GPU guard under a name and lock file of this test's own (never the real one, which
    another copy of the app on this computer may be using), here and in every helper process."""
    from act.features.tts.engines.omnivoice import runtime as ov

    name = f"ACT-test-OmniVoice-guard-{os.getpid()}-{tmp_path.name}"
    path = tmp_path / "guard" / "omnivoice.lock"
    path.parent.mkdir()
    monkeypatch.setattr(ov, "MACHINE_GUARD_NAME", name)
    monkeypatch.setattr(ov, "machine_lock_path", lambda: path)
    return name, path


def a_conversion_starts(root: Path, guard) -> str:
    proc = subprocess.run([sys.executable, "-c", _GUARDED, str(SOURCE_ROOT), str(root), *map(str, guard), "conversion"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


@contextlib.contextmanager
def guard_held_by_another_copy(root: Path, guard):
    proc = subprocess.Popen([sys.executable, "-c", _GUARDED, str(SOURCE_ROOT), str(root), *map(str, guard), "guard"],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        line = proc.stdout.readline().strip()
        assert line == "READY", (line, proc.stderr.read() if proc.poll() is not None else "")
        yield proc
    finally:
        with contextlib.suppress(OSError):
            proc.stdin.close()
        proc.wait(timeout=30)
        with contextlib.suppress(OSError):
            proc.stdout.close()
            proc.stderr.close()


# --------------------------------------------------------------------------- #
# A. Which items are leased, and that the lease spans re-authorization and removal
# --------------------------------------------------------------------------- #
def test_exactly_the_items_an_engine_user_can_reach_are_leased():
    assert tuple(a.asset_id for a in mnt.CATALOG if a.requires_engine_lease) == LEASED
    assert all(not mnt.asset(a).requires_engine_lease for a in UNLEASED)


@pytest.mark.parametrize("asset_id", LEASED)
def test_the_lease_is_held_from_before_reauthorization_until_the_removal_is_over(copy, monkeypatch, asset_id):
    root = copy
    seen: dict[str, dict] = {}
    real_authorize, real_tree, real_contents = (mnt.authorized_target, worker.remove_directory_tree,
                                                worker.remove_directory_contents)

    def authorize(*args, **kwargs):
        seen.setdefault("re-authorization", lease_free(root))
        return real_authorize(*args, **kwargs)

    def removing(real):
        def remove(target):
            seen["removal"] = lease_free(root)
            return real(target)
        return remove

    monkeypatch.setattr(mnt, "authorized_target", authorize)
    monkeypatch.setattr(worker, "remove_directory_tree", removing(real_tree))
    monkeypatch.setattr(worker, "remove_directory_contents", removing(real_contents))

    outcome = worker.process_asset(asset_id, root)

    assert outcome.status == "removed", outcome
    assert seen == {"re-authorization": none_free(root), "removal": none_free(root)}
    assert lease_free(root) == all_free(root)  # released the moment it is done


@pytest.mark.parametrize("asset_id", UNLEASED)
def test_an_item_no_engine_user_reaches_takes_no_lock(copy, asset_id):
    root = copy
    assert worker.process_asset(asset_id, root).status == "removed"
    assert not any(os.path.lexists(path) for path in lease_locks(root).values())


# --------------------------------------------------------------------------- #
# B. The first-install race, in both orders, with no engine folder there to begin with
# --------------------------------------------------------------------------- #
def test_install_first_cleanup_leaves_the_environment_and_models_whole_and_still_clears_the_rest(copy):
    root = copy
    venv_before, models_before = region(root, "env/.venv/"), region(root, "files/runtime-data/models/")
    private_before = private(root)
    with held_by_another_process("install", root):  # an install has setup.lock and has created nothing yet
        request = scheduled(root, mnt.ASSET_IDS)
        result = worker.run(root, request.request_id, wait=exits_immediately)
        outcomes = outcomes_by_id(result)
        busy = mnt.engine_in_use_problem(el.SETUP_BUSY_MESSAGES[el.SETUP_LOCK])
        for asset_id in LEASED:
            assert (outcomes[asset_id].status, outcomes[asset_id].bytes_freed, outcomes[asset_id].message) == (
                "refused", 0, busy), asset_id
        for asset_id in UNLEASED:  # the unrelated items the user also selected are cleared exactly as before
            assert outcomes[asset_id].status == "removed", asset_id
            assert region(root, REGIONS[asset_id]) == {}
        assert region(root, "env/.venv/") == venv_before and region(root, "files/runtime-data/models/") == models_before
        assert not os.path.lexists(root / "env" / ".venv" / "engines")
        assert mnt.result_heading(result) == mnt.RESULT_HEADING_PARTIAL  # never "cleared"
        # What the install goes on to build: its engine beside the untouched parent (v0.8.2 Phase 5A).
        make_uv_engine(root.joinpath(*vl.ENGINE_OMNIVOICE.split("/")), root)
    assert wait_free(root) == all_free(root)
    assert region(root, "env/.venv/") == venv_before and not os.path.lexists(root / "env" / ".venv" / "engines")
    engine = region(root, "env/.venv-engines/")
    assert engine

    outcome = worker.process_asset("virtual_environment", root)  # lease free now: .venv holds no engine
    assert outcome.status == "removed" and not os.path.lexists(root / "env" / ".venv")
    assert region(root, "env/.venv-engines/") == engine  # never reached
    assert private(root) == private_before


@pytest.mark.parametrize("which", ["voices", "omnivoice"])
def test_cleanup_first_an_install_refuses_and_nothing_is_created_under_the_parent_being_removed(copy, monkeypatch,
                                                                                              which):
    root = copy
    attempts: list[tuple] = []
    real = worker.remove_directory_tree

    def try_to_install(moment: str) -> None:
        answer = an_install_starts(root, which)
        words = "being installed or repaired" if which == "voices" else "install or repair of this copy"
        attempts.append((moment, answer.startswith("REFUSED") and words in answer,
                         os.path.lexists(root / "env" / ".venv" / "engines") or os.path.lexists(root / "env" / ".venv-engines"),
                         lease_free(root)))

    def removing(target):
        try_to_install("re-authorized, nothing removed yet")
        freed, problems = real(target)
        try_to_install("removed, lease still held")
        return freed, problems

    monkeypatch.setattr(worker, "remove_directory_tree", removing)
    outcome = worker.process_asset("virtual_environment", root)

    assert outcome.status == "removed" and not os.path.lexists(root / "env" / ".venv")
    assert attempts == [("re-authorized, nothing removed yet", True, False, none_free(root)),
                        ("removed, lease still held", True, False, none_free(root))]
    assert an_install_starts(root, which) == "ACQUIRED"  # afterwards an install may begin, and .venv is not remade
    assert not os.path.lexists(root / "env" / ".venv")


def test_cleanup_first_no_conversion_or_model_install_starts_while_the_models_are_removed(copy, monkeypatch,
                                                                                          test_guard):
    root = copy
    seen: list[tuple] = []
    real = worker.remove_directory_contents

    def removing(target):
        seen.append((a_conversion_starts(root, test_guard).startswith("REFUSED"),
                     an_install_starts(root).startswith("REFUSED"), an_install_starts(root, "omnivoice").startswith(
                         "REFUSED"), lease_free(root)))
        return real(target)

    monkeypatch.setattr(worker, "remove_directory_contents", removing)
    outcome = worker.process_asset("downloaded_models", root)

    assert outcome.status == "removed" and region(root, "files/runtime-data/models/") == {}
    assert seen == [(True, True, True, none_free(root))]
    assert a_conversion_starts(root, test_guard) == "ENTERED"  # and once it is over, a conversion may start again


# --------------------------------------------------------------------------- #
# C. Real holders in other processes: every busy lock refuses, every time, with nothing removed
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("asset_id", LEASED)
@pytest.mark.parametrize("mode", sorted(BUSY_SENTENCE))
def test_a_busy_engine_of_this_copy_leaves_the_item_whole_and_says_why(copy, mode, asset_id):
    root = copy
    before, private_before = region(root, REGIONS[asset_id]), private(root)
    with held_by_another_process(mode, root):
        request = scheduled(root, (asset_id, "application_logs"))
        outcomes = outcomes_by_id(worker.run(root, request.request_id, wait=exits_immediately))
    refused = outcomes[asset_id]
    assert (refused.status, refused.bytes_freed) == ("refused", 0)
    assert refused.message == mnt.engine_in_use_problem(BUSY_SENTENCE[mode])
    assert "nothing in it was removed" in refused.message
    assert outcomes["application_logs"].status == "removed"
    assert region(root, REGIONS[asset_id]) == before and private(root) == private_before

    assert wait_free(root) == all_free(root)  # the holder is gone: the same item now clears
    assert worker.process_asset(asset_id, root).status == "removed"


@pytest.mark.parametrize("mode", ["omnivoice-worker", "install"])
def test_a_holder_that_dies_frees_the_cleanup(copy, mode):
    root = copy
    with held_by_another_process(mode, root, kill=True):
        assert worker.process_asset("virtual_environment", root).status == "refused"
    assert wait_free(root) == all_free(root)
    assert worker.process_asset("virtual_environment", root).status == "removed"


def test_another_copy_s_gpu_guard_does_not_stop_this_copy_s_cleanup(copy, test_guard):
    """MachineGuard keeps every copy to one model on the GPU; it protects no file of this copy, so it is not taken."""
    root = copy
    with guard_held_by_another_copy(root, test_guard):
        assert a_conversion_starts(root, test_guard).startswith("REFUSED")  # the control: the guard really is held
        for asset_id in LEASED:
            assert worker.process_asset(asset_id, root).status == "removed", asset_id


def test_the_coordinator_never_takes_the_machine_guard():
    source = Path(worker.__file__).read_text(encoding="utf-8")
    assert "MachineGuard" not in source
    assert "from tts" not in source and "import tts" not in source  # no engine runtime at all
    assert not any(name in source for name in ("omnivoice_runtime", "runtime_support", "qwen3_runtime"))


# --------------------------------------------------------------------------- #
# D. Locks that cannot be checked: refused, nothing removed, nothing followed
# --------------------------------------------------------------------------- #
def _without(folder: Path) -> None:
    """The fixture keeps a private record in the setup lock folder; these cases need the folder itself replaced."""
    if folder.exists():
        for path in folder.iterdir():
            path.unlink()
        folder.rmdir()


def _setup_lock_is_a_folder(root: Path, tmp_path: Path, monkeypatch) -> None:
    (setup_lock_dir(root) / el.SETUP_LOCK).mkdir(parents=True)


def _omnivoice_engine_lock_is_a_folder(root: Path, tmp_path: Path, monkeypatch) -> None:
    (omnivoice_lock_dir(root) / el.ENGINE_LOCK).mkdir(parents=True)


def _setup_lock_folder_is_a_file(root: Path, tmp_path: Path, monkeypatch) -> None:
    _without(setup_lock_dir(root))
    write(setup_lock_dir(root), b"not a folder")


def _omnivoice_lock_folder_is_a_file(root: Path, tmp_path: Path, monkeypatch) -> None:
    write(omnivoice_lock_dir(root), b"not a folder")


def _locks_are_denied(root: Path, tmp_path: Path, monkeypatch) -> None:
    def denied(self):
        raise PermissionError(13, "Access is denied", str(self.path))
    monkeypatch.setattr(el.FileLock, "acquire", denied)


def _junction(folder: Path, tmp_path: Path) -> None:
    if os.name != "nt":
        pytest.skip("junctions are a Windows mechanism")
    _without(folder)
    elsewhere = tmp_path.parent / f"{tmp_path.name}-elsewhere"
    write(elsewhere / "keep.txt", b"outside")
    if not make_junction(folder, elsewhere):
        pytest.skip("cannot create a junction here")


UNCHECKABLE = {
    "setup.lock is a folder": _setup_lock_is_a_folder,
    "OmniVoice's engine.lock is a folder": _omnivoice_engine_lock_is_a_folder,
    "the setup lock folder is a file": _setup_lock_folder_is_a_file,
    "OmniVoice's lock folder is a file": _omnivoice_lock_folder_is_a_file,
    "the locks are denied": _locks_are_denied,
    "the setup lock folder is a junction out of the app": lambda r, t, m: _junction(setup_lock_dir(r), t),
    "OmniVoice's lock folder is a junction out of the app": lambda r, t, m: _junction(omnivoice_lock_dir(r), t),
}


@pytest.mark.parametrize("asset_id", LEASED)
@pytest.mark.parametrize("case", sorted(UNCHECKABLE))
def test_a_lock_that_cannot_be_checked_leaves_the_item_whole(copy, tmp_path, monkeypatch, case, asset_id):
    root = copy
    UNCHECKABLE[case](root, tmp_path, monkeypatch)
    before = region(root, REGIONS[asset_id])
    elsewhere = tmp_path.parent / f"{tmp_path.name}-elsewhere"

    outcome = worker.process_asset(asset_id, root)

    # v0.9.0 P01-C: one set of words on every platform (the former Mac text).
    assert (outcome.status, outcome.bytes_freed, outcome.message) == ("refused", 0, mnt.engine_uncheckable_problem())
    assert outcome.message == mnt.ENGINE_UNCHECKABLE_PROBLEM
    assert region(root, REGIONS[asset_id]) == before
    if elsewhere.exists():
        assert sorted(p.name for p in elsewhere.iterdir()) == ["keep.txt"]  # nothing created through the junction
    assert worker.process_asset("application_logs", root).status == "removed"  # the unrelated item is unaffected


# --------------------------------------------------------------------------- #
# E. What is held in .venv: an earlier version's nested engine (OmniVoice's, or a Qwen3 one left behind) healthy /
#    damaged / partial, legacy-only, both, unexpected entries; and the engine beside .venv, which the item never reaches
# --------------------------------------------------------------------------- #
#: Where earlier versions put voice engines, named literally: v0.9.0 P02-A retired every name the app had for them, and
#: Clear Downloaded Data must still never reach into, or remove, what is there (owner data).
# v0.9.0 P03-C: held inside the environment the item names, env/.venv.
NESTED_OMNIVOICE, NESTED_QWEN3 = "env/.venv/engines/omnivoice", "env/.venv/engines/qwen3"
LEGACY_OMNIVOICE, LEGACY_QWEN3 = ".venv-omnivoice", ".venv-qwen3"
NESTED = {"OmniVoice": NESTED_OMNIVOICE, "a leftover Qwen3": NESTED_QWEN3}


def _install_nested(root: Path, nested: str) -> Path:
    """What v0.7.0 P04C to v0.8.1 left inside ``.venv``: an engine ``python -m venv`` built there, with a package."""
    child = make_engine(root.joinpath(*nested.split("/")), root.parent / f"{root.name}-base")
    write(child / "Lib" / "site-packages" / "torch" / "weights.bin", b"t" * 300)
    return child


def _no_cfg(child: Path) -> None:
    (child / "pyvenv.cfg").unlink()


def _moved(child: Path) -> None:
    cfg = child / "pyvenv.cfg"
    cfg.write_text(cfg.read_text(encoding="utf-8").replace(str(child), str(child.parent / "elsewhere")),
                   encoding="utf-8")


def _base_changed(child: Path) -> None:
    home = vl.read_pyvenv_cfg(child)["home"]
    (Path(home) / "python.exe").write_bytes(b"another interpreter")


def _half_made(child: Path) -> None:
    for path in sorted(child.rglob("*"), reverse=True):
        path.unlink() if path.is_file() else path.rmdir()
    write(child / "Lib" / "half.py", b"x")


DAMAGES = {"has no pyvenv.cfg": _no_cfg, "was created elsewhere and moved": _moved,
           "was built from a Python that has changed": _base_changed, "was being created when it stopped": _half_made}


@pytest.mark.parametrize("damage", ["healthy", *DAMAGES])
@pytest.mark.parametrize("engine", sorted(NESTED))
def test_a_held_engine_in_any_state_is_never_removed_and_the_models_still_clear(copy, engine, damage):
    root = copy
    child = _install_nested(root, NESTED[engine])
    if damage != "healthy":
        DAMAGES[damage](child)
    held, venv_before = region(root, "env/.venv/engines/"), region(root, "env/.venv/")
    assert held

    outcome = worker.process_asset("virtual_environment", root)
    assert (outcome.status, outcome.message) == ("refused", mnt.HELD_ENVIRONMENT_PROBLEM)
    assert region(root, "env/.venv/") == venv_before

    assert worker.process_asset("downloaded_models", root).status == "removed"  # lease free: regenerable models go
    assert region(root, "env/.venv/") == venv_before  # the models item never reaches into the environment


def test_an_engine_left_half_made_by_a_killed_install_is_never_removed(copy):
    """An install of this copy killed part-way through building its engine beside ``.venv``: its lock is gone with it,
    and what it left is not part of the environment item."""
    root = copy
    with held_by_another_process("install", root, kill=True):
        write(root.joinpath(*vl.ENGINE_OMNIVOICE.split("/"), "Lib", "half.py"), b"x")
    assert wait_free(root) == all_free(root)
    before = region(root, "env/.venv-engines/")
    assert before
    outcome = worker.process_asset("virtual_environment", root)  # .venv holds nothing: cleared; the engine beside stays
    assert outcome.status == "removed" and region(root, "env/.venv-engines/") == before


@pytest.mark.parametrize("legacy", [LEGACY_OMNIVOICE, LEGACY_QWEN3])
def test_with_only_a_legacy_engine_the_environment_clears_and_the_legacy_engine_is_untouched(copy, legacy):
    root = copy
    make_engine(root / legacy, root.parent / f"{root.name}-base")
    write(root / legacy / "Lib" / "site-packages" / "torch.bin", b"t" * 300)
    before = region(root, f"{legacy}/")
    assert before

    assert worker.process_asset("virtual_environment", root).status == "removed"
    assert not os.path.lexists(root / "env" / ".venv") and region(root, f"{legacy}/") == before


def test_with_both_engines_present_neither_is_removed(copy):
    root = copy
    make_engine(root / LEGACY_OMNIVOICE, root.parent / f"{root.name}-base")
    _install_nested(root, NESTED_OMNIVOICE)
    before = {**region(root, "env/.venv/"), **region(root, f"{LEGACY_OMNIVOICE}/")}
    assert worker.process_asset("virtual_environment", root).status == "refused"
    assert {**region(root, "env/.venv/"), **region(root, f"{LEGACY_OMNIVOICE}/")} == before


def _own_engine_as_uv_builds_it_here(root: Path, monkeypatch) -> Path:
    """OmniVoice's engine beside ``.venv`` the way uv builds it on *this* system, recorded as this copy's own:
    ``identity_problem`` judges the interpreter by the host's layout (v0.9.0 P03-D-R1)."""
    make_managed_python(root, monkeypatch, sys.platform)
    make_engine_project(root, "omnivoice")
    env = make_uv_engine(engine_env.env_dir(root, "omnivoice"), root, sys.platform)
    record_engine(root, "omnivoice")
    return env


def _link_target(path: Path):
    """Where *path* leads when it is a link, else None: ``snapshot`` reads through links, so it cannot say."""
    return os.readlink(path) if path.is_symlink() else None


def test_the_engine_beside_the_environment_is_never_reached_and_stays_in_use(copy, monkeypatch):
    """v0.8.2 Phase 5A: ``.venv-engines/<engine>`` is not part of the environment item; clearing ``.venv`` (the app's
    own dependencies) leaves it byte-identical and still this copy's own engine."""
    root = copy
    _own_engine_as_uv_builds_it_here(root, monkeypatch)
    python = engine_env.env_python(root, "omnivoice")
    link = _link_target(python)
    assert (link is None) == (sys.platform == "win32")  # a launcher file on Windows, uv's link elsewhere
    engine = region(root, "env/.venv-engines/")
    assert engine and engine_env.identity_problem(root, "omnivoice") == ""
    assert worker.process_asset("virtual_environment", root).status == "removed" and not os.path.lexists(root / "env" / ".venv")
    assert region(root, "env/.venv-engines/") == engine and engine_env.identity_problem(root, "omnivoice") == ""
    assert _link_target(python) == link


def test_that_engine_is_refused_on_a_foreign_or_redirected_interpreter(copy, tmp_path, monkeypatch):
    """The controls for the test above: the same recorded engine is this copy's own only while it runs on this copy's
    managed Python, reached through nothing that leads elsewhere."""
    root = copy
    env = _own_engine_as_uv_builds_it_here(root, monkeypatch)
    other = tmp_path / "other-copy"  # another copy of the app with its own managed Python of the same build
    make_managed_python(other, monkeypatch, sys.platform)
    python, cfg = engine_env.env_python(root, "omnivoice"), env / "pyvenv.cfg"
    own_cfg = cfg.read_text(encoding="utf-8")
    assert engine_env.identity_problem(root, "omnivoice") == ""

    # Foreign: pyvenv.cfg names the other copy's Python.
    theirs = uv_runner.managed_venv_home(other)
    cfg.write_text(own_cfg.replace(str(uv_runner.managed_venv_home(root)), str(theirs)), encoding="utf-8")
    problem = engine_env.identity_problem(root, "omnivoice")
    assert problem.startswith(f"it runs on {theirs}, not on this copy's managed Python"), problem
    cfg.write_text(own_cfg, encoding="utf-8")

    # Redirected: uv's interpreter link leads to the other copy's Python (Windows has a launcher file, not a link).
    if sys.platform != "win32":
        python.unlink()
        python.symlink_to(uv_runner.managed_python(other))
        assert engine_env.identity_problem(root, "omnivoice") == \
            "its interpreter is a link that does not lead to this copy's own Python"
        python.unlink()
        python.symlink_to(uv_runner.managed_python(root))
    assert engine_env.identity_problem(root, "omnivoice") == ""

    # Redirected: the folder holding the interpreter is a link (a junction on Windows) out of the app.
    moved = tmp_path / "moved-interpreter-folder"
    python.parent.rename(moved)
    assert make_junction(python.parent, moved)
    assert engine_env.identity_problem(root, "omnivoice") == "its interpreter is reached through a link"


def _plant(root: Path, tmp_path: Path, kind: str) -> None:
    engines = root / "env" / ".venv" / "engines"
    if kind == "another engine":
        write(engines / "other" / "pyvenv.cfg", b"home = x\n")
    elif kind == "a stray file":
        write(engines / "notes.txt", b"x")
    elif kind == "engines is a file":
        write(engines, b"x")
    elif kind == "engines is a junction":
        if os.name != "nt":
            pytest.skip("junctions are a Windows mechanism")
        elsewhere = tmp_path.parent / f"{tmp_path.name}-elsewhere"
        write(elsewhere / "keep.txt", b"outside")
        if not make_junction(engines, elsewhere):
            pytest.skip("cannot create a junction here")


@pytest.mark.parametrize("kind", ["another engine", "a stray file", "engines is a file", "engines is a junction"])
def test_anything_unexpected_under_engines_stops_the_removal(copy, tmp_path, kind):
    root = copy
    _plant(root, tmp_path, kind)
    before = region(root, "env/.venv/")
    outcome = worker.process_asset("virtual_environment", root)
    assert (outcome.status, outcome.message) == ("refused", mnt.HELD_ENVIRONMENT_PROBLEM)
    assert region(root, "env/.venv/") == before
    elsewhere = tmp_path.parent / f"{tmp_path.name}-elsewhere"
    if elsewhere.exists():
        assert sorted(p.name for p in elsewhere.iterdir()) == ["keep.txt"]


def test_an_empty_engines_folder_does_not_stop_it(copy):
    root = copy
    (root / "env" / ".venv" / "engines").mkdir()
    assert worker.process_asset("virtual_environment", root).status == "removed"


# --------------------------------------------------------------------------- #
# F. Links and escapes, under the lease
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(os.name != "nt", reason="junctions are a Windows mechanism")
@pytest.mark.parametrize("where", ["env/.venv", "files/runtime-data/models"])
def test_a_leased_item_that_is_a_junction_out_of_the_app_is_refused_and_not_followed(copy, tmp_path, where):
    root = copy
    target = root.joinpath(*where.split("/"))
    asset_id = "virtual_environment" if where == "env/.venv" else "downloaded_models"
    for path in sorted(target.rglob("*"), reverse=True):
        path.unlink() if path.is_file() else path.rmdir()
    target.rmdir()
    elsewhere = tmp_path.parent / f"{tmp_path.name}-elsewhere"
    write(elsewhere / "keep.txt", b"outside")
    if not make_junction(target, elsewhere):
        pytest.skip("cannot create a junction here")
    outcome = worker.process_asset(asset_id, root)
    assert outcome.status == "refused" and "link" in outcome.message
    assert (elsewhere / "keep.txt").read_bytes() == b"outside"
    assert lease_free(root) == all_free(root)


@pytest.mark.skipif(os.name != "nt", reason="junctions are a Windows mechanism")
def test_a_junction_inside_the_environment_is_removed_as_a_link_only(copy, tmp_path):
    root = copy
    elsewhere = tmp_path.parent / f"{tmp_path.name}-elsewhere"
    write(elsewhere / "keep.txt", b"outside")
    if not make_junction(root / "env" / ".venv" / "Lib" / "linked", elsewhere):
        pytest.skip("cannot create a junction here")
    assert worker.process_asset("virtual_environment", root).status == "removed"
    assert not os.path.lexists(root / "env" / ".venv") and (elsewhere / "keep.txt").read_bytes() == b"outside"


# --------------------------------------------------------------------------- #
# G. Interrupted cleanup, honest outcomes, and a real coordinator process
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(os.name != "nt", reason="an open handle only blocks deletion on Windows")
def test_an_interrupted_removal_reports_failure_releases_the_lease_and_a_second_run_finishes(copy):
    root = copy
    locked = root / "env" / ".venv" / "Lib" / "site-packages" / "app_package.py"
    with open(locked, "rb"):
        first = worker.process_asset("virtual_environment", root)
        assert lease_free(root) == all_free(root)
    assert first.status == "failed" and "app_package.py" in first.message
    second = worker.process_asset("virtual_environment", root)
    assert second.status == "removed" and not os.path.lexists(root / "env" / ".venv")


def test_a_removal_that_crashes_still_releases_the_lease(copy, monkeypatch):
    root = copy

    def crash(target):
        raise RuntimeError("stopped part-way")

    monkeypatch.setattr(worker, "remove_directory_tree", crash)
    with pytest.raises(RuntimeError):
        worker.process_asset("virtual_environment", root)
    assert lease_free(root) == all_free(root)


def test_a_refused_item_reads_as_left_alone_in_the_result_the_user_sees(copy):
    root = copy
    with held_by_another_process("omnivoice-conversion", root):
        request = scheduled(root, ("downloaded_models",))
        result = worker.run(root, request.request_id, wait=exits_immediately)
    body = mnt.result_body(result)
    assert mnt.result_heading(result) == mnt.RESULT_HEADING_PARTIAL
    assert "Left alone for safety" in body and el.OMNIVOICE_BUSY_MESSAGES[el.INFERENCE_LOCK] in body
    assert mnt.RESULT_RECOVERY_LINE in body


def test_a_real_coordinator_process_refuses_under_a_busy_install_and_clears_once_it_is_over(tmp_path):
    """The coordinator as shipped: a base interpreter, its own copied modules, a real install lock held elsewhere."""
    root = disposable_copy(tmp_path)
    python = base_python(root)
    script = root / "src" / "act" / "runtime" / "maintenance" / "cleanup_worker.py"
    models_before = region(root, "files/runtime-data/models/")

    def run_coordinator(ids):
        request = mnt.build_request(ids, process_id=_dead_pid())
        state.store_request(request, root)
        finished = subprocess.run([str(python), str(script), "--run", "--request-id", request.request_id],
                                  capture_output=True, text=True, timeout=180, cwd=str(tmp_path))
        assert finished.returncode == 0, finished.stderr
        return outcomes_by_id(state.load_result(root))

    with held_by_another_process("install", root):
        outcomes = run_coordinator(("downloaded_models", "application_logs"))
    assert outcomes["downloaded_models"].status == "refused"
    assert outcomes["downloaded_models"].message == mnt.engine_in_use_problem(el.SETUP_BUSY_MESSAGES[el.SETUP_LOCK])
    assert outcomes["application_logs"].status == "removed"
    assert region(root, "files/runtime-data/models/") == models_before

    assert wait_free(root) == all_free(root)
    assert run_coordinator(("downloaded_models",))["downloaded_models"].status == "removed"
    assert region(root, "files/runtime-data/models/") == {}


# --------------------------------------------------------------------------- #
# H. Wording: rebuilding the app's dependencies is not removing a voice engine
# --------------------------------------------------------------------------- #
def test_the_environment_item_says_it_rebuilds_only_the_app_s_own_dependencies():
    # v0.9.0 P01-C: it names the separately installed voice engines (no longer Qwen3); since P01-E on every platform
    # (a Mac's own words, macOS P4C, named OmniVoice alone).
    item = mnt.asset("virtual_environment")
    for text in (item.consequence, item.effect_line):
        assert "app's own dependencies" in text and "separately installed voice engines are not part of this item" in text
        assert "Qwen3" not in text and "Chatterbox" not in text
    assert "never removed with it" in item.effect_line
    assert mnt.asset("virtual_environment") in mnt.CATALOG


def test_the_refusals_say_nothing_was_removed_and_what_to_do():
    for sentence in (*el.SETUP_BUSY_MESSAGES.values(), *el.OMNIVOICE_BUSY_MESSAGES.values()):
        text = mnt.engine_in_use_problem(sentence)
        assert text.startswith(sentence) and "nothing in it was removed" in text
        assert "clear this item again" in text
    assert "could not check" in mnt.ENGINE_UNCHECKABLE_PROBLEM
    assert "Nothing in it was removed" in mnt.ENGINE_UNCHECKABLE_PROBLEM
    for text in (mnt.ENGINE_IN_USE_SUFFIX, mnt.ENGINE_UNCHECKABLE_PROBLEM):
        assert ":\\" not in text and "/" not in text  # no path in front of a user


def test_no_test_here_points_the_coordinator_at_the_real_repository():
    import ast

    tree = ast.parse(Path(__file__).read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Name) and n.id == "REPO_ROOT" for n in ast.walk(tree))
