"""Structural assertions about production code, stated as AST rather than text.

**Why this exists.** A guard written as ``source[source.index("def f("):
source.index("def g(")]`` is not a statement about ``f``; it is a statement
about the order two ``def`` lines happen to appear in the file. Move a function,
rename its neighbour, or mention its name in a docstring, and the slice silently
starts describing something else — usually while still passing, which is worse
than failing. This repository has been bitten by both halves of that: a Phase-5
reordering left one such test slicing an unrelated function, and another failed
only because a *comment* mentioned the symbol it forbade.

So the standing rule is **AST, never substring slicing**, and the helpers a
structural test actually needs live here once instead of being re-invented, half
right, in each module.

Every function here takes a parsed module and answers a question about the code
itself: what a function calls, in what order, with what literal arguments, and
what is reachable from where.
"""

from __future__ import annotations

import ast
import functools
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
UNIVERSAL = REPO_ROOT / "src"
# The old whole-tree guards covered these files, which are not application source. They are developer tools in
# files/dev-tools/: the packager and the voice-sample tool since v0.9.0 P04-E (scripts/shared/ and scripts/tts/ before),
# the QA corpus since P04-F1 (scripts/tts/ before).
RETAINED_SCRIPT_SOURCES = (
    REPO_ROOT / "files/dev-tools/release.py",
    REPO_ROOT / "files/dev-tools/generate_voice_samples.py",
    REPO_ROOT / "files/dev-tools/quality_corpus.py",
)
#: Each retained source's id, relative to the old scripts/ root, wherever it lives now: guard ids stay what they were.
_RETAINED_IDS = {
    REPO_ROOT / "files/dev-tools/release.py": "shared/release.py",
    REPO_ROOT / "files/dev-tools/generate_voice_samples.py": "tts/generate_voice_samples.py",
    REPO_ROOT / "files/dev-tools/quality_corpus.py": "tts/quality_corpus.py",
}


def retained_source_id(path: Path) -> str:
    """The pre-move id of one of :data:`RETAINED_SCRIPT_SOURCES` (``shared/release.py``); KeyError for any other path."""
    return _RETAINED_IDS[Path(path)]

#: The application's packages: an explicit, authoritative registry. ``scripts/`` also holds the verification gate and
#: developer-local files (untracked helper packages included), which are not application source, so nothing is discovered
#: on disk. A new production top-level package must be added here on purpose; ``test_application_source_boundary`` fails
#: while a tracked top-level folder of ``scripts/`` is missing from this tuple.
APPLICATION_PACKAGES = ("shared", "tts", "mp3", "m4b", "artwork")


def application_packages(root: Path = UNIVERSAL) -> list[str]:
    """The registered application packages (``root`` is accepted for call compatibility; nothing is read from disk)."""
    return list(APPLICATION_PACKAGES)


def application_python_files(root: Path = UNIVERSAL) -> list[Path]:
    """``launcher.py`` plus every ``*.py`` under the application packages (nested packages included), sorted.

    Exactly the tree the whole-tree production guards covered before the packages were lifted one level up (checkpoint B1):
    it excludes untracked machine-local scripts and packages and any stray top-level file, so a guard over it
    gives the same answer on every machine. Application modules stay fully covered: a syntax error or a forbidden call in
    ``launcher.py`` or anywhere under a package still reaches the guard.

    ``scripts/`` only: during the v0.9.0 P04 transition the application's Python source is both trees, which
    :func:`production_python_files` gives.
    """
    if root.name == "src":
        return package_python_files(root)
    files = [root / "launcher.py"]
    for package in application_packages(root):
        files.extend(root.joinpath(package).rglob("*.py"))
    return sorted(p for p in files if p.is_file() and "__pycache__" not in p.parts)


