"""engine_env.py — what every independent engine environment shares (v0.8.2 Phase 5A). Standard library only.

An engine with its own uv project (``tts.engines.registry`` placement ``engine``: OmniVoice and Kokoro since 5B-5C;
Qwen3-TTS from 5A until v0.9.0 P01-C, Chatterbox Turbo from 5D until P01-D) lives in ``ACT_ROOT/.venv-engines/<key>/``,
a sibling of the app's ``.venv`` (approved A1), built by uv on this copy's managed CPython 3.12.15 from ``scripts/tts/engines/<key>/pyproject.toml`` + ``uv.lock``.
This module holds only what such engines have in common, so each engine installer keeps its own model acquisition,
health probe and synthesis:

* **Selection.** :func:`project_dir` and :func:`env_dir` come from the registry; ``shared.uv_runner.check_target``
  refuses anything that is not this copy's own ``.venv-engines/<key>`` reached through no link, or a project without
  its ``pyproject.toml`` and ``uv.lock``.
* **Commands.** :func:`venv_command` (``uv venv`` on exactly the managed interpreter) and :func:`sync_command`
  (``uv sync --locked --no-dev``, bytecode compiled, Windows copy / macOS clone; ``--no-cache`` by default: no GPU
  engine keeps a package cache, approved A4/D-8), both through ``shared.uv_runner``, the one uv wrapper.
* **Interpreter validation.** :func:`identity_problem`: at its own place, no link, isolated, built by uv, on this
  copy's managed interpreter folder with the pinned build stamp. (A size/mtime stamp of ``python.exe`` is deliberately
  not part of it: a byte-identical ``uv python install --reinstall`` must not cost a multi-gigabyte download.)
* **Receipts.** :func:`write_receipt` -- only after the sync, a direct RECORD check (:func:`record_damage`,
  ``shared.venv_integrity``) and the engine's own health proof -- binds the environment to its project's lock, the
  interpreter, the profile and that proof; :func:`receipt_problem` says why a receipt is not current. A missing or
  stale receipt is never success.
* **Setting aside.** :func:`retire` moves something this app did not make that stands at an engine's place, whole and
  on the same volume, to ``files/runtime-data/<key>/set-aside/`` with a ``RETIRED-READ-ME.txt`` (the convention
  OmniVoice set in v0.8.0): kept for the owner to delete, never deleted here. (v0.9.0 P02-A retired its other use,
  moving an earlier version's OmniVoice engine out of ``.venv/engines``.)
* **Building from the shared package cache** (v0.8.2 Phase 5D: :func:`build_from_cache`, :func:`sync_from_cache`,
  :func:`cache_download_bytes`). Kokoro (5C; Chatterbox Turbo too, 5D until v0.9.0 P01-D) starts from packages the
  base environment qualified, so unlike OmniVoice it syncs through the app's repair cache (``uv_runner.cache_dir``): one
  locked sync that reuses what the cache holds and downloads the rest only with the caller's consent (a launch never
  downloads: it syncs ``--offline``; v0.9.0 P02-B retired the offline trial a consented build made first), the
  RECORD-damage ladder, a bounded proof in the engine's own interpreter, the receipt last. Kokoro's steps, moved here unchanged (Chatterbox reused them until P01-D); the
  engine module keeps its own lock, words and extras (Kokoro's spaCy model).
* **What a lock installs** (v0.8.2 Phase 6: :func:`locked_artifacts`, :func:`lock_download_bytes`). The engine's
  ``uv.lock`` is the one source of its packages: the dependency graph walked from the project under one platform's
  markers, one wheel per package by tag preference. It replaced the v0.8.1 package lists the app kept beside the locks
  (Qwen3's requirements and artifacts manifest, OmniVoice's package sets): the pinned set an earlier version's engine
  is judged by, and the download a person is shown (the PyTorch index publishes no sizes, so each engine names only
  those few files' sizes itself). A marker shape it does not know is refused, never guessed.

Locks, runtime-use leases, process ownership and cancellation stay the caller's (the engine's own install lock and
command runner), so this module starts no process and takes no lock.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable, Optional

from shared import record_access, uv_runner, venv_integrity, venv_layout
from tts.engines import registry

RECEIPT_NAME = ".act-environment.json"
RECEIPT_SCHEMA = 1
RETIRED_NOTE_NAME = "RETIRED-READ-ME.txt"
#: The app's own project (the root ``pyproject.toml`` + ``uv.lock`` of ``ACT_ROOT/.venv``), named for the lock reader
#: only (v0.8.2 Phase 8: the first-run window's download size). No engine function builds, syncs or proves it.
BASE_KEY = "base"


def definition(key: str) -> registry.EngineDefinition:
    item = registry.definition(key)
    if item.placement != registry.PLACEMENT_ENGINE:
        raise ValueError(f"{key} has no environment of its own under {registry.ENGINE_ENVS_DIR}")
    return item


def project_dir(root, key: str) -> Path:
    if key == BASE_KEY:
        return Path(root)
    return Path(root).joinpath(*definition(key).project.split("/"))


def env_dir(root, key: str) -> Path:
    definition(key)
    return uv_runner.engine_env(root, key)


def env_python(root, key: str, platform: Optional[str] = None) -> Path:
    return uv_runner.venv_python(env_dir(root, key), platform)


def check(root, key: str) -> None:
    """``uv_runner.TargetRefused`` unless the environment and the project are this copy's own."""
    uv_runner.check_target(root, env_dir(root, key), project=project_dir(root, key))


