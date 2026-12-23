"""v0.7.0 P05A/P05B Stage 1 — optional voice setup: the planning contract, honest sizes, the worker protocol and its
execution home; consent bound to the plan shown, worker containment, fail-closed results and the operation lifecycle.

Plan Revision 2 §5.4 (Q14-Q20, Q32). Everything runs offline. The planner is driven against a sandbox (:func:`sandbox`:
a fake repository root answering Windows, with this copy's managed CPython stand-in) plus a fake in-tree Hugging Face
cache and tiny stand-ins for the measured Kokoro tables. (Until v0.9.0 P01-C the sandbox was the Qwen3 runtime's and
half of these tests planned the two Qwen3 components; until P01-D the shared rules were held with Kokoro and Chatterbox
Turbo. Both engines were removed, and the shared planning, consent and worker rules they exercised are held here with
Kokoro; OmniVoice's own are test_omnivoice_setup.py's.) Network and process creation are tripwired in
process; the real worker is also run as a child process inside a disposable copy of the app, in a pip-less venv built
from the base CPython 3.12, whose ``sitecustomize`` aborts on any socket or process event and records what was imported.
No real model, cache, environment or state file is written.
"""

from __future__ import annotations

import dataclasses
import errno
import hashlib
import json
import os
import shutil
import signal
import socket
import stat
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from act.runtime.env import python as app_python_paths
from act.runtime import engine_policy
from act.runtime.env import env_ownership
from act.runtime.env import env_paths
from act.runtime.setup import protocol as proto
from act.runtime.env import venv_layout
from act.runtime.setup import model_assets as assets
from act.runtime.setup import planner as osu
from act.runtime.setup import health as osh
from act.runtime.setup import lifecycle as osl
from act.runtime.setup import worker
from act.runtime import support as runtime_support
from act.runtime.setup import downloads as setup_support
from engine_test_support import make_managed_python, make_parent
from test_runtime_support import machine_guard_as_on_this_host, windows_file_locks_on_this_host

#: P05B Stage 2 (Task A): every test here is refused, at the write itself, any write to the real installation.
pytestmark = pytest.mark.usefixtures("production_writes_refused")


def test_disappearing_lock_is_never_created_by_read_only_probe(world, monkeypatch):
    """The lock exists at the initial check, then disappears immediately before the open."""
    path = runtime_support.setup_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    real_open = os.open

    def disappeared(target, flags, *args, **kwargs):
        if Path(target) == path:
            path.unlink()
        return real_open(target, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", disappeared)
    assert osh.lock_held(path) is None
    assert not path.exists()


def test_stage2_survivor_is_not_equivalent_when_the_lock_disappears(world, monkeypatch):
    """An O_CREAT mutant creates the missing lock under the same deterministic race."""
    import inspect

    source = inspect.getsource(osh.lock_held)
    assert "os.O_RDWR)" in source
    namespace = dict(osh.__dict__)
    mutant = source.replace("os.O_RDWR)", "os.O_RDWR | os.O_CREAT)")
    exec(compile(mutant, "<M20-lock-disappears>", "exec"), namespace)
    path = runtime_support.setup_lock_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    real_open = os.open

    def disappeared(target, flags, *args, **kwargs):
        if Path(target) == path:
            path.unlink()
        return real_open(target, flags, *args, **kwargs)

    monkeypatch.setattr(os, "open", disappeared)
    assert namespace["lock_held"](path) is False
    assert path.exists(), "M20 must be detected because its read-only probe creates a replacement lock"

REPO = Path(__file__).resolve().parents[2]
K, OV = proto.KOKORO, proto.OMNIVOICE
#: The component that predates v0.8.0 and remains (v0.9.0 P01-C removed the two Qwen3 ones, P01-D Chatterbox Turbo).
#: These tests pin its behaviour, which OmniVoice (v0.8.0 Phase 3) must not change; OmniVoice's own planning, consent
#: and acquisition are proved in test_omnivoice_setup.py (the sandbox here plans it only where no GPU was found: it is
#: unsupported before anything of it is read).
ALL = (K,)


@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    """A fake repository root answering Windows, with this copy's managed CPython stand-in and the app's own
    ``env/.venv`` beside where the engines' environments go. Nothing of the real installation is read or written.
    (v0.9.0 P01-C: was ``test_qwen3_runtime.sandbox``, which also faked the Qwen3 model manifest and served its
    wheels.)"""
    monkeypatch.setattr(runtime_support, "repo_root", lambda: tmp_path)
    # v0.9.0 P03-D (found natively on macOS): what setup records about the copy it set up (the Kokoro proof,
    # ``bootstrap.record_kokoro_proof``) is aimed at ``bootstrap.REPO_ROOT``, which in production is that copy; here it
    # is the sandbox too, so a checkout that has its own Kokoro is never written to (the session guard refused it).
    from act.runtime.bootstrap import common
    monkeypatch.setattr(common, "REPO_ROOT", tmp_path)
    (tmp_path / "src").mkdir()
    monkeypatch.setattr(sys, "platform", "win32")
    windows_file_locks_on_this_host(monkeypatch)  # the locks' Windows branch, with a real lock under it on any host
    machine_guard_as_on_this_host(monkeypatch)  # a Windows kernel mutex: off Windows, the guard's own host answer
    if os.name != "nt":  # v0.9.0 P03-D: the volume's file system is a Windows kernel question (P02-C's
        # engine_env.new_environment asks it); off Windows, the NTFS drive a supported install folder is on
        monkeypatch.setattr(env_ownership, "filesystem_name", lambda path: "NTFS")
    monkeypatch.setattr(runtime_support, "gpu_probe", lambda: None)
    runtime_support._GPU_CACHE.clear()
    make_parent(tmp_path)  # the app's own env/.venv
    make_managed_python(tmp_path, monkeypatch)  # this copy's uv-managed CPython the engines are built on
    # An installed copy always has its runtime data folder (logs, settings). Until v0.9.0 P03-B the managed-Python
    # stand-in, then under files/runtime-data/uv, made it as a side effect; it is now in env/python.
    (tmp_path / "files" / "runtime-data").mkdir(parents=True, exist_ok=True)
    return tmp_path


# --------------------------------------------------------------------------- #
# Tripwires and fixtures
# --------------------------------------------------------------------------- #
class TripwireError(AssertionError):
    pass


@pytest.fixture
def tripwire(monkeypatch):
    """Any socket, name lookup, process start or shell call fails the test, naming itself."""
    calls: list[str] = []

    def trip(name):
        def refuse(*args, **kwargs):
            calls.append(name)
            raise TripwireError(f"tripwire: {name}")
        return refuse

    monkeypatch.setattr(socket.socket, "connect", trip("socket.connect"))
    monkeypatch.setattr(socket.socket, "connect_ex", trip("socket.connect_ex"))
    monkeypatch.setattr(socket, "getaddrinfo", trip("socket.getaddrinfo"))
    monkeypatch.setattr(socket, "create_connection", trip("socket.create_connection"))
    monkeypatch.setattr(subprocess, "Popen", trip("subprocess.Popen"))
    monkeypatch.setattr(os, "system", trip("os.system"))
    return calls


def pin(size: int, fill: bytes = b"k") -> tuple[int, str]:
    """A pinned identity for a stand-in file of *size* bytes of *fill*."""
    return size, hashlib.sha256(fill * size).hexdigest()


#: The stand-in spaCy wheel: 13 bytes of "w".
WHEEL = b"w" * 13


@pytest.fixture
def tiny_assets(monkeypatch):
    """Tiny stand-ins for the pinned upstream tables (``act.runtime.setup.model_assets``), so a 'model' is a few bytes of b"k"."""
    monkeypatch.setattr(assets, "KOKORO_FILES", {"config.json": pin(4), "kokoro-v1_0.pth": pin(40),
                                                 **{assets.kokoro_voice_name(v): pin(5) for v in osu.kokoro_roster()}})
    monkeypatch.setattr(assets, "SPACY_WHEEL_SIZE", len(WHEEL))
    monkeypatch.setattr(assets, "SPACY_WHEEL_SHA256", hashlib.sha256(WHEEL).hexdigest())
    monkeypatch.setattr(osu, "SPACY_ENGLISH_INSTALLED_BYTES", 11)
    monkeypatch.setattr(osu, "BASE_PACKAGES_INSTALLED_BYTES", 1000)


@pytest.fixture(autouse=True)
def probes_are_explicit(monkeypatch):
    """No in-process test here runs a real engine probe: unless a test supplies its own facts or proof, the worker's
    Kokoro health is "not proved" (as in Stage 1), and every probe asked for is recorded."""
    asked: list[tuple] = []

    def unproved(root, components, **kwargs):
        asked.append(tuple(components))
        return {}

    monkeypatch.setattr(osh, "local_health", unproved)
    return asked


KOKORO_ALL = 44 + 5 * 9  # model + nine roster voices
SPACY_WHEEL = len(WHEEL)


@pytest.fixture
def world(sandbox, tiny_assets, monkeypatch):  # noqa: F811 - pytest fixture injection
    """The sandbox with the Kokoro engine's own environment installed and vouched for, and tiny stand-ins for its pinned
    model tables. (Until v0.9.0 P01-D the Chatterbox Turbo engine's was installed beside it.)"""
    kokoro_engine(sandbox, monkeypatch)
    return sandbox


#: v0.8.2 Phase 5C: the Kokoro engine's tiny stand-in project in the sandbox (its lock is the unit's pinned source).
KOKORO_LOCK = b'version = 1\nrequires-python = "==3.12.*"\n'


def kokoro_engine(root: Path, monkeypatch, state: str = "ready", reason: str = "") -> Path:
    """v0.8.2 Phase 5C: Kokoro's packages live in its own environment (``act.runtime.env.kokoro_env``). Unless a test says
    otherwise that environment is installed and vouched for -- what these tests always assumed of the app's own packages
    -- with a stand-in interpreter and a tiny project in the sandbox. Returns the stand-in interpreter."""
    from act.runtime.env import kokoro_env

    project = root / "env" / "projects" / "kokoro"
    project.mkdir(parents=True, exist_ok=True)
    (project / "pyproject.toml").write_bytes(b'[project]\nname = "act-kokoro-engine"\nversion = "0.0.0"\n')
    (project / "uv.lock").write_bytes(KOKORO_LOCK)
    standin = kokoro_env.python(root)  # at its own place: uv's target check accepts nothing else
    if state != kokoro_env.ABSENT:
        standin.parent.mkdir(parents=True, exist_ok=True)
        standin.write_bytes(b"")
    monkeypatch.setattr(kokoro_env, "assess", lambda r: kokoro_env.State(state, reason))
    monkeypatch.setattr(kokoro_env, "download_bytes", lambda r, platform=None: 1234)
    monkeypatch.setattr(kokoro_env, "environment_bytes", lambda platform=None: 5678)
    return standin


def versions(*, spacy_model=None, spacy="3.8.16"):
    return lambda name: {assets.SPACY_ENGLISH: spacy_model, "spacy": spacy}.get(name)


def facts(*, health=None, busy=(), spacy=False, python=(3, 12), is_64bit=True, probe=False,
          spacy_version="3.8.16", gpu=None) -> osu.Facts:
    """*gpu* ``False`` (no NVIDIA GPU found) makes OmniVoice unsupported before anything of it is read: how the sandbox
    plans it beside Kokoro (v0.9.0 P01-D). Its own plans need test_omnivoice_setup.py's stand-ins."""
    return osu.Facts(health=health or {}, busy=frozenset(busy), python=python, is_64bit=is_64bit,
                     probe_hardware=probe, gpu=gpu,
                     package_version=versions(spacy_model="3.8.0" if spacy else None, spacy=spacy_version))


HEALTHY = {K: True}


def hf_snapshot(root: Path, files: assets.AssetSet, *, without=()) -> Path:
    """The pinned files of *files* in the sandbox's cache, in the pinned commit's folder (b"k" * size each)."""
    assert runtime_support.repo_root() == root  # never anywhere but the sandbox
    snapshot = assets.snapshot_dir(files)
    for name, (size, _) in files.files.items():
        if name in without:
            continue
        path = snapshot.joinpath(*name.split("/"))
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"k" * size)
    return snapshot


def install_kokoro(root: Path, *, without=()) -> Path:
    return hf_snapshot(root, assets.kokoro_set(), without=without)


def as_json(components, **kwargs) -> dict:
    return osu.plan_to_json(osu.plan(components, facts=facts(**kwargs)))


def component(data: dict, name: str) -> dict:
    return next(c for c in data["components"] if c["id"] == name)


def unit(data: dict, unit_id: str) -> dict:
    return next(u for u in data["units"] if u["id"] == unit_id)


def fig(nbytes, basis) -> dict:
    return {"bytes": nbytes, "basis": basis}


# --------------------------------------------------------------------------- #
# Task A — the component contract
# --------------------------------------------------------------------------- #
def test_the_two_components_their_order_labels_and_approved_defaults():
    # v0.8.0 Phase 3: the earlier components keep their order, labels and defaults; OmniVoice is appended last,
    # unchecked by default. v0.9.0 P01-C removed the two Qwen3 components (between Chatterbox and OmniVoice) and P01-D
    # Chatterbox Turbo (between Kokoro and OmniVoice).
    assert proto.COMPONENTS == ("kokoro", "omnivoice")
    assert [proto.LABELS[c] for c in proto.COMPONENTS] == ["Kokoro", "OmniVoice — Six Cloned Voices"]
    assert proto.WIZARD_DEFAULTS == {K: True, OV: False}
    for retired in ("QWEN3_CUSTOMVOICE", "QWEN3_BASE", "QWEN3_MODEL_KEYS", "CHATTERBOX"):
        assert not hasattr(proto, retired), retired


@pytest.mark.parametrize("retired, engine", [("qwen3-customvoice", "qwen3"), ("qwen3-base", "qwen3"),
                                             ("chatterbox", "chatterbox")])
def test_a_retired_component_is_refused_with_the_retired_message_and_nothing_is_planned(world, tripwire, monkeypatch,
                                                                                        retired, engine):
    """v0.9.0 P01-C (the two Qwen3 components) and P01-D (Chatterbox Turbo): a selection naming a removed component (old
    settings, an old wizard state) is refused as an unknown component, in the engine policy's own retired words, and no
    plan, unit or figure is made for it -- on Windows and on a Mac alike."""
    message = engine_policy.not_offered_message(engine)
    assert "no longer part of this app" in message and "nothing was started, installed or downloaded" in message
    with pytest.raises(proto.ProtocolError) as caught:
        proto.canonical_selection([retired])
    assert caught.value.code == proto.UNKNOWN_COMPONENT and str(caught.value) == message
    with pytest.raises(proto.ProtocolError) as caught:
        proto.canonical_selection([K, retired])  # alongside a current component too
    assert caught.value.code == proto.UNKNOWN_COMPONENT and str(caught.value) == message
    for platform in ("win32", "darwin"):
        monkeypatch.setattr(sys, "platform", platform)
        for planner in (lambda: osu.plan([retired], facts=facts()), lambda: osu.estimate([retired])):
            with pytest.raises(proto.ProtocolError) as caught:
                planner()
            assert caught.value.code == proto.UNKNOWN_COMPONENT and str(caught.value) == message, platform
    refuse(request_json(components=[retired]), proto.UNKNOWN_COMPONENT)  # a worker request naming it is never decoded
    assert tripwire == []


def test_an_unknown_component_keeps_its_own_refusal_words():
    with pytest.raises(proto.ProtocolError) as caught:
        proto.canonical_selection(["qwen4"])
    assert caught.value.code == proto.UNKNOWN_COMPONENT and "is not an optional component" in str(caught.value)


def test_constants_repeated_for_the_pre_venv_path_agree_with_their_authorities():
    from act.runtime.bootstrap import common

    from act.runtime.env import uv as uv_runner

    # (v0.9.0 P01-C: the margin was pinned through QWEN3_DISK_MARGIN_BYTES, removed with the engine; OmniVoice's is the
    # same installer margin, and the main interpreter is this copy's managed CPython's minor version.)
    assert osu.OMNIVOICE_DISK_MARGIN_BYTES == setup_support.DISK_MARGIN_BYTES
    assert not hasattr(osu, "QWEN3_DISK_MARGIN_BYTES")
    assert proto.MAIN_PYTHON == tuple(int(p) for p in uv_runner.PYTHON_VERSION.split(".")[:2]) == (3, 12)
    assert osu.hf_hub_root() == runtime_support.repo_root() / Path(common.RESOURCES_DIR, "models", "huggingface", "hub") \
        .relative_to(common.REPO_ROOT)
    assert {assets.kokoro_voice_name(v) for v in osu.kokoro_roster()} <= set(assets.KOKORO_FILES), \
        "every roster voice needs a pinned identity"
    assert len(osu.kokoro_roster()) == 9


def test_readiness_precedence_never_turns_unknown_into_healthy_or_installable():
    order = proto.READINESS
    assert order == ("unsupported", "bad-bundle", "busy", "damaged", "unverified", "missing", "ready")
    assert proto.combine_readiness([]) == proto.UNVERIFIED  # nothing proved is not ready
    assert proto.combine_readiness([proto.READY, proto.UNVERIFIED]) == proto.UNVERIFIED
    assert proto.combine_readiness([proto.MISSING, proto.UNVERIFIED]) == proto.UNVERIFIED
    assert proto.combine_readiness([proto.MISSING, proto.DAMAGED]) == proto.DAMAGED
    assert proto.combine_readiness([proto.READY, proto.READY]) == proto.READY
    assert {s: proto.acquisition_scope(s) for s in order} == {
        "unsupported": None, "bad-bundle": None, "busy": None, "damaged": "repair", "unverified": None,
        "missing": "install", "ready": None}
    with pytest.raises(ValueError):
        proto.combine_readiness(["healthy"])


def test_figures_keep_how_they_are_known():
    a, m, x = proto.Figure(5, proto.APPROXIMATE), proto.Figure(7, proto.MANIFEST), proto.Figure(2, proto.EXACT)
    assert proto.add_figures([x, m]) == proto.Figure(9, proto.MANIFEST)
    assert proto.add_figures([x, m, a]) == proto.Figure(14, proto.APPROXIMATE)
    assert proto.add_figures([a, proto.NOT_KNOWN]) == proto.Figure(5, proto.PARTIAL)
    assert proto.add_figures([x, proto.NOT_KNOWN]) == proto.Figure(2, proto.AT_LEAST)
    assert proto.add_figures([proto.NOT_KNOWN]) == proto.NOT_KNOWN
    assert proto.add_figures([]) == proto.ZERO
    for bad in [(None, proto.EXACT), (3, proto.UNKNOWN), (-1, proto.EXACT), (True, proto.EXACT)]:
        with pytest.raises(ValueError):
            proto.Figure(*bad)
    assert osu.format_bytes(proto.Figure(4_500_000_000, proto.APPROXIMATE)) == "about 4.5 GB"
    assert osu.format_bytes(proto.Figure(12_000_000, proto.AT_LEAST)) == "at least 12 MB"
    assert osu.format_bytes(proto.NOT_KNOWN) == "unknown"


def test_a_ceiling_is_a_figure_that_says_it_is_the_most_and_never_a_floor():
    """P08-B (Q2 option A, F3): what an unfinished install's repair might fetch is at most the whole set, which is not what
    it will fetch. Said so wherever a figure is shown, and a ceiling adds nothing to the least a sum could be."""
    from act.runtime.setup import client

    ceiling = proto.Figure(10, proto.AT_MOST)
    assert proto.BASES.index(proto.APPROXIMATE) < proto.BASES.index(proto.AT_MOST) < proto.BASES.index(proto.AT_LEAST)
    assert proto.add_figures([ceiling, proto.Figure(5, proto.EXACT)]) == proto.Figure(15, proto.AT_MOST)
    # P08-C (C1a): an estimate has no upper bound of its own, so a ceiling added to one is no longer a ceiling: it is an estimate.
    assert proto.add_figures([ceiling, proto.Figure(5, proto.APPROXIMATE)]) == proto.Figure(15, proto.APPROXIMATE)
    assert proto.add_figures([ceiling, proto.NOT_KNOWN]) == proto.NOT_KNOWN, "a ceiling says nothing of the least"
    assert proto.add_figures([ceiling, proto.Figure(5, proto.EXACT), proto.NOT_KNOWN]) == proto.Figure(5, proto.AT_LEAST)
    assert osu.format_bytes(proto.Figure(4_500_000_000, proto.AT_MOST)) == "at most 4.5 GB"
    for basis, words in ((proto.EXACT, ""), (proto.MANIFEST, ""), (proto.APPROXIMATE, "about "), (proto.AT_MOST, "at most "),
                         (proto.AT_LEAST, "at least ")):
        figure = {"bytes": 12_000_000, "basis": basis}
        assert client.figure_text(figure) == words + "12.0 MB" and osu.format_bytes(proto.Figure(12_000_000, basis)) \
            == words + "12 MB", basis
    assert client.figure_text({"bytes": None, "basis": proto.UNKNOWN}) == "unknown"


#: One figure of each kind a sum can meet (v0.9.0 P08-C, C1a). Distinct byte counts, so a wrong sum cannot hide behind a
#: coincidence of equal parts.
_EX = proto.Figure(2, proto.EXACT)
_MA = proto.Figure(3, proto.MANIFEST)
_AP = proto.Figure(5, proto.APPROXIMATE)
_CE = proto.Figure(10, proto.AT_MOST)       # a ceiling: the most it could be
_FL = proto.Figure(20, proto.AT_LEAST)      # a floor: the known part of a total whose remainder is unknown
_UN = proto.NOT_KNOWN


def test_a_sum_states_only_what_every_part_justifies_exact_and_estimated_parts():
    """P08-C C1a. Exact stays exact, a manifest figure stays a manifest figure, and one estimate makes the whole an estimate."""
    assert proto.add_figures([_EX, proto.Figure(7, proto.EXACT)]) == proto.Figure(9, proto.EXACT)
    assert proto.add_figures([_EX, _MA]) == proto.Figure(5, proto.MANIFEST), "the weaker of two exact kinds"
    assert proto.add_figures([_EX, _AP]) == proto.Figure(7, proto.APPROXIMATE), "exact plus estimate is an estimate"
    assert proto.add_figures([_AP, _EX]) == proto.Figure(7, proto.APPROXIMATE)
    assert proto.add_figures([_AP, proto.Figure(1, proto.APPROXIMATE)]) == proto.Figure(6, proto.APPROXIMATE)


def test_an_estimate_added_to_a_ceiling_is_an_estimate_never_a_ceiling():
    """P08-C C1a. The defect: an estimate plus an upper bound used to read as a definite upper bound, which the estimate
    cannot justify (the estimated part could be more than its estimate). The known numbers still add; only the claim weakens."""
    for parts in ([_AP, _CE], [_CE, _AP]):
        assert proto.add_figures(parts) == proto.Figure(15, proto.APPROXIMATE), parts
    assert proto.add_figures([_EX, _AP, _CE]) == proto.Figure(17, proto.APPROXIMATE)
    assert proto.add_figures([_CE, _CE, _AP]) == proto.Figure(25, proto.APPROXIMATE), "every ceiling still counts at its ceiling"