# --------------------------------------------------------------------------- #
# The package tree (v0.9.0 P04-A): src/act, the future one import root
# --------------------------------------------------------------------------- #
#: The package import root. ``src/`` holds the one package ``act`` and nothing else; everything under ``src/act`` is
#: production source (machine-local helpers never live there), so the package is read whole rather than by a registry,
#: and a module nobody reviewed is caught by the coverage inventory, not left out of the guards.
SRC = REPO_ROOT / "src"
PACKAGE = "act"
#: What may stand at the top of ``src/act`` (plan sections 4 and 6): the package's own two modules and its approved
#: sub-packages. ``test_application_source_boundary`` holds the tracked tree to it.
PACKAGE_TOP_LEVEL = ("__init__.py", "__main__.py", "app", "core", "media", "runtime", "ui", "resources", "features")
#: The process entries that carry the script-entry prologue (``src/act/__main__.py``'s docstring), relative to ``src``.
#: P04-B/P04-C add each entry as it moves into the package: the bootstrap, the cleanup coordinator, the optional-setup
#: worker, the Kokoro and OmniVoice workers, the guardian and launch gate, the long-path probe.
# Keep historical path-based pytest selectors after the package moves.
MOVED_NODE_PATHS = {
    "act/app/launcher.py": "launcher.py",
    "act/core/__init__.py": "shared/__init__.py",
    "act/core/book_workspace.py": "shared/book_workspace.py",
    "act/core/cancellation.py": "shared/cancellation.py",
    "act/core/config.py": "shared/config.py",
    "act/core/importing/import_coordination.py": "shared/import_coordination.py",
    "act/core/importing/importing.py": "shared/importing.py",
    "act/core/importing/source_readback.py": "shared/source_readback.py",
    "act/core/jobs.py": "shared/job_control.py",
    "act/core/logging_setup.py": "shared/logging_setup.py",
    "act/core/numbering.py": "shared/numbering.py",
    "act/core/output_paths.py": "shared/output_paths.py",
    "act/core/paths.py": "shared/paths.py",
    "act/core/preparation.py": "m4b/m4b_preparation.py",  # v0.9.0 P05-D: from act/media/m4b, no media in it
    "act/core/settings.py": "shared/settings.py",
    "act/core/staging.py": "m4b/m4b_staging.py",  # v0.9.0 P05-D: from act/media/m4b, no media in it
    "act/core/version.py": "shared/version.py",
    "act/core/work_area.py": "shared/work_area.py",
    "act/features/cover_image/__init__.py": "artwork/__init__.py",
    "act/features/cover_image/panel.py": "artwork/cover_resizer.py",
    "act/features/m4b_converter/__init__.py": "m4b/converter/__init__.py",
    "act/features/m4b_converter/destinations.py": "m4b/converter/m4b_destinations.py",
    "act/features/m4b_converter/metadata.py": "m4b/converter/m4b_metadata.py",
    "act/features/m4b_converter/panel.py": "m4b/converter/m4b_converter.py",
    "act/features/m4b_converter/plan.py": "m4b/converter/m4b_plan.py",
    "act/features/m4b_maker/__init__.py": "m4b/maker/__init__.py",
    "act/features/m4b_maker/batch.py": "m4b/maker/m4b_maker_batch.py",
    "act/features/m4b_maker/panel.py": "m4b/maker/m4b_maker.py",
    "act/features/m4b_maker/plan.py": "m4b/maker/m4b_maker_plan.py",
    "act/features/m4b_maker/processing.py": "m4b/maker/m4b_maker_processing.py",
    "act/features/m4b_maker/workflow.py": "m4b/maker/m4b_maker_workflow.py",
    "act/features/m4b_metadata/__init__.py": "m4b/metadata/__init__.py",
    "act/features/m4b_metadata/batch.py": "m4b/metadata/m4b_metadata_batch.py",
    "act/features/m4b_metadata/panel.py": "m4b/metadata/m4b_metadata_editor.py",
    "act/features/m4b_metadata/plan.py": "m4b/metadata/m4b_metadata_plan.py",
    "act/features/m4b_metadata/processing.py": "m4b/metadata/m4b_metadata_processing.py",
    "act/features/m4b_metadata/workflow.py": "m4b/metadata/m4b_metadata_workflow.py",
    "act/features/mp3/__init__.py": "mp3/__init__.py",
    "act/features/mp3/panel.py": "mp3/mp3_tool.py",
    "act/features/mp3/plan.py": "mp3/mp3_plan.py",
    "act/features/mp3/processing.py": "mp3/mp3_processing.py",
    "act/features/mp3/workflow.py": "mp3/mp3_workflow.py",
    "act/features/tts/__init__.py": "tts/__init__.py",
    "act/features/tts/audio/audio_tail.py": "tts/audio_tail.py",
    "act/features/tts/audio/disk_assembly.py": "tts/disk_assembly.py",
    "act/features/tts/audio/ffmpeg_watch.py": "tts/ffmpeg_watch.py",
    "act/features/tts/edge/__init__.py": "tts/epub2tts_edge/__init__.py",
    "act/features/tts/edge/batch_convert.py": "tts/batch_convert.py",
    "act/features/tts/edge/edge_failures.py": "tts/edge_failures.py",
    "act/features/tts/edge/edge_requests.py": "tts/edge_requests.py",
    "act/features/tts/edge/epub2tts_edge.py": "tts/epub2tts_edge/epub2tts_edge.py",
    "act/features/tts/edge/runner.py": "tts/epub2tts_edge/runner.py",
    "act/features/tts/engines/__init__.py": "tts/engines/__init__.py",
    "act/features/tts/engines/clone_references.py": "tts/clone_references.py",
    "act/features/tts/engines/kokoro.py": "tts/kokoro_synth.py",
    "act/features/tts/engines/local_host.py": "tts/local_engine_host.py",
    "act/features/tts/engines/local_synthesis.py": "tts/local_synthesis.py",
    "act/features/tts/engines/local_worker.py": "tts/local_engine_worker.py",
    "act/features/tts/engines/omnivoice/runtime.py": "tts/omnivoice_runtime.py",
    "act/features/tts/engines/omnivoice/setup.py": "tts/omnivoice_setup.py",
    "act/features/tts/engines/omnivoice/synth.py": "tts/omnivoice_synth.py",
    "act/features/tts/engines/omnivoice/worker.py": "tts/omnivoice_worker.py",
    "act/features/tts/output_names.py": "tts/output_names.py",
    "act/features/tts/panel.py": "tts/epub2tts_gui.py",
    "act/features/tts/pdf_extractor.py": "tts/pdf_extractor.py",
    "act/features/tts/publication.py": "tts/publication.py",
    "act/features/tts/speech/__init__.py": "tts/speech/__init__.py",
    "act/features/tts/speech/classes.py": "tts/speech/classes.py",
    "act/features/tts/speech/document.py": "tts/speech/document.py",
    "act/features/tts/speech/glossary.py": "tts/speech/glossary.py",
    "act/features/tts/speech/integrity.py": "tts/speech/integrity.py",
    "act/features/tts/speech/normalize.py": "tts/speech/normalize.py",
    "act/features/tts/speech/numbers_en.py": "tts/speech/numbers_en.py",
    "act/features/tts/speech/pipeline.py": "tts/speech/pipeline.py",
    "act/features/tts/speech/profiles.py": "tts/speech/profiles.py",
    "act/features/tts/speech/report.py": "tts/speech/report.py",
    "act/features/tts/voice_install.py": "tts/voice_install.py",
    "act/features/tts/voices.py": "tts/voice_registry.py",
    "act/features/tts/worker_limits.py": "tts/worker_limits.py",
    "act/media/artwork/m4b.py": "artwork/m4b_artwork.py",
    "act/media/artwork/mp3.py": "artwork/mp3_artwork.py",
    "act/media/ffmpeg/health.py": "shared/ffmpeg_health.py",
    "act/media/ffmpeg/macho.py": "shared/macho.py",
    "act/media/ffmpeg/portable.py": "shared/ffmpeg_portable.py",
    "act/media/ffmpeg/utils.py": "shared/ffmpeg_utils.py",
    "act/media/image_capabilities.py": "shared/image_capabilities.py",
    "act/media/m4b/__init__.py": "m4b/__init__.py",
    "act/media/m4b/chapters.py": "m4b/m4b_chapters.py",
    "act/features/m4b_converter/commands.py": "m4b/m4b_commands.py",  # v0.9.0 P06-D: out of act/media/m4b
    "act/features/m4b_converter/continuous.py": "m4b/m4b_continuous.py",  # v0.9.0 P06-D: out of act/media/m4b
    "act/media/m4b/execution.py": "m4b/m4b_execution.py",
    "act/features/m4b_converter/naming.py": "m4b/m4b_naming.py",  # v0.9.0 P06-D: out of act/media/m4b
    "act/media/m4b/nero.py": "m4b/m4b_nero.py",
    "act/media/m4b/probe.py": "m4b/m4b_probe.py",
    "act/media/m4b/winaudio.py": "m4b/m4b_winaudio.py",
    "act/media/metadata.py": "shared/metadata.py",
    "act/runtime/assets/espeak_data.py": "shared/espeak_data.py",
    "act/runtime/assets/nltk_store.py": "shared/nltk_store.py",
    "act/runtime/assets/spacy_store.py": "shared/spacy_store.py",
    "act/runtime/engine_policy.py": "shared/engine_policy.py",
    "act/runtime/engines.py": "tts/engines/registry.py",
    "act/runtime/env/engine_env.py": "shared/engine_env.py",
    "act/runtime/env/env_ownership.py": "shared/env_ownership.py",
    "act/runtime/env/env_paths.py": "shared/env_paths.py",
    "act/runtime/env/integrity.py": "shared/venv_integrity.py",
    "act/runtime/env/kokoro_env.py": "shared/kokoro_env.py",
    "act/runtime/env/leases.py": "shared/engine_lease.py",
    "act/runtime/env/python.py": "shared/app_python.py",
    "act/runtime/env/records.py": "shared/record_access.py",
    "act/runtime/env/uv.py": "shared/uv_runner.py",
    "act/runtime/env/venv_layout.py": "shared/venv_layout.py",
    "act/runtime/long_paths.py": "shared/long_paths.py",
    "act/runtime/macos/close_terminal.py": "shared/close_terminal.py",
    "act/runtime/maintenance/cleanup_state.py": "shared/cleanup_state.py",
    "act/runtime/maintenance/cleanup_worker.py": "shared/cleanup_worker.py",
    "act/runtime/maintenance/maintenance.py": "shared/maintenance.py",
    "act/runtime/process/entry.py": "shared/child_entry.py",
    "act/runtime/process/guardian.py": "shared/child_guardian.py",
    "act/runtime/process/job.py": "shared/process_containment.py",
    "act/runtime/process/launch_gate.py": "shared/child_launch.py",
    "act/runtime/process/ownership.py": "shared/child_ownership.py",
    "act/runtime/process/subprocess_utils.py": "shared/subprocess_utils.py",
    "act/runtime/setup/acquire.py": "tts/optional_setup_acquire.py",
    "act/runtime/setup/client.py": "shared/optional_setup_client.py",
    "act/runtime/setup/downloads.py": "tts/setup_support.py",
    "act/runtime/setup/health.py": "tts/optional_setup_health.py",
    "act/runtime/setup/lifecycle.py": "tts/optional_setup_lifecycle.py",
    "act/runtime/setup/model_assets.py": "tts/model_assets.py",
    "act/runtime/setup/planner.py": "tts/optional_setup.py",
    "act/runtime/setup/protocol.py": "shared/optional_setup_protocol.py",
    "act/runtime/setup/worker.py": "tts/optional_setup_worker.py",
    "act/runtime/support.py": "tts/runtime_support.py",
    "act/ui/appearance.py": "shared/appearance.py",
    "act/ui/artwork_picker.py": "artwork/m4b_artwork_ui.py",
    "act/ui/book_workspace_ui.py": "shared/book_workspace_ui.py",
    "act/ui/job_ui.py": "shared/job_ui.py",
    "act/ui/preferences.py": "shared/preferences_ui.py",
    "act/ui/setup_panel.py": "shared/optional_setup_panel.py",
    "act/ui/theme.py": "shared/ui_theme.py",
}