def lock_identity(root, key: str) -> Optional[dict]:
    """What a receipt binds the environment to: the engine project's definition and lock (line endings normalised)."""
    return uv_runner.lock_identity(root, project=project_dir(root, key))


# --------------------------------------------------------------------------------------------------------------------
#  Commands (run by the engine's own command runner, which owns stop and process ownership)
# --------------------------------------------------------------------------------------------------------------------
def venv_command(root, key: str, platform: Optional[str] = None) -> list[str]:
    return uv_runner.venv_command(root, env_dir(root, key), project=project_dir(root, key), platform=platform)


def sync_command(root, key: str, *, offline: bool = False, no_cache: bool = True,
                 reinstall: Iterable[str] = (), platform: Optional[str] = None) -> list[str]:
    return uv_runner.sync_command(root, env_dir(root, key), profile=uv_runner.PROFILE_USER, offline=offline,
                                  reinstall_packages=tuple(reinstall), no_cache=no_cache,
                                  project=project_dir(root, key), platform=platform)


def environment(root, operation: "uv_runner.Operation", key: str, *, offline: bool = False) -> dict:
    return uv_runner.environment(root, operation, offline=offline, env_dir=env_dir(root, key))


# (v0.9.0 P02-B retired ``offline_miss``, which read uv's "not in the cache" answers as the gate to a download.)


# --------------------------------------------------------------------------------------------------------------------
#  Interpreter validation
# --------------------------------------------------------------------------------------------------------------------
def identity_problem(root, key: str, folder=None) -> str:
    """Why *folder* (default: the engine's environment) is not provably this copy's own uv-built environment on the
    managed interpreter, or ``""``. Identity is necessary, never sufficient: the engine's own health proof follows."""
    target = env_dir(root, key)
    folder = target if folder is None else Path(folder)
    if not venv_layout.same_path(folder, target):
        return "it is not at its own location (a moved or copied environment is never used)"
    linked = venv_layout.unsafe_component(root, folder)
    if linked is not None:
        return f"it is reached through a link or lies outside the app folder ({linked.name})"
    if not os.path.lexists(folder):
        return "it is not installed"
    if not folder.is_dir():
        return "it is not a folder"
    cfg = venv_layout.read_pyvenv_cfg(folder)
    if cfg is None:
        return "it has no readable pyvenv.cfg"
    if cfg.get("include-system-site-packages", "").lower() != "false":
        return "it is not isolated (include-system-site-packages is not false)"
    if not uv_runner.built_by_uv(folder):
        return "it was not built by uv"
    if not uv_runner.venv_python(folder).is_file():
        return "its interpreter is missing"
    problem = uv_runner.home_problem(root, folder)
    if problem:
        return problem
    if not uv_runner.managed_python(root).is_file():
        return "this copy's own Python is missing"
    if uv_runner.interpreter_build(root) != uv_runner.PYTHON_BUILD:
        return "this copy's own Python is not the pinned build"
    return ""


