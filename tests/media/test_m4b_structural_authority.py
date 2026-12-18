"""v0.6.4 Phase 11 — one authority per shared concern, mechanically.

The Plan 3/6 boundary suites pin *who may adopt* the shared foundation and
that no adopter re-implements it. With both M4B tools adopted, this file asks
the complementary question across the whole shipped tree: for each shared
concern there is still **exactly one** module that defines it, every consumer
reaches it there, the two tools keep their own business modules apart with no
generic M4B controller between them, the production panels are thin Tk
adapters, and the workers are handed frozen data only. Everything is read as
AST — a docstring can neither pass nor fail a guard here.
"""

from __future__ import annotations

import ast
from pathlib import Path
from source_probe import application_python_files  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[2]
UNIVERSAL = REPO_ROOT / "src"

PRODUCTION = sorted(
    path for path in application_python_files(UNIVERSAL)
    if "epub2tts_edge" not in path.parts)


def relative(path: Path) -> str:
    return path.relative_to(UNIVERSAL).as_posix()


def parse(path: Path) -> ast.Module:
    return ast.parse(path.read_text(encoding="utf-8"), filename=str(path))


TREES = {relative(path): parse(path) for path in PRODUCTION}


def top_level_definitions(tree: ast.Module) -> set[str]:
    return {node.name for node in tree.body
            if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))}


def imported_modules(tree: ast.Module) -> set[str]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            found.add(module)
            found |= {f"{module}.{alias.name}" for alias in node.names}
    return found


def call_names(tree: ast.Module) -> set[str]:
    return {node.func.attr if isinstance(node.func, ast.Attribute) else ast.unparse(node.func)
            for node in ast.walk(tree) if isinstance(node, ast.Call)}


def defined_in(name: str) -> list[str]:
    return sorted(module for module, tree in TREES.items() if name in top_level_definitions(tree))


#: Each shared concern, its one authority, and the names that prove it.
AUTHORITIES = {
    "Book model": ("act/core/book_workspace.py", (
        "BookJob", "WorkspaceSnapshot", "SharedMetadata", "capture_workspace_run",
        "WorkspaceRunResult", "retry_failed_books", "disabled_fields", "has_meaningful_work",
        "select_book", "next_book", "previous_book", "remove_book", "duplicate_book")),
    "Book navigation and Shared surface": ("act/ui/book_workspace_ui.py", (
        "BookNavigator", "SharedMetadataSurface")),
    "importing": ("act/core/importing/importing.py", (
        "ImportedFileManager", "ImportedFile", "ImportedFileSnapshot", "SupportedTypeCatalog",
        "IdFactory")),
    "import coordination": ("act/core/importing/import_coordination.py", (
        "ImportCoordinator", "ImportPoller")),
    "job control": ("act/core/jobs.py", (
        "JobController", "RunResult", "FailureRecord", "FailureLog", "RetryRequest")),
    "job reporting": ("act/core/job_reporting.py", (  # v0.9.0 P05-C: out of job control, one way
        "JobReporter", "JobEventStream", "LoggerBridge", "EtaEstimator", "TimingSample")),
    "job UI": ("act/ui/job_ui.py", (
        "JobAdapter", "LockGroup", "SummaryDetailsView",
        "JobControlBar", "JobStatusView")),
    "import UI": ("act/ui/import_ui.py", (  # v0.9.0 P05-F: these three out of the job UI
        "ImportAdapter", "ImportedFileList", "ImportOptionsBar", "ImportStatusBar")),
    "main thread and pump": ("act/ui/main_thread.py", ("MainThreadPump", "MainThreadGuard")),
    "generic widgets": ("act/ui/widgets.py", (
        "style_name", "action_style", "enable_mousewheel", "ProgressIndicator", "alive")),
    "output destination displays": ("act/ui/destination_hints.py", ("display",)),
    "output naming and reservation": ("act/core/output_paths.py", (
        "reserve_run_directory", "RunReservation", "DestinationPlanner", "sanitize_component",
        "assert_not_input", "assert_contained", "assert_no_link_in",
        "validate_custom_destination", "temporary_sibling", "atomic_replace")),
    "staging and publication": ("act/core/staging.py", (  # v0.9.0 P05-D: out of act/media/m4b, one way
        "publish_staged", "require_owned", "prune_work_root", "discard_directory", "StagingError")),
    "preparation hand-off": ("act/core/preparation.py", ("Preparation", "PreparationMessage", "Refusal")),
    "image capability": ("act/media/image_capabilities.py", (
        "can_decode", "decodable_suffixes", "heif_capability", "FormatCapability")),
    # v0.9.0 P05-E: one module of 589 lines became three -- plain values, a Book's tags, a Book's chapter titles.
    "metadata values for FFmpeg": ("act/media/metadata.py", (
        "clean_text", "ffmpeg_metadata_args", "ffmetadata_header_lines", "ffmetadata_escape")),
    "M4B tag reading and writing": ("act/media/m4b/tags.py", (
        "read_m4b_tags", "write_m4b_tags", "clear_metadata_keep_chapters", "clear_series_numbering")),
    "M4B chapter titles": ("act/media/m4b/chapter_titles.py", (
        "read_chapter_titles", "read_chapter_structure", "ChapterStructure", "ChapterRemuxError",
        "apply_chapter_titles")),
    "M4B source facts": ("act/media/m4b/source.py", (
        "AttachedPicture", "ArtworkSelectionError", "attached_pictures", "select_attached_picture")),
    "the stoppable FFmpeg child": ("act/media/m4b/execution.py", (
        "run_argv", "run_argv_streaming", "ProcessResult", "ProcessLaunchError")),
    "one Converter segment": ("act/features/m4b_converter/processing.py", (
        "convert_segment", "SegmentWork", "SegmentOutcome", "CommitGate",
        # v0.9.0 P06-D: the length authority that replaced the 3 % drift guard, and its decoded measurement.
        "length_problem", "length_message", "decoded_seconds")),
    "success numbering": ("act/core/numbering.py", ("SuccessNumbers",)),
    "M4B artwork service": ("act/media/artwork/m4b.py", (
        "load_cover", "cover_for", "apply_cover", "embed_cover", "M4BCover")),
    "artwork loading, preview and chooser filter": ("act/media/artwork/images.py", (  # v0.9.0 P05-E: out of ``mp3``
        "load_artwork", "artwork_for", "preview_image", "artwork_filetypes", "Artwork", "ArtworkError")),
    "MP3 artwork writer": ("act/media/artwork/mp3.py", ("apply_artwork",)),
}

