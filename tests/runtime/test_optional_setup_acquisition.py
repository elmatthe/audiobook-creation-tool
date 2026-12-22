"""v0.7.0 P05B Stage 2 — consented acquisition, pinned sources, first-use containment, health and test isolation.

Nothing here reaches the internet, runs pip or loads a model: Hugging Face is a loopback server holding tiny stand-ins
of the pinned files (``test_setup_support.Hub``), pip is a fake that records its command line, and the upstream engine
libraries are fake modules. (Until v0.9.0 P01-C the Qwen3 installer's commands were a fake runner here too, and until
P01-D half the shared acquisition rules were held with Chatterbox Turbo; both engines were removed, and the rules they
exercised are held with Kokoro. Where a rule needs a second component -- one failing while another stays verified --
it is held with OmniVoice in test_omnivoice_setup.py.) Every test is refused,
at the write itself, any write to the real installation (``production_writes_refused``).
"""

from __future__ import annotations

import ast
import dataclasses
import errno
import hashlib
import importlib
import json
import os
import shutil
import sys
import threading
import time
import types
from pathlib import Path
from urllib.request import url2pathname

import pytest

import write_tripwire
from act.runtime.env import engine_env, kokoro_env, uv as uv_runner
from act.runtime.setup import protocol as proto
from act.runtime.setup import model_assets as assets
from act.runtime.setup import planner as osu
from act.runtime.setup import acquire as osa
from act.runtime.setup import health as osh
from act.runtime.setup import lifecycle as osl
from act.runtime import support as runtime_support
from act.runtime.setup import downloads as setup_support
from test_optional_tts_setup import (ALL, K, SESSION, WHEEL, as_json, component, facts,  # noqa: F401
                                     install_kokoro, install_request, make_venv, own_base_python, probes_are_explicit,
                                     kokoro_engine, relink, run_main, sandbox, tiny_assets, tripwire, unit, world)
from engine_test_support import make_own_engine, make_uv_engine, record_engine
from test_setup_support import Hub, no_sleep, opener

pytestmark = pytest.mark.usefixtures("production_writes_refused")

REPO = Path(__file__).resolve().parents[2]
WHEEL_PATH = "/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/" + assets.SPACY_WHEEL_NAME


# --------------------------------------------------------------------------- #
# Fixtures: a loopback hub, a fake pip, an acquirer wired to both
# --------------------------------------------------------------------------- #
def hub_path(files: assets.AssetSet, name: str) -> str:
    return f"/{files.repo}/resolve/{files.revision}/{name}"


@pytest.fixture
def server(world, monkeypatch):
    """Every pinned stand-in at its pinned commit (b"k" * size) and the stand-in spaCy wheel (and, until v0.9.0 P01-C,
    both Qwen3 models; until P01-D, Chatterbox Turbo's)."""
    files = {}
    for pinned in (assets.kokoro_set(),):
        for name, (size, _) in pinned.files.items():
            files[hub_path(pinned, name)] = b"k" * size
    files[WHEEL_PATH] = WHEEL
    hub = Hub(files)
    base = f"http://127.0.0.1:{hub.port}"
    monkeypatch.setattr(setup_support, "HUB_URL", base + "/{repo}/resolve/{revision}/{path}")
    monkeypatch.setattr(assets, "SPACY_WHEEL_URL", base + WHEEL_PATH)
    monkeypatch.setattr(setup_support, "DOWNLOAD_BLOCK", 4)  # several reads per file: a cut really is mid-file
    python = proto.main_console_python(world)  # the app console is distinct from Kokoro's uv target
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_bytes(b"")
    make_own_engine(world, "kokoro")
    yield hub
    hub.close()


class FakePip:
    """Fake uv pip runner. It records the command and verified local wheel, then reports the installed version."""

    def __init__(self, *, spacy="3.8.16", installed=None, code=0, hang=False, reports="3.8.0"):
        self.versions = {"spacy": spacy, assets.SPACY_ENGLISH: installed}
        self.code, self.hang, self.reports = code, hang, reports
        self.commands: list[list[str]] = []
        self.requirements: list[str] = []
        self.wheels: list[Path] = []

    def version_of(self, name):
        return self.versions.get(name)

    def __call__(self, cmd, *, env, cwd, on_line, cancel_check=None):
        cmd = [str(c) for c in cmd]
        self.commands.append(cmd)
        requirement = Path(cmd[cmd.index("-r") + 1])
        line = requirement.read_text(encoding="utf-8")
        self.requirements.append(line)
        # The one local file the requirement names (the staged download, or the copy kept from an earlier install).
        wheel = Path(url2pathname(line.split(" @ ", 1)[1].split(" ", 1)[0].removeprefix("file:")))
        self.wheels.append(wheel)
        assert hashlib.sha256(wheel.read_bytes()).hexdigest() == assets.SPACY_WHEEL_SHA256  # verified before pip
        if self.hang:
            deadline = time.monotonic() + 10
            while not cancel_check():
                assert time.monotonic() < deadline, "pip was never cancelled"
                time.sleep(0.01)
            raise setup_support.SetupCancelled()
        if self.code:
            on_line("ERROR: wheel is invalid")
            return self.code
        self.versions[assets.SPACY_ENGLISH] = self.reports
        return 0


def acquirer(pip: FakePip | None = None, **kwargs) -> osa.RealAcquirer:
    pip = pip or FakePip()
    options = dict(opener=opener, runner=pip, disk_free=lambda path: 10**12, sleep=no_sleep, version_of=pip.version_of)
    options.update(kwargs)
    return osa.RealAcquirer(**options)


def local_facts(pip: FakePip, health=None, **kwargs) -> osu.Facts:
    return osu.Facts(health=health or {}, python=(3, 12), is_64bit=True, package_version=pip.version_of, **kwargs)


def install(root, components, pip, *, health, acq=None, proof=None, **kwargs) -> tuple[int, dict, osa.RealAcquirer]:
    """A whole consented install through the worker: plan, consent, spend, acquire, prove."""
    plan = osu.plan_to_json(osu.plan(components, facts=local_facts(pip, health)))
    request = proto.new_request(proto.ACTION_INSTALL, components, session=SESSION, consent=osu.consent_for(plan))
    acq = acq or acquirer(pip)
    code, result = run_main(root, request, facts=local_facts(pip, health), acquirer=acq,
                            health=proof or (lambda c: health), **kwargs)
    return code, result, acq


def fetched(hub: Hub) -> list[str]:
    return [p for p in hub.paths()]


KOKORO_HEALTHY = {K: True}


# =========================================================================== #
# Task A — test isolation: refusal at the write boundary
# =========================================================================== #
WRITES = {
    "open-w": lambda p: open(p / "f.txt", "w").close(),
    "open-a": lambda p: open(p / "f.txt", "a").close(),
    "os-open-create": lambda p: os.close(os.open(p / "f.txt", os.O_CREAT | os.O_WRONLY)),
    "write-bytes": lambda p: (p / "f.txt").write_bytes(b"x"),
    "mkdir": lambda p: (p / "d").mkdir(),
    "makedirs": lambda p: os.makedirs(p / "a" / "b"),
    "replace-into": lambda p: os.replace(p.parent / "outside.txt", p / "f.txt"),
    "rename-out": lambda p: os.rename(p / "existing.txt", p.parent / "moved.txt"),
    "unlink": lambda p: (p / "existing.txt").unlink(),
    "rmtree": lambda p: __import__("shutil").rmtree(p / "tree"),
    "hardlink-into": lambda p: os.link(p.parent / "outside.txt", p / "f.txt"),
}


@pytest.fixture
def protected(tmp_path):
    """A disposable stand-in for production: a folder the tripwire guards, with a file, a tree, and a file beside it."""
    root = tmp_path / "production"
    (root / "tree").mkdir(parents=True)
    (root / "existing.txt").write_text("kept", encoding="utf-8")
    (root / "tree" / "inner.txt").write_text("kept", encoding="utf-8")
    (tmp_path / "outside.txt").write_text("source", encoding="utf-8")
    return root


def listing(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root.parent)) for p in root.parent.rglob("*"))


@pytest.mark.parametrize("name", sorted(WRITES))
def test_every_write_capable_operation_on_a_protected_tree_is_refused_before_it_happens(protected, name):
    before = listing(protected)
    with write_tripwire.armed([protected]) as attempts:
        with pytest.raises(PermissionError, match="write tripwire"):
            WRITES[name](protected)
    assert listing(protected) == before  # nothing created, moved or removed
    assert attempts and all(str(protected) in path for _, path in attempts)