def pre_move_id(relative: str) -> str:
    return MOVED_NODE_PATHS.get(relative, relative)


#: v0.9.0 P05-B: the modules the former single ``act/runtime/bootstrap/bootstrap.py`` was split into (relative to
#: ``src``), in their dependency order. A guard that read that one file reads these.
BOOTSTRAP_MODULES = tuple(f"act/runtime/bootstrap/{name}.py" for name in (
    "common", "ownership", "processes", "dialogs", "base_env", "optional_engines", "ffmpeg_repair", "repair", "launch",
    "first_run", "cli"))
MOVED_NODE_PATHS.update({relative: "shared/bootstrap.py" for relative in BOOTSTRAP_MODULES})
#: v0.9.0 P05-C: what a run says, out of ``act/core/jobs.py``: the same pre-move file, so a layer guard reads it the same.
#: v0.9.0 P05-E: the five modules the media and artwork files were split into, each with the file its code came from.
MEDIA_SPLITS = {
    "act/media/artwork/images.py": "artwork/mp3_artwork.py",
    "act/media/m4b/chapter_titles.py": "shared/metadata.py",
    "act/media/m4b/source.py": "m4b/converter/m4b_metadata.py",
    "act/media/m4b/tags.py": "shared/metadata.py",
    "act/features/m4b_converter/processing.py": "m4b/m4b_execution.py",
}
#: v0.9.0 P05-F: the window layer's four, each with the file most of its code came from (``widgets`` also has the small helpers
#: of ``shared/job_ui.py``).
UI_SPLITS = {
    "act/ui/destination_hints.py": "shared/output_paths.py",
    "act/ui/import_ui.py": "shared/job_ui.py",
    "act/ui/main_thread.py": "shared/job_ui.py",
    "act/ui/widgets.py": "shared/ui_theme.py",
}
#: v0.9.0 P06-A: the modules the former single ``act/features/cover_image/panel.py`` became (relative to ``src``), in their
#: dependency order: a run's rules, the work on the images, what the browser shows and decides, its three views, the panel.
#: A guard that read that one file reads these (:func:`cover_source`, :func:`cover_definition`). The first three build no
#: window (:data:`COVER_WINDOWLESS`); every one but the panel came out of the same pre-move file.
COVER_MODULES = tuple(f"act/features/cover_image/{name}.py" for name in ("plan", "processing", "browser_model", "browser", "panel"))
COVER_WINDOWLESS = COVER_MODULES[:3]
COVER_SPLITS = {relative: "artwork/cover_resizer.py" for relative in COVER_MODULES[:-1]}
#: v0.9.0 P06-B: what was ``act/features/mp3/panel.py`` (relative to ``src``): the panel, the worker side of one attempt, the
#: artwork widget. A guard about "the MP3 panel's source" reads all three (:func:`mp3_source`).
MP3_PANEL_MODULES = tuple(f"act/features/mp3/{name}.py" for name in ("panel", "attempt", "artwork_control"))
MP3_SPLITS = {relative: "mp3/mp3_tool.py" for relative in MP3_PANEL_MODULES[1:]}
#: v0.9.0 P06-C: what was ``act/features/m4b_maker/panel.py`` (relative to ``src``): the panel and the preparation worker's side of a Build
#: (reserving its destination and planning every Book, no Tk). A guard about "the Maker panel's source" reads both (:func:`maker_source`).
MAKER_PANEL_MODULES = tuple(f"act/features/m4b_maker/{name}.py" for name in ("panel", "preparation"))
MAKER_SPLITS = {relative: "m4b/maker/m4b_maker.py" for relative in MAKER_PANEL_MODULES[1:]}
#: v0.9.0 P06-E: what was ``act/features/m4b_metadata/panel.py`` (relative to ``src``): the panel and the preparation worker's side of an
#: action press (reserving its run folder and planning every Book, no Tk). A guard about "the Editor panel's source" reads both
#: (:func:`metadata_source`).
METADATA_PANEL_MODULES = tuple(f"act/features/m4b_metadata/{name}.py" for name in ("panel", "preparation"))
METADATA_SPLITS = {relative: "m4b/metadata/m4b_metadata_editor.py" for relative in METADATA_PANEL_MODULES[1:]}
#: v0.9.0 P06-D: what was ``act/features/m4b_converter/panel.py`` (relative to ``src``): the panel and the worker side of a
#: run (preflight, the attempt, its settlement; no Tk). A guard about "the Converter panel's source" reads both
#: (:func:`converter_source`).
CONVERTER_PANEL_MODULES = tuple(f"act/features/m4b_converter/{name}.py" for name in ("panel", "worker"))
CONVERTER_SPLITS = {relative: "m4b/converter/m4b_converter.py" for relative in CONVERTER_PANEL_MODULES[1:]}
#: v0.9.0 P06-F: what was ``act/features/tts/panel.py`` (relative to ``src``): the panel and the four modules that need no window -- what a run
#: is and where each file goes (``plan``), the worker side of a Start (``preparation``), which engine converts an item (``dispatch``) and one
#: attempt's pool, reporting and settlement (``worker``). A guard about "the TTS panel's source" reads all five (:func:`tts_source`).
TTS_PANEL_MODULES = tuple(f"act/features/tts/{name}.py" for name in ("panel", "plan", "preparation", "worker", "dispatch"))
TTS_SPLITS = {relative: "tts/epub2tts_gui.py" for relative in TTS_PANEL_MODULES[1:]}
SPLIT_FROM_A_MOVED_MODULE = BOOTSTRAP_MODULES + ("act/core/job_reporting.py", "act/core/links.py", *MEDIA_SPLITS, *UI_SPLITS, *COVER_SPLITS,
                                                *MP3_SPLITS, *MAKER_SPLITS, *METADATA_SPLITS, *CONVERTER_SPLITS, *TTS_SPLITS)
