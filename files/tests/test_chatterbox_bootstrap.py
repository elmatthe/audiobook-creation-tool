"""v0.6.1 Plan 4 Phase 8 — Chatterbox setup/self-heal inside the existing bootstrap.

Chatterbox follows the Kokoro shape already in ``shared/bootstrap.py`` rather than
growing a second setup system: a package list, a subprocess health probe, an
in-venv repair install, a warm-up and a weights pre-download gated by a first-run
checkbox. The model is ~3.86 GiB, so unlike Kokoro that checkbox is **opt-in**.

Nothing here installs anything, downloads weights or touches the working ``.venv``:
the subprocess seams are stubbed and only their arguments are asserted.
"""

from __future__ import annotations

import ast
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from shared import bootstrap  # noqa: E402
from conftest import stand_in_for_setups_python_children  # noqa: E402  (v0.8.x P5-C: setup's child seam)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BOOTSTRAP_SRC = Path(bootstrap.__file__).read_text(encoding="utf-8")


@pytest.fixture
def recorded_runs(monkeypatch):
    """Capture every subprocess.run the bootstrap would make."""
    runs: list[list[str]] = []

    def fake_run(cmd, *a, **k):
        runs.append(list(cmd))
        return SimpleNamespace(returncode=0, stdout="OK", stderr="")

    def fake_install(names, log):
        # v0.7.0: the one package installer; v0.8.2 Phase 4: a targeted locked uv sync (``repair_base_packages``),
        # recorded in its place in the sequence.
        runs.append(["<repair_base_packages>", *names])
        return True

    stand_in_for_setups_python_children(monkeypatch, fake_run)
    monkeypatch.setattr(bootstrap, "repair_base_packages", fake_install)
    return runs


# --------------------------------------------------------------------------- #
# The pinned repair set
# --------------------------------------------------------------------------- #
# v0.8.2 Phase 5D: the hand-kept CHATTERBOX_PKGS pins are gone -- the Chatterbox engine's own lock
# (scripts/tts/engines/chatterbox) names the versions and its environment is .venv-engines/chatterbox; what a repair
# reinstalls is the distributions (shared.chatterbox_env.REPAIR_DISTS). test_chatterbox_env.py holds the repair itself.
def _engine_locked() -> dict:
    import tomllib

    locked: dict[str, set] = {}
    lock = REPO_ROOT / "scripts" / "tts" / "engines" / "chatterbox" / "uv.lock"
    for package in tomllib.loads(lock.read_text(encoding="utf-8"))["package"]:
        locked.setdefault(package["name"], set()).add(package.get("version"))
    return locked


def test_the_chatterbox_repair_set_names_the_engine_its_watermarker_and_setuptools():
    from shared import chatterbox_env

    assert not hasattr(bootstrap, "CHATTERBOX_PKGS")
    assert bootstrap.CHATTERBOX_DISTS == chatterbox_env.REPAIR_DISTS == ("chatterbox-tts", "resemble-perth",
                                                                         "setuptools")


def test_the_engine_lock_pins_the_proven_release_and_the_setuptools_compatibility_pin():
    """Without setuptools 80.9.0, PerTh cannot import pkg_resources and the model cannot build."""
    locked = _engine_locked()
    assert locked["chatterbox-tts"] == {"0.1.7"} and locked["setuptools"] == {"80.9.0"}
    assert locked["resemble-perth"] == {"1.0.1"}


def test_the_engine_lock_matches_what_the_engine_project_pins_for_the_repair_set():
    import tomllib

    project = tomllib.loads((REPO_ROOT / "scripts" / "tts" / "engines" / "chatterbox" / "pyproject.toml")
                            .read_text(encoding="utf-8"))
    pinned = dict(spec.split(";", 1)[0].strip().split("==", 1) for spec in project["project"]["dependencies"])
    locked = _engine_locked()
    for name in bootstrap.CHATTERBOX_DISTS:
        assert locked[name] == {pinned[name]}, name


def test_the_kokoro_repair_set_is_unchanged():
    # v0.8.2 Phase 5C: the hand-kept KOKORO_PKGS pins are gone (the Kokoro engine's own lock names the versions); the
    # distributions a Kokoro self-heal reinstalls are unchanged.
    assert not hasattr(bootstrap, "KOKORO_PKGS")
    assert bootstrap.KOKORO_DISTS == ("kokoro", "misaki", "soundfile", "scipy")


# --------------------------------------------------------------------------- #
# The health probe
# --------------------------------------------------------------------------- #
def test_the_health_probe_runs_in_a_subprocess_against_the_venv(recorded_runs, tmp_path):
    venv_py = tmp_path / "python.exe"
    bootstrap.chatterbox_is_healthy(venv_py)
    assert recorded_runs, "the probe must not evaluate the package in this process"
    assert recorded_runs[0][0] == str(venv_py)


def test_the_health_probe_checks_the_exact_shipped_module_and_class(recorded_runs, tmp_path):
    bootstrap.chatterbox_is_healthy(tmp_path / "python.exe")
    script = recorded_runs[0][-1]
    assert "chatterbox.tts_turbo" in script
    assert "ChatterboxTurboTTS" in script