def test_compatible_directional_bounds_keep_their_direction():
    """P08-C C1a. Ceilings and exact figures together bound the total from above; floors and exact figures from below."""
    assert proto.add_figures([_CE, proto.Figure(4, proto.AT_MOST)]) == proto.Figure(14, proto.AT_MOST)
    assert proto.add_figures([_EX, _MA, _CE]) == proto.Figure(15, proto.AT_MOST), "exact parts do not weaken a ceiling"
    assert proto.add_figures([_FL, proto.Figure(1, proto.AT_LEAST)]) == proto.Figure(21, proto.AT_LEAST)
    assert proto.add_figures([_EX, _MA, _FL]) == proto.Figure(25, proto.AT_LEAST), "exact parts add to a floor"


def test_an_estimate_is_never_counted_into_an_at_least():
    """P08-C. An estimate guarantees no least either: the real figure may be under it. So a sum with an estimate and an
    unsized part is not 'at least' anything that includes the estimate. It says what it is: about the sized parts, plus an
    amount that is not known. It read 'at least' the estimate included."""
    assert proto.add_figures([_AP, _UN]) == proto.Figure(5, proto.PARTIAL)
    assert proto.add_figures([_AP, _FL]) == proto.Figure(25, proto.PARTIAL)
    assert proto.add_figures([_AP, _FL, _UN]) == proto.Figure(25, proto.PARTIAL)
    assert proto.add_figures([_EX, _MA, _AP, _UN]) == proto.Figure(10, proto.PARTIAL), "exact parts are sized parts too"
    assert proto.add_figures([_AP, _AP, _UN, _UN]) == proto.Figure(10, proto.PARTIAL), "several of each"
    assert proto.add_figures([_CE, _AP, _UN]) == proto.Figure(15, proto.PARTIAL), "a ceiling counts as in any estimate"
    # a partial figure added again stays partial: it holds both an estimate and a part that is not sized
    partial = proto.add_figures([_AP, _UN])
    assert proto.add_figures([partial, _EX]) == proto.Figure(7, proto.PARTIAL)
    assert proto.add_figures([partial, _CE]) == proto.Figure(15, proto.PARTIAL)
    assert osu.format_bytes(proto.Figure(12_000_000, proto.PARTIAL)) == "about 12 MB plus an unknown amount"


def test_a_ceiling_added_to_a_floor_adds_nothing_to_the_floor():
    """P08-C C1a. Incompatible bounds: the ceiling says what a part is at most, never what it is at least, so the sum is
    'at least' what the other parts guarantee, not that plus the ceiling (it used to claim 'at least 30')."""
    for parts in ([_CE, _FL], [_FL, _CE]):
        assert proto.add_figures(parts) == proto.Figure(20, proto.AT_LEAST), parts
    assert proto.add_figures([_CE, _FL, _EX]) == proto.Figure(22, proto.AT_LEAST)
    assert proto.add_figures([_CE, _FL, _AP]) == proto.Figure(35, proto.PARTIAL), "with an estimate it is no floor"
    assert proto.add_figures([_CE, proto.Figure(4, proto.AT_MOST), _FL]) == proto.Figure(20, proto.AT_LEAST)


def test_unknown_parts_are_treated_as_before():
    """P08-C C1a. An unknown part makes the known parts a floor; ceilings do not count toward it; nothing known means unknown."""
    assert proto.add_figures([_UN]) == proto.NOT_KNOWN
    assert proto.add_figures([_CE, _UN]) == proto.NOT_KNOWN, "a ceiling says nothing of the least"
    assert proto.add_figures([_CE, _CE, _UN]) == proto.NOT_KNOWN
    assert proto.add_figures([_EX, _UN]) == proto.Figure(2, proto.AT_LEAST)
    assert proto.add_figures([_CE, _EX, _UN]) == proto.Figure(2, proto.AT_LEAST)
    assert proto.add_figures([_FL, _UN]) == proto.Figure(20, proto.AT_LEAST)
    assert proto.add_figures([]) == proto.ZERO


def test_no_sum_claims_a_direction_its_parts_do_not_guarantee():
    """P08-C C1a, over every combination of up to three figures of the six kinds, in every order.

    An exact or manifest result needs only exact or manifest parts; a ceiling needs every part to have an upper bound (exact,
    manifest or ceiling); a floor never exceeds what the parts that are not ceilings add up to; every other result adds
    every known part; and the order of the parts never matters."""
    import itertools

    kinds = [_EX, _MA, _AP, _CE, _FL, _UN, proto.Figure(40, proto.PARTIAL)]
    estimates, unsized = {proto.APPROXIMATE, proto.PARTIAL}, {proto.AT_LEAST, proto.UNKNOWN, proto.PARTIAL}
    bounded_above = {proto.EXACT, proto.MANIFEST, proto.AT_MOST}
    for size in (1, 2, 3):
        for parts in itertools.product(kinds, repeat=size):
            result = proto.add_figures(parts)
            context = f"{[(p.bytes, p.basis) for p in parts]} -> {result}"
            assert all(proto.add_figures(order) == result for order in itertools.permutations(parts)), context
            bases = {p.basis for p in parts}
            if result.basis in (proto.EXACT, proto.MANIFEST):
                assert bases <= {proto.EXACT, proto.MANIFEST}, context
            if result.basis == proto.AT_MOST:
                assert bases <= bounded_above and proto.AT_MOST in bases, context
                assert result.bytes == sum(p.bytes for p in parts), context
            if result.basis == proto.AT_LEAST:
                assert result.bytes == sum(p.bytes for p in parts
                                           if p.basis in (proto.EXACT, proto.MANIFEST, proto.AT_LEAST)), context
                assert bases & {proto.AT_LEAST, proto.UNKNOWN} and not bases & estimates, context
            if result.basis == proto.APPROXIMATE:
                assert proto.APPROXIMATE in bases and not bases & unsized, context
                assert result.bytes == sum(p.bytes for p in parts), context
            if result.basis == proto.PARTIAL:
                assert bases & estimates and bases & unsized, context
                assert result.bytes == sum(p.bytes for p in parts if p.bytes is not None), context
            if proto.UNKNOWN in bases and result.basis != proto.UNKNOWN:
                assert result.basis in (proto.AT_LEAST, proto.PARTIAL), context


def test_the_units_whose_packages_uv_downloads_are_the_two_engines():
    assert set(proto.UV_MANAGED_UNITS) == {osu.KOKORO_ENGINE_UNIT, osu.OMNIVOICE_ENGINE_UNIT}


# --------------------------------------------------------------------------- #
# Task B — plans and honest sizes (main context)
# --------------------------------------------------------------------------- #
def test_nothing_selected_costs_nothing_but_the_base_packages_are_still_disclosed(world, tripwire):
    data = as_json([])
    assert data["selected"] == [] and data["acquire_units"] == [] and data["units"] == []
    assert data["totals"] == {n: fig(0, proto.EXACT) for n in ("download", "reused", "local_copy", "disk", "temp")}
    assert [c["id"] for c in data["components"]] == list(proto.COMPONENTS)
    assert all(not c["selected"] and c["readiness"] == proto.UNVERIFIED for c in data["components"])
    base = data["base_packages"]
    # The sandbox has no base env/uv.lock, so the download cannot be read from it: unknown, never guessed (v0.8.2 Phase 8).
    assert base["installed"] == fig(1000, proto.APPROXIMATE) and base["download"] == fig(None, proto.UNKNOWN)
    # v0.8.2 Phase 5D: no engine's packages are in the base any more, so the note no longer says Chatterbox's are
    # (v0.9.0 P01-D: and it names only the engines this version has).
    assert "Kokoro" in base["note"] and "OmniVoice" in base["note"] and "own environments" in base["note"]
    assert "Chatterbox" not in base["note"]
    assert "torch" not in base["note"] and "skipped" not in base["note"]
    text = json.dumps(data).lower()
    assert "edge-only" not in text and "slim" not in text
    assert tripwire == []


#: A root project of the sandbox: the app depends on one package with a universal wheel of 4,321 bytes.
BASE_LOCK = (b'version = 1\nrequires-python = "==3.12.*"\n\n'
             b'[[package]]\nname = "act-app"\nversion = "0.0.0"\nsource = { virtual = "." }\n'
             b'dependencies = [{ name = "tiny" }]\n\n'
             b'[[package]]\nname = "tiny"\nversion = "1.0"\nsource = { registry = "https://pypi.org/simple" }\n'
             b'wheels = [{ url = "https://files.example/tiny-1.0-py3-none-any.whl", hash = "sha256:' + b"0" * 64
             + b'", size = 4321 }]\n')


def test_the_base_download_is_read_from_the_base_lock(world, tripwire):
    """v0.8.2 Phase 8: the planner's base download is what the base lock (``env/uv.lock``) installs here, by the sizes it states."""
    (world / "env").mkdir(exist_ok=True)
    (world / "env" / "uv.lock").write_bytes(BASE_LOCK)
    base = as_json([])["base_packages"]
    assert base["download"] == fig(4321, proto.APPROXIMATE) and base["installed"] == fig(1000, proto.APPROXIMATE)
    assert tripwire == []


def test_kokoro_alone_lists_model_voices_and_the_pinned_spacy_wheel(world, tripwire):
    data = as_json([K], health={K: True})
    kokoro = component(data, K)
    assert kokoro["readiness"] == proto.MISSING and kokoro["consent_scope"] == proto.SCOPE_INSTALL
    assert data["acquire_units"] == ["kokoro-model", *(f"kokoro-voice:{v}" for v in osu.kokoro_roster()),
                                     "spacy-english"]
    assert data["totals"]["download"] == fig(KOKORO_ALL + SPACY_WHEEL, proto.MANIFEST)  # every size is pinned now
    assert data["totals"]["disk"] == fig(KOKORO_ALL + 11, proto.APPROXIMATE)
    spacy = unit(data, "spacy-english")
    assert spacy["download"] == fig(SPACY_WHEEL, proto.MANIFEST) and spacy["source"] == assets.spacy_source()
    assert spacy["source"].startswith("wheel:https://github.com/explosion/spacy-models/releases/download/")
    assert tripwire == []


def test_a_unit_two_components_need_is_one_unit_counted_once(world):
    """The planner's merge (``optional_setup._assemble``): a unit two selected components need is one unit, listed once,
    serving both, and its bytes count once in the plan's totals though each component's own figure includes it. (Until
    v0.9.0 P01-C the two Qwen3 components' shared engine was the real case; the rule is kept for any shared unit, and
    since P01-D it is held with Kokoro and OmniVoice.)"""
    def shared(component_name):
        return osu.Unit("shared-engine", "A shared engine", [component_name], proto.MISSING,
                        download=proto.Figure(1000, proto.MANIFEST), disk=proto.Figure(3000, proto.MANIFEST),
                        source="hf:example/shared@" + "1" * 40)

    own = {K: osu.Unit("kokoro-only", "Kokoro's own", [K], proto.MISSING, download=proto.Figure(5, proto.MANIFEST),
                       source="hf:example/k@" + "2" * 40),
           OV: osu.Unit("other-only", "OmniVoice's own", [OV], proto.MISSING,
                        download=proto.Figure(7, proto.MANIFEST), source="hf:example/o@" + "3" * 40)}
    states = {K: (proto.MISSING, ""), OV: (proto.MISSING, "")}
    plan = osu._assemble(osu.CONTEXT_MAIN, (K, OV), states, [shared(K), own[K], shared(OV), own[OV]], facts(), False)
    data = osu.plan_to_json(plan)
    assert [u["id"] for u in data["units"]].count("shared-engine") == 1
    assert unit(data, "shared-engine")["components"] == [K, OV]
    assert data["acquire_units"].count("shared-engine") == 1
    assert data["totals"]["download"] == fig(1000 + 5 + 7, proto.MANIFEST)
    # Negative control: the per-component figures DO include the shared unit each time; only the plan total dedupes.
    per_component = sum(component(data, c)["download"]["bytes"] for c in (K, OV))
    assert per_component == data["totals"]["download"]["bytes"] + 1000


def test_all_four_together_is_the_deduplicated_union(world):
    # (The name is pinned by the gate's coverage map; since v0.9.0 P01-D "all" is Kokoro alone -- its engine, model,
    # voices and spaCy unit, each once. The union across components is test_a_unit_two_components_need_is_one_unit_
    # counted_once's and test_omnivoice_setup.py's test_omnivoice_with_another_component_counts_each_unit_once.)
    data = as_json(list(reversed(ALL)), health=HEALTHY)  # any input order; the plan is canonical
    assert data["selected"] == list(ALL)
    expected = KOKORO_ALL + SPACY_WHEEL  # the engine's environment is installed in the sandbox
    assert data["totals"]["download"] == fig(expected, proto.MANIFEST)
    # the Kokoro model, its nine roster voices and spaCy's English model
    assert len(data["acquire_units"]) == len(set(data["acquire_units"])) == 11


def test_already_healthy_components_acquire_nothing(world, tripwire):
    install_kokoro(world)
    data = as_json(ALL, health=HEALTHY, spacy=True)
    assert [c["readiness"] for c in data["components"] if c["selected"]] == [proto.READY] * len(ALL)
    assert data["acquire_units"] == [] and data["totals"]["download"] == fig(0, proto.EXACT)
    assert unit(data, "kokoro-model")["reused"] == fig(44, proto.EXACT)
    assert tripwire == []


def test_present_files_are_ready_only_with_their_engine_environment_s_receipt(world, monkeypatch):
    install_kokoro(world)
    data = as_json([K], spacy=True)  # no health facts supplied
    # v0.8.2 Phase 5C: Kokoro's packages are its own environment's, vouched for by that environment's receipt (written
    # only after its RECORD check and the proof in its own interpreter). (Until v0.9.0 P01-D Chatterbox Turbo's, since
    # 5D, were pinned the same way here.)
    assert component(data, K)["readiness"] == proto.READY
    kokoro_engine(world, monkeypatch, state="not-ready", reason="its receipt is missing")
    data = as_json([K], spacy=True)
    assert unit(data, osu.KOKORO_ENGINE_UNIT)["state"] == proto.DAMAGED
    assert component(data, K)["readiness"] != proto.READY and "receipt" in unit(data, osu.KOKORO_ENGINE_UNIT)["note"]


@pytest.mark.parametrize("content", [b"x" * 41, b"x" * 40], ids=["another-size", "same-size-other-content"])
def test_a_file_that_is_not_the_pinned_one_is_damaged_and_fetched_again_only_under_repair_consent(world, content):
    snapshot = install_kokoro(world)
    (snapshot / "kokoro-v1_0.pth").write_bytes(content)  # the identity is pinned: this is not "maybe newer"
    data = as_json([K], health={K: True}, spacy=True)
    assert unit(data, "kokoro-model")["state"] == proto.DAMAGED
    assert component(data, K)["readiness"] == proto.DAMAGED and component(data, K)["consent_scope"] == "repair"
    assert data["acquire_units"] == ["kokoro-model"]
    assert unit(data, "kokoro-model")["download"] == fig(40, proto.MANIFEST)  # only the wrong file, never the config
    assert unit(data, "kokoro-model")["temp"] == fig(40, proto.MANIFEST)  # the old copy stays until the new one is proved


def test_a_moved_refs_main_never_changes_what_the_plan_reports(world):
    snapshot = install_kokoro(world)
    folder = snapshot.parent.parent
    (folder / "refs").mkdir(parents=True)
    (folder / "refs" / "main").write_text("9" * 40, encoding="ascii")  # a lazy fetch once moved main elsewhere
    data = as_json([K], health={K: True}, spacy=True)
    assert component(data, K)["readiness"] == proto.READY  # the pinned commit's folder is the only one looked at


def test_mixed_states_each_get_their_own_answer_and_only_installable_or_repairable_work_is_planned(world, monkeypatch):
    # (v0.9.0 P01-C: the damaged and bad-bundle answers were Qwen3's; until P01-D Chatterbox's model was the damaged one
    # beside a ready Kokoro. Now Kokoro is the damaged one and OmniVoice, with no NVIDIA GPU found, the unsupported one;
    # a bad bundle -- only OmniVoice's own recordings -- is test_omnivoice_setup.py's.)
    snapshot = install_kokoro(world)
    (snapshot / "kokoro-v1_0.pth").write_bytes(b"x" * 40)  # the pinned size, other bytes: not the approved file
    kokoro_engine(world, monkeypatch, state="absent")
    data = as_json([K, OV], health={K: True}, spacy=True, gpu=False)
    got = {c["id"]: (c["readiness"], c["consent_scope"]) for c in data["components"] if c["selected"]}
    assert got == {K: (proto.DAMAGED, "repair"), OV: (proto.UNSUPPORTED, None)}
    assert unit(data, osu.KOKORO_ENGINE_UNIT)["state"] == proto.MISSING
    assert unit(data, "kokoro-model")["state"] == proto.DAMAGED
    assert not any(OV in u["components"] for u in data["units"])  # nothing is planned for the unsupported choice
    # the engine (missing), the model (damaged) and spaCy (installed with the engine); every voice is already right
    assert data["acquire_units"] == [osu.KOKORO_ENGINE_UNIT, "kokoro-model", "spacy-english"]
    assert unit(data, "kokoro-model")["download"] == fig(40, proto.MANIFEST)  # only the wrong file is fetched again
    assert data["totals"]["download"] == fig(1234 + 40 + SPACY_WHEEL, proto.APPROXIMATE)  # the engine's is measured


def test_an_unverifiable_model_file_blocks_the_choice_without_permission_to_install(world, monkeypatch):
    """A unit nothing can vouch for makes its component unverified: nothing of it is acquired, and what it would need
    is disclosed as pending. (v0.9.0 P01-C: was the Qwen3 engine with no recorded identity; until P01-D Chatterbox's
    unreadable model file, now Kokoro's: the same rule.)"""
    install_kokoro(world)
    unreadable_kokoro_file(monkeypatch)
    kokoro_engine(world, monkeypatch, state="absent")
    data = as_json([K])
    assert unit(data, "kokoro-model")["state"] == proto.UNVERIFIED
    assert component(data, K)["readiness"] == proto.UNVERIFIED and component(data, K)["consent_scope"] is None
    assert data["acquire_units"] == []
    assert data["pending_units"] == [osu.KOKORO_ENGINE_UNIT, "spacy-english"]  # disclosed, not acquired
    assert data["pending"]["download"] == fig(1234 + SPACY_WHEEL, proto.APPROXIMATE)


def test_a_broken_engine_is_damaged_and_rebuilt_only_under_repair_consent(world, monkeypatch):
    # (v0.9.0 P01-C: was the Qwen3 engine folder with no pyvenv.cfg; until P01-D the Chatterbox engine's unvouched
    # environment, now Kokoro's.)
    install_kokoro(world)
    kokoro_engine(world, monkeypatch, state="not-ready", reason="its receipt is missing")
    data = as_json([K], spacy=True)
    assert unit(data, osu.KOKORO_ENGINE_UNIT)["state"] == proto.DAMAGED
    assert component(data, K)["consent_scope"] == proto.SCOPE_REPAIR


def test_unsupported_platform_python_and_architecture(world):
    data = as_json(ALL, health=HEALTHY, python=(3, 13))
    assert [component(data, n)["readiness"] for n in ALL] == [proto.UNSUPPORTED] * len(ALL)
    assert not any(u["id"].startswith(("kokoro", "spacy")) for u in data["units"])
    assert "3.13" in component(data, K)["reason"]
    assert component(as_json([K], health=HEALTHY, is_64bit=False), K)["readiness"] == proto.UNSUPPORTED
    # (Until v0.9.0 P01-D a Mac plan for Chatterbox Turbo, which a Mac did not offer, was pinned here as unsupported in
    # the policy's words. Every remaining component is offered on both platforms, and a removed one is refused before
    # any plan: test_a_retired_component_is_refused_with_the_retired_message_and_nothing_is_planned.)


def test_busy_is_reported_and_never_acquires(world):
    # (v0.9.0 P01-C: the bad-bundle half was Qwen3's recordings and transcripts; until P01-D the busy component was
    # Chatterbox, beside a Kokoro still planned. OmniVoice's own busy answer is test_omnivoice_setup.py's.)
    data = as_json([K], busy=[K], health={K: True})
    assert component(data, K)["readiness"] == proto.BUSY and component(data, K)["consent_scope"] is None
    assert data["acquire_units"] == [] and unit(data, "kokoro-model")["state"] == proto.MISSING  # listed, not acquired
    assert component(data, K)["reason"] == "another task is using it right now"


def test_unknown_and_changed_estimates_are_never_passed_off_as_known(world, monkeypatch):
    # The engine download is what its lock installs; a changed figure is a new plan (v0.9.0 P01-C: was Qwen3's wheel
    # set; until P01-D Chatterbox's engine, now Kokoro's).
    from act.runtime.env import kokoro_env

    kokoro_engine(world, monkeypatch, state="absent")
    before = as_json([K], health={K: True})
    monkeypatch.setattr(kokoro_env, "download_bytes", lambda r, platform=None: 1234 + 1)  # one more byte to fetch
    after = as_json([K], health={K: True})
    assert after["fingerprint"] != before["fingerprint"]
    assert after["acquisition_fingerprint"] != before["acquisition_fingerprint"]
    ok, code, why = proto.consent_covers(osu.consent_for(before), after)
    assert (ok, code) == (False, proto.CONSENT_STALE) and "not the one that was confirmed" in why
    roster = osu.kokoro_roster()
    monkeypatch.delitem(assets.KOKORO_FILES, assets.kokoro_voice_name(roster[0]))  # a voice with no pinned identity
    data = as_json([K], health={K: True}, spacy=True)
    assert unit(data, f"kokoro-voice:{roster[0]}")["download"] == fig(None, proto.UNKNOWN)
    assert unit(data, f"kokoro-voice:{roster[0]}")["source"] is None  # so no consent can acquire it
    # P08-C: the engine's estimate stands beside the unsized voice, so the sum is no "at least" (it used to be).
    assert unit(data, osu.KOKORO_ENGINE_UNIT)["download"]["basis"] == proto.APPROXIMATE
    assert data["totals"]["download"]["basis"] == proto.PARTIAL


def test_hardware_is_described_without_probing_unless_asked(world, tripwire, monkeypatch):
    probes = []
    monkeypatch.setattr(runtime_support, "gpu_probe", lambda: probes.append(1) or runtime_support.GpuInfo("RTX Test", 12288))
    runtime_support._GPU_CACHE.clear()
    data = as_json([K])
    assert data["hardware"]["gpu"] == {"probed": False, "name": None, "memory_mb": None} and probes == []
    assert any("No speed is promised" in line for line in data["hardware"]["limits"])
    # v0.9.0 P01-C / P01-D: no Qwen3 hardware line, and the limits name only the engines this version has.
    assert "qwen3" not in data["hardware"] and "Qwen3" not in json.dumps(data["hardware"])
    assert "Chatterbox" not in json.dumps(data["hardware"])
    data = as_json([K], probe=True)
    assert data["hardware"]["gpu"] == {"probed": True, "name": "RTX Test", "memory_mb": 12288} and probes == [1]


