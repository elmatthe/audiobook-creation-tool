"""v0.8.2 Phase 5C -- the Kokoro engine's uv project is an exact translation of what v0.8.1 pinned for it.

``scripts/tts/engines/kokoro/pyproject.toml`` and its ``uv.lock`` are what ``shared/kokoro_env.py`` syncs into
``.venv-engines/kokoro``. On each supported platform the lock must install exactly the Kokoro part of the frozen v0.8.1
base hash locks (``scripts/requirements-lock-windows-py312.txt`` and its macOS twin) -- 99 packages on Windows x64, 97
on an Apple Silicon Mac -- by name, version, file and SHA-256: torch 2.6.0, numpy 1.26.4, transformers 5.2.0 and
kokoro 0.9.4 from PyPI, nothing from anywhere else. spaCy's English model is not in the lock (it stays the kept,
verified wheel ``shared/spacy_store.py`` names). No dependency is upgraded here: a re-lock that moved anything fails
these tests before it could reach an installer. The base's half of the same parity is test_base_packages.py's.

"What the lock installs" is derived from the lock itself, the way an installer reads it: the dependency graph walked
from the project under the platform's markers, and for each package the most specific wheel by the standard tag order
(``packaging.tags``) of CPython 3.12 on ``win_amd64``, or on macOS 15 arm64 -- or its source archive for the two
releases PyPI publishes without a wheel (built by the locked, hash-pinned setuptools).
"""

from __future__ import annotations

import copy
import re
import tomllib
from pathlib import Path
from urllib.parse import unquote

import pytest
from packaging import tags
from packaging.markers import Marker
from packaging.utils import parse_wheel_filename

from shared import base_packages, engine_env, kokoro_env, spacy_store
from tts.engines import registry

REPO = Path(__file__).resolve().parents[2]
PROJECT = REPO / "scripts" / "tts" / "engines" / "kokoro"
REQUIREMENTS = REPO / "scripts" / "requirements.txt"
PYPI = "https://pypi.org/simple"
WINDOWS_X64 = "sys_platform == 'win32' and platform_machine == 'AMD64'"
MAC_ARM64 = "sys_platform == 'darwin' and platform_machine == 'arm64'"
SOURCE_ONLY = {"docopt", "antlr4-python3-runtime"}
PLATFORMS = {
    "windows": {"markers": {"sys_platform": "win32", "platform_machine": "AMD64", "platform_system": "Windows",
                            "os_name": "nt"},
                "tags": ["win_amd64"], "lock": ("win32", "AMD64"), "count": 99},
    "mac": {"markers": {"sys_platform": "darwin", "platform_machine": "arm64", "platform_system": "Darwin",
                        "os_name": "posix"},
            "tags": list(tags.mac_platforms(version=(15, 0), arch="arm64")), "lock": ("darwin", "arm64"),
            "count": 97},
}


def _norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pyproject() -> dict:
    return tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))


def _lock() -> dict:
    return tomllib.loads((PROJECT / "uv.lock").read_text(encoding="utf-8"))


def _frozen(platform: str) -> dict:
    """The frozen v0.8.1 lock of *platform*: ``{name: LockEntry}``."""
    system, machine = PLATFORMS[platform]["lock"]
    path = base_packages.lock_path(REQUIREMENTS, platform=system, machine=machine)
    return base_packages.parse_lock(path.read_text(encoding="utf-8")).by_key()


def _environment(platform: str) -> dict:
    env = {"python_version": "3.12", "python_full_version": "3.12.15", "implementation_name": "cpython",
           "platform_python_implementation": "CPython", "platform_release": "", "platform_version": "",
           "extra": ""}
    return {**env, **PLATFORMS[platform]["markers"]}


