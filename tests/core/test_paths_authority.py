"""v0.9.0 P05-A: one authority for the application's own places (``act.core.paths``).

``files/``, ``files/runtime-data`` (logs, models, the Hugging Face cache, settings), ``files/bin`` and
``files/config/config.toml`` are spelled once, in ``act.core.paths``. Until P05-A the bootstrap, the FFmpeg health and
portable modules, the launcher, Kokoro's synthesis, the setup probes, the model records, the engine records and locks,
the asset stores, maintenance, the setup exchange and the long-path probe each re-spelled them. What is held here:

* the authority still imports alone, with the standard library only, as the bootstrap and the pre-venv planning need;
* every former re-spelling now answers exactly what the authority answers, for this copy and for another root;
* the modules tests relocate by replacing a module attribute (``bootstrap.RESOURCES_DIR``, ``ffmpeg_health.BIN_DIR``
  ...) still carry those attributes, equal to the authority's;
* no application module spells one of these places as a path literal again.
"""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from pathlib import Path

import pytest

import source_probe
from act.core import config, paths

REPO = Path(__file__).resolve().parents[2]
AUTHORITY = REPO / "src" / "act" / "core" / "paths.py"


def test_the_authority_imports_alone_with_the_standard_library_only(tmp_path):
    """Loaded from its file by an isolated interpreter with no site-packages and nothing of the app on the path."""
    program = (
        "import importlib.util, json, sys\n"
        "before = set(sys.modules)\n"
        "spec = importlib.util.spec_from_file_location('paths', sys.argv[1])\n"
        "module = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(module)\n"
        "added = sorted({name.split('.')[0] for name in set(sys.modules) - before} - {'paths'})\n"
        "print(json.dumps({'foreign': [n for n in added if n not in sys.stdlib_module_names],\n"
        "                  'hub': module.hf_hub_dir('R').as_posix()}))\n"
    )
    done = subprocess.run([sys.executable, "-I", "-S", "-B", "-c", program, str(AUTHORITY)],
                          capture_output=True, text=True, cwd=tmp_path, timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout) == {"foreign": [], "hub": "R/files/runtime-data/models/huggingface/hub"}


def test_the_authority_imports_nothing_of_the_application():
    tree = ast.parse(AUTHORITY.read_text(encoding="utf-8"))
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    assert imported == {"__future__", "os", "pathlib"}


def test_the_places_are_unchanged_for_this_copy():
    """Behaviour preserved: the same folders as before the consolidation, below the repository root."""
    root = paths.REPO_ROOT
    assert paths.ACT_DIR == root / "src" / "act" and paths.SOURCE_ROOT == root / "src"
    assert {name: getattr(paths, name) for name in ("FILES_RELATIVE", "RUNTIME_DATA_RELATIVE", "LOGS_RELATIVE",
                                                     "MODELS_RELATIVE", "BIN_RELATIVE", "SETTINGS_RELATIVE",
                                                     "CONFIG_DIR_RELATIVE", "CONFIG_RELATIVE")} == {
        "FILES_RELATIVE": "files", "RUNTIME_DATA_RELATIVE": "files/runtime-data",
        "LOGS_RELATIVE": "files/runtime-data/logs", "MODELS_RELATIVE": "files/runtime-data/models",
        "BIN_RELATIVE": "files/bin", "SETTINGS_RELATIVE": "files/runtime-data/settings.json",
        "CONFIG_DIR_RELATIVE": "files/config", "CONFIG_RELATIVE": "files/config/config.toml"}
    # (the suite's conftest relocates LOGS_DIR and the settings file for every test, so those two are read from the
    # module's own source of truth rather than from the live attributes)
    for name, relative in (("FILES_DIR", "files"), ("RESOURCES_DIR", "files/runtime-data"), ("BIN_DIR", "files/bin"),
                           ("CONFIG_FILE", "files/config/config.toml")):
        assert getattr(paths, name) == paths.under(root, relative) == root.joinpath(*relative.split("/")), name
    assert paths.hf_cache_dir() == root / "files" / "runtime-data" / "models" / "huggingface"
    assert paths.hf_hub_dir() == paths.hf_cache_dir() / "hub"
    assert config.CONFIG_RELATIVE == paths.CONFIG_RELATIVE == "files/config/config.toml"
    assert paths.RUNTIME_DATA_PARTS == ("files", "runtime-data")


