"""OmniVoice's environment layout: ``.venv-engines/omnivoice``, its one place since v0.8.2 Phase 5B.

v0.8.2 Phase 5B (approved A1) put the engine beside the app's ``.venv``, built by uv from the engine's own locked
project on this copy's managed CPython. Before it, v0.8.0-v0.8.1 held the engine INSIDE ``.venv``
(``.venv/engines/omnivoice``, beside ``.venv/engines/qwen3``) and the first v0.8.0 builds beside it, as
``.venv-omnivoice``. v0.9.0 P02-A (owner decision D-90-2, the fresh-install policy) retired every migration from those
places: this version never uses, adopts, moves, retires or deletes an earlier version's engine, and never replaces an
app environment that holds one. This module is the deterministic matrix for that layout:

* **the path contract** -- one place every install goes and the only one ever used, built there by uv (never moved
  there), independent of the app's own environment; its receipt is its own file and version, bound to its own folder
  (and to the lock);
* **earlier versions' engines** -- owner data: never a runtime target, never adopted or proved, never moved or
  deleted, whatever their receipts say; an install beside them builds the engine in its own place and leaves them, and
  their receipts, byte-identical;
* **the parent's repair** -- an app environment that holds anything under ``engines/`` is never replaced, set aside or
  deleted; an interrupted earlier repair with such folders in either environment is left exactly as it is; and a
  repair is refused while the OmniVoice engine is in use or being installed;
* **independent repairs** -- repairing the engine changes nothing of another engine's environment, of an owner's
  leftovers, or of the app's own packages;
* **no false readiness** -- a stale, copied or foreign receipt, an environment uv did not build on this copy's own
  Python, a changed managed Python, a missing interpreter, a wrong package or a failed proof never make it ready.

Nothing here reaches the internet, runs uv or pip, creates a real environment or loads a model: the installer's world is
the loopback sandbox of ``test_omnivoice_setup`` and the parent's transaction is the disposable one of
``test_venv_recovery``. Every test is refused, at the write itself, any write to the real installation.
"""

from __future__ import annotations

import contextlib
import json
import os
import shutil
import subprocess
import sys
import textwrap
import threading
from pathlib import Path

import pytest

from act.runtime.bootstrap import common, ownership, base_env, repair, first_run
from act.runtime.env import engine_env
from act.runtime.env import leases as el
from act.runtime.setup import protocol as proto
from act.runtime.env import venv_layout
from act.features.tts.engines.omnivoice import runtime as ov
from act.features.tts.engines.omnivoice import setup as ovs
from act.features.tts.engines.omnivoice import worker as ow
from act.runtime.setup import planner as osu
from act.runtime import support as runtime_support
from test_omnivoice_setup import (EARLIER_PLACES, ENGINE, MODEL, MODEL_FILES, OV, PINS, WHEEL_BYTES,  # noqa: F401
                                  FakeGuard, FakeRunner, Omni, make_env, omni, write_earlier_receipt)
from test_omnivoice_synth import DLL_193, NETWORK_AT_IMPORT, PAGING_1455, SAC_4551, run_stack_worker
from test_optional_tts_setup import (component, fig, probes_are_explicit, sandbox, tiny_assets, tripwire,  # noqa: F401
                                     unit, world)
# The parent-repair layout these tests plant is an earlier version's: v0.7.0-v0.8.1 held voice engines inside .venv
# (.venv/engines/omnivoice and .venv/engines/qwen3). v0.9.0 P02-A never replaces an environment that holds anything
# under engines/, so a planted child is owner data a repair must leave exactly where it is.
from test_venv_recovery import (_Log, _existing_venv, _live_txn, _probe, _protected,  # noqa: F401
                                _protected_after, _reconcile_spy, _seed_interpreter, _successful_repair_fakes, _tree,
                                env)
import source_probe  # noqa: E402

pytestmark = pytest.mark.usefixtures("production_writes_refused")

SCRIPTS = Path(common.SOURCE_ROOT)
NESTED = ("engines", "omnivoice")
QWEN3 = ("engines", "qwen3")
MODEL_PATHS = [f"/k2-fsa/OmniVoice/resolve/{'c' * 40}/{name}" for name in MODEL_FILES]


@pytest.fixture(autouse=True)
def a_gpu(monkeypatch):
    """This computer has the GPU OmniVoice needs, so a voice's answer is about the environment and the model -- never
    "there is no graphics card", which would make every "not available" assertion here pass for the wrong reason."""
    monkeypatch.setattr(ov, "detect_gpu", lambda: runtime_support.GpuInfo("RTX Test", 12000))


# --------------------------------------------------------------------------- #
# Helpers: an earlier version's engine, a planted child engine
# --------------------------------------------------------------------------- #
def make_earlier(omni, place: str = ".venv-omnivoice", *, pins=PINS, receipt=True) -> Path:
    """An engine an earlier version left at *place* (one of ``EARLIER_PLACES``), proved by its own receipt, with a
    package of its own to show it is whole."""
    folder = omni.earlier(place, pins, receipt=receipt)
    (folder / "Lib" / "site-packages" / "omnivoice").mkdir(parents=True, exist_ok=True)
    (folder / "Lib" / "site-packages" / "omnivoice" / "weights.bin").write_bytes(b"earlier engine " * 512)
    return folder


def earlier_receipts() -> dict[str, bytes]:
    """Every earlier version's receipt beside the model, by file name, as bytes."""
    return {name: (ov.runtime_dir() / name).read_bytes() for name, _version in EARLIER_PLACES.values()
            if (ov.runtime_dir() / name).is_file()}


def set_aside(omni) -> list[Path]:
    """What the set-aside folder earlier versions used holds: v0.9.0 P02-C never moves anything there."""
    root = ov.runtime_dir() / "set-aside"
    return sorted(root.iterdir()) if root.is_dir() else []


def plant(parent: Path, parts: tuple[str, ...], marker: str) -> dict[str, str]:
    """A held child environment's worth of identifiable files under ``parent/engines/<name>``. Returns their hashes."""
    child = parent.joinpath(*parts)
    (child / "Lib" / "site-packages" / "torch").mkdir(parents=True)
    (child / "Scripts").mkdir()
    (child / "pyvenv.cfg").write_text("home = C:/base\ninclude-system-site-packages = false\n", encoding="utf-8")
    (child / "Scripts" / "python.exe").write_bytes(b"child interpreter " + marker.encode())
    (child / "Lib" / "site-packages" / "torch" / "weights.bin").write_bytes(marker.encode() * 4096)
    return _tree(child)


def both_engines(parent: Path) -> tuple[dict, dict]:
    return plant(parent, QWEN3, "qwen3"), plant(parent, NESTED, "omnivoice")


def engines_of(parent: Path) -> tuple[dict, dict]:
    return _tree(parent.joinpath(*QWEN3)), _tree(parent.joinpath(*NESTED))


_HOLDER = textwrap.dedent("""
    import sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    from act.runtime.env import leases as el
    lock = el.FileLock(Path(sys.argv[2]))
    Path(sys.argv[2]).parent.mkdir(parents=True, exist_ok=True)
    assert lock.acquire()
    print("READY", flush=True)
    sys.stdin.readline()
""")