def test_reads_and_writes_elsewhere_are_untouched_by_the_tripwire(protected, tmp_path):
    with write_tripwire.armed([protected]) as attempts:
        assert (protected / "existing.txt").read_text(encoding="utf-8") == "kept"
        (tmp_path / "elsewhere.txt").write_text("fine", encoding="utf-8")
        os.replace(tmp_path / "elsewhere.txt", tmp_path / "moved.txt")
    assert attempts == [] and (tmp_path / "moved.txt").read_text(encoding="utf-8") == "fine"


def test_a_junction_in_a_sandbox_cannot_carry_a_write_into_the_protected_tree(protected, tmp_path):
    from test_optional_tts_setup import _junction

    sandbox_dir = tmp_path / "sandbox"
    sandbox_dir.mkdir()
    if not _junction(sandbox_dir / "door", protected):
        pytest.skip("cannot create a junction here")
    with write_tripwire.armed([protected]) as attempts:
        with pytest.raises(PermissionError, match="write tripwire"):
            (sandbox_dir / "door" / "planted.txt").write_text("x", encoding="utf-8")
    assert not (protected / "planted.txt").exists()
    assert [path for _, path in attempts] == [str(sandbox_dir / "door" / "planted.txt")]  # and reported as this layer's


def test_a_refused_bytecode_cache_write_is_not_reported_as_the_tests_attempt(protected):
    import importlib.util

    source = protected / "cache_probe.py"
    source.write_text("VALUE = 73\n", encoding="utf-8")
    spec = importlib.util.spec_from_file_location("cache_probe", source)
    module = importlib.util.module_from_spec(spec)
    start = len(write_tripwire.refusals)
    # Exercise the actual frozen CPython writer, even under the guarded runner's -B.
    with pytest.MonkeyPatch.context() as patch, write_tripwire.armed([protected]) as attempts:
        patch.setattr(sys, "dont_write_bytecode", False)
        spec.loader.exec_module(module)
    assert module.VALUE == 73 and len(write_tripwire.refusals) > start
    assert attempts == []
    assert not (protected / "__pycache__").exists()


def test_the_stage1_slip_is_now_stopped_at_the_write_itself(protected, monkeypatch):
    """P05B Stage 1: ``monkeypatch.undo()`` also undid the sandbox's ``repo_root`` redirect, and the next line ran
    ``mkdir`` on the real ``.venv/engines/qwen3``. Reproduced against a disposable 'production' root. (v0.9.0 P01-C: the
    folder made is now an engine environment that still exists, Kokoro's ``.venv-engines/kokoro``.)"""
    def engine_folder() -> Path:
        return kokoro_env.env_dir(runtime_support.repo_root())  # derived from the root at every call

    (protected / ".venv").mkdir()
    sandbox_root = protected.parent / "sandbox"
    (sandbox_root / ".venv").mkdir(parents=True)
    monkeypatch.setattr(runtime_support, "repo_root", lambda: protected)  # what the real value would be
    inner = pytest.MonkeyPatch()
    inner.setattr(runtime_support, "repo_root", lambda: sandbox_root)  # the sandbox redirect
    assert engine_folder().is_relative_to(sandbox_root)
    inner.undo()  # the slip: the redirect is gone
    with write_tripwire.armed([protected]) as attempts:
        with pytest.raises(PermissionError, match="write tripwire"):
            engine_folder().mkdir(parents=True)
    assert attempts and not (protected / ".venv-engines").exists()
    # The corrected pattern: a scoped patch is undone alone, and the sandbox redirect survives -- even a fault inside.
    monkeypatch.setattr(runtime_support, "repo_root", lambda: sandbox_root)
    with pytest.raises(RuntimeError):
        with monkeypatch.context() as patch:
            patch.setattr(assets, "KOKORO_REVISION", "9" * 40)
            raise RuntimeError("a fault injected mid-test")
    assert runtime_support.repo_root() == sandbox_root and assets.KOKORO_REVISION != "9" * 40


def _undo_calls(source: str) -> list[int]:
    return [node.lineno for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "undo"
            and isinstance(node.func.value, ast.Name) and node.func.value.id == "monkeypatch"]


def test_no_optional_setup_test_calls_monkeypatch_undo():
    for name in ("test_optional_tts_setup.py", "test_optional_setup_acquisition.py"):
        assert _undo_calls((Path(__file__).parent / name).read_text(encoding="utf-8")) == [], name
    assert _undo_calls("def t(monkeypatch):\n    monkeypatch.undo()\n") == [2]  # negative control: it would be seen


def test_the_production_roots_cover_both_environments_runtime_data_and_bundled_assets():
    import conftest

    roots = {Path(p) for p in conftest.PRODUCTION_WRITE_ROOTS}
    for must in (REPO / ".venv", REPO / ".venv-qwen3", REPO / "files" / "runtime-data",
                 REPO / "src" / "act" / "resources" / "voices", REPO / "src" / "act" / "features" / "tts" / "engines"):
        assert must in roots
    assert write_tripwire._armed, "this module runs with the production tripwire armed"
    armed = {root for layer in write_tripwire._armed for root in layer}
    for real in (REPO / ".venv" / "engines" / "qwen3", REPO / "files" / "runtime-data" / "models" / "huggingface",
                 REPO / "files" / "runtime-data" / "optional-setup"):
        assert write_tripwire._inside(write_tripwire._norm(str(real)), tuple(armed))


def test_the_write_boundary_refuses_outside_paths_and_links_on_the_way(world, tmp_path):
    from test_optional_tts_setup import _junction

    hub_root = assets.hf_hub_root()
    hub_root.mkdir(parents=True)
    osa._require_inside(world, hub_root, hub_root / "models--a--b" / "snapshots" / "c" / "f.bin")  # fine
    with pytest.raises(osa.AcquisitionRefused, match="outside"):
        osa._require_inside(world, hub_root, world / "files" / "elsewhere.bin")
    with pytest.raises(osa.AcquisitionRefused, match="outside"):
        osa._require_inside(world, hub_root, hub_root / ".." / ".." / "escaped.bin")
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    if not _junction(hub_root / "models--x--y", outside):
        pytest.skip("cannot create a junction here")
    with pytest.raises(osa.AcquisitionRefused, match="link"):
        osa._require_inside(world, hub_root, hub_root / "models--x--y" / "f.bin")


def test_the_acquirer_checks_containment_at_each_write_not_once(world, server, monkeypatch, tmp_path):
    """A link swapped into the cache between planning and writing is caught at the write: nothing lands outside."""
    from test_optional_tts_setup import _junction

    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    outside = tmp_path / "elsewhere"
    outside.mkdir()
    snapshot = assets.snapshot_dir(assets.kokoro_set())
    snapshot.parent.mkdir(parents=True)
    if not _junction(snapshot, outside):
        pytest.skip("cannot create a junction here")
    report = acquirer(pip).acquire(plan, osu.consent_for(plan), progress=lambda e: None, cancel_check=lambda: False)
    assert not report.completed and "link" in report.detail
    assert list(outside.iterdir()) == [] and server.paths() == []


# =========================================================================== #
# Task B — the four real acquisition paths
# =========================================================================== #
def test_kokoro_alone_is_fetched_at_its_pinned_commit_verified_recorded_and_proved(world, server):
    pip = FakePip()
    code, result, acq = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert code == 0 and result["state"] == proto.SUCCEEDED and result["verified"] == [K], result
    kokoro = assets.kokoro_set()
    expected = sorted(hub_path(kokoro, name) for name in kokoro.files) + [WHEEL_PATH]
    assert sorted(fetched(server)) == sorted(expected)
    assert all("/resolve/main/" not in p for p in fetched(server))  # never a moving branch
    assert assets.assess(kokoro, kokoro.files) == {n: (assets.READY, "") for n in kokoro.files}
    record = json.loads(assets.record_path(kokoro).read_text(encoding="utf-8"))
    assert record["revision"] == kokoro.revision and set(record["files"]) == set(kokoro.files)
    (cmd,), (requirement,) = pip.commands, pip.requirements
    # v0.8.2 Phase 5C: uv installs it, offline and hash-checked, into the Kokoro engine's own environment.
    from act.runtime.env import kokoro_env, uv as uv_runner

    for flag in ("--no-deps", "--no-index", "--require-hashes", "--offline"):
        assert flag in cmd
    assert cmd[:3] == [str(uv_runner.uv_exe(world)), "pip", "install"]
    assert cmd[cmd.index("--python") + 1] == str(kokoro_env.python(world))
    assert requirement.startswith(f"{assets.SPACY_ENGLISH} @ file:///") and \
        requirement.rstrip().endswith(f"--hash=sha256:{assets.SPACY_WHEEL_SHA256}")
    assert not (proto.exchange_root(world) / "downloads" / assets.SPACY_WHEEL_NAME).exists()  # nothing left staged
    # The verified wheel is kept beside the models, so a rebuilt .venv can get the model back offline.
    assert assets.kept_spacy_wheel() == assets.spacy_store_dir() / assets.SPACY_WHEEL_NAME
    assert component(result["plan"], K)["readiness"] == proto.READY
    assert [opener_.requested for opener_ in acq.openers if opener_.requested]  # through the scoped door only