def test_every_former_re_spelling_answers_what_the_authority_answers(tmp_path):
    from act.features.tts.engines.omnivoice import runtime as ov
    from act.media.ffmpeg import health as ffmpeg_health
    from act.media.ffmpeg import portable as ffmpeg_portable
    from act.runtime.assets import nltk_store, spacy_store
    from act.runtime.bootstrap import bootstrap
    from act.runtime.env import engine_env, kokoro_env, leases
    from act.runtime.maintenance import cleanup_state, maintenance
    from act.runtime.setup import health as setup_health
    from act.runtime.setup import model_assets, protocol

    # the module attributes tests relocate an installation by: still there, equal to the authority's
    for module in (bootstrap, ffmpeg_health, ffmpeg_portable):
        for name in ("REPO_ROOT", "FILES_DIR", "RESOURCES_DIR", "BIN_DIR"):
            assert getattr(module, name) == getattr(paths, name), (module.__name__, name)
    assert bootstrap.LOGS_DIR == paths.LOGS_DIR and bootstrap.LAUNCHER == paths.ACT_DIR / "__main__.py"

    # another installation's places, through each module's own root parameter
    root = tmp_path / "Another Copy"
    data = root / "files" / "runtime-data"
    assert paths.runtime_data_dir(root) == data and paths.models_dir(root) == data / "models"
    assert leases.setup_lock_dir(root) == data / "locks"
    assert leases.omnivoice_runtime_dir(root) == data / "omnivoice"
    assert engine_env.ownership_record_path(root, "kokoro") == data / "kokoro" / engine_env.OWNERSHIP_NAME
    assert kokoro_env.runtime_dir(root) == data / "kokoro"
    assert nltk_store.data_dir(root) == data / "nltk_data"
    assert nltk_store.folder_text("/") == "files/runtime-data/nltk_data"
    assert spacy_store.store_dir(root) == data / "models" / "spacy"
    env = setup_health.probe_environment(root)
    assert (env["HF_HOME"], env["HUGGINGFACE_HUB_CACHE"]) == (str(data / "models" / "huggingface"),
                                                              str(data / "models" / "huggingface" / "hub"))
    assert cleanup_state.STATE_DIR_PARTS == ("files", "runtime-data", "maintenance")
    assert protocol.EXCHANGE_DIR == ("files", "runtime-data", "optional-setup")

    # this copy's, through the seams that stand for its root
    assert model_assets.hf_hub_root() == paths.hf_hub_dir()
    assert model_assets.record_dir() == paths.RESOURCES_DIR / "models" / "verified"
    assert ov.runtime_dir() == paths.RESOURCES_DIR / "omnivoice"

    # Clear Downloaded Data's closed catalog and its protected places, as the user sees them
    assert [a.relative_target for a in maintenance.CATALOG] == [
        "env/.venv", "files/bin", "files/runtime-data/models", "files/runtime-data/logs"]
    assert {"files/runtime-data/settings.json", "files/config", "config.toml"} <= set(maintenance.PROTECTED_RELATIVE)


def test_the_hugging_face_cache_is_pointed_at_the_same_place_by_the_bootstrap_and_the_launcher(monkeypatch):
    """Both redirect ``HF_HOME`` before any model import (the bootstrap for the GUI it starts, the launcher when it is
    started directly); both name the authority's folder and its hub."""
    from act.runtime.bootstrap import bootstrap

    created = []
    monkeypatch.setattr(Path, "mkdir", lambda self, *a, **k: created.append(self))
    monkeypatch.delenv("HF_HOME", raising=False)
    monkeypatch.delenv("HUGGINGFACE_HUB_CACHE", raising=False)
    assert bootstrap._configure_hf_cache() == paths.hf_cache_dir()
    assert (bootstrap.os.environ["HF_HOME"], bootstrap.os.environ["HUGGINGFACE_HUB_CACHE"]) == (
        str(paths.hf_cache_dir()), str(paths.hf_hub_dir()))
    assert created == [paths.hf_cache_dir()]


@pytest.mark.parametrize("home_has_downloads", [True, False])
def test_the_default_output_base_follows_the_one_downloads_rule(tmp_path, home_has_downloads):
    home = tmp_path / "home"
    (home / "Downloads").mkdir(parents=True) if home_has_downloads else home.mkdir()
    expected = (home / "Downloads" if home_has_downloads else home) / config.OUTPUT_BASE_FOLDER_NAME
    assert paths.downloads_dir(home) / config.OUTPUT_BASE_FOLDER_NAME == expected
    assert config.default_output_base(home) == expected
    assert not (home / "Downloads" / config.OUTPUT_BASE_FOLDER_NAME).exists(), "computed, never created"


def test_no_application_module_spells_these_places_again():
    """No second, separately editable source of these places (messages, comments and docstrings may describe them)."""
    names = {"runtime-data", "files/runtime-data", "files/bin", "files/config", "files/config/config.toml",
             "files/runtime-data/logs", "files/runtime-data/models", "files/runtime-data/settings.json"}
    spelling = {}
    for path in source_probe.application_python_files():
        found = {node.value for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                 if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value in names}
        if found:
            spelling[path.relative_to(REPO).as_posix()] = found
    assert spelling == {}, spelling