def test_planning_never_writes_into_the_installation(world):
    install_kokoro(world)
    before = sorted(str(p.relative_to(world)) for p in world.rglob("*"))
    as_json(ALL, health=HEALTHY)
    osu.plan_to_json(osu.estimate(ALL))
    assert sorted(str(p.relative_to(world)) for p in world.rglob("*")) == before


# --------------------------------------------------------------------------- #
# Task B — the pre-venv estimate, and consent carried from it
# --------------------------------------------------------------------------- #
def test_the_pre_venv_estimate_is_a_manifest_upper_bound_that_proves_nothing(world, tripwire):
    install_kokoro(world)  # even with things installed, the wizard's estimate does not look
    data = osu.plan_to_json(osu.estimate(ALL))
    assert data["context"] == osu.CONTEXT_PRE_VENV and data["upper_bound"] is True
    assert all(c["readiness"] == proto.UNVERIFIED and c["consent_scope"] is None for c in data["components"])
    assert data["hardware"]["python"] is None and data["hardware"]["gpu"]["probed"] is False
    expected = KOKORO_ALL + SPACY_WHEEL
    expected += 1234  # v0.8.2 Phase 5C: the Kokoro engine's own packages beyond the app's cache (the sandbox's figure)
    assert data["totals"]["download"] == fig(expected, proto.APPROXIMATE)
    assert len(data["acquire_units"]) == len(set(data["acquire_units"])) == 12  # the engine and the 11 files
    assert {osu.KOKORO_ENGINE_UNIT, "kokoro-model", "spacy-english"} <= set(data["acquire_units"])
    # P08-C: the engines' figures are estimates, so the note claims no most (it read "the most each choice could cost").
    assert osu.PRE_VENV_NOTE in data["notes"] and "not limits" in osu.PRE_VENV_NOTE
    assert not any("most" in n.lower() or "up to" in n.lower() for n in data["notes"])
    assert tripwire == []


def test_an_unsized_voice_beside_estimates_reads_about_plus_unknown_and_moves_no_bound_figure(world, monkeypatch):
    """P08-C. The planner's own path: a roster voice with no approved identity has no size, beside the engine's estimate.
    Only the words of the sum change. The disk check reads the disk and temporary totals, which keep the sized parts'
    bytes, estimates included; consent reads the units, so the unsized voice is still listed and never counted as zero."""
    from act.runtime.setup import client

    roster = osu.kokoro_roster()
    monkeypatch.setattr(osu, "kokoro_roster", lambda: [*roster, "xx_unsized"])
    data = osu.plan_to_json(osu.estimate([K]))
    units = [u for u in data["units"] if u["id"] in data["acquire_units"]]
    sized = sum(u["download"]["bytes"] for u in units if u["download"]["bytes"] is not None)
    assert [u["id"] for u in units if u["download"]["bytes"] is None] == ["kokoro-voice:xx_unsized"]
    assert data["totals"]["download"] == fig(sized, proto.PARTIAL)
    for name in ("disk", "temp"):
        assert data["totals"][name]["bytes"] == sum(u[name]["bytes"] for u in units if u[name]["bytes"] is not None)
    consent = osu.consent_for(data)
    assert consent.unknown_units == ("kokoro-voice:xx_unsized",) and consent.download_bytes == sized
    reworded = {**data, "totals": {**data["totals"], "download": fig(sized, proto.AT_LEAST)}}
    assert proto.acquisition_fingerprint(reworded) == consent.acquisition_fingerprint, "a total's words are no term"
    text = client.disclosure(data)
    assert f"Total download: about {client.format_bytes(sized)} plus an unknown amount." in text
    assert "at least" not in text


@pytest.mark.parametrize("basis, words", [(proto.AT_LEAST, "at least 0 bytes"),
                                          (proto.PARTIAL, "about 0 bytes plus an unknown amount")])
def test_a_choice_with_an_unsized_part_is_never_called_nothing_to_download(world, basis, words):
    """P08-C. Sized parts that add up to zero beside an unsized one are not 'nothing'."""
    from act.runtime.setup import client

    data = as_json([K])
    kokoro = next(c for c in data["components"] if c["id"] == K)
    kokoro["download"] = fig(0, basis)
    line = next(l for l in client.disclosure(data).splitlines() if l.startswith(kokoro["label"]))
    assert line == f"{kokoro['label']}: Install - download {words}."
    kokoro["download"] = fig(0, proto.EXACT)
    assert f"{kokoro['label']}: Install - nothing to download." in client.disclosure(data)


# (Until v0.9.0 P01-D test_the_pre_venv_estimate_on_another_platform_offers_no_chatterbox pinned the Mac estimate
# without Chatterbox Turbo; a removed component is now refused by every estimate: see the retired-component test.)


def estimate_json(components) -> dict:
    return osu.plan_to_json(osu.estimate(components))


def test_consent_from_the_wizard_estimate_covers_the_exact_plan_and_nothing_more(world, monkeypatch):
    shown = estimate_json(ALL)
    consent = osu.consent_for(shown)
    assert consent.plan_context == proto.CONTEXT_PRE_VENV and consent.components == ALL
    assert consent.scopes == {c: proto.SCOPE_INSTALL for c in ALL}
    assert proto.consent_covers(consent, as_json(ALL, health=HEALTHY, spacy=True), estimate=shown) == (True, "", "ok")
    snapshot = install_kokoro(world)
    (snapshot / "kokoro-v1_0.pth").write_bytes(b"x" * 40)  # present but not the pinned file: a repair
    ok, code, why = proto.consent_covers(consent, as_json(ALL, health=HEALTHY, spacy=True), estimate=shown)
    assert (ok, code) == (False, proto.CONSENT_STALE) and "repair" in why  # a repair is a different agreement
    narrower = osu.consent_for(estimate_json([K]))  # (the wider choice was Kokoro and Chatterbox until v0.9.0 P01-D)
    ok, code, why = proto.consent_covers(narrower, as_json([K, OV], health=HEALTHY, spacy=True, gpu=False),
                                         estimate=estimate_json([K]))
    assert not ok and code == proto.CONSENT_STALE


def unreadable_kokoro_file(monkeypatch) -> None:
    """One pinned Kokoro model file cannot be read (``model_assets.file_state``'s unverified answer): the component is
    unverified. (Until v0.9.0 P01-D this was a Chatterbox Turbo file; the rule is the same.)"""
    first = sorted(assets.KOKORO_MODEL_NAMES)[0]
    real = assets.file_state

    def file_state(files, name, *, record=None):
        if files.repo == assets.kokoro_set().repo and name == first:
            return assets.UNVERIFIED, f"{name} cannot be read (permission denied)"
        return real(files, name, record=record)

    monkeypatch.setattr(assets, "file_state", file_state)


# (Until v0.9.0 P01-D test_a_copy_too_deep_for_the_chatterbox_environment_is_told_before_anything_is_planned pinned
# Chatterbox Turbo's own depth rule. OmniVoice's, the one engine with a deeper environment now, is test_long_paths.py's
# and test_omnivoice_layout.py's.)


def test_consent_never_covers_an_unverified_component(world, monkeypatch):
    install_kokoro(world)
    unreadable_kokoro_file(monkeypatch)
    shown = estimate_json([K])
    ok, code, why = proto.consent_covers(osu.consent_for(shown), as_json([K], spacy=True), estimate=shown)  # a file not checkable
    assert (ok, code) == (False, proto.NOT_ACQUIRABLE) and "unverified" in why


# --------------------------------------------------------------------------- #
# Task C — the request protocol
# --------------------------------------------------------------------------- #
SESSION = "a" * 32


def request_json(**changes) -> dict:
    message = proto.new_request(proto.ACTION_PLAN, [K, OV], session=SESSION).to_json()
    message.update(changes)
    return message


def install_json(**consent_changes) -> dict:
    consent = {"consent_id": "c" * 32, "plan_context": "main", "components": [K], "scopes": {K: "install"},
               "units": ["kokoro-model", "kokoro-voice:af_heart"], "unknown_units": ["kokoro-voice:af_heart"],
               "download_bytes": 10, "acquisition_fingerprint": "f" * 64}
    consent.update(consent_changes)
    return request_json(action="install", components=[K], consent=consent)


def refuse(message, code, *, session=SESSION, now=time.time, raw=None):
    data = raw if raw is not None else json.dumps(message).encode("utf-8")
    with pytest.raises(proto.ProtocolError) as caught:
        proto.decode_request(data, session=session, now=now)
    assert caught.value.code == code, str(caught.value)


def test_a_request_round_trips_exactly():
    request = proto.new_request(proto.ACTION_PLAN, [OV, K], session=SESSION, probe_hardware=True)
    assert request.components == (K, OV) and len(request.request_id) == 32
    assert proto.decode_request(proto.encode(request.to_json()), session=SESSION) == request
    assert proto.new_request(proto.ACTION_PLAN, [], session=SESSION).components == ()


@pytest.mark.parametrize("raw", [b"", b"not json", b"[1, 2]", b'{"a": NaN}', "\u00e9".encode("latin-1"),
                                 b'{"protocol": "act-optional-setup", "protocol": "x"}', b" " * (65 * 1024)],
                         ids=["empty", "text", "array", "nan", "latin-1", "duplicate-key", "oversized"])
def test_malformed_bytes_are_refused(raw):
    refuse(None, proto.MALFORMED, raw=raw)


@pytest.mark.parametrize("change", [
    {"extra": 1}, {"options": {"probe_hardware": 1}}, {"options": {}}, {"request_id": "A" * 32},
    {"request_id": "a" * 31}, {"issued_utc": "2026-10-25 12:00:00"}, {"issued_utc": "2026-13-45T99:00:00Z"},
    {"action": "download"}, {"action": "shell"}, {"components": "kokoro"}, {"components": [OV, K]},
    {"protocol": "other"}, {"version": "1"}, {"version": True},
])
def test_any_unexpected_key_type_or_value_is_refused(change):
    refuse(request_json(**change), proto.MALFORMED)


def test_missing_keys_are_refused():
    message = request_json()
    del message["options"]
    refuse(message, proto.MALFORMED)


@pytest.mark.parametrize("version", [0, 1, 3, 99])
def test_other_protocol_versions_are_refused(version):
    """Version 1 included: a P05A consent named a fingerprint nothing checked, so it is refused, never upgraded."""
    assert proto.PROTOCOL_VERSION == 2
    refuse(request_json(version=version), proto.UNSUPPORTED_VERSION)


@pytest.mark.parametrize("components, code", [
    (["edge"], proto.UNKNOWN_COMPONENT), (["Kokoro"], proto.UNKNOWN_COMPONENT), ([1], proto.UNKNOWN_COMPONENT),
    (["qwen3"], proto.UNKNOWN_COMPONENT), ([K, K], proto.DUPLICATE_COMPONENT),
    # v0.9.0 P01-C / P01-D: the removed Qwen3 and Chatterbox Turbo components are unknown now, alone or beside a
    # current one
    (["qwen3-customvoice"], proto.UNKNOWN_COMPONENT), ([K, "qwen3-base"], proto.UNKNOWN_COMPONENT),
    (["chatterbox"], proto.UNKNOWN_COMPONENT), ([K, "chatterbox"], proto.UNKNOWN_COMPONENT),
])
def test_only_the_allowlisted_components_once_each(components, code):
    refuse(request_json(components=components), code)
    with pytest.raises(proto.ProtocolError):
        proto.canonical_selection(components)


@pytest.mark.parametrize("message", [
    lambda: request_json(consent={"scope": "install"}),  # a plan carries no consent
    lambda: request_json(action="install", components=[K], consent=None),
    lambda: request_json(action="install", components=[], consent=None),
    lambda: install_json(scopes={K: "everything"}), lambda: install_json(scopes={}),
    lambda: install_json(scopes={K: "install", OV: "install"}), lambda: install_json(components=[K, OV]),
    lambda: install_json(plan_context="pre-venv", scopes={K: "repair"}),
    lambda: install_json(plan_context="pre-venv", scopes={K: None}), lambda: install_json(plan_context="later"),
    lambda: install_json(consent_id="C" * 32), lambda: install_json(consent_id=None),
    lambda: install_json(units=["../x"]), lambda: install_json(units=["a", "a"]),
    lambda: install_json(unknown_units=["spacy-english"]), lambda: install_json(unknown_units="kokoro-model"),
    lambda: install_json(download_bytes=-1), lambda: install_json(download_bytes=1.5),
    lambda: install_json(download_bytes=None), lambda: install_json(acquisition_fingerprint="0" * 63),
    lambda: install_json(extra=True),
], ids=lambda m: "consent")
def test_consent_must_be_explicit_and_exact(message):
    built = message()
    code = proto.MALFORMED if built["action"] == "install" and not built["components"] else proto.BAD_CONSENT
    refuse(built, code)


def test_a_v1_consent_shape_is_refused_even_under_the_current_version():
    v1 = {"scope": "install", "components": [K], "units": ["kokoro-model"], "download_bytes": 10,
          "plan_fingerprint": "f" * 64}
    refuse(request_json(action="install", components=[K], consent=v1), proto.BAD_CONSENT)


def test_a_complete_install_request_is_accepted():
    request = proto.decode_request(json.dumps(install_json()).encode(), session=SESSION)
    assert request.consent == proto.Consent("c" * 32, "main", (K,), {K: "install"},
                                            ("kokoro-model", "kokoro-voice:af_heart"), ("kokoro-voice:af_heart",), 10,
                                            "f" * 64)


def test_old_consent_is_never_replayed_another_session_or_a_stale_time():
    refuse(request_json(), proto.WRONG_SESSION, session="b" * 32)
    refuse(request_json(), proto.WRONG_SESSION, session="not-a-token")
    refuse(request_json(), proto.STALE_REQUEST, now=lambda: time.time() + proto.MAX_REQUEST_AGE_S + 5)
    refuse(request_json(), proto.STALE_REQUEST, now=lambda: time.time() - proto.MAX_CLOCK_SKEW_S - 5)


def test_events_are_marked_strict_and_bound_to_their_request():
    rid = "c" * 32
    line = proto.encode_event(rid, 0, "progress", {"done": 1})
    assert proto.decode_event(line, request_id=rid)["payload"] == {"done": 1}
    assert proto.decode_event("ordinary output", request_id=rid) is None
    for bad in [line.replace('"seq":0', '"seq":-1'), proto.EVENT_MARK + "{", line[:-1]]:
        with pytest.raises(proto.ProtocolError):
            proto.decode_event(bad, request_id=rid)
    with pytest.raises(proto.ProtocolError):
        proto.decode_event(line, request_id="d" * 32)
    with pytest.raises(ValueError):
        proto.encode_event(rid, 1, "exec", {})


def test_results_are_strict_and_a_success_never_carries_an_error():
    rid = "c" * 32
    ok = proto.make_result(rid, proto.SUCCEEDED, plan={})
    assert proto.decode_result(proto.encode(ok), request_id=rid) == ok
    for bad in [dict(ok, state="done"), dict(ok, error={"code": "internal", "message": "x"}), dict(ok, forced=1),
                dict(ok, request_id="d" * 32), {**ok, "extra": 1}]:
        with pytest.raises(proto.ProtocolError):
            proto.decode_result(proto.encode(bad), request_id=rid)
    with pytest.raises(ValueError):
        proto.make_result(rid, proto.FAILED)


# --------------------------------------------------------------------------- #
# Task C — containment, exactly-once results, execution home and launch
# --------------------------------------------------------------------------- #
RID = "e" * 32


def exchange(root: Path, name: str = proto.REQUEST_NAME, rid: str = RID) -> str:
    return str(proto.exchange_dir(root, rid) / name)


@pytest.mark.parametrize("make", [
    lambda r: "", lambda r: "relative/request.json", lambda r: exchange(r).replace(RID, "x" * 32),
    lambda r: str(r / "files" / "runtime-data" / "optional-setup" / RID / ".." / RID / "request.json"),
    lambda r: str(r.parent / "elsewhere" / RID / "request.json"), lambda r: exchange(r, proto.RESULT_NAME),
    lambda r: str(proto.exchange_dir(r, RID) / "sub" / "request.json"), lambda r: exchange(r) + "\x00",
])
def test_exchange_paths_outside_their_one_place_are_refused(tmp_path, make):
    with pytest.raises(proto.ProtocolError) as caught:
        proto.check_exchange_path(tmp_path, make(tmp_path), proto.REQUEST_NAME)
    assert caught.value.code == proto.UNSAFE_PATH


def test_the_exchange_path_is_accepted_only_in_its_place(tmp_path):
    path, rid = proto.check_exchange_path(tmp_path, exchange(tmp_path), proto.REQUEST_NAME)
    assert rid == RID and path == proto.exchange_dir(tmp_path, RID) / "request.json"


def _junction(link: Path, target: Path) -> bool:
    link.parent.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        return subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)], capture_output=True).returncode == 0
    link.symlink_to(target, target_is_directory=True)
    return True


@pytest.mark.parametrize("linked", ["optional-setup", "request", "inside-the-app"])
def test_a_junction_anywhere_on_the_way_is_refused(tmp_path, linked):
    root, outside = tmp_path / "app", tmp_path / "outside"
    (outside / RID).mkdir(parents=True)
    if linked == "optional-setup":
        made = _junction(proto.exchange_root(root), outside)
    elif linked == "request":
        made = _junction(proto.exchange_dir(root, RID), outside / RID)
    else:  # still inside the app once resolved: only the link check itself can refuse this one
        (root / "files" / "elsewhere" / RID).mkdir(parents=True)
        made = _junction(proto.exchange_root(root), root / "files" / "elsewhere")
    if not made:
        pytest.skip("this account cannot create a junction")
    with pytest.raises(proto.ProtocolError) as caught:
        proto.check_exchange_path(root, exchange(root), proto.REQUEST_NAME)
    assert caught.value.code == proto.UNSAFE_PATH
    if linked != "request":  # nothing new may be created through it either
        with pytest.raises(proto.ProtocolError):
            proto.write_request(root, proto.new_request(proto.ACTION_PLAN, [K], session=SESSION))


def test_a_linked_message_file_is_never_read(tmp_path):
    target = tmp_path / "real.json"
    target.write_bytes(b"{}")
    link = tmp_path / "request.json"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("this account cannot create a file symlink")
    with pytest.raises(proto.ProtocolError) as caught:
        proto.read_message_file(link)
    assert caught.value.code == proto.UNSAFE_PATH


def test_a_result_is_published_exactly_once_and_never_replaced(tmp_path):
    path = tmp_path / "result.json"
    assert proto.publish_once(path, b"first") is True
    assert proto.publish_once(path, b"second") is False
    assert path.read_bytes() == b"first"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["result.json"]  # no temporary left behind


def test_write_request_makes_a_fresh_folder_and_refuses_reuse(tmp_path):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    path = proto.write_request(tmp_path, request)
    assert proto.decode_request(proto.read_message_file(path), session=SESSION) == request
    with pytest.raises(FileExistsError):
        proto.write_request(tmp_path, request)


def test_the_execution_home_is_only_the_apps_own_cpython_3_12_environment(tmp_path):
    root = tmp_path
    venv = root / "env" / ".venv"
    good = dict(implementation="cpython", version=(3, 12), prefix=str(venv), base_prefix="C:/Python312",
                executable=str(venv_layout.interpreter(venv)))
    assert proto.execution_home_problem(root, **good) == ""
    for change, words in [({"version": (3, 11)}, "CPython 3.12"), ({"version": (3, 13)}, "CPython 3.12"),
                          ({"implementation": "pypy"}, "CPython 3.12"),
                          ({"prefix": "C:/Python312"}, "base interpreter"),
                          ({"prefix": str(root / ".venv" / "engines" / "qwen3")}, "own environment"),
                          ({"prefix": str(root / ".venv-qwen3")}, "own environment"),
                          ({"executable": str(venv / "Scripts" / "pythonw.exe")}, "console interpreter")]:
        assert words in proto.execution_home_problem(root, **{**good, **change})


def test_the_running_test_interpreter_is_judged_by_the_same_rule():
    """Against the real repository the running interpreter is a valid home only if it is this checkout's own
    ``env/.venv`` (v0.9.0 P03-C); a development interpreter still at the earlier top-level ``.venv`` is another
    environment and is refused. Against any other folder it is never a valid home."""
    if venv_layout.same_path(sys.prefix, env_paths.base_env(REPO)):
        assert proto.execution_home_problem(REPO) == ""
    else:
        assert "own environment" in proto.execution_home_problem(REPO)
    assert proto.execution_home_problem(REPO / "files") != ""


def test_the_launch_is_an_argv_list_from_scripts_with_no_ambient_python_settings(tmp_path):
    root = tmp_path
    python = proto.main_console_python(root)
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")
    worker_file = root / "src" / "act" / "runtime" / "setup" / "worker.py"
    worker_file.parent.mkdir(parents=True)
    worker_file.write_text("", encoding="utf-8")
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    path = proto.write_request(root, request)
    env = {"PATH": "x", "PYTHONPATH": "evil", "PYTHONHOME": "evil", "PYTHONSTARTUP": "evil", "VIRTUAL_ENV": "v",
           "pythonpath": "evil"}
    spec = proto.worker_launch(root, path, SESSION, base_env=env)
    assert spec.argv == (str(python), "-E", "-s", str(worker_file), "--request", str(path),
                         "--result", str(path.with_name("result.json")), "--session", SESSION)
    assert spec.cwd == root / "src" and spec.env == {"PATH": "x"}
    for other in (root / "env" / ".venv" / "Scripts" / "pythonw.exe", Path(sys._base_executable),
                  root / ".venv" / "Scripts" / "python.exe",  # v0.9.0 P03-C: the earlier place is not the app's
                  runtime_support.repo_root() / ".venv-engines" / "omnivoice" / "Scripts" / "python.exe"):
        with pytest.raises(proto.ProtocolError) as caught:
            proto.worker_launch(root, path, SESSION, python=other)
        assert caught.value.code == proto.WRONG_INTERPRETER
    with pytest.raises(proto.ProtocolError):
        proto.worker_launch(root, root / "request.json", SESSION)


# --------------------------------------------------------------------------- #
# Task C — the worker, in process
# --------------------------------------------------------------------------- #
@pytest.fixture
def no_acquisition(monkeypatch):
    """Every acquisition seam this build could reach fails loudly if touched."""
    def forbidden(*args, **kwargs):
        raise TripwireError("an acquisition seam was reached")
    # v0.9.0 P01-C: the Qwen3 installer's seams went with it; the downloader and the command runner every remaining
    # installer shares (v0.9.0 P01-B) are what any acquisition must reach.
    monkeypatch.setattr(setup_support, "download_file", forbidden)
    monkeypatch.setattr(setup_support, "run_command", forbidden)