MOVED_NODE_PATHS.update(MEDIA_SPLITS)
MOVED_NODE_PATHS.update(UI_SPLITS)
MOVED_NODE_PATHS.update(COVER_SPLITS)
MOVED_NODE_PATHS.update(MP3_SPLITS)
MOVED_NODE_PATHS.update(MAKER_SPLITS)
MOVED_NODE_PATHS.update(METADATA_SPLITS)
MOVED_NODE_PATHS.update(CONVERTER_SPLITS)
MOVED_NODE_PATHS.update(TTS_SPLITS)
MOVED_NODE_PATHS["act/core/job_reporting.py"] = "shared/job_control.py"
#: v0.9.0 P05-D: what a link is, out of ``act/core/output_paths.py`` (and the copy in ``maintenance``), one rule.
MOVED_NODE_PATHS["act/core/links.py"] = "shared/output_paths.py"


def node_id(relative: str) -> str:
    """A test id for one source file: its pre-move id (:func:`pre_move_id`), except a module split out of a moved one, which
    is named by its own path (P05-B made one file several, P05-C, P05-E and P05-F others; one pre-move id cannot name each
    of them, so pytest would number them)."""
    return relative if relative in SPLIT_FROM_A_MOVED_MODULE else pre_move_id(relative)


def cover_source(modules: "tuple[str, ...]" = COVER_MODULES) -> str:
    """The Cover Image tool's source text: every module of :data:`COVER_MODULES` (or the *modules* named), in order."""
    return "\n".join((UNIVERSAL / relative).read_text(encoding="utf-8") for relative in modules)


