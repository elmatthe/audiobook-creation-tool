"""optional_setup.py — what the five optional voice components need on this computer, and what acquiring them costs.

v0.7.0 P05A (plan Revision 2 §5.4; owner rulings Q14-Q20, Q32). One planner for the first-run wizard and the in-app
Install & Continue, GUI-independent and acquisition-free. It answers, before anything is downloaded: which of Kokoro,
Chatterbox Turbo, Qwen3 CustomVoice, Qwen3 Cloned Voices / Base and (v0.8.0) OmniVoice are ready, missing, damaged,
unsupported, busy,
blocked by a bad bundled reference/transcript, or unproved; what each selection would download, reuse, copy, occupy and
need as temporary headroom; what the always-installed base packages cost on top; and how each figure is known.

Two contexts, matching the approved execution home:

* :func:`estimate` -- **pre-venv** (the first-run wizard, a base interpreter, before the app's environment exists).
  Manifest-derived upper bounds only: it reads the tracked Qwen3 manifest and the pinned tables, stats no model,
  probes nothing and proves nothing, so every supported component is ``unverified`` and every figure is the most that
  selection could cost. Imports nothing beyond the standard library, ``shared.optional_setup_protocol``,
  ``shared.venv_layout``, ``tts.model_assets``, ``tts.qwen3_runtime`` and ``tts.voice_registry`` (a test proves this in
  a bare interpreter).
* :func:`plan` -- **main** (the setup worker or the app, in the verified ``.venv``). Reads the real state through the
  existing authorities: ``qwen3_runtime`` for the engine path, statuses, bundle and references, and
  ``qwen3_setup.plan_install`` for the exact per-file Qwen3 plan (reused, shared and downloaded bytes, the shared
  files counted once). Kokoro and Chatterbox files are checked against their pinned identities (``tts.model_assets``:
  repository, commit, size, SHA-256) in the in-tree Hugging Face cache without importing either library. Engine health
  that only a probe can prove is a fact the caller supplies; without it the component is ``unverified``, never assumed
  healthy.

Nothing here downloads, installs, loads a model, opens a socket or starts a process -- except the optional, bounded
``nvidia-smi`` query when a caller asks for hardware facts (``probe_hardware=True``). Acquisition is P05B.

P05B Stage 1: every unit names the exact *source* it would be acquired from (a Hugging Face repository at a commit, the
Qwen3 manifest, the hash-locked Qwen3 requirements) or ``None`` when no exact source is pinned yet -- the spaCy English
model, pending the owner's ruling -- and a plan carries the fingerprint of its acquisition terms, which a consent is
bound to (``shared.optional_setup_protocol.consent_covers``).

P05B Stage 2: the Kokoro, Chatterbox Turbo and spaCy sources are pinned (``tts.model_assets``), so their sizes are
exact identities (``manifest``), a present file of another size or content is ``damaged`` (repairable), and the plan
looks in the pinned commit's folder only -- a moved upstream ``main`` can never change what it reports. Chatterbox's
``s3gen.safetensors``, which Turbo never loads, is no longer counted or acquired.

v0.8.0 Phase 3: the fifth component, OmniVoice, is two units -- ``omnivoice-engine`` (the engine's own environment)
and ``omnivoice-model`` (the pinned snapshot, its audio tokenizer included). The engine's readiness is the installer's
own receipt (``tts.omnivoice_runtime.assess_install``), judged the way Qwen3's is, never probed by a plan. The GPU an
OmniVoice install needs is a caller fact (``Facts.gpu``), and the licence and hardware terms travel with the plan
(``disclosures``) so they are shown before anyone agrees.

v0.8.2 Phase 5B: the engine is installed by uv into ``.venv-engines/omnivoice`` from its locked project
(``scripts/tts/engines/omnivoice``; the unit's source is that lock), with no package cache, so an install downloads
every locked package (``omnivoice_runtime.wheels_total_bytes``: the lock's sizes, and the two it cannot state). An
environment there that uv built and that holds exactly the pinned set, but that no receipt vouches for, is planned as
an install that downloads nothing: the installer RECORD-checks it, proves it and adopts it. An engine v0.8.0-v0.8.1
installed at ``.venv/engines/omnivoice`` stays the one in use (and the unit stays ready) until a new one is installed;
one that is not ready is repaired by building the new one. An earlier sibling ``.venv-omnivoice`` is never adopted and
never counted as installed; both earlier places are moved aside (kept) only after the new engine is proved
(``omnivoice_runtime.LEGACY_MOVE_MESSAGE``). A copy of the app too deep for Windows to load the engine is unsupported
for this component alone (``omnivoice_runtime.install_depth_problem``).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Mapping, Optional

from shared import engine_policy
from shared import optional_setup_protocol as proto
from shared import venv_layout
from shared.optional_setup_protocol import (APPROXIMATE, BAD_BUNDLE, CHATTERBOX, DAMAGED, EXACT, KOKORO, MANIFEST,
                                            MISSING, NOT_KNOWN, OMNIVOICE, QWEN3_BASE, QWEN3_CUSTOMVOICE, READY,
                                            UNSUPPORTED, UNVERIFIED, ZERO, Figure)
from tts import model_assets as assets
from tts import omnivoice_runtime as ov
from tts import qwen3_runtime as rt
from tts import runtime_support
from tts import voice_registry

CONTEXT_PRE_VENV = proto.CONTEXT_PRE_VENV
CONTEXT_MAIN = proto.CONTEXT_MAIN
#: 1 = P05A; 2 = P05B Stage 1 (units name their source; the plan carries its acquisition fingerprint); 3 = P05B
#: Stage 2 (each local engine's component says whether its packages were proved to load: ``engine``).
PLAN_SCHEMA = 3

# --------------------------------------------------------------------------- #
# What the libraries would fetch on first use -- now pinned (``tts.model_assets``)
# --------------------------------------------------------------------------- #
#: kokoro 0.9.4 would download ``config.json``, the weights and one ``voices/<id>.pt`` per voice from
#: ``hexgrad/Kokoro-82M`` at whatever ``main`` names; chatterbox-tts 0.1.7 ``from_pretrained`` would snapshot
#: ``ResembleAI/chatterbox-turbo`` at ``main``; misaki would pip-install ``en_core_web_sm`` from outside any pinned set.
#: Since P05B Stage 2 every one of those is a pinned identity in ``tts.model_assets`` (repository, commit, size, SHA-256;
#: the spaCy wheel by URL, size and SHA-256), acquired only under consent, and the only thing inference loads.
KOKORO_REPO = assets.KOKORO_REPO
CHATTERBOX_REPO = assets.CHATTERBOX_REPO
SPACY_ENGLISH = assets.SPACY_ENGLISH
#: The English model's installed size, measured on HOME-PC (3.8.0): the disk figure (pip unpacks the wheel).
SPACY_ENGLISH_INSTALLED_BYTES = 15_248_495

#: The app's own ``.venv`` (no engine's packages; the engines' own environments excluded), measured on HOME-PC
#: 2026-11-28 after v0.8.2 Phase 5D moved Chatterbox Turbo's packages to ``.venv-engines/chatterbox`` (Kokoro's left in
#: 5C): a uv-built user-profile environment of 29 packages, copy mode, bytecode compiled, 3,495 files (2,240,177,133
#: bytes before 5D). The one installed figure for both platforms (a Mac's 28 packages measured about 172 MB). What uv
#: downloads to build it is read from the root lock instead (:func:`base_package_figures`, v0.8.2 Phase 8).
BASE_PACKAGES_INSTALLED_BYTES = 196_527_688


def base_package_figures(platform: Optional[str] = None) -> tuple:
    """``(download, installed)`` Figures of the app's own packages on *platform* (default: this one).

    The download is every artifact the root ``uv.lock`` installs there for the user profile (its ``dev`` group left
    out), summed from the sizes the lock states (``engine_env.lock_download_bytes``): what a first setup fetches, at
    most (a copy whose repair cache already holds some of them fetches less). A lock that cannot be read that way, a
    file with no stated size or a platform the lock reader does not know leaves it unknown, never guessed. The
    installed size is the measured :data:`BASE_PACKAGES_INSTALLED_BYTES`."""
    from shared import engine_env

    try:
        download = Figure(engine_env.lock_download_bytes(runtime_support.repo_root(), engine_env.BASE_KEY,
                                                         platform or sys.platform, {}), APPROXIMATE)
    except (engine_env.LockUnreadable, KeyError, OSError, ValueError):
        download = NOT_KNOWN
    return download, Figure(BASE_PACKAGES_INSTALLED_BYTES, APPROXIMATE)

#: ``setup_support.DISK_MARGIN_BYTES``: the free space the Qwen3 installer insists on beyond what it writes (a test pins
#: that they agree; repeated so the pre-venv estimate need not import the installer).
QWEN3_DISK_MARGIN_BYTES = 2 * 10**9

#: Kokoro (v0.8.2 Phase 5C) and Chatterbox (5D) run in environments of their own, on the app's managed CPython; their
#: pinned wheels need CPython 3.11 or 3.12 (64-bit).
LOCAL_ENGINE_PYTHON = ((3, 11), (3, 12))

#: v0.8.2 Phase 5C: the Kokoro engine's own environment (``.venv-engines/kokoro``, ``shared.kokoro_env``) as a unit.
KOKORO_ENGINE_UNIT = "kokoro-engine"
KOKORO_ENGINE_LABEL = "Kokoro voice engine"
#: v0.8.2 Phase 5D: the Chatterbox Turbo engine's own environment (``.venv-engines/chatterbox``,
#: ``shared.chatterbox_env``) as a unit; its model stays the ``chatterbox-model`` unit (dependency readiness and model
#: readiness are separate).
CHATTERBOX_ENGINE_UNIT = "chatterbox-engine"
CHATTERBOX_ENGINE_LABEL = "Chatterbox Turbo voice engine"

#: v0.8.0 Phase 3: the two OmniVoice units, and the free space kept in reserve beyond what installing them writes (the
#: same margin the Qwen3 installer keeps; counted once, and only when something is written).
OMNIVOICE_ENGINE_UNIT = "omnivoice-engine"
OMNIVOICE_MODEL_UNIT = "omnivoice-model"
OMNIVOICE_DISK_MARGIN_BYTES = 2 * 10**9


def hf_hub_root() -> Path:
    """The in-tree Hugging Face cache the app always points Kokoro and Chatterbox at (``bootstrap._configure_hf_cache``)."""
    return assets.hf_hub_root()


def kokoro_roster() -> tuple[str, ...]:
    """The Kokoro voices the app offers, by voice id, in registry order."""
    return tuple(v.voice_id for v in voice_registry.VOICES if v.backend == "kokoro")


# --------------------------------------------------------------------------- #
# Plan units: one thing that is acquired once, however many components need it
# --------------------------------------------------------------------------- #
@dataclass
class Unit:
    id: str
    label: str
    components: list[str]
    state: str  # READY | MISSING | DAMAGED | UNVERIFIED
    download: Figure = ZERO  # fetched from the network
    reused: Figure = ZERO  # already on this computer and kept
    local_copy: Figure = ZERO  # copied or linked from another local file instead of downloaded
    disk: Figure = ZERO  # newly occupied once installed (an upper bound where a link would cost nothing)
    temp: Figure = ZERO  # extra free space needed while installing, released afterwards
    note: str = ""
    source: Optional[str] = None  # the exact thing it would be acquired from; None = not pinned (cannot be acquired)

    def to_json(self) -> dict:
        return {"id": self.id, "label": self.label, "components": list(self.components), "state": self.state,
                "source": self.source, "download": self.download.to_json(), "reused": self.reused.to_json(),
                "local_copy": self.local_copy.to_json(), "disk": self.disk.to_json(), "temp": self.temp.to_json(),
                "note": self.note}


def hf_source(repo_id: str, revision: str) -> str:
    """A Hugging Face repository at one commit: the only form of upstream model source a consent can be bound to."""
    return f"hf:{repo_id}@{revision}"


def kokoro_source() -> str:
    return hf_source(assets.KOKORO_REPO, assets.KOKORO_REVISION)


def chatterbox_source() -> str:
    return hf_source(assets.CHATTERBOX_REPO, assets.CHATTERBOX_REVISION)


def qwen_engine_source() -> Optional[str]:
    """The engine's uv lock (v0.8.2 Phase 5A: what uv installs, every artifact by its SHA-256), by the hash of the lock
    itself (line endings normalised, ``shared.engine_env.lock_identity``)."""
    from shared import engine_env

    identity = engine_env.lock_identity(runtime_support.repo_root(), rt.ENGINE_KEY)
    if not identity:
        return None
    return f"uv-lock:scripts/tts/engines/qwen3/uv.lock@sha256:{identity['uv_lock_sha256']}"


def qwen_model_source(spec: "rt.ModelSpec") -> str:
    """A Qwen3 model: its repository at the manifest's commit, and the manifest entry that lists every file's hash."""
    return f"{hf_source(spec.repo, spec.revision)}#manifest-sha256:{spec.manifest_sha256()}"


def kokoro_engine_source() -> Optional[str]:
    """The Kokoro environment: the engine's uv lock (v0.8.2 Phase 5C: what uv installs, every artifact by its SHA-256,
    both platforms), by the hash of the lock itself (line endings normalised, ``shared.engine_env.lock_identity``)."""
    from shared import engine_env, kokoro_env

    identity = engine_env.lock_identity(runtime_support.repo_root(), kokoro_env.KEY)
    if not identity:
        return None
    return f"uv-lock:scripts/tts/engines/kokoro/uv.lock@sha256:{identity['uv_lock_sha256']}"


def chatterbox_engine_source() -> Optional[str]:
    """The Chatterbox Turbo environment: the engine's uv lock (v0.8.2 Phase 5D: what uv installs, every Windows
    artifact by its SHA-256), by the hash of the lock itself (line endings normalised,
    ``shared.engine_env.lock_identity``)."""
    from shared import chatterbox_env, engine_env

    identity = engine_env.lock_identity(runtime_support.repo_root(), chatterbox_env.KEY)
    if not identity:
        return None
    return f"uv-lock:scripts/tts/engines/chatterbox/uv.lock@sha256:{identity['uv_lock_sha256']}"


def omnivoice_engine_source() -> Optional[str]:
    """The OmniVoice environment: the engine's uv lock (v0.8.2 Phase 5B: what uv installs, every artifact by its
    SHA-256, both platforms), by the hash of the lock itself (line endings normalised,
    ``shared.engine_env.lock_identity``)."""
    identity = ov.lock_identity()
    if not identity:
        return None
    return f"uv-lock:scripts/tts/engines/omnivoice/uv.lock@sha256:{identity['uv_lock_sha256']}"


def omnivoice_model_source() -> str:
    """The OmniVoice model: its repository at the pinned commit, and the manifest entry that lists every file's hash
    (the model card and the tokenizer's licence among them, so a changed licence file is a different source)."""
    spec = ov.model_spec()
    return f"{hf_source(spec['repo'], spec['revision'])}#manifest-sha256:{ov.model_manifest_sha256()}"


@dataclass
class ComponentPlan:
    id: str
    selected: bool
    readiness: str
    reason: str
    units: list[str] = field(default_factory=list)
    #: Kept for the plan's data shape; always None since v0.8.2 Phase 5D. It said how Chatterbox's packages in the app's
    #: environment were ("proved"/"broken"/"unproved"); since then Kokoro's (5C) and Chatterbox's (5D) environments
    #: are their own, and their ``kokoro-engine`` / ``chatterbox-engine`` units say how they are.
    engine: Optional[str] = None

    @property
    def consent_scope(self) -> Optional[str]:
        return proto.acquisition_scope(self.readiness)


_UNIT_STATES = (READY, MISSING, DAMAGED, UNVERIFIED)


def _asset_unit(unit_id: str, label: str, component: str, files: assets.AssetSet, names: Iterable[str]) -> Unit:
    """A unit of pinned upstream files (``tts.model_assets``): ready (every file is exactly the approved bytes), missing,
    damaged (a file of another size or content -- the identity is pinned, so that is not "maybe newer"), or unverified
    (reached through a link, or unreadable: nothing here can vouch for it, so nothing is acquired over it)."""
    names = tuple(names)
    source = hf_source(files.repo, files.revision)
    states = assets.assess(files, names)
    unverified = [detail for state, detail in states.values() if state == UNVERIFIED]
    if unverified:
        return Unit(unit_id, label, [component], UNVERIFIED, note=unverified[0], source=source)
    damaged = [name for name in names if states[name][0] == DAMAGED]
    missing = [name for name in names if states[name][0] == MISSING]
    present = files.size(name for name in names if states[name][0] == READY)
    if not damaged and not missing:
        return Unit(unit_id, label, [component], READY, reused=Figure(present, EXACT), source=source)
    # A damaged file is replaced in place once its download is verified: its old copy stays until then (temporary
    # space), while a missing file's partial download simply becomes the file (new disk space).
    note = f"{len(damaged) + len(missing)} of {len(names)} files to download (approved sizes)"
    if damaged:
        note = f"{states[damaged[0]][1]}; " + note
    return Unit(unit_id, label, [component], DAMAGED if damaged else MISSING,
                download=Figure(files.size(damaged + missing), MANIFEST), reused=Figure(present, EXACT),
                disk=Figure(files.size(missing), MANIFEST), temp=Figure(files.size(damaged), MANIFEST),
                source=source, note=note)


# --------------------------------------------------------------------------- #
# Facts the caller supplies (what only a probe, a lock or a running process knows)
# --------------------------------------------------------------------------- #
def _kokoro_env_version(name: str) -> Optional[str]:
    """The installed version of *name* in the Kokoro engine's own environment (v0.8.2 Phase 5C), metadata only."""
    from shared import kokoro_env

    return kokoro_env.package_version(runtime_support.repo_root(), name)


@dataclass(frozen=True)
class Facts:
    """Caller-supplied facts. ``health`` maps a component to ``True`` (its engine was proved to load), ``False``
    (proved broken) or ``None``/absent (not proved: unverified). ``busy`` names components something else holds now."""

    health: Mapping[str, Optional[bool]] = field(default_factory=dict)
    busy: frozenset = frozenset()
    python: tuple = tuple(sys.version_info[:2])
    is_64bit: bool = sys.maxsize > 2**32
    probe_hardware: bool = False
    #: The installed version of a distribution where Kokoro's spaCy lives, or ``None`` (metadata only, never imported):
    #: the Kokoro engine's own environment since v0.8.2 Phase 5C (it was the app's before).
    package_version: Callable[[str], Optional[str]] = field(default=lambda name: _kokoro_env_version(name))
    #: v0.8.0: whether an NVIDIA GPU was found (``True``), proved absent (``False``) or not asked (``None``). OmniVoice
    #: needs one; without the answer it is unverified, never installable.
    gpu: Optional[bool] = None


def _local_engine_unsupported(facts: Facts) -> str:
    if not facts.is_64bit:
        return "it needs 64-bit Python"
    if tuple(facts.python[:2]) not in LOCAL_ENGINE_PYTHON:
        return (f"its packages need Python 3.11 or 3.12, and this app's environment uses "
                f"{facts.python[0]}.{facts.python[1]}")
    return ""


def _reference_problem() -> str:
    """The first problem with the six bundled reference recordings, or ``""`` (hashes six small files)."""
    for voice in rt.QWEN3_VOICES:
        if voice.kind == rt.KIND_CLONE:
            ok, reason = rt.reference_status(voice)
            if not ok:
                return reason
    return ""


# --------------------------------------------------------------------------- #
# The main-context units, from the real state
# --------------------------------------------------------------------------- #
def _kokoro_engine_unit(facts: Facts) -> Unit:
    """The Kokoro engine's own environment as a unit (v0.8.2 Phase 5C), judged by ``shared.kokoro_env.assess`` (its
    receipt, written only after the RECORD check and the proof) and, when one was asked for, a fresh proof (*facts*:
    ``health``; a proved failure is damage, which a reinstall from the kept files repairs). Its download is the most a
    copy whose package cache holds the app's packages fetches: everything else is reused from that cache."""
    from shared import kokoro_env

    return _engine_env_unit(facts, kokoro_env, KOKORO_ENGINE_UNIT, KOKORO_ENGINE_LABEL, KOKORO, "Kokoro",
                            kokoro_engine_source())


def _engine_env_unit(facts: Facts, env, unit_id: str, label: str, component: str, name: str,
                     source: Optional[str]) -> Unit:
    """An engine environment built from the app's shared package cache (``env``: ``shared.kokoro_env`` since v0.8.2
    Phase 5C, ``shared.chatterbox_env`` since 5D) as a unit: ready by its receipt unless a fresh proof (*facts*) says
    its packages do not load; otherwise missing or damaged, with the most a copy whose cache holds the app's packages
    would download."""
    root = runtime_support.repo_root()
    state = env.assess(root)
    environment = Figure(env.environment_bytes(), APPROXIMATE)
    if state.state == env.READY and facts.health.get(component) is not False:
        return Unit(unit_id, label, [component], READY, reused=environment, source=source)
    note = venv_layout.shown(f"the locked {name} packages, installed by uv into .venv-engines\\{env.KEY} from the app's "
                             "package cache, each checked against the app's lock; only what the cache does not hold yet "
                             "is downloaded")
    if state.state == env.READY:
        reason = f"the {label}'s packages were proved not to load; installing them again from the kept files repairs it"
    else:
        reason = state.reason
    return Unit(unit_id, label, [component], MISSING if state.state == env.ABSENT else DAMAGED,
                download=Figure(env.download_bytes(root), APPROXIMATE), disk=environment,
                temp=Figure(env.install_temp_bytes(), APPROXIMATE), source=source,
                note=note if state.state == env.ABSENT else f"{reason}; {note}")


def _spacy_unit(facts: Facts, engine: Unit) -> Unit:
    """spaCy's English model, in the Kokoro engine's environment (v0.8.2 Phase 5C). Until that environment is ready it
    is installed with it: from the verified wheel kept on this computer (nothing downloaded), or downloaded."""
    kept = assets.kept_spacy_wheel() is not None
    if engine.state != READY:
        state, detail = MISSING, "installed into the Kokoro voice engine's environment once it is ready"
    else:
        state, detail = assets.spacy_english_state(facts.package_version)
    if state == MISSING:
        download = ZERO if kept else Figure(assets.SPACY_WHEEL_SIZE, MANIFEST)
        return Unit("spacy-english", "spaCy English model", [KOKORO], MISSING, download=download,
                    disk=Figure(SPACY_ENGLISH_INSTALLED_BYTES, APPROXIMATE),
                    temp=Figure((0 if kept else assets.SPACY_WHEEL_SIZE) + SPACY_ENGLISH_INSTALLED_BYTES, APPROXIMATE),
                    source=assets.spacy_source(),
                    note=("the approved wheel kept on this computer, installed with no index or dependencies (hash "
                          "checked)" if kept else
                          "the approved wheel, installed with no index or dependencies (hash checked)"))
    return Unit("spacy-english", "spaCy English model", [KOKORO], state, note=detail, source=assets.spacy_source())


def _kokoro_units(facts: Facts) -> list[Unit]:
    files = assets.kokoro_set()
    engine = _kokoro_engine_unit(facts)
    units = [engine, _asset_unit("kokoro-model", "Kokoro model", KOKORO, files, assets.KOKORO_MODEL_NAMES)]
    for voice in kokoro_roster():
        unit_id, name = f"kokoro-voice:{voice}", assets.kokoro_voice_name(voice)
        if name not in files.files:  # a roster voice with no approved identity: never acquired, never vouched for
            present = (assets.snapshot_dir(files) / name).is_file()
            units.append(Unit(unit_id, f"Kokoro voice {voice}", [KOKORO], UNVERIFIED if present else MISSING,
                              download=ZERO if present else NOT_KNOWN, disk=ZERO if present else NOT_KNOWN,
                              note="no approved identity for this voice", source=None))
            continue
        units.append(_asset_unit(unit_id, f"Kokoro voice {voice}", KOKORO, files, (name,)))
    units.append(_spacy_unit(facts, engine))
    return units


def _chatterbox_units(facts: Facts) -> list[Unit]:
    """v0.8.2 Phase 5D: the engine's own environment, then its model (two readiness questions, two units)."""
    from shared import chatterbox_env

    engine = _engine_env_unit(facts, chatterbox_env, CHATTERBOX_ENGINE_UNIT, CHATTERBOX_ENGINE_LABEL, CHATTERBOX,
                              "Chatterbox Turbo", chatterbox_engine_source())
    return [engine, _asset_unit("chatterbox-model", "Chatterbox Turbo model", CHATTERBOX, assets.chatterbox_set(),
                                assets.CHATTERBOX_FILES)]


def _qwen_engine_unit() -> tuple[Unit, str]:
    """The shared engine as a unit, with the reason when it is not ready. Judged by ``qwen3_runtime`` alone."""
    unit_id, label = "qwen3-engine", "Qwen3 voice engine (shared)"
    folder = rt.venv_dir()
    source = qwen_engine_source()
    ok, reason = rt.environment_status()
    if ok:
        return Unit(unit_id, label, [], READY, source=source), ""
    # v0.8.2 Phase 5A: uv installs the engine from its locked project with no package cache, so an install downloads
    # every locked artifact: the reviewed manifest's exact wheel sizes (``tts.qwen3_wheels``; the PyTorch index gives
    # uv.lock no sizes) are the download, every time.
    from tts import qwen3_wheels
    try:
        fetch = qwen3_wheels.total_bytes()
    except Exception as exc:  # noqa: BLE001 - a manifest this build cannot vouch for: nothing can be installed from it
        return Unit(unit_id, label, [], UNVERIFIED, note=f"the Qwen3 package manifest could not be verified ({exc})",
                    source=source), reason
    install = dict(download=Figure(fetch, MANIFEST),
                   disk=Figure(rt.environment_installed_bytes(), APPROXIMATE),
                   temp=Figure(fetch, MANIFEST),
                   note=venv_layout.shown("the engine's locked packages, each checked by uv against the app's lock "
                                          "(SHA-256), installed in .venv-engines\\qwen3; no package files are kept "
                                          "afterwards"), source=source)
    problem = rt.environment_location_problem(folder)
    if problem:  # a link or an outside location: no install can fix that, and nothing here can vouch for it
        return Unit(unit_id, label, [], UNVERIFIED, note=problem, source=source), reason
    if not os.path.lexists(folder):
        return Unit(unit_id, label, [], MISSING, **install), reason
    if rt.is_nested(folder) and rt.environment_record(folder).get("stage") not in (rt.STAGE_CREATING,
                                                                                    rt.STAGE_REMOVING):
        assessment = rt.nested_assessment(folder)  # an earlier version's engine, judged by its own identity
        if assessment.state == venv_layout.UNVERIFIED:
            return Unit(unit_id, label, [], UNVERIFIED, note=assessment.reason, source=source), reason
    return Unit(unit_id, label, [], DAMAGED, **install), reason


def _qwen_model_units(selected: tuple[str, ...]) -> list[Unit]:
    """One unit per selected Qwen3 model, from the installer's own plan (``qwen3_setup.plan_install``)."""
    from tts import qwen3_setup

    keys = tuple(proto.QWEN3_MODEL_KEYS[c] for c in selected)
    install_plan = qwen3_setup.plan_install(keys)
    units = []
    for component, model in zip(selected, install_plan.models):
        unit_id, label = f"qwen3-model:{model.key}", f"Qwen3 {model.label} model"
        source = qwen_model_source(rt.model_spec(model.key))
        ok, reason = rt.model_status(model.key)
        if ok:
            units.append(Unit(unit_id, label, [component], READY, reused=Figure(model.total_bytes, MANIFEST),
                              source=source))
            continue
        if rt.marker_path(model.key).is_file():
            units.append(Unit(unit_id, label, [component], DAMAGED, download=NOT_KNOWN, disk=NOT_KNOWN, source=source,
                              note=reason + " A full check decides what is fetched again (at most the whole model)."))
            continue
        have = sum(f.size for f in model.files if f.action == "have")
        units.append(Unit(unit_id, label, [component], MISSING, download=Figure(model.download_bytes, MANIFEST),
                          reused=Figure(have, MANIFEST), local_copy=Figure(model.shared_bytes, MANIFEST),
                          disk=Figure(model.download_bytes + model.shared_bytes, MANIFEST), source=source,
                          note="shared files are linked from the other model where possible, otherwise copied"))
    return units


# --------------------------------------------------------------------------- #
# OmniVoice (v0.8.0 Phase 3): the engine by its receipt, the model by its record or its hashes
# --------------------------------------------------------------------------- #
OMNIVOICE_ENGINE_LABEL = "OmniVoice voice engine (its own Python packages)"
OMNIVOICE_MODEL_LABEL = "OmniVoice model and audio tokenizer"
ADOPT_NOTE = venv_layout.shown("An OmniVoice environment holding exactly the locked packages is already in .venv-engines\\omnivoice, but "
              "this version of the app has not checked it. Installing checks it -- every installed file against its "
              "record, its packages, its isolation, the GPU and a model load -- and adopts it: nothing is downloaded, "
              "replaced or removed.")
REBUILD_NOTE = venv_layout.shown("Repairing builds a fresh environment in .venv-engines\\omnivoice from the locked packages, downloading "
                "them again (no package files are kept). An environment this app did not make is not deleted: it is moved "
                "to files\\runtime-data\\omnivoice\\set-aside for you to remove once the new one works.")
UNFINISHED_NOTE = ("This app's own earlier install of it did not finish; repairing completes it (or removes it and builds "
                   "it again) from the locked packages, downloading what is missing.")
#: An engine v0.8.0-v0.8.1 installed inside ``.venv`` that is not ready: repaired by building the new one beside it.
NESTED_REPAIR_NOTE = venv_layout.shown(" Repairing builds the engine in .venv-engines\\omnivoice, where this version keeps it; the earlier "
                      "folder is moved to files\\runtime-data\\omnivoice\\set-aside -- kept, never deleted -- once the "
                      "new one works.")
#: This version's own engine is not installed yet while an earlier one in ``.venv`` is still the one in use.
NESTED_IN_USE_NOTE = venv_layout.shown(" Until then the voices keep using the earlier engine in .venv\\engines\\omnivoice, which is moved "
                      "to files\\runtime-data\\omnivoice\\set-aside -- kept, never deleted -- once the new one works.")
#: Nothing installed by this version, an earlier environment beside the app's (``.venv-omnivoice``): built again where
#: it now belongs, the old folder moved aside -- kept -- only once the new engine is proved.
MOVE_NOTE = venv_layout.shown("OmniVoice was installed in a folder this version no longer uses (.venv-omnivoice). Installing builds its "
             "environment again in .venv-engines\\omnivoice from the locked packages, each checked by its SHA-256, and "
             "proves it there. Only then is the old folder moved to files\\runtime-data\\omnivoice\\set-aside -- "
             "kept, never deleted; if anything fails, it stays exactly where it is.")
LEGACY_KEPT_NOTE = venv_layout.shown(" The earlier environment in .venv-omnivoice is not used; it is moved to files\\runtime-data\\"
                    "omnivoice\\set-aside (kept, never deleted) only once the new one is proved.")


def _omnivoice_engine_unit() -> Unit:
    """The environment as a unit, judged by ``omnivoice_runtime.assess_install`` (the receipts), never by a probe.

    Every install and repair builds or proves ``.venv-engines/omnivoice``. An earlier sibling is never adopted: it
    changes the note, never the state."""
    source = omnivoice_engine_source()
    assessment = ov.assess_install()
    environment = Figure(ov.engine_installed_bytes(), APPROXIMATE)
    if assessment.state == ov.ENGINE_READY:
        return Unit(OMNIVOICE_ENGINE_UNIT, OMNIVOICE_ENGINE_LABEL, [OMNIVOICE], READY, reused=environment,
                    note=ov.legacy_leftover_note(), source=source)
    if assessment.state == ov.ENGINE_UNVERIFIED:
        return Unit(OMNIVOICE_ENGINE_UNIT, OMNIVOICE_ENGINE_LABEL, [OMNIVOICE], UNVERIFIED, note=assessment.reason,
                    source=source)
    legacy = ov.assess_legacy().retirable
    nested = ov.judges_nested()  # nothing of this version's own yet: the earlier engine in .venv is what is judged
    # this version's own engine is there but not installed to the end, while the earlier one is still the one in use
    in_use = "" if nested or ov.is_canonical() else NESTED_IN_USE_NOTE
    if assessment.state == ov.ENGINE_UNCHECKED:  # adopted after a proof: an install that downloads nothing
        return Unit(OMNIVOICE_ENGINE_UNIT, OMNIVOICE_ENGINE_LABEL, [OMNIVOICE], MISSING, reused=environment,
                    note=ADOPT_NOTE + in_use + (LEGACY_KEPT_NOTE if legacy else ""), source=source)
    fetch = ov.wheels_total_bytes()  # uv downloads every locked package: no package cache is kept (approved A4/D-8)
    fresh = venv_layout.shown(f"{len(ov.pinned_packages())} locked packages, downloaded and installed by uv into "
                              ".venv-engines\\omnivoice, each checked against the app's lock; no package files are kept "
                              "afterwards")
    if assessment.state == ov.ENGINE_ABSENT:
        note = MOVE_NOTE if legacy else fresh
    elif assessment.state == ov.ENGINE_INCOMPLETE:
        note = (assessment.reason + NESTED_REPAIR_NOTE if nested else UNFINISHED_NOTE + in_use
                + (LEGACY_KEPT_NOTE if legacy else ""))
    elif nested:
        note = assessment.reason + NESTED_REPAIR_NOTE
    else:  # the reason already names an earlier sibling that is not used (omnivoice_runtime.LEGACY_NOT_USED_NOTE)
        note = f"{assessment.reason} {REBUILD_NOTE}{in_use}"
    return Unit(OMNIVOICE_ENGINE_UNIT, OMNIVOICE_ENGINE_LABEL, [OMNIVOICE],
                MISSING if assessment.state == ov.ENGINE_ABSENT else DAMAGED,
                download=Figure(fetch, MANIFEST), disk=environment,
                temp=Figure(ov.install_temp_bytes(), APPROXIMATE), note=note, source=source)


def _omnivoice_model_unit() -> Unit:
    """The pinned snapshot as a unit: ready only when the verification record vouches for every file; otherwise the
    present files are hashed, so a complete but unrecorded snapshot downloads nothing and is only recorded."""
    source = omnivoice_model_source()
    files = ov.model_spec()["files"]
    states = ov.model_file_states()
    unverified = [detail for state, detail in states.values() if state == ov.FILE_UNVERIFIED]
    if unverified:
        return Unit(OMNIVOICE_MODEL_UNIT, OMNIVOICE_MODEL_LABEL, [OMNIVOICE], UNVERIFIED, note=unverified[0],
                    source=source)

    def size(names) -> int:
        return sum(files[name]["size"] for name in names)

    ready = [name for name, (state, _) in states.items() if state == ov.FILE_READY]
    damaged = [name for name, (state, _) in states.items() if state == ov.FILE_DAMAGED]
    missing = [name for name, (state, _) in states.items() if state == ov.FILE_MISSING]
    if not damaged and not missing:
        if ov.model_recorded():
            return Unit(OMNIVOICE_MODEL_UNIT, OMNIVOICE_MODEL_LABEL, [OMNIVOICE], READY,
                        reused=Figure(size(ready), EXACT), source=source)
        return Unit(OMNIVOICE_MODEL_UNIT, OMNIVOICE_MODEL_LABEL, [OMNIVOICE], MISSING, download=Figure(0, EXACT),
                    reused=Figure(size(ready), EXACT), source=source,
                    note="every file is already here and matches its SHA-256; installing records that check "
                         "(nothing is downloaded)")
    note = f"{len(damaged) + len(missing)} of {len(files)} files to download (approved sizes)"
    if damaged:
        note = f"{states[damaged[0]][1]}; " + note
    return Unit(OMNIVOICE_MODEL_UNIT, OMNIVOICE_MODEL_LABEL, [OMNIVOICE], DAMAGED if damaged else MISSING,
                download=Figure(size(damaged + missing), MANIFEST), reused=Figure(size(ready), EXACT),
                disk=Figure(size(missing), MANIFEST), temp=Figure(size(damaged), MANIFEST), source=source, note=note)


def _omnivoice_reference_problem() -> str:
    """The first problem with the six OmniVoice recordings or their reference list, or ``""`` (hashes six small files).
    A problem here makes the component a bad bundle: nothing is downloaded or repaired for it, since installing cannot
    restore a recording."""
    for voice in ov.OMNIVOICE_VOICES:
        ok, reason = ov.reference_status(voice)
        if not ok:
            return reason
    return ""


def _omnivoice_plan(facts: Facts) -> tuple[tuple[str, str], list[Unit]]:
    """``((readiness, reason), units)`` for the OmniVoice component, from the real state and the caller's facts."""
    if not ov.platform_supported():
        return (UNSUPPORTED, ov.platform_reason()), []
    if not facts.is_64bit:
        return (UNSUPPORTED, "OmniVoice needs 64-bit Windows and Python"), []
    if facts.gpu is False:
        return (UNSUPPORTED, ov.no_gpu_message()), []
    if ov.assess_install().state != ov.ENGINE_READY:
        too_deep = ov.install_depth_problem()  # only an engine not yet proved here: one that works is never refused
        if too_deep:
            return (UNSUPPORTED, too_deep), []
    units = [_omnivoice_engine_unit(), _omnivoice_model_unit()]
    parts = [u.state for u in units]
    gpu_reason = ""
    if facts.gpu is None:
        parts.append(UNVERIFIED)
        needs = "Apple Silicon" if ov._system() == "darwin" else "an NVIDIA GPU"
        gpu_reason = (f"this computer's graphics card has not been checked yet (OmniVoice needs {needs}); it is "
                      "checked before anything is downloaded")
    references = _omnivoice_reference_problem()
    if references:
        parts.append(BAD_BUNDLE)
    if OMNIVOICE in facts.busy:
        parts.append(proto.BUSY)
    readiness = proto.combine_readiness(parts)
    if readiness == BAD_BUNDLE:
        reason = references
    elif readiness == proto.BUSY:
        reason = ("another task is installing OmniVoice or using it for a conversion right now; try again when it has "
                  "finished")
    else:
        reason = next((u.note for u in units if u.state == readiness and u.note), "") or gpu_reason
    return (readiness, reason), units


# --------------------------------------------------------------------------- #
# The pre-venv units, from manifests and measurements only
# --------------------------------------------------------------------------- #
def _estimated_units(selected: tuple[str, ...]) -> list[Unit]:
    units: list[Unit] = []
    if KOKORO in selected:
        from shared import kokoro_env

        kokoro = assets.kokoro_set()
        model = kokoro.size(assets.KOKORO_MODEL_NAMES)
        environment = Figure(kokoro_env.environment_bytes(), APPROXIMATE)
        units.append(Unit(KOKORO_ENGINE_UNIT, KOKORO_ENGINE_LABEL, [KOKORO], MISSING,
                          download=Figure(kokoro_env.download_bytes(runtime_support.repo_root()), APPROXIMATE), disk=environment,
                          temp=Figure(kokoro_env.install_temp_bytes(), APPROXIMATE), source=kokoro_engine_source()))
        units.append(Unit("kokoro-model", "Kokoro model", [KOKORO], MISSING, download=Figure(model, MANIFEST),
                          disk=Figure(model, MANIFEST), source=kokoro_source()))
        for voice in kokoro_roster():
            name = assets.kokoro_voice_name(voice)
            pinned = name in kokoro.files
            figure = Figure(kokoro.files[name][0], MANIFEST) if pinned else NOT_KNOWN
            units.append(Unit(f"kokoro-voice:{voice}", f"Kokoro voice {voice}", [KOKORO], MISSING, download=figure,
                              disk=figure, source=kokoro_source() if pinned else None))
        units.append(Unit("spacy-english", "spaCy English model", [KOKORO], MISSING,
                          download=Figure(assets.SPACY_WHEEL_SIZE, MANIFEST),
                          disk=Figure(SPACY_ENGLISH_INSTALLED_BYTES, APPROXIMATE),
                          temp=Figure(assets.SPACY_WHEEL_SIZE + SPACY_ENGLISH_INSTALLED_BYTES, APPROXIMATE),
                          source=assets.spacy_source()))
    if CHATTERBOX in selected:
        from shared import chatterbox_env

        units.append(Unit(CHATTERBOX_ENGINE_UNIT, CHATTERBOX_ENGINE_LABEL, [CHATTERBOX], MISSING,
                          download=Figure(chatterbox_env.download_bytes(runtime_support.repo_root()), APPROXIMATE),
                          disk=Figure(chatterbox_env.environment_bytes(), APPROXIMATE),
                          temp=Figure(chatterbox_env.install_temp_bytes(), APPROXIMATE),
                          source=chatterbox_engine_source()))
        total = assets.chatterbox_set().size(assets.CHATTERBOX_FILES)
        units.append(Unit("chatterbox-model", "Chatterbox Turbo model", [CHATTERBOX], MISSING,
                          download=Figure(total, MANIFEST), disk=Figure(total, MANIFEST), source=chatterbox_source()))
    qwen = [c for c in (QWEN3_CUSTOMVOICE, QWEN3_BASE) if c in selected]
    if qwen and rt.platform_supported():
        download = rt.environment_download_bytes()
        units.append(Unit("qwen3-engine", "Qwen3 voice engine (shared)", qwen, MISSING,
                          download=Figure(download, APPROXIMATE), disk=Figure(rt.environment_installed_bytes(),
                                                                                 APPROXIMATE),
                          temp=Figure(download, APPROXIMATE), source=qwen_engine_source()))
        shared = rt.shared_file_bytes()
        for index, component in enumerate(qwen):
            spec = rt.model_spec(proto.QWEN3_MODEL_KEYS[component])
            copy = shared if index else 0  # the second model takes the shared files from the first, locally
            units.append(Unit(f"qwen3-model:{spec.key}", f"Qwen3 {spec.label} model", [component], MISSING,
                              download=Figure(spec.total_bytes - copy, MANIFEST), local_copy=Figure(copy, MANIFEST),
                              disk=Figure(spec.total_bytes, MANIFEST), source=qwen_model_source(spec)))
    if OMNIVOICE in selected and ov.platform_supported():
        wheels, model = ov.wheels_total_bytes(), ov.model_total_bytes()
        units.append(Unit(OMNIVOICE_ENGINE_UNIT, OMNIVOICE_ENGINE_LABEL, [OMNIVOICE], MISSING,
                          download=Figure(wheels, MANIFEST), disk=Figure(ov.engine_installed_bytes(), APPROXIMATE),
                          temp=Figure(ov.install_temp_bytes(), APPROXIMATE), source=omnivoice_engine_source()))
        units.append(Unit(OMNIVOICE_MODEL_UNIT, OMNIVOICE_MODEL_LABEL, [OMNIVOICE], MISSING,
                          download=Figure(model, MANIFEST), disk=Figure(model, MANIFEST),
                          source=omnivoice_model_source()))
    return units


# --------------------------------------------------------------------------- #
# Putting a plan together
# --------------------------------------------------------------------------- #
@dataclass
class Plan:
    context: str
    selected: tuple[str, ...]
    components: list[ComponentPlan]
    units: list[Unit]
    hardware: dict
    upper_bound: bool
    notes: list[str]

    def unit(self, unit_id: str) -> Unit:
        return next(u for u in self.units if u.id == unit_id)

    @property
    def acquire_units(self) -> list[str]:
        """Units fetched under the consent the selected components need now (each once)."""
        if self.upper_bound:
            return [u.id for u in self.units if u.state in (MISSING, DAMAGED)]
        chosen = {c.id for c in self.components if c.selected and c.consent_scope is not None}
        return [u.id for u in self.units if u.state in (MISSING, DAMAGED) and chosen & set(u.components)]

    @property
    def pending_units(self) -> list[str]:
        """Units an unverified component would need once it is proved: disclosed, not acquired."""
        acquire = set(self.acquire_units)
        waiting = {c.id for c in self.components if c.selected and c.readiness == UNVERIFIED}
        return [u.id for u in self.units
                if u.id not in acquire and u.state in (MISSING, DAMAGED) and waiting & set(u.components)]

    def total(self, name: str, unit_ids: Iterable[str]) -> Figure:
        wanted = set(unit_ids)
        figures = [getattr(u, name) for u in self.units if u.id in wanted]
        if name == "temp" and any(u.id.startswith("qwen3-") for u in self.units if u.id in wanted):
            figures.append(Figure(QWEN3_DISK_MARGIN_BYTES, EXACT))  # the installer's own margin, once
        if name == "temp" and any(u.id.startswith("omnivoice-") and _writes(u) for u in self.units if u.id in wanted):
            figures.append(Figure(OMNIVOICE_DISK_MARGIN_BYTES, EXACT))  # once, and only when something is written
        return proto.add_figures(figures)


def _writes(unit: Unit) -> bool:
    """Whether acquiring *unit* writes anything large (an adoption or a record-only model writes a small file)."""
    return any(figure.bytes is None or figure.bytes > 0 for figure in (unit.download, unit.disk, unit.temp))


def _not_offered(component: str) -> tuple[str, str]:
    """macOS P4C: the readiness of a component whose engine this platform does not offer (``shared.engine_policy``).
    Unsupported, so nothing about it is checked, planned, consented, acquired or repaired."""
    return UNSUPPORTED, engine_policy.not_offered_message(engine_policy.COMPONENT_ENGINES[component])


def _mac_roster() -> bool:
    """Whether this platform offers the Mac's engines only (macOS P4C); the plan's wording then names no other."""
    return engine_policy.offered_engines() == engine_policy.MACOS_ENGINES


def _base_packages() -> dict:
    if _mac_roster():
        note = ("The app's Python packages are installed whatever is chosen here. The sizes above for each choice are "
                "its voice engine and models on top of these packages: the Kokoro and OmniVoice engines have their "
                "own environments, installed only when chosen.")
    else:
        note = ("The app's Python packages are installed whatever is chosen here. The sizes above for each choice are "
                "its voice engine and models on top of these packages: the Kokoro, Chatterbox Turbo, Qwen3 and "
                "OmniVoice engines have their own environments, installed only when chosen.")
    download, installed = base_package_figures()
    return {
        "download": download.to_json(),
        "installed": installed.to_json(),
        "note": note,
    }


def _hardware(facts: Facts, context: str) -> dict:
    gpu: dict = {"probed": False, "name": None, "memory_mb": None}
    if not engine_policy.is_offered(engine_policy.QWEN3):
        qwen = engine_policy.not_offered_message(engine_policy.QWEN3)
    elif not rt.platform_supported():
        qwen = rt.platform_reason()
    elif context == CONTEXT_MAIN and facts.probe_hardware:
        found = runtime_support.detect_gpu()
        gpu = {"probed": True, "name": None if found is None else found.name,
               "memory_mb": None if found is None else found.memory_mb}
        qwen = rt.hardware_summary()
    else:
        qwen = ("Qwen3 runs on an NVIDIA GPU when one is found and otherwise on the CPU, much more slowly; this "
                "computer's GPU has not been checked yet.")
    return {
        "platform": sys.platform,
        "is_64bit": facts.is_64bit,
        "python": None if context == CONTEXT_PRE_VENV else ".".join(str(p) for p in facts.python[:2]),
        "gpu": gpu,
        "qwen3": qwen,
        "limits": MAC_LIMITS if _mac_roster() else [
            "Windows 10/11 x64 are qualification targets; other Windows builds and security policies are unproved.",
            "Qwen3 is Windows-only and needs the app's CPython 3.12 (its packages are locked for Windows x64).",
            "Kokoro and Chatterbox need the app's CPython 3.12, 64-bit (Kokoro in its own environment).",
            "No speed is promised: Kokoro, Chatterbox and Qwen3 also run on the CPU, more slowly.",
            OMNIVOICE_MAC_LIMIT if ov._system() == "darwin" else
            "OmniVoice is Windows-only and needs an NVIDIA GPU; it does not run on the CPU alone.",
        ],
        "omnivoice": _omnivoice_hardware(facts, context),
    }


#: macOS P4B: what the plan says about OmniVoice's hardware on a Mac (Windows' line is unchanged).
OMNIVOICE_MAC_LIMIT = ("OmniVoice on a Mac needs Apple Silicon: it runs on the Mac's GPU, or on its processor if chosen in "
                       "config.toml; no speed is promised.")
#: macOS P4C: a Mac's limits name only the engines it offers (Windows' list is unchanged).
MAC_LIMITS = [
    "Kokoro needs the app's CPython 3.12, 64-bit (in its own environment).",
    "No speed is promised for Kokoro.",
    OMNIVOICE_MAC_LIMIT,
]


def _omnivoice_hardware(facts: Facts, context: str) -> str:
    if not ov.platform_supported():
        return ov.platform_reason()
    if ov._system() == "darwin":
        found = {True: "This Mac has Apple Silicon.",
                 False: "This Mac does not report Apple Silicon, so OmniVoice cannot be installed here."}
    else:
        found = {True: "An NVIDIA GPU was found on this computer.",
                 False: "No NVIDIA GPU was found on this computer, so OmniVoice cannot be installed here."}
    checked = found.get(facts.gpu) if context == CONTEXT_MAIN else None
    return ov.hardware_disclosure() + " " + (checked or "This computer's GPU is checked before anything is downloaded.")


def _assemble(context: str, selected: tuple[str, ...], states: dict[str, tuple[str, str]], units: list[Unit],
              facts: Facts, upper_bound: bool) -> Plan:
    merged: dict[str, Unit] = {}
    for unit in units:  # a unit needed by two components (the Qwen3 engine) is one unit, counted once
        if unit.id in merged:
            merged[unit.id].components.extend(c for c in unit.components if c not in merged[unit.id].components)
        else:
            merged[unit.id] = unit
    components = []
    for name in proto.COMPONENTS:
        readiness, reason = states.get(name, (UNVERIFIED, "not selected, so not checked"))
        components.append(ComponentPlan(name, name in selected, readiness, reason,
                                        [u.id for u in merged.values() if name in u.components]))
    notes = ["Sizes use decimal units (1 GB = 1,000,000,000 bytes)."]
    if upper_bound:
        notes.append("These are the most each choice could cost. Files already on this computer are found and reused "
                     "once the app's environment is ready, before anything is downloaded.")
    if any(u.state in (MISSING, DAMAGED) and u.download.basis in (APPROXIMATE, proto.UNKNOWN) for u in merged.values()):
        notes.append("Some downloads come from upstream repositories this app does not pin; their sizes were measured "
                     "once and may change. A download larger than agreed needs a new confirmation.")
    return Plan(context, selected, components, list(merged.values()), _hardware(facts, context), upper_bound, notes)


def estimate(components: Iterable[str], *, facts: Optional[Facts] = None) -> Plan:
    """The pre-venv plan: manifest-derived upper bounds, nothing proved. Reads no model file, starts no process."""
    facts = facts or Facts()
    selected = proto.canonical_selection(components)
    states: dict[str, tuple[str, str]] = {}
    for name in selected:
        if not engine_policy.component_offered(name):
            states[name] = _not_offered(name)
        elif name in proto.QWEN3_MODEL_KEYS and not rt.platform_supported():
            states[name] = (UNSUPPORTED, rt.platform_reason())
        elif name == OMNIVOICE and not ov.platform_supported():
            states[name] = (UNSUPPORTED, ov.platform_reason())
        elif not facts.is_64bit:
            states[name] = (UNSUPPORTED, f"{proto.LABELS[name]} needs 64-bit Windows and Python")
        else:
            states[name] = (UNVERIFIED, "checked once the app's environment is ready, before anything is downloaded")
    units = [u for u in _estimated_units(selected) if all(states[c][0] != UNSUPPORTED for c in u.components)]
    return _assemble(CONTEXT_PRE_VENV, selected, states, units, facts, upper_bound=True)


def plan(components: Iterable[str], *, facts: Optional[Facts] = None) -> Plan:
    """The main-context plan from the real state. Read-only; probes only what *facts* asks for."""
    facts = facts or Facts()
    selected = proto.canonical_selection(components)
    states: dict[str, tuple[str, str]] = {}
    units: list[Unit] = []
    # macOS P4C: a component this platform does not offer is unsupported before anything about it is looked at.
    offered = engine_policy.offered_components(selected)
    for name in selected:
        if name not in offered:
            states[name] = _not_offered(name)
    local_unsupported = _local_engine_unsupported(facts)
    references = _reference_problem() if {CHATTERBOX, QWEN3_BASE} & set(offered) else ""

    for name in (KOKORO, CHATTERBOX):
        if name not in offered:
            continue
        if local_unsupported:
            states[name] = (UNSUPPORTED, f"{proto.LABELS[name]} cannot run here: {local_unsupported}.")
            continue
        if name == CHATTERBOX:
            from shared import chatterbox_env

            # v0.8.2 Phase 5D: its environment sits deeper than the app's; only an engine not yet ready is refused.
            too_deep = chatterbox_env.install_depth_problem(runtime_support.repo_root())
            if too_deep:
                states[name] = (UNSUPPORTED, too_deep)
                continue
        own = _kokoro_units(facts) if name == KOKORO else _chatterbox_units(facts)
        units.extend(own)
        # v0.8.2 Phases 5C/5D: each engine's packages are its own environment's, judged by its engine unit (above).
        parts = [u.state for u in own]
        if name == CHATTERBOX and references:
            parts.append(BAD_BUNDLE)
        if name in facts.busy:
            parts.append(proto.BUSY)
        readiness = proto.combine_readiness(parts)
        reason = {BAD_BUNDLE: references, proto.BUSY: "another task is using it right now"}.get(readiness) \
            or next((u.note for u in own if u.state == readiness), "")
        states[name] = (readiness, reason)

    qwen = tuple(c for c in (QWEN3_CUSTOMVOICE, QWEN3_BASE) if c in offered)
    if qwen and not rt.platform_supported():
        for name in qwen:
            states[name] = (UNSUPPORTED, rt.platform_reason())
    elif qwen:
        engine, engine_reason = _qwen_engine_unit()
        engine.components = list(qwen)
        units.append(engine)
        try:
            models = _qwen_model_units(qwen)
        except rt.Qwen3Unavailable as exc:
            models = [Unit(f"qwen3-model:{proto.QWEN3_MODEL_KEYS[c]}", f"Qwen3 {proto.LABELS[c]} model", [c],
                           UNVERIFIED, note=str(exc)) for c in qwen]
        units.extend(models)
        bundle_ok, bundle_reason = rt.bundle_status() if QWEN3_BASE in qwen else (True, "")
        for name, model in zip(qwen, models):
            parts = [engine.state, model.state]
            bad = (bundle_reason if not bundle_ok else references) if name == QWEN3_BASE else ""
            if bad:
                parts.append(BAD_BUNDLE)
            if name in facts.busy:
                parts.append(proto.BUSY)
            readiness = proto.combine_readiness(parts)
            if readiness == BAD_BUNDLE:
                reason = bad
            elif readiness == proto.BUSY:
                reason = "another task is using it right now"
            elif readiness == engine.state and readiness != READY:
                reason = engine_reason or engine.note
            else:
                reason = model.note
            states[name] = (readiness, reason)

    if OMNIVOICE in offered:
        states[OMNIVOICE], own = _omnivoice_plan(facts)
        units.extend(own)
    return _assemble(CONTEXT_MAIN, selected, states, units, facts, upper_bound=False)


# --------------------------------------------------------------------------- #
# The plan as data (what the worker reports and what consent is bound to)
# --------------------------------------------------------------------------- #
_TOTALS = ("download", "reused", "local_copy", "disk", "temp")


def plan_to_json(plan_: Plan) -> dict:
    acquire, pending = plan_.acquire_units, plan_.pending_units
    data = {
        "schema": PLAN_SCHEMA,
        "context": plan_.context,
        "upper_bound": plan_.upper_bound,
        "selected": list(plan_.selected),
        "defaults": dict(proto.WIZARD_DEFAULTS),
        "components": [{"id": c.id, "label": proto.LABELS[c.id], "selected": c.selected,
                        "default": proto.WIZARD_DEFAULTS[c.id], "readiness": c.readiness, "reason": c.reason,
                        "consent_scope": c.consent_scope, "units": list(c.units), "engine": c.engine,
                        "download": plan_.total("download", c.units).to_json()} for c in plan_.components],
        "units": [u.to_json() for u in plan_.units],
        "acquire_units": acquire,
        "pending_units": pending,
        "totals": {name: plan_.total(name, acquire).to_json() for name in _TOTALS},
        "pending": {"download": plan_.total("download", pending).to_json()},
        "base_packages": _base_packages(),
        "hardware": plan_.hardware,
        "notes": list(plan_.notes),
        # v0.8.0 Phase 3: the terms a person reads before agreeing (wording, not acquisition terms: the licence files
        # themselves are pinned by hash in the model's source, so a changed licence is a different source).
        "disclosures": {OMNIVOICE: ov.disclosure()} if OMNIVOICE in plan_.selected else {},
    }
    data["acquisition_fingerprint"] = proto.acquisition_fingerprint(data)
    data["fingerprint"] = fingerprint(data)
    return data


def fingerprint(data: dict) -> str:
    """SHA-256 of a plan's canonical JSON, without its own fingerprint: what a consent is bound to."""
    body = {k: v for k, v in data.items() if k != "fingerprint"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def consent_for(data: dict) -> proto.Consent:
    """The consent a person gives by confirming *data* (a :func:`plan_to_json` plan), with a fresh id.

    Its terms are derived from the plan by the same function that later checks them (``proto.consent_fields``): each
    chosen component's scope, every unit, the units whose size is unknown (listed, never counted as zero), the known
    download, and the acquisition fingerprint. A plan with a chosen component that cannot be acquired (unverified,
    busy, unsupported, bad bundle) has no consent: ``ProtocolError`` (``not-acquirable``).
    """
    fields = proto.consent_fields(data)
    return proto.Consent(proto.new_token(), fields["plan_context"], tuple(fields["components"]), fields["scopes"],
                         tuple(fields["units"]), tuple(fields["unknown_units"]), fields["download_bytes"],
                         fields["acquisition_fingerprint"])


def format_bytes(figure: Figure) -> str:
    """A figure for people: ``"about 4.5 GB"``, ``"at least 12 MB"``, ``"unknown"`` -- never more precise than known."""
    if figure.bytes is None:
        return "unknown"
    text = runtime_support.format_bytes(figure.bytes)
    return {APPROXIMATE: f"about {text}", proto.AT_LEAST: f"at least {text}"}.get(figure.basis, text)