def record_damage(root, key: str) -> dict[str, str]:
    """Every installed file against its distribution's RECORD (presence, size, SHA-256): ``{distribution: why}``."""
    return venv_integrity.record_damage(env_dir(root, key))


# --------------------------------------------------------------------------------------------------------------------
#  Receipts
# --------------------------------------------------------------------------------------------------------------------
def receipt_path(root, key: str) -> Path:
    return env_dir(root, key) / RECEIPT_NAME


def _interpreter_record(root) -> dict:
    pins = uv_runner.pins()
    return {"home": str(uv_runner.managed_venv_home(root)), "build": uv_runner.interpreter_build(root),
            "archive_sha256": pins.python_sha256, "sys_version": pins.python_sys_version}


def parse_receipt(data: Optional[bytes], key: str) -> Optional[dict]:
    """The receipt for *key* held in *data* (its file's bytes), or ``None``: no bytes, not UTF-8 JSON, or not a receipt of
    this schema for this engine. The one validity rule (v0.8.2 Phase 9B-1U: separated from the reading so a caller that
    read the bytes another way -- the qualification's held read -- judges exactly those bytes with this rule)."""
    if data is None:
        return None
    try:
        payload = json.loads(data.decode("utf-8"))
    except ValueError:  # UnicodeDecodeError is one
        return None
    if not isinstance(payload, dict) or payload.get("schema") != RECEIPT_SCHEMA or payload.get("engine") != key:
        return None
    return payload


def read_receipt(root, key: str) -> Optional[dict]:
    """The environment's receipt, or ``None`` (absent, unreadable or invalid). Read through ``record_access`` (the
    ordinary read unless a caller supplied its own reader; v0.8.2 Phase 9B-1U)."""
    try:
        data = record_access.read_bytes(receipt_path(root, key))
    except OSError:
        return None
    return parse_receipt(data, key)


def invalidate_receipt(root, key: str) -> None:
    """Withdraw the receipt before anything changes the environment (an interrupted sync never leaves one behind)."""
    try:
        receipt_path(root, key).unlink(missing_ok=True)
    except OSError:
        pass


def write_receipt(root, key: str, *, health: dict) -> dict:
    """Write the receipt. **Only after the sync, an empty :func:`record_damage` and the engine's health proof.**"""
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "engine": key,
        "manager": "uv",
        "uv": uv_runner.UV_VERSION,
        "lock": lock_identity(root, key),
        "interpreter": _interpreter_record(root),
        "profile": uv_runner.PROFILE_USER,
        "distributions": venv_integrity.installed_distributions(env_dir(root, key)),
        "health": dict(health),
        "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    path = receipt_path(root, key)
    temporary = path.with_name(f"{RECEIPT_NAME}.{os.getpid()}.tmp")
    temporary.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    os.replace(temporary, path)
    return receipt


def receipt_problem(root, key: str) -> str:
    """Why the environment's receipt does not vouch for it as it is now, or ``""``. Cheap: no process is started."""
    return receipt_payload_problem(root, key, read_receipt(root, key))


def receipt_payload_problem(root, key: str, receipt: Optional[dict]) -> str:
    """:func:`receipt_problem`'s rule applied to a receipt already read and parsed (:func:`parse_receipt`), or ``""``. Reads
    no receipt itself (v0.8.2 Phase 9B-1U)."""
    if receipt is None:
        return "it has no installation receipt (the last install did not finish)"
    if receipt.get("lock") != lock_identity(root, key):
        return "it was installed for a different version of its package lock"
    if receipt.get("uv") != uv_runner.UV_VERSION or receipt.get("profile") != uv_runner.PROFILE_USER:
        return "it was installed by a different uv or for a different profile"
    recorded, current = receipt.get("interpreter"), _interpreter_record(root)
    if not isinstance(recorded, dict) or any(recorded.get(k) != current[k] for k in current):
        return "the Python it was built on has changed since it was installed"
    return ""


# --------------------------------------------------------------------------------------------------------------------
#  Setting aside what stands at an engine's place
# --------------------------------------------------------------------------------------------------------------------
def set_aside_dir(root, key: str) -> Path:
    return Path(root) / "files" / "runtime-data" / key / "set-aside"


