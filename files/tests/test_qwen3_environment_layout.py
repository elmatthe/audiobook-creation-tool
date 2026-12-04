"""v0.7.0 P04A — the candidate nested layout's isolation and identity contract (plan Revision 2 §5.5).

The candidate is ``.venv/engines/qwen3/``: an independent environment held inside the app's own. **It is not
adopted.** These tests prove, with tiny real environments built from the base interpreter (``--without-pip``, about
a tenth of a second each) and with synthetic folders, what ``shared.venv_layout`` must be able to tell: that parent
and child are separate Pythons, that a child never sees the parent's packages or an ambient override, that a child
is only ever recognised at its own final path, built there, from a base interpreter whose identity was recorded and
has not changed, and that the two Qwen3 locations are named exactly.

None of this proves a real Qwen3 installation works nested; that is P04B's native proof. Every environment here is
built in ``tmp_path``. Nothing touches ``.venv`` or ``.venv-qwen3``.
"""

from __future__ import annotations

import os
import sys

import pytest

from shared import venv_layout as vl
from tts import qwen3_runtime as rt
from tts import runtime_support
from tts import qwen3_setup as su

from test_qwen3_runtime import sandbox  # noqa: F401  (the sandbox fixture)
from test_venv_layout_nested import (  # noqa: F401  (v0.9.0 P01-B: moved with the shared tests; nested is a fixture)
    _clean_environ, nested, probe, run_in, site_packages)

# --------------------------------------------------------------------------- #
# Independent prefixes, no package leakage: what the Qwen3 worker and installer remove (the shared prefix and
# identity tests moved to test_venv_layout_nested.py in v0.9.0 P01-B)
# --------------------------------------------------------------------------- #
def test_an_ambient_pythonpath_leaks_the_parent_into_the_child_unless_the_worker_scrubs_it(nested, sandbox):
    """The negative control first: the override really does leak. Then the worker's own environment removes it."""
    root, parent, child = nested
    contaminated = {**_clean_environ(), "PYTHONPATH": str(site_packages(parent)), "VIRTUAL_ENV": str(parent),
                    "PYTHONSTARTUP": str(parent / "startup.py")}
    assert run_in(child, "import parent_only_marker", contaminated).returncode == 0  # it would leak

    scrubbed = rt.worker_environment(base=contaminated)
    for name in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "PYTHONSTARTUP"):
        assert name not in scrubbed
    assert scrubbed["PYTHONNOUSERSITE"] == "1"
    assert run_in(child, "import parent_only_marker", scrubbed).returncode != 0


def test_a_pythonhome_override_is_removed_before_a_child_runs(nested, sandbox):
    root, parent, child = nested
    contaminated = {**_clean_environ(), "PYTHONHOME": str(parent)}
    scrubbed = rt.worker_environment(base=contaminated)
    assert "PYTHONHOME" not in scrubbed
    assert vl.same_path(probe(child, scrubbed)["prefix"], child)


def test_pip_target_and_every_other_pip_override_are_removed_from_the_installer(sandbox, monkeypatch):
    for name, value in (("PIP_TARGET", "C:/elsewhere"), ("PIP_PREFIX", "C:/elsewhere"), ("PIP_USER", "1"),
                        ("PIP_INDEX_URL", "https://example.invalid"), ("PIP_REQUIRE_VIRTUALENV", "0")):
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("PYTHONPATH", "C:/elsewhere")
    env = su.installer_environment()
    ambient = {k for k in env if k.upper().startswith("PIP_")} - {
        "PIP_CONFIG_FILE", "PIP_DISABLE_PIP_VERSION_CHECK", "PIP_NO_INPUT"}
    assert ambient == set()
    assert env["PIP_CONFIG_FILE"] == os.devnull and "PYTHONPATH" not in env


# --------------------------------------------------------------------------- #
# The two Qwen3 locations, exactly
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("present, chosen", [
    ((), vl.ENGINE_QWEN3),
    ((vl.LEGACY_QWEN3,), vl.LEGACY_QWEN3),
    ((vl.NESTED_QWEN3,), vl.NESTED_QWEN3),
    ((vl.LEGACY_QWEN3, vl.NESTED_QWEN3), vl.NESTED_QWEN3),
])
def test_the_two_locations_are_named_exactly_and_the_canonical_one_is_chosen_unless_legacy_is_alone(
        tmp_path, monkeypatch, present, chosen):
    """P04C Stage 2 flipped the path authority to ``.venv/engines/qwen3``; v0.8.2 Phase 5A moves new installs to the
    independent ``.venv-engines/qwen3``, and an earlier engine (nested, else sibling) stays in use until the new one is
    installed to the end."""
    assert vl.LEGACY_QWEN3 == ".venv-qwen3" and vl.NESTED_QWEN3 == ".venv/engines/qwen3"
    assert vl.ENGINE_QWEN3 == ".venv-engines/qwen3"
    monkeypatch.setattr(runtime_support, "repo_root", lambda: tmp_path)
    for relative in present:
        tmp_path.joinpath(*relative.split("/")).mkdir(parents=True)
    assert rt.nested_venv_dir() == tmp_path / ".venv" / "engines" / "qwen3"
    assert rt.legacy_venv_dir() == tmp_path / ".venv-qwen3"
    assert rt.venv_dir() == tmp_path.joinpath(*chosen.split("/"))


@pytest.mark.parametrize("present, legacy, nested", [
    ((), False, False),
    ((".venv-qwen3",), True, False),
    ((".venv/engines/qwen3",), False, True),
    ((".venv-qwen3", ".venv/engines/qwen3"), True, True),
])
def test_legacy_and_nested_are_recognised_without_guessing(tmp_path, present, legacy, nested):
    root = tmp_path / "repo"
    for decoy in (".venv-qwen3-old", ".venv-qwen3.act67-preserved-x", ".venv/engines/qwen3.bak", ".venv/qwen3",
                  ".venv/engines/qwen3-new"):
        root.joinpath(*decoy.split("/")).mkdir(parents=True)
    for relative in present:
        root.joinpath(*relative.split("/")).mkdir(parents=True, exist_ok=True)
    found = vl.qwen3_layouts(root)
    assert (found.legacy is not None, found.nested is not None) == (legacy, nested)
    assert found.both == (legacy and nested)
