"""v0.8.2 Phase 5D -- the Chatterbox Turbo engine's uv project is an exact translation of what v0.8.1 pinned for it.

``scripts/tts/engines/chatterbox/pyproject.toml`` and its ``uv.lock`` are what ``shared/chatterbox_env.py`` syncs into
``.venv-engines/chatterbox``. Chatterbox Turbo is offered on Windows only, so the project names Windows x64 alone, and
there the lock must install exactly the Chatterbox part of the frozen v0.8.1 Windows base hash lock
(``scripts/requirements-lock-windows-py312.txt``) -- 113 packages -- by name, version, file and SHA-256:
chatterbox-tts 0.1.7, torch/torchaudio 2.6.0 (the PyPI CPU build, as before), numpy 1.26.4, transformers 5.2.0,
setuptools 80.9.0, nothing from anywhere else. No dependency is upgraded here: a re-lock that moved anything fails
these tests before it could reach an installer. The base's half of the same parity is test_base_packages.py's.

The lock is walked the way an installer reads it (``test_kokoro_uv_project._installed``: the graph under the
platform's markers, the most specific wheel by the standard tag order, or the source archive of the one release PyPI
publishes without a wheel, antlr4-python3-runtime, built by the locked, hash-pinned setuptools).
"""

from __future__ import annotations

import copy
import tomllib
from pathlib import Path

from packaging.markers import Marker

from shared import chatterbox_env, engine_env
from test_kokoro_uv_project import PYPI, WINDOWS_X64, _environment, _installed, _mismatches, _norm
from tts.engines import registry

REPO = Path(__file__).resolve().parents[2]
PROJECT = REPO / "scripts" / "tts" / "engines" / "chatterbox"
#: The 113 packages the frozen v0.8.1 Windows lock installed for Chatterbox (Phase 3A measured 113/113 as well).
WINDOWS_COUNT = 113


def _pyproject() -> dict:
    return tomllib.loads((PROJECT / "pyproject.toml").read_text(encoding="utf-8"))


def _lock() -> dict:
    return tomllib.loads((PROJECT / "uv.lock").read_text(encoding="utf-8"))


def test_the_project_is_the_registry_s_windows_only_and_installs_nothing_of_its_own():
    definition = registry.definition("chatterbox")
    assert definition.platforms == (registry.WINDOWS,), "Chatterbox Turbo is never offered on a Mac"
    assert definition.project == "scripts/tts/engines/chatterbox"
    assert definition.environment == ".venv-engines/chatterbox" and definition.installer == "shared.chatterbox_env"
    assert engine_env.project_dir(REPO, "chatterbox") == PROJECT == chatterbox_env.project_dir(REPO)
    data = _pyproject()
    assert data["project"]["name"] == "act-chatterbox-engine" and data["project"]["requires-python"] == "==3.12.*"
    uv = data["tool"]["uv"]
    assert uv["package"] is False and uv["environments"] == [WINDOWS_X64], "Windows x64 only"
    assert uv["required-version"] == "==0.13.10" and uv["python-preference"] == "only-managed"
    assert uv["require-build-hashes"] is True  # antlr4-python3-runtime builds with the locked setuptools only
    assert "index" not in uv and "sources" not in uv, "PyPI only: no other index, URL or path"
    lock = _lock()
    assert lock["requires-python"] == "==3.12.*"
    assert lock["supported-markers"] == ["platform_machine == 'AMD64' and sys_platform == 'win32'"]
    virtual = [(p["name"], p["version"]) for p in lock["package"] if p["source"] == {"virtual": "."}]
    assert virtual == [("act-chatterbox-engine", "0.0.0")]


def test_on_windows_the_lock_installs_exactly_the_v0_8_1_chatterbox_set():
    """Same names, versions, files and SHA-256 as the frozen v0.8.1 Windows lock: 113 packages."""
    installed = _installed("windows", _lock())
    assert len(installed) == WINDOWS_COUNT
    assert _mismatches("windows", installed) == {}
    for name, pin in (("chatterbox-tts", "0.1.7"), ("torch", "2.6.0"), ("torchaudio", "2.6.0"), ("numpy", "1.26.4"),
                      ("transformers", "5.2.0"), ("setuptools", "80.9.0"), ("resemble-perth", "1.0.1"),
                      ("srsly", "2.5.3"), ("scikit-learn", "1.9.0")):
        assert installed[name][0] == pin, name
    assert installed["torch"][1] == "torch-2.6.0-cp312-cp312-win_amd64.whl", "the PyPI build, as v0.8.1 shipped"
    assert installed["antlr4-python3-runtime"][1].endswith(".tar.gz"), "the one source-only release"
    assert {str(source) for *_rest, source in installed.values()} == {str({"registry": PYPI})}


def test_the_parity_check_sees_a_changed_hash_and_an_extra_package():
    """The mutation control: with nothing changed the check is clean (above); a changed hash or a package the frozen
    lock does not name is reported."""
    lock = copy.deepcopy(_lock())
    target = next(p for p in lock["package"] if p["name"] == "chatterbox-tts")
    for wheel in target.get("wheels", []):
        wheel["hash"] = "sha256:" + "0" * 64
    assert "chatterbox-tts" in _mismatches("windows", _installed("windows", lock))
    lock = copy.deepcopy(_lock())
    root = next(p for p in lock["package"] if p["source"] == {"virtual": "."})
    root["dependencies"].append({"name": "act-not-frozen"})
    lock["package"].append({"name": "act-not-frozen", "version": "1.0", "source": {"registry": PYPI},
                            "wheels": [{"url": "https://x/act_not_frozen-1.0-py3-none-any.whl",
                                        "hash": "sha256:" + "1" * 64}]})
    assert "act-not-frozen" in _mismatches("windows", _installed("windows", lock))


def test_every_package_is_pinned_by_a_constraint_to_the_version_v0_8_1_reviewed():
    """Re-locking can never drift: every package of the Windows set is constrained to its exact version."""
    constraints: dict[str, set] = {}
    for line in _pyproject()["tool"]["uv"]["constraint-dependencies"]:
        requirement, _, marker = line.partition(";")
        name, version = requirement.strip().split("==")
        constraints.setdefault(_norm(name), set()).add((version, marker.strip()))
    env = _environment("windows")
    for name, (version, *_rest) in _installed("windows", _lock()).items():
        pinned = {v for v, marker in constraints[name] if not marker or Marker(marker).evaluate(env)}
        assert pinned == {version}, (name, pinned)


def test_the_download_shown_before_an_install_is_only_what_the_base_cache_lacks():
    """The planner's figure: the Chatterbox lock's Windows files the base lock does not share (by hash). Since the
    base no longer carries torch or the rest of Chatterbox's stack, that is nearly the whole set (424 MB when
    measured); a Mac never asks."""
    windows = chatterbox_env.download_bytes(REPO, "win32")
    assert 350_000_000 < windows < 550_000_000, windows