def test_the_spacy_install_holds_the_kokoro_runtime_lock_and_is_refused_while_a_worker_runs(world, server):
    """v0.8.2 Phase 5D (correcting 5C): installing the English model changes the Kokoro environment, so it takes the
    Kokoro runtime-use lock after staging the wheel. A worker blocks uv, and uv holds the lock until it returns."""
    from act.runtime.env import leases as engine_lease

    worker = kokoro_env.hold_runtime_lock(world)  # what a running Kokoro worker holds
    pip = FakePip()
    try:
        with pytest.raises(osa.AcquisitionError, match="using the Kokoro voice engine right now"):
            acquirer(pip)._acquire_spacy(world, lambda e: None, lambda: False)
        assert server.paths() == [WHEEL_PATH]
        assert (proto.exchange_root(world) / "downloads" / assets.SPACY_WHEEL_NAME).read_bytes() == WHEEL
        assert pip.commands == [] and pip.versions[assets.SPACY_ENGLISH] is None, "the environment was not touched"
    finally:
        worker.release()
    held_during: list = []

    def install(cmd, **kwargs):
        probe = engine_lease.FileLock(kokoro_env.engine_lock_path(world))
        held_during.append(not probe.acquire())
        probe.release()
        return pip(cmd, **kwargs)

    acquirer(pip, runner=install)._acquire_spacy(world, lambda e: None, lambda: False)
    assert held_during == [True] and pip.versions[assets.SPACY_ENGLISH] == "3.8.0"
    after = engine_lease.FileLock(kokoro_env.engine_lock_path(world))
    assert after.acquire(), "released once the install is done"
    after.release()


def test_a_kept_verified_wheel_is_reinstalled_without_downloading_it_again(world, server):
    """A rebuilt .venv lost only the installed English model: the wheel kept from the earlier install is reused."""
    store = assets.spacy_store_dir()
    store.mkdir(parents=True)
    (store / assets.SPACY_WHEEL_NAME).write_bytes(WHEEL)
    pip = FakePip()
    code, result, _acq = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert code == 0 and result["state"] == proto.SUCCEEDED, result
    assert WHEEL_PATH not in fetched(server)  # not downloaded again
    assert pip.wheels == [store / assets.SPACY_WHEEL_NAME] and assets.kept_spacy_wheel() is not None


def test_the_current_spacy_model_is_an_effect_free_no_op_even_with_invalid_identity(world, server):
    (kokoro_env.env_dir(world) / "pyvenv.cfg").unlink()
    assert engine_env.identity_problem(world, "kokoro")
    pip = FakePip(installed=assets.SPACY_ENGLISH_VERSION)
    acquisition = acquirer(pip)
    acquisition._acquire_spacy(world, pytest.fail, lambda: False)
    assert pip.commands == [] and server.paths() == [] and acquisition.openers == []
    assert not (proto.exchange_root(world) / "downloads").exists()
    assert not kokoro_env.engine_lock_path(world).exists()


@pytest.mark.parametrize("damage", ["size", "content", "directory"])
def test_a_kept_wheel_that_is_not_exactly_the_approved_file_is_never_used(world, server, damage):
    store = assets.spacy_store_dir()
    store.mkdir(parents=True)
    kept = store / assets.SPACY_WHEEL_NAME
    if damage == "size":
        kept.write_bytes(WHEEL + b"x")
    elif damage == "content":
        kept.write_bytes(WHEEL[:-1] + bytes([WHEEL[-1] ^ 1]))
    else:
        kept.mkdir()
    assert assets.kept_spacy_wheel() is None
    pip = FakePip()
    code, result, _acq = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert WHEEL_PATH in fetched(server)  # the approved file is downloaded instead
    assert pip.wheels and pip.wheels[0] != kept


def test_nothing_selected_acquires_nothing(world, server):
    request = proto.new_request(proto.ACTION_PLAN, [], session=SESSION)
    code, result = run_main(world, request, facts=facts(), acquirer=acquirer())
    assert code == 0 and result["plan"]["acquire_units"] == [] and server.paths() == []


# (v0.9.0 P01-C: test_both_components_together_install_once_each_and_fetch_no_file_twice was all four components, the
# two Qwen3 ones through one call of their shared installer; until P01-D it was Kokoro and Chatterbox Turbo, and
# test_chatterbox_alone_fetches_exactly_the_files_turbo_loads pinned Turbo's own files. Two components installed together,
# each once and no file twice, is test_omnivoice_setup.py's test_omnivoice_and_kokoro_install_together_each_once.)


def test_everything_already_ready_downloads_nothing_and_runs_no_pip(world, server):
    install_kokoro(world)
    pip = FakePip(installed="3.8.0")
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert result["state"] == proto.SUCCEEDED and server.paths() == [] and pip.commands == []


def test_mixed_damaged_and_missing_files_fetch_only_those_under_repair_consent(world, server):
    snapshot = install_kokoro(world, without={"voices/af_heart.pt"})
    (snapshot / "kokoro-v1_0.pth").write_bytes(b"x" * 40)  # same size, wrong bytes
    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    assert component(plan, K)["consent_scope"] == proto.SCOPE_REPAIR
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY)
    kokoro = assets.kokoro_set()
    assert sorted(fetched(server)) == sorted([hub_path(kokoro, "kokoro-v1_0.pth"), hub_path(kokoro, "voices/af_heart.pt")])
    assert result["state"] == proto.SUCCEEDED and (snapshot / "kokoro-v1_0.pth").read_bytes() == b"k" * 40


def test_a_consent_given_to_the_first_run_estimate_acquires_only_what_is_still_missing(world, server):
    install_kokoro(world, without={assets.kokoro_voice_name(v) for v in osu.kokoro_roster()})
    pip = FakePip()
    shown = osu.plan_to_json(osu.estimate([K]))
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=osu.consent_for(shown))
    code, result = run_main(world, request, facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acquirer(pip),
                            health=lambda c: KOKORO_HEALTHY)
    assert result["state"] == proto.SUCCEEDED
    assert not any(p.endswith(("config.json", "kokoro-v1_0.pth")) for p in fetched(server))


# =========================================================================== #
# Task C — pinned sources: drift, hash, size, spaCy
# =========================================================================== #
def test_a_plan_unit_naming_any_other_source_is_refused_before_any_network(world, server):
    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    consent = osu.consent_for(plan)
    drifted = json.loads(json.dumps(plan))
    unit(drifted, "kokoro-model")["source"] = f"hf:{assets.KOKORO_REPO}@main"
    with pytest.raises(osa.AcquisitionRefused, match="source"):
        acquirer(pip).acquire(drifted, consent, progress=lambda e: None, cancel_check=lambda: False)
    outside = json.loads(json.dumps(plan))
    outside["acquire_units"].append(osu.OMNIVOICE_MODEL_UNIT)  # not in the consent
    with pytest.raises(osa.AcquisitionRefused, match="does not cover"):
        acquirer(pip).acquire(outside, consent, progress=lambda e: None, cancel_check=lambda: False)
    assert server.paths() == []


@pytest.mark.parametrize("retired, engine", [("qwen3-customvoice", "qwen3"), ("qwen3-base", "qwen3"),
                                             ("chatterbox", "chatterbox")])
def test_a_plan_unit_serving_a_retired_component_is_refused_before_the_disk_network_or_a_process(world, server, retired,
                                                                                                engine):
    """v0.9.0 P01-C (Qwen3) and P01-D (Chatterbox Turbo): whatever a plan or consent names, a unit that serves a removed
    component -- even beside a current one, even with a unit id and source the consent covers -- is refused in the
    engine policy's retired words before free space is measured, anything is fetched or a process starts."""
    from act.runtime import engine_policy

    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    consent = osu.consent_for(plan)
    forged = json.loads(json.dumps(plan))
    unit(forged, "kokoro-model")["components"] = [K, retired]
    measured: list = []
    acq = acquirer(pip, disk_free=lambda path: measured.append(path) or 10**12)
    with pytest.raises(osa.AcquisitionRefused) as caught:
        acq.acquire(forged, consent, progress=lambda e: None, cancel_check=lambda: False)
    assert str(caught.value) == engine_policy.not_offered_message(engine)
    assert "no longer part of this app" in str(caught.value)
    assert server.paths() == [] and pip.commands == [] and measured == []
    assert not assets.snapshot_dir(assets.kokoro_set()).exists()