def test_the_health_probe_never_imports_the_unexported_root_symbol(recorded_runs, tmp_path):
    """``from chatterbox import ChatterboxTurboTTS`` fails against the 0.1.7 wheel."""
    bootstrap.chatterbox_is_healthy(tmp_path / "python.exe")
    script = recorded_runs[0][-1]
    assert "from chatterbox import ChatterboxTurboTTS" not in script


def test_the_health_probe_downloads_no_weights_and_builds_no_model(recorded_runs, tmp_path):
    bootstrap.chatterbox_is_healthy(tmp_path / "python.exe")
    script = recorded_runs[0][-1]
    for token in ("from_pretrained", "from_local", "snapshot_download", "ChatterboxTurboTTS("):
        assert token not in script, f"the probe would load weights via {token!r}"


def test_a_healthy_probe_reports_ok(monkeypatch, tmp_path):
    stand_in_for_setups_python_children(monkeypatch, lambda *a, **k: SimpleNamespace(
        returncode=0, stdout="OK\n", stderr=""))
    ok, reason = bootstrap.chatterbox_is_healthy(tmp_path / "python.exe")
    assert ok is True and reason == "ok"


def test_a_missing_package_reports_truthfully(monkeypatch, tmp_path):
    stand_in_for_setups_python_children(monkeypatch, lambda *a, **k: SimpleNamespace(
        returncode=1, stdout="MISSING:chatterbox\n", stderr=""))
    ok, reason = bootstrap.chatterbox_is_healthy(tmp_path / "python.exe")
    assert ok is False and "chatterbox" in reason


def test_a_broken_class_import_reports_truthfully(monkeypatch, tmp_path):
    stand_in_for_setups_python_children(monkeypatch, lambda *a, **k: SimpleNamespace(
        returncode=1, stdout="BROKEN:ChatterboxTurboTTS\n", stderr=""))
    ok, reason = bootstrap.chatterbox_is_healthy(tmp_path / "python.exe")
    assert ok is False and "ChatterboxTurboTTS" in reason


def test_a_crashed_probe_is_reported_rather_than_swallowed(monkeypatch, tmp_path):
    def boom(*a, **k):
        raise OSError("no such interpreter")

    stand_in_for_setups_python_children(monkeypatch, boom)
    ok, reason = bootstrap.chatterbox_is_healthy(tmp_path / "python.exe")
    assert ok is False and "probe failed" in reason


# --------------------------------------------------------------------------- #
# The self-heal install
# --------------------------------------------------------------------------- #
def test_the_repair_rebuilds_the_engine_environment_never_the_base(recorded_runs, monkeypatch, tmp_path):
    """v0.8.2 Phase 5D: the repair is the Chatterbox environment's offline rebuild (the repair set reinstalled, then
    the proof in its own interpreter); the base .venv is never synced for it."""
    from shared import chatterbox_env

    builds = []
    monkeypatch.setattr(chatterbox_env, "build", lambda root, run, **k: builds.append(k) or chatterbox_env.Result(
        True, "ready"))
    assert bootstrap.ensure_chatterbox_installed(tmp_path / "python.exe", lambda _m: None) is True
    assert recorded_runs == [], "nothing ran against the base environment"
    (build,) = builds
    assert build["reinstall"] == chatterbox_env.REPAIR_DISTS and build["prove"] is bootstrap.prove_chatterbox_dependencies


def test_a_failed_repair_returns_false(monkeypatch, tmp_path):
    from shared import chatterbox_env

    probes = []
    monkeypatch.setattr(chatterbox_env, "build", lambda *a, **k: chatterbox_env.Result(False, "uv could not install"))
    stand_in_for_setups_python_children(monkeypatch, lambda *a, **k: probes.append(a) or SimpleNamespace(
        returncode=0, stdout="OK", stderr=""))
    assert bootstrap.ensure_chatterbox_installed(tmp_path / "python.exe", lambda _m: None) is False
    assert probes == [], "a failed install is not followed by a health claim"


# --------------------------------------------------------------------------- #
# v0.7.0: first-run setup never downloads a model; the four choices go through the consented panel
# --------------------------------------------------------------------------- #
def test_the_unpinned_predownload_and_warmup_routes_are_gone():
    """They fetched at upstream ``main`` with no review screen; the consented worker replaced them."""
    for name in ("predownload_kokoro", "predownload_chatterbox", "warmup_kokoro_pipeline", "warmup_chatterbox"):
        assert not hasattr(bootstrap, name), name
    tree = ast.parse(BOOTSTRAP_SRC)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_setup")
    src = ast.get_source_segment(BOOTSTRAP_SRC, fn)
    for forbidden in ("snapshot_download", "KPipeline", "from_pretrained", "hf_hub_download"):
        assert forbidden not in src


