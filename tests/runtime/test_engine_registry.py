"""v0.8.2 Phase 5A (OmniVoice placement since 5B) — the engine registry (``src/act/runtime/engines.py``) and every table derived from it.

The app's engine tables used to be parallel literals in seven modules. They are now derived from one explicit list of
:class:`EngineDefinition` objects. These tests pin that the derived tables are exactly the released ones (so nothing a
person sees or a record holds changed), that every consumer really reads the registry rather than a copy, that the
registry stays standard-library only (the first-run setup reaches it before the app's environment exists), and -- on a
disposable list, never the real one -- what adding or removing an engine produces.

v0.9.0 P01-C removed the Qwen3-TTS definition: the released tables below are v0.8.1's without its engine, its two setup
components, its model keys and its environment folder; everything else is exactly as released.
"""

from __future__ import annotations

import ast
import dataclasses
import json
import subprocess
import sys
from pathlib import Path

import pytest
from source_probe import pre_move_id

from act.runtime.bootstrap import optional_engines
from act.runtime import engine_policy
from act.runtime.setup import protocol as proto
import release  # files/dev-tools/release.py since v0.9.0 P04-E (conftest.py puts that folder on sys.path)
from act.runtime.env import venv_layout
from act.features.tts.engines import local_host as local_engine_host
from act.features.tts import voices as voice_registry
from act.runtime import engines as registry

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "src"

# The tables exactly as v0.8.1 released them (literals in their own modules until v0.8.2 Phase 5A), less the Qwen3-TTS
# rows v0.9.0 P01-C removed and the Chatterbox Turbo rows P01-D removed (since then both platforms offer the same three).
RELEASED_ENGINES = ("edge", "kokoro", "omnivoice")
RELEASED_NAMES = {"edge": "Microsoft Edge TTS", "kokoro": "Kokoro", "omnivoice": "OmniVoice"}
RELEASED_COMPONENT_ENGINES = {"kokoro": "kokoro", "omnivoice": "omnivoice"}
RELEASED_LABELS = {"kokoro": "Kokoro", "omnivoice": "OmniVoice — Six Cloned Voices"}
RELEASED_DEFAULTS = {"kokoro": True, "omnivoice": False}
RELEASED_CHOICES = (
    ("kokoro", "Kokoro voices", True,
     "Natural English voices that run on this computer (CPU or GPU)."),
    ("omnivoice", "OmniVoice — Six Cloned Voices", False,
     "Six more cloned voices from a separate engine. Windows with an NVIDIA GPU only. NON-COMMERCIAL: the model "
     "weights are CC-BY-NC and its audio tokenizer has its own licence; the full terms are shown before anything is "
     "downloaded."),
)


# --------------------------------------------------------------------------- #
# The derived tables are exactly the released ones, and every consumer reads them
# --------------------------------------------------------------------------- #
def test_every_derived_table_is_exactly_what_v0_8_1_released():
    t = registry.TABLES
    assert t.engines == RELEASED_ENGINES
    # v0.9.0 P01-E: one roster on every supported platform; no per-engine platform list or macOS table is left.
    assert registry.PLATFORMS == ("win32", "darwin") and not hasattr(t, "macos_engines")
    assert "platforms" not in {f.name for f in dataclasses.fields(registry.EngineDefinition)}
    assert t.names == RELEASED_NAMES and t.component_engines == RELEASED_COMPONENT_ENGINES
    assert t.components == tuple(RELEASED_LABELS) and t.component_labels == RELEASED_LABELS
    assert t.wizard_defaults == RELEASED_DEFAULTS and t.optional_choices == RELEASED_CHOICES
    assert t.component_models == {}  # v0.9.0 P01-C: only the Qwen3 components named a model
    assert t.local_host_names == {"kokoro": "Kokoro"}  # Chatterbox's worker went with it in v0.9.0 P01-D
    # v0.8.2 Phase 5B: OmniVoice has its own uv project and environment too; Phase 5C: Kokoro as well.
    assert t.engine_projects == {"kokoro": "env/projects/kokoro", "omnivoice": "env/projects/omnivoice"}
    # v0.9.0 P02-A: the earlier sibling .venv-omnivoice is no longer an environment folder of the registry (the
    # release still excludes every .venv-* by its prefix rule).
    assert t.environment_folders == {".venv", ".venv-engines"}