def test_the_scoped_opener_refuses_any_url_outside_the_confirmed_files():
    door = osa.ScopedOpener(["https://example.invalid/allowed"], base=lambda request: "opened")
    assert door(types.SimpleNamespace(full_url="https://example.invalid/allowed")) == "opened"
    with pytest.raises(osa.AcquisitionRefused):
        door(types.SimpleNamespace(full_url="https://huggingface.co/hexgrad/Kokoro-82M/resolve/main/config.json"))
    assert door.requested == ["https://example.invalid/allowed"]
    assert not issubclass(osa.AcquisitionRefused, (OSError, ValueError))  # never retried by the downloader


@pytest.mark.parametrize("fault", ["wrong-bytes", "wrong-size"])
def test_a_served_file_that_is_not_the_pinned_one_is_never_installed(world, server, fault):
    kokoro = assets.kokoro_set()
    path = hub_path(kokoro, "kokoro-v1_0.pth")
    if fault == "wrong-bytes":
        server.wrong_bytes.add(path)
    else:
        server.files[path] = b"k" * 41
    code, result, _ = install(world, [K], FakePip(installed="3.8.0"), health=KOKORO_HEALTHY)
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.ACQUISITION_FAILED
    target = assets.snapshot_dir(kokoro) / "kokoro-v1_0.pth"
    assert not target.exists() and not target.with_name(target.name + ".part").exists()  # nothing kept to resume
    assert assets.file_state(kokoro, "kokoro-v1_0.pth")[0] != assets.READY


def test_a_moved_upstream_main_is_never_asked_for(world, server):
    kokoro = assets.kokoro_set()
    server.files[f"/{kokoro.repo}/resolve/main/config.json"] = b"something else entirely"
    install(world, [K], FakePip(installed="3.8.0"), health=KOKORO_HEALTHY)
    assert all(f"/resolve/{kokoro.revision}/" in p for p in fetched(server))


def test_the_wheel_is_verified_before_pip_and_an_invalid_one_never_reaches_pip(world, server):
    server.wrong_bytes.add(WHEEL_PATH)
    install_kokoro(world)
    pip = FakePip()
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert result["state"] == proto.FAILED and pip.commands == []


def test_a_wheel_pip_rejects_is_a_failure_and_nothing_is_claimed(world, server):
    install_kokoro(world)
    pip = FakePip(code=1)
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert result["state"] == proto.FAILED and "could not install the approved spaCy" in result["error"]["message"]
    assert pip.versions[assets.SPACY_ENGLISH] is None and result["verified"] == []
    lock = kokoro_env.hold_runtime_lock(world)
    lock.release()


def test_pip_reporting_another_version_afterwards_is_not_a_success(world, server):
    install_kokoro(world)
    code, result, _ = install(world, [K], FakePip(reports="3.7.1"), health=KOKORO_HEALTHY)
    assert result["state"] == proto.FAILED and "3.7.1" in result["error"]["message"]


@pytest.mark.parametrize("spacy", ["3.9.0", "3.7.5", "3.8.0rc1", None])
def test_an_incompatible_or_absent_spacy_is_never_changed_to_fit(world, server, spacy):
    install_kokoro(world)
    pip = FakePip(spacy=spacy)
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    assert unit(plan, "spacy-english")["state"] == proto.UNVERIFIED  # so Kokoro is not acquirable at all
    with pytest.raises(proto.ProtocolError) as refused:
        osu.consent_for(plan)
    assert refused.value.code == proto.NOT_ACQUIRABLE
    with pytest.raises(osa.AcquisitionError):  # and the acquirer refuses on its own too, before any download or pip
        acquirer(pip)._acquire_spacy(world, lambda e: None, lambda: False)
    assert pip.commands == [] and server.paths() == []


#: The platform this suite runs on, read at import, before any sandbox answers Windows.
HOST_PLATFORM = sys.platform
REAL_KOKORO_ASSESS = kokoro_env.assess


@pytest.mark.skipif(os.name == "nt", reason="python -m venv makes interpreter links only off Windows")
@pytest.mark.parametrize("foreign", [False, True], ids=["this-copys-python", "another-copys-python"])
def test_the_spacy_step_runs_pip_only_from_this_copys_venv_link(world, server, tmp_path, monkeypatch, foreign):
    """The P4C ownership cases at the current boundary, uv installing into Kokoro's sibling environment."""
    monkeypatch.setattr(sys, "platform", HOST_PLATFORM)
    monkeypatch.setattr(kokoro_env, "assess", REAL_KOKORO_ASSESS)
    env = kokoro_env.env_dir(world)
    shutil.rmtree(env)
    base = own_base_python(world)
    make_venv(base, env)
    record_engine(world, "kokoro")  # this copy's own environment, laid out the way uv does on a Mac
    cfg = env / "pyvenv.cfg"
    cfg.write_text(cfg.read_text(encoding="utf-8") + f"uv = {uv_runner.UV_VERSION}\n", encoding="utf-8")
    python = kokoro_env.python(world)
    assert engine_env.identity_problem(world, "kokoro") == ""
    assert kokoro_env.assess(world).state == kokoro_env.NOT_READY  # no readiness receipt is needed for this unit
    assert python.is_symlink() and python.resolve(strict=True) == base.resolve(strict=True)
    pip = FakePip()
    acquisition = acquirer(pip)
    staging = proto.exchange_root(world) / "downloads"
    lock = kokoro_env.engine_lock_path(world)
    if foreign:
        other = tmp_path / "other-copy"
        other_python = own_base_python(other)
        before = other_python.stat()
        relink(env / "bin" / "python3.12", other_python)
        assert python.resolve(strict=True) == other_python.resolve(strict=True)
        # Only the live link was changed; since v0.9.0 P02-C the engine's identity check itself also refuses it.
        assert engine_env.identity_problem(world, "kokoro") == \
            "its interpreter is a link that does not lead to this copy's own Python"
        with pytest.raises(osa.AcquisitionError, match="interpreter.*this copy"):
            acquisition._acquire_spacy(world, lambda e: None, lambda: False)
        assert pip.commands == [] and server.paths() == [] and acquisition.openers == []
        assert not staging.exists() and not lock.exists()
        assert other_python.stat() == before and not kokoro_env.env_dir(other).exists()
        return
    acquisition._acquire_spacy(world, lambda e: None, lambda: False)
    (cmd,) = pip.commands
    assert cmd[:3] == [str(uv_runner.uv_exe(world)), "pip", "install"]
    assert cmd[cmd.index("--python") + 1] == str(python)
    assert {"--offline", "--no-index", "--no-deps", "--require-hashes"} <= set(cmd)
    assert pip.wheels == [staging / assets.SPACY_WHEEL_NAME]
    wheel_uri = pip.wheels[0].resolve().as_uri()
    assert pip.requirements == [f"{assets.SPACY_ENGLISH} @ {wheel_uri} --hash=sha256:{assets.SPACY_WHEEL_SHA256}\n"]
    assert server.paths() == [WHEEL_PATH] and assets.kept_spacy_wheel().read_bytes() == WHEEL
    assert not list(staging.iterdir())
    assert pip.versions[assets.SPACY_ENGLISH] == assets.SPACY_ENGLISH_VERSION


@pytest.mark.parametrize("damage", ["foreign-home", "other-environment", "other-executable",
                                    "linked-interpreter-dir", "after-transfer"])
def test_the_spacy_unit_refuses_invalid_or_changed_kokoro_identity(world, server, tmp_path, damage):
    python = kokoro_env.python(world)
    cfg = kokoro_env.env_dir(world) / "pyvenv.cfg"
    good_cfg = cfg.read_text(encoding="utf-8")
    foreign_home = uv_runner.managed_venv_home(tmp_path / "other-copy")
    bad_cfg = good_cfg.replace(str(uv_runner.managed_venv_home(world)), str(foreign_home))
    assert engine_env.identity_problem(world, "kokoro") == ""
    selected = None
    if damage == "foreign-home":
        cfg.write_text(bad_cfg, encoding="utf-8")
        assert "not on this copy's managed Python" in engine_env.identity_problem(world, "kokoro")
    elif damage == "other-environment":
        selected = proto.main_console_python(world)
    elif damage == "other-executable":
        selected = python.with_name("other.exe")
        selected.write_bytes(b"other executable")
    elif damage == "linked-interpreter-dir":
        from test_optional_tts_setup import _junction

        outside = tmp_path / "interpreter-dir"
        python.parent.rename(outside)
        assert _junction(python.parent, outside)
        assert "interpreter is reached through a link" in engine_env.identity_problem(world, "kokoro")
    if selected is not None:
        assert selected.is_file() and engine_env.identity_problem(world, "kokoro") == ""

    def progress(event):
        if damage == "after-transfer" and event["step"] == "install":
            assert server.paths() == [WHEEL_PATH]
            cfg.write_text(bad_cfg, encoding="utf-8")

    pip = FakePip()
    acquisition = acquirer(pip, python=selected)
    with pytest.raises(osa.AcquisitionError, match="Kokoro.*(managed Python|interpreter)"):
        acquisition._acquire_spacy(world, progress, lambda: False)
    assert pip.commands == [] and pip.versions[assets.SPACY_ENGLISH] is None
    staging = proto.exchange_root(world) / "downloads"
    if damage == "after-transfer":
        assert server.paths() == [WHEEL_PATH]
        assert (staging / assets.SPACY_WHEEL_NAME).read_bytes() == WHEEL
        assert not (staging / "spacy-english-requirement.txt").exists()
        lock = kokoro_env.hold_runtime_lock(world)
        lock.release()
    else:
        assert server.paths() == [] and acquisition.openers == [] and not staging.exists()
        assert not kokoro_env.engine_lock_path(world).exists()
    if damage == "linked-interpreter-dir":
        assert list(outside.iterdir()) == [outside / python.name]