@contextlib.contextmanager
def held_elsewhere(path: Path):
    """A real operating-system lock on *path*, held by another process (a conversion, a worker, an installer)."""
    proc = subprocess.Popen([sys.executable, "-I", "-B", "-c", _HOLDER, str(SCRIPTS), str(path)], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        line = proc.stdout.readline().strip()
        assert line == "READY", (line, proc.stderr.read() if proc.poll() is not None else "")
        yield proc
    finally:
        with contextlib.suppress(OSError):
            proc.stdin.close()
        proc.wait(timeout=60)


# =========================================================================== #
# 1. The path contract
# =========================================================================== #
def test_the_engine_has_one_place_of_its_own_and_an_earlier_version_s_engine_is_never_used(omni):
    """v0.9.0 P02-A: ``.venv-engines/omnivoice`` is the only place OmniVoice ever runs from. An earlier version's
    engine -- nested in ``.venv`` or beside it -- is never a runtime target, however perfect its receipt; the names the
    app had for those places went with the migration."""
    assert venv_layout.ENGINE_OMNIVOICE == "env/.venv-engines/omnivoice"  # v0.9.0 P03-C: under env/
    for name in ("NESTED_OMNIVOICE", "LEGACY_OMNIVOICE", "NESTED_QWEN3", "LEGACY_QWEN3", "ENGINE_QWEN3",
                 "omnivoice_layouts"):
        assert not hasattr(venv_layout, name), name
    for name in ("nested_venv_dir", "legacy_venv_dir", "assess_legacy", "read_nested_receipt", "read_legacy_receipt",
                 "write_nested_receipt", "nested_receipt_path", "legacy_receipt_path", "wheel_cache_dir"):
        assert not hasattr(ov, name), name
    for name in ("retire_nested", "retire_legacy", "discard_wheels"):
        assert not hasattr(ovs, name), name
    engine = omni.root / "env" / ".venv-engines" / "omnivoice"
    assert ov.engine_venv_dir() == engine and ov.parent_venv_dir() == omni.root / "env" / ".venv"
    assert not venv_layout.is_within(ov.parent_venv_dir(), engine), "beside the app's environment, never inside it"
    assert ov.venv_dir() == engine, "nothing installed: the one place every install goes"
    for place in EARLIER_PLACES:
        make_earlier(omni, place)
    omni.model()
    assert ov.venv_dir() == engine and ov.venv_python() == venv_layout.interpreter(engine)
    assert ov.assess_engine() == ov.EngineAssessment(ov.ENGINE_ABSENT, ov.NOT_INSTALLED_MESSAGE)
    assert ov.environment_status()[0] is False and ov.voice_availability("omnivoice-male-1")[0] is False
    omni.env()
    omni.receipt(ov.STAGE_CREATED)
    assert ov.venv_dir() == engine and ov.assess_engine().state == ov.ENGINE_INCOMPLETE
    omni.receipt()
    assert ov.assess_engine() == ov.EngineAssessment(ov.ENGINE_READY, "ok") and ov.venv_dir() == engine
    assert ov.reject_ready_engine("ImportError: x") and ov.venv_dir() == engine, \
        "once installed it stays the one in use: a damaged engine is never hidden behind an older one"


def test_the_engine_s_receipt_is_its_own_file_and_version_and_an_earlier_one_is_never_read_or_rewritten(omni):
    assert ov.receipt_path().parent == ov.runtime_dir()
    assert ov.receipt_path().name not in {name for name, _version in EARLIER_PLACES.values()}
    assert ov.RECEIPT_VERSION not in {version for _name, version in EARLIER_PLACES.values()}
    for folder in (ov.parent_venv_dir(), ov.engine_venv_dir()):
        assert not venv_layout.is_within(folder, ov.receipt_path())
    for place in EARLIER_PLACES:
        write_earlier_receipt(omni.root.joinpath(*place.split("/")), place)
    earlier = earlier_receipts()
    assert len(earlier) == 2 and ov.read_receipt() == {}
    omni.env()
    written = omni.receipt()
    assert written["version"] == ov.RECEIPT_VERSION and venv_layout.same_path(written["path"], ov.engine_venv_dir())
    assert written["lock"] == ov.lock_identity()
    assert earlier_receipts() == earlier, "an earlier version's receipt is never read, rewritten or removed"


def test_a_fresh_install_builds_the_engine_with_uv_at_its_final_place_beside_the_app_s_environment(omni):
    """A. Nothing here at all: the environment is created where it will run, on the managed CPython, never inside the
    app's own environment and never moved."""
    code, result = omni.install()
    assert result["state"] == proto.SUCCEEDED and result["verified"] == [OV], result
    engine = ov.engine_venv_dir()
    assert omni.runner.kinds() == ["venv", "sync", "probe"]
    venv, sync = omni.runner.commands[:2]
    assert venv == [str(c) for c in engine_env.venv_command(omni.root, ov.ENGINE_KEY)]
    assert venv_layout.same_path(venv[2], engine) and "--python" in venv and "--no-python-downloads" in venv
    assert sync == [str(c) for c in engine_env.sync_command(omni.root, ov.ENGINE_KEY)]
    assert engine_env.identity_problem(omni.root, ov.ENGINE_KEY) == "", "uv's environment on this copy's own CPython"
    assert not venv_layout.is_within(ov.parent_venv_dir(), venv_layout.read_pyvenv_cfg(engine)["home"])
    job = omni.runner.probe_jobs[0]
    assert venv_layout.same_path(job["environment"], engine)
    assert [Path(p) for p in job["foreign"]] == [omni.root / "env" / ".venv",
                                                  omni.root / "env" / ".venv-engines" / "kokoro"]
    receipt = ov.read_receipt()
    assert receipt["stage"] == ov.STAGE_INSTALLED and venv_layout.same_path(receipt["path"], engine)
    assert venv_layout.held_entries(ov.parent_venv_dir()) == (), "nothing is held inside the app's environment"
    assert not os.path.lexists(omni.root / ".venv-omnivoice") and set_aside(omni) == []


@pytest.mark.parametrize("problem", ["no parent", "pending repair"])
def test_the_engine_does_not_depend_on_the_app_s_own_environment(omni, problem):
    """The engine is independent of ``.venv`` (approved A1): a missing app environment, or one whose repair did not
    finish, neither blocks nor touches it (the shared install lock keeps a repair and an install apart)."""
    if problem == "no parent":
        (ov.parent_venv_dir() / "pyvenv.cfg").unlink()
    else:
        (omni.root / "env" / ".venv.replaced").mkdir()
    assert ovs.build_problem() == ""
    code, result = omni.install()
    assert result["state"] == proto.SUCCEEDED, result
    assert not (omni.root / "env" / ".venv" / "engines").exists() and ov.environment_status() == (True, "ok")


@pytest.mark.parametrize("missing, words", [
    ("lock", "package lock is missing"), ("uv", "package tool (uv)"), ("python", "package tool (uv)"),
])
def test_without_its_lock_uv_or_managed_python_nothing_is_downloaded_or_built(omni, monkeypatch, missing, words):
    from act.runtime.env import uv as uv_runner

    if missing == "lock":
        (ov.project_dir() / "uv.lock").unlink()
    elif missing == "uv":
        monkeypatch.setattr(uv_runner, "uv_problem", lambda root, platform=None: "uv is missing")
    else:
        uv_runner.managed_python(omni.root).unlink()
    assert words in ovs.build_problem()
    code, result = omni.install()
    if missing == "lock":  # without its lock the packages have no pinned source at all: the consent is refused
        assert result["state"] == proto.REFUSED and result["error"]["code"] == proto.SOURCE_UNPINNED, result
    else:
        assert result["state"] == proto.FAILED and words in result["error"]["message"], result
    assert omni.runner.commands == [] and omni.fetched() == [], "said before anything is downloaded or run"
    assert not os.path.lexists(ov.engine_venv_dir()) and ov.read_receipt() == {}


@pytest.mark.skipif(sys.platform != "win32", reason="a junction is the Windows link that needs no privilege")
@pytest.mark.parametrize("where", ["engines folder", "engine"])
def test_a_link_at_or_above_the_engine_s_place_is_unverified_and_nothing_is_built_through_it(omni, tmp_path, where):
    import _winapi

    outside = tmp_path / "outside"
    outside.mkdir()
    if where == "engines folder":
        # (the sandbox's Kokoro stand-in interpreter lives there since 5C, Chatterbox's from 5D until v0.9.0 P01-D: the
        # link replaces it)
        shutil.rmtree(omni.root / "env" / ".venv-engines", ignore_errors=True)
        _winapi.CreateJunction(str(outside), str(omni.root / "env" / ".venv-engines"))
    else:
        (omni.root / "env" / ".venv-engines").mkdir(exist_ok=True)
        _winapi.CreateJunction(str(outside), str(ov.engine_venv_dir()))
    assert ov.assess_engine().state == ov.ENGINE_UNVERIFIED and ov.assess_install().state == ov.ENGINE_UNVERIFIED
    data = omni.plan()
    assert component(data, OV)["readiness"] == proto.UNVERIFIED and data["acquire_units"] == []
    with pytest.raises(ovs.OmniVoiceSetupError):
        ovs.build_engine(runner=omni.runner, progress=lambda p: None, cancel_check=lambda: False)
    assert list(outside.iterdir()) == [] and omni.runner.commands == []


def test_a_copy_of_the_app_too_deep_for_the_engine_is_refused_for_this_component_alone(omni, monkeypatch):
    """``.venv-engines/omnivoice`` was exactly as long as the earlier ``.venv/engines/omnivoice``, so the depth measured
    there held for it. v0.9.0 P03-C puts it under ``env/``: four characters deeper, and the constants carry exactly
    those four on top of the measurement; v0.9.0 P03-D measured a fresh install there (native 140, file 173), so the
    same constants stand as measured."""
    assert len(venv_layout.ENGINE_OMNIVOICE) == len("env/") + len(".venv/engines/omnivoice")
    assert ov.DEEPEST_NATIVE_LIBRARY_CHARS >= 140 and ov.DEEPEST_FILE_CHARS >= 173  # measured at env/ in P03-D
    # v0.9.0 P05-A: the limits come from act.runtime.long_paths (250 for a native library loaded by its full path, 259 for
    # a file), the one calculation; this module keeps only the engine's own depths
    from act.runtime import long_paths as lp

    limits = lp.limits_from(ov.DEEPEST_NATIVE_LIBRARY_CHARS, ov.DEEPEST_FILE_CHARS)
    assert limits == lp.OMNIVOICE_LIMITS and (limits.default, limits.long_paths) == (79, 106)
    limit = limits.long_paths
    assert ov.install_depth_problem("C:\\" + "a" * (limit - 3), long_paths=True) == ""
    assert "OmniVoice needs" in ov.install_depth_problem("C:\\" + "a" * (limit - 2), long_paths=True)
    short = limits.default
    assert ov.install_depth_problem("C:\\" + "a" * (short - 3), long_paths=False) == ""
    assert ov.install_depth_problem("C:\\" + "a" * (short - 2), long_paths=False)
    monkeypatch.setattr(ov, "windows_long_paths_enabled", lambda: None)  # it could not be read: treated as off
    assert ov.install_depth_problem("C:\\" + "a" * (short - 2)) and not ov.install_depth_problem(
        "C:\\" + "a" * (short - 3))
    monkeypatch.setattr(ov, "windows_long_paths_enabled", lambda: True)
    assert ov.install_depth_problem("C:\\" + "a" * (short - 2)) == ""

    monkeypatch.setattr(ov, "install_depth_problem", lambda *a, **k: "too deep for OmniVoice")
    data = omni.plan()
    entry = component(data, OV)
    assert entry["readiness"] == proto.UNSUPPORTED and entry["reason"] == "too deep for OmniVoice"
    assert data["acquire_units"] == [] and ov.install_would_help() is False
    assert ov.assess_engine() == ov.EngineAssessment(ov.ENGINE_ABSENT, "too deep for OmniVoice")
    with pytest.raises(ovs.OmniVoiceSetupError, match="too deep"):
        ovs.build_engine(runner=omni.runner, progress=lambda p: None, cancel_check=lambda: False)
    assert omni.runner.commands == []
    omni.env()
    omni.model()
    omni.receipt()
    assert component(omni.plan(), OV)["readiness"] == proto.READY, "an engine that already works here is never refused"


# =========================================================================== #
# 2. Earlier versions' engines: owner data, never used, adopted, moved or deleted (v0.9.0 P02-A, D-90-2)
# =========================================================================== #
@pytest.mark.parametrize("place", list(EARLIER_PLACES), ids=["nested", "sibling"])
def test_an_install_beside_an_earlier_version_s_engine_builds_its_own_and_leaves_the_earlier_one_byte_identical(
        omni, place):
    """However perfect its receipt, an earlier version's engine is not this version's: the plan is an ordinary fresh
    install (a build, never an adoption or a move), the engine is built and proved in its own place with the model
    reused, and the earlier engine, its receipt and an earlier version's wheel cache are exactly as they were --
    nothing is set aside, retired or deleted, then or on a later launch."""
    earlier = make_earlier(omni, place)
    wheels = ov.runtime_dir() / "cache" / "wheels"
    wheels.mkdir(parents=True, exist_ok=True)
    (wheels / "omnivoice-0.2.1-py3-none-any.whl").write_bytes(b"an earlier version's wheel " * 64)
    (wheels / "record.json").write_text("{}", encoding="utf-8")
    omni.model()
    before, receipts, wheels_before = omni.tree(earlier), earlier_receipts(), omni.tree(wheels)
    parent_before = omni.tree(ov.parent_venv_dir())
    assert ov.assess_engine() == ov.EngineAssessment(ov.ENGINE_ABSENT, ov.NOT_INSTALLED_MESSAGE)

    data = omni.plan()
    entry, engine = component(data, OV), unit(data, ENGINE)
    assert (entry["readiness"], entry["consent_scope"]) == (proto.MISSING, proto.SCOPE_INSTALL)
    assert engine["note"].startswith(f"{len(ov.pinned_packages())} locked packages, downloaded and installed by uv")
    assert engine["note"].endswith(f"no package files are kept afterwards. {osu.engine_estimate_note()}".strip())
    assert "earlier" not in engine["note"] and engine["download"] == fig(WHEEL_BYTES, proto.APPROXIMATE)
    assert engine["disk"]["bytes"] > 0, "a build, not an adoption: the earlier engine is never taken over"
    assert unit(data, MODEL)["state"] == proto.READY

    code, result = omni.install(plan=data)
    assert result["state"] == proto.SUCCEEDED and result["verified"] == [OV], result
    assert omni.fetched() == [] and omni.runner.kinds() == ["venv", "sync", "probe"]
    assert venv_layout.same_path(omni.runner.commands[0][2], ov.engine_venv_dir())  # built there, not moved there
    assert ov.assess_engine().state == ov.ENGINE_READY
    assert omni.tree(earlier) == before and earlier_receipts() == receipts and omni.tree(wheels) == wheels_before
    assert omni.tree(ov.parent_venv_dir()) == parent_before and set_aside(omni) == []

    commands = len(omni.runner.commands)  # and afterwards: a relaunch plans, runs, moves and says nothing
    again = omni.plan()
    assert component(again, OV)["readiness"] == proto.READY and again["acquire_units"] == []
    assert unit(again, ENGINE)["note"] == "" and len(omni.runner.commands) == commands
    assert omni.tree(earlier) == before and set_aside(omni) == []


@pytest.mark.parametrize("failure", ["sync", "sync cancelled", "proof", "proof cancelled"])
def test_a_failed_or_cancelled_install_beside_earlier_engines_never_touches_them_or_claims_readiness(omni, failure):
    """Whatever stops the engine short of its proof, both earlier versions' engines and their receipts are exactly as
    they were, nothing claims readiness, and the safe retry builds the engine with them still untouched."""
    earlier = [make_earlier(omni, place) for place in EARLIER_PLACES]
    omni.model()
    before, receipts = [omni.tree(folder) for folder in earlier], earlier_receipts()
    cancel = threading.Event()
    if failure == "sync":
        omni.runner.fail_sync = True
    elif failure == "proof":
        omni.runner.probe_failure = ("gpu", "PyTorch reports no usable CUDA GPU")
    else:
        omni.runner.hang = failure.split()[0] if failure == "sync cancelled" else "probe"
        threading.Timer(0.3, cancel.set).start()
    shown = omni.plan()
    report = omni.acquirer().acquire(shown, osu.consent_for(shown), progress=lambda p: None,
                                     cancel_check=cancel.is_set)
    assert not report.completed
    assert [omni.tree(folder) for folder in earlier] == before and earlier_receipts() == receipts
    assert set_aside(omni) == []
    assert ov.environment_status()[0] is False and ov.read_receipt().get("stage") != ov.STAGE_INSTALLED
    assert ov.voice_availability("omnivoice-male-1")[0] is False
    if failure == "sync cancelled":
        assert ov.read_receipt()["stage"] == ov.STAGE_CREATED and ov.assess_engine().state == ov.ENGINE_INCOMPLETE
        assert ov.assess_engine().reason == ov.INCOMPLETE_MESSAGE and unit(omni.plan(), ENGINE)["note"].startswith(
            osu.UNFINISHED_NOTE)

    omni.runner.fail_sync, omni.runner.probe_failure, omni.runner.hang = False, None, None
    code, result = omni.install()  # the safe retry, under a fresh plan and consent
    assert result["state"] == proto.SUCCEEDED, result
    assert omni.fetched() == [] and ov.assess_engine().state == ov.ENGINE_READY
    assert [omni.tree(folder) for folder in earlier] == before and earlier_receipts() == receipts
    assert set_aside(omni) == []


def test_a_broken_engine_of_its_own_is_rebuilt_and_an_earlier_engine_beside_it_is_untouched(omni):
    """This copy's own engine is broken: it is said, never hidden, and its repair removes it and builds the engine
    again; the healthy earlier engine beside it is not named, used or touched. (A broken folder this copy did not make
    is refused instead: test_engine_ownership.)"""
    earlier = make_earlier(omni)
    omni.model()
    omni.env(pins=PINS[:2])  # a package is missing: not the pinned engine
    broken_before, earlier_before = omni.tree(ov.engine_venv_dir()), omni.tree(earlier)
    assessment = ov.assess_engine()
    assert assessment.state == ov.ENGINE_BROKEN and "1 missing" in assessment.reason
    assert ".venv-omnivoice" not in assessment.reason
    assert ov.environment_status()[0] is False and ov.voice_availability("omnivoice-male-1")[0] is False

    data = omni.plan()
    entry = component(data, OV)
    assert (entry["readiness"], entry["consent_scope"]) == (proto.DAMAGED, proto.SCOPE_REPAIR)
    code, result = omni.install(plan=data)
    assert result["state"] == proto.SUCCEEDED, result
    assert omni.fetched() == [] and ov.assess_engine().state == ov.ENGINE_READY
    assert set_aside(omni) == [] and omni.tree(ov.engine_venv_dir()) != broken_before
    assert omni.tree(earlier) == earlier_before


@pytest.mark.skipif(sys.platform != "win32", reason="a junction is the Windows link that needs no privilege")
@pytest.mark.parametrize("place", list(EARLIER_PLACES), ids=["nested", "sibling"])
def test_a_link_in_an_earlier_version_s_place_is_never_read_into_moved_or_mentioned(omni, tmp_path, place):
    import _winapi

    elsewhere = tmp_path / "somebody-elses"
    make_env(elsewhere, omni.base)
    before = omni.tree(elsewhere)
    link = omni.root.joinpath(*place.split("/"))
    link.parent.mkdir(parents=True, exist_ok=True)
    _winapi.CreateJunction(str(elsewhere), str(link))
    assert ov.assess_engine().reason == ov.NOT_INSTALLED_MESSAGE  # an ordinary fresh install, and no word about it
    code, result = omni.install()
    assert result["state"] == proto.SUCCEEDED, result
    assert venv_layout.is_link(link) and omni.tree(elsewhere) == before and set_aside(omni) == []


# =========================================================================== #
# 3. No false readiness
# =========================================================================== #
def test_a_copied_stale_or_foreign_receipt_never_vouches_for_the_engine(omni, tmp_path):
    """F. A receipt is for one folder, one file, one version and one lock; anything else is no receipt."""
    omni.env()
    omni.model()
    good = omni.receipt()
    assert ov.assess_engine().state == ov.ENGINE_READY

    def rewrite(**changes) -> None:
        ov.receipt_path().write_text(json.dumps({**good, **changes}), encoding="utf-8")

    other_app = tmp_path / "other-app" / "env" / ".venv-engines" / "omnivoice"
    for label, changes in (("another copy's path", {"path": str(other_app)}),
                           # v0.9.0 P03-C: this copy's own engine place before the move under env/
                           ("this copy's earlier place", {"path": str(omni.root / ".venv-engines" / "omnivoice")}),
                           ("an earlier nested path", {"path": str(omni.root / ".venv" / "engines" / "omnivoice")}),
                           ("an earlier version's receipt version", {"version": 2}),
                           ("the first builds' receipt version", {"version": 1}),
                           ("another schema", {"schema": "something-else"}),
                           ("another lock", {"lock": {**good["lock"], "uv_lock_sha256": "0" * 64}}),
                           ("no proof", {"probe_ok": False})):
        rewrite(**changes)
        assert ov.assess_engine().state == ov.ENGINE_UNCHECKED, label
        assert ov.environment_status()[0] is False, label
    rewrite()
    assert ov.assess_engine().state == ov.ENGINE_READY
    (ov.engine_venv_dir() / engine_env.RECEIPT_NAME).unlink()  # the environment's own receipt is part of it
    assert ov.assess_engine().state == ov.ENGINE_BROKEN and "installation receipt" in ov.assess_engine().reason
    omni.receipt()

    # an earlier version's receipt copied over this one proves nothing here (v0.9.0 P02-A: nor does one in its own file)
    for place, (name, _version) in EARLIER_PLACES.items():
        make_earlier(omni, place)
        ov.receipt_path().write_bytes((ov.runtime_dir() / name).read_bytes())
        assert ov.read_receipt() == {} and ov.assess_engine().state == ov.ENGINE_UNCHECKED, place
    omni.receipt()
    assert ov.assess_engine().state == ov.ENGINE_READY


@pytest.mark.parametrize("damage, words", [
    ("no pyvenv.cfg", "no readable pyvenv.cfg"),
    ("not isolated", "not isolated"),
    ("not uv", "not built by uv"),
    ("another python", "not on this copy's managed Python"),
    ("no interpreter", "its interpreter is missing"),
    ("managed python gone", "own Python is missing"),
    ("another build", "not the pinned build"),
])
def test_an_environment_that_is_not_this_copy_s_own_uv_engine_is_broken_whatever_its_receipt_says(
        omni, tmp_path, damage, words):
    """G / U. The receipt stays exactly as it was; the folder (or the Python under it) no longer is what it vouched
    for."""
    from act.runtime.env import uv as uv_runner

    engine = omni.env()
    omni.model()
    omni.receipt()
    assert ov.assess_engine().state == ov.ENGINE_READY
    config = engine / "pyvenv.cfg"
    text = config.read_text(encoding="utf-8")
    if damage == "no pyvenv.cfg":
        config.unlink()
    elif damage == "not isolated":
        config.write_text(text.replace("include-system-site-packages = false", "include-system-site-packages = true"),
                          encoding="utf-8")
    elif damage == "not uv":
        config.write_text("\n".join(line for line in text.splitlines() if not line.startswith("uv =")), encoding="utf-8")
    elif damage == "another python":
        config.write_text(text.replace(str(uv_runner.managed_venv_home(omni.root, "win32")), str(tmp_path / "py")),
                          encoding="utf-8")
    elif damage == "no interpreter":
        venv_layout.interpreter(engine).unlink()
    elif damage == "managed python gone":
        uv_runner.managed_python(omni.root).unlink()
    else:
        (uv_runner.managed_python_home(omni.root, "win32") / "BUILD").write_text("19990101", encoding="ascii")
    assessment = ov.assess_engine()
    assert assessment.state == ov.ENGINE_BROKEN and words in assessment.reason, assessment
    assert ov.environment_status()[0] is False and ov.voice_availability("omnivoice-male-1")[0] is False
    entry = component(omni.plan(), OV)
    assert (entry["readiness"], entry["consent_scope"]) in (
        (proto.DAMAGED, proto.SCOPE_REPAIR), (proto.UNSUPPORTED, None))


def test_a_wrong_package_version_is_broken_and_a_failed_import_proof_is_recorded_as_rejected(omni):
    """V. Neither a listing that is not the pinned set nor an engine whose packages do not import is ever ready."""
    omni.env(pins=(("omnivoice", "0.2.1"), ("torch", "2.10.0"), ("huggingface-hub", "1.7.2")))
    omni.model()
    omni.receipt()
    assessment = ov.assess_engine()
    assert assessment.state == ov.ENGINE_BROKEN and "1 at another version: torch" in assessment.reason
    ov.clear_receipt()
    shutil.rmtree(ov.engine_venv_dir())
    omni.env()  # the pinned set, unrecorded: the RECORD check and the proof decide
    omni.runner.probe_failure = ("import", "ImportError: DLL load failed while importing _C")
    code, result = omni.install()
    assert result["state"] == proto.FAILED and ov.read_receipt()["stage"] == ov.STAGE_REJECTED
    assert ov.assess_engine().state == ov.ENGINE_BROKEN and "checked and does not work" in ov.assess_engine().reason
    assert component(omni.plan(), OV)["consent_scope"] == proto.SCOPE_REPAIR


def test_the_model_without_the_environment_and_the_environment_without_the_model_are_each_said_and_fixed_alone(omni):
    """W / X. Each half is judged on its own, and only the missing half is acquired."""
    omni.model()  # W: the model is here and verified, the environment is not
    assert ov.model_status() == (True, "ok") and ov.voice_availability("omnivoice-male-1") == (
        False, ov.NOT_INSTALLED_MESSAGE)
    data = omni.plan()
    assert unit(data, MODEL)["state"] == proto.READY and unit(data, ENGINE)["state"] == proto.MISSING
    code, result = omni.install(plan=data)
    assert result["state"] == proto.SUCCEEDED and omni.fetched() == [], "the packages only, through uv"
    assert omni.runner.kinds() == ["venv", "sync", "probe"]
    assert ov.voice_availability("omnivoice-male-1") == (True, "ok")

    shutil.rmtree(ov.model_dir())  # X: the environment is ready, the model is gone
    ok, reason = ov.voice_availability("omnivoice-male-1")
    assert ok is False and "model" in reason and ov.assess_engine().state == ov.ENGINE_READY
    data = omni.plan()
    assert unit(data, ENGINE)["state"] == proto.READY and unit(data, MODEL)["state"] == proto.MISSING
    before, commands = len(omni.hub.requests), len(omni.runner.commands)
    receipt = ov.receipt_path().read_bytes()
    code, result = omni.install(plan=data)
    assert result["state"] == proto.SUCCEEDED, result
    assert sorted(r["path"] for r in omni.hub.requests[before:]) == sorted(MODEL_PATHS), "the model only"
    assert omni.runner.kinds()[commands:] == ["probe"], "the engine is proved again, never rebuilt"
    assert ov.receipt_path().read_bytes() == receipt, "and its receipts are not rewritten"

    (ov.model_dir() / "config.json").write_bytes(b'{"model": 2}')  # X: corrupt, same size
    assert ov.voice_availability("omnivoice-male-1")[0] is False
    entry = component(omni.plan(), OV)
    assert (entry["readiness"], entry["consent_scope"]) == (proto.DAMAGED, proto.SCOPE_REPAIR)


def test_deleting_the_app_s_environment_leaves_the_engine_ready_and_a_deleted_engine_s_receipt_authorises_nothing(omni):
    """Y. ``.venv`` deleted: the engine beside it is not lost (approved A1). The engine deleted: the receipt that survives
    outside it is just a file, and installing builds it again with the model reused."""
    from act.runtime.env import kokoro_env

    omni.install()
    # Another engine beside .venv as well (Kokoro's, v0.8.2 Phase 5C; until v0.9.0 P01-C this was Qwen3's, Phase 5A)
    other = kokoro_env.python(omni.root)
    other_before = other.read_bytes()
    assert ov.environment_status() == (True, "ok")
    shutil.rmtree(ov.parent_venv_dir())
    assert ov.environment_status() == (True, "ok") and other.read_bytes() == other_before
    assert ov.voice_availability("omnivoice-male-1") == (True, "ok")

    stale = ov.receipt_path().read_bytes()
    shutil.rmtree(ov.engine_venv_dir())
    assert ov.receipt_path().read_bytes() == stale and ov.read_receipt()["stage"] == ov.STAGE_INSTALLED
    assert ov.assess_engine() == ov.EngineAssessment(ov.ENGINE_ABSENT, ov.NOT_INSTALLED_MESSAGE)
    assert ov.environment_status()[0] is False and ov.model_status() == (True, "ok")
    data = omni.plan()
    assert unit(data, ENGINE)["state"] == proto.MISSING and unit(data, MODEL)["state"] == proto.READY
    before = len(omni.hub.requests)
    code, result = omni.install(plan=data)
    assert result["state"] == proto.SUCCEEDED, result
    assert len(omni.hub.requests) == before, "the model is not fetched again"
    assert ov.environment_status() == (True, "ok") and ov.read_receipt()["recorded_utc"]


# =========================================================================== #
# 4. Independent repairs
# =========================================================================== #
def test_an_omnivoice_only_repair_changes_nothing_of_qwen3_or_of_the_app_s_own_packages(omni):
    """S. The broken OmniVoice engine is moved aside and built again; ``.venv``, every other engine's environment and
    an owner's leftovers stay byte-identical. (The name is pinned by the gate's coverage map: until v0.9.0 P01-C the
    other engine was an installed Qwen3; now it is Kokoro's environment, and Qwen3's leftovers -- its held child, its
    place beside .venv and its state -- which nothing touches (v0.9.0 P02-A retired every migration of them). Until
    v0.9.0 P01-D Chatterbox Turbo's environment was compared as an installed engine; it is now an owner's leftover in
    its old place, which a repair must not touch either.)"""
    from act.runtime.env import kokoro_env

    plant(ov.parent_venv_dir(), QWEN3, "qwen3")  # the held child: part of the parent's tree compared below
    leftover_own = omni.root / ".venv-engines" / "qwen3"
    leftover_own.mkdir(parents=True, exist_ok=True)
    (leftover_own / "pyvenv.cfg").write_bytes(b"an owner's leftover\n")
    # its state record lies beside the common setup.lock, which every install takes: the record alone is compared
    leftover_state = omni.root / "files" / "runtime-data" / "qwen3" / "state.json"
    leftover_state.parent.mkdir(parents=True, exist_ok=True)
    leftover_state.write_bytes(b"an owner's leftover\n")
    leftover_chatterbox = omni.root / ".venv-engines" / "chatterbox"  # chatterbox_env.env_dir until v0.9.0 P01-D
    for env_dir in (kokoro_env.env_dir(omni.root), leftover_chatterbox):
        (env_dir / "Lib" / "site-packages" / "marker").mkdir(parents=True, exist_ok=True)
        (env_dir / "Lib" / "site-packages" / "marker" / "__init__.py").write_text("# its own package\n")
    parent = ov.parent_venv_dir()
    (parent / "Lib" / "site-packages" / "numpy").mkdir(parents=True)
    (parent / "Lib" / "site-packages" / "numpy" / "__init__.py").write_text("# the app's own package\n")
    omni.env(pins=PINS[:1])  # broken
    omni.model()

    def tree_bytes(folder: Path) -> dict:
        return {str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}

    others = (kokoro_env.env_dir(omni.root), leftover_chatterbox, leftover_own)
    before, other_trees = tree_bytes(parent), [tree_bytes(folder) for folder in others]
    assert all(other_trees) and (parent / "engines" / "qwen3" / "pyvenv.cfg").is_file()
    data = omni.plan()
    assert component(data, OV)["consent_scope"] == proto.SCOPE_REPAIR
    code, result = omni.install(plan=data)
    assert result["state"] == proto.SUCCEEDED, result
    assert tree_bytes(parent) == before and [tree_bytes(folder) for folder in others] == other_trees
    assert leftover_state.read_bytes() == b"an owner's leftover\n"
    assert ov.environment_status() == (True, "ok")
    assert all(venv_layout.same_path(env["UV_PROJECT_ENVIRONMENT"], ov.engine_venv_dir())
               for cmd, env in zip(omni.runner.commands, omni.runner.envs) if FakeRunner._uv(cmd, "sync"))


# =========================================================================== #
# 5. The parent's repair never replaces an environment holding an earlier version's engines (act.runtime.bootstrap.repair,
#    act.runtime.env.leases; v0.9.0 P02-A)
# =========================================================================== #
@pytest.mark.parametrize("held", ["both engines", "qwen3 only", "omnivoice only", "an unknown folder", "a stray file"])
def test_a_repair_never_replaces_an_environment_that_holds_anything_under_engines(env, monkeypatch, held):
    """H / I / R. v0.7.0-v0.8.1 held voice engines inside ``.venv``; v0.9.0 P02-A carries nothing home. Whatever is
    under ``engines/`` -- both engines, one alone, a folder nobody recognises or a stray file (nothing guesses what is
    disposable) -- the environment holding it is refused a replacement with nothing renamed, created or deleted, and
    the refusal says why and what to do."""
    keepsake = _existing_venv(env)
    if held == "both engines":
        both_engines(env.venv)
    elif held == "qwen3 only":
        plant(env.venv, QWEN3, "qwen3")
    elif held == "omnivoice only":
        plant(env.venv, NESTED, "omnivoice")
    elif held == "an unknown folder":
        (env.venv / "engines" / "somebody-elses" / "data").mkdir(parents=True)
        (env.venv / "engines" / "somebody-elses" / "data" / "x.bin").write_bytes(b"unknown" * 100)
    else:
        (env.venv / "engines").mkdir()
        (env.venv / "engines" / "notes.txt").write_text("a stray file", encoding="utf-8")
    everything, protected = _tree(env.venv), _protected(env)
    _successful_repair_fakes(monkeypatch)
    log = _Log()

    ok, message = repair.repair_venv(log)

    assert ok is False and message == f"{repair.REPLACE_REFUSED} {ownership.HELD_ENGINES_DETAIL}", message
    assert "new, empty folder" in message and "Replacing the existing environment" not in log.text
    assert _tree(env.venv) == everything and keepsake.read_text(encoding="utf-8") == "previous"
    assert not (env.venv / "candidate.txt").exists()
    assert not os.path.lexists(ownership._venv_aside_path()) and not os.path.lexists(ownership._venv_discard_path())
    assert _protected_after(env) == protected
    assert repair.unfinished_replacement() is False


@pytest.mark.parametrize("route", ["first-run setup", "repair"])
def test_a_parent_folder_that_lost_its_interpreter_is_never_replaced_while_it_holds_earlier_engines(
        env, monkeypatch, route):
    """U (the parent's own interpreter). ``.venv`` is there with an earlier version's engines in it and its interpreter
    is gone: the launcher takes the first-run route. An environment that cannot run is ordinarily set aside and
    replaced; one that holds anything under ``engines/`` is not, by either route, and nothing is renamed or deleted."""
    keepsake = _existing_venv(env)
    common.venv_python().unlink()  # the interpreter is gone; everything else, engines included, is still there
    both_engines(env.venv)
    everything, protected = _tree(env.venv), _protected(env)
    _successful_repair_fakes(monkeypatch)
    assert base_env.assess_venv_health().state == base_env.VENV_ABSENT and env.venv.is_dir()
    log = _Log()

    if route == "repair":
        ok, message = repair.repair_venv(log)
        assert ok is False and message.startswith(repair.REPLACE_REFUSED), message
    else:  # what run_setup does for the environment itself, owning the transaction
        assert repair._create_validated_venv(["py", "-3.12"], log, headless=True) is False

    assert f"[!!] {repair.REPLACE_REFUSED} {ownership.HELD_ENGINES_DETAIL}" in log.text
    assert "Replacing the existing environment" not in log.text
    assert _tree(env.venv) == everything and keepsake.exists() and not (env.venv / "candidate.txt").exists()
    assert not os.path.lexists(ownership._venv_aside_path()) and _protected_after(env) == protected


def test_a_rollback_never_deletes_a_candidate_holding_anything_under_engines(env):
    """L. The restore direction: a replacement that holds anything under ``engines/`` is never deleted to make room;
    both folders are kept, whole."""
    aside = ownership._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    _seed_interpreter(env.venv)
    both_engines(env.venv)
    candidate, previous = _tree(env.venv), _tree(aside)
    log = _Log()

    assert _live_txn().rollback(log) is False  # v0.9.0 P02-B-R2: the recorded transaction's own rollback

    assert "both were kept" in log.text
    assert _tree(env.venv) == candidate and _tree(aside) == previous


def test_interrupted_with_the_parent_set_aside_holding_engines_it_is_never_moved(env):
    """M. The process died between the rename and a working replacement: there is no ``.venv`` at all. Until v0.9.0
    P02-B-R2 the aside went back whole, engines and all. The P02-B-R1 review's finding D: the restore never looked for
    ``engines/`` in the folder it moved. A folder holding anything there is now never moved, on either side, so the
    aside is left exactly as it is -- and is never reported as unfinished, so it never becomes a repair on every
    launch."""
    aside = ownership._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    qwen3, omnivoice = both_engines(aside)
    before = _tree(aside)
    assert repair.unfinished_replacement() is False and not env.venv.exists()
    log = _Log()

    assert repair.recover_interrupted_replacement(log) == ""

    assert "it was left exactly as it is" in log.text
    assert _tree(aside) == before and engines_of(aside) == (qwen3, omnivoice)
    assert not os.path.lexists(env.venv)


@pytest.mark.parametrize("proved", [False, True], ids=["not proved", "proved"])
@pytest.mark.parametrize("holder", ["the replaced environment", "the candidate", "each"])
def test_an_interrupted_repair_with_an_earlier_engine_in_either_folder_is_left_exactly_as_it_is(
        env, monkeypatch, holder, proved):
    """N / O / R. An interrupted repair left the environment it replaced and a candidate, and one of them (or each)
    holds an earlier version's engine. Neither the commit condition nor its absence decides anything then: nothing is
    restored, discarded, merged or chosen, and it is never reported as unfinished, so it can never become a repair on
    every launch."""
    aside = ownership._venv_aside_path()
    _seed_interpreter(aside)
    (aside / "keepsake.txt").write_text("previous", encoding="utf-8")
    _seed_interpreter(env.venv)
    (env.venv / "candidate.txt").write_text("new", encoding="utf-8")
    if holder in ("the replaced environment", "each"):
        plant(aside, QWEN3, "qwen3")
    if holder in ("the candidate", "each"):
        plant(env.venv, NESTED, "omnivoice")
    monkeypatch.setattr(base_env, "probe_venv", lambda py: _probe())
    if proved:
        base_env.record_import_proof("3.12")
    previous, candidate = _tree(aside), _tree(env.venv)
    assert repair.unfinished_replacement() is False
    log = _Log()

    repair.recover_interrupted_replacement(log)

    assert "both were left exactly as they are" in log.text
    assert _tree(aside) == previous and _tree(env.venv) == candidate
    assert not os.path.lexists(ownership._venv_discard_path())


@pytest.mark.skipif(sys.platform != "win32", reason="a junction is the Windows link that needs no privilege")
def test_a_junction_under_engines_is_never_followed_and_the_environment_holding_it_is_never_replaced(
        env, monkeypatch, tmp_path):
    """R. A link planted as the OmniVoice engine is something under ``engines/`` like any other: the environment is
    not replaced, and what the link points at is never moved, read or deleted."""
    import _winapi

    keepsake = _existing_venv(env)
    qwen3 = plant(env.venv, QWEN3, "qwen3")
    elsewhere = tmp_path / "elsewhere"
    (elsewhere / "precious").mkdir(parents=True)
    (elsewhere / "precious" / "data.bin").write_bytes(b"not the app's" * 64)
    target_before = _tree(elsewhere)
    _winapi.CreateJunction(str(elsewhere), str(env.venv.joinpath(*NESTED)))
    _successful_repair_fakes(monkeypatch)

    ok, message = repair.repair_venv(_Log())

    assert ok is False and message.startswith(repair.REPLACE_REFUSED), message
    assert keepsake.read_text(encoding="utf-8") == "previous" and _tree(env.venv.joinpath(*QWEN3)) == qwen3
    assert venv_layout.is_link(env.venv.joinpath(*NESTED)) and _tree(elsewhere) == target_before
    assert not os.path.lexists(ownership._venv_aside_path())


def test_the_lease_is_the_common_setup_lock_then_omnivoice_s_two_all_or_none(tmp_path):
    """Since v0.9.0 P01-C the lease is the common ``setup.lock`` -- in ``files/runtime-data/locks`` since P01-E (its
    historical ``files/runtime-data/qwen3`` folder until then), the same file every install lock takes -- then
    OmniVoice's two; the removed Qwen3 engine's own inference and engine locks are never taken or made. (Until P01-C
    this test was named for Qwen3's three locks.)"""
    from act.runtime import support as runtime_support

    root = tmp_path / "copy"
    assert el.SETUP_ORDER == (el.SETUP_LOCK,) and el.setup_lock_dir(root) == root / "files" / "runtime-data" / "locks"
    assert el.setup_lock_path(root) == el.setup_lock_dir(root) / el.SETUP_LOCK
    assert runtime_support.setup_lock_path() == el.setup_lock_path(runtime_support.repo_root())
    assert el.OMNIVOICE_ORDER == (el.INFERENCE_LOCK, el.ENGINE_LOCK)
    assert el.omnivoice_runtime_dir(root) == root / "files" / "runtime-data" / "omnivoice"
    lease = el.EnvironmentLease(root)
    lease.take()
    assert lease.held and lease.taken == [(el.SETUP, name) for name in el.SETUP_ORDER] + [
        (el.OMNIVOICE, name) for name in el.OMNIVOICE_ORDER]
    for folder, names in ((el.setup_lock_dir(root), el.SETUP_ORDER), (el.omnivoice_runtime_dir(root), el.OMNIVOICE_ORDER)):
        assert sorted(p.name for p in folder.iterdir()) == sorted(names)
        assert all((folder / name).stat().st_size == 0 for name in names)
        for name in names:  # held: nobody else can take any of them
            other = el.FileLock(folder / name)
            assert other.acquire() is False
    lease.release()
    assert not lease.held and lease.taken == []
    with el.EnvironmentLease(root) as again:  # and all given back
        assert again.held


@pytest.mark.parametrize("lock", el.OMNIVOICE_ORDER)
def test_a_parent_repair_is_refused_while_the_omnivoice_engine_is_in_use_and_nothing_is_changed(env, monkeypatch, lock):
    """P. A real lock held by another process -- a conversion (``inference.lock``) or a worker still running
    (``engine.lock``). Windows would let the folder be renamed under it; the lock is what refuses."""
    keepsake = _existing_venv(env)
    _successful_repair_fakes(monkeypatch)
    folder = el.omnivoice_runtime_dir(env.tmp)
    log = _Log()
    with held_elsewhere(folder / lock):
        ok, message = repair.repair_venv(log, headless=True)
        assert ok is False and el.OMNIVOICE_BUSY_MESSAGES[lock] in message and el.NOTHING_CHANGED in message
        assert "The OmniVoice voice engine of this copy is in use" in log.text
        assert keepsake.read_text(encoding="utf-8") == "previous" and not (env.venv / "candidate.txt").exists()
        assert not os.path.lexists(ownership._venv_aside_path())
        # everything already taken was given back: the common setup lock is free again for its own users
        for name in el.SETUP_ORDER:
            probe = el.FileLock(el.setup_lock_dir(env.tmp) / name)
            assert probe.acquire() is True
            probe.release()
    deadline = __import__("time").monotonic() + 10
    while True:  # Windows drops a dead process's locks a moment after it exits
        ok, message = repair.repair_venv(_Log(), headless=True)
        if ok or __import__("time").monotonic() > deadline:
            break
    assert ok is True, f"no stale lock: the repair goes ahead afterwards ({message})"


def test_a_setup_and_first_run_recovery_hold_the_same_two_engine_lease(env, monkeypatch):
    folder = el.omnivoice_runtime_dir(env.tmp)
    monkeypatch.setattr(base_env, "install_path_problem", lambda: "")
    with held_elsewhere(folder / el.INFERENCE_LOCK):
        ok, message = first_run.run_setup(lambda step, text: None, _Log(), headless=True)
    assert ok is False and message.startswith("Setup was not started.")
    assert el.OMNIVOICE_BUSY_MESSAGES[el.INFERENCE_LOCK] in message


def test_an_omnivoice_install_and_a_parent_repair_exclude_each_other_in_both_orders(omni, env, monkeypatch):
    """Q. One ``setup.lock`` for every installer of this copy and for the repair of the app's own environment."""
    monkeypatch.setattr(common, "VENV_DIR", omni.root / "env" / ".venv")  # v0.9.0 P03-C
    _successful_repair_fakes(monkeypatch)
    parent_before = omni.tree(omni.root / "env" / ".venv")
    with ovs.InstallLock():  # the installer first (it is about to create env/.venv-engines/omnivoice)
        ok, message = repair.repair_venv(_Log(), headless=True)
        assert ok is False and el.SETUP_BUSY_MESSAGES[el.SETUP_LOCK] in message
        assert omni.tree(omni.root / "env" / ".venv") == parent_before
        assert not os.path.lexists(omni.root / "env" / ".venv.replaced")
    lease = el.EnvironmentLease(omni.root)  # the repair first
    lease.take()
    try:
        with pytest.raises(ovs.OmniVoiceSetupError, match="Another install or repair"):
            ovs.InstallLock().acquire()
        code, result = omni.install()
        assert result["state"] == proto.FAILED and not os.path.lexists(ov.engine_venv_dir())
        assert omni.fetched() == [] and omni.runner.commands == []
    finally:
        lease.release()
    with ovs.InstallLock():
        pass  # and nothing is left held


def test_the_cleanup_coordinator_holds_the_same_lease_and_names_the_engine_that_is_busy(tmp_path):
    from act.runtime.maintenance import cleanup_worker, maintenance

    root = tmp_path / "copy"
    (root / "env" / ".venv").mkdir(parents=True)
    notes: list[str] = []
    with held_elsewhere(el.omnivoice_runtime_dir(root) / el.ENGINE_LOCK):
        lease, problem = cleanup_worker.hold_engine_still(root, notes.append)
    assert lease is None and problem == maintenance.engine_in_use_problem(el.OMNIVOICE_BUSY_MESSAGES[el.ENGINE_LOCK])
    assert "OmniVoice" in notes[0]
    lease, problem = cleanup_worker.hold_engine_still(root, notes.append)
    try:
        assert problem is None and isinstance(lease, el.EnvironmentLease) and lease.held
    finally:
        lease.release()


# =========================================================================== #
# 6. The worker's own view of its isolation in its own place
# =========================================================================== #
def isolation(monkeypatch, tmp_path, *, prefix=None, base=None, path=()):
    """The worker's view of itself in ``.venv-engines/omnivoice``, on the managed CPython. Its job names the other
    environments as the installer does (``omnivoice_setup.foreign_environments``): the app's ``.venv`` and Kokoro's."""
    from act.runtime.env import uv as uv_runner

    root = tmp_path / "app"
    environment = root.joinpath(*venv_layout.ENGINE_OMNIVOICE.split("/"))
    job = {"environment": str(environment), "foreign": [str(root / ".venv"), str(root / ".venv-engines" / "kokoro")]}
    base_python = uv_runner.managed_python_home(root, "win32")
    monkeypatch.setattr(sys, "prefix", str(prefix or environment))
    monkeypatch.setattr(sys, "base_prefix", str(base or base_python))
    own = [str(root / "scripts" / "tts"), str(base_python / "python312.zip"), str(base_python / "DLLs"),
           str(base_python / "Lib"), str(base_python), str(environment), str(environment / "Lib" / "site-packages")]
    monkeypatch.setattr(sys, "path", own + [str(p) for p in path])
    import site

    monkeypatch.setattr(site, "ENABLE_USER_SITE", False)
    return root, ow.isolation_problems(job)


def test_the_engine_s_own_paths_are_its_own(monkeypatch, tmp_path):
    assert isolation(monkeypatch, tmp_path)[1] == []


@pytest.mark.parametrize("leak, kind", [
    ("the parent's packages", "another environment"), ("the parent's standard library folder", "another environment"),
    ("qwen3's packages", "another environment"), ("qwen3's scripts", "another environment"),
    ("qwen3's own place", "a site-packages outside the OmniVoice environment"),
    ("the earlier nested engine", "another environment"),
    ("the sibling's packages", "a site-packages outside the OmniVoice environment"),
    ("kokoro's packages", "another environment"),
    ("another site-packages", "a site-packages outside the OmniVoice environment")])
def test_any_other_environment_on_the_path_is_an_isolation_failure(monkeypatch, tmp_path, leak, kind):
    """Everything of another environment of this copy, a ``site-packages`` or not; and any ``site-packages`` at all
    outside the engine's own. (v0.9.0 P02-A: an earlier version's places beside ``.venv`` are no longer named as other
    environments; their ``site-packages`` is refused like any other. Inside ``.venv`` everything is the app's.)"""
    root = tmp_path / "app"
    entry = {"the parent's packages": root / ".venv" / "Lib" / "site-packages",
             "the parent's standard library folder": root / ".venv" / "Lib",
             "qwen3's packages": root / ".venv" / "engines" / "qwen3" / "Lib" / "site-packages",
             "qwen3's scripts": root / ".venv" / "engines" / "qwen3" / "Scripts",
             "qwen3's own place": root / ".venv-engines" / "qwen3" / "Lib" / "site-packages",
             "the earlier nested engine": root / ".venv" / "engines" / "omnivoice" / "Lib" / "site-packages",
             "the sibling's packages": root / ".venv-omnivoice" / "Lib" / "site-packages",
             "kokoro's packages": root / ".venv-engines" / "kokoro" / "Lib" / "site-packages",
             "another site-packages": tmp_path / "elsewhere" / "Lib" / "site-packages"}[leak]
    _root, problems = isolation(monkeypatch, tmp_path, path=[entry])
    assert len(problems) == 1 and str(entry) in problems[0] and kind in problems[0], problems


def test_an_engine_built_from_the_parent_s_interpreter_or_running_elsewhere_fails_its_isolation(monkeypatch, tmp_path):
    root = tmp_path / "app"
    _root, problems = isolation(monkeypatch, tmp_path, base=root / ".venv")
    assert any("built from another environment's interpreter" in p for p in problems)
    _root, problems = isolation(monkeypatch, tmp_path, prefix=root / ".venv-omnivoice")
    assert "sys.prefix is not the OmniVoice environment" in problems


def test_the_installer_keeps_apart_from_the_app_s_environment_and_every_other_engine_s_and_names_no_earlier_place(omni):
    """The proof's ``foreign`` list is the app's ``.venv`` and every other registered engine's environment (Kokoro's).
    v0.9.0 P02-A retired the earlier places it also named (Qwen3-TTS's three, OmniVoice's sibling): the worker refuses
    any ``site-packages`` outside its own environment whatever its name, and everything inside ``.venv`` is the app's.
    (Until P02-A this test was named for keeping apart from every historical Qwen3 place.)"""
    from act.runtime.env import kokoro_env

    foreign = ovs.foreign_environments()
    assert len(foreign) == 2 and venv_layout.same_path(foreign[0], ov.parent_venv_dir())
    assert venv_layout.same_path(foreign[1], kokoro_env.env_dir(omni.root))
    root = ov.repo_root()
    for earlier in (root / ".venv-qwen3", root / ".venv-engines" / "qwen3", root / ".venv-omnivoice"):
        assert not any(venv_layout.same_path(entry, earlier) for entry in foreign), earlier
    assert not any(venv_layout.same_path(entry, ov.engine_venv_dir()) for entry in foreign), "never its own place"


def test_the_worker_s_search_path_keeps_its_own_folder_and_drops_the_parent_s_and_qwen3_s(omni):
    nested = omni.env()
    parent = ov.parent_venv_dir()
    (parent / "Scripts").mkdir(exist_ok=True)
    # v0.9.0 P01-C: an owner's leftover Qwen3 engines (held inside .venv, and its own place beside it since v0.8.2 Phase
    # 5A) are still other environments, dropped from the path like the parent's.
    leftover_nested = parent / "engines" / "qwen3"
    leftover_own = omni.root / ".venv-engines" / "qwen3"
    for folder in (leftover_nested, leftover_own):
        (folder / "Scripts").mkdir(parents=True, exist_ok=True)
        (folder / "pyvenv.cfg").write_text("home = C:/base\ninclude-system-site-packages = false\n", encoding="utf-8")
    # A folder of no Python environment, which must be kept. ``PATH`` is split with this host's own separator (";" on
    # Windows, ":" elsewhere), so on a host other than Windows a drive-letter folder is not one entry: use the host's.
    system = r"C:\Windows\System32" if os.name == "nt" else "/usr/bin"
    entries = [str(parent / "Scripts"), str(nested / "Scripts"), str(leftover_nested / "Scripts"),
               str(leftover_own / "Scripts"), system]
    environment = ov.worker_environment({"PATH": os.pathsep.join(entries), "VIRTUAL_ENV": str(parent)})
    kept = environment["PATH"].split(os.pathsep)
    assert kept == [str(nested / "Scripts"), system] and "VIRTUAL_ENV" not in environment


# =========================================================================== #
# 7. Found by the independent review and on the real test copies (2026-11-13)
# =========================================================================== #
def test_an_install_lock_that_cannot_open_a_later_lock_gives_back_the_ones_it_took(omni, monkeypatch):
    """A lock that RAISES (a lock file that cannot be opened) is not a lock that answers "busy": whatever was already
    taken must be released, or this copy looks busy to every install, repair and cleanup until the worker exits."""
    real = runtime_support.FileLock.acquire

    def acquire(self):
        if self.path == ov.inference_lock_path():
            raise PermissionError(13, "Access is denied")
        return real(self)

    monkeypatch.setattr(runtime_support.FileLock, "acquire", acquire)
    lock = ovs.InstallLock()
    with pytest.raises(PermissionError):
        lock.acquire()
    lock.release()  # a no-op: nothing is recorded as held
    monkeypatch.setattr(runtime_support.FileLock, "acquire", real)
    other = runtime_support.FileLock(runtime_support.setup_lock_path())
    try:
        assert other.acquire(), "setup.lock was left held by the failed acquisition"
    finally:
        other.release()
    with ovs.InstallLock():
        pass
    lease = el.EnvironmentLease(omni.root)
    lease.take()
    lease.release()


def test_which_worker_failures_condemn_the_environment():
    assert ov.failure_needs_rebuild({"stage": "import", "message": "ImportError: cannot import name 'OmniVoice'"})
    assert ov.failure_needs_rebuild({"stage": "import", "message": "ModuleNotFoundError: No module named 'torch._C'"})
    assert ov.failure_needs_rebuild({"stage": "versions", "message": "torch 2.7.0 is installed, not the pinned 2.8.0"})
    # what the real worker sent for a deleted omnivoice/__init__.py during a conversion (test copy M1, 2026-11-13)
    assert ov.failure_needs_rebuild({"stage": "worker", "message": "ImportError: cannot import name 'OmniVoice' from "
                                                                   "'omnivoice' (unknown location)"})
    assert ov.failure_needs_rebuild({"stage": "worker", "message": "ModuleNotFoundError: No module named 'torchaudio'"})
    # v0.8.0 independent review R1: a native library Windows will not load, met by a conversion's startup imports
    assert ov.failure_needs_rebuild({"stage": "import", "winerror": 193, "message": "OSError: [WinError 193] Error "
                                     "loading \"torch\\lib\\torch_cpu.dll\" or one of its dependencies."})
    for terminal in ({"stage": "worker", "message": "RuntimeError: an import of nothing"},
                     {"stage": "worker", "message": "OSError: [WinError 193] outside the imports it says nothing"},
                     {"stage": "memory", "winerror": 1455, "message": "OSError: [WinError 1455] The paging file is "
                                                                       "too small for this operation to complete."},
                     {"stage": "memory", "message": "MemoryError: "},
                     {"stage": "import", "winerror": 4551, "message": "OSError: [WinError 4551] An Application "
                                                                     "Control policy has blocked this file."},
                     {"stage": "worker", "message": "ImportError: DLL load failed: An Application Control policy has "
                                                    "blocked this file."},
                     {"stage": "generate", "message": "ImportError: raised while generating, not while starting"},{"stage": "import", "message": "ImportError: DLL load failed while importing _C: An Application "
                                                     "Control policy has blocked this file."},
                     {"stage": "isolation", "message": "sys.path holds another environment"},
                     {"stage": "load", "message": "CUDA out of memory", "oom": True},
                     {"stage": "load", "message": "PyTorch reports no usable CUDA GPU", "gpu": False},
                     {"stage": "generate", "message": "RuntimeError: kaboom"}, {"stage": "job", "message": "refused"},
                     {"stage": "engine", "message": "busy"}, {"stage": "network", "message": "socket.connect"}, {}):
        assert not ov.failure_needs_rebuild(terminal), terminal


def test_a_ready_engine_that_fails_at_use_is_recorded_broken_and_its_repair_builds_a_fresh_one(omni):
    """S/V. The listing and the receipt cannot see a deleted file inside a package; the conversion that meets it records
    it on the engine it built (which stays the one in use), and the repair builds a fresh one in its place."""
    omni.env()
    omni.model()
    assert ov.reject_ready_engine("ImportError: x") is False, "an engine no receipt calls ready is never rejected"
    assert ov.read_receipt() == {} and ov.assess_engine().state == ov.ENGINE_UNCHECKED
    omni.receipt()
    assert ov.assess_engine().state == ov.ENGINE_READY and ov.voice_availability("omnivoice-male-1") == (True, "ok")

    assert ov.reject_ready_engine("ImportError: cannot import name 'OmniVoice' from 'omnivoice' (unknown location)")
    receipt = ov.read_receipt()
    assert receipt["stage"] == ov.STAGE_INSTALLED and receipt["rejected_at"] == "conversion" and receipt["rejected"]
    assert ov.venv_dir() == ov.engine_venv_dir()
    state = ov.assess_engine()
    assert state.state == ov.ENGINE_BROKEN and "cannot import name 'OmniVoice'" in state.reason
    assert ov.INSTALL_ACTION in state.reason and "to repair it" in state.reason
    ok, why = ov.voice_availability("omnivoice-male-1")
    assert ok is False and why == state.reason and ov.install_would_help()
    assert ov.reject_ready_engine("again") is False and ov.read_receipt() == receipt  # only a READY engine, only once

    data = omni.plan()
    entry = component(data, OV)
    assert (entry["readiness"], entry["consent_scope"]) == (proto.DAMAGED, proto.SCOPE_REPAIR)
    report = omni.acquirer().acquire(data, osu.consent_for(data), progress=lambda p: None, cancel_check=lambda: False)
    assert report.completed, report.detail
    assert ov.assess_engine() == ov.EngineAssessment(ov.ENGINE_READY, "ok") and omni.fetched() == []
    assert omni.runner.kinds() == ["venv", "sync", "probe"], "this app's own engine is removed and built again"
    assert set_aside(omni) == [] and "rejected" not in ov.read_receipt()


def test_a_native_library_the_real_worker_cannot_load_makes_the_ready_engine_broken_and_offers_the_repair(
        omni, tmp_path):
    """v0.8.0 independent review R1. The real worker's terminal (a stand-in stack; nothing loads Torch or touches a
    library) for a damaged PyTorch library is stage ``import``: the ready receipt records the rejection, the engine says
    BROKEN with the library's own words, and Install & Continue offers the repair. Running out of memory, Smart App
    Control and the network guard leave the same ready engine untouched."""
    omni.env()
    omni.model()
    omni.receipt()
    ready = ov.read_receipt()
    assert ov.assess_engine().state == ov.ENGINE_READY and not ov.install_would_help("omnivoice-male-1")

    for number, plan in enumerate((PAGING_1455, SAC_4551, NETWORK_AT_IMPORT)):
        code, events = run_stack_worker(tmp_path / f"excluded-{number}", plan)
        assert code == 2 and not ov.failure_needs_rebuild(events[-1]), events
        assert ov.read_receipt() == ready and ov.assess_engine().state == ov.ENGINE_READY

    code, events = run_stack_worker(tmp_path / "damaged", DLL_193)
    (terminal,) = events
    assert code == 2 and terminal["stage"] == "import" and terminal["message"].startswith("OSError")
    assert ov.failure_needs_rebuild(terminal)
    assert ov.reject_ready_engine(str(terminal["message"]))  # exactly what the conversion does (omnivoice_synth)
    state = ov.assess_engine()
    assert state.state == ov.ENGINE_BROKEN and "torch_cpu.dll" in state.reason and ov.INSTALL_ACTION in state.reason
    assert "torch_cpu.dll" in ov.read_receipt()["rejected"] and ov.install_would_help("omnivoice-male-1")
    entry = component(omni.plan(), OV)
    assert (entry["readiness"], entry["consent_scope"]) == (proto.DAMAGED, proto.SCOPE_REPAIR)


def test_a_ready_engine_whose_recheck_fails_is_recorded_broken_so_a_repair_is_offered(omni):
    """The engine is ready, only the model has to be fetched again, and the proof that follows shows the engine's own
    packages no longer import: that is recorded on the engine in use."""
    omni.env()
    omni.model(record=False)
    omni.receipt()
    assert ov.assess_engine().state == ov.ENGINE_READY
    shown = omni.plan()
    assert shown["acquire_units"] == [MODEL]
    omni.runner.probe_failure = ("import", "ImportError: DLL load failed while importing _C")
    report = omni.acquirer().acquire(shown, osu.consent_for(shown), progress=lambda p: None, cancel_check=lambda: False)
    assert not report.completed
    assert ov.read_receipt().get("rejected") and ov.assess_engine().state == ov.ENGINE_BROKEN
    entry = component(omni.plan(), OV)
    assert (entry["readiness"], entry["consent_scope"]) == (proto.DAMAGED, proto.SCOPE_REPAIR)

    omni.receipt()  # ready again: a failure that says nothing about the environment condemns nothing
    ov.model_record_path().unlink()
    omni.runner.probe_failure = ("gpu", "PyTorch reports no usable CUDA GPU")
    shown = omni.plan()
    assert shown["acquire_units"] == [MODEL]
    report = omni.acquirer().acquire(shown, osu.consent_for(shown), progress=lambda p: None, cancel_check=lambda: False)
    assert not report.completed
    assert not ov.read_receipt().get("rejected") and ov.assess_engine().state == ov.ENGINE_READY


def test_the_setup_lock_sentence_names_no_engine_and_a_refused_repair_says_what_is_true(env, monkeypatch):
    """``setup.lock`` is held by every optional install of this copy (Kokoro, OmniVoice; Qwen3's too until v0.9.0 P01-C
    and Chatterbox Turbo's until P01-D): saying "Qwen3" while OmniVoice is being installed was false."""
    sentence = el.SETUP_BUSY_MESSAGES[el.SETUP_LOCK]
    assert "Qwen3" not in sentence and "OmniVoice" not in sentence and "installed or repaired" in sentence
    _existing_venv(env)
    log = _Log()
    with held_elsewhere(el.setup_lock_dir(env.tmp) / el.SETUP_LOCK):
        ok, message = repair.repair_venv(log, headless=True)
    assert ok is False and sentence in message and el.NOTHING_CHANGED in message
    refusal = "\n".join(line for line in log.lines if "[!!]" in line)
    assert "Voices of this copy are being installed or repaired" in refusal
    assert "Qwen3 voice engine" not in refusal and "OmniVoice voice engine" not in refusal
    log = _Log()
    with held_elsewhere(el.omnivoice_runtime_dir(env.tmp) / el.ENGINE_LOCK):
        ok, message = repair.repair_venv(log, headless=True)
    assert ok is False and any("The OmniVoice voice engine of this copy is in use" in line for line in log.lines)


def test_locks_that_cannot_even_be_checked_refuse_a_repair_with_nothing_changed(env, monkeypatch):
    """A lock folder that cannot be made is not permission to go on (there are two such folders now).

    The same words on every platform (since v0.9.0 P01-C; the engine policy's Windows seam this test used went in
    P01-E)."""
    _existing_venv(env)
    before = _tree(env.venv)

    def refuse(self):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(el.EnvironmentLease, "take", refuse)
    log = _Log()
    ok, message = repair.repair_venv(log, headless=True)
    # v0.9.0 P01-C: the OmniVoice voices are the only ones with locks of their own (was "the Qwen3 or OmniVoice voices")
    assert ok is False and "could not check whether the OmniVoice voices are in use" in message
    assert "Qwen3" not in message
    assert "Nothing was changed" in message and _tree(env.venv) == before
    assert not any(p.name.startswith(".venv.") for p in env.tmp.iterdir())


def _docstrings(tree) -> set:
    import ast

    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                found.add(id(first.value))
    return found


def test_folder_names_in_messages_a_mac_reads_use_its_separator():
    """v0.8.2 Phase 6: a Mac was told ``.venv-engines\\kokoro``. Every message naming a folder in the modules a Mac runs
    is written through ``venv_layout.shown`` (the Windows wording, unchanged on Windows)."""
    import ast
    import re

    assert venv_layout.shown(".venv-engines\\omnivoice", "/") == ".venv-engines/omnivoice"
    assert venv_layout.shown("files\\runtime-data\\logs", "\\") == "files\\runtime-data\\logs"
    folder = re.compile(r"(\.venv|files|runtime-data|engines|omnivoice)\\")
    for module in (ov, ovs, osu):
        tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
        wrapped = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, "attr", None) == "shown":
                wrapped.update(id(inner) for inner in ast.walk(node))
        docs = _docstrings(tree)
        bare = [node.value[:70] for node in ast.walk(tree)
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and folder.search(node.value)
                and id(node) not in wrapped and id(node) not in docs]
        assert bare == [], (module.__name__, bare)
    source = source_probe.bootstrap_source()
    # (v0.9.0 P02-A retired the Kokoro move message this checked; the refusal naming .venv\engines is shown instead)
    assert "HELD_ENGINES_DETAIL = venv_layout.shown(" in source