def mp3_source(modules: "tuple[str, ...]" = MP3_PANEL_MODULES) -> str:
    """The source text that was the MP3 panel's one file: every module of :data:`MP3_PANEL_MODULES` (or the *modules*
    named), in order."""
    return "\n".join((UNIVERSAL / relative).read_text(encoding="utf-8") for relative in modules)


def maker_source(modules: "tuple[str, ...]" = MAKER_PANEL_MODULES) -> str:
    """The source text that was the Maker panel's one file: every module of :data:`MAKER_PANEL_MODULES` (or the *modules* named), in order."""
    return "\n".join((UNIVERSAL / relative).read_text(encoding="utf-8") for relative in modules)


def metadata_source(modules: "tuple[str, ...]" = METADATA_PANEL_MODULES) -> str:
    """The source text that was the Editor panel's one file: every module of :data:`METADATA_PANEL_MODULES` (or the *modules* named), in order."""
    return "\n".join((UNIVERSAL / relative).read_text(encoding="utf-8") for relative in modules)


def converter_source(modules: "tuple[str, ...]" = CONVERTER_PANEL_MODULES) -> str:
    """The source text that was the Converter panel's one file: every module of :data:`CONVERTER_PANEL_MODULES` (or the
    *modules* named), in order."""
    return "\n".join((UNIVERSAL / relative).read_text(encoding="utf-8") for relative in modules)