MAKER_FAMILY = ("act/features/m4b_maker/workflow.py", "act/features/m4b_maker/plan.py",
                "act/features/m4b_maker/processing.py", "act/features/m4b_maker/batch.py",
                # v0.9.0 P06-C: the preparation worker's side of a Build, no Tk; the same business family as the modules beside it.
                "act/features/m4b_maker/preparation.py")
EDITOR_FAMILY = ("act/features/m4b_metadata/workflow.py", "act/features/m4b_metadata/plan.py",
                 "act/features/m4b_metadata/processing.py", "act/features/m4b_metadata/batch.py",
                 # v0.9.0 P06-E: the preparation worker's side of an action press, no Tk; the same business family as the modules beside it.
                 "act/features/m4b_metadata/preparation.py")
PANELS = ("act/features/m4b_maker/panel.py", "act/features/m4b_metadata/panel.py")
#: What the Maker, the Editor and the Edge narrator share about an M4B's own contents (``act/media/metadata.py`` before
#: v0.9.0 P05-E).
M4B_SERVICES = ("act/media/m4b/tags.py", "act/media/m4b/chapter_titles.py")


# --------------------------------------------------------------------------- #
# Exactly one authority per concern
# --------------------------------------------------------------------------- #


def test_every_shared_concern_is_defined_in_exactly_one_module():
    for concern, (module, names) in AUTHORITIES.items():
        for name in names:
            assert defined_in(name) == [module], (concern, name, defined_in(name))


def referenced_attributes(tree: ast.Module) -> set[str]:
    return {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}


def test_the_metadata_writers_are_reached_only_by_the_two_engines_and_two_runners():
    """Called, or handed to a guarded step runner -- either way, only these four."""
    writers = {"write_m4b_tags", "clear_metadata_keep_chapters", "clear_series_numbering",
               "apply_chapter_titles"}
    users = {module for module, tree in TREES.items()
             if module not in ("act/media/m4b/tags.py", "act/media/m4b/chapter_titles.py")
             and referenced_attributes(tree) & writers}
    assert users == {"act/features/m4b_maker/processing.py", "act/features/m4b_maker/batch.py",
                     "act/features/m4b_metadata/processing.py", "act/features/m4b_metadata/batch.py"}