def run_main(root: Path, request: proto.Request, *, session: str = SESSION, home="", **kwargs) -> tuple[int, dict]:
    path = proto.write_request(root, request)
    code = worker.main(["--request", str(path), "--result", str(path.with_name("result.json")), "--session", session],
                       repo_root=root, home_check=lambda r: home, **kwargs)
    result = proto.decode_result(proto.read_message_file(path.with_name("result.json")),
                                 request_id=request.request_id)
    return code, result


def events(capsys, rid: str) -> list[dict]:
    out = capsys.readouterr().out.splitlines()
    return [e for e in (proto.decode_event(line, request_id=rid) for line in out) if e is not None]


def test_the_worker_answers_a_plan_request_with_events_and_one_result(world, tripwire, no_acquisition, capsys):
    request = proto.new_request(proto.ACTION_PLAN, ALL, session=SESSION)
    code, result = run_main(world, request, facts=facts(health=HEALTHY))
    assert code == 0 and result["state"] == proto.SUCCEEDED and result["forced"] is False
    assert result["plan"]["selected"] == list(ALL) and result["plan"]["fingerprint"] == osu.fingerprint(result["plan"])
    seen = events(capsys, request.request_id)
    assert [(e["seq"], e["kind"]) for e in seen] == [(0, "started"), (1, "readiness"), (2, "plan")]
    assert seen[2]["payload"]["fingerprint"] == result["plan"]["fingerprint"]
    assert tripwire == []


def test_an_install_request_is_checked_and_then_refused_without_acquiring_anything(world, tripwire, no_acquisition):
    """An ``Operation`` given the disabled acquirer (the default when it is given none) checks, then refuses."""
    consent = osu.consent_for(osu.plan_to_json(osu.plan([K], facts=facts(health=HEALTHY, spacy=True))))
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=consent)
    exchange_root = proto.exchange_root(world)
    before = sorted(p for p in world.rglob("*") if not venv_layout.is_within(exchange_root, p))
    code, result = run_main(world, request, facts=facts(health=HEALTHY, spacy=True), acquirer=osl.DisabledAcquirer())
    assert code == proto.EXIT_CODES[proto.REFUSED]
    assert result["error"]["code"] == proto.ACQUISITION_UNAVAILABLE and "Nothing was downloaded" in result["error"]["message"]
    assert result["verified"] == []
    assert sorted(p for p in world.rglob("*") if not venv_layout.is_within(exchange_root, p)) == before
    assert not assets.hf_hub_root().exists()
    assert not (proto.exchange_root(world) / proto.CONSENTS_DIR).exists()  # checked, but never spent
    assert tripwire == []


def test_an_install_request_whose_consent_was_altered_is_refused(world, no_acquisition):
    consent = osu.consent_for(osu.plan_to_json(osu.plan([K], facts=facts())))
    smaller = dataclasses.replace(consent, download_bytes=consent.download_bytes - 1)
    request = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=smaller)
    code, result = run_main(world, request, facts=facts(), acquirer=osl.DisabledAcquirer())
    assert result["state"] == proto.REFUSED and result["error"]["code"] == proto.BAD_CONSENT


@pytest.mark.parametrize("stop_at, kinds", [(1, ["started"]), (2, ["started"]), (3, ["started", "readiness", "plan"])])
def test_cancellation_at_every_checkpoint_gives_one_cancelled_result(world, stop_at, kinds):
    seen, calls = [], []

    def cancel_check():
        calls.append(1)
        return len(calls) >= stop_at

    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    result = worker.run(request, emit=lambda kind, payload: seen.append(kind), cancel_check=cancel_check,
                        facts=facts())
    assert result["state"] == proto.CANCELLED_STATE and result["error"]["code"] == proto.CANCELLED
    assert result["plan"] is None and seen == kinds


def test_a_cancel_flag_written_before_the_worker_looks_is_honoured(world):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    path = proto.write_request(world, request)
    proto.publish_once(path.with_name(proto.CANCEL_NAME), b"cancel\n")
    code = worker.main(["--request", str(path), "--result", str(path.with_name("result.json")), "--session", SESSION],
                       repo_root=world, home_check=lambda r: "", facts=facts())
    assert code == proto.EXIT_CODES[proto.CANCELLED_STATE]


@pytest.mark.parametrize("kwargs, code", [
    ({"session": "b" * 32}, proto.WRONG_SESSION),
    ({"home": "the setup worker needs CPython 3.12, not cpython 3.11"}, proto.WRONG_INTERPRETER),
])
def test_refusals_are_terminal_results(world, kwargs, code):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    exit_code, result = run_main(world, request, **kwargs)
    assert exit_code == proto.EXIT_CODES[proto.REFUSED] and result["error"]["code"] == code


RETIRED_REQUESTS = {
    "plan": lambda name: request_json(components=[K, name]),
    "install": lambda name: install_json(components=[name], scopes={name: "install"}, units=["qwen3-engine"],
                                         unknown_units=[]),
    "consent-only": lambda name: install_json(scopes={K: "install", name: "install"}),
}


@pytest.mark.parametrize("name", ["qwen3-customvoice", "qwen3-base", "chatterbox"])
@pytest.mark.parametrize("kind", sorted(RETIRED_REQUESTS))
def test_a_worker_request_naming_a_retired_component_is_refused_before_anything_runs(world, tripwire, no_acquisition,
                                                                                       name, kind):
    """v0.9.0 P01-C (Qwen3) and P01-D (Chatterbox Turbo): a plan or install request -- or a consent -- naming a removed
    component (an old caller, a stale exchange) is refused by the request rules, and the worker publishes one refusal:
    nothing is planned, nothing is downloaded and no process is started."""
    message = RETIRED_REQUESTS[kind](name)
    if kind != "consent-only":  # the selection itself names it: refused as an unknown component
        refuse(message, proto.UNKNOWN_COMPONENT)
    else:  # a consent whose scopes name more than its selection is malformed consent
        refuse(message, proto.BAD_CONSENT)
    folder = proto.exchange_dir(world, message["request_id"])
    folder.mkdir(parents=True)
    (folder / proto.REQUEST_NAME).write_bytes(json.dumps(message).encode("utf-8"))
    code = worker.main(["--request", str(folder / proto.REQUEST_NAME), "--result", str(folder / "result.json"),
                        "--session", SESSION], repo_root=world, home_check=lambda r: "", facts=facts())
    result = proto.decode_result(proto.read_message_file(folder / "result.json"), request_id=message["request_id"])
    assert code == proto.EXIT_CODES[proto.REFUSED] and result["state"] == proto.REFUSED
    assert result["error"]["code"] in (proto.UNKNOWN_COMPONENT, proto.BAD_CONSENT) and result["plan"] is None
    assert tripwire == [] and not assets.hf_hub_root().exists()
    assert not (proto.exchange_root(world) / proto.CONSENTS_DIR).exists()  # no consent was ever recorded