def test_a_consented_kokoro_repair_restores_identity_before_the_spacy_unit_runs(world, server, tmp_path, monkeypatch):
    monkeypatch.setattr(kokoro_env, "assess", REAL_KOKORO_ASSESS)
    env = kokoro_env.env_dir(world)
    (env / "pyvenv.cfg").write_text(
        f"home = {uv_runner.managed_venv_home(tmp_path / 'other-copy')}\n"
        f"uv = {uv_runner.UV_VERSION}\ninclude-system-site-packages = false\n", encoding="utf-8")
    install_kokoro(world)
    pip = FakePip()
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    assert unit(plan, osu.KOKORO_ENGINE_UNIT)["state"] == proto.DAMAGED
    assert plan["acquire_units"] == [osu.KOKORO_ENGINE_UNIT, "spacy-english"]

    def build(root, run, **kwargs):
        assert root == world and server.paths() == [] and pip.commands == []
        lock = kokoro_env.hold_runtime_lock(root)
        try:
            make_uv_engine(env, root)
        finally:
            lock.release()
        return kokoro_env.Result(True, "repaired", installed=True, proved=True)

    report = acquirer(pip, kokoro_build=build).acquire(
        plan, osu.consent_for(plan), progress=lambda e: None, cancel_check=lambda: False)
    assert report.completed and list(report.units) == plan["acquire_units"], report
    assert server.paths() == [WHEEL_PATH] and len(pip.commands) == 1
    assert engine_env.identity_problem(world, "kokoro") == ""


def test_another_installed_english_model_is_reported_not_replaced(world):
    state, detail = assets.spacy_english_state(lambda n: {"spacy": "3.8.16", assets.SPACY_ENGLISH: "3.7.1"}.get(n))
    assert state == proto.UNVERIFIED and "not replaced" in detail
    assert assets.parse_version("3.8.16") == (3, 8, 16) and assets.parse_version("3.8") is None


def test_the_real_pins_are_the_approved_ones():
    """The owner's spaCy ruling and the Stage 1 measured identities, pinned exactly (not the stand-ins)."""
    real = assets  # no tiny_assets fixture here: these are the module's own constants
    assert real.SPACY_WHEEL_URL == ("https://github.com/explosion/spacy-models/releases/download/en_core_web_sm-3.8.0/"
                                    "en_core_web_sm-3.8.0-py3-none-any.whl")
    assert real.SPACY_WHEEL_SIZE == 12_806_118
    assert real.SPACY_WHEEL_SHA256 == "1932429db727d4bff3deed6b34cfc05df17794f4a52eeb26cf8928f7c1a0fb85"
    assert real.SPACY_COMPATIBLE == ((3, 8, 0), (3, 9, 0)) and real.SPACY_ENGLISH_VERSION == "3.8.0"
    assert real.KOKORO_REVISION == "f3ff3571791e39611d31c381e3a41a3af07b4987"
    assert real.KOKORO_FILES["kokoro-v1_0.pth"] == (
        327_212_226, "496dba118d1a58f5f3db2efc88dbdc216e0483fc89fe6e47ee1f2c53f18ad1e4")
    assert len(real.KOKORO_FILES) == 11
    assert all(len(sha) == 64 and size > 0 for size, sha in real.KOKORO_FILES.values())
    # v0.9.0 P01-D: Chatterbox Turbo's pinned model (ResembleAI/chatterbox-turbo, nine files) went with the engine.
    for gone in ("CHATTERBOX_REPO", "CHATTERBOX_REVISION", "CHATTERBOX_FILES", "chatterbox_set", "chatterbox_model_dir"):
        assert not hasattr(real, gone), gone
    # never unconditional: no uv project the app installs from depends on or locks the English model (it is the kept,
    # consented wheel, installed into the Kokoro environment after each sync)
    import tomllib

    engines = REPO / "env" / "projects"
    for project in (REPO / "env" / "pyproject.toml", *engines.glob("*/pyproject.toml")):
        data = tomllib.loads(project.read_text(encoding="utf-8"))
        specs = [*data["project"]["dependencies"], *data.get("tool", {}).get("uv", {}).get("constraint-dependencies", [])]
        assert not [s for s in specs if s.lower().replace("_", "-").startswith("en-core-web-sm")], project
    for lock in (REPO / "env" / "uv.lock", *engines.glob("*/uv.lock")):
        names = {p["name"].lower().replace("_", "-") for p in tomllib.loads(lock.read_text(encoding="utf-8"))["package"]}
        assert "en-core-web-sm" not in names, lock


# =========================================================================== #
# Task C — first use can never download
# =========================================================================== #
@pytest.fixture
def fake_kokoro(monkeypatch):
    """Fake ``kokoro``/``torch`` modules: a KModel/KPipeline that record how they were built, and whose Hub path fails."""
    built: dict = {"models": [], "pipelines": []}

    def no_hub(*args, **kwargs):
        raise AssertionError("hf_hub_download was reached")

    class KModel:
        def __init__(self, repo_id=None, config=None, model=None):
            if not config or not model:
                no_hub()
            built["models"].append({"repo_id": repo_id, "config": config, "model": model})

        def to(self, device):
            return self

        def eval(self):
            return self

    class KPipeline:
        def __init__(self, lang_code, repo_id=None, model=True):
            if model is True:
                no_hub()
            built["pipelines"].append({"lang": lang_code, "model": model})
            self.voices = {}

        def load_single_voice(self, voice):
            if not voice.endswith(".pt"):
                no_hub()
            self.voices[voice] = f"pack:{Path(voice).name}"
            return self.voices[voice]

    kokoro = types.ModuleType("kokoro")
    kokoro.KModel, kokoro.KPipeline = KModel, KPipeline
    torch = types.ModuleType("torch")
    torch.cuda = types.SimpleNamespace(is_available=lambda: False)
    monkeypatch.setitem(sys.modules, "kokoro", kokoro)
    monkeypatch.setitem(sys.modules, "torch", torch)
    from act.runtime.assets import espeak_data

    monkeypatch.setattr(espeak_data, "configure", lambda *a, **k: None)
    return built


def imported_as_on_this_host(name: str) -> types.ModuleType:
    """Production module *name*, imported as the app imports it: under the platform this process really runs on.

    The sandbox answers Windows for product policy, but a native library a module loads at import is found by the
    real platform, as in the app, whose ``sys.platform`` never changes. Imported inside the simulation, ``soundfile``
    (``kokoro_synth`` loads it at import, as ``chatterbox_synth`` did until v0.9.0 P01-D) looked for libsndfile the Windows way and, failing,
    reached ``shutil.which``'s Windows branch, which needs ``_winapi``: these tests passed only after another module had
    imported it first. The policy answer resumes as soon as the import is done; on Windows nothing differs."""
    with pytest.MonkeyPatch.context() as host:
        host.setattr(sys, "platform", HOST_PLATFORM)
        return importlib.import_module(name)


def test_a_kokoro_pipeline_is_built_from_the_verified_local_files_only(world, fake_kokoro, monkeypatch):
    kokoro_synth = imported_as_on_this_host("act.features.tts.engines.kokoro")

    install_kokoro(world)
    monkeypatch.setattr(assets, "installed_version", lambda name: "3.8.0")
    pipeline = kokoro_synth._instantiate_pipeline("a")
    (model,) = fake_kokoro["models"]
    snapshot = assets.snapshot_dir(assets.kokoro_set())
    assert Path(model["config"]) == snapshot / "config.json" and Path(model["model"]) == snapshot / "kokoro-v1_0.pth"
    pack = pipeline.load_single_voice("af_heart")  # by id, exactly as the pipeline asks for it
    assert pack == "pack:af_heart.pt" and pipeline.voices["af_heart"] == pack