def _installed(platform: str, lock: dict | None = None) -> dict:
    """What the lock installs on *platform*: ``{name: (version, filename, sha256, source)}``."""
    lock = _lock() if lock is None else lock
    by_key: dict[str, list] = {}
    for package in lock["package"]:
        by_key.setdefault(package["name"], []).append(package)
    env = _environment(platform)

    def resolve(dep: dict) -> dict:
        candidates = [p for p in by_key[dep["name"]]
                      if ("version" not in dep or p["version"] == dep["version"])
                      and ("source" not in dep or p["source"] == dep["source"])]
        assert len(candidates) == 1, dep
        return candidates[0]

    (root,) = [p for p in lock["package"] if p["source"] == {"virtual": "."}]
    seen: dict[str, dict] = {}
    walked: set = set()
    pending = [(root, ())]
    while pending:
        package, extras = pending.pop()
        if (package["name"], extras) in walked:
            continue
        walked.add((package["name"], extras))
        deps = list(package.get("dependencies", []))
        for extra in extras:  # misaki[en], for one: what an extra adds is part of what is installed
            deps += package.get("optional-dependencies", {}).get(extra, [])
        for dep in deps:
            if "marker" in dep and not Marker(dep["marker"]).evaluate(env):
                continue
            target = resolve(dep)
            assert seen.setdefault(target["name"], target) is target, f"two versions of {target['name']} on {platform}"
            pending.append((target, tuple(sorted(dep.get("extra", ())))))

    order = {tag: rank for rank, tag in enumerate(
        list(tags.cpython_tags(python_version=(3, 12), abis=["cp312"], platforms=PLATFORMS[platform]["tags"]))
        + list(tags.compatible_tags(python_version=(3, 12), interpreter="cp312",
                                    platforms=PLATFORMS[platform]["tags"])))}
    installed = {}
    for name, package in seen.items():
        best = None
        for wheel in package.get("wheels", []):
            filename = unquote(wheel["url"].rsplit("/", 1)[1])
            rank = min((order[t] for t in parse_wheel_filename(filename)[3] if t in order), default=None)
            if rank is not None and (best is None or rank < best[0]):
                best = (rank, filename, wheel["hash"].removeprefix("sha256:"))
        if best is None:
            assert _norm(name) in SOURCE_ONLY and "sdist" in package, \
                f"{name} has no wheel for {platform}: it would be built from source"
            sdist = package["sdist"]
            best = (None, unquote(sdist["url"].rsplit("/", 1)[1]), sdist["hash"].removeprefix("sha256:"))
        installed[_norm(name)] = (package["version"], best[1], best[2], package["source"])
    return installed


def _mismatches(platform: str, installed: dict) -> dict:
    frozen = _frozen(platform)
    return {name: (version, filename, sha, frozen.get(name))
            for name, (version, filename, sha, _source) in installed.items()
            if name not in frozen or (frozen[name].version, frozen[name].artifact) != (version, filename)
            or sha not in frozen[name].sha256}


def test_the_project_is_the_registry_s_and_installs_nothing_of_its_own():
    definition = registry.definition("kokoro")
    assert definition.project == "scripts/tts/engines/kokoro" and definition.environment == ".venv-engines/kokoro"
    assert engine_env.project_dir(REPO, "kokoro") == PROJECT == kokoro_env.project_dir(REPO)
    data = _pyproject()
    assert data["project"]["name"] == "act-kokoro-engine" and data["project"]["requires-python"] == "==3.12.*"
    uv = data["tool"]["uv"]
    assert uv["package"] is False and uv["environments"] == [WINDOWS_X64, MAC_ARM64]
    assert uv["require-build-hashes"] is True  # the two source-only releases build with the locked setuptools only
    assert "index" not in uv and "sources" not in uv, "PyPI only: no other index, URL or path"
    lock = _lock()
    assert lock["requires-python"] == "==3.12.*"
    assert lock["supported-markers"] == ["platform_machine == 'AMD64' and sys_platform == 'win32'",
                                         "platform_machine == 'arm64' and sys_platform == 'darwin'"]
    virtual = [(p["name"], p["version"]) for p in lock["package"] if p["source"] == {"virtual": "."}]
    assert virtual == [("act-kokoro-engine", "0.0.0")]