def tts_source(modules: "tuple[str, ...]" = TTS_PANEL_MODULES) -> str:
    """The source text that was the TTS panel's one file: every module of :data:`TTS_PANEL_MODULES` (or the *modules* named), in order."""
    return "\n".join((UNIVERSAL / relative).read_text(encoding="utf-8") for relative in modules)


def tts_definition(name: str, owner: "str | None" = None) -> ast.AST:
    """The one function or class *name* of the TTS panel's family (with *owner*, that class's method), wherever
    :data:`TTS_PANEL_MODULES` defines it. Exactly one module does, or this fails: a guard never reads the wrong copy."""
    found = []
    for relative in TTS_PANEL_MODULES:
        for node in module(relative).body:
            if owner is None and isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
                found.append(node)
            elif owner is not None and isinstance(node, ast.ClassDef) and node.name == owner:
                found.extend(sub for sub in node.body if isinstance(sub, ast.FunctionDef) and sub.name == name)
    assert len(found) == 1, f"{name}: {len(found)} definitions in the TTS panel's modules"
    return found[0]


def cover_definition(name: str, owner: "str | None" = None) -> ast.AST:
    """The one function or class *name* of the Cover Image tool (with *owner*, that class's method), wherever
    :data:`COVER_MODULES` defines it. Exactly one module does, or this fails: a guard never reads the wrong copy."""
    found = []
    for relative in COVER_MODULES:
        for node in module(relative).body:
            if owner is None and isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name == name:
                found.append(node)
            elif owner is not None and isinstance(node, ast.ClassDef) and node.name == owner:
                found.extend(member for member in node.body if isinstance(member, ast.FunctionDef) and member.name == name)
    if len(found) != 1:
        raise AssertionError(f"Cover Image defines {(owner + '.' if owner else '') + name} {len(found)} times")
    return found[0]


def bootstrap_source() -> str:
    """The whole bootstrap's source text: every module of :data:`BOOTSTRAP_MODULES`, in order."""
    return "\n".join((UNIVERSAL / relative).read_text(encoding="utf-8") for relative in BOOTSTRAP_MODULES)


def bootstrap_module_of(name: str) -> str:
    """The module of :data:`BOOTSTRAP_MODULES` that defines top-level function or class *name* (exactly one does)."""
    found = [relative for relative in BOOTSTRAP_MODULES
             if any(isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.name == name
                    for node in module(relative).body)]
    if len(found) != 1:
        raise AssertionError(f"the bootstrap defines {name!r} in {found or 'no module'}")
    return found[0]


def bootstrap_modules() -> list:
    """The bootstrap's modules, imported."""
    import importlib

    return [importlib.import_module(relative[:-3].replace("/", ".")) for relative in BOOTSTRAP_MODULES]


def bootstrap_defines(name: str) -> bool:
    """Whether any bootstrap module has an attribute *name* (a retired name must be in none of them)."""
    return any(hasattr(module, name) for module in bootstrap_modules())