def retire(root, key: str, folder, *, label: str, note: str) -> Path:
    """Move *folder* (something this app did not make, at an engine's place) whole into
    ``files/runtime-data/<key>/set-aside/<label>-<UTC>-<id>/`` with a note, on the same volume (a rename: nothing is
    copied). Kept for the owner to delete; nothing is deleted here. Raises ``OSError`` when it cannot be moved
    (a file in use), leaving it exactly where it was."""
    folder = Path(folder)
    if venv_layout.unsafe_component(root, folder) is not None or not folder.is_dir():
        raise OSError(f"{folder} is not a folder of this app reached through no link")
    holder = set_aside_dir(root, key) / f"{label}-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}-{uuid.uuid4().hex[:6]}"
    holder.mkdir(parents=True)
    destination = holder / folder.name
    try:
        os.replace(folder, destination)
    except OSError:
        try:
            holder.rmdir()
        except OSError:
            pass
        raise
    (holder / RETIRED_NOTE_NAME).write_text(note, encoding="utf-8")
    return destination


# --------------------------------------------------------------------------------------------------------------------
#  Engines that sync through the app's shared package cache (Kokoro since 5C; Chatterbox Turbo 5D to v0.9.0 P01-D)
# --------------------------------------------------------------------------------------------------------------------
#: A first load of a new unsigned native file can be refused by Windows Smart App Control while it is evaluated;
#: the proof is repeated a bounded number of times while that is the only failure (nothing is bypassed).
APPLICATION_CONTROL_MARKS = ("Application Control policy", "4551")
PROOF_ATTEMPTS = 3

#: ``run(command, offline) -> (exit code, output lines)``: the caller's contained uv runner.
Runner = Callable[[list, bool], tuple]
#: ``prove(python) -> (True/False/None, detail, facts)``: the engine's own dependency proof.
Prover = Callable[[Path], tuple]


@dataclass
class Result:
    ok: bool
    message: str = ""
    #: Kokoro only: whether spaCy's English model is installed in the environment afterwards (``None`` elsewhere)
    english_model: Optional[bool] = None
    facts: dict = field(default_factory=dict)
    #: the packages were synced and their files proved; only the engine proof is left (``proved`` says how it went:
    #: ``None`` is a proof that could not finish -- unverified, never "broken")
    installed: bool = False
    proved: Optional[bool] = None


def tail(lines: Iterable[str], count: int = 3) -> str:
    shown = [line.strip() for line in lines if line and line.strip()]
    return " ".join(shown[-count:])


def sync_from_cache(root, key: str, name: str, run: Runner, log, *, downloads: bool,
                    reinstall: Iterable[str] = (), refresh: Iterable[str] = ()) -> Result:
    """``uv sync --locked`` of *key*'s environment through the app's shared package cache: one sync, and every package
    file the cache already holds is reused. *name* is what a person reads.

    *downloads* is the caller's authority, decided before anything runs: True when its consent covers this engine's
    download (the voice setup's confirmed plan), so uv fetches what the cache lacks, each file checked against the lock;
    False for a launch, which never downloads, so the sync runs ``--offline`` and can only use what is kept on this
    computer. (v0.9.0 P02-B retired the offline trial every consented build made first, and the reading of uv's "not in
    the cache" output as the gate to a download.) *refresh* names damaged cached files to fetch again: only with
    *downloads*, and their cache entries are removed only then."""
    reinstall, refresh = tuple(reinstall), tuple(refresh)
    if refresh:
        if not downloads:
            return Result(False, f"some kept {name} package files are damaged and must be downloaded again; nothing "
                                 "was downloaded")
        code, lines = run(uv_runner.cache_clean_command(root, refresh), True)
        if code != 0:
            return Result(False, f"the damaged kept files could not be removed (exit {code}); nothing was downloaded")
        log(f"Downloading the damaged {name} package files again (each checked against the lock)...")
    code, lines = run(sync_command(root, key, offline=not downloads, no_cache=False, reinstall=reinstall + refresh),
                      not downloads)
    if code != 0:
        kept_only = "" if downloads else " from the files kept on this computer (nothing was downloaded)"
        return Result(False, f"uv could not install the {name} packages{kept_only} (exit {code}). {tail(lines)}".strip())
    return Result(True)