def test_every_consumer_holds_the_registry_s_table_not_a_copy_of_its_own():
    t = registry.TABLES
    assert engine_policy.ENGINES == t.engines and not hasattr(engine_policy, "MACOS_ENGINES")
    assert engine_policy.ENGINE_NAMES == t.names and engine_policy.COMPONENT_ENGINES == t.component_engines
    assert voice_registry.BACKENDS == t.engines
    assert proto.COMPONENTS == t.components and proto.LABELS == t.component_labels
    assert proto.WIZARD_DEFAULTS == t.wizard_defaults and not hasattr(proto, "QWEN3_MODEL_KEYS")
    assert optional_engines.WINDOWS_OPTIONAL_CHOICES == t.optional_choices
    assert local_engine_host.ENGINE_NAMES == t.local_host_names
    assert not hasattr(registry, "QWEN3") and registry.get("qwen3") is None
    assert not hasattr(registry, "CHATTERBOX") and registry.get("chatterbox") is None  # v0.9.0 P01-D
    # v0.9.0 P03-C: under env/ (.venv-engines/omnivoice at the top of the app's folder before)
    assert venv_layout.ENGINE_OMNIVOICE == "env/.venv-engines/omnivoice" == registry.OMNIVOICE.environment
    # v0.9.0 P02-A: no earlier place of any engine is named any more -- not Qwen3's three (literal since P01-C), not
    # OmniVoice's nested or sibling one -- so nothing can use, adopt or move them.
    for retired in ("ENGINE_QWEN3", "NESTED_QWEN3", "LEGACY_QWEN3", "RETIRED_QWEN3_ENVIRONMENTS", "NESTED_OMNIVOICE",
                    "LEGACY_OMNIVOICE", "EngineLayouts", "omnivoice_layouts"):
        assert not hasattr(venv_layout, retired), retired
    assert t.environment_folders == frozenset({".venv", ".venv-engines"})
    assert t.environment_folders <= release.EXCLUDED_DIR_NAMES
    assert release.ENGINE_PROJECT_FILES == ("env/projects/kokoro/pyproject.toml",
                                            "env/projects/kokoro/uv.lock",
                                            "env/projects/omnivoice/pyproject.toml",
                                            "env/projects/omnivoice/uv.lock")


_TABLE_NAMES = {
    "act/runtime/engine_policy.py": {"ENGINES", "ENGINE_NAMES", "COMPONENT_ENGINES"},
    "act/features/tts/voices.py": {"BACKENDS"},
    "act/runtime/setup/protocol.py": {"COMPONENTS", "LABELS", "WIZARD_DEFAULTS"},
    "act/runtime/bootstrap/optional_engines.py": {"WINDOWS_OPTIONAL_CHOICES"},
    "act/features/tts/engines/local_host.py": {"ENGINE_NAMES"},
}


@pytest.mark.parametrize("module", sorted(_TABLE_NAMES), ids=pre_move_id)
def test_no_consumer_writes_an_engine_table_as_a_literal_again(module):
    """A parallel literal would drift from the registry the first time an engine changes (AST, not substrings)."""
    tree = ast.parse((SCRIPTS / module).read_text(encoding="utf-8"))
    literal = (ast.Tuple, ast.List, ast.Dict, ast.Set, ast.Constant)
    found = []
    for node in tree.body:
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        else:
            continue
        for target in targets:
            if isinstance(target, ast.Name) and target.id in _TABLE_NAMES[module]:
                found.append(target.id)
                assert not isinstance(node.value, literal), f"{module}: {target.id} is a literal again"
    assert set(found) == _TABLE_NAMES[module]


def test_the_omnivoice_definition_names_files_that_exist():
    """Ported from the Qwen3 definition (removed in v0.9.0 P01-C): OmniVoice is the definition naming every kind of file."""
    o = registry.definition("omnivoice")
    for relative in (o.project + "/pyproject.toml", o.project + "/uv.lock", o.model_manifest):
        assert (REPO / relative).is_file(), relative
    for module in (o.installer, o.worker):
        assert (SCRIPTS / (module.replace(".", "/") + ".py")).is_file(), module
    for retired in ("legacy_environments", "nested_environment", "sibling_environment"):  # v0.9.0 P02-A
        assert not hasattr(o, retired), retired
    assert not (SCRIPTS / "tts" / "engines" / "qwen3").exists(), "the removed engine's project went with it"
    assert not (REPO / "env" / "projects" / "qwen3").exists()
    for nothing in ("nothing", "qwen3"):
        assert registry.get(nothing) is None
        with pytest.raises(KeyError):
            registry.definition(nothing)