def test_the_wizard_offers_the_three_choices_in_order_with_the_approved_defaults():
    # v0.8.0 Phase 3: OmniVoice appended last, unchecked; the earlier choices keep their order and defaults
    # (Windows). macOS P4C: a Mac offers Kokoro and OmniVoice only, no Chatterbox choice. v0.9.0 P01-C: the two
    # Qwen3 choices (between Chatterbox and OmniVoice) were removed with that engine.
    assert [(c, d) for c, _label, d, _note in bootstrap.optional_choices_for("win32")] == [
        ("kokoro", True), ("chatterbox", False), ("omnivoice", False)]
    assert [(c, d) for c, _label, d, _note in bootstrap.optional_choices_for("darwin")] == [
        ("kokoro", True), ("omnivoice", False)]


def test_choosing_is_not_installing_the_panel_is_the_only_install_route():
    tree = ast.parse(BOOTSTRAP_SRC)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "run_with_gui")
    src = ast.get_source_segment(BOOTSTRAP_SRC, fn)
    assert "OptionalSetupPanel" in src
    assert "run_setup(on_progress, LOG)" in src  # the base install takes no voice choice at all
    assert "selection[:] = " in src  # read once on the Tk thread when Begin Setup is pressed


def _isolate_environment(monkeypatch, tmp_path):
    """Point run_setup's environment state at tmp_path, not the real repo.

    ``run_setup`` ends by stamping the environment it just built. These tests
    stub every install *step* but left ``VENV_DIR``/``LOGS_DIR`` pointing at the
    real checkout, so each run rewrote the developer's real
    ``.venv/.requirements-state.json`` and appended to the real setup log —
    traced mechanically in PRE-PLAN-6 Phase 1 (finding L1b). The shared guard in
    ``conftest.py`` now fails any test that touches production state.
    """
    monkeypatch.setattr(bootstrap, "VENV_DIR", tmp_path / ".venv")
    monkeypatch.setattr(bootstrap, "LOGS_DIR", tmp_path / "logs")


def test_run_setup_builds_the_base_and_starts_nothing_else(monkeypatch, tmp_path):
    _isolate_environment(monkeypatch, tmp_path)
    monkeypatch.setattr(bootstrap, "find_suitable_python", lambda *a, **k: ["py"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda a: (3, 12))
    monkeypatch.setattr(bootstrap, "preflight_report", lambda *a, **k: {})
    monkeypatch.setattr(bootstrap, "_create_validated_venv", lambda *a, **k: True)
    monkeypatch.setattr(bootstrap, "reconcile_requirements", lambda *a: (True, ""))
    monkeypatch.setattr(bootstrap, "ensure_ffmpeg", lambda *a: True)
    # The sentence-data step writes into the real checkout (files/runtime-data/nltk_data), which _isolate_environment
    # does not redirect: on a fresh tree it created that folder and tripped the session's write guard (v0.8.x P1A D3).
    monkeypatch.setattr(bootstrap, "fetch_sentence_data", lambda log: True)
    monkeypatch.setattr(bootstrap.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("the base setup started a process of its own"))
    steps: list[int] = []
    ok, msg = bootstrap.run_setup(lambda step, _m: steps.append(step), bootstrap.SetupLog())
    assert ok is True and msg == "Setup complete."
    assert steps[-1] == bootstrap.BASE_SETUP_STEPS


# --------------------------------------------------------------------------- #
# Required imports and startup safety
# --------------------------------------------------------------------------- #
def test_chatterbox_is_no_base_import_since_it_has_its_own_environment():
    """v0.8.2 Phase 5D: the base launches with no local engine installed; the Chatterbox import is proved in
    .venv-engines/chatterbox (``prove_chatterbox_dependencies``), never required of the base."""
    for module in ("chatterbox", "torch", "torchaudio", "transformers", "kokoro"):
        assert module not in bootstrap.REQUIRED_IMPORTS, module
    assert "chatterbox" not in bootstrap._PIP_NAME


def test_the_pre_existing_required_imports_are_untouched():
    for mod in ("edge_tts", "pydub", "fitz", "mutagen", "PIL", "nltk"):
        assert mod in bootstrap.REQUIRED_IMPORTS


def test_missing_local_recordings_are_not_a_setup_requirement():
    """A machine may have the package and no references — it must still launch."""
    assert "Chatterbox-Voice-Uploads" not in BOOTSTRAP_SRC
    assert "Cloned-Voice-Uploads" not in BOOTSTRAP_SRC


def test_the_launch_fast_path_still_only_health_checks_kokoro(monkeypatch):
    """The Chatterbox probe imports torch; it must not run on every launch."""
    tree = ast.parse(BOOTSTRAP_SRC)
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
              and n.name == "_launch_with_kokoro_healthcheck")
    src = ast.get_source_segment(BOOTSTRAP_SRC, fn)
    assert "chatterbox_is_healthy" not in src


def test_the_bootstrap_pins_no_cuda_specific_install():
    for token in ("+cu", "download.pytorch.org", "--extra-index-url"):
        assert token not in BOOTSTRAP_SRC