# --------------------------------------------------------------------------- #
# Pre-move import roots (P04-B/C R3): import-layer guards keep their exact boundaries inside the act package
# --------------------------------------------------------------------------- #
def _package_module_file(dotted: str) -> str | None:
    """``act.core.output_paths`` -> ``act/core/output_paths.py`` (or a package's ``__init__.py``), relative to ``src``;
    ``None`` for a name outside ``act`` or one that is not a module there."""
    parts = dotted.split(".")
    if parts[0] != PACKAGE:
        return None
    base = SRC.joinpath(*parts)
    if base.with_suffix(".py").is_file():
        return "/".join(parts) + ".py"
    if (base / "__init__.py").is_file():
        return "/".join(parts) + "/__init__.py"
    return None


def legacy_root(dotted: str) -> str:
    """The top-level name an import had before P04-B/C, so an import-layer guard written against ``scripts/`` keeps its
    boundaries: ``act.core.output_paths`` -> ``"shared"`` (it was ``scripts/shared/output_paths.py``),
    ``act.features.m4b_maker.panel`` -> ``"m4b"``, ``act.media.artwork.m4b`` -> ``"artwork"``, ``act.app.launcher`` ->
    ``"launcher"``. A name outside ``act`` is its own first part (``tkinter``, ``__future__``).

    The answer comes only from the reviewed :data:`MOVED_NODE_PATHS`. An ``act`` module without a pre-move identity (a
    package initializer or entry P04 created, or a name that is not a module) is returned whole, so no legacy allowlist
    accepts it: the guard fails closed instead of reading every ``act`` import as one harmless root."""
    if dotted.split(".")[0] != PACKAGE:
        return dotted.split(".")[0]
    relative = _package_module_file(dotted)
    old = MOVED_NODE_PATHS.get(relative) if relative else None
    if old is None:
        # A package initializer P04 created (``act.media.artwork``, ``act.runtime.env``) is read as the one package
        # everything mapped below it came from, so a forbidden-set guard still sees ``from act.media import artwork``.
        # A mixed package (``act``, ``act.media``) or a name that is no module stays whole: no allowlist accepts it.
        if relative and relative.endswith("/__init__.py"):
            prefix = relative.removesuffix("__init__.py")
            below = {legacy_root(name.removesuffix(".py").replace("/", ".")) for name in MOVED_NODE_PATHS
                     if name.startswith(prefix) and not name.endswith("/__init__.py")}
            if len(below) == 1 and not next(iter(below)).startswith(PACKAGE):
                return below.pop()
        return dotted
    return old.split("/", 1)[0] if "/" in old else old.removesuffix(".py")


def imported_modules(node: ast.AST) -> set[str]:
    """The dotted modules one absolute ``import`` or ``from ... import`` statement loads (empty for any other node and
    for a relative import). ``from act.runtime import support`` loads ``act.runtime.support``, so an imported name that
    is itself an ``act`` module counts on its own; otherwise the statement's module does."""
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    if not isinstance(node, ast.ImportFrom) or node.level:
        return set()
    module = node.module or ""
    if module.split(".")[0] != PACKAGE:
        return {module}
    return {f"{module}.{alias.name}" if _package_module_file(f"{module}.{alias.name}") else module for alias in node.names}


def legacy_import_roots(node: ast.AST) -> set[str]:
    """:func:`legacy_root` of what one ``import`` or ``from ... import`` statement loads (:func:`imported_modules`;
    empty for any other node). A relative import is ``""``, as the pre-move guards read
    ``(node.module or "").split(".")[0]`` of one."""
    if isinstance(node, ast.ImportFrom) and node.level:
        return {""}
    return {legacy_root(name) for name in imported_modules(node)}


PROCESS_ENTRIES = (
    "act/__main__.py",
    "act/features/cover_image/panel.py",
    "act/features/m4b_converter/panel.py",
    "act/features/m4b_maker/panel.py",
    "act/features/m4b_metadata/panel.py",
    "act/features/mp3/panel.py",
    "act/features/tts/edge/batch_convert.py",
    "act/features/tts/edge/epub2tts_edge.py",
    "act/features/tts/engines/local_worker.py",
    "act/features/tts/engines/omnivoice/worker.py",
    "act/features/tts/panel.py",
    "act/runtime/assets/nltk_store.py",
    "act/runtime/env/uv.py",
    "act/runtime/long_paths.py",
    "act/runtime/macos/close_terminal.py",
    "act/runtime/maintenance/cleanup_worker.py",
    "act/runtime/process/entry.py",
    "act/runtime/process/guardian.py",
    "act/runtime/process/launch_gate.py",
    "act/runtime/setup/worker.py",
    "act/runtime/bootstrap/__main__.py",
)


def package_python_files(src: Path = SRC) -> list[Path]:
    """Every ``*.py`` under ``src/act`` (sorted; none when the tree is absent, as in a pre-P04 synthetic fixture)."""
    package = src / PACKAGE
    if not package.is_dir():
        return []
    return sorted(p for p in package.rglob("*.py") if p.is_file() and "__pycache__" not in p.parts)