def test_a_missing_or_wrong_kokoro_file_is_refused_not_downloaded(world, fake_kokoro, monkeypatch):
    kokoro_synth = imported_as_on_this_host("act.features.tts.engines.kokoro")

    monkeypatch.setattr(assets, "installed_version", lambda name: "3.8.0")
    with pytest.raises(assets.AssetsUnavailable, match="Nothing was downloaded"):
        kokoro_synth._instantiate_pipeline("a")
    assert fake_kokoro["models"] == [] and fake_kokoro["pipelines"] == []
    snapshot = install_kokoro(world, without={"voices/af_bella.pt"})
    pipeline = kokoro_synth._instantiate_pipeline("a")
    with pytest.raises(assets.AssetsUnavailable):
        pipeline.load_single_voice("af_bella")  # a missing voice: refused at first use, not fetched
    with pytest.raises(assets.AssetsUnavailable, match="approved"):
        pipeline.load_single_voice("zf_unknown")  # a voice with no pinned identity is never fetched either
    (snapshot / "config.json").write_bytes(b"x" * 4)  # same size, wrong content
    with pytest.raises(assets.AssetsUnavailable, match="SHA-256"):
        kokoro_synth._instantiate_pipeline("a")


def test_a_missing_english_model_is_refused_before_misaki_could_pip_install_it(world, fake_kokoro, monkeypatch):
    kokoro_synth = imported_as_on_this_host("act.features.tts.engines.kokoro")

    install_kokoro(world)
    downloads: list = []
    spacy = types.ModuleType("spacy")
    spacy.cli = types.SimpleNamespace(download=lambda name: downloads.append(name))
    monkeypatch.setitem(sys.modules, "spacy", spacy)
    monkeypatch.setattr(assets, "installed_version", lambda name: None)
    with pytest.raises(assets.AssetsUnavailable, match="en_core_web_sm"):
        kokoro_synth._instantiate_pipeline("a")
    assert downloads == [] and fake_kokoro["pipelines"] == []


def test_a_refusal_is_not_mistaken_for_a_broken_engine(world, fake_kokoro, monkeypatch):
    """It is neither retried as a first-load Application Control block nor allowed to forget the dependency proof."""
    kokoro_synth = imported_as_on_this_host("act.features.tts.engines.kokoro")

    forgotten: list = []
    monkeypatch.setattr(kokoro_synth, "_forget_kokoro_proof", lambda: forgotten.append(1))
    monkeypatch.setattr(kokoro_synth, "_PIPELINE_CACHE", {})
    monkeypatch.setattr(kokoro_synth, "_first_pipeline_load_attempted", False)
    monkeypatch.setattr(assets, "installed_version", lambda name: "3.8.0")
    slept: list = []
    monkeypatch.setattr(kokoro_synth.time, "sleep", lambda s: slept.append(s))
    with pytest.raises(assets.AssetsUnavailable):
        kokoro_synth._get_pipeline("a")
    assert forgotten == [] and slept == []
    assert not issubclass(assets.AssetsUnavailable, (RuntimeError, OSError, ImportError))
    # v0.8.2 Phase 5C: synthesis runs in the Kokoro engine's worker; with that environment absent it refuses the same
    # way before anything is started.
    kokoro_engine(world, monkeypatch, state="absent")
    with pytest.raises(assets.AssetsUnavailable):
        kokoro_synth.synthesize_text_to_mp3("Hello.", str(world / "out.mp3"), voice_id="af_heart")


# (Until v0.9.0 P01-D test_chatterbox_loads_from_the_verified_pinned_folder_never_from_pretrained pinned Chatterbox
# Turbo's local load; Kokoro's is test_a_kokoro_pipeline_is_built_from_the_verified_local_files_only above.)


def test_no_production_module_reaches_a_lazy_download_entry_point():
    """AST guard: only the consented acquirer may name a downloader; inference names none of the lazy entry points.
    (v0.9.0 P01-D: chatterbox_synth.py, guarded here too, was removed with the engine.)"""
    banned = {"from_pretrained", "hf_hub_download", "snapshot_download", "download"}
    assert not (REPO / "scripts" / "tts" / "chatterbox_synth.py").exists()
    for name in ("features/tts/engines/kokoro.py", "runtime/setup/model_assets.py"):
        tree = ast.parse((REPO / "src" / "act" / name).read_text(encoding="utf-8"))
        called = {node.func.attr for node in ast.walk(tree)
                  if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
        called |= {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
        assert not banned & called, (name, banned & called)


# =========================================================================== #
# Task D — health, busy, progress, cancellation, recovery
# =========================================================================== #
def test_a_lock_is_read_without_ever_being_created(world):
    path = runtime_support.setup_lock_path()
    assert osh.lock_held(path) is False and not path.exists()
    lock = runtime_support.FileLock(path)
    assert lock.acquire()
    try:
        assert osh.lock_held(path) is True
        assert osh.busy_components(ALL) == frozenset(ALL)
    finally:
        lock.release()
    assert osh.lock_held(path) is False
    # An engine's own conversion holds only that engine's voices (v0.9.0 P01-C: was a Qwen3 conversion; OmniVoice's).
    from act.features.tts.engines.omnivoice import runtime as ov

    ov.inference_lock_path().parent.mkdir(parents=True, exist_ok=True)
    inference = runtime_support.FileLock(ov.inference_lock_path())
    assert inference.acquire()
    try:
        assert osh.busy_components((*ALL, proto.OMNIVOICE)) == frozenset({proto.OMNIVOICE})
        assert osh.busy_components(ALL) == frozenset()
    finally:
        inference.release()


def test_a_busy_component_is_refused_and_nothing_is_fetched(world, server):
    lock = runtime_support.FileLock(runtime_support.setup_lock_path())
    assert lock.acquire()
    try:
        request = install_request([K], health=KOKORO_HEALTHY)  # (until v0.9.0 P01-D: Chatterbox Turbo)
        code, result = run_main(world, request, acquirer=acquirer())  # the worker's own facts: real locks
    finally:
        lock.release()
    assert result["state"] == proto.REFUSED and result["error"]["code"] == proto.NOT_ACQUIRABLE
    assert "busy" in result["error"]["message"] and server.paths() == []


def test_a_concurrent_installer_is_refused_by_the_install_lock(world, server):
    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    with setup_support.InstallLock():
        report = acquirer(pip).acquire(plan, osu.consent_for(plan), progress=lambda e: None,
                                       cancel_check=lambda: False)
    assert not report.completed and "already being installed" in report.detail and server.paths() == []


def runner_lines(lines, *, code=0, hang=False):
    def run(cmd, *, env, cwd, on_line, cancel_check):
        run.calls.append({"cmd": [str(c) for c in cmd], "env": env, "cwd": cwd})
        if hang:
            while not cancel_check():
                time.sleep(0.01)
            raise setup_support.SetupCancelled()
        for line in lines:
            on_line(line)
        return code
    run.calls = []
    return run


def test_the_engine_probes_are_offline_bounded_and_tri_state(world):
    ok = runner_lines(['OK:{"english_model": true, "weights": true}'])
    assert osh.kokoro_health(world, cancel_check=lambda: False, runner=ok) == (True, "ok")
    (call,) = ok.calls
    from act.runtime.env import kokoro_env

    # v0.8.2 Phase 5C: Kokoro's probe runs in the Kokoro engine's own interpreter. (Until v0.9.0 P01-D Chatterbox
    # Turbo's probe was pinned here too, its cancel among them; the cancel is Kokoro's now.)
    assert call["cmd"][:4] == [str(kokoro_env.python(world)), "-E", "-s", "-c"]
    assert call["env"]["HF_HUB_OFFLINE"] == "1" and call["env"]["TRANSFORMERS_OFFLINE"] == "1"
    assert not any(k.upper().startswith(("PYTHON", "PIP_")) for k in call["env"])
    broken = runner_lines(['BROKEN:{"stage": "import"}'], code=1)
    assert osh.kokoro_health(world, cancel_check=lambda: False, runner=broken)[0] is False
    assert not hasattr(osh, "chatterbox_health")
    started = time.monotonic()
    proved, why = osh.kokoro_health(world, cancel_check=lambda: False, runner=runner_lines([], hang=True),
                                    timeout_s=0.3)
    assert proved is None and "did not finish" in why and time.monotonic() - started < 5  # unverified, never broken
    flag = threading.Event()
    threading.Timer(0.2, flag.set).start()
    proved, why = osh.kokoro_health(world, cancel_check=flag.is_set, runner=runner_lines([], hang=True))
    assert (proved, why) == (None, "cancelled")

    def explodes(cmd, **kwargs):
        raise AssertionError("cannot start")
    assert osh.kokoro_health(world, cancel_check=lambda: False, runner=explodes)[0] is None
    assert not (world / ".venv" / ".kokoro-proof.json").exists()  # a probe never records anything
    assert not (kokoro_env.env_dir(world) / ".kokoro-proof.json").exists()


def test_the_worker_probes_exactly_the_chosen_local_engines(world, probes_are_explicit):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    code, result = run_main(world, request, acquirer=acquirer())
    assert code == 0 and probes_are_explicit == [(K,)]  # asked once, after "started" (until v0.9.0 P01-D: with Turbo)


def test_a_proved_broken_local_engine_gets_no_download(world, server):
    """v0.8.2 Phase 5C: Kokoro's packages are its own environment's, so a proved failure is a damaged engine the
    consented install rebuilds (``act.runtime.env.kokoro_env.build``, from the kept files) -- no model file is downloaded for it.
    Proved working afterwards it is verified; still proved broken, the install fails and verifies nothing. (Until
    v0.9.0 P01-D the still-broken engine was Chatterbox Turbo's, rebuilt beside a repaired Kokoro.)"""
    from act.runtime.env import kokoro_env

    install_kokoro(world)
    built: list = []

    def kokoro_build(root, run, **kwargs):
        built.append(("kokoro", root))
        return kokoro_env.Result(True, "rebuilt", installed=True, proved=True)

    pip = FakePip(installed="3.8.0")
    shown = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, {K: False})))
    assert unit(shown, osu.KOKORO_ENGINE_UNIT)["state"] == proto.DAMAGED  # what the consent covers
    assert unit(shown, "kokoro-model")["state"] == proto.READY  # its files are not part of the repair
    code, result, _ = install(world, [K], pip, health={K: False}, proof=lambda c: {K: True},
                              acq=acquirer(pip, kokoro_build=kokoro_build))
    assert built == [("kokoro", world)]
    assert result["state"] == proto.SUCCEEDED and result["verified"] == [K]  # Kokoro was repaired and works
    code, result, _ = install(world, [K], pip, health={K: False}, proof=lambda c: {K: False},
                              acq=acquirer(pip, kokoro_build=kokoro_build))
    assert built == [("kokoro", world)] * 2
    assert result["state"] == proto.FAILED and result["verified"] == []  # still broken: never a success
    assert component(result["plan"], K)["engine"] is None
    assert "Kokoro" in result["error"]["message"]
    assert not any("Kokoro-82M" in p for p in fetched(server))