def test_the_registry_is_standard_library_only_and_imports_no_app_module():
    base = Path(getattr(sys, "_base_executable", "") or sys.executable)
    probe = (f"import json, sys; sys.path.insert(0, {str(SCRIPTS)!r}); from act.runtime import engines as registry; "
             "print(json.dumps(sorted(sys.modules)))")
    done = subprocess.run([str(base), "-I", "-S", "-c", probe], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    modules = json.loads(done.stdout.strip().splitlines()[-1])
    app = {m for m in modules if m.split(".")[0] == "act"}
    # v0.9.0 P03-A: the one application module it may import is the standard-library-only path authority.
    assert app == {"act", "act.core", "act.core.version", "act.runtime", "act.runtime.engines",
                   "act.runtime.env", "act.runtime.env.env_paths"}
    assert [m for m in modules if m.split(".")[0] not in (*sys.stdlib_module_names, "act", "__main__")] == []


# --------------------------------------------------------------------------- #
# Adding or removing an engine, on a disposable list (the real registry is never changed)
# --------------------------------------------------------------------------- #
DEMO = registry.EngineDefinition(
    key="demo", name="Demo Engine", placement=registry.PLACEMENT_ENGINE,
    project="env/projects/demo", installer="tts.demo_setup", worker="tts.demo_worker",
    components=(registry.Component("demo-voices", "Demo voices", "Demo voices (two voices)", "A test engine.",
                                   model="small"),),
)


def test_adding_an_engine_is_one_definition_and_every_table_follows():
    t = registry.tables(registry.DEFINITIONS + (DEMO,))
    assert t.engines == RELEASED_ENGINES + ("demo",)
    assert t.names["demo"] == "Demo Engine" and t.component_engines["demo-voices"] == "demo"
    assert t.components[-1] == "demo-voices" and t.component_labels["demo-voices"] == "Demo voices"
    assert t.wizard_defaults["demo-voices"] is False and t.component_models["demo-voices"] == "small"
    assert t.optional_choices[-1] == ("demo-voices", "Demo voices (two voices)", False, "A test engine.")
    assert t.engine_projects["demo"] == "env/projects/demo" and DEMO.environment == "env/.venv-engines/demo"
    assert "demo" not in t.local_host_names and t.environment_folders == registry.TABLES.environment_folders
    assert registry.TABLES.engines == RELEASED_ENGINES  # the real registry is untouched


def test_removing_an_engine_is_deleting_its_definition_and_nothing_refers_to_it_any_more():
    """On disposable lists. (Chatterbox Turbo's real removal in v0.9.0 P01-D was exactly this deletion, plus its own
    modules; Kokoro stands in for a local-worker engine here.)"""
    t = registry.tables(d for d in registry.DEFINITIONS if d.key != "kokoro")
    assert "kokoro" not in t.engines and "kokoro" not in t.names and "kokoro" not in t.local_host_names
    assert "kokoro" not in t.components and "kokoro" not in t.component_engines.values()
    assert [c[0] for c in t.optional_choices] == ["omnivoice"]
    assert "kokoro" not in t.engine_projects and ".venv-engines" in t.environment_folders
    without_omnivoice = registry.tables(d for d in registry.DEFINITIONS if d.key != "omnivoice")
    assert without_omnivoice.engine_projects == {"kokoro": "env/projects/kokoro"}
    assert ".venv-omnivoice" not in without_omnivoice.environment_folders
    assert ".venv-engines" in without_omnivoice.environment_folders
    neither = registry.tables(d for d in registry.DEFINITIONS
                              if d.key not in ("kokoro", "omnivoice"))
    assert neither.engine_projects == {} and ".venv-engines" not in neither.environment_folders
    assert registry.TABLES.engines == RELEASED_ENGINES


@pytest.mark.parametrize("change, words", [
    (dict(placement="elsewhere"), "unknown placement"),
    (dict(project=""), "dependency project"),
    (dict(placement=registry.PLACEMENT_BASE), "dependency project"),
    (dict(placement="nested", project=""), "unknown placement"),
])
def test_a_definition_that_contradicts_itself_is_refused(change, words):
    fields = dict(key="demo", name="Demo", placement=registry.PLACEMENT_ENGINE,
                  project="env/projects/demo")
    fields.update(change)
    with pytest.raises(ValueError, match=words):
        registry.EngineDefinition(**fields)


def test_duplicate_engines_or_choices_are_refused():
    with pytest.raises(ValueError, match="engine keys"):
        registry.tables(registry.DEFINITIONS + (registry.OMNIVOICE,))
    twin = registry.EngineDefinition(key="twin", name="Twin",
                                     placement=registry.PLACEMENT_BASE, components=registry.KOKORO.components)
    with pytest.raises(ValueError, match="component ids"):
        registry.tables(registry.DEFINITIONS + (twin,))