def test_an_unexpected_planner_failure_is_one_failed_result(world, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("planner exploded")
    monkeypatch.setattr(osu, "plan", boom)
    code, result = run_main(world, proto.new_request(proto.ACTION_PLAN, [K], session=SESSION))
    assert code == proto.EXIT_CODES[proto.FAILED] and result["error"] == {"code": "internal",
                                                                           "message": "RuntimeError: planner exploded"}


def test_a_request_is_answered_once_and_a_second_run_changes_nothing(world):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    run_main(world, request, facts=facts())
    folder = proto.exchange_dir(world, request.request_id)
    before = (folder / "result.json").read_bytes()
    code = worker.main(["--request", str(folder / "request.json"), "--result", str(folder / "result.json"),
                        "--session", SESSION], repo_root=world, home_check=lambda r: "", facts=facts())
    assert code == proto.EXIT_NO_RESULT and (folder / "result.json").read_bytes() == before


def test_a_result_path_outside_its_place_writes_nothing(world, tmp_path):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    path = proto.write_request(world, request)
    outside = tmp_path / "result.json"
    code = worker.main(["--request", str(path), "--result", str(outside), "--session", SESSION], repo_root=world,
                       home_check=lambda r: "")
    assert code == proto.EXIT_NO_RESULT and not outside.exists()
    other = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    other_path = proto.write_request(world, other)
    code = worker.main(["--request", str(path), "--result", str(other_path.with_name("result.json")), "--session",
                        SESSION], repo_root=world, home_check=lambda r: "")
    result = proto.decode_result(proto.read_message_file(other_path.with_name("result.json")),
                                 request_id=other.request_id)
    assert result["error"]["code"] == proto.UNSAFE_PATH  # a request from another folder is never run


# --------------------------------------------------------------------------- #
# Task C — the real bridge: a child process in a disposable copy of the app
# --------------------------------------------------------------------------- #
SITECUSTOMIZE = '''\
import atexit, json, os, subprocess, sys
_LOG = os.path.join(sys.prefix, "act-tripwire.log")
_PROCESSES = os.path.join(sys.prefix, "act-processes.log")
_WATCH = ("socket.", "os.system", "os.startfile", "os.spawn", "os.posix_spawn", "os.exec", "urllib.Request",
          "http.client.connect")
def _hook(event, args):
    if event == "subprocess.Popen":  # recorded, not refused: planning runs bounded engine probes (P05B Stage 2)
        with open(_PROCESSES, "a", encoding="utf-8") as handle:
            line = args[1] if isinstance(args[1], str) else subprocess.list2cmdline([str(a) for a in args[1]])
            handle.write(json.dumps(line[:400]) + "\\n")  # Windows audits the command line as one string
    elif event.startswith(_WATCH):
        with open(_LOG, "a", encoding="utf-8") as handle:
            handle.write(event + "\\n")
        raise RuntimeError("tripwire: " + event)
sys.addaudithook(_hook)
@atexit.register
def _record_modules():
    names = {n: getattr(m, "__file__", None) for n, m in list(sys.modules.items())}
    name = "act-modules-%d-%d.json" % (os.getppid(), os.getpid())  # a Windows venv python.exe starts the real one
    with open(os.path.join(sys.prefix, name), "w", encoding="utf-8") as handle:
        json.dump(names, handle)
'''
HEAVY = ("torch", "kokoro", "chatterbox", "huggingface_hub", "spacy", "numpy", "transformers", "misaki", "tkinter")


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    """A disposable copy of the app: its application source, an empty ``files/``, and a pip-less ``.venv`` built from the base
    CPython 3.12 with a tripwire ``sitecustomize``. Nothing of the real installation is used or touched. On POSIX the
    copy has its own base Python where setup puts it, and the venv is made from that (:func:`venv_base`)."""
    root = tmp_path_factory.mktemp("disposable-app")
    shutil.copytree(REPO / "src" / "act", root / "src" / "act",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (root / "files").mkdir()
    make_venv(venv_base(root), root / "env" / ".venv")
    python = proto.main_console_python(root)
    site = subprocess.run([str(python), "-I", "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
                          capture_output=True, text=True, timeout=60).stdout.strip()
    (Path(site) / "sitecustomize.py").write_text(SITECUSTOMIZE, encoding="utf-8")
    return root


def child_modules(root: Path, pid: int) -> dict:
    """What the interpreter started as *pid* imported (*pid* itself, or the child a venv redirector started).

    Each record is named ``act-modules-<parent>-<own>``. POSIX has no redirector, and *pid*'s own children (its engine
    probes) name it as their parent, so its own record is taken first; Windows' launcher writes none, so there the one
    record naming it as the parent is the real interpreter's."""
    records = list((root / "env" / ".venv").glob("act-modules-*.json"))
    found = ([p for p in records if p.stem.split("-")[3:] == [str(pid)]]
             or [p for p in records if p.stem.split("-")[2:3] == [str(pid)]])
    assert len(found) == 1, found
    return json.loads(found[0].read_text(encoding="utf-8"))


def process_gone(pid: int) -> bool:
    if os.name != "nt":
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        return False
    import ctypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x00100000, False, pid)  # SYNCHRONIZE
    if not handle:
        return True
    try:
        return kernel.WaitForSingleObject(ctypes.c_void_p(handle), 5000) == 0
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def tripped(root: Path) -> str:
    log = root / "env" / ".venv" / "act-tripwire.log"
    return log.read_text(encoding="utf-8") if log.exists() else ""


def started_processes(root: Path, *, clear: bool = True) -> list[list[str]]:
    log = root / "env" / ".venv" / "act-processes.log"
    lines = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
    if clear and log.exists():
        log.unlink()
    return lines


def launch(root: Path, request: proto.Request, *, session: str) -> proto.WorkerRun:
    path = proto.write_request(root, request)
    run = proto.WorkerRun(root, proto.worker_launch(root, path, session), request)
    run.start()
    return run


def test_the_worker_runs_in_the_apps_environment_and_acquires_nothing(app):
    started_processes(app)
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, ALL, session=session)
    started = time.monotonic()
    run = launch(app, request, session=session)
    result = run.wait(120)
    assert result["state"] == proto.SUCCEEDED, (result, run.output)
    assert run.process.returncode == 0 and result["forced"] is False and time.monotonic() - started < 120
    assert [e["kind"] for e in run.events] == ["started", "readiness", "plan"] and run.protocol_errors == []
    plan = result["plan"]
    assert plan["context"] == osu.CONTEXT_MAIN
    got = {c["id"]: c["readiness"] for c in plan["components"] if c["selected"]}
    # The copy has no references, no models and no engine environments: nothing is ready and nothing is assumed.
    # v0.8.2 Phase 5C: Kokoro is simply missing (its engine is one of the things to install) and nothing probes the
    # app's Python for engine packages that no longer live there. (Until v0.9.0 P01-D Chatterbox Turbo was planned
    # beside it the same way, on Windows; a Mac did not offer it.)
    assert engine_policy.component_offered(K)
    assert got == {K: proto.MISSING}
    assert {c["id"]: c["engine"] for c in plan["components"] if c["selected"]} == {K: None}
    assert tripped(app) == ""  # no network
    probes = started_processes(app)  # the only processes: the bounded engine probes, in the app's own Python
    head = subprocess.list2cmdline([str(proto.main_console_python(app)), "-E", "-s", "-c"])
    probed = []  # v0.8.2 Phase 5D: no engine environment to probe on either platform
    assert len(probes) == len(probed) and all(p.startswith(head + " ") for p in probes), probes
    modules = child_modules(app, run.process.pid)
    assert not [m for m in modules if m.split(".")[0] in HEAVY]
    ours = {m: f for m, f in modules.items() if (m == "act" or m.startswith("act.")) and f}
    assert ours and all(venv_layout.is_within(app / "src", f) for f in ours.values())
    assert sorted(p.name for p in (app / "files").iterdir()) == ["runtime-data"]
    # v0.9.0 P03-B: the copy's own base Python (put there by the fixture) is in env/python, no longer in runtime data
    assert sorted(p.name for p in (app / "files" / "runtime-data").iterdir()) == ["optional-setup"]


def test_a_child_cancelled_before_it_starts_reports_cancelled(app):
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    path = proto.write_request(app, request)
    proto.publish_once(path.with_name(proto.CANCEL_NAME), b"cancel\n")
    run = proto.WorkerRun(app, proto.worker_launch(app, path, session), request)
    run.start()
    result = run.wait(120)
    assert result["state"] == proto.CANCELLED_STATE and not result["forced"] and run.process.returncode == 3


def test_a_hung_child_is_ended_within_its_bound_and_given_one_forced_result(app, tmp_path):
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    path = proto.write_request(app, request)
    spec = proto.worker_launch(app, path, session)
    pid_file = tmp_path / "interpreter.pid"
    script = f"import os, time; open({str(pid_file)!r}, 'w').write(str(os.getpid())); time.sleep(120)"
    hung = proto.LaunchSpec((spec.argv[0], "-c", script), spec.cwd, spec.env, spec.request_path, spec.result_path)
    run = proto.WorkerRun(app, hung, request)
    started = time.monotonic()
    run.start()
    while not (pid_file.exists() and pid_file.read_text()) and time.monotonic() - started < 30:
        time.sleep(0.05)
    result = run.wait(1.0, cancel_grace_s=1.0)
    assert time.monotonic() - started < 40 and run.process.poll() is not None
    assert process_gone(int(pid_file.read_text()))  # the real interpreter, not just a venv redirector, is gone
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.TIMED_OUT and result["forced"] is True
    assert run.timed_out and run.terminated
    if os.name == "nt":  # the Job Object is measured empty
        assert run.lingering == 0
    else:  # no job to measure (``lingering`` stays None): the worker's whole process group is gone instead
        assert run.lingering is None
        with pytest.raises(ProcessLookupError):
            os.killpg(run.process.pid, 0)
    assert proto.publish_once(spec.result_path, b"late") is False  # a late writer can never replace it
    assert run.result() == result


def test_negative_control_the_child_tripwire_really_fires(app):
    python = proto.main_console_python(app)
    probe = subprocess.run([str(python), "-E", "-s", "-c", "import socket; socket.getaddrinfo('localhost', 80)"],
                           capture_output=True, text=True, timeout=60)
    assert probe.returncode != 0 and "tripwire: socket.getaddrinfo" in probe.stderr
    assert "socket.getaddrinfo" in tripped(app)
    (app / "env" / ".venv" / "act-tripwire.log").unlink()


def test_negative_control_the_base_interpreter_is_refused_by_the_worker_itself(app):
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    path = proto.write_request(app, request)
    argv = list(proto.worker_launch(app, path, session).argv)
    argv[0] = str(Path(getattr(sys, "_base_executable", "") or sys.executable))
    done = subprocess.run(argv, cwd=app / "src", capture_output=True, text=True, timeout=120)
    result = proto.decode_result(proto.read_message_file(path.with_name("result.json")), request_id=request.request_id)
    assert done.returncode == 4 and result["error"]["code"] == proto.WRONG_INTERPRETER


def test_negative_control_an_ambient_pythonpath_cannot_choose_the_workers_code(app, tmp_path):
    planted = tmp_path / "planted"
    (planted / "act").mkdir(parents=True)
    marker = tmp_path / "PLANTED-RAN"
    (planted / "act" / "__init__.py").write_text(
        f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8")
    # The direct entry's source path takes precedence for act. A planted argparse still proves -E
    # ignores PYTHONPATH, which otherwise precedes the standard library.
    (planted / "argparse.py").write_text(f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8")
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    path = proto.write_request(app, request)
    spec = proto.worker_launch(app, path, session)
    leaky = proto.LaunchSpec(spec.argv, spec.cwd, {**spec.env, "PYTHONPATH": str(planted)}, spec.request_path,
                             spec.result_path)  # the scrub bypassed on purpose: -E alone must hold
    run = proto.WorkerRun(app, leaky, request)
    run.start()
    assert run.wait(120)["state"] == proto.SUCCEEDED and not marker.exists()


# --------------------------------------------------------------------------- #
# Task C — the pre-venv import set, proved in a bare interpreter
# --------------------------------------------------------------------------- #
FORBIDDEN_PRE_VENV = ("subprocess", "socket", "ssl", "urllib.request", "http.client", "tkinter", "_tkinter",
                      "threading", "ctypes", "act.runtime.setup.downloads", "act.features.tts.engines.omnivoice.setup", "act.runtime.process.job",
                      "act.runtime.bootstrap")  # v0.9.0 P05-B: any of its modules
# v0.9.0 P01-B: tts.qwen3_process became act.runtime.process.job and the download/command half of tts.qwen3_setup
# became act.runtime.setup.downloads (both forbidden here); act.runtime.support (the engine-neutral half of tts.qwen3_runtime:
# repo root, links, hashing, locks) imports only the standard library and act.runtime.env.venv_layout at module level.
#: v0.8.0 Phase 3: estimating OmniVoice reads its shipped manifest through ``act.features.tts.engines.omnivoice.runtime`` (and its reference
#: list module), both standard-library only like the rest of this set -- never the installer, torch or OmniVoice.
# macOS P4C: act.runtime.engine_policy (standard library only, process-free) answers which engines a platform offers.
# v0.8.2 Phase 5A: the engine registry and the engines' uv lock identity (act.runtime.env.engine_env -> act.runtime.env.uv,
# whose only process-starting code imports subprocess where it runs) are standard library only and process-free too.
# v0.9.0 P01-C: tts.qwen3_runtime (and its estimate) went with the engine; it is no longer imported here. P01-D:
# shared.chatterbox_env went with Chatterbox Turbo.
# v0.8.2 Phase 9B-1U: act.runtime.env.records (the one read of the installed-state records, through engine_env and
# model_assets) imports only contextlib, contextvars, pathlib and typing: standard library only and process-free.
#: v0.9.0 P01-E: ``act.runtime.env.leases`` too -- ``act.runtime.support.setup_lock_path`` takes the setup lock's place from
#: it, the one definition of ``files/runtime-data/locks``; standard library only (and ``act.runtime.env.venv_layout``), as the
#: bootstrap that runs it before any environment exists requires, and still held to FORBIDDEN_PRE_VENV here.
ALLOWED_PROJECT = {
    "act", "act.core", "act.core.paths", "act.core.version",
    "act.features", "act.features.tts", "act.features.tts.engines",
    "act.features.tts.engines.clone_references", "act.features.tts.engines.omnivoice",
    "act.features.tts.engines.omnivoice.runtime", "act.features.tts.voices",
    "act.runtime", "act.runtime.assets", "act.runtime.assets.spacy_store", "act.runtime.engine_policy",
    "act.runtime.engines", "act.runtime.env", "act.runtime.env.engine_env", "act.runtime.env.env_ownership",
    "act.runtime.env.env_paths", "act.runtime.env.integrity", "act.runtime.env.kokoro_env", "act.runtime.env.leases",
    "act.runtime.env.records", "act.runtime.env.uv", "act.runtime.env.venv_layout", "act.runtime.setup",
    "act.runtime.setup.model_assets", "act.runtime.setup.planner", "act.runtime.setup.protocol", "act.runtime.support",
}
PRE_VENV_PROBE = '''\
import json, sys
sys.path.insert(0, {scripts!r})
from act.runtime.setup import protocol as optional_setup_protocol
from act.runtime.setup import planner as optional_setup
{extra}
optional_setup.plan_to_json(optional_setup.estimate(optional_setup_protocol.COMPONENTS))
print(json.dumps(sorted(sys.modules)))
'''


def pre_venv_modules(tmp_path: Path, extra: str = "") -> list[str]:
    base = Path(getattr(sys, "_base_executable", "") or sys.executable)
    probe = PRE_VENV_PROBE.format(scripts=str(REPO / "src"), extra=extra)
    done = subprocess.run([str(base), "-I", "-S", "-c", probe], cwd=tmp_path, capture_output=True, text=True,
                          timeout=120)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def pre_venv_violations(modules: list[str]) -> list[str]:
    project = {m for m in modules if m == "act" or m.startswith("act.")}
    foreign = [m for m in modules if m.split(".")[0] not in sys.stdlib_module_names
               and m.split(".")[0] not in ("act", "__main__")]
    return sorted(set(foreign) | (project - ALLOWED_PROJECT) | {m for m in FORBIDDEN_PRE_VENV if m in modules})


def test_the_pre_venv_planning_path_is_standard_library_only_and_process_free(tmp_path):
    modules = pre_venv_modules(tmp_path)
    assert pre_venv_violations(modules) == []
    assert ALLOWED_PROJECT <= set(modules)


def test_negative_control_the_pre_venv_check_catches_the_installer_and_its_network_modules(tmp_path):
    # (v0.9.0 P01-C: the installer imported here was tts.qwen3_setup, removed with the engine; OmniVoice's is one too.)
    modules = pre_venv_modules(tmp_path, extra="from act.features.tts.engines.omnivoice import setup")
    violations = pre_venv_violations(modules)
    assert {"act.features.tts.engines.omnivoice.setup", "subprocess", "socket"} <= set(violations)
    assert not [m for m in modules if "qwen" in m or "chatterbox" in m], \
        "no retired Qwen3 or Chatterbox Turbo module is importable, let alone imported"


def test_negative_control_the_pre_venv_check_catches_the_shared_setup_support_and_containment(tmp_path):
    """v0.9.0 P01-B: the download and command half of the installers is ``act.runtime.setup.downloads`` (it contains every command
    through ``act.runtime.process.job``); importing it before the venv is caught the same way."""
    modules = pre_venv_modules(tmp_path, extra="from act.runtime.setup import downloads")
    violations = pre_venv_violations(modules)
    assert {"act.runtime.setup.downloads", "act.runtime.process.job", "subprocess", "socket"} <= set(violations)


# --------------------------------------------------------------------------- #
# Production preservation: planning the real installation reads, and changes nothing
# --------------------------------------------------------------------------- #
def _fingerprint(paths: list[Path]) -> dict:
    out = {}
    for path in paths:
        try:
            info = os.lstat(path)
            out[str(path)] = (info.st_size, info.st_mtime_ns)
        except FileNotFoundError:
            out[str(path)] = None
    return out


def test_planning_the_real_installation_is_read_only_offline_and_never_claims_unproved_health(tripwire):
    hub = REPO / "files" / "runtime-data" / "models" / "huggingface" / "hub"
    # (v0.9.0 P01-C/P01-D: the Qwen3 paths and Chatterbox Turbo's model are an owner's leftovers now, and the Qwen3
    # folder holds the common setup.lock; planning must still never touch them.)
    watched = [REPO / "files" / "runtime-data" / "qwen3" / "state.json", REPO / "files" / "runtime-data" / "qwen3",
               REPO / ".venv" / "engines" / "qwen3" / "pyvenv.cfg", REPO / ".venv-qwen3" / "pyvenv.cfg",
               REPO / ".venv-engines" / "qwen3" / "pyvenv.cfg",
               proto.exchange_root(REPO), hub, hub / "models--hexgrad--Kokoro-82M" / "refs" / "main",
               hub / "models--ResembleAI--chatterbox-turbo" / "refs" / "main",
               REPO / "files" / "runtime-data" / "models" / "qwen3-tts"]
    before = _fingerprint(watched)
    data = osu.plan_to_json(osu.plan(ALL))  # no health facts, no hardware probe
    assert _fingerprint(watched) == before and tripwire == []
    assert all(c["readiness"] in proto.READINESS for c in data["components"])
    # Since 5C an engine is ready only on its environment's receipt, written after that environment's proof; a
    # checkout holding such an environment (and the verified model) is ready without any health fact here.
    from act.runtime.env import kokoro_env

    assert component(data, K)["readiness"] != proto.READY or kokoro_env.assess(REPO).state == kokoro_env.READY
    assert data["hardware"]["gpu"]["probed"] is False


# =========================================================================== #
# P05B Stage 1 — Task A: a consent is bound to the plan that was shown
# =========================================================================== #
def covers(consent, plan, shown=None):
    return proto.consent_covers(consent, plan, estimate=shown)


def altered(plan: dict, unit_id: str, **changes) -> dict:
    """*plan* as the caller's own fresh plan, with one unit changed (the rule is tested against what a plan can say)."""
    plan = json.loads(json.dumps(plan))
    unit(plan, unit_id).update(changes)
    plan["acquisition_fingerprint"] = proto.acquisition_fingerprint(plan)
    return plan


def test_every_unit_names_its_exact_pinned_source(world):
    data = as_json(ALL, health=HEALTHY)
    sources = {u["id"]: u["source"] for u in data["units"]}
    assert sources["kokoro-model"] == f"hf:{assets.KOKORO_REPO}@{assets.KOKORO_REVISION}"
    assert sources["kokoro-voice:af_heart"] == sources["kokoro-model"]
    assert sources["spacy-english"] == f"wheel:{assets.SPACY_WHEEL_URL}#sha256:{assets.SPACY_WHEEL_SHA256}"
    # v0.8.2 Phase 5A: an engine is what uv installs from its lock (every artifact by its SHA-256), named by that lock
    # (v0.9.0 P01-C: pinned with the Qwen3 engine and its two models until they were removed; Kokoro's engine follows
    # the same rule since 5C, as Chatterbox Turbo's and its model did from 5D until P01-D)
    assert sources[osu.KOKORO_ENGINE_UNIT] == ("uv-lock:env/projects/kokoro/uv.lock@sha256:"
                                               + hashlib.sha256(KOKORO_LOCK).hexdigest())
    assert [u for u, s in sources.items() if s is None] == []  # spaCy's English model is pinned since Stage 2
    shown = {u["id"]: u["source"] for u in estimate_json(ALL)["units"]}
    assert shown == {u: sources[u] for u in shown}  # the estimate names exactly the same sources
    assert data["schema"] == osu.PLAN_SCHEMA == 3
    assert data["acquisition_fingerprint"] == proto.acquisition_fingerprint(data)


def test_a_forged_or_unrelated_fingerprint_authorises_nothing(world, tripwire):
    data = as_json([K], health=HEALTHY)
    real = osu.consent_for(data)
    assert covers(real, data) == (True, "", "ok")
    other = osu.consent_for(as_json([K], health=HEALTHY, spacy=True))  # a real fingerprint, of another plan
    for forged in ("0" * 64, "f" * 64, other.acquisition_fingerprint, data["fingerprint"]):
        ok, code, _ = covers(dataclasses.replace(real, acquisition_fingerprint=forged), data)
        assert (ok, code) == (False, proto.CONSENT_STALE), forged
    # The right fingerprint with terms that are not the plan's (more units, more bytes): refused too.
    inflated = dataclasses.replace(real, units=real.units + ("omnivoice-engine",), download_bytes=real.download_bytes * 9)
    assert covers(inflated, data)[:2] == (False, proto.BAD_CONSENT)
    shown = estimate_json([K])
    pre = osu.consent_for(shown)
    for forged in ("0" * 64, real.acquisition_fingerprint):
        assert covers(dataclasses.replace(pre, acquisition_fingerprint=forged), data, shown)[:2] == (
            False, proto.BAD_CONSENT)
    assert covers(pre, data)[:2] == (False, proto.BAD_CONSENT)  # an estimate consent needs the reproduced estimate
    assert covers(pre, data, estimate_json([]))[:2] == (False, proto.BAD_CONSENT)  # ...for the same choices
    assert covers(pre, estimate_json([K]), shown)[:2] == (False, proto.MALFORMED)  # checked only against a main plan
    assert tripwire == []


def test_same_units_and_bytes_but_a_changed_source_or_scope_is_a_different_plan(world, monkeypatch):
    before = as_json([K], health={K: True}, spacy=True)
    shown = estimate_json([K])
    exact, pre = osu.consent_for(before), osu.consent_for(shown)
    # Scoped, never monkeypatch.undo(): that would also undo the sandbox's repo_root and reach the real installation.
    with monkeypatch.context() as patch:
        patch.setattr(assets, "KOKORO_REVISION", "9" * 40)  # another commit; same files, same sizes
        after = as_json([K], health={K: True}, spacy=True)
        assert after["acquire_units"] == before["acquire_units"] and after["totals"] == before["totals"]
        assert covers(exact, after)[:2] == (False, proto.CONSENT_STALE)
        assert covers(pre, after, estimate_json([K]))[:2] == (False, proto.BAD_CONSENT)  # not the estimate given to
    assert runtime_support.repo_root() == world  # still inside the sandbox
    # The missing engine becomes a broken one: same units, same bytes, another agreement (v0.9.0 P01-C: was Qwen3's;
    # until P01-D Chatterbox Turbo's, now Kokoro's with its files in place).
    install_kokoro(world)
    kokoro_engine(world, monkeypatch, state="absent")
    before = as_json([K])
    kokoro_engine(world, monkeypatch, state="not-ready", reason="its receipt is missing")
    after = as_json([K])
    assert after["acquire_units"] == before["acquire_units"]
    assert after["totals"]["download"] == before["totals"]["download"]
    assert (component(before, K)["consent_scope"], component(after, K)["consent_scope"]) == ("install", "repair")
    assert covers(osu.consent_for(before), after)[:2] == (False, proto.CONSENT_STALE)


def test_immaterial_changes_do_not_invalidate_an_exact_consent(world, monkeypatch):
    before = as_json([K])
    consent = osu.consent_for(before)
    monkeypatch.setattr(runtime_support, "gpu_probe", lambda: runtime_support.GpuInfo("RTX Test", 12288))
    runtime_support._GPU_CACHE.clear()
    after = as_json([K], probe=True)  # different hardware facts and wording; nothing that would be fetched changed
    assert after["fingerprint"] != before["fingerprint"]
    assert after["acquisition_fingerprint"] == before["acquisition_fingerprint"]
    assert covers(consent, after) == (True, "", "ok")


def test_a_legitimate_estimate_refines_into_a_smaller_main_plan(world, tripwire):
    shown = estimate_json(ALL)
    consent = osu.consent_for(shown)
    install_kokoro(world, without={assets.kokoro_voice_name(v) for v in osu.kokoro_roster()})  # the model only
    data = as_json(ALL, health=HEALTHY, spacy=True)
    assert component(data, K)["readiness"] == proto.MISSING  # only its voices are still to fetch
    assert set(data["acquire_units"]) == {f"kokoro-voice:{v}" for v in osu.kokoro_roster()}
    assert not {osu.KOKORO_ENGINE_UNIT, "kokoro-model", "spacy-english"} & set(data["acquire_units"])
    assert data["totals"]["download"]["bytes"] < consent.download_bytes
    assert covers(consent, data, shown) == (True, "", "ok")
    assert tripwire == []


def test_an_estimate_consent_never_stretches_to_cover_more(world):
    shown = estimate_json(ALL)
    consent = osu.consent_for(shown)
    data = as_json(ALL, health=HEALTHY, spacy=True)
    assert covers(consent, data, shown)[0]
    cases = {
        # (until v0.9.0 P01-D the larger and the re-sourced unit was Chatterbox Turbo's model)
        "more than was confirmed": altered(data, "kokoro-model", download=fig(44 + 1, proto.APPROXIMATE)),
        "is not known": altered(data, "kokoro-model", download=fig(None, proto.UNKNOWN)),
        "different source": altered(data, "kokoro-model", source="hf:someone/else@" + "1" * 40),
        "serves a choice": altered(data, "kokoro-model", components=[K, OV]),
    }
    extra = json.loads(json.dumps(data))
    extra["units"].append({**unit(data, "kokoro-model"), "id": "kokoro-voice:zz_new", "label": "Kokoro voice zz_new"})
    extra["acquire_units"].append("kokoro-voice:zz_new")
    extra["acquisition_fingerprint"] = proto.acquisition_fingerprint(extra)
    cases["was not confirmed"] = extra
    for words, plan_ in cases.items():
        ok, code, why = covers(consent, plan_, shown)
        assert (ok, code) == (False, proto.CONSENT_STALE) and words in why, (words, why)


def test_unknown_size_is_listed_and_agreed_never_counted_as_zero(world, monkeypatch):
    # Every Kokoro size is pinned since Stage 2, so the rule is exercised on what a plan can say: a pinned unit whose
    # size is shown as unknown (until v0.9.0 P01-C a Qwen3 model repair, sized only by a full check, was the real case).
    voice = f"kokoro-voice:{osu.kokoro_roster()[0]}"
    data = altered(as_json([K], health={K: True}, spacy=True), voice, download=fig(None, proto.UNKNOWN))
    consent = osu.consent_for(data)
    assert consent.unknown_units == (voice,) and voice in consent.units
    assert consent.download_bytes == 44 + 5 * 8  # the known part only: the unknown voice is not a zero
    assert covers(consent, data) == (True, "", "ok")
    assert covers(dataclasses.replace(consent, unknown_units=()), data)[:2] == (False, proto.BAD_CONSENT)
    shown = altered(estimate_json([K]), voice, download=fig(None, proto.UNKNOWN))
    pre = osu.consent_for(shown)
    assert voice in pre.unknown_units
    assert covers(pre, data, shown) == (True, "", "ok")  # shown as unknown, agreed as unknown, still unknown
    ok, code, why = covers(pre, altered(data, voice, download=fig(5, proto.MANIFEST)), shown)
    assert (ok, code) == (False, proto.CONSENT_STALE) and "must be confirmed" in why  # unknown -> known is new terms


def test_an_unpinned_source_is_refused_whoever_confirmed_it(world, monkeypatch):
    roster = osu.kokoro_roster()
    monkeypatch.delitem(assets.KOKORO_FILES, assets.kokoro_voice_name(roster[0]))  # a voice with no pinned identity
    shown = estimate_json([K])
    data = as_json([K], health={K: True}, spacy=True)
    assert f"kokoro-voice:{roster[0]}" in data["acquire_units"]
    for consent, estimate in ((osu.consent_for(data), None), (osu.consent_for(shown), shown)):
        ok, code, why = covers(consent, data, estimate)
        assert (ok, code) == (False, proto.SOURCE_UNPINNED) and roster[0] in why
    kokoro_engine(world, monkeypatch, state="absent")  # (until v0.9.0 P01-D: Chatterbox Turbo's engine)
    (world / "env" / "projects" / "kokoro" / "uv.lock").unlink()  # no lock: no pinned engine source
    monkeypatch.setitem(assets.KOKORO_FILES, assets.kokoro_voice_name(roster[0]), pin(5))  # the voice pinned again
    data = as_json([K], health={K: True})
    assert unit(data, osu.KOKORO_ENGINE_UNIT)["source"] is None
    assert covers(osu.consent_for(data), data)[:2] == (False, proto.SOURCE_UNPINNED)


def test_install_and_repair_are_agreed_per_component_and_never_stretched(world):
    # (v0.9.0 P01-C: the repaired component was Qwen3 CustomVoice; Kokoro's damaged model is the same rule. Until P01-D
    # Chatterbox Turbo was installed beside it; now the per-component scope is held on Kokoro's repair alone.)
    snapshot = install_kokoro(world)
    (snapshot / "kokoro-v1_0.pth").write_bytes(b"x" * 40)  # present, but not the pinned file: damaged
    data = as_json([K], health=HEALTHY, spacy=True)
    consent = osu.consent_for(data)
    assert consent.scopes == {K: proto.SCOPE_REPAIR}
    assert covers(consent, data) == (True, "", "ok")
    for scopes in ({K: "install"}, {K: None}, {K: "repair", OV: "install"}):
        assert covers(dataclasses.replace(consent, scopes=scopes), data)[:2] == (False, proto.BAD_CONSENT), scopes
    shown = estimate_json([K])
    ok, code, why = covers(osu.consent_for(shown), data, shown)
    assert (ok, code) == (False, proto.CONSENT_STALE) and "repair" in why


# (v0.9.0 P01-C: bad-bundle was reached here through the Qwen3 recordings Chatterbox was checked against; OmniVoice's own
# recordings are the only bad bundle now, and test_omnivoice_setup.py proves that one cannot be consented. Until P01-D
# the three states below were Chatterbox Turbo's; they are Kokoro's now.)
@pytest.mark.parametrize("state", [proto.UNVERIFIED, proto.BUSY, proto.UNSUPPORTED])
def test_states_that_permit_no_acquisition_stay_distinct_and_cannot_be_consented(world, monkeypatch, state):
    kwargs = {"health": HEALTHY, "spacy": True}
    if state == proto.UNVERIFIED:  # a model file that cannot be read (the engine has its receipt)
        install_kokoro(world)
        unreadable_kokoro_file(monkeypatch)
    elif state == proto.BUSY:
        kwargs["busy"] = [K]
    else:
        kwargs["python"] = (3, 13)
    data = as_json([K], **kwargs)
    assert component(data, K)["readiness"] == state and component(data, K)["consent_scope"] is None
    with pytest.raises(proto.ProtocolError) as caught:
        osu.consent_for(data)
    assert caught.value.code == proto.NOT_ACQUIRABLE and f"is {state}" in str(caught.value)
    shown = estimate_json([K])
    ok, code, why = covers(osu.consent_for(shown), data, shown)
    assert (ok, code) == (False, proto.NOT_ACQUIRABLE) and f"is {state}" in why


def test_an_unsupported_choice_cannot_be_consented_even_from_the_estimate(world, monkeypatch):
    # (v0.9.0 P01-C: was Qwen3, never offered on a Mac; until P01-D Chatterbox Turbo, the same. Every remaining
    # component is offered on both platforms, so an estimate on a 32-bit Python is the unsupported one.)
    with pytest.raises(proto.ProtocolError) as caught:
        osu.consent_for(osu.plan_to_json(osu.estimate([K], facts=facts(is_64bit=False))))
    assert caught.value.code == proto.NOT_ACQUIRABLE


# =========================================================================== #
# P05B Stage 1 — Task B: fail-closed publication, claims, untrustworthy results
# =========================================================================== #
def stand_in_spec(root: Path, request_path: Path) -> proto.LaunchSpec:
    return proto.LaunchSpec(("never-started",), root / "src", {}, request_path,
                            request_path.with_name(proto.RESULT_NAME))


def install_request(components, *, session=SESSION, **plan_kwargs) -> proto.Request:
    consent = osu.consent_for(as_json(components, **plan_kwargs))
    return proto.new_request(proto.ACTION_INSTALL, components, session=session, consent=consent)


def test_without_atomic_publication_nothing_is_published_never_half(tmp_path, monkeypatch):
    def no_links(*args, **kwargs):
        raise OSError(errno.EXDEV, "hard links are not supported here")
    monkeypatch.setattr(os, "link", no_links)
    path = tmp_path / "result.json"
    with pytest.raises(proto.ProtocolError) as caught:
        proto.publish_once(path, b'{"state": "succeeded"}')
    assert caught.value.code == proto.PUBLICATION_UNAVAILABLE
    assert list(tmp_path.iterdir()) == []  # neither the result nor its temporary
    with pytest.raises(proto.ProtocolError):
        proto.write_request(tmp_path, proto.new_request(proto.ACTION_PLAN, [K], session=SESSION))
    assert not [p for p in tmp_path.rglob("*") if p.is_file()]  # no request, so no worker could ever start


def test_a_worker_that_cannot_publish_atomically_publishes_nothing_and_the_parent_fails_closed(world, monkeypatch):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    path = proto.write_request(world, request)
    real_link = os.link

    def no_result_links(src, dst, *args, **kwargs):
        if Path(dst).name == proto.RESULT_NAME:
            raise OSError(errno.EXDEV, "hard links are not supported here")
        return real_link(src, dst, *args, **kwargs)
    monkeypatch.setattr(os, "link", no_result_links)
    code = worker.main(["--request", str(path), "--result", str(path.with_name("result.json")), "--session", SESSION],
                       repo_root=world, home_check=lambda r: "", facts=facts())
    assert code == proto.EXIT_NO_RESULT and sorted(p.name for p in path.parent.iterdir()) == ["claim", "request.json"]
    result = proto.WorkerRun(world, stand_in_spec(world, path), request).result()
    assert result["state"] == proto.FAILED and result["forced"] and "could not be recorded" in result["error"]["message"]
    assert not path.with_name("result.json").exists()


SUCCESS_WITHOUT_PROOF = "success-without-proof"


@pytest.mark.parametrize("content", [b'{"protocol": "act-optional-setup", "vers', b"", b"[]", SUCCESS_WITHOUT_PROOF],
                         ids=["truncated", "empty", "not-an-object", "success-without-proof"])
def test_a_partial_or_unproved_success_is_never_accepted(world, content):
    request = install_request([K], health={K: True})
    path = proto.write_request(world, request)
    if content == SUCCESS_WITHOUT_PROOF:
        content = proto.encode(proto.make_result(request.request_id, proto.SUCCEEDED, plan={}))
    path.with_name("result.json").write_bytes(content)  # a writer that bypassed the atomic publication
    result = proto.WorkerRun(world, stand_in_spec(world, path), request).result()
    assert result["state"] == proto.FAILED and result["forced"] and result["error"]["code"] == proto.MALFORMED


def test_results_vouch_only_for_what_was_requested(world):
    plan_request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    rid = plan_request.request_id
    for bad in (proto.make_result(rid, proto.SUCCEEDED, plan={}, verified=[K]),
                proto.make_result(rid, proto.FAILED, error=(proto.INTERNAL, "x"), verified=[OV])):
        with pytest.raises(proto.ProtocolError):
            proto.decode_result(proto.encode(bad), request_id=rid, request=plan_request)
    request = install_request([K], health={K: True})
    rid = request.request_id
    proto.decode_result(proto.encode(proto.make_result(rid, proto.SUCCEEDED, plan={}, verified=[K])), request_id=rid,
                        request=request)
    with pytest.raises(proto.ProtocolError):  # a component the install did not ask for is never vouched for
        proto.decode_result(proto.encode(proto.make_result(rid, proto.FAILED, error=(proto.HEALTH_UNPROVED, "x"),
                                                           verified=[OV])), request_id=rid, request=request)
    partial = proto.make_result(rid, proto.FAILED, error=(proto.HEALTH_UNPROVED, "x"), verified=[K])
    assert proto.decode_result(proto.encode(partial), request_id=rid, request=request)["verified"] == [K]
    with pytest.raises(ValueError):
        proto.make_result(rid, proto.SUCCEEDED, verified=["edge"])


def test_a_result_reached_through_a_junction_is_never_believed(tmp_path):
    root, outside = tmp_path / "app", tmp_path / "outside"
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    forged = outside / request.request_id
    forged.mkdir(parents=True)
    (forged / "result.json").write_bytes(proto.encode(proto.make_result(request.request_id, proto.SUCCEEDED,
                                                                        plan={})))
    proto.exchange_root(root).mkdir(parents=True)
    if not _junction(proto.exchange_dir(root, request.request_id), forged):
        pytest.skip("this account cannot create a junction")
    result = proto.WorkerRun(root, stand_in_spec(root, proto.exchange_dir(root, request.request_id) / "request.json"),
                             request).result()
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.UNSAFE_PATH


def test_a_consent_record_folder_reached_through_a_junction_is_refused(tmp_path):
    root, outside = tmp_path / "app", tmp_path / "outside"
    outside.mkdir()
    proto.exchange_root(root).mkdir(parents=True)
    if not _junction(proto.exchange_root(root) / proto.CONSENTS_DIR, outside):
        pytest.skip("this account cannot create a junction")
    with pytest.raises(proto.ProtocolError) as caught:
        proto.claim_consent(root, "a" * 32, "b" * 32)
    assert caught.value.code == proto.UNSAFE_PATH and list(outside.iterdir()) == []
    with pytest.raises(proto.ProtocolError):
        proto.claim_consent(root, "../" + "a" * 29, "b" * 32)


def test_a_second_worker_on_the_same_request_never_runs_it(world, no_acquisition):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)
    path = proto.write_request(world, request)
    assert proto.claim_request(world, request.request_id) is True  # the first worker
    assert proto.claim_request(world, request.request_id) is False
    code = worker.main(["--request", str(path), "--result", str(path.with_name("result.json")), "--session", SESSION],
                       repo_root=world, home_check=lambda r: "", facts=facts())
    assert code == proto.EXIT_NO_RESULT and not path.with_name("result.json").exists()


# =========================================================================== #
# P05B Stage 1 — Task D: the operation lifecycle (stand-in acquirers only; nothing is ever fetched)
# =========================================================================== #
class StandInAcquirer:
    """Puts the planned Kokoro files into the sandbox -- a few bytes, never a download. (Until v0.9.0 P01-D: Chatterbox
    Turbo's.)"""

    available = True

    def __init__(self, root: Path, *, complete=True, units=None, error=None, write=True, wait_for_cancel=False):
        self.root, self.complete, self.units, self.error = root, complete, units, error
        self.write, self.wait_for_cancel = write, wait_for_cancel
        self.calls = 0

    def acquire(self, plan, consent, *, progress, cancel_check):
        self.calls += 1
        if self.error is not None:
            raise self.error
        if self.wait_for_cancel:
            deadline = time.monotonic() + 10
            while not cancel_check() and time.monotonic() < deadline:
                time.sleep(0.01)
            return osl.AcquisitionReport(False, (), "stopped")
        if self.write:
            install_kokoro(self.root)
        progress({"unit": "kokoro-model", "done": 1, "total": 1})
        return osl.AcquisitionReport(self.complete, tuple(plan["acquire_units"]) if self.units is None else self.units)


PROVED = {K: True}


def test_a_consented_acquisition_succeeds_only_once_its_components_are_proved_working(world, tripwire, capsys):
    request = install_request([K], health=PROVED, spacy=True)
    acquirer = StandInAcquirer(world)
    code, result = run_main(world, request, facts=facts(health=PROVED, spacy=True), acquirer=acquirer, health=lambda c: PROVED)
    assert code == 0 and result["state"] == proto.SUCCEEDED and result["verified"] == [K] and acquirer.calls == 1
    assert component(result["plan"], K)["readiness"] == proto.READY
    assert [e["kind"] for e in events(capsys, request.request_id)] == ["started", "readiness", "plan", "progress"]
    assert (proto.exchange_root(world) / proto.CONSENTS_DIR / request.consent.consent_id).is_file()  # spent
    assert tripwire == []


@pytest.mark.parametrize("proof", ["none", "unproved", "broken"], ids=["none", "unproved", "broken"])
def test_without_a_post_install_proof_there_is_no_success(world, monkeypatch, proof):
    """v0.8.2 Phases 5C/5D: an engine's packages are its own environment's, so the proof after an install is that
    environment's receipt -- written only once its build proved it in its own interpreter -- and a fresh probe that does
    not find it broken. No receipt ("none": the environment was never built; "unproved": its proof did not finish, so
    none was written) or a probe that fails ("broken") is never a success. (Before 5D: a probe of the app's own Python
    that was missing, inconclusive or failed. Until v0.9.0 P01-D the engine here was Chatterbox Turbo's; Kokoro's
    follows the same rule.)"""
    state = {"none": "absent", "unproved": "not-ready", "broken": "ready"}[proof]
    kokoro_engine(world, monkeypatch, state=state, reason="its proof did not finish, so it has no receipt")
    request = install_request([K], health=PROVED, spacy=True)
    code, result = run_main(world, request, facts=facts(health=PROVED, spacy=True), acquirer=StandInAcquirer(world),
                            health=lambda c: {K: False} if proof == "broken" else {})
    assert code == proto.EXIT_CODES[proto.FAILED]
    assert result["error"]["code"] == proto.HEALTH_UNPROVED and result["verified"] == []


@pytest.mark.parametrize("kwargs, working", [({"complete": False}, [K]),
                                             ({"units": ("kokoro-model", "omnivoice-engine")}, []), ({"units": ()}, []),
                                             ({"error": OSError(28, "No space left on device")}, [])],
                         ids=["incomplete", "more-than-planned", "less-than-planned", "error"])
def test_an_incomplete_failed_or_unexpected_acquisition_is_never_a_success(world, kwargs, working):
    request = install_request([K], health=PROVED, spacy=True)
    code, result = run_main(world, request, facts=facts(health=PROVED, spacy=True), acquirer=StandInAcquirer(world, **kwargs),
                            health=lambda c: PROVED)
    assert code == proto.EXIT_CODES[proto.FAILED] and result["state"] == proto.FAILED
    # An incomplete report is still a failure, but the components that do work are named (proved afresh, Stage 2);
    # an acquisition outside the plan, or one that raised, is not trusted enough to be proved at all.
    assert result["error"]["code"] == proto.ACQUISITION_FAILED and result["verified"] == working


def test_cancel_reaches_an_active_acquisition_and_ends_it_cancelled(world):
    request = install_request([K], health=PROVED, spacy=True)
    path = proto.write_request(world, request)
    acquirer = StandInAcquirer(world, wait_for_cancel=True)
    timer = threading.Timer(0.3, lambda: proto.publish_once(path.with_name(proto.CANCEL_NAME), b"cancel\n"))
    timer.start()
    code = worker.main(["--request", str(path), "--result", str(path.with_name("result.json")), "--session", SESSION],
                       repo_root=world, home_check=lambda r: "", facts=facts(health=PROVED, spacy=True), acquirer=acquirer,
                       health=lambda c: PROVED)
    timer.join()
    result = proto.decode_result(proto.read_message_file(path.with_name("result.json")),
                                 request_id=request.request_id, request=request)
    assert code == proto.EXIT_CODES[proto.CANCELLED_STATE] and result["state"] == proto.CANCELLED_STATE
    assert acquirer.calls == 1 and result["verified"] == []


def test_a_consent_is_acted_on_once_and_never_replayed(world):
    consent = osu.consent_for(as_json([K], health=PROVED, spacy=True))
    acquirer = StandInAcquirer(world, write=False)  # reports done but leaves the plan unchanged
    first = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=consent)
    _, result = run_main(world, first, facts=facts(health=PROVED, spacy=True), acquirer=acquirer, health=lambda c: PROVED)
    assert result["error"]["code"] == proto.HEALTH_UNPROVED and acquirer.calls == 1
    duplicate = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=consent)  # same confirmation
    _, result = run_main(world, duplicate, facts=facts(health=PROVED, spacy=True), acquirer=acquirer, health=lambda c: PROVED)
    assert result["error"]["code"] == proto.CONSENT_USED and acquirer.calls == 1  # never acquired twice
    after_restart = proto.new_request(proto.ACTION_INSTALL, [K], session=SESSION, consent=consent)
    _, result = run_main(world, after_restart, session="b" * 32, facts=facts(health=PROVED, spacy=True), acquirer=acquirer)
    assert result["error"]["code"] == proto.WRONG_SESSION and acquirer.calls == 1