def test_the_staging_pattern_is_reached_only_through_the_two_engines():
    """Both engines delegate to it; the runners reach staging through their engine
    (the Editor's runner prunes the empty work root through the pattern itself).

    v0.9.0 P05-D: the module is ``act.core.staging``, and the MP3 Tool reaches its one
    bounded removal (``discard_directory``), never the per-output pattern."""
    pattern = {"prepare_staging", "publish_staged", "discard_staging", "require_owned", "prune_work_root"}
    importers = {module for module, tree in TREES.items()
                 if module != "act/core/staging.py"
                 and "act.core.staging" in imported_modules(tree)}
    assert importers == {"act/features/m4b_maker/processing.py",
                         "act/features/m4b_metadata/processing.py",
                         "act/features/m4b_metadata/batch.py",
                         "act/features/mp3/plan.py"}
    assert not any("act.media.m4b.staging" in imported_modules(tree) for tree in TREES.values())
    reached = {node.attr for node in ast.walk(TREES["act/features/mp3/plan.py"])
               if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "staging"}
    assert reached and not reached & pattern, reached
    for runner in ("act/features/m4b_maker/batch.py", "act/features/m4b_metadata/batch.py"):
        calls = {ast.unparse(node.func) for node in ast.walk(TREES[runner])
                 if isinstance(node, ast.Call)}
        assert {"proc.stage_book", "proc.publish_book", "proc.discard_staging"} <= calls, runner
        staged = {name for name in calls if name.startswith("staging.")}
        assert staged <= {"staging.prune_work_root"}, (runner, staged)
        if runner.endswith("m4b_metadata/batch.py"):
            assert staged == {"staging.prune_work_root"}, "the negative check above must see the real alias"


