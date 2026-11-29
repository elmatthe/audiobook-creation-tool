"""v0.6.1 Plan 4 Phase 8 — the Chatterbox dependency contract, asserted by value.

Phase 8a proved a *specific* resolver result in an isolated Python 3.12 venv, and
the maintainer accepted exactly that stack. Since v0.8.2 Phase 5D that stack is the
Chatterbox engine's own uv project (``scripts/tts/engines/chatterbox/pyproject.toml``
and its ``uv.lock``), and Phase 6 retired the ``scripts/requirements.txt`` that used
to carry it. These tests assert the engine project still expresses it, by parsed
name/version — never by searching the comment prose, which would pass even if a
pin drifted.

The one non-additive change is ``setuptools``: Chatterbox's Perth watermarker
imports ``pkg_resources``, which setuptools 82 removed, so the pin steps back to
80.9.0. That is deliberate compatibility debt and is asserted here so it cannot
be "tidied" forward without a failing test.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest

import lock_pins

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
PROJECT = REPO_ROOT / "scripts" / "tts" / "engines" / "chatterbox"
PYPROJECT = PROJECT / "pyproject.toml"
LOCK = PROJECT / "uv.lock"


def _normalize(name: str) -> str:
    """PEP 503 name normalization (``spacy_pkuseg`` and ``spacy-pkuseg`` are one)."""
    return re.sub(r"[-_.]+", "-", name).lower()


def parse_dependencies(specs: list[str]) -> dict[str, tuple[str, str]]:
    """``{normalized name: (version, marker)}`` for every dependency of the project."""
    parsed: dict[str, tuple[str, str]] = {}
    for spec in specs:
        requirement, _, marker = spec.partition(";")
        name, sep, version = requirement.strip().partition("==")
        assert sep, f"dependency is not '=='-pinned: {spec!r}"
        parsed[_normalize(name.strip())] = (version.strip(), marker.strip())
    return parsed


@pytest.fixture(scope="module")
def project() -> dict:
    return tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def pins(project) -> dict[str, tuple[str, str]]:
    return parse_dependencies(project["project"]["dependencies"])


@pytest.fixture(scope="module")
def locked() -> dict[str, str]:
    """What the engine's lock installs on Windows x64 (the only platform that offers Chatterbox Turbo)."""
    return lock_pins.engine_versions("chatterbox", "win32")


# --------------------------------------------------------------------------- #
# The engine package itself
# --------------------------------------------------------------------------- #
def test_the_chatterbox_engine_package_is_pinned_to_the_proven_release(pins, locked):
    assert pins["chatterbox-tts"][0] == locked["chatterbox-tts"] == "0.1.7"


def test_chatterbox_runs_on_the_python_it_was_proven_on(project):
    """The stack was proven on CPython 3.12 (Kokoro's wheels capped the old shared venv below 3.13); the engine's own
    project now states that gate once, for every package in it."""
    assert project["project"]["requires-python"] == "==3.12.*"


# --------------------------------------------------------------------------- #
# The setuptools compatibility debt — the reason the engine can construct at all
# --------------------------------------------------------------------------- #
def test_setuptools_is_pinned_to_the_release_that_still_ships_pkg_resources(pins, locked):
    assert pins["setuptools"][0] == locked["setuptools"] == "80.9.0"


def test_the_setuptools_pin_carries_no_marker_because_the_debt_is_global(pins):
    assert pins["setuptools"][1] == ""


def test_the_removed_pkg_resources_setuptools_is_gone(pins, locked):
    """82.0.1 is what broke ``perth.PerthImplicitWatermarker`` construction."""
    assert pins["setuptools"][0] != "82.0.1" and locked["setuptools"] != "82.0.1"


def test_the_reason_for_the_downgrade_is_recorded_beside_the_pin():
    """Prose check *in addition to* the value checks above, never instead of them."""
    text = PYPROJECT.read_text(encoding="utf-8").lower()
    assert "pkg_resources" in text
    assert "perth" in text


# --------------------------------------------------------------------------- #
# The compatibility pins Chatterbox itself leaves floating — Phase 8a resolved
# these, so they are pinned here or the stack is not reproducible.
# --------------------------------------------------------------------------- #
FLOATING_UPSTREAM = {
    "numpy": "1.26.4",          # chatterbox declares >=1.24,<2.0 — a range
    "resemble-perth": "1.0.1",  # chatterbox declares >=1.0.0
    "s3tokenizer": "0.3.0",     # chatterbox declares no version at all
    "spacy-pkuseg": "1.0.1",    # chatterbox declares no version at all
    "pyloudnorm": "0.2.0",      # chatterbox declares no version at all
    "omegaconf": "2.3.1",       # chatterbox declares no version at all
}