def test_an_install_with_nothing_to_acquire_is_proved_not_performed(world, no_acquisition):
    install_kokoro(world)
    request = install_request([K], health=PROVED, spacy=True)
    assert request.consent.units == ()
    code, result = run_main(world, request, facts=facts(health=PROVED, spacy=True), health=lambda c: PROVED,
                            acquirer=osl.DisabledAcquirer())  # explicit lifecycle test seam; production is gated
    assert code == 0 and result["state"] == proto.SUCCEEDED and result["verified"] == [K]
    assert not (proto.exchange_root(world) / proto.CONSENTS_DIR).exists()


def test_an_operation_settles_exactly_one_terminal_outcome_and_never_goes_back(world):
    request = proto.new_request(proto.ACTION_PLAN, [K], session=SESSION)

    def operation():
        return osl.Operation(request, planner=lambda health: as_json([K]), estimator=dict, emit=lambda k, p: None,
                             cancel_check=lambda: False)
    op = operation()
    assert op.run()["state"] == proto.SUCCEEDED and op.history == ["planning", "validating", "succeeded"]
    with pytest.raises(RuntimeError):
        op._finish(proto.FAILED, error=(proto.INTERNAL, "a second outcome"))
    with pytest.raises(RuntimeError):
        op._enter(osl.ACQUIRING)
    fresh = operation()
    fresh._enter(osl.VALIDATING)
    with pytest.raises(RuntimeError):
        fresh._enter(osl.VALIDATING)
    assert osl.DisabledAcquirer.available is False
    with pytest.raises(RuntimeError):
        osl.DisabledAcquirer().acquire({}, None, progress=print, cancel_check=lambda: False)


def test_the_worker_command_line_cannot_steer_acquisition_and_only_a_consent_can_start_one():
    import inspect
    import re

    options = re.findall(r'add_argument\("(--[a-z-]+)"', inspect.getsource(worker.main))
    assert options == ["--request", "--result", "--session"]  # nothing to choose a source, a unit or skip a check
    assert inspect.signature(worker.main).parameters["acquirer"].default is None  # None = the production acquirer
    source = inspect.getsource(worker.run)  # v0.7.0: built only for an install request, after which the consent rules
    assert "if request.action == proto.ACTION_INSTALL and acquirer is None:" in source
    assert isinstance(osl.Operation(proto.new_request(proto.ACTION_PLAN, [K], session=SESSION), planner=dict,
                                    estimator=dict, emit=print, cancel_check=bool).acquirer, osl.DisabledAcquirer)


# =========================================================================== #
# P05B Stage 1 — Task B: the real process tree, contained and ended (a second disposable app, no tripwire)
# =========================================================================== #
@pytest.fixture(scope="module")
def plain_app(tmp_path_factory):
    """Another disposable copy of the app with a pip-less ``.venv`` and no tripwire: these tests start grandchildren
    on purpose, to prove that cancelling, timing out or finishing a run ends every one of them. Its venv is made as
    :func:`app`'s is."""
    root = tmp_path_factory.mktemp("disposable-plain-app")
    shutil.copytree(REPO / "src" / "act", root / "src" / "act",
                    ignore=shutil.ignore_patterns("__pycache__"))
    (root / "files").mkdir()
    make_venv(venv_base(root), root / "env" / ".venv")
    return root


GRANDCHILD_CODE = "import os, sys, time; open(sys.argv[1], 'w').write(str(os.getpid())); time.sleep(45)"


def wait_for_pid(path: Path, bound_s: float = 30.0) -> int:
    deadline = time.monotonic() + bound_s
    while time.monotonic() < deadline:
        try:
            text = path.read_text()
        except OSError:
            text = ""
        if text:
            return int(text)
        time.sleep(0.02)
    raise AssertionError(f"{path.name} never appeared")


def tree_run(app: Path, tmp_path: Path, then, *, on_event=None,
             request: proto.Request = None) -> tuple[proto.WorkerRun, int, int]:
    """A stand-in worker that starts a grandchild (through the venv launcher, as an installer would) and then does
    *then* -- code, or a function of the request and its launch spec that returns code. Returns the run and the real
    interpreter PIDs of the worker and of the grandchild. The request is a Kokoro plan unless *request* is given."""
    if request is None:
        request = proto.new_request(proto.ACTION_PLAN, [K], session=proto.new_token())
    session = request.session
    path = proto.write_request(app, request)
    spec = proto.worker_launch(app, path, session)
    if callable(then):
        then = then(request, spec)
    own, grand = tmp_path / "own.pid", tmp_path / "grand.pid"
    script = ("import os, subprocess, sys, time\n"
              f"subprocess.Popen([sys.executable, '-c', {GRANDCHILD_CODE!r}, {str(grand)!r}])\n"
              f"open({str(own)!r}, 'w').write(str(os.getpid()))\n"
              f"while not (os.path.exists({str(grand)!r}) and open({str(grand)!r}).read()): time.sleep(0.02)\n"
              + then)
    stand_in = proto.LaunchSpec((spec.argv[0], "-c", script), spec.cwd, spec.env, spec.request_path, spec.result_path)
    run = proto.WorkerRun(app, stand_in, request, on_event=on_event)
    run.start()
    return run, wait_for_pid(own), wait_for_pid(grand)


def test_a_timed_out_worker_and_its_grandchild_are_ended_and_the_job_is_left_empty(plain_app, tmp_path):
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, "time.sleep(120)\n")
    started = time.monotonic()
    result = run.wait(1.0, cancel_grace_s=1.0)
    assert time.monotonic() - started < 30
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.TIMED_OUT and result["forced"]
    if os.name == "nt":  # every launcher and interpreter was a member, and none is left
        assert run.lingering == 0 and run.members_seen >= 3


def test_stopping_a_worker_ends_its_grandchild_too(plain_app, tmp_path):
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, "time.sleep(120)\n")
    result = run.stop(grace_s=1.0)
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert result["state"] == proto.CANCELLED_STATE and result["forced"] and run.terminated


def test_a_grandchild_left_behind_by_a_worker_that_exited_is_ended_with_the_run(plain_app, tmp_path):
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, "")  # the worker exits; its child would live on
    started = time.monotonic()
    result = run.wait(60)
    assert time.monotonic() - started < 30  # not held up by the grandchild's copy of the output pipe
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert not run.terminated and not run.timed_out
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.NO_RESULT
    if os.name != "nt":  # v0.8.x P5-A: ended before the worker was reaped, and the kernel confirmed it empty
        assert run.group_end == ownership().GROUP_ENDED and run.protocol_errors == []


def test_a_failing_event_callback_cannot_strand_the_worker(plain_app, tmp_path):
    count = 3000  # far more than a pipe buffer holds: a dead reader would block the worker for good
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    path = proto.write_request(plain_app, request)
    spec = proto.worker_launch(plain_app, path, session)
    cancel = str(path.with_name(proto.CANCEL_NAME))
    script = ("import os, time\n"
              "from act.runtime.setup import protocol as p\n"
              f"for i in range({count}):\n"
              f"    print(p.encode_event({request.request_id!r}, i, 'progress', {{'i': i, 'pad': 'x' * 100}}), "
              "flush=True)\n"
              "deadline = time.monotonic() + 30\n"
              f"while not os.path.exists({cancel!r}) and time.monotonic() < deadline: time.sleep(0.02)\n")
    stand_in = proto.LaunchSpec((spec.argv[0], "-c", script), spec.cwd, spec.env, spec.request_path, spec.result_path)
    calls = []

    def broken(event):
        calls.append(event["seq"])
        raise RuntimeError("the progress display went away")
    run = proto.WorkerRun(plain_app, stand_in, request, on_event=broken)
    run.start()
    result = run.wait(25)
    assert not run.timed_out and not run.terminated  # it was cancelled and stopped by itself, promptly
    assert calls == [0] and len(run.events) == count and run.callback_errors == [
        "RuntimeError: the progress display went away"]
    assert run.cancel_sent and result["state"] == proto.CANCELLED_STATE


@pytest.mark.skipif(os.name != "nt", reason="Windows Job Object containment")
def test_a_worker_that_cannot_be_contained_is_never_run(plain_app, tmp_path, monkeypatch):
    from act.runtime.process import job as process_containment

    def refused():
        raise OSError(5, "job objects are not allowed here")
    monkeypatch.setattr(process_containment, "ProcessJob", refused)
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    path = proto.write_request(plain_app, request)
    spec = proto.worker_launch(plain_app, path, session)
    marker = tmp_path / "RAN"
    stand_in = proto.LaunchSpec((spec.argv[0], "-c", f"open({str(marker)!r}, 'w').close()"), spec.cwd, spec.env,
                                spec.request_path, spec.result_path)
    run = proto.WorkerRun(plain_app, stand_in, request)
    with pytest.raises(process_containment.ContainmentUnavailable):
        run.start()
    time.sleep(1.0)
    assert not marker.exists() and run.process is None
    result = run.result()
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.CONTAINMENT_UNAVAILABLE
    assert proto.decode_result(proto.read_message_file(spec.result_path), request_id=request.request_id) == result


# --------------------------------------------------------------------------- #
# v0.8.x P5-A -- POSIX: a worker is never reaped before its process group is ended
# --------------------------------------------------------------------------- #
POSIX_GROUPS = pytest.mark.skipif(os.name == "nt", reason="POSIX process groups (Windows ends its Job Object)")


def ownership():
    """``act.runtime.process.ownership``: the module the run's POSIX group rule is (imported where it is used)."""
    from act.runtime.process import ownership as child_ownership

    return child_ownership


def identity(pid: int):
    return pid, ownership().process_start_time(pid)


def end_by_identity(*identities) -> None:
    """The test's own clean-up of a process it started, by pid and kernel start time (never by name)."""
    for pid, start in identities:
        ownership().signal_if_same(pid, start, signal.SIGKILL)


@POSIX_GROUPS
def test_a_valid_result_stays_valid_when_a_grandchild_outlives_the_worker(plain_app, tmp_path):
    def publish(request, spec):
        return ("from pathlib import Path\n"
                "from act.runtime.setup import protocol as p\n"
                f"p.publish_once(Path({str(spec.result_path)!r}), p.encode(p.make_result({request.request_id!r}, "
                "p.SUCCEEDED, plan={'stand-in': True})))\n")
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, publish)
    result = run.wait(60)
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert result["state"] == proto.SUCCEEDED and result["forced"] is False and result["plan"] == {"stand-in": True}
    assert run.group_end == ownership().GROUP_ENDED and run.protocol_errors == []
    assert run.process.returncode == 0 and not run.terminated and run.lingering is None


@POSIX_GROUPS
def test_a_worker_that_stops_by_itself_on_cancel_does_not_leave_its_grandchild(plain_app, tmp_path):
    def obey_cancel(request, spec):
        cancel = str(proto.exchange_dir(plain_app, request.request_id) / proto.CANCEL_NAME)
        return f"while not os.path.exists({cancel!r}): time.sleep(0.02)\n"
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, obey_cancel)
    started = time.monotonic()
    result = run.stop(grace_s=20)
    assert time.monotonic() - started < 15 and not run.terminated  # it stopped by itself, well inside the grace
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert result["state"] == proto.CANCELLED_STATE and result["forced"]
    assert run.group_end == ownership().GROUP_ENDED


@POSIX_GROUPS
def test_a_worker_that_crashes_is_a_failure_and_its_grandchild_is_ended(plain_app, tmp_path):
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, "os.kill(os.getpid(), 9)\n")
    result = run.wait(60)
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.NO_RESULT and result["forced"]
    assert "exit status -9" in result["error"]["message"] and run.group_end == ownership().GROUP_ENDED


