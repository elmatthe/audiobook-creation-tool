"""First-run setup builds the app's own base and nothing else; choosing a voice is not installing it.

Moved here in v0.9.0 P01-D from the Chatterbox setup suite (v0.6.1 Plan 4 Phase 8 and v0.7.0), which was removed with
that engine: these assertions were about the shared bootstrap, with Chatterbox's names among their subjects. The
Chatterbox-only parts (its repair set, health probe and engine repair) went with it.

Nothing here installs anything, downloads weights or touches the working ``.venv``: every step is stubbed.
"""

from __future__ import annotations

import ast
from pathlib import Path

import pytest

from act.runtime.bootstrap import common, base_env, optional_engines, ffmpeg_repair, repair, first_run  # noqa: E402
import subprocess
import source_probe  # noqa: E402

BOOTSTRAP_SRC = source_probe.bootstrap_source()


def _function_source(name: str) -> str:
    tree = ast.parse(BOOTSTRAP_SRC)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
    return ast.get_source_segment(BOOTSTRAP_SRC, fn)


def test_the_kokoro_repair_set_is_unchanged():
    # v0.8.2 Phase 5C: the hand-kept KOKORO_PKGS pins are gone (the Kokoro engine's own lock names the versions); the
    # distributions a Kokoro self-heal reinstalls are unchanged.
    assert not source_probe.bootstrap_defines("KOKORO_PKGS")
    assert optional_engines.KOKORO_DISTS == ("kokoro", "misaki", "soundfile", "scipy")


def test_the_unpinned_predownload_and_warmup_routes_are_gone():
    """They fetched at upstream ``main`` with no review screen; the consented worker replaced them (v0.7.0)."""
    for name in ("predownload_kokoro", "predownload_chatterbox", "warmup_kokoro_pipeline", "warmup_chatterbox"):
        assert not source_probe.bootstrap_defines(name), name
    src = _function_source("run_setup")
    for forbidden in ("snapshot_download", "KPipeline", "from_pretrained", "hf_hub_download"):
        assert forbidden not in src


def test_the_wizard_offers_the_two_choices_in_order_with_the_approved_defaults():
    # v0.8.0 Phase 3: OmniVoice appended last, unchecked. v0.9.0 P01-C removed the two Qwen3 choices and P01-D the
    # Chatterbox Turbo choice (Windows only until then): both platforms now offer the same two.
    for platform in ("win32", "darwin"):
        assert [(c, d) for c, _label, d, _note in optional_engines.optional_choices_for(platform)] == [
            ("kokoro", True), ("omnivoice", False)]


def test_choosing_is_not_installing_the_panel_is_the_only_install_route():
    src = _function_source("run_with_gui")
    assert "OptionalSetupPanel" in src
    assert "run_setup(on_progress, common.LOG)" in src  # the base install takes no voice choice at all
    assert "selection[:] = " in src  # read once on the Tk thread when Begin Setup is pressed


def _isolate_environment(monkeypatch, tmp_path):
    """Point run_setup's environment state at tmp_path, not the real repo.

    ``run_setup`` ends by stamping the environment it just built; with ``VENV_DIR``/``LOGS_DIR`` left at the real
    checkout it would rewrite the developer's ``.venv/.requirements-state.json`` and append to the real setup log
    (PRE-PLAN-6 Phase 1, finding L1b). The shared guard in ``conftest.py`` fails any test that touches production state.
    """
    # v0.9.0 P03-C: the environment is env/.venv of an app folder, whose own runtime data holds the engine lease every
    # setup takes: both are the test's own.
    monkeypatch.setattr(common, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(common, "VENV_DIR", tmp_path / "env" / ".venv")
    monkeypatch.setattr(common, "LOGS_DIR", tmp_path / "logs")


def test_run_setup_builds_the_base_and_starts_nothing_else(monkeypatch, tmp_path):
    _isolate_environment(monkeypatch, tmp_path)
    monkeypatch.setattr(base_env, "find_suitable_python", lambda *a, **k: ["py"])
    monkeypatch.setattr(base_env, "_interp_version_argv", lambda a: (3, 12))
    monkeypatch.setattr(base_env, "preflight_report", lambda *a, **k: {})
    monkeypatch.setattr(repair, "_create_validated_venv", lambda *a, **k: True)
    monkeypatch.setattr(base_env, "reconcile_requirements", lambda *a: (True, ""))
    monkeypatch.setattr(ffmpeg_repair, "ensure_ffmpeg", lambda *a: True)
    # The sentence-data step writes into the real checkout (files/runtime-data/nltk_data), which _isolate_environment
    # does not redirect: on a fresh tree it created that folder and tripped the session's write guard (v0.8.x P1A D3).
    monkeypatch.setattr(first_run, "fetch_sentence_data", lambda log: True)
    monkeypatch.setattr(subprocess, "Popen",
                        lambda *a, **k: pytest.fail("the base setup started a process of its own"))
    steps: list[int] = []
    ok, msg = first_run.run_setup(lambda step, _m: steps.append(step), common.SetupLog())
    assert ok is True and msg == "Setup complete."
    assert steps[-1] == first_run.BASE_SETUP_STEPS


def test_no_local_engine_is_a_base_import():
    """The base launches with no local engine installed; each engine's imports are proved in its own environment."""
    for module in ("chatterbox", "torch", "torchaudio", "transformers", "kokoro", "omnivoice"):
        assert module not in base_env.REQUIRED_IMPORTS, module
    assert "chatterbox" not in base_env._PIP_NAME


def test_the_pre_existing_required_imports_are_untouched():
    for mod in ("edge_tts", "pydub", "fitz", "mutagen", "PIL", "nltk"):
        assert mod in base_env.REQUIRED_IMPORTS


def test_missing_clone_recordings_are_not_a_setup_requirement():
    """A machine may have no reference recordings: it must still set up and launch."""
    assert "Chatterbox-Voice-Uploads" not in BOOTSTRAP_SRC
    assert "Cloned-Voice-Uploads" not in BOOTSTRAP_SRC


def test_the_bootstrap_pins_no_cuda_specific_install():
    for token in ("+cu", "download.pytorch.org", "--extra-index-url"):
        assert token not in BOOTSTRAP_SRC