@pytest.mark.parametrize("name,version", sorted(FLOATING_UPSTREAM.items()))
def test_every_upstream_floating_dependency_is_pinned_here(pins, locked, name, version):
    assert name in pins, f"{name} is unpinned upstream and must be pinned here"
    assert pins[name][0] == locked[name] == version


# --------------------------------------------------------------------------- #
# The three headline downgrades — pinned explicitly so the effect is visible in
# the project rather than buried in a transitive resolution.
# --------------------------------------------------------------------------- #
HEADLINE_DOWNGRADES = {
    "torch": "2.6.0",
    "torchaudio": "2.6.0",
    "transformers": "5.2.0",
    "safetensors": "0.5.3",
}


@pytest.mark.parametrize("name,version", sorted(HEADLINE_DOWNGRADES.items()))
def test_the_constrained_stack_is_stated_not_merely_implied(pins, locked, name, version):
    assert pins[name][0] == locked[name] == version


def test_no_cuda_specific_torch_build_is_pinned():
    """Nothing CUDA is authorized: no +cu local version, no extra index (the PyPI CPU build, exactly as before)."""
    for path in (PYPROJECT, LOCK):
        text = path.read_text(encoding="utf-8")
        assert "+cu" not in text, path.name
        assert "download.pytorch.org" not in text, path.name
    assert "index" not in tomllib.loads(PYPROJECT.read_text(encoding="utf-8")).get("tool", {}).get("uv", {})


def test_no_dependency_is_sourced_from_a_git_or_master_reference():
    for path in (PYPROJECT, LOCK):
        text = path.read_text(encoding="utf-8")
        for token in ("git+", "#egg=", "/master", "/main"):
            assert token not in text, f"unpinned source reference {token!r} in {path.name}"
        assert "source = { git" not in text and "source = { url" not in text, path.name


# --------------------------------------------------------------------------- #
# Preservation — the other projects' pins are untouched by the Chatterbox stack
# --------------------------------------------------------------------------- #
UNCHANGED_PROJECT_PINS = {
    # Moved 7.2.8 -> 7.3.1 on 2026-10-20 (owner-authorized): Microsoft's endpoint began refusing 7.2.8 with HTTP 403.
    # Unrelated to Chatterbox; tracked here only so it cannot drift silently. See test_edge_tts_pin.py.
    "edge-tts": "7.3.1",
    "mutagen": "1.47.0",
    "nltk": "3.9.4",
    "pillow": "12.2.0",
    "pydub": "0.25.1",
    "pymupdf": "1.27.2.3",
    "tqdm": "4.67.3",
    "soundfile": "0.13.1",
    "pytest": "9.1.1",
    "pillow-heif": "1.5.0",
    "audioop-lts": "0.2.2",
}
#: Since v0.8.2 Phase 5C these are the Kokoro engine's own pins (``scripts/tts/engines/kokoro``).
UNCHANGED_KOKORO_PINS = {"kokoro": "0.9.4", "scipy": "1.17.1"}


@pytest.mark.parametrize("name,version", sorted(UNCHANGED_PROJECT_PINS.items()))
def test_phase_eight_changed_no_pre_existing_pin(name, version):
    assert lock_pins.direct_pins()[name] == version


@pytest.mark.parametrize("name,version", sorted(UNCHANGED_KOKORO_PINS.items()))
def test_the_kokoro_engine_keeps_its_original_pins(name, version):
    for platform in ("win32", "darwin"):
        assert lock_pins.engine_versions("kokoro", platform)[name] == version, platform


def test_the_pinned_numpy_satisfies_the_scipy_kokoro_audio_path():
    """scipy 1.17.1 declares numpy>=1.26.4,<2.7 — the overlap is exactly 1.26.4."""
    kokoro = lock_pins.engine_versions("kokoro", "win32")
    assert kokoro["numpy"] == "1.26.4" and kokoro["scipy"] == "1.17.1"


def test_every_requirement_line_is_exactly_pinned(pins):
    """The project rule, re-asserted over the engine's dependencies."""
    for name, (version, _marker) in pins.items():
        assert version, f"{name} has no pinned version"
        assert not re.search(r"[<>~!*]", version), f"{name} pin is not exact: {version}"