@POSIX_GROUPS
def test_a_worker_reaped_behind_the_runs_back_never_has_its_group_signalled(plain_app, tmp_path):
    """Fail-safe direction: if anything reaps the worker before the run ends, its id -- the group's id -- may be handed
    on, so nothing is signalled. The grandchild is proved untouched, the run says why, and the result is still a
    failure (the test then ends the grandchild itself, by identity)."""
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, "")
    grandchild = identity(grandchild_pid)
    try:
        assert run.process.wait(timeout=30) == 0  # someone else reaps it
        result = run.wait(10)
        time.sleep(0.2)
        assert not process_gone(grandchild_pid), "a group whose leader was reaped must never be signalled"
        assert run.group_end == ownership().GROUP_UNPROVED
        assert any("was not signalled" in e for e in run.protocol_errors), run.protocol_errors
        # v0.8.x P5-A-R1: still a failure, now named for what the run could not do; the missing result is kept in it
        assert result["state"] == proto.FAILED and result["error"]["code"] == proto.CONTAINMENT_UNPROVED, result
        assert "without reporting a result" in result["error"]["message"] and result["forced"]
    finally:
        end_by_identity(grandchild)
    deadline = time.monotonic() + 5
    while not process_gone(grandchild_pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert process_gone(grandchild_pid)


@POSIX_GROUPS
def test_ending_a_workers_group_leaves_unrelated_processes_alone(plain_app, tmp_path):
    same_group = subprocess.Popen(["/bin/sleep", "600"])
    own_session = subprocess.Popen(["/bin/sleep", "600"], start_new_session=True)
    bystanders = [identity(p.pid) for p in (same_group, own_session)]
    try:
        for then in ("", "time.sleep(120)\n"):  # a normal exit, then a time-out
            folder = tmp_path / f"run-{len(then)}"
            folder.mkdir()
            run, worker_pid, grandchild_pid = tree_run(plain_app, folder, then)
            run.wait(60 if not then else 1.0, cancel_grace_s=1.0)
            assert process_gone(worker_pid) and process_gone(grandchild_pid)
        assert same_group.poll() is None and own_session.poll() is None
    finally:
        end_by_identity(*bystanders)
        same_group.wait()
        own_session.wait()


@POSIX_GROUPS
def test_the_client_does_not_reap_the_worker_before_its_group_is_ended(plain_app, tmp_path, monkeypatch):
    """What the wizard and Install & Continue call: ``optional_setup_client.run`` watches the worker without reaping
    it, so the run's end still ends a grandchild the worker left behind."""
    from act.runtime.setup import client

    grand, own = tmp_path / "grand.pid", tmp_path / "own.pid"
    script = ("import os, subprocess, sys, time\n"
              f"subprocess.Popen([sys.executable, '-c', {GRANDCHILD_CODE!r}, {str(grand)!r}])\n"
              f"open({str(own)!r}, 'w').write(str(os.getpid()))\n"
              f"while not (os.path.exists({str(grand)!r}) and open({str(grand)!r}).read()): time.sleep(0.02)\n")
    real_launch = proto.worker_launch

    def stand_in_launch(root, path, session, **kwargs):
        spec = real_launch(root, path, session, **kwargs)
        return proto.LaunchSpec((spec.argv[0], "-c", script), spec.cwd, spec.env, spec.request_path, spec.result_path)
    monkeypatch.setattr(proto, "worker_launch", stand_in_launch)
    started = time.monotonic()
    result = client.run(plain_app, proto.ACTION_PLAN, [K], timeout_s=60, poll_s=0.05)
    assert time.monotonic() - started < 30
    assert process_gone(wait_for_pid(own)) and process_gone(wait_for_pid(grand))
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.NO_RESULT


@POSIX_GROUPS
def test_without_the_ownership_module_a_posix_worker_is_never_started(plain_app, tmp_path, monkeypatch):
    """Partial start-up fails closed: nothing could later prove which group is the worker's, so it never runs."""
    import act.runtime.process as process_package
    from act.runtime.process import job as process_containment

    # Both halves, as before the move: ``from act.runtime.process import ownership`` takes the package's attribute
    # first, so the attribute goes and the module entry is blanked.
    monkeypatch.delattr(process_package, "ownership", raising=False)
    monkeypatch.setitem(sys.modules, "act.runtime.process.ownership", None)  # the import now fails
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    spec = proto.worker_launch(plain_app, proto.write_request(plain_app, request), session)
    marker = tmp_path / "RAN"
    stand_in = proto.LaunchSpec((spec.argv[0], "-c", f"open({str(marker)!r}, 'w').close()"), spec.cwd, spec.env,
                                spec.request_path, spec.result_path)
    run = proto.WorkerRun(plain_app, stand_in, request)
    with pytest.raises(process_containment.ContainmentUnavailable):
        run.start()
    time.sleep(1.0)
    assert not marker.exists() and run.process is None
    result = run.result()
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.CONTAINMENT_UNAVAILABLE


def test_a_job_keeps_the_released_windows_path_on_every_platform(plain_app, monkeypatch):
    """Windows is unchanged by construction: a run whose process carries a Job Object ends through the job (terminate,
    accounting, close) and ``poll``/``wait`` exactly as before; the POSIX group rule is never consulted. Pinned here on
    any platform with a real short-lived process and a recording stand-in job."""
    child_ownership = ownership()
    calls = []

    class Job:
        def terminate(self):
            calls.append("terminate")

        def accounting(self):
            calls.append("accounting")
            return 0, 3

        def close(self):
            calls.append("close")

    def spawn(argv, **kwargs):
        proc = subprocess.Popen([sys.executable, "-c", "pass"], **kwargs)
        proc.act_job = Job()
        return proc

    def never(*_args, **_kwargs):
        raise AssertionError("the POSIX group rule was consulted for a run with a job")
    for name in ("has_exited", "wait_exited", "end_led_group"):
        monkeypatch.setattr(child_ownership, name, never)
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    spec = proto.worker_launch(plain_app, proto.write_request(plain_app, request), session)
    run = proto.WorkerRun(plain_app, spec, request, spawn=spawn)
    run.start()
    result = run.wait(30)
    assert calls == ["terminate", "accounting", "close"] and run.lingering == 0 and run.members_seen == 3
    assert run.group_end is None and run.process.returncode == 0 and not run.running()
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.NO_RESULT


# --------------------------------------------------------------------------- #
# v0.8.x P5-A-R1 -- a POSIX run whose worker's group was not confirmed empty is never a success
# --------------------------------------------------------------------------- #
def success_code(request: proto.Request, spec: proto.LaunchSpec, verified=()) -> str:
    """Code for a stand-in worker that publishes its own valid success, as the real worker does, and then exits."""
    return ("from pathlib import Path\n"
            "from act.runtime.setup import protocol as p\n"
            f"p.publish_once(Path({str(spec.result_path)!r}), p.encode(p.make_result({request.request_id!r}, "
            f"p.SUCCEEDED, plan={{'stand-in': True}}, verified={list(verified)!r})))\n")


def published(run: proto.WorkerRun) -> dict:
    """What the run's result file holds now (the worker's own answer, or the one the run published in its place)."""
    return proto.decode_result(proto.read_message_file(run.spec.result_path), request_id=run.request.request_id,
                               request=run.request)


def wait_gone(pid: int, bound_s: float = 5.0) -> bool:
    deadline = time.monotonic() + bound_s
    while not process_gone(pid) and time.monotonic() < deadline:
        time.sleep(0.05)
    return process_gone(pid)


def no_time_to_confirm(monkeypatch) -> list:
    """Seam, nothing faked: the run's own ``end_led_group`` -- the same identity proof and a real SIGKILL -- given no
    time to confirm the group empty. While a member is still alive, its real answer is GROUP_REMAINING. Returns the
    answers."""
    child_ownership = ownership()
    real = child_ownership.end_led_group
    answers = []

    def zero_bound(proc, start_time, *, bound_s=child_ownership.SHUTDOWN_BOUND_S):
        answers.append(real(proc, start_time, bound_s=0.0))
        return answers[-1]
    monkeypatch.setattr(child_ownership, "end_led_group", zero_bound)
    return answers


def group_end_reported_as(monkeypatch, answer: str) -> list:
    """Seam: the worker's group is really ended (the real ``end_led_group``), then the run is told *answer* -- for an
    answer this Mac cannot give on demand (GROUP_SIGNALLED is Linux's; a member SIGKILL does not end). Returns the real
    answers, so a test can show nothing was left behind by the seam itself."""
    child_ownership = ownership()
    real = child_ownership.end_led_group
    real_answers = []

    def reported(proc, start_time, *, bound_s=child_ownership.SHUTDOWN_BOUND_S):
        real_answers.append(real(proc, start_time, bound_s=bound_s))
        return answer
    monkeypatch.setattr(child_ownership, "end_led_group", reported)
    return real_answers


def stand_in_install_request() -> proto.Request:
    """A Kokoro install request with a well-formed consent; the stand-in worker never checks it against a plan."""
    consent = proto.Consent(proto.new_token(), proto.CONTEXT_MAIN, (K,), {K: proto.SCOPE_INSTALL}, ("kokoro-model",),
                            (), 0, "0" * 64)
    return proto.new_request(proto.ACTION_INSTALL, [K], session=proto.new_token(), consent=consent)


@POSIX_GROUPS
def test_a_success_whose_group_id_could_not_be_proved_is_a_containment_failure(plain_app, tmp_path):
    """The worker publishes a valid success and exits, then something reaps it behind the run's back: its id -- the
    group's -- may be handed on, so nothing may be signalled, and nobody can say whether its grandchild still runs."""
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, success_code)
    grandchild = identity(grandchild_pid)
    try:
        assert run.process.wait(timeout=30) == 0  # someone else reaps it
        result = run.wait(10)
        time.sleep(0.2)
        assert not process_gone(grandchild_pid), "a group whose leader was reaped must never be signalled"
        assert run.group_end == ownership().GROUP_UNPROVED
        assert result["state"] == proto.FAILED, (result, run.group_end)
        assert result["error"]["code"] == proto.CONTAINMENT_UNPROVED and result["forced"] and result["plan"] is None
        assert "could not be proved" in result["error"]["message"]
        assert "reported success" in result["error"]["message"]  # the worker's own answer is not lost
        assert run.result() is result  # settled once; asking again cannot turn it into a success
        assert published(run)["state"] == proto.SUCCEEDED  # the worker's own file is never overwritten
    finally:
        end_by_identity(grandchild)
    assert wait_gone(grandchild_pid)


@POSIX_GROUPS
def test_a_success_read_directly_after_a_reap_behind_the_runs_back_is_not_a_success(plain_app, tmp_path):
    """``result()`` on its own -- without ``wait``/``stop`` -- once the worker was reaped elsewhere: the group is still
    judged first (here: unproved, so not signalled), and the worker's success is not returned."""
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, success_code)
    grandchild = identity(grandchild_pid)
    try:
        assert run.process.wait(timeout=30) == 0
        result = run.result()
        time.sleep(0.2)
        assert not process_gone(grandchild_pid), "a group whose leader was reaped must never be signalled"
        assert result["state"] == proto.FAILED, (result, run.group_end)
        assert result["error"]["code"] == proto.CONTAINMENT_UNPROVED and run.group_end == ownership().GROUP_UNPROVED
        assert run.result() is result
    finally:
        end_by_identity(grandchild)
    assert wait_gone(grandchild_pid)


@POSIX_GROUPS
def test_a_success_whose_group_was_not_confirmed_empty_is_a_containment_failure(plain_app, tmp_path, monkeypatch):
    """The worker publishes a valid success and exits while its grandchild lives on; the group is SIGKILLed (identity
    proved) but not confirmed empty in time: GROUP_REMAINING. Unrelated processes are untouched."""
    answers = no_time_to_confirm(monkeypatch)
    same_group = subprocess.Popen(["/bin/sleep", "600"])
    own_session = subprocess.Popen(["/bin/sleep", "600"], start_new_session=True)
    bystanders = [identity(p.pid) for p in (same_group, own_session)]
    try:
        run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, success_code)
        result = run.wait(60)
        assert answers == [ownership().GROUP_REMAINING] and run.group_end == ownership().GROUP_REMAINING
        assert result["state"] == proto.FAILED, (result, run.group_end)
        assert result["error"]["code"] == proto.CONTAINMENT_INCOMPLETE and result["forced"] and result["plan"] is None
        assert "had not ended" in result["error"]["message"] and "reported success" in result["error"]["message"]
        assert any("had not ended in time" in e for e in run.protocol_errors), run.protocol_errors
        assert run.result() is result and published(run)["state"] == proto.SUCCEEDED
        assert process_gone(worker_pid) and wait_gone(grandchild_pid)  # the SIGKILL was real
        assert same_group.poll() is None and own_session.poll() is None
    finally:
        end_by_identity(*bystanders)
        same_group.wait()
        own_session.wait()


@POSIX_GROUPS
def test_a_group_signalled_where_emptiness_cannot_be_read_is_not_a_success(plain_app, tmp_path, monkeypatch):
    """GROUP_SIGNALLED (Linux, development only): SIGKILL was sent while the id was proved, but the platform cannot say
    the group is empty. Without that evidence the run does not vouch for its cleanup: not a success."""
    real_answers = group_end_reported_as(monkeypatch, ownership().GROUP_SIGNALLED)
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, success_code)
    result = run.wait(60)
    assert real_answers == [ownership().GROUP_ENDED]  # the seam only renamed the answer; nothing was left behind
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert result["state"] == proto.FAILED, (result, run.group_end)
    assert result["error"]["code"] == proto.CONTAINMENT_INCOMPLETE and "cannot confirm" in result["error"]["message"]
    assert any("cannot confirm" in e for e in run.protocol_errors), run.protocol_errors


@POSIX_GROUPS
def test_an_install_success_with_unconfirmed_cleanup_keeps_what_was_proved_but_is_not_a_success(
        plain_app, tmp_path, monkeypatch):
    """What was installed and proved stays named (``verified``: the caller can still use it), but the outcome is a
    containment failure and its text never reads as an unqualified "Installed and checked"."""
    from act.runtime.setup import client

    no_time_to_confirm(monkeypatch)
    request = stand_in_install_request()
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, lambda r, s: success_code(r, s, verified=[K]),
                                               request=request)
    result = run.wait(60)
    assert published(run)["state"] == proto.SUCCEEDED and published(run)["verified"] == [K]
    assert result["state"] == proto.FAILED, (result, run.group_end)
    assert result["error"]["code"] == proto.CONTAINMENT_INCOMPLETE and result["verified"] == [K]
    text = client.result_text(result)
    assert not text.startswith("Installed and checked") and "Kokoro" in text and "had not ended" in text
    assert process_gone(worker_pid) and wait_gone(grandchild_pid)


@POSIX_GROUPS
def test_a_run_with_no_result_and_unconfirmed_cleanup_publishes_a_containment_failure(plain_app, tmp_path,
                                                                                         monkeypatch):
    """No result from the worker and its group not confirmed empty: still a failure, and the one the run publishes in
    the worker's place says both."""
    no_time_to_confirm(monkeypatch)
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, "")
    result = run.wait(60)
    assert run.group_end == ownership().GROUP_REMAINING
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.CONTAINMENT_INCOMPLETE, result
    assert "without reporting a result" in result["error"]["message"] and result["forced"]
    assert published(run) == result  # published once, atomically, in the worker's place
    assert process_gone(worker_pid) and wait_gone(grandchild_pid)


@POSIX_GROUPS
@pytest.mark.parametrize("how", ["cancel", "timeout"])
def test_cancel_and_timeout_with_confirmed_cleanup_keep_their_outcomes(plain_app, tmp_path, how):
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, "time.sleep(120)\n")
    result = run.stop(grace_s=1.0) if how == "cancel" else run.wait(1.0, cancel_grace_s=1.0)
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert run.group_end == ownership().GROUP_ENDED and run.protocol_errors == [] and run.terminated
    expected = (proto.CANCELLED_STATE, proto.CANCELLED) if how == "cancel" else (proto.FAILED, proto.TIMED_OUT)
    assert (result["state"], result["error"]["code"]) == expected and result["forced"]
    assert published(run) == result


@POSIX_GROUPS
@pytest.mark.parametrize("how", ["cancel", "timeout"])
def test_cancel_and_timeout_with_unconfirmed_cleanup_are_containment_failures(plain_app, tmp_path, monkeypatch, how):
    """A Cancel or a time-out whose group end is not confirmed is reported as that, not as a clean cancel: the reason
    the run was stopped is kept in the text, and the flags say how it was stopped."""
    real_answers = group_end_reported_as(monkeypatch, ownership().GROUP_REMAINING)
    run, worker_pid, grandchild_pid = tree_run(plain_app, tmp_path, "time.sleep(120)\n")
    result = run.stop(grace_s=1.0) if how == "cancel" else run.wait(1.0, cancel_grace_s=1.0)
    assert real_answers and set(real_answers) == {ownership().GROUP_ENDED}  # nothing was really left
    assert process_gone(worker_pid) and process_gone(grandchild_pid)
    assert run.terminated and run.timed_out == (how == "timeout")
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.CONTAINMENT_INCOMPLETE, result
    assert ("Cancelled" if how == "cancel" else "took too long") in result["error"]["message"]
    assert published(run) == result


@POSIX_GROUPS
def test_the_client_reports_a_containment_failure_instead_of_the_workers_success(plain_app, tmp_path, monkeypatch):
    """The public caller (``optional_setup_client.run``: the wizard and Install & Continue) receives the containment
    failure, not the success the worker published."""
    from act.runtime.setup import client

    answers = no_time_to_confirm(monkeypatch)
    grand = tmp_path / "grand.pid"
    real_launch = proto.worker_launch

    def stand_in_launch(root, path, session, **kwargs):
        spec = real_launch(root, path, session, **kwargs)
        _, request_id = proto.check_exchange_path(root, str(spec.request_path), proto.REQUEST_NAME)
        script = ("import os, subprocess, sys, time\n"
                  "from pathlib import Path\n"
                  "from act.runtime.setup import protocol as p\n"
                  f"subprocess.Popen([sys.executable, '-c', {GRANDCHILD_CODE!r}, {str(grand)!r}])\n"
                  f"while not (os.path.exists({str(grand)!r}) and open({str(grand)!r}).read()): time.sleep(0.02)\n"
                  f"p.publish_once(Path({str(spec.result_path)!r}), p.encode(p.make_result({request_id!r}, "
                  "p.SUCCEEDED, plan={'stand-in': True})))\n")
        return proto.LaunchSpec((spec.argv[0], "-c", script), spec.cwd, spec.env, spec.request_path, spec.result_path)
    monkeypatch.setattr(proto, "worker_launch", stand_in_launch)
    result = client.run(plain_app, proto.ACTION_PLAN, [K], timeout_s=60, poll_s=0.05)
    assert answers == [ownership().GROUP_REMAINING]
    assert result["state"] == proto.FAILED and result["error"]["code"] == proto.CONTAINMENT_INCOMPLETE, result
    assert result["plan"] is None and "had not ended" in client.result_text(result)
    assert wait_gone(wait_for_pid(grand))


def test_a_job_run_keeps_the_workers_own_success_on_every_platform(plain_app, monkeypatch):
    """P5-A-R1 leaves the Job Object path alone: with a job (Windows), a worker's valid success is the run's answer as
    released, and the POSIX group rule -- and its containment verdict -- is never consulted."""
    child_ownership = ownership()
    calls = []

    class Job:
        def terminate(self):
            calls.append("terminate")

        def accounting(self):
            calls.append("accounting")
            return 0, 2

        def close(self):
            calls.append("close")

    def never(*_args, **_kwargs):
        raise AssertionError("the POSIX group rule was consulted for a run with a job")
    for name in ("has_exited", "wait_exited", "end_led_group"):
        monkeypatch.setattr(child_ownership, name, never)
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    spec = proto.worker_launch(plain_app, proto.write_request(plain_app, request), session)
    script = success_code(request, spec)

    def spawn(argv, **kwargs):
        proc = subprocess.Popen([sys.executable, "-c", script], **kwargs)
        proc.act_job = Job()
        return proc
    run = proto.WorkerRun(plain_app, spec, request, spawn=spawn)
    run.start()
    result = run.wait(30)
    assert calls == ["terminate", "accounting", "close"] and run.lingering == 0 and run.members_seen == 2
    assert run.group_end is None and run.protocol_errors == []
    assert result["state"] == proto.SUCCEEDED and result["forced"] is False and result["plan"] == {"stand-in": True}


# =========================================================================== #
# v0.8.x P4C remediation — a POSIX venv's interpreter link into this copy's own Python
# =========================================================================== #
#: ``python -m venv`` makes ``.venv/bin/python`` a symlink only off Windows; Windows' rule is pinned further below.
POSIX_ONLY = pytest.mark.skipif(os.name == "nt", reason="python -m venv makes interpreter links only off Windows")
#: Where setup's stage 0 puts a fresh copy's own base CPython, relative to the copy (v0.8.2 Phase 9, finding 9A-03):
#: the uv-managed folder, ``act.runtime.env.python.managed``. ``proto.app_python`` never resolves to the interpreter of v0.8.1
#: and earlier (``files/runtime-data/python``, retired in v0.9.0 P02-A).
BASE_HOME = app_python_paths.managed(Path(), "darwin").parent.parent
BASE = BASE_HOME.as_posix()


def clone_tree(source: Path, destination: Path) -> None:
    """Copy *source* to *destination*, links kept as links: an APFS clone on a Mac (instant), a plain copy elsewhere."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "darwin" and subprocess.run(["/bin/cp", "-cR", str(source), str(destination)],
                                                   capture_output=True).returncode == 0:
        return
    shutil.rmtree(destination, ignore_errors=True)
    shutil.copytree(source, destination, symlinks=True)


def own_base_python(root: Path) -> Path:
    """Give the disposable copy *root* its own base CPython where setup's stage 0 puts it (:data:`BASE_HOME`): a copy
    of the one running this suite. Returns its ``bin/python3.12``, which is what the app resolves for the copy."""
    clone_tree(Path(sys.base_prefix), root / BASE_HOME)
    python = proto.app_python(root)
    assert python == root / BASE_HOME / "bin" / proto.POSIX_APP_PYTHON, python
    assert python.is_file() and not venv_layout.is_link(python), python
    return python


def make_venv(base: Path, venv: Path) -> None:
    """``<base> -m venv``, as ``bootstrap.create_venv`` builds the app's environment (pip-less: nothing here needs
    it)."""
    made = subprocess.run([str(base), "-I", "-m", "venv", "--without-pip", str(venv)], capture_output=True, text=True,
                          timeout=300)
    assert made.returncode == 0, made.stderr


def venv_base(root: Path) -> Path:
    """The base Python a disposable copy's ``.venv`` is made from. POSIX: the copy's own -- setup's real layout, and the
    only base the launch accepts behind the venv's link. Windows: the suite's own base interpreter, as before."""
    if os.name == "nt":
        return Path(getattr(sys, "_base_executable", "") or sys.executable)
    return own_base_python(root)


@pytest.fixture
def linked_copy(tmp_path):
    """A fresh copy holding what the launch rule reads: its own base Python and a real ``-m venv`` made from it."""
    root = tmp_path / "app"
    make_venv(own_base_python(root), root / "env" / ".venv")
    return root


def link_chain(python: Path) -> list[tuple[str, str]]:
    chain, current = [], python
    while current.is_symlink():
        target = os.readlink(current)
        chain.append((str(current), target))
        current = Path(target) if os.path.isabs(target) else current.parent / target
    return chain


def relink(link: Path, target) -> None:
    link.unlink()
    link.symlink_to(target)


def refused(root: Path, *words: str) -> str:
    """The launch rule refuses *root*'s console Python, and ``worker_launch`` refuses it with the same words."""
    problem = proto.interpreter_problem(root)
    assert problem, "the launch rule accepted an interpreter it must refuse"
    for word in words:
        assert word in problem, problem
    with pytest.raises(proto.ProtocolError) as caught:
        proto.worker_launch(root, root / "files" / "request.json", SESSION)
    assert caught.value.code == proto.WRONG_INTERPRETER and str(caught.value) == problem
    return problem


def new_requests(root: Path, before: set) -> list[Path]:
    exchange = proto.exchange_root(root)
    return sorted(p for p in exchange.iterdir() if p.is_dir() and p.name not in before | {proto.CONSENTS_DIR})


def request_names(root: Path) -> set:
    exchange = proto.exchange_root(root)
    return {p.name for p in exchange.iterdir()} if exchange.is_dir() else set()


def test_the_app_python_location_agrees_with_setup_and_the_integrity_check():
    from act.runtime.bootstrap import common
    from act.runtime.env import integrity as venv_integrity

    # v0.9.0 P02-A: the historical place both named (files/runtime-data/python) is gone from both; the one resolver
    # names the managed interpreter, whatever the copy's .venv says.
    assert not hasattr(proto, "APP_PYTHON_PARTS") and not hasattr(venv_integrity, "APP_PYTHON_PARTS")
    assert proto.app_python(Path("ROOT")) == app_python_paths.managed(Path("ROOT"), "darwin")
    assert proto.POSIX_APP_PYTHON == "python%d.%d" % proto.MAIN_PYTHON
    if os.name != "nt":
        assert proto.app_python(common.FILES_DIR.parent) == common.APP_PYTHON


def test_the_real_app_environment_on_this_computer_passes_the_launch_rule_and_the_workers_own_check():
    """Read-only. When the suite runs in this checkout's own ``env/.venv`` (v0.9.0 P03-C) both checks pass: on a Mac
    its console Python is the venv link this rule is for. A checkout whose development interpreter is still the earlier
    top-level ``.venv`` has no ``env/.venv`` yet, and both checks refuse it."""
    if venv_layout.same_path(sys.prefix, env_paths.base_env(REPO)):
        assert proto.interpreter_problem(REPO) == ""
        assert proto.worker_home_problem(REPO) == ""
    else:
        assert proto.interpreter_problem(REPO) != ""
        assert proto.worker_home_problem(REPO) != ""


@POSIX_ONLY
def test_a_real_venv_link_into_this_copys_own_python_is_accepted(linked_copy):
    root, python = linked_copy, proto.main_console_python(linked_copy)
    chain = link_chain(python)
    assert chain and chain[-1][1] == str(proto.app_python(root))  # what -m venv really made: links ending at the base
    assert venv_layout.unsafe_component(root, python) == python  # the general rule still calls it a link (unchanged)
    assert proto.interpreter_problem(root) == ""
    worker_file = root / "src" / "act" / "runtime" / "setup" / "worker.py"
    worker_file.parent.mkdir(parents=True)
    worker_file.write_text("", encoding="utf-8")
    path = proto.write_request(root, proto.new_request(proto.ACTION_PLAN, [K], session=SESSION))
    spec = proto.worker_launch(root, path, SESSION, base_env={"PATH": "x", "PYTHONPATH": "evil", "VIRTUAL_ENV": "v"})
    assert spec.argv[:5] == (str(python), "-E", "-s", str(worker_file), "--request") and spec.env == {"PATH": "x"}