def production_python_files(root: Path = UNIVERSAL) -> list[Path]:
    """The application's Python source in both trees while P04 moves it: :func:`application_python_files` of ``root``
    (``scripts/``) and :func:`package_python_files` of the ``src`` beside it. A guard over the whole production source
    uses this, so a module in ``src/act`` meets the same guards as one in ``scripts/``."""
    if root.name == "src":
        return package_python_files(root)
    return application_python_files(root) + package_python_files(Path(root).parent / "src")


@functools.lru_cache(maxsize=None)
def module(relative: str) -> ast.Module:
    """Parse a module under ``scripts`` once per session."""
    return ast.parse((UNIVERSAL / relative).read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=None)
def functions(relative: str) -> dict[str, ast.AST]:
    """Every top-level and nested function in the module, by name."""
    tree = module(relative)
    return {node.name: node for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}


def function(relative: str, name: str):
    """One function definition. Raises rather than silently matching nothing."""
    found = functions(relative).get(name)
    if found is None:
        raise AssertionError(f"{relative} has no function named {name!r}")
    return found


def _callee(node: ast.Call) -> str | None:
    if isinstance(node.func, ast.Name):
        return node.func.id
    if isinstance(node.func, ast.Attribute):
        return node.func.attr
    return None


def calls(fn) -> set[str]:
    """The names of everything ``fn`` calls, attribute calls by final segment."""
    return {name for name in (_callee(node) for node in ast.walk(fn)
                              if isinstance(node, ast.Call))
            if name is not None}


def call_order(fn, wanted) -> list[str]:
    """The wanted callees in the order they appear in ``fn``'s source.

    Source order, not execution order — which is the right question for "the
    package manager is tried before the repo-local fallback", where the two are
    sequential statements in one function.
    """
    wanted = set(wanted)
    found = [(node.lineno, _callee(node)) for node in ast.walk(fn)
             if isinstance(node, ast.Call) and _callee(node) in wanted]
    return [name for _, name in sorted(found)]


def literal_lists(fn) -> list[list]:
    """Every list literal in ``fn`` whose elements are all constants.

    This is how an argv is asserted on: ``["winget", "install", …]`` is a list
    of constants, and reading it from the tree says what the command *is*
    rather than what the file happens to contain.
    """
    out = []
    for node in ast.walk(fn):
        if isinstance(node, ast.List) and node.elts and all(
                isinstance(element, ast.Constant) for element in node.elts):
            out.append([element.value for element in node.elts])
    return out


def string_constants(fn) -> set[str]:
    """Every string literal in ``fn`` — docstring included, so filter if needed."""
    return {node.value for node in ast.walk(fn)
            if isinstance(node, ast.Constant) and isinstance(node.value, str)}


def code_strings(fn) -> set[str]:
    """String literals excluding docstrings.

    A docstring may legitimately *name* a symbol the code must not use — this
    repository has a comment explaining why ``_ffmpeg_on_path()`` was removed
    sitting inside the very function forbidden to call it. Prose is not code.
    """
    docstrings = set()
    for node in ast.walk(fn):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef,
                             ast.ClassDef, ast.Module)):
            doc = ast.get_docstring(node, clean=False)
            if doc is not None:
                docstrings.add(doc)
    return string_constants(fn) - docstrings


def reaches(relative: "str | tuple[str, ...]", entry: str, target: str) -> bool:
    """Whether ``target`` is reachable from ``entry`` in the module's call graph.

    A conservative name-based walk: it follows calls to functions defined in the
    same module and matches attribute calls by their final segment, which is what
    lets ``ffmpeg_portable.acquire`` be named as ``acquire``. Conservative in the
    direction that matters — it will not miss an edge that exists.

    *relative* may also be a group of modules read as one call graph (v0.9.0 P05-B: :data:`BOOTSTRAP_MODULES`, the
    bootstrap, whose modules call each other as ``module.name``).
    """
    table = functions(relative) if isinstance(relative, str) else {
        name: node for one in relative for name, node in functions(one).items()}
    seen: set[str] = set()

    def walk(name: str) -> bool:
        if name in seen:
            return False
        seen.add(name)
        fn = table.get(name)
        if fn is None:
            return False
        called = calls(fn)
        if target in called:
            return True
        return any(walk(other) for other in called)

    return walk(entry)


def assigned_names(fn, callee: str) -> list[str]:
    """Names assigned from a call to ``callee``, e.g. ``x = ensure_ready()``."""
    out = []
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) \
                and _callee(node.value) == callee:
            for target in node.targets:
                if isinstance(target, ast.Name):
                    out.append(target.id)
    return out