@pytest.mark.parametrize("built, stage, opening", [
    (dict(message="the Kokoro packages were installed but did not prove to work (ImportError: boom)", installed=True,
          proved=False), "check", "The files are in place, but the start check did not pass: "),
    (dict(message="the Kokoro packages were installed but did not prove to work (the check could not finish)", installed=True,
          proved=None), "check", "The files are in place, but the start check did not pass: "),
    (dict(message="uv could not install the Kokoro packages (exit 2). no network", installed=False, proved=None), "",
     "The download did not complete: "),
], ids=["installed-check-failed", "installed-check-unfinished", "install-failed"])
def test_a_kokoro_start_check_that_fails_after_a_complete_install_is_not_called_an_incomplete_download(
        world, server, built, stage, opening):
    """P08-C C1b (the Kokoro twin of P08-B's F2). ``engine_env.build_from_cache`` says whether the packages were installed
    (``Result.installed``) before the engine's own start check failed or could not finish; the person is told which, in the
    one wording the OmniVoice engine already uses. A failed install is still a download that did not complete."""
    from act.runtime.env import kokoro_env
    from act.runtime.setup import lifecycle

    install_kokoro(world)
    pip = FakePip(installed="3.8.0")

    def kokoro_build(root, run, **kwargs):
        return kokoro_env.Result(False, **built)

    shown = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, {K: False})))
    report = acquirer(pip, kokoro_build=kokoro_build).acquire(
        shown, osu.consent_for(shown), progress=lambda e: None, cancel_check=lambda: False)
    assert not report.completed and report.stage == stage and built["message"] in report.detail, report
    code, result, _ = install(world, [K], pip, health={K: False}, proof=lambda c: {K: False},
                              acq=acquirer(pip, kokoro_build=kokoro_build))
    message = result["error"]["message"]
    assert result["state"] == proto.FAILED and result["verified"] == [] and message.startswith(opening), message
    assert (lifecycle.STAGE_CHECK == "check") and ("download did not complete" in message) is (stage == "")
    assert not any("Kokoro-82M" in p for p in fetched(server)), "no recovery step changed: nothing was fetched for it"


def test_progress_travels_through_the_worker_events(world, server, capsys):
    from test_optional_tts_setup import events

    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=osu.consent_for(plan))
    run_main(world, request, facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acquirer(pip),
             health=lambda c: KOKORO_HEALTHY)
    progress = [e["payload"] for e in events(capsys, request.request_id) if e["kind"] == "progress"]
    assert progress and progress[-1]["unit"] == plan["acquire_units"][-1]
    # (until v0.9.0 P01-D the unit was Chatterbox Turbo's model; Kokoro's model is its two files, 4 + 40 bytes)
    downloads = [p for p in progress if p["step"] == "download" and p["unit"] == "kokoro-model"]
    assert downloads[-1]["done"] == downloads[-1]["total"] == 44


def cancel_after(root: Path, request: proto.Request, when):
    """A cancel flag published the first time *when(event)* is true."""
    flag = proto.exchange_dir(root, request.request_id) / proto.CANCEL_NAME

    def progress(event):
        if when(event) and not flag.exists():
            proto.publish_once(flag, b"cancel\n")
    return progress


def test_cancel_during_a_transfer_keeps_the_partial_file_for_a_later_consented_resume(world, server):
    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=osu.consent_for(plan))
    acq = acquirer(pip)
    trigger = cancel_after(world, request, lambda e: e.get("step") == "download" and e["done"] >= 8)
    original = osa._Meter.add

    def add(self, count, message=""):
        original(self, count, message)
        trigger({"step": "download", "done": self.done})
    # Scoped to the cancelled install alone (``unittest.mock`` imported here, inside the sandbox's Windows answer, would
    # load asyncio's Windows event loop, which needs ``_overlapped``).
    with pytest.MonkeyPatch.context() as meter:
        meter.setattr(osa._Meter, "add", add)
        code, result = run_main(world, request, facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acq,
                                health=lambda c: KOKORO_HEALTHY)
    assert result["state"] == proto.CANCELLED_STATE and code == proto.EXIT_CODES[proto.CANCELLED_STATE]
    parts = list(assets.snapshot_dir(assets.kokoro_set()).rglob("*.part"))
    assert parts and not assets.record_path(assets.kokoro_set()).exists()  # nothing claimed verified
    # Resuming needs a fresh plan and a fresh confirmation; the partial file is resumed with a Range request.
    server.requests.clear()
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert result["state"] == proto.SUCCEEDED
    assert any(r["range"] for r in server.requests)


def test_a_cut_connection_is_resumed_and_the_whole_file_rehashed(world, server):
    kokoro = assets.kokoro_set()
    server.drop_once[hub_path(kokoro, "kokoro-v1_0.pth")] = 12
    code, result, _ = install(world, [K], FakePip(installed="3.8.0"), health=KOKORO_HEALTHY)
    assert result["state"] == proto.SUCCEEDED
    ranged = [r for r in server.requests if r["path"].endswith("kokoro-v1_0.pth")]
    assert len(ranged) == 2 and ranged[1]["range"] == "bytes=12-"


def test_cancel_during_pip_ends_cancelled_and_installs_nothing(world, server):
    install_kokoro(world)
    pip = FakePip(hang=True)
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=osu.consent_for(plan))
    flag = proto.exchange_dir(world, request.request_id) / proto.CANCEL_NAME
    original = pip.__call__

    def cancel_then_pip(cmd, **kwargs):
        proto.publish_once(flag, b"cancel\n")
        return original(cmd, **kwargs)
    code, result = run_main(world, request, facts=local_facts(pip, KOKORO_HEALTHY),
                            acquirer=acquirer(pip, runner=cancel_then_pip), health=lambda c: KOKORO_HEALTHY)
    assert result["state"] == proto.CANCELLED_STATE and pip.versions[assets.SPACY_ENGLISH] is None