@POSIX_ONLY
def test_a_venv_made_through_the_base_pythons_own_alias_is_accepted(tmp_path):
    """``python3`` beside ``python3.12`` is the standalone build's own alias: a venv made through it is still this
    copy's."""
    root = tmp_path / "app"
    base = own_base_python(root)
    alias = base.with_name("python3")
    assert alias.is_symlink() and os.readlink(alias) == "python3.12"
    make_venv(alias, root / "env" / ".venv")
    assert proto.interpreter_problem(root) == ""


@POSIX_ONLY
@pytest.mark.parametrize("case", ["foreign-copy", "direct-foreign", "unexpected-hop", "relative-escape",
                                  "absolute-unnormalised", "dangling", "loop", "too-long"])
def test_a_link_that_leaves_or_redirects_this_copys_chain_is_refused(linked_copy, tmp_path, case):
    root = linked_copy
    venv_bin = root / "env" / ".venv" / "bin"
    if case == "foreign-copy":  # another copy of the app, with its own perfectly good Python
        relink(venv_bin / "python3.12", own_base_python(tmp_path / "other-copy"))
        refused(root, "not this copy's own")
    elif case == "direct-foreign":
        relink(venv_bin / "python", Path(sys.base_prefix) / "bin" / "python3.12")  # the suite's own installation
        refused(root, "not this copy's own")
    elif case == "unexpected-hop":
        (venv_bin / "evil").symlink_to(proto.app_python(root))
        relink(venv_bin / "python", "evil")
        refused(root, "unexpected link")
    elif case == "relative-escape":  # lands on the right file, but by a path the rule does not vouch for
        relink(venv_bin / "python", f"../../../{BASE}/bin/python3.12")  # env/.venv/bin up to the copy (P03-C)
        assert os.path.samefile(venv_bin / "python", proto.app_python(root))
        refused(root, "unexpected link")
    elif case == "absolute-unnormalised":
        relink(venv_bin / "python3.12", f"{root}/{BASE}/bin/../bin/python3.12")
        assert os.path.samefile(venv_bin / "python", proto.app_python(root))
        refused(root, "unexpected link")
    elif case == "dangling":
        (venv_bin / "python3.12").unlink()
        refused(root, "broken link")
    elif case == "loop":
        relink(venv_bin / "python", "python3")
        relink(venv_bin / "python3", "python")
        refused(root, "more links than")
    else:  # every name allowed, but longer than any venv makes
        relink(venv_bin / "python", "python3")
        relink(venv_bin / "python3", "python3.12")
        relink(venv_bin / "python3.12", proto.app_python(root).with_name("python"))
        relink(proto.app_python(root).with_name("python"), "python3")
        assert os.path.samefile(venv_bin / "python", proto.app_python(root))
        refused(root, "more links than")


@POSIX_ONLY
def test_a_moved_or_copied_environment_is_refused(linked_copy, tmp_path):
    """Copied elsewhere (or its folder moved), the venv's links still name the first copy's Python."""
    moved = tmp_path / "moved"
    clone_tree(linked_copy, moved)
    refused(moved, "not this copy's own")
    # Even pointed at its new copy's Python, pyvenv.cfg still says it was made, and from what, somewhere else.
    relink(moved / "env" / ".venv" / "bin" / "python3.12", proto.app_python(moved))
    refused(moved, "pyvenv.cfg")


@POSIX_ONLY
@pytest.mark.parametrize("case", ["env", "env/.venv", "env/.venv/bin", BASE, f"{BASE}/bin", f"{BASE}/bin/python3.12"])
def test_a_redirected_folder_or_base_python_is_refused(linked_copy, case):
    place = linked_copy / case
    real = place.with_name(place.name + "-real")
    place.rename(real)
    place.symlink_to(real)
    refused(linked_copy, "link")


@POSIX_ONLY
@pytest.mark.parametrize("case", ["missing", "empty", "folder", "not-executable"])
def test_a_missing_or_corrupt_base_python_is_refused(linked_copy, case):
    base = proto.app_python(linked_copy)
    base.unlink()
    if case == "empty":
        base.write_bytes(b"")
        base.chmod(0o755)
    elif case == "folder":
        base.mkdir()
    elif case == "not-executable":
        base.write_bytes(b"\xcf\xfa\xed\xfe" + b"\0" * 64)
        base.chmod(0o644)
    refused(linked_copy, "this copy's own Python")


@POSIX_ONLY
@pytest.mark.parametrize("change, words", [
    ("home = /elsewhere/python/bin", "pyvenv.cfg home"),
    ("include-system-site-packages = true", "not isolated"),
    ("version = 3.11.9", "3.12"),
    ("command = /elsewhere/python/bin/python3.12 -m venv /elsewhere/.venv", "pyvenv.cfg command"),
    ("executable = /elsewhere/python/bin/python3.12", "pyvenv.cfg executable"),
    ("<no command>", "pyvenv.cfg command"),
    ("<missing>", "pyvenv.cfg"),
    ("<link>", "pyvenv.cfg is a link"),
    # v0.8.x P5-A: ``executable`` must be there, absolute, and exactly this copy's own ``python3.12``.
    ("<no executable>", "pyvenv.cfg executable"),
    ("executable =", "pyvenv.cfg executable"),
    ("executable = python3.12", "pyvenv.cfg executable"),
    ("executable = <root>/<base>/bin/python3", "pyvenv.cfg executable"),
    ("executable = <root>/<base>/bin/python", "pyvenv.cfg executable"),
    ("executable = <root>/env/.venv/bin/python3.12", "pyvenv.cfg executable"),
    ("executable = <root>/.venv/bin/python3.12", "pyvenv.cfg executable"),  # v0.9.0 P03-C: the earlier place
    ("executable = <root>/<base>/bin/../bin/python3.12x", "pyvenv.cfg executable"),
    ("home =", "pyvenv.cfg home"),
])
def test_a_tampered_pyvenv_cfg_is_refused(linked_copy, tmp_path, change, words):
    cfg = linked_copy / "env" / ".venv" / "pyvenv.cfg"
    lines = cfg.read_text(encoding="utf-8").splitlines()
    if change == "<missing>":
        cfg.unlink()
    elif change == "<link>":
        elsewhere = tmp_path / "pyvenv.cfg"
        elsewhere.write_bytes(cfg.read_bytes())
        relink(cfg, elsewhere)
    elif change == "<no command>":
        cfg.write_text("\n".join(line for line in lines if not line.startswith("command")) + "\n", encoding="utf-8")
    elif change == "<no executable>":
        cfg.write_text("\n".join(line for line in lines if not line.startswith("executable")) + "\n",
                       encoding="utf-8")
    else:
        key = change.split("=")[0].strip()
        kept = [line for line in lines if line.split("=")[0].strip() != key]
        value = change.replace("<root>", str(linked_copy)).replace("<base>", BASE)
        cfg.write_text("\n".join(kept + [value]) + "\n", encoding="utf-8")
    refused(linked_copy, words)


@POSIX_ONLY
@pytest.mark.parametrize("key, value", [("home", f"{BASE}/bin"), ("executable", f"{BASE}/bin/python3.12")])
def test_a_relative_home_or_executable_is_refused_even_when_checked_from_the_copys_own_folder(
        linked_copy, monkeypatch, key, value):
    """v0.8.x P5-A: the comparison is lexical after ``abspath``, so before, a relative value matched whenever the check
    ran from the copy's own folder. ``venv`` writes both absolute, so both must be."""
    monkeypatch.chdir(linked_copy)
    base = proto.app_python(linked_copy)
    assert venv_layout.same_path(value, base if key == "executable" else base.parent)  # what let it through before
    cfg = linked_copy / "env" / ".venv" / "pyvenv.cfg"
    kept = [line for line in cfg.read_text(encoding="utf-8").splitlines() if line.split("=")[0].strip() != key]
    cfg.write_text("\n".join(kept + [f"{key} = {value}"]) + "\n", encoding="utf-8")
    refused(linked_copy, f"pyvenv.cfg {key}")


@POSIX_ONLY
@pytest.mark.parametrize("name", ["python3.12", "python3", "python"])
def test_a_venv_made_by_this_copys_python_under_any_of_its_names_records_its_own_python312(tmp_path, name):
    """The contract the ``executable`` rule relies on (v0.8.x P5-A): CPython 3.12's ``venv`` always writes
    ``executable`` -- ``os.path.realpath(sys.executable)``, in the same step as ``command`` -- so an environment this
    copy's Python makes names its own ``python3.12`` whichever of its names made it, and is accepted."""
    root = tmp_path / "app"
    base = own_base_python(root)
    make_venv(base.with_name(name), root / "env" / ".venv")
    cfg = venv_layout.read_pyvenv_cfg(root / "env" / ".venv")
    assert cfg["executable"] == os.path.realpath(base) == str(base) and cfg["home"] == str(base.parent)
    assert cfg["command"].startswith(f"{base.with_name(name)} -m venv ")
    assert proto.interpreter_problem(root) == ""


@POSIX_ONLY
@pytest.mark.parametrize("place", ["env/.venv", "env/.venv/bin", "env/.venv/pyvenv.cfg", BASE, f"{BASE}/bin",
                                   f"{BASE}/bin/python3.12"])
def test_a_chain_member_other_accounts_can_change_is_refused(linked_copy, place):
    path = linked_copy / place
    mode = stat.S_IMODE(os.lstat(path).st_mode)
    for extra in (stat.S_IWGRP, stat.S_IWOTH):
        path.chmod(mode | extra)
        try:
            refused(linked_copy, "other accounts")
        finally:
            path.chmod(mode)
    assert proto.interpreter_problem(linked_copy) == ""


@POSIX_ONLY
def test_the_folders_that_only_lead_to_the_base_python_need_to_be_this_accounts_not_closed(linked_copy, monkeypatch):
    """The trust boundary, pinned: the folders that only lead to the base Python are where the person put the copy,
    with the permissions they gave it (this Mac's checkout has some world-writable), so only their owner is checked.
    What holds the chain is closed to other accounts (above), and every member must be this account's (below).
    (v0.9.0 P03-B: those folders are ``env`` and ``env/python``; until then they were ``files`` and
    ``files/runtime-data``.)"""
    lead = linked_copy / "env" / "python"
    mode = stat.S_IMODE(os.lstat(lead).st_mode)
    lead.chmod(mode | stat.S_IWGRP | stat.S_IWOTH)
    try:
        assert proto.interpreter_problem(linked_copy) == ""
    finally:
        lead.chmod(mode)


@POSIX_ONLY
def test_a_chain_owned_by_another_account_is_refused(linked_copy, monkeypatch):
    monkeypatch.setattr(os, "geteuid", lambda: os.getuid() + 4242)
    refused(linked_copy, "owned by another account")


@POSIX_ONLY
def test_only_the_environments_own_console_python_may_be_a_link(linked_copy):
    """The acquirer's pip step asks the same rule with its own interpreter: anything but ``.venv/bin/python`` that is a
    link is refused, even when it reaches this copy's Python."""
    other = linked_copy / "env" / ".venv" / "bin" / "python3"
    assert proto.interpreter_problem(linked_copy, other) == \
        "only the app environment's own console Python may be reached through a link"


@POSIX_ONLY
def test_the_worker_started_from_the_venv_link_attests_its_own_home(app):
    python = proto.main_console_python(app)
    assert python.is_symlink()
    code = ("import sys; from pathlib import Path; from act.runtime.setup import protocol as p; "
            "root = Path(sys.argv[1]); print(repr(p.execution_home_problem(root))); "
            "print(repr(p.worker_home_problem(root)))")
    done = subprocess.run([str(python), "-E", "-s", "-c", code, str(app)], cwd=app / "src", capture_output=True,
                          text=True, timeout=60)
    assert done.returncode == 0 and done.stdout.split() == ["''", "''"], (done.stdout, done.stderr)


@POSIX_ONLY
def test_a_worker_started_by_hand_from_another_copys_python_refuses_itself(app, tmp_path):
    """Bypassing ``worker_launch`` does not get a worker past the rule: started directly from a venv whose link was
    turned to another copy's Python (which the running-interpreter check alone would accept), it refuses the request."""
    rogue = tmp_path / "rogue-app"
    clone_tree(app, rogue)
    shutil.rmtree(rogue / "env" / ".venv")
    make_venv(proto.app_python(rogue), rogue / "env" / ".venv")
    relink(rogue / "env" / ".venv" / "bin" / "python3.12", proto.app_python(app))
    python = proto.main_console_python(rogue)
    show = ("import sys; from pathlib import Path; from act.runtime.setup import protocol as p; "
            "print(repr(p.execution_home_problem(Path(sys.argv[1]))))")
    shown = subprocess.run([str(python), "-E", "-s", "-c", show, str(rogue)], cwd=rogue / "src",
                           capture_output=True, text=True, timeout=60)
    assert shown.stdout.strip() == "''", shown  # the old self-check alone would have let it run
    session = proto.new_token()
    request = proto.new_request(proto.ACTION_PLAN, [K], session=session)
    path = proto.write_request(rogue, request)
    argv = [str(python), "-E", "-s",
            str(rogue / "src" / "act" / "runtime" / "setup" / "worker.py"), "--request", str(path), "--result",
            str(path.with_name(proto.RESULT_NAME)), "--session", session]
    done = subprocess.run(argv, cwd=rogue / "src", capture_output=True, text=True, timeout=120)
    result = proto.decode_result(proto.read_message_file(path.with_name(proto.RESULT_NAME)),
                                 request_id=request.request_id)
    assert done.returncode == proto.EXIT_CODES[proto.REFUSED], (done.stdout, done.stderr)
    assert result["error"]["code"] == proto.WRONG_INTERPRETER and "not this copy's own" in result["error"]["message"]
    assert result["plan"] is None


def test_the_real_worker_refuses_a_consent_that_is_not_the_reviewed_plan_and_acquires_nothing(app):
    """Through the real client and worker: a consent whose byte budget or fingerprint differs from the plan that was
    shown is refused before anything is spent, downloaded or written outside the request folders."""
    from act.runtime.setup import client

    started_processes(app)
    before = tripped(app)
    shown = client.plan(app, [K])
    assert shown["state"] == proto.SUCCEEDED, shown
    plan = shown["plan"]
    consent = client.consent_for(plan)
    assert consent.download_bytes > 0 and client.needs_install(plan)
    smaller = dataclasses.replace(consent, download_bytes=consent.download_bytes - 1)
    forged = dataclasses.replace(consent, acquisition_fingerprint="0" * 64)
    for altered, codes in ((smaller, {proto.BAD_CONSENT}), (forged, {proto.BAD_CONSENT, proto.CONSENT_STALE})):
        result = client.install(app, plan, altered)
        assert result["state"] == proto.REFUSED and result["error"]["code"] in codes, result
        assert result["verified"] == []
    assert not (proto.exchange_root(app) / proto.CONSENTS_DIR).exists()  # checked, never spent
    assert tripped(app) == before  # no network
    assert sorted(p.name for p in (app / "files" / "runtime-data").iterdir()) == \
        ["optional-setup"]  # no model, no download area (v0.9.0 P03-B: the base Python is in env/python)


@POSIX_ONLY
def test_a_worker_from_the_venv_link_ends_with_its_owner_however_the_owner_ends(plain_app, tmp_path):
    """The app window owns the worker (class A: its own process group, tied to the owner's lifeline). SIGKILL the
    owner, which runs no code of its own, and the worker and the grandchild it started end too."""
    own, grand = tmp_path / "own.pid", tmp_path / "grand.pid"
    stand_in = ("import os, subprocess, sys, time\n"
                f"subprocess.Popen([sys.executable, '-c', {GRANDCHILD_CODE!r}, {str(grand)!r}])\n"
                f"open({str(own)!r}, 'w').write(str(os.getpid()))\n"
                "time.sleep(120)\n")
    owner_code = ("import sys, time\n"
                  "from pathlib import Path\n"
                  "from act.runtime.setup import protocol as proto\n"
                  "from act.runtime.process import subprocess_utils\n"
                  "assert subprocess_utils.enable_containment() is not None\n"
                  f"root = Path({str(plain_app)!r})\n"
                  "session = proto.new_token()\n"
                  "request = proto.new_request(proto.ACTION_PLAN, [proto.KOKORO], session=session)\n"
                  "spec = proto.worker_launch(root, proto.write_request(root, request), session)\n"
                  f"spec = proto.LaunchSpec((spec.argv[0], '-c', {stand_in!r}), spec.cwd, spec.env, spec.request_path,"
                  " spec.result_path)\n"
                  "run = proto.WorkerRun(root, spec, request)\n"
                  "run.start()\n"
                  "time.sleep(120)\n")
    owner = subprocess.Popen([str(proto.main_console_python(plain_app)), "-E", "-s", "-c", owner_code],
                             cwd=plain_app / "src", start_new_session=True, stdout=subprocess.DEVNULL,
                             stderr=subprocess.PIPE, text=True)
    try:
        worker_pid, grandchild_pid = wait_for_pid(own), wait_for_pid(grand)
        assert os.getpgid(worker_pid) == worker_pid != os.getpgid(owner.pid)  # the worker leads its own group
        assert os.getpgid(grandchild_pid) == worker_pid
    finally:
        owner.kill()
        owner.wait(10)
    deadline = time.monotonic() + 10
    while not (process_gone(worker_pid) and process_gone(grandchild_pid)) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert process_gone(worker_pid) and process_gone(grandchild_pid), owner.stderr.read()


@POSIX_ONLY
def test_a_base_python_that_is_not_a_program_never_runs_and_the_launch_fails_closed(app, tmp_path):
    """Bytes the rule cannot judge (an executable file of the right shape that is not a program) are stopped by the OS:
    the worker never runs as Python, the client never reports success, and the request's one result is a failure."""
    from act.runtime.setup import client

    corrupt = tmp_path / "corrupt-app"
    clone_tree(app, corrupt)
    shutil.rmtree(corrupt / "env" / ".venv")
    make_venv(proto.app_python(corrupt), corrupt / "env" / ".venv")
    base = proto.app_python(corrupt)
    base.unlink()  # a clone: the suite's own Python is never touched
    base.write_bytes(b"\xcf\xfa\xed\xfe" + b"\0" * 64)  # a Mach-O header and nothing after it
    base.chmod(0o755)
    assert proto.interpreter_problem(corrupt) == ""  # its shape is right; only running it can tell
    before = request_names(corrupt)
    seen = []
    try:
        result = client.plan(corrupt, [K], on_event=seen.append)
    except client.SetupUnavailable:
        (folder,) = new_requests(corrupt, before)
        result = proto.decode_result(proto.read_message_file(folder / proto.RESULT_NAME), request_id=folder.name)
    assert result["state"] == proto.FAILED and result["forced"] is True and seen == []


WINDOWS_LINK_WORDS = "the app environment's console Python is missing or reached through a link"


def windows_console_python(tmp_path, monkeypatch):
    """With ``sys.platform`` answering Windows, a real ``env/.venv/Scripts/python.exe`` and the POSIX link rule made
    fatal."""
    monkeypatch.setattr(sys, "platform", "win32")

    def never(*args, **kwargs):
        raise AssertionError("the POSIX link rule was consulted on Windows")

    monkeypatch.setattr(proto, "_venv_link_problem", never)
    root = tmp_path / "app"
    python = proto.main_console_python(root)
    assert python == root / "env" / ".venv" / "Scripts" / "python.exe"
    python.parent.mkdir(parents=True)
    python.write_bytes(b"MZ")
    return root, python


def test_windows_accepts_a_real_console_python_and_refuses_a_missing_one(tmp_path, monkeypatch):
    """Deterministic, no link needed, on any platform: the same words, the same error code, the POSIX rule never consulted."""
    root, python = windows_console_python(tmp_path, monkeypatch)
    assert proto.interpreter_problem(root) == ""
    python.unlink()
    assert proto.interpreter_problem(root) == WINDOWS_LINK_WORDS  # missing
    with pytest.raises(proto.ProtocolError) as caught:
        proto.worker_launch(root, root / "request.json", SESSION)
    assert caught.value.code == proto.WRONG_INTERPRETER and str(caught.value) == WINDOWS_LINK_WORDS


def test_windows_keeps_its_strict_no_link_rule_and_never_reads_a_chain(tmp_path, monkeypatch):
    """Real links, on any platform: a linked console Python and a linked environment folder are refused with the words
    they always had. Creating a real symbolic link needs a privilege some Windows accounts lack (WinError 1314, Developer
    Mode off); only that exact refusal skips, so any other failure is still a failure and no link is ever simulated."""
    root, python = windows_console_python(tmp_path, monkeypatch)
    real = python.with_name("real-python.exe")
    python.rename(real)
    try:
        python.symlink_to(real)
    except OSError as refused:
        if getattr(refused, "winerror", None) != 1314:  # ERROR_PRIVILEGE_NOT_HELD; anything else is a real problem
            raise
        pytest.skip("Windows refused to create a real symbolic link (WinError 1314: this account does not hold the "
                    "symbolic-link privilege, Developer Mode is off), so the link rejection cannot be exercised here")
    assert proto.interpreter_problem(root) == WINDOWS_LINK_WORDS
    with pytest.raises(proto.ProtocolError) as caught:
        proto.worker_launch(root, root / "request.json", SESSION)
    assert caught.value.code == proto.WRONG_INTERPRETER and str(caught.value) == WINDOWS_LINK_WORDS
    python.unlink()
    real.rename(python)
    assert proto.interpreter_problem(root) == ""  # the link was the only fault
    (root / "env" / ".venv").rename(root / "venv-real")
    (root / "env" / ".venv").symlink_to(root / "venv-real", target_is_directory=True)
    assert proto.interpreter_problem(root) == WINDOWS_LINK_WORDS  # a linked environment folder


def test_windows_worker_checks_itself_exactly_as_before(monkeypatch):
    import inspect

    monkeypatch.setattr(sys, "platform", "win32")

    def never(*args, **kwargs):
        raise AssertionError("the on-disk interpreter rule was added to Windows' self-check")

    monkeypatch.setattr(proto, "interpreter_problem", never)
    monkeypatch.setattr(proto, "execution_home_problem", lambda root: "")
    assert proto.worker_home_problem(REPO) == ""
    monkeypatch.setattr(proto, "execution_home_problem", lambda root: "not the app's environment")
    assert proto.worker_home_problem(REPO) == "not the app's environment"
    assert inspect.signature(worker.main).parameters["home_check"].default is proto.worker_home_problem