@pytest.mark.parametrize("platform", sorted(PLATFORMS))
def test_on_each_platform_the_lock_installs_exactly_the_v0_8_1_kokoro_set(platform):
    """Same names, versions, files and SHA-256 as the frozen v0.8.1 lock -- 99 on Windows, 97 on a Mac."""
    installed = _installed(platform)
    assert len(installed) == PLATFORMS[platform]["count"]
    assert _mismatches(platform, installed) == {}
    for name, pin in (("torch", "2.6.0"), ("numpy", "1.26.4"), ("transformers", "5.2.0"), ("kokoro", "0.9.4"),
                      ("spacy", "3.8.16"), ("srsly", "2.5.3")):
        assert installed[name][0] == pin, name
    assert {str(source) for *_rest, source in installed.values()} == {str({"registry": PYPI})}


@pytest.mark.parametrize("platform", sorted(PLATFORMS))
def test_the_parity_check_sees_a_changed_hash_and_an_extra_package(platform):
    """The mutation control: with nothing changed the check is clean (above); a changed hash or a package the frozen
    lock does not name is reported."""
    lock = copy.deepcopy(_lock())
    target = next(p for p in lock["package"] if p["name"] == "misaki")
    for wheel in target.get("wheels", []):
        wheel["hash"] = "sha256:" + "0" * 64
    assert "misaki" in _mismatches(platform, _installed(platform, lock))
    lock = copy.deepcopy(_lock())
    root = next(p for p in lock["package"] if p["source"] == {"virtual": "."})
    root["dependencies"].append({"name": "act-not-frozen"})
    lock["package"].append({"name": "act-not-frozen", "version": "1.0", "source": {"registry": PYPI},
                            "wheels": [{"url": "https://x/act_not_frozen-1.0-py3-none-any.whl",
                                        "hash": "sha256:" + "1" * 64}]})
    assert "act-not-frozen" in _mismatches(platform, _installed(platform, lock))


def test_the_english_model_is_not_in_the_lock_but_the_kept_wheel_spacy_fits():
    names = {_norm(p["name"]) for p in _lock()["package"]}
    assert _norm(spacy_store.SPACY_ENGLISH) not in names
    spacy = next(p for p in _lock()["package"] if p["name"] == "spacy")["version"]
    low, high = spacy_store.SPACY_COMPATIBLE
    assert low <= tuple(int(part) for part in spacy.split(".")) < high


def test_every_package_is_pinned_by_a_constraint_to_the_version_v0_8_1_reviewed():
    """Re-locking can never drift: every package of either platform's set is constrained to its exact version."""
    constraints: dict[str, set] = {}
    for line in _pyproject()["tool"]["uv"]["constraint-dependencies"]:
        requirement, _, marker = line.partition(";")
        name, version = requirement.strip().split("==")
        constraints.setdefault(_norm(name), set()).add((version, marker.strip()))
    for platform in PLATFORMS:
        env = _environment(platform)
        for name, (version, *_rest) in _installed(platform).items():
            pinned = {v for v, marker in constraints[name] if not marker or Marker(marker).evaluate(env)}
            assert pinned == {version}, (platform, name, pinned)


def test_the_download_shown_before_an_install_is_only_what_the_base_cache_lacks():
    """The planner's figure: the Kokoro lock's files the base lock does not share (by hash), on this platform. Since
    v0.8.2 Phase 5D the base no longer carries torch and the rest of the stack Kokoro shared with Chatterbox, so on a
    fresh copy that is most of the lock (Windows 333 MB, Mac 173 MB when measured; 30-80 MB before 5D)."""
    windows = kokoro_env.download_bytes(REPO, "win32")
    mac = kokoro_env.download_bytes(REPO, "darwin")
    assert 250_000_000 < windows < 450_000_000 and 120_000_000 < mac < 250_000_000