def test_cancel_during_the_health_proof_is_one_cancelled_outcome(world, server):
    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=osu.consent_for(plan))
    flag = proto.exchange_dir(world, request.request_id) / proto.CANCEL_NAME

    def proof(components):
        proto.publish_once(flag, b"cancel\n")
        return {}  # the probe, stopped by the cancel, proved nothing
    code, result = run_main(world, request, facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acquirer(pip),
                            health=proof)
    assert result["state"] == proto.CANCELLED_STATE and result["verified"] == []
    assert assets.file_state(assets.kokoro_set(), "config.json")[0] == assets.READY  # what was fetched is kept


def test_too_little_disk_space_is_refused_before_anything_is_fetched(world, server):
    pip = FakePip(installed="3.8.0")
    # 10 bytes free, less than Kokoro's 89 stand-in bytes alone (until v0.9.0 P01-D: 100, below Chatterbox's 407)
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY, acq=acquirer(pip, disk_free=lambda p: 10))
    assert result["state"] == proto.FAILED and "free disk space" in result["error"]["message"]
    assert server.paths() == []


def test_a_disk_full_error_mid_download_fails_that_component_and_keeps_its_installed_files(world, server):
    # (Until v0.9.0 P01-D a ready Kokoro stayed verified beside a Chatterbox Turbo download that failed; that is held with
    # OmniVoice in test_omnivoice_setup.py. Here the failing download is Kokoro's own last missing voice.)
    install_kokoro(world, without={"voices/af_heart.pt"})
    pip = FakePip(installed="3.8.0")
    before = {p: p.stat().st_mtime_ns for p in assets.snapshot_dir(assets.kokoro_set()).rglob("*") if p.is_file()}

    def full(request):
        raise OSError(errno.ENOSPC, "No space left on device")
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY, acq=acquirer(pip, opener=full))
    assert result["state"] == proto.FAILED and result["verified"] == []
    after = {p: p.stat().st_mtime_ns for p in assets.snapshot_dir(assets.kokoro_set()).rglob("*") if p.is_file()}
    assert after == before  # every file already there is exactly as it was


def test_a_permission_denied_write_is_a_failure_that_changes_nothing_verified(world, server, monkeypatch):
    pip = FakePip(installed="3.8.0")
    real_replace = os.replace

    def denied(src, dst, *args, **kwargs):
        if str(dst).endswith(".pth"):  # (until v0.9.0 P01-D: Chatterbox Turbo's .safetensors)
            raise PermissionError(errno.EACCES, "Access is denied")
        return real_replace(src, dst, *args, **kwargs)
    monkeypatch.setattr(os, "replace", denied)
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert result["state"] == proto.FAILED and not assets.record_path(assets.kokoro_set()).exists()


def test_a_changed_file_behind_a_valid_record_is_hashed_again_and_found_damaged(world, server):
    # (until v0.9.0 P01-D: Chatterbox Turbo's vocab.json; Kokoro's config.json is the same rule)
    code, result, _ = install(world, [K], FakePip(installed="3.8.0"), health=KOKORO_HEALTHY)
    assert result["state"] == proto.SUCCEEDED
    kokoro = assets.kokoro_set()
    path = assets.snapshot_dir(kokoro) / "config.json"
    path.write_bytes(b"x" * 4)  # same size, new content, new timestamp
    assets._HASHED.clear()
    assert assets.file_state(kokoro, "config.json", record=assets._record(kokoro))[0] == assets.DAMAGED
    forged = json.loads(assets.record_path(kokoro).read_text(encoding="utf-8"))
    forged["files"]["config.json"]["mtime_ns"] = path.stat().st_mtime_ns
    forged["files"]["config.json"]["sha256"] = "0" * 64  # a record can never vouch for bytes other than the pin
    assets.record_path(kokoro).write_text(json.dumps(forged), encoding="utf-8")
    assert assets.assess(kokoro, ["config.json"])["config.json"][0] == assets.DAMAGED


def test_a_linked_cache_is_unverified_and_never_acquired_over(world, tmp_path):
    from test_optional_tts_setup import _junction

    outside = tmp_path / "elsewhere-cache"
    outside.mkdir()
    hub_root = assets.hf_hub_root()
    hub_root.parent.mkdir(parents=True, exist_ok=True)
    if not _junction(hub_root, outside):
        pytest.skip("cannot create a junction here")
    data = as_json([K], health=KOKORO_HEALTHY, spacy=True)
    assert unit(data, "kokoro-model")["state"] == proto.UNVERIFIED
    with pytest.raises(proto.ProtocolError):
        osu.consent_for(data)


def test_a_failed_optional_install_leaves_healthy_voices_and_their_files_exactly_as_they_were(world, server):
    # (Until v0.9.0 P01-D the failing download was Chatterbox Turbo's, beside a ready Kokoro that stayed verified; that
    # is held with OmniVoice in test_omnivoice_setup.py. Here Kokoro's own missing voice fails to download, and the
    # voices already installed keep every file exactly as it was.)
    install_kokoro(world, without={"voices/af_heart.pt"})
    pip = FakePip(installed="3.8.0")
    snapshot = assets.snapshot_dir(assets.kokoro_set())
    before = {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in snapshot.rglob("*") if p.is_file()}
    server.status[hub_path(assets.kokoro_set(), "voices/af_heart.pt")] = 404
    code, result, _ = install(world, [K], pip, health=KOKORO_HEALTHY)
    assert result["state"] == proto.FAILED and result["verified"] == [] and "Kokoro" in result["error"]["message"]
    assert {p.name: (p.stat().st_size, p.stat().st_mtime_ns) for p in snapshot.rglob("*") if p.is_file()} == before


def test_forged_stale_or_replayed_consent_acquires_nothing(world, server):
    # (until v0.9.0 P01-D: Chatterbox Turbo's model, its vocab.json the one file missing; Kokoro's config.json now)
    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY)))
    consent = osu.consent_for(plan)
    forged = dataclasses.replace(consent, acquisition_fingerprint="0" * 64)
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=forged)
    code, result = run_main(world, request, facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acquirer(pip))
    assert result["state"] == proto.REFUSED and server.paths() == []
    install_kokoro(world, without={"config.json"})  # the world changed after confirming: a different plan
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=consent)
    code, result = run_main(world, request, facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acquirer(pip))
    assert result["error"]["code"] == proto.CONSENT_STALE and server.paths() == []
    fresh = osu.consent_for(osu.plan_to_json(osu.plan([K], facts=local_facts(pip, KOKORO_HEALTHY))))
    first = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=fresh)
    _, result = run_main(world, first, facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acquirer(pip),
                         health=lambda c: KOKORO_HEALTHY)
    assert result["state"] == proto.SUCCEEDED and len(server.paths()) == 1
    replay = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=fresh)
    _, result = run_main(world, replay, facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acquirer(pip))
    assert result["error"]["code"] in (proto.CONSENT_USED, proto.CONSENT_STALE) and len(server.paths()) == 1


def test_exactly_one_terminal_result_whatever_the_acquirer_does(world, server):
    pip = FakePip(installed="3.8.0")
    for acq in (acquirer(pip, disk_free=lambda p: 1), acquirer(pip, opener=lambda r: (_ for _ in ()).throw(OSError())),
                acquirer(pip)):
        request = install_request([K], health=KOKORO_HEALTHY)
        path = proto.write_request(world, request)
        import act.runtime.setup.worker as worker
        worker.main(["--request", str(path), "--result", str(path.with_name("result.json")), "--session", SESSION],
                    repo_root=world, home_check=lambda r: "", facts=local_facts(pip, KOKORO_HEALTHY), acquirer=acq,
                    health=lambda c: KOKORO_HEALTHY)
        result = proto.decode_result(proto.read_message_file(path.with_name("result.json")),
                                     request_id=request.request_id, request=request)
        assert result["state"] in proto.TERMINAL_STATES
        assert proto.publish_once(path.with_name("result.json"), b"{}") is False  # never a second one


def test_no_unit_has_a_stated_ceiling_so_an_unknown_size_adds_nothing_to_the_budget():
    """v0.9.0 P01-C: ``unit_ceiling`` bounded the damaged Qwen3 model and engine (read from the Qwen3 wheel manifest,
    whose unreadable lock once aborted an install here, v0.8.2 Phase 6); with them gone, no unit -- current or retired
    -- states one, so an unknown size never widens what a consent lets an acquisition download. (v0.9.0 P01-D: the
    Chatterbox Turbo units are retired ones now.)"""
    for unit_id in ("kokoro-model", "kokoro-voice:af_heart", "spacy-english", osu.KOKORO_ENGINE_UNIT,
                    osu.OMNIVOICE_ENGINE_UNIT, osu.OMNIVOICE_MODEL_UNIT, "chatterbox-model", "chatterbox-engine",
                    "qwen3-engine", "qwen3-model:base", "qwen3-model:customvoice"):
        assert osa.unit_ceiling(unit_id) == 0, unit_id