def build_from_cache(root, key: str, name: str, run: Runner, *, prove: Prover, downloads: bool,
                     log: Callable[[str], None], reinstall: tuple = (), check_cancel: Callable[[], None],
                     after_sync: Optional[Callable[[], Optional[bool]]] = None) -> Result:
    """Make ``.venv-engines/<key>`` the locked environment and prove it; the receipt is written last. **The caller
    holds the engine's runtime-use lock** (and the install lock) and owns the processes *run* starts; *check_cancel*
    raises its cancellation between steps. *downloads*: whether the caller's consent lets uv fetch what the shared
    package cache lacks (:func:`sync_from_cache`).

    An environment this copy's uv built that no longer fits (moved app folder, another Python) is removed and made
    again from the cache (uv would delete it whole itself); anything else found there is moved aside whole to
    ``files/runtime-data/<key>/set-aside/`` (never deleted). An existing environment is synced in place: only what is
    missing or named in *reinstall* is (re)installed. *after_sync* (Kokoro: its kept spaCy model) runs once the files
    are proved and before the engine proof; its answer is the result's ``english_model``."""
    root = Path(root)
    folder = env_dir(root, key)
    invalidate_receipt(root, key)  # an interrupted build never leaves a receipt behind
    uv_runner.clear_stale_scratch(root)
    if os.path.lexists(folder) and identity_problem(root, key):
        if uv_runner.built_by_uv(folder) and not venv_layout.is_link(folder):
            log(f"Making the {name} environment again ({identity_problem(root, key)})...")
            shutil.rmtree(folder)
        else:
            moved = retire(root, key, folder, label=f"foreign-{key}",
                           note=f"This folder stood where the app keeps the {name} voice engine "
                                f"({registry.ENGINE_ENVS_DIR}/{key}) but was not made by the app. It was moved here "
                                "whole and never deleted; delete it when you no longer need it.\n")
            log(f"Something the app did not make stood at {registry.ENGINE_ENVS_DIR}/{key}; it was moved to "
                f"{moved.parent}.")
    check_cancel()
    python = env_python(root, key)
    if not os.path.lexists(folder):
        log(f"Creating {name}'s own Python environment...")
        code, lines = run(venv_command(root, key), True)
        if code != 0 or not python.is_file():
            return Result(False, f"{name}'s Python environment could not be created. {tail(lines)}".strip())
        problem = identity_problem(root, key)
        if problem:
            return Result(False, f"{name}'s Python environment could not be verified ({problem})")
    check_cancel()
    log(f"Installing the {name} voice engine's packages (from the app's package cache when it holds them)...")
    result = sync_from_cache(root, key, name, run, log, downloads=downloads, reinstall=reinstall)
    if not result.ok:
        return result
    check_cancel()
    for attempt in ("cache", "refresh", None):
        damaged = record_damage(root, key)
        if not damaged:
            break
        shown = "; ".join(f"{dist}: {why}" for dist, why in list(damaged.items())[:3])
        if attempt is None:
            return Result(False, f"installed {name} files do not match their records ({shown})")
        log(f"Installed {name} files do not match their records ({shown}); reinstalling them...")
        names = tuple(sorted(damaged))
        result = (sync_from_cache(root, key, name, run, log, downloads=downloads, reinstall=names)
                  if attempt == "cache" else sync_from_cache(root, key, name, run, log, downloads=downloads,
                                                             refresh=names))
        if not result.ok:
            return result
    check_cancel()
    extra = after_sync() if after_sync is not None else None
    check_cancel()
    log(f"Proving the {name} voice engine in its own environment (offline; nothing is downloaded)...")
    proved, detail, facts = None, "", {}
    for _attempt in range(PROOF_ATTEMPTS):
        proved, detail, facts = prove(python)
        if proved is not False or not any(mark in str(detail) for mark in APPLICATION_CONTROL_MARKS):
            break
    if proved is not True:
        return Result(False, f"the {name} packages were installed but did not prove to work ({detail})",
                      english_model=extra, facts=dict(facts or {}), installed=True, proved=proved)
    write_receipt(root, key, health={"proof": "ok", **dict(facts or {})})
    return Result(True, "ok", english_model=extra, facts=dict(facts or {}), installed=True, proved=True)