def test_the_success_allocator_is_constructed_only_by_the_two_runners():
    builders = {module for module, tree in TREES.items()
                if module != "act/core/numbering.py" and "SuccessNumbers" in {
                    ast.unparse(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}}
    assert builders == {"act/features/m4b_maker/batch.py", "act/features/m4b_metadata/batch.py"}
    for module in builders:
        calls = call_names(TREES[module])
        assert {"propose", "commit"} <= calls, module


def test_reservations_are_taken_only_by_tool_panels_through_the_shared_service():
    reservers = {module for module, tree in TREES.items()
                 if module != "act/core/output_paths.py" and "reserve_run_directory" in call_names(tree)}
    # v0.9.0 P06-C: every tool's reservation is made by its panel, except the Maker's: its panel starts the preparation worker, and that
    # worker (``preparation.py``, which loads no Tk) reserves through the same shared service. v0.9.0 P06-D: the Converter's
    # likewise, by its worker module (``worker.py``, no Tk), which its panel starts on a thread. v0.9.0 P06-E: the Editor's likewise,
    # by its preparation worker (``preparation.py``, no Tk). v0.9.0 P06-F: TTS's likewise (``preparation.py``, no Tk).
    assert reservers == {"act/features/cover_image/panel.py", "act/features/m4b_converter/worker.py",
                         "act/features/m4b_maker/preparation.py", "act/features/m4b_metadata/preparation.py",
                         "act/features/mp3/panel.py", "act/features/tts/preparation.py"}


def test_image_capability_is_asked_only_where_the_probe_belongs():
    askers = {module for module, tree in TREES.items()
              if module != "act/media/image_capabilities.py"
              and call_names(tree) & {"can_decode", "decodable_suffixes", "heif_capability"}}
    for panel in PANELS:
        assert panel not in askers, "a panel asks the artwork service, never the probe"
    assert "act/media/artwork/images.py" in askers
    assert not askers & {"act/media/artwork/m4b.py", "act/media/artwork/mp3.py"}, "a writer asks the loader"


# --------------------------------------------------------------------------- #
# No second framework, no generic M4B controller, separate business families
# --------------------------------------------------------------------------- #


def test_no_second_workspace_job_or_output_framework_exists():
    suspicious = {
        "Workspace": {"act/core/book_workspace.py"},
        # (The v3 optional-setup harness's display controllers were retired with it in v0.8.2 Phase 6.)
        "Controller": {"act/core/jobs.py"},
        # ``cleanup_worker`` keeps the Preferences cleanup coordinator's log, a
        # v0.6.2 module with no import, job or workspace role.
        "Coordinator": {"act/core/importing/import_coordination.py", "act/runtime/maintenance/cleanup_worker.py"},
        "Reservation": {"act/core/output_paths.py"},
        "Planner": {"act/core/output_paths.py"},
        "EventStream": {"act/core/job_reporting.py"},
        "Reporter": {"act/core/job_reporting.py"},
        "LockGroup": {"act/ui/job_ui.py"},
        "Pump": {"act/ui/main_thread.py"},
    }
    for fragment, allowed in suspicious.items():
        found = {module for module, tree in TREES.items()
                 if any(isinstance(node, ast.ClassDef) and fragment in node.name
                        and not node.name.endswith("Error")
                        for node in ast.walk(tree))}
        assert found <= allowed, (fragment, found - allowed)


def test_maker_and_editor_keep_separate_business_modules_with_no_shared_m4b_controller():
    for family, other in ((MAKER_FAMILY, "act.features.m4b_converter.metadata"),
                          (EDITOR_FAMILY, "act.features.m4b_maker.panel")):
        for module in family:
            assert module in TREES, module
            imports = imported_modules(TREES[module])
            assert not any(name.startswith(other) for name in imports), (module, other)
    for panel, other in (("act/features/m4b_maker/panel.py", "act.features.m4b_converter.metadata"),
                         ("act/features/m4b_metadata/panel.py", "act.features.m4b_maker.panel")):
        imports = imported_modules(TREES[panel])
        assert not any(name.startswith(other) for name in imports), (panel, other)
    # The two runners share the shared framework and nothing tool-specific: each
    # defines its own Attempt and run class, each constructs the controller once.
    for runner, run_class in (("act/features/m4b_maker/batch.py", "MakerRun"),
                              ("act/features/m4b_metadata/batch.py", "EditorRun")):
        tree = TREES[runner]
        classes = {node.name: node for node in tree.body if isinstance(node, ast.ClassDef)}
        assert {"Attempt", run_class, "BookRecord", "BatchError"} <= set(classes)
        assert all(not cls.bases for cls in (classes["Attempt"], classes[run_class])), \
            "no shared M4B base class: the shared framework is composed, not inherited"
        sites = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
                 and ast.unparse(node.func).endswith("JobController")]
        assert len(sites) == 1, runner
    shared_m4b = {module for module in TREES if module.startswith(("act/media/m4b/", "act/features/m4b_converter/", "act/media/artwork/m4b.py")) and not module.endswith("__init__.py")
                  and module not in MAKER_FAMILY + EDITOR_FAMILY + PANELS
                  and module != "act/features/m4b_converter/panel.py"}
    # The only modules both tools share below ``shared/``: the artwork service,
    # its Tk control, the staging pattern and (v0.8.2 Checkpoint 2) the Tk-free
    # preparation hand-off -- none of them runs a Book. v0.9.0 P05-D moved the last two
    # into ``act/core`` (no media in either); they are held to the same rule from there.
    # v0.9.0 P05-E: and what reads and writes a Book's tags and chapter titles, and loads its cover.
    m4b_shared = {m for m in shared_m4b if m in ("act/media/artwork/m4b.py", *M4B_SERVICES)}
    m4b_shared |= {"act/core/staging.py", "act/core/preparation.py", "act/ui/artwork_picker.py",
                   "act/media/artwork/images.py"}
    assert m4b_shared <= set(TREES) and {"act/media/artwork/m4b.py", *M4B_SERVICES} <= m4b_shared, m4b_shared
    for module in m4b_shared:
        names = top_level_definitions(TREES[module])
        assert not any("Run" in n or "Attempt" in n or "Controller" in n for n in names), module
        built = {ast.unparse(node.func) for node in ast.walk(TREES[module])
                 if isinstance(node, ast.Call)}
        assert not any(name.endswith(("JobController", "JobReporter", "SuccessNumbers"))
                       for name in built), module


# --------------------------------------------------------------------------- #
# Thin panels, frozen data for workers
# --------------------------------------------------------------------------- #


