"""registry.py — the voice engines ACT knows, in one small explicit list (v0.8.2 Phase 5A).

Each :class:`EngineDefinition` says what an engine *is*: its identity and names, where its Python environment lives, its dependency project, its model manifest, its worker and its installer, and the
optional-setup choices that install it. The app's scattered engine tables are **derived** from this list by
:func:`tables`, never kept as parallel copies:

* ``act.runtime.engine_policy`` -- ``ENGINES``, ``ENGINE_NAMES``, ``COMPONENT_ENGINES``;
* ``act.features.tts.voices.BACKENDS``;
* ``act.runtime.setup.protocol`` -- ``COMPONENTS``, ``LABELS``, ``WIZARD_DEFAULTS``;
* ``act.runtime.bootstrap.optional_engines.WINDOWS_OPTIONAL_CHOICES`` (the first-run wizard's choices, Windows wording);
* ``act.features.tts.engines.local_host.ENGINE_NAMES`` (the engines served by the local worker);
* ``act.runtime.env.venv_layout``'s engine locations and the packager's (``files/dev-tools/release.py``) excluded
  environment folders and required engine projects.

Adding an engine is one :class:`EngineDefinition` here plus its own modules (installer, worker, synthesis); removing
one is deleting its definition (``tests/runtime/test_engine_registry.py`` proves both on a disposable list). The steps
are in ``md-instructions/Briefing.md`` (Developer workflows).

Every registered engine is offered on every supported platform (:data:`PLATFORMS`): v0.9.0 P01-E retired the
per-engine platform list, whose only use was the macOS roster without Chatterbox Turbo (removed in P01-D). What an
engine needs of a computer (an NVIDIA GPU on Windows, Apple Silicon on a Mac) is its own module's check, not a roster.

What this is not: no plugin discovery, no imports of engine modules, no service container, no worker server and no
synthesis. The engine-specific modules keep their own behaviour; this list only names them.

Standard library only and free of every app import: the first-run setup reaches it (through
``act.runtime.engine_policy`` and ``act.runtime.env.venv_layout``) in the base interpreter before the app's environment exists.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable, Optional

from act.runtime.env import env_paths  # where projects and environments are (standard library only, imports nothing back)

#: Where an engine's Python packages live.
PLACEMENT_BASE = "base"  # in the app's own environment ``env/.venv`` (Edge; Kokoro until 5C)
#: Its own uv project and environment at ``env/.venv-engines/<key>`` (``.venv-engines/<key>`` until v0.9.0 P03-C;
#: OmniVoice 5B, Kokoro 5C; Qwen3-TTS from 5A until
#: v0.9.0 P01-C and Chatterbox Turbo from 5D until v0.9.0 P01-D removed them).
#: (v0.7.0-v0.8.1 also had a "nested" placement, ``.venv/engines/<key>``, and the first v0.8.0 builds a sibling
#: ``.venv-<key>``; v0.8.2 Phase 6 retired the placement and v0.9.0 P02-A every recognition of those earlier places.)
PLACEMENT_ENGINE = "engine"
PLACEMENTS = (PLACEMENT_BASE, PLACEMENT_ENGINE)

#: The folder every independent engine environment is a child of (approved A1, owner 2026-11-27), repo-relative:
#: ``env/.venv-engines`` since v0.9.0 P03-C.
ENGINE_ENVS_DIR = env_paths.ENGINE_ENVS
#: The app's own environment, repo-relative (``env/.venv`` since v0.9.0 P03-C; the application root's ``.venv`` before).
BASE_ENV_DIR = env_paths.BASE_ENV

WINDOWS = "win32"
MACOS = "darwin"
#: The platforms the app supports; every registered engine is offered on each (its uv project is locked for each).
PLATFORMS = (WINDOWS, MACOS)


@dataclass(frozen=True)
class Component:
    """One optional-setup choice: what the first-run window and Install & Continue offer."""

    id: str
    label: str  # the protocol's name for it
    choice_label: str  # the first-run window's line
    choice_note: str  # the first-run window's note (Windows wording)
    default: bool = False  # owner-approved first-run default (Q15)
    model: str = ""  # the engine model it installs, when the engine has several


@dataclass(frozen=True)
class EngineDefinition:
    key: str
    name: str  # what a person reads
    placement: str
    components: tuple[Component, ...] = ()
    short_name: str = ""  # the local worker's shorter name, where it differs
    project: str = ""  # repo-relative folder of its uv project (``pyproject.toml`` + ``uv.lock``), engine placement
    model_manifest: str = ""  # repo-relative model integrity manifest, when it has one of its own
    installer: str = ""  # the module that provisions it
    worker: str = ""  # the module its worker process runs
    local_host: bool = False  # served by ``act.features.tts.engines.local_host`` (a worker: Kokoro since 5C)

    def __post_init__(self) -> None:
        if self.placement not in PLACEMENTS:
            raise ValueError(f"{self.key}: unknown placement {self.placement!r}")
        if (self.placement == PLACEMENT_ENGINE) != bool(self.project):
            raise ValueError(f"{self.key}: a dependency project is named exactly when the engine has its own uv "
                             "environment")

    @property
    def environment(self) -> str:
        """Repo-relative folder of the environment new installs use, or ``""`` (the base environment)."""
        if self.placement == PLACEMENT_ENGINE:
            return f"{ENGINE_ENVS_DIR}/{self.key}"
        return ""


# --------------------------------------------------------------------------------------------------------------------
#  The engines, in registry order (the order of voice_registry.BACKENDS and of the first-run choices)
# --------------------------------------------------------------------------------------------------------------------
EDGE = EngineDefinition(
    key="edge", name="Microsoft Edge TTS", placement=PLACEMENT_BASE,
)
KOKORO = EngineDefinition(
    key="kokoro", name="Kokoro", placement=PLACEMENT_ENGINE, local_host=True,
    project=env_paths.engine_project_relative("kokoro"), installer="act.runtime.env.kokoro_env", worker="act.features.tts.engines.local_worker",
    components=(Component("kokoro", "Kokoro", "Kokoro voices",
                          "Natural English voices that run on this computer (CPU or GPU).", default=True),),
)
OMNIVOICE = EngineDefinition(
    key="omnivoice", name="OmniVoice", placement=PLACEMENT_ENGINE,
    project=env_paths.engine_project_relative("omnivoice"),
    model_manifest="src/act/features/tts/engines/omnivoice/manifest.json", installer="act.features.tts.engines.omnivoice.setup",
    worker="act.features.tts.engines.omnivoice.worker",
    components=(Component("omnivoice", "OmniVoice — Six Cloned Voices", "OmniVoice — Six Cloned Voices",
                          "Six more cloned voices from a separate engine. Windows with an NVIDIA GPU only. "
                          "NON-COMMERCIAL: the model weights are CC-BY-NC and its audio tokenizer has its own "
                          "licence; the full terms are shown before anything is downloaded."),),
)

#: Chatterbox Turbo (v0.6.1-v0.8.2) was removed in v0.9.0 P01-D and Qwen3-TTS in P01-C: their keys survive only in
#: ``act.runtime.engine_policy.RETIRED_ENGINE_NAMES``, so a request naming one is refused, never substituted.
DEFINITIONS: tuple[EngineDefinition, ...] = (EDGE, KOKORO, OMNIVOICE)


# --------------------------------------------------------------------------------------------------------------------
#  The tables every consumer derives from the list
# --------------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Tables:
    engines: tuple[str, ...]
    names: dict
    components: tuple[str, ...]
    component_engines: dict
    component_labels: dict
    component_models: dict
    wizard_defaults: dict
    optional_choices: tuple
    local_host_names: dict
    engine_projects: dict
    environment_folders: frozenset = field(default_factory=frozenset)


def tables(definitions: Iterable[EngineDefinition] = DEFINITIONS) -> Tables:
    """Everything the app's engine tables hold, derived from *definitions* (default: the registry). A disposable list
    gives the tables an added or removed engine would produce, without touching any consumer."""
    defs = tuple(definitions)
    keys = [d.key for d in defs]
    if len(set(keys)) != len(keys):
        raise ValueError("engine keys must be unique")
    components = [(d, c) for d in defs for c in d.components]
    ids = [c.id for _, c in components]
    if len(set(ids)) != len(ids):
        raise ValueError("component ids must be unique")
    # Folder *names* (``.venv``, ``.venv-engines``), which the release refuses wherever they appear: the base
    # environment's own, and the parent folder of each engine's environment.
    folders = {env_paths.BASE_ENV_NAME}
    for d in defs:
        if d.environment:
            folders.add(d.environment.rsplit("/", 2)[-2])
    return Tables(
        engines=tuple(keys),
        names={d.key: d.name for d in defs},
        components=tuple(ids),
        component_engines={c.id: d.key for d, c in components},
        component_labels={c.id: c.label for _, c in components},
        component_models={c.id: c.model for _, c in components if c.model},
        wizard_defaults={c.id: c.default for _, c in components},
        optional_choices=tuple((c.id, c.choice_label, c.default, c.choice_note) for _, c in components),
        local_host_names={d.key: d.short_name or d.name for d in defs if d.local_host},
        engine_projects={d.key: d.project for d in defs if d.placement == PLACEMENT_ENGINE},
        environment_folders=frozenset(folders),
    )


TABLES = tables()


def definition(key: str) -> EngineDefinition:
    for item in DEFINITIONS:
        if item.key == key:
            return item
    raise KeyError(key)


def get(key: str) -> Optional[EngineDefinition]:
    try:
        return definition(key)
    except KeyError:
        return None