def cache_download_bytes(root, key: str, platform: str) -> int:
    """The most an install of *key* downloads into a copy whose package cache holds the base environment's packages:
    the engine lock's artifacts for *platform* the base lock does not name (by hash). The PyPI sizes are in the lock."""
    import tomllib

    def fits(url: str) -> bool:
        if platform == "win32":
            return "win_amd64" in url
        return "macosx" in url and ("arm64" in url or "universal2" in url)

    try:
        engine = tomllib.loads((project_dir(root, key) / "uv.lock").read_text(encoding="utf-8"))
        base = tomllib.loads((Path(root) / "uv.lock").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0
    known = {artifact.get("hash") for package in base.get("package", [])
             for artifact in [package.get("sdist", {}), *package.get("wheels", [])] if artifact.get("hash")}
    total = 0
    for package in engine.get("package", []):
        wheels = package.get("wheels", [])
        chosen = [w for w in wheels if fits(w.get("url", ""))] or [
            w for w in wheels if w.get("url", "").endswith("-none-any.whl")]
        artifact = chosen[0] if chosen else package.get("sdist")
        if artifact and artifact.get("hash") not in known:
            total += int(artifact.get("size") or 0)
    return total


# --------------------------------------------------------------------------- #
# What an engine's lock installs on one platform (v0.8.2 Phase 6)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class LockedArtifact:
    name: str  # the distribution's canonical name (PEP 503)
    version: str
    filename: str
    size: Optional[int]  # None where the index publishes no size (PyTorch's)


#: The marker values of the two platforms ACT supports (CPython 3.12.15, the managed interpreter).
LOCK_PLATFORMS = {
    "win32": {"sys_platform": "win32", "platform_machine": "AMD64", "platform_system": "Windows", "os_name": "nt",
              "implementation_name": "cpython"},
    "darwin": {"sys_platform": "darwin", "platform_machine": "arm64", "platform_system": "Darwin", "os_name": "posix",
               "implementation_name": "cpython"},
}
#: The newest macOS whose wheels count (where the Mac package sets were acquired; uv may take an older one's).
LOCK_MACOS_MAJOR = 15


class LockUnreadable(ValueError):
    """The lock holds something this reader does not understand; nothing is guessed from it."""


def canonical_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", str(name)).lower()


_MARKER_CLAUSE = re.compile(r"\s*([a-z_]+)\s*(==|!=)\s*'([^']*)'\s*")


def _marker_holds(marker: str, values: dict) -> bool:
    """``name ==|!= 'value'`` clauses joined by ``and`` -- the only shape ACT's engine locks use. Anything else
    (``or``, a version comparison, an unknown name) is :class:`LockUnreadable`."""
    if " or " in marker:
        raise LockUnreadable(f"unsupported marker in the lock: {marker}")
    for clause in marker.split(" and "):
        found = _MARKER_CLAUSE.fullmatch(clause)
        if not found or found.group(1) not in values:
            raise LockUnreadable(f"unsupported marker in the lock: {marker}")
        if (values[found.group(1)] == found.group(3)) != (found.group(2) == "=="):
            return False
    return True


def _wheel_rank(filename: str, platform: str) -> Optional[tuple]:
    """How strongly CPython 3.12 on *platform* prefers *filename* (smaller is better), or None when it cannot install
    it: a platform-specific wheel before a pure one; cp312 before the stable ABI before a pure-Python tag; on a Mac the
    newest macOS tag up to :data:`LOCK_MACOS_MAJOR`."""
    if not filename.endswith(".whl"):
        return None
    parts = filename[:-4].rsplit("-", 3)
    if len(parts) != 4:
        return None
    pythons, abis, plats = (set(part.split(".")) for part in parts[1:])
    stable = "abi3" in abis and any(tag.startswith("cp3") for tag in pythons)
    if not ({"cp312", "py3", "py312"} & pythons or stable):
        return None
    interp = 0 if "cp312" in abis else 1 if stable else 2
    if "any" in plats:
        return (1, interp, 0)
    if platform == "win32":
        return (0, interp, 0) if "win_amd64" in plats else None
    best = None
    for plat in plats:
        bits = plat.split("_")
        if bits[0] == "macosx" and len(bits) >= 4 and bits[-1] in ("arm64", "universal2") and bits[1].isdigit():
            major = int(bits[1])
            if major <= LOCK_MACOS_MAJOR and (best is None or major > best):
                best = major
    return None if best is None else (0, interp, -best)


def locked_artifacts(root, key: str, platform: str) -> dict:
    """``{canonical name: LockedArtifact}`` that ``uv sync`` of *key*'s lock installs on *platform* (``win32`` or
    ``darwin``): the dependency graph from the project under that platform's markers, extras included, one artifact
    per package by :func:`_wheel_rank` (the source archive only when no wheel fits). :class:`LockUnreadable` when the
    lock cannot be read that way."""
    import tomllib
    from urllib.parse import unquote

    values = LOCK_PLATFORMS[platform]
    try:
        lock = tomllib.loads((project_dir(root, key) / "uv.lock").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise LockUnreadable(f"the {key} lock could not be read ({exc})") from exc
    packages = lock.get("package", [])
    by_name: dict = {}
    for package in packages:
        by_name.setdefault(canonical_name(package["name"]), []).append(package)
    roots = [p for p in packages if (p.get("source") or {}).get("virtual") == "."]
    if len(roots) != 1:
        raise LockUnreadable(f"the {key} lock has no single project")

    def resolve(dependency: dict) -> dict:
        found = by_name.get(canonical_name(dependency["name"]), [])
        if "version" in dependency:
            found = [p for p in found if p.get("version") == dependency["version"]]
        if len(found) > 1:
            found = [p for p in found if any(_marker_holds(m, values) for m in p.get("resolution-markers", []))]
        if len(found) != 1:
            raise LockUnreadable(f"the {key} lock names {dependency['name']} ambiguously")
        return found[0]

    chosen: dict = {}
    queue = [(roots[0], ())]
    while queue:
        package, extras = queue.pop()
        edges = list(package.get("dependencies", []))
        for extra in extras:
            edges += package.get("optional-dependencies", {}).get(extra, [])
        for dependency in edges:
            if "marker" in dependency and not _marker_holds(dependency["marker"], values):
                continue
            target = resolve(dependency)
            name = canonical_name(target["name"])
            wanted = set(dependency.get("extra", ()))
            seen = chosen.get(name)
            if seen is not None and wanted <= seen[1]:
                continue
            chosen[name] = (target, (seen[1] if seen else set()) | wanted)
            queue.append((target, tuple(wanted)))
    result = {}
    for name, (package, _extras) in chosen.items():
        ranked = []
        for wheel in package.get("wheels", []):
            filename = unquote(wheel.get("url", "").rsplit("/", 1)[-1])
            rank = _wheel_rank(filename, platform)
            if rank is not None:
                ranked.append((rank, filename, wheel))
        if ranked:
            _rank, filename, artifact = min(ranked, key=lambda item: item[0])
        elif package.get("sdist"):
            artifact = package["sdist"]
            filename = unquote(artifact.get("url", "").rsplit("/", 1)[-1])
        else:
            raise LockUnreadable(f"the {key} lock has nothing installable for {name} on {platform}")
        size = artifact.get("size")
        result[name] = LockedArtifact(name, str(package["version"]), filename, int(size) if size is not None else None)
    return result


def locked_versions(root, key: str, platform: str) -> dict:
    """``{canonical name: version}`` of :func:`locked_artifacts`: the pinned set an engine is judged by."""
    return {name: item.version for name, item in locked_artifacts(root, key, platform).items()}


def lock_download_bytes(root, key: str, platform: str, unsized: dict) -> int:
    """Every artifact *key*'s lock installs on *platform* (OmniVoice keeps no package cache, so an install downloads
    them all). *unsized* gives the sizes the index does not publish, by file name; a file with neither is
    :class:`LockUnreadable`: a download figure is never under-reported."""
    total = 0
    for item in locked_artifacts(root, key, platform).values():
        size = item.size if item.size is not None else unsized.get(item.filename)
        if size is None:
            raise LockUnreadable(f"no size is known for {item.filename}")
        total += int(size)
    return total