def test_the_production_panels_are_thin_tk_adapters():
    for panel in PANELS:
        tree = TREES[panel]
        imports = imported_modules(tree)
        for banned in ("subprocess", "act.media.ffmpeg.utils", "act.media.metadata", "act.media.m4b", "mutagen", "PIL",
                       "pillow_heif", "act.media.image_capabilities", "act.core.numbering",
                       "act.core.cancellation", "shutil", "tempfile.NamedTemporaryFile"):
            assert not any(name == banned or name.startswith(banned + ".") for name in imports), (
                panel, banned)
        literals = {node.value for node in ast.walk(tree)
                    if isinstance(node, ast.Constant) and isinstance(node.value, str)}
        for suffix in (".jpg", ".jpeg", ".png", ".heic", ".heif", "image/"):
            assert not any(suffix in value.lower() for value in literals), (panel, suffix)
        calls = call_names(tree)
        for write in ("write_m4b_tags", "clear_metadata_keep_chapters", "clear_series_numbering",
                      "apply_chapter_titles", "copy2", "copyfile", "rmtree", "replace", "unlink",
                      "run", "Popen", "check_output", "propose", "commit", "plan"):
            assert write not in calls, (panel, write)
        for required in ("act.core.book_workspace", "act.ui.book_workspace_ui", "act.ui.job_ui",
                         "act.ui.main_thread", "act.core.jobs", "act.core.importing.import_coordination", "act.core.importing.importing",
                         "act.ui.artwork_picker"):
            assert required in imports, (panel, required)


def test_the_workers_are_handed_frozen_plans_and_name_nothing_live():
    for runner in ("act/features/m4b_maker/batch.py", "act/features/m4b_metadata/batch.py"):
        tree = TREES[runner]
        attempt = next(node for node in tree.body
                       if isinstance(node, ast.ClassDef) and node.name == "Attempt")
        names = {node.id for node in ast.walk(attempt) if isinstance(node, ast.Name)}
        names |= {node.attr for node in ast.walk(attempt) if isinstance(node, ast.Attribute)}
        for live in ("WorkspaceSnapshot", "BookJob", "workspace", "StringVar", "BooleanVar",
                     "current", "configuration", "shared", "store", "get_effective", "settings"):
            assert live not in names, (runner, live)
        init = next(node for node in attempt.body
                    if isinstance(node, ast.FunctionDef) and node.name == "__init__")
        params = {arg.arg for arg in init.args.args + init.args.kwonlyargs}
        assert {"books", "controller", "reporter"} <= params, runner
        imports = imported_modules(tree)
        assert "tkinter" not in imports and "threading" not in imports, runner


def test_the_launcher_registry_and_tool_families_are_exactly_as_expected():
    launcher = TREES["act/app/launcher.py"]
    tools = next(node for node in ast.walk(launcher)
                 if isinstance(node, (ast.Assign, ast.AnnAssign))
                 and any(isinstance(t, ast.Name) and t.id == "TOOLS"
                         for t in (node.targets if isinstance(node, ast.Assign)
                                   else [node.target])))
    assert len(tools.value.elts) == 6
    for module in MAKER_FAMILY + EDITOR_FAMILY + PANELS:
        assert module in TREES, module
    assert "act/core/staging.py" in TREES and "act/media/artwork/m4b.py" in TREES
    generic = [module for module in TREES if module.startswith(("act/media/m4b/", "act/features/m4b_converter/", "act/media/artwork/m4b.py")) and not module.endswith("__init__.py")
               and module not in MAKER_FAMILY + EDITOR_FAMILY + PANELS
               and module != "act/features/m4b_converter/panel.py"
               and module not in ("act/media/artwork/m4b.py", "act/ui/artwork_picker.py", *M4B_SERVICES)]
    converter_own = {"act/media/m4b/execution.py",
                     # v0.9.0 P05-E: the facts the probe reports, and the segment transaction (out of m4b_execution).
                     "act/media/m4b/source.py", "act/features/m4b_converter/processing.py",
                     "act/media/m4b/probe.py", "act/features/m4b_converter/commands.py",
                     "act/features/m4b_converter/metadata.py", "act/media/m4b/chapters.py",
                     "act/features/m4b_converter/destinations.py", "act/features/m4b_converter/plan.py",
                     "act/features/m4b_converter/naming.py", "act/media/m4b/winaudio.py",
                     # v0.7.2 Phase 7B: the Converter's one-decode split route (ACT72-012).
                     "act/features/m4b_converter/continuous.py",
                     # v0.7.3: the Converter's Nero chapter recovery, read by m4b_probe and m4b_execution only.
                     "act/media/m4b/nero.py",
                     # v0.9.0 P06-D: the Converter's worker side of a run, out of its panel.
                     "act/features/m4b_converter/worker.py"}
    assert set(generic) <= converter_own, sorted(set(generic) - converter_own)
