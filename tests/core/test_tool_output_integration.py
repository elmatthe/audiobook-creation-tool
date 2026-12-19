"""v0.6.0 Drop 2 Phase 4 — the six tools on the shared output service.

Every test injects a temporary output base through the configuration snapshot
and redirects the settings layer at a throwaway file, so nothing here resolves
or writes the maintainer's real Downloads folder, settings, outputs, logs,
``.venv``, model cache, binaries or media. Fixtures are generated, never
copied from the repository's local media.

The through-line: **a run directory exists only because a validated operation
started.** Building a panel, importing, browsing, switching tools or failing
validation must all leave the filesystem untouched.
"""

from __future__ import annotations

import ast
import importlib
import queue
import sys
import threading
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
from tkinter import ttk  # noqa: E402

from act.core import config, output_paths as op  # noqa: E402
from act.core import settings as app_settings  # noqa: E402
import tk_gate  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

TOOL_MODULES = {
    "tts": "act.features.tts.panel",
    "m4b_converter": "act.features.m4b_converter.panel",
    "mp3_tool": "act.features.mp3.panel",
    "m4b_maker": "act.features.m4b_maker.panel",
    "cover": "act.features.cover_image.panel",
    "m4b_metadata": "act.features.m4b_metadata.panel",
}
#: Where each tool's reservation is made. Every tool's is its panel's, except the Maker's (v0.9.0 P06-C): its preparation worker reserves,
#: in a module that loads no Tk, and its panel only starts that worker.
RESERVING_MODULES = {**TOOL_MODULES, "m4b_maker": "act.features.m4b_maker.preparation",
                     # v0.9.0 P06-D: the Converter's worker reserves, in a module that loads no Tk; its panel starts it.
                     "m4b_converter": "act.features.m4b_converter.worker",
                     # v0.9.0 P06-E: the Editor's preparation worker reserves, in a module that loads no Tk; its panel starts it.
                     "m4b_metadata": "act.features.m4b_metadata.preparation",
                     # v0.9.0 P06-F: TTS's preparation module reserves (it loads no Tk); its panel starts the worker that runs it.
                     "tts": "act.features.tts.preparation"}
EXPECTED_PARENTS = {
    "tts": "TTS-Audiobook-Outputs",
    "m4b_converter": "M4B-Converter-Outputs",
    "mp3_tool": "MP3-Tool-Outputs",
    "m4b_maker": "M4B-Maker-Outputs",
    "cover": "Cover-Image-Outputs",
    "m4b_metadata": "M4B-Metadata-Outputs",
}


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def tk_root():
    yield from tk_gate.tk_root_session(tk)


@pytest.fixture
def fresh_root(tk_root):
    for child in tk_root.winfo_children():
        child.destroy()
    yield tk_root
    for child in tk_root.winfo_children():
        child.destroy()


@pytest.fixture
def output_base(tmp_path, monkeypatch):
    """Point the whole application at a temporary output base."""
    app_settings.use_path(tmp_path / "runtime-data" / "settings.json")
    base = tmp_path / "OutputBase"
    snapshot = _snapshot(tmp_path, base)
    monkeypatch.setattr(config, "get_effective", lambda: snapshot)
    config.invalidate()
    try:
        yield base
    finally:
        app_settings.use_path(None)
        config.invalidate()


def _snapshot(tmp_path: Path, base: Path):
    root = tmp_path / "fakerepo"
    entry = root / "src" / "act" / "app" / "act/app/launcher.py"
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text("#\n", encoding="utf-8")
    (root / "config.toml").write_text(
        "[project]\n"
        f'version = "{config.DEFAULTS["project.version"]}"\n'
        "[output]\n"
        f'base_directory = "{base.as_posix()}"\n',
        encoding="utf-8",
    )
    return config.load(config_path=root / "config.toml", settings_data={}, repo_root=root)


def mp3_fixture(path: Path) -> Path:
    """A tiny file that stands in for imported media. Never real audio."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"ID3\x03\x00\x00\x00\x00\x00\x00" + b"\x00" * 64)
    return path


def digest(paths):
    return {p: p.read_bytes() for p in paths}


def tree(root: Path):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) if root.exists() else []


# --------------------------------------------------------------------------- #
# Cross-tool: nothing is created before a validated operation starts
# --------------------------------------------------------------------------- #


def test_launcher_startup_creates_no_output_directory(fresh_root, output_base):
    import act.app.launcher as launcher

    launcher.LauncherApp(fresh_root)
    assert not output_base.exists(), tree(output_base)


@pytest.mark.parametrize("tool_key", sorted(TOOL_MODULES))
def test_building_a_panel_creates_no_output_directory(fresh_root, output_base, tool_key):
    module = importlib.import_module(TOOL_MODULES[tool_key])
    module.build_ui(ttk.Frame(fresh_root))
    fresh_root.update_idletasks()
    assert not output_base.exists(), f"{tool_key} created {tree(output_base)}"


def test_building_every_panel_in_turn_creates_no_output_directory(fresh_root, output_base):
    for name in TOOL_MODULES.values():
        importlib.import_module(name).build_ui(ttk.Frame(fresh_root))
    fresh_root.update_idletasks()
    assert not output_base.exists(), tree(output_base)


def test_switching_tools_repeatedly_creates_no_output_directory(fresh_root, output_base):
    import act.app.launcher as launcher

    app = launcher.LauncherApp(fresh_root)
    for _ in range(2):
        for spec in app._available_tools():
            app.select_tool(spec.key)
    assert not output_base.exists(), tree(output_base)


def test_opening_preferences_creates_no_output_directory(fresh_root, output_base):
    import act.app.launcher as launcher

    app = launcher.LauncherApp(fresh_root)
    app.open_preferences()
    assert not output_base.exists(), tree(output_base)


@pytest.mark.parametrize("tool_key", sorted(TOOL_MODULES))
def test_no_panel_promises_an_unreserved_run_number(fresh_root, output_base, tool_key):
    """The display names the tool folder, never a numbered run."""
    module = importlib.import_module(TOOL_MODULES[tool_key])
    ui = module.build_ui(ttk.Frame(fresh_root))
    var = getattr(ui, "var_outdir", None)
    shown = var.get() if var is not None else op.destination_hint(tool_key)
    assert shown.endswith(EXPECTED_PARENTS[tool_key]), shown
    assert not shown.rstrip("/\\").split("-")[-1].isdigit()


# --------------------------------------------------------------------------- #
# Cross-tool: reservation behaviour
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("tool_key", sorted(TOOL_MODULES))
def test_each_tool_reserves_under_its_own_stable_parent(output_base, tool_key):
    reservation = op.reserve_run_directory(tool_key)
    assert reservation.run_directory.parent.name == EXPECTED_PARENTS[tool_key]
    assert reservation.run_directory.parent.parent == output_base
    assert reservation.run_directory.name.endswith("-1")


def test_sequential_operations_reserve_increasing_runs(output_base):
    numbers = [op.reserve_run_directory("cover").run_number for _ in range(3)]
    assert numbers == [1, 2, 3]


def test_concurrent_operations_reserve_distinct_runs(output_base):
    results, errors = [], []
    barrier = threading.Barrier(6)

    def worker():
        try:
            barrier.wait(timeout=10)
            results.append(op.reserve_run_directory("mp3_tool").run_directory)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert errors == []
    assert len(set(results)) == 6


def test_an_operation_keeps_its_captured_snapshot(output_base, tmp_path):
    reservation = op.reserve_run_directory("tts")
    captured = reservation.config_snapshot

    moved = tmp_path / "MovedLater"
    later = _snapshot(tmp_path, moved)
    assert op.resolve_output_base(later) == moved
    # The running operation still points where it started.
    assert op.resolve_output_base(captured) == output_base
    assert reservation.run_directory.parent.parent == output_base


def test_changing_preferences_affects_only_later_operations(output_base, tmp_path, monkeypatch):
    first = op.reserve_run_directory("cover")
    moved = tmp_path / "Moved"
    monkeypatch.setattr(config, "get_effective", lambda: _snapshot(tmp_path, moved))
    second = op.reserve_run_directory("cover")

    assert first.run_directory.parent.parent == output_base
    assert second.run_directory.parent.parent == moved
    assert first.run_directory.exists(), "the earlier run must not move or vanish"


def test_an_unknown_tool_identifier_is_still_rejected(output_base):
    with pytest.raises(op.UnknownToolError):
        op.reserve_run_directory("not_a_tool")


# --------------------------------------------------------------------------- #
# M4B Converter
# --------------------------------------------------------------------------- #


def test_converter_plans_every_output_inside_the_reserved_run(output_base, tmp_path):
    reservation = op.reserve_run_directory("m4b_converter")
    planner = reservation.planner()
    sources = [mp3_fixture(tmp_path / "a" / "Book.m4b"),
               mp3_fixture(tmp_path / "b" / "Book.m4b")]
    plans = [planner.plan(f"{s.stem}.mp3") for s in sources]

    assert [p.name for p in plans] == ["Book.mp3", "Book-1.mp3"]
    for p in plans:
        assert op.assert_contained(reservation.run_directory, p)


def test_converter_duplicate_stems_from_different_folders_do_not_collide(output_base, tmp_path):
    reservation = op.reserve_run_directory("m4b_converter")
    planner = reservation.planner()
    names = [planner.plan("Book.mp3").name for _ in range(3)]
    assert names == ["Book.mp3", "Book-1.mp3", "Book-2.mp3"]


def test_converter_respects_an_existing_destination(output_base):
    reservation = op.reserve_run_directory("m4b_converter")
    (reservation.run_directory / "Book.mp3").write_bytes(b"already here")
    assert reservation.planner().plan("Book.mp3").name == "Book-1.mp3"


def test_converter_module_reserves_only_at_start(output_base):
    """One reservation seam, and it is not reached at build time.

    Phase 17 gave the call the base its run was accepted with, so the exact
    call text changed; what this test is about — that there is exactly one
    reservation and nothing reserves while the panel is being constructed — is
    unchanged and is now asserted structurally rather than by substring.

    v0.9.0 P06-D: the one reservation is the worker's (``worker.py``), which the
    panel starts on a thread from ``convert_worker``; the panel reserves nothing,
    so nothing can reserve while it is being constructed.
    """
    panel = (REPO_ROOT / "src" / "act" / "features" / "m4b_converter" / "panel.py").read_text(encoding="utf-8")
    assert "reserve_run_directory" not in panel, "the panel must not reserve; its worker does, at start"
    path = REPO_ROOT / "src" / "act" / "features" / "m4b_converter" / "worker.py"
    source = path.read_text(encoding="utf-8")

    tree = ast.parse(source)
    calls = [node for node in ast.walk(tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and node.func.attr == "reserve_run_directory"]
    assert len(calls) == 1, f"{len(calls)} reservation calls; there must be exactly one"
    assert any(isinstance(a, ast.Name) and a.id == "TOOL_KEY" for a in calls[0].args), \
        "the reservation must name this tool"

    before, _after = source.split("def _run_conversion", 1)
    assert "reserve_run_directory" not in before, "reservation must happen inside the run body only"


# --------------------------------------------------------------------------- #
# MP3 Tool — four output-producing actions
# --------------------------------------------------------------------------- #


def test_mp3_tool_reserves_exactly_one_run_per_operation(output_base):
    """The focused MP3 plan's Phase 5 contract, restored from Phase 4's gap.

    The old panel reserved one run inside each of three actions; Phase 4
    rebuilt it with no reservation at all; Phase 5 gives it back **one**
    seam, ``_reserve_run``, that both processing actions reach through one
    operation path — one run per operation, never one per Book, and never at
    build time.
    """
    source = (REPO_ROOT / "src" / "act" / "features" / "mp3" / "panel.py").read_text(
        encoding="utf-8"
    )
    tree = ast.parse(source)
    calls = [node for node in ast.walk(tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
             and node.func.attr == "reserve_run_directory"]
    assert len(calls) == 1, "one reservation seam"
    assert any(isinstance(a, ast.Name) and a.id == "TOOL_KEY" for a in calls[0].args)
    # v0.8.2: the one seam is the preparation worker's body, started only by the one operation path.
    assert source.count("def _prepare(") == 1
    assert source.count("self._prepare(preparation)") == 1, "reached from the one operation path"
    assert "destination_hints.display(self, TOOL_KEY)" in source, "the destination is still displayed"


def test_mp3_tool_combine_stages_inside_its_own_run(output_base, tmp_path):
    reservation = op.reserve_run_directory("mp3_tool")
    build_dir = reservation.run_directory / "build"
    build_dir.mkdir(parents=True)
    assert op.assert_contained(reservation.run_directory, build_dir / "inputs.txt")
    assert build_dir.parent == reservation.run_directory


def test_mp3_tool_time_edit_and_id3_plan_distinct_destinations(output_base, tmp_path):
    reservation = op.reserve_run_directory("mp3_tool")
    planner = reservation.planner()
    sources = [mp3_fixture(tmp_path / "x" / "Track.mp3"),
               mp3_fixture(tmp_path / "y" / "Track.mp3")]
    plans = [planner.plan(s.name) for s in sources]
    assert [p.name for p in plans] == ["Track.mp3", "Track-1.mp3"]
    for plan, src in zip(plans, sources):
        op.assert_not_input(plan, sources)
        assert plan != src


def test_mp3_tool_keeps_the_signed_time_helpers_for_its_processing_phases():
    """Narrowed at the focused MP3 plan's Phase 4; followed to Phase 7's module.

    The old ``_id3_worker``'s time-only branch (``abs(delta) > 1e-9``) is gone
    with the worker. What the redesign carries forward are the proven helpers —
    append and trim — which Phase 7's ``mp3_processing`` applies to every track
    of every Book at zero, positive and negative Time, with real-media tests of
    its own (``test_mp3_write_id3.py``). They are imported from
    ``act.features.mp3.processing`` alone: the panel's compatibility re-export was
    removed in v0.9.0 P04-F5.
    """
    from act.features.mp3 import processing as mp3_processing, panel as mp3_tool

    source = (REPO_ROOT / "src" / "act" / "features" / "mp3" / "processing.py"
              ).read_text(encoding="utf-8")
    tree = ast.parse(source)
    declared = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    helpers = {"add_silence_to_mp3", "trim_from_end_mp3", "concat_mp3s_fast",
               "normalize_to_wav", "concat_wavs_to_mp3", "write_concat_listfile",
               "ffprobe_duration_seconds", "seconds_to_hms", "ffmpeg_escape_listfile_path",
               "make_silence_wav", "run_ff", "save_error_log"}
    assert helpers <= declared
    for name in sorted(helpers):
        assert getattr(mp3_processing, name).__module__ == mp3_processing.__name__, name
        assert not hasattr(mp3_tool, name), f"the panel offers {name} a second way"


def test_mp3_tool_retired_its_local_run_folder_helper():
    from act.features.mp3 import panel as mp3_tool

    assert not hasattr(mp3_tool, "next_available_folder")
    assert not hasattr(mp3_tool, "BASE_OUTPUT_DIRNAME")


# --------------------------------------------------------------------------- #
# M4B Maker
# --------------------------------------------------------------------------- #


def test_maker_output_name_is_centrally_sanitised(output_base):
    reservation = op.reserve_run_directory("m4b_maker")
    planned = reservation.planner().plan('My<Book>:Title.m4b')
    assert planned.name == "My_Book__Title.m4b"
    assert op.assert_contained(reservation.run_directory, planned)


def test_maker_collides_safely_against_an_existing_build(output_base):
    reservation = op.reserve_run_directory("m4b_maker")
    (reservation.run_directory / "audiobook.m4b").write_bytes(b"earlier")
    assert reservation.planner().plan("audiobook.m4b").name == "audiobook-1.m4b"


def test_maker_staging_stays_inside_its_run(output_base):
    reservation = op.reserve_run_directory("m4b_maker")
    staging = reservation.run_directory / "build"
    staging.mkdir()
    assert op.assert_contained(reservation.run_directory, staging / "chapters.ffmeta.txt")


def test_maker_has_no_output_base_bypass():
    """Phase 5 added the custom destination; the base-bypassing browse stays gone."""
    source = (REPO_ROOT / "src" / "act" / "features" / "m4b_maker" / "panel.py").read_text(
        encoding="utf-8"
    )
    assert "choose_outdir" not in source, "the old output-folder browse must stay removed"
    assert "Choose custom destination" in source


# --------------------------------------------------------------------------- #
# Cover Image — Option A placeholder plus standard output
# --------------------------------------------------------------------------- #


def test_cover_source_side_toggle_is_off_on_a_fresh_build(fresh_root, output_base):
    """Phase 5 replaced the disabled placeholder with a real, safe-by-default toggle."""
    from act.features.cover_image import panel as cover_resizer, plan as cover_plan

    ui = cover_resizer.build_ui(ttk.Frame(fresh_root))
    assert ui.chk_source_side.cget("text") == cover_resizer.SOURCE_SIDE_LABEL
    assert ui.var_source_side.get() is False
    assert ui.var_source_action.get() == cover_plan.ACTION_NUMBERED
    assert ui.effective_mode() == cover_plan.MODE_STANDARD


def test_cover_choices_are_disabled_until_the_mode_is_enabled(fresh_root, output_base):
    from act.features.cover_image import panel as cover_resizer

    ui = cover_resizer.build_ui(ttk.Frame(fresh_root))
    assert str(ui.rb_numbered.cget("state")) == "disabled"
    assert str(ui.rb_replace.cget("state")) == "disabled"

    ui.var_source_side.set(True)
    ui._on_source_side_change()
    assert str(ui.rb_numbered.cget("state")) == "normal"
    assert str(ui.rb_replace.cget("state")) == "normal"


def test_cover_turning_the_mode_off_discards_a_replace_selection(fresh_root, output_base):
    from act.features.cover_image import panel as cover_resizer, plan as cover_plan

    ui = cover_resizer.build_ui(ttk.Frame(fresh_root))
    ui.var_source_side.set(True)
    ui._on_source_side_change()
    ui.var_source_action.set(cover_plan.ACTION_REPLACE)
    assert ui.effective_mode() == cover_plan.ACTION_REPLACE

    ui.var_source_side.set(False)
    ui._on_source_side_change()
    assert ui.var_source_action.get() == cover_plan.ACTION_NUMBERED
    assert ui.effective_mode() == cover_plan.MODE_STANDARD


def test_cover_rebuilding_the_panel_never_restores_replacement(fresh_root, output_base):
    from act.features.cover_image import panel as cover_resizer, plan as cover_plan

    first = cover_resizer.build_ui(ttk.Frame(fresh_root))
    first.var_source_side.set(True)
    first.var_source_action.set(cover_plan.ACTION_REPLACE)

    second = cover_resizer.build_ui(ttk.Frame(fresh_root))
    assert second.var_source_side.get() is False
    assert second.var_source_action.get() == cover_plan.ACTION_NUMBERED
    assert second.effective_mode() == cover_plan.MODE_STANDARD


def test_cover_replacement_is_not_persisted_as_a_preference(fresh_root, output_base):
    from act.features.cover_image import panel as cover_resizer, plan as cover_plan

    ui = cover_resizer.build_ui(ttk.Frame(fresh_root))
    ui.var_source_side.set(True)
    ui.var_source_action.set(cover_plan.ACTION_REPLACE)
    stored = app_settings.all_settings()
    assert not any("replace" in str(k).lower() or "replace" in str(v).lower()
                   for k, v in stored.items())


def test_cover_standard_output_goes_only_into_the_reserved_run(output_base, tmp_path):
    reservation = op.reserve_run_directory("cover")
    planner = reservation.planner()
    sources = [mp3_fixture(tmp_path / "shoot1" / "cover.jpg"),
               mp3_fixture(tmp_path / "shoot2" / "cover.jpg")]
    plans = [planner.plan(s.name) for s in sources]

    assert [p.name for p in plans] == ["cover.jpg", "cover-1.jpg"]
    for plan, src in zip(plans, sources):
        assert plan.parent == reservation.run_directory
        assert plan.parent != src.parent, "no output beside an imported source"


def test_cover_leaves_imported_originals_untouched(output_base, tmp_path):
    from act.features.cover_image import panel as cover_resizer

    sources = [mp3_fixture(tmp_path / "src" / "a.jpg"), mp3_fixture(tmp_path / "src" / "b.jpg")]
    before = digest(sources)

    reservation = op.reserve_run_directory("cover")
    planner = reservation.planner()
    for s in sources:
        planned = planner.plan(s.name)
        planned.write_bytes(b"resized")          # stands in for the PIL write

    for path, payload in before.items():
        assert path.read_bytes() == payload
    assert sorted(p.name for p in (tmp_path / "src").iterdir()) == ["a.jpg", "b.jpg"]
    # v0.9.0 P06-A: the dormant legacy numbering helper left with the panel's split. Nothing called it; every name
    # Cover Image writes comes from the shared planners above.
    assert not hasattr(cover_resizer, "next_version_path")


def _import_into_cover(ui, *paths):
    """Put *paths* into the Cover panel the way the panel itself does.

    v0.6.1 Plan 4 Phase 2 retired the panel's own ``files`` list; the shared
    :class:`~act.core.importing.importing.ImportedFileManager` is now the only authority on
    what is imported. Driving the adapter's own dialog seam keeps these tests
    exercising the real direct-file path rather than reaching past it.
    """
    ui.importer._choose_files = lambda: tuple(paths)
    ui.importer.add_files()
    assert ui.imported_files() == list(paths)
    return ui


def test_cover_replacement_requires_all_three_gates(fresh_root, output_base, tmp_path):
    """The Phase 4 "unreachable" guard becomes the Phase 5 three-gate guard."""
    from act.features.cover_image import panel as cover_resizer, plan as cover_plan

    Image = pytest.importorskip("PIL.Image")
    src = tmp_path / "src" / "cover.jpg"
    src.parent.mkdir(parents=True)
    Image.new("RGB", (80, 40), (10, 20, 30)).save(src)

    ui = cover_resizer.build_ui(ttk.Frame(fresh_root))
    _import_into_cover(ui, src)

    # Gate 1 closed: the radio alone is inert.
    ui.var_source_action.set(cover_plan.ACTION_REPLACE)
    assert ui.effective_mode() == cover_plan.MODE_STANDARD

    # Gate 2 closed: the toggle alone yields numbered copies.
    ui.var_source_side.set(True)
    ui.var_source_action.set(cover_plan.ACTION_NUMBERED)
    assert ui.effective_mode() == cover_plan.ACTION_NUMBERED

    # Both open: still only *reaches* the confirmation, which gate 3 owns.
    ui.var_source_action.set(cover_plan.ACTION_REPLACE)
    assert ui.effective_mode() == cover_plan.ACTION_REPLACE


def test_cover_declining_confirmation_starts_nothing(fresh_root, output_base, tmp_path,
                                                     monkeypatch):
    from act.features.cover_image import panel as cover_resizer, plan as cover_plan

    Image = pytest.importorskip("PIL.Image")
    src = tmp_path / "src" / "cover.jpg"
    src.parent.mkdir(parents=True)
    Image.new("RGB", (80, 40), (10, 20, 30)).save(src)
    before = src.read_bytes()

    ui = cover_resizer.build_ui(ttk.Frame(fresh_root))
    _import_into_cover(ui, src)
    ui.var_source_side.set(True)
    ui.var_source_action.set(cover_plan.ACTION_REPLACE)
    monkeypatch.setattr(ui, "confirm_replacement", lambda count: False)

    ui.start_resize()
    assert src.read_bytes() == before
    assert not output_base.exists(), "declining must not reserve a run"
    strays = [p.name for p in src.parent.iterdir()]
    assert strays == ["cover.jpg"], strays


# --------------------------------------------------------------------------- #
# M4B Metadata Editor
# --------------------------------------------------------------------------- #


def test_metadata_editor_reserves_per_action(output_base):
    """One reservation per action start, and only there (v0.6.4 Phase 10: the
    three actions share one start path, ``_start_action``, which reserves
    through ``reserve_run`` exactly once after validation).

    v0.8.2 Checkpoint 2: the reservation moved off the Tk thread with the plan.
    ``_start_action`` validates and starts the one preparation worker,
    ``_prepare``, which hands the shared hand-off ``prepare_action``; that is
    still exactly one reservation per accepted action. v0.9.0 P06-E: the
    worker's functions are ``preparation.py``'s (no Tk), the panel's are not."""
    import ast

    folder = REPO_ROOT / "src" / "act" / "features" / "m4b_metadata"
    worker = ast.parse((folder / "preparation.py").read_text(encoding="utf-8"))
    worker_functions = {node.name: node for node in ast.walk(worker) if isinstance(node, ast.FunctionDef)}
    reservers = [name for name, node in worker_functions.items()
                 if any(isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute)
                        and inner.func.attr == "reserve_run_directory"
                        for inner in ast.walk(node))]
    assert reservers == ["reserve_run"]
    callers = [name for name, node in worker_functions.items()
               if any(isinstance(inner, ast.Call) and ast.unparse(inner.func) == "reserve_run"
                      for inner in ast.walk(node))]
    assert callers == ["prepare_action"]
    source = (folder / "panel.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    functions = {node.name: node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef)}
    assert "reserve_run_directory" not in source, "the panel reserves nothing itself"
    assert [name for name, node in functions.items()
            if any(isinstance(inner, ast.Call) and ast.unparse(inner.func) == "eprep.prepare_action"
                   for inner in ast.walk(node))] == ["_prepare"]
    preparers = [name for name, node in functions.items()
                 if any(isinstance(inner, ast.Call) and ast.unparse(inner.func) == "self._prepare"
                        for inner in ast.walk(node))]
    assert preparers == ["_start_action"]
    assert source.count("self._prepare(preparation)") == 1, "one preparation worker per accepted action"
    for action in ("save", "on_clear_all_tags", "on_remove_series_numbering"):
        assert any(isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute)
                   and inner.func.attr == "_start_action"
                   for inner in ast.walk(functions[action])), action


def test_metadata_editor_plans_before_copying(output_base, tmp_path):
    """The plan is made first, so two same-named imports cannot collide."""
    reservation = op.reserve_run_directory("m4b_metadata")
    planner = reservation.planner()
    sources = [mp3_fixture(tmp_path / "one" / "Book.m4b"),
               mp3_fixture(tmp_path / "two" / "Book.m4b")]
    plans = [planner.plan(s.name) for s in sources]
    assert [p.name for p in plans] == ["Book.m4b", "Book-1.m4b"]
    assert len(set(plans)) == 2


def test_metadata_editor_never_targets_an_imported_path(output_base, tmp_path):
    reservation = op.reserve_run_directory("m4b_metadata")
    sources = [mp3_fixture(tmp_path / "in" / "Book.m4b")]
    planned = reservation.planner().plan("Book.m4b")
    op.assert_not_input(planned, sources)
    assert planned != sources[0]
    assert planned.parent == reservation.run_directory


def test_metadata_editor_plans_every_output_through_the_reservations_planner():
    """The invariant the old worker pins protected, where it lives now.

    v0.6.4 Phase 10 retired the panel's private workers; every output name is
    planned by ``m4b_metadata_plan.plan_run`` through the one reservation's
    planner, and the panel names no planner, no ``avoid_input_overwrite`` and
    no output path of its own.
    """
    import ast

    panel = (REPO_ROOT / "src" / "act" / "features" / "m4b_metadata" / "panel.py"
             ).read_text(encoding="utf-8")
    plan = (REPO_ROOT / "src" / "act" / "features" / "m4b_metadata" / "plan.py"
            ).read_text(encoding="utf-8")
    assert "avoid_input_overwrite" not in panel and "avoid_input_overwrite" not in plan
    panel_calls = {ast.unparse(node.func) for node in ast.walk(ast.parse(panel))
                   if isinstance(node, ast.Call)}
    assert not any(call.endswith((".plan", ".plan_directory", "planner")) for call in panel_calls)
    plan_calls = {ast.unparse(node.func) for node in ast.walk(ast.parse(plan))
                  if isinstance(node, ast.Call)}
    assert "reservation.planner" in plan_calls and "planner.plan" in plan_calls
    # v0.8.2 Checkpoint 2: every planned output is still checked against every input -- by one lookup in the plan's
    # own InputIndex (the same key and refusal as ``assert_not_input``), not by resolving every source again.
    assert "output_paths.InputIndex" in plan_calls and "inputs.assert_not_input" in plan_calls
    assert "output_paths.assert_not_input" not in plan_calls, "no per-output scan of every source is left"


# --------------------------------------------------------------------------- #
# TTS
# --------------------------------------------------------------------------- #


def test_tts_reserves_only_after_input_validation():
    source = (REPO_ROOT / "src" / "act" / "features" / "tts" / "panel.py").read_text(
        encoding="utf-8"
    )
    body = source.split("def run_job", 1)[1]
    validation = body.index('messagebox.showwarning("Missing input"')
    # v0.8.2 Checkpoint 4: the reservation is made by the preparation worker's body, which only _start_frozen starts.
    # v0.9.0 P06-F: that body is ``preparation.prepare_start`` (its build step ``reserve_run``), in a module of its own.
    handoff = body.index("self._start_frozen(snapshot, current_voice_entry)")
    assert validation < handoff, "validation must come first"
    start = source.split("    def _start_frozen", 1)[1].split("\n    def ", 1)[0]
    assert "prepare_start(preparation" in start and "reserve_run_directory" not in start
    worker = (REPO_ROOT / "src" / "act" / "features" / "tts" / "preparation.py").read_text(encoding="utf-8")
    worker = worker.split("\ndef reserve_run", 1)[1].split("\ndef ", 1)[0]
    assert "reserve_run_directory(run_plan.TOOL_KEY, effective=inputs.run_config)" in worker


def test_tts_mirroring_uses_the_shared_planner_contract(output_base, tmp_path):
    """One declared root, relative parents preserved, same stems kept apart."""
    reservation = op.reserve_run_directory("tts")
    root = tmp_path / "Library"
    sources = [mp3_fixture(root / "Book A" / "ch1.txt"),
               mp3_fixture(root / "Book B" / "ch1.txt")]
    plan = op.plan_mirrored(reservation.run_directory, sources, root,
                            rename=lambda p: p.stem + ".mp3")
    relatives = [str(i.relative).replace("\\", "/") for i in plan.items]
    assert relatives == ["Book A/ch1.mp3", "Book B/ch1.mp3"]
    assert len(set(plan.destinations)) == 2


def test_tts_flat_single_file_lands_in_the_run_root(output_base, tmp_path):
    # v0.6.1 Plan 4 Phase 5: the fixture was ``novel.epub``. EPUB is no longer an
    # accepted TTS input, so the same flat-placement coverage now runs on a PDF.
    reservation = op.reserve_run_directory("tts")
    source = mp3_fixture(tmp_path / "books" / "novel.pdf")
    plan = op.plan_flat(reservation.run_directory, [source],
                        rename=lambda p: p.stem + ".mp3")
    assert plan.items[0].destination == reservation.run_directory / "novel.mp3"


def test_tts_no_longer_offers_an_output_browse_control():
    source = (REPO_ROOT / "src" / "act" / "features" / "tts" / "panel.py").read_text(
        encoding="utf-8"
    )
    assert "_browse_dir" not in source
    assert 'state="readonly"' in source


# --------------------------------------------------------------------------- #
# Safety, scope and regression
# --------------------------------------------------------------------------- #


def test_no_planned_destination_ever_equals_an_input(output_base, tmp_path):
    sources = [mp3_fixture(tmp_path / "src" / f"f{i}.mp3") for i in range(3)]
    for tool_key in TOOL_MODULES:
        reservation = op.reserve_run_directory(tool_key)
        planner = reservation.planner()
        for s in sources:
            planned = planner.plan(s.name)
            op.assert_not_input(planned, sources)
            assert op.assert_contained(reservation.run_directory, planned)


def test_a_failed_reservation_leaves_no_run_directory(output_base, monkeypatch):
    def refuse(*_a, **_k):
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "mkdir", refuse)
    with pytest.raises(op.OutputPathError):
        op.reserve_run_directory("cover")
    assert not output_base.exists()


def test_release_if_empty_never_removes_a_sibling_run(output_base):
    first = op.reserve_run_directory("cover")
    (first.run_directory / "produced.jpg").write_bytes(b"out")
    second = op.reserve_run_directory("cover")

    assert op.release_if_empty(second) is True
    assert first.run_directory.exists(), "an unrelated run must survive"
    assert first.run_directory.parent.exists(), "the tool parent must survive"
    assert output_base.exists(), "the output base must survive"


def test_no_tool_reserves_output_outside_an_operation_start():
    """Every reservation sits in an action handler, never in a builder.

    The behavioural proof is above (building a panel creates nothing); this is
    the structural guard that keeps it that way. Attribution is to the
    *innermost* enclosing function, because TTS's ``run_job`` is a closure
    defined inside ``build_ui`` and blaming the builder would be backwards.
    """
    import ast

    starters = {
        "start_convert", "combine_mp3s", "time_edit", "write_id3", "build",
        "start_resize", "convert", "save", "on_clear_all_tags",
        "on_remove_series_numbering", "run_job", "_reserve_run", "_destination",
        # v0.9.0 P06-E: the Editor's preparation worker reserves through this, started only by its three actions.
        "reserve_run",
        "_start_frozen",  # v0.7.0: the second half of TTS run_job (shared with Install & Continue)
        "_prepare",  # v0.8.2: the MP3 Tool's preparation worker, started only by Write ID3 Tags / Combine
        # v0.8.2 Checkpoint 2: the Maker's preparation worker reserves through this, started only by Build.
        "reserve_destination",
        # v0.8.2 Checkpoint 4: the TTS preparation worker's body, started only by _start_frozen (Start, or Install &
        # Continue after its install).
        "prepare_run",
    }

    def innermost_reservers(tree_):
        """Names of functions that call reserve_run_directory directly."""
        found = set()
        for node in ast.walk(tree_):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for inner in ast.walk(node):
                if isinstance(inner, (ast.FunctionDef, ast.AsyncFunctionDef)) and inner is not node:
                    continue  # counted when that nested function is visited
                if (isinstance(inner, ast.Call) and isinstance(inner.func, ast.Attribute)
                        and inner.func.attr == "reserve_run_directory"
                        and _enclosing(tree_, inner) is node):
                    found.add(node.name)
        return found

    for relative in RESERVING_MODULES.values():
        path = REPO_ROOT / "src" / (relative.replace(".", "/") + ".py")
        tree_ = ast.parse(path.read_text(encoding="utf-8"))
        names = innermost_reservers(tree_)
        assert names, f"{relative} never reserves a run"
        for name in names:
            assert name in starters, f"{relative}: reserved inside {name}"
        assert "build_ui" not in names and "__init__" not in names, relative


def _enclosing(tree_, target):
    """The innermost function definition containing *target*."""
    import ast

    best = None
    for node in ast.walk(tree_):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if any(child is target for child in ast.walk(node)):
            if best is None or node.lineno > best.lineno:
                best = node
    return best


def test_preferences_still_reserves_no_output():
    """Preferences tells the panels that the base changed, and never materialises one.

    Since v0.9.0 P05-F it does not name ``output_paths`` at all: the displays are
    ``act.ui.destination_hints``', whose one member it may touch is the refresh, and
    it may not call anything that reserves, creates or plans a destination.
    """
    import ast

    from act.ui import preferences as preferences_ui

    source = Path(preferences_ui.__file__).read_text(encoding="utf-8")
    assert preferences_ui.CLEANUP_PLACEHOLDER_TEXT

    tree = ast.parse(source)
    assert "output_paths" not in source
    used = {
        node.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.value.id == "destination_hints"
    }
    assert used == {"refresh"}, used

    called = {
        node.func.attr
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
    }
    for materialising in ("reserve_run_directory", "ensure_output_base",
                          "ensure_tool_parent", "mkdir", "makedirs", "touch",
                          "plan_destination", "destination_hint"):
        assert materialising not in called, materialising


def test_no_cleanup_coordinator_or_post_exit_behaviour_exists():
    """Phase 6 builds a request; Phase 7 owns everything that acts on one.

    ``preferences_ui`` is exempted from the name check because it now names the
    request type it hands off — the exemption is paid for by the stricter
    behavioural check below, which requires the fail-closed handler.
    """
    import source_probe

    for relative in ("act/core/output_paths.py", "act/app/launcher.py", *source_probe.BOOTSTRAP_MODULES):
        source = (REPO_ROOT / "src" / relative).read_text(encoding="utf-8")
        for phase_six_or_seven in ("cleanup_request", "CleanupRequest", "post_exit",
                                   "clear_downloaded_data", "maintenance"):
            assert phase_six_or_seven not in source, f"{relative}: {phase_six_or_seven}"


def test_the_cleanup_handoff_still_fails_closed(tmp_path):
    """A helper that cannot be started must never look like a scheduled cleanup.

    Behavioural rather than textual: the handoff runs against a disposable fake
    root with a spawn that refuses, and must report failure, withdraw its own
    request and leave the tree byte-identical.
    """
    from act.runtime.maintenance import cleanup_state, maintenance
    from act.ui import preferences as preferences_ui

    root = tmp_path / "fake-repo"
    (root / "files" / "runtime-data" / "logs").mkdir(parents=True)
    (root / "files" / "runtime-data" / "logs" / "s.log").write_bytes(b"l" * 20)
    before = {p.relative_to(root).as_posix(): p.read_bytes()
              for p in root.rglob("*") if p.is_file()}

    def refuse(_command):
        raise OSError("no such interpreter")

    outcome = cleanup_state.start_cleanup(
        maintenance.build_request(["application_logs"]), root,
        python=Path(sys.executable), spawn=refuse, sleep=lambda _s: None,
    )
    assert bool(outcome) is False
    assert not cleanup_state.request_path(root).exists()
    assert {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file()} == before

    source = Path(preferences_ui.__file__).read_text(encoding="utf-8")
    assert "CLEANUP_FAILED_MESSAGE" in source
    assert "CLEANUP_SCHEDULED_MESSAGE" in source


#: The two tool modules v0.6.1 Plan 4 authorized to adopt the Plan 3 foundation.
#: Written as dotted module paths because that is what ``TOOL_MODULES`` holds; the
#: authoritative list is ``test_plan3_boundaries.ADOPTED``, and the test below
#: proves the two spellings agree rather than trusting that they do.
#: v0.6.2 Plan 5 Phase 7B adds the M4B Converter as the third adopter, Phase 8
#: the Converter's own output-planning bridge as the fourth, and Phase 10 its
#: conversion-plan assembler as the fifth. Neither of those two is a tool
#: panel, so neither matches anything in ``TOOL_MODULES``; they are listed here
#: only so this spelling of the adopter list stays in step with ``ADOPTED``,
#: which is what the assertion below protects.
#: v0.6.3 Plan 6 Phase 1 adds ``act.core.book_workspace`` as the sixth, for exactly
#: that reason and no other: it is the multi-book data layer, not a tool, so it
#: matches nothing in ``TOOL_MODULES`` and is excluded from no guard by being
#: named here. It is listed **only** to keep the two spellings in step. The drift
#: assertion below is what caught this file when the Phase 1 widening first
#: updated ``ADOPTED`` alone.
#: v0.6.3 Plan 6 Phase 8 adds ``act.ui.book_workspace_ui`` as the seventh, for the
#: same reason: it is the Plan 6 Tk adapter, not a tool, so it matches nothing in
#: ``TOOL_MODULES`` and is excluded from no guard by being named here.
#: v0.6.3 focused MP3 plan Phase 3 adds ``act.features.mp3.workflow`` as the eighth:
#: the MP3 Tool's pure model. Phase 4 adds the panel itself as the ninth —
#: ``act.features.mp3.panel`` is redesigned on the shared importer and workspace,
#: so it leaves the unadopted-tool check below; M4B Maker and the M4B Metadata
#: Editor remain the two unadopted tools.
#: v0.6.3 focused MP3 plan Phase 5 adds ``act.features.mp3.plan`` as the tenth: the
#: MP3 Tool's frozen run plan, not a tool panel, listed only to keep the two
#: spellings in step.
#: Phase 7 adds ``act.features.mp3.processing`` as the eleventh: the Write ID3
#: engine settles each Book into a Plan 3 ``RunResult``, so it names the
#: foundation's result vocabulary; not a tool panel.
#: v0.6.4 Phase 2 adds ``act.features.m4b_maker.workflow`` as the twelfth: the
#: Maker's Tk-free model over the Plan 6 workspace and the importer's values;
#: not a tool panel — ``act.features.m4b_maker.panel`` itself is still checked below.
#: v0.6.4 Phase 3 adds ``act.features.m4b_maker.plan`` as the thirteenth: the
#: Maker's frozen run plan over the shared destination and capture; not a panel.
#: v0.6.4 Phase 5 adds ``act.features.m4b_maker.batch`` as the fourteenth: the
#: Maker's Tk-free batch runner over the shared job architecture; not a panel.
#: v0.6.4 Phase 6 adds ``act.ui.artwork_picker`` (the one M4B artwork Tk
#: control) and ``act.features.m4b_maker.panel`` itself: the Maker panel is now the
#: second production adopter of the shared workspace, so only the Metadata
#: Editor is still checked below. v0.6.4 Phase 7 adds
#: ``act.features.m4b_metadata.workflow``, the Editor's Tk-free model; Phase 8
#: adds ``act.features.m4b_metadata.plan``, its frozen action plans; Phase 9 adds
#: ``act.features.m4b_metadata.batch``, its Tk-free batch runner; Phase 10 adds
#: ``act.features.m4b_metadata.panel`` itself: the Editor panel is the third
#: production adopter of the shared workspace, so no tool panel is left to
#: check below — the no-adoption guard's remaining set is deliberately empty.
PLAN3_ADOPTERS = ("act.features.cover_image.panel", "act.features.tts.panel",
                  "act.features.m4b_converter.panel", "act.features.m4b_converter.destinations",
                  "act.features.m4b_converter.plan", "act.core.book_workspace",
                  "act.ui.book_workspace_ui", "act.features.mp3.workflow",
                  "act.features.mp3.panel", "act.features.mp3.attempt", "act.features.mp3.plan",
                  "act.features.mp3.processing", "act.features.m4b_maker.workflow",
                  "act.features.m4b_maker.plan", "act.features.m4b_maker.batch",
                  "act.ui.artwork_picker", "act.features.m4b_maker.panel",
                  "act.features.m4b_metadata.workflow", "act.features.m4b_metadata.plan",
                  "act.features.m4b_metadata.batch", "act.features.m4b_metadata.panel",
                  # v0.9.0 P06-A: what the Cover Image panel's one file became; the same adoption, in the modules that hold it now.
                  "act.features.cover_image.plan", "act.features.cover_image.processing",
                  "act.features.cover_image.browser",
                  # v0.9.0 P06-C: the Maker's preparation worker, the same adoption in the module that holds it now.
                  "act.features.m4b_maker.preparation",
                  # v0.9.0 P06-D: the Converter's worker side of a run, the same adoption in the module that holds it now.
                  "act.features.m4b_converter.worker",
                  # v0.9.0 P06-E: the Editor's preparation worker, the same adoption in the module that holds it now.
                  "act.features.m4b_metadata.preparation",
                  # v0.9.0 P06-F: TTS's plan and run worker, the same adoption in the modules that hold it now.
                  "act.features.tts.plan", "act.features.tts.worker")


def _tool_path(relative: str) -> Path:
    return REPO_ROOT / "src" / (relative.replace(".", "/") + ".py")


def test_no_unadopted_tool_reached_for_the_plan3_foundation():
    """Replaces ``test_no_plan_three_importing_behaviour_arrived`` (Phase 11).

    **Mechanism changed: substring → AST.** The retired version scanned every
    tool's source text for UI wording — ``Cancel Import``, ``Retry Failed``,
    ``Pause/Resume``, ``rolling ETA``, ``Include subfolders`` — and asserted none
    of it had appeared. That was never proof of anything. A label is not
    adoption: Cover and TTS have adopted the foundation and get all five of those
    controls from ``shared/job_ui.py``, so their own sources still contain none
    of those strings and the old guard went on passing while the thing it was
    guarding stopped being true. Equally, a module could have grown its own
    private copy of the whole foundation without ever writing one of those words.

    What replaces it asks the structural question instead, over ``Import`` /
    ``ImportFrom`` / ``Name`` / ``Attribute`` / ``Call`` nodes: does this tool
    import a Plan 3 module, name one of its types, or construct one of its
    objects? Comments and docstrings are invisible to it in both directions.

    The two authorized adopters are excluded by name and checked separately, so
    the guard narrowed rather than weakened: the other four tools are held to
    exactly the boundary Plan 3 approved.
    """
    from test_plan3_boundaries import ADOPTED, assert_no_plan3_adoption

    assert set(PLAN3_ADOPTERS) == {
        entry.removesuffix(".py").replace("/", ".") for entry in ADOPTED
    }, "the two spellings of the adopter list have drifted apart"

    checked = []
    for relative in TOOL_MODULES.values():
        if relative in PLAN3_ADOPTERS:
            continue
        tree = ast.parse(_tool_path(relative).read_text(encoding="utf-8"))
        assert_no_plan3_adoption(tree, relative)
        checked.append(relative)

    # v0.6.4 Phase 10: every tool panel has adopted; the guard keeps running
    # over the registry so a seventh, unadopted tool would be checked here.
    assert sorted(checked) == [], checked


def test_every_authorized_adopter_really_did_adopt():
    """The other half of the narrowing, so the exclusion cannot be free.

    Excluding a module from the guard above is only honest if that module has
    genuinely adopted. If Cover or TTS ever stopped importing the foundation,
    the exclusion would be hiding an unchecked panel — so it fails here instead.
    """
    from test_plan3_boundaries import imports_the_plan3_foundation

    for relative in PLAN3_ADOPTERS:
        tree = ast.parse(_tool_path(relative).read_text(encoding="utf-8"))
        assert imports_the_plan3_foundation(tree), relative


def test_the_window_constants_are_unchanged():
    from act.ui import theme as ui_theme

    assert ui_theme.MIN_SIZE == (920, 600)
    assert ui_theme.DEFAULT_GEOMETRY == "1024x720"


def test_the_version_is_unchanged():
    from act.core.version import VERSION

    # v0.8.2 Phase 7 release-candidate identity (v0.8.1 is the published release).
    # This pins the application version without asserting publication.
    assert VERSION == "0.8.2"


# --------------------------------------------------------------------------- #
# Real workers on generated fixtures
# --------------------------------------------------------------------------- #
#
# The planner tests above prove the *destinations*; these run the actual worker
# bodies. A Phase 4 regression that left an orphaned `stem` reference in the
# converter passed every planner test and was only caught by driving the real
# worker — so that path is covered here from now on.

from act.media.ffmpeg import utils as ffmpeg_utils  # noqa: E402

needs_ffmpeg = pytest.mark.skipif(
    not ffmpeg_utils.have_ffmpeg(), reason="ffmpeg/ffprobe not available in this environment"
)


def _tone(path: Path, seconds: float = 1.0, freq: int = 440, codec=None) -> Path:
    """A tiny generated audio file. Never repository media."""
    from act.runtime.process import subprocess_utils as sp

    path.parent.mkdir(parents=True, exist_ok=True)
    args = [ffmpeg_utils.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"sine=frequency={freq}:duration={seconds}",
            "-ac", "2", "-ar", "44100"]
    if codec:
        args += ["-c:a", codec, "-b:a", "64k"]
    args.append(str(path))
    sp.run(args, check=True)
    return path


class _Q:
    """Minimal worker host: a cancel event, the lock it is decided under, and a queue, like the real panels.

    The worker body reaches for exactly these three attributes, which is asserted
    structurally in ``test_m4b_conversion_plan``; this host is what proves the
    claim behaviourally against a real ffmpeg.

    These drive ``_run_conversion`` — the body, ``worker.ConversionWorker``'s since v0.9.0 P06-D — rather than ``convert``,
    which since Phase 17 is the guard that wraps it so a fault cannot end the
    worker thread with the window still locked. Driving the body keeps this
    host minimal, which is the whole point of it.
    """

    def __init__(self):
        self._cancel_event = threading.Event()
        self._cancel_decision = threading.Lock()
        self._log_q: "queue.Queue" = __import__("queue").Queue()

    def drain(self):
        out = []
        while True:
            try:
                out.append(self._log_q.get_nowait())
            except Exception:
                return out

    def plan(self):
        """The immutable plan the worker sent back, if it produced one."""
        for kind, payload in self.drain():
            if kind == "plan":
                return payload
        return None


def _run_params(*paths, **extra):
    """Params shaped the way ``start_convert`` now shapes them.

    v0.6.2 Plan 5 Phase 10 moved preflight and destination planning into the
    worker: it is handed the frozen occurrences and one frozen ``PlanOptions``,
    reads every source itself, and reserves the run folder only once something
    is usable. So there is no destination map to build here any more.
    """
    from act.features.m4b_converter.plan import PlanOptions

    params = {"imported_files": _occurrences(*paths), "options": PlanOptions()}
    params.update(extra)
    return params


def _occurrences(*paths):
    """Frozen ImportedFile entries, the way the panel now hands them to the worker.

    v0.6.2 Plan 5 Phase 7B retired the Converter's own ``list[Path]``; the run is
    frozen from the committed ``ImportedFileManager`` snapshot instead, so the
    worker receives occurrences and derives its own paths inside the run.
    """
    from act.core.importing.importing import (
        IdFactory, ImportedFile, ImportRoot, RootKind, capture_identity,
    )
    import os

    ids = IdFactory("occ-")
    root = ImportRoot("direct-1", None, 0, RootKind.DIRECT_FILES)
    return tuple(
        ImportedFile(
            occurrence_id=ids.next_id("occ"),
            path=Path(entry),
            source_root=root,
            relative_path=None,
            supported_type_id="m4b",
            identity=capture_identity(Path(entry), os.lstat(entry)),
        )
        for entry in paths
    )


@needs_ffmpeg
def test_the_converter_worker_actually_writes_into_its_run(output_base, tmp_path):
    """End to end against a real ffmpeg: probe, plan, reserve, convert."""
    from act.features.m4b_converter import worker as m4b_worker

    source = _tone(tmp_path / "src" / "Book.m4b", 1.0, 300, codec="aac")
    before = source.read_bytes()

    host = _Q()
    host.progress = type("P", (), {"update": lambda *a: None})()
    m4b_worker.ConversionWorker._run_conversion(host, _run_params(source))

    plan = host.plan()
    assert plan is not None and plan.run_directory is not None, "no plan was produced"
    produced = sorted(p.name for p in plan.run_directory.iterdir() if p.is_file())
    assert produced == ["Book.mp3"], host.drain()
    assert source.read_bytes() == before, "the source m4b was modified"


@needs_ffmpeg
def test_the_converter_worker_numbers_duplicate_stems(output_base, tmp_path):
    from act.features.m4b_converter import worker as m4b_worker

    a = _tone(tmp_path / "one" / "Book.m4b", 1.0, 300, codec="aac")
    b = _tone(tmp_path / "two" / "Book.m4b", 1.0, 500, codec="aac")

    host = _Q()
    host.progress = type("P", (), {"update": lambda *a: None})()
    m4b_worker.ConversionWorker._run_conversion(host, _run_params(a, b))

    plan = host.plan()
    assert plan is not None and plan.run_directory is not None
    produced = sorted(p.name for p in plan.run_directory.iterdir() if p.is_file())
    assert produced == ["Book-1.mp3", "Book.mp3"], host.drain()


@needs_ffmpeg
def test_an_unreadable_source_reserves_no_run_folder(output_base, tmp_path):
    """A failed preflight writes nothing and leaves no empty numbered folder."""
    broken = tmp_path / "src" / "Broken.m4b"
    broken.parent.mkdir(parents=True, exist_ok=True)
    broken.write_text("this is not an audiobook", encoding="utf-8")

    before = sorted(p.name for p in op.ensure_tool_parent("m4b_converter").iterdir())
    host = _Q()
    host.progress = type("P", (), {"update": lambda *a: None})()
    m4b_worker = __import__("act.features.m4b_converter.worker", fromlist=["x"])
    m4b_worker.ConversionWorker._run_conversion(host, _run_params(broken))

    plan = host.plan()
    assert plan is not None
    assert plan.items == () and plan.run_directory is None
    after = sorted(p.name for p in op.ensure_tool_parent("m4b_converter").iterdir())
    assert after == before, "a failed preflight reserved a folder anyway"


def test_the_time_edit_worker_writes_copies_into_its_run():
    """Retired by the focused MP3 plan's Phase 4 and re-covered by Phase 7.

    The standalone time-edit action is gone. Signed-time copies now land in the
    Book's private staging and are published into the one run by the Write ID3
    engine, proved on real media in ``test_mp3_write_id3``; this names those
    proofs so the coverage cannot quietly disappear with the old worker.
    """
    import test_mp3_write_id3 as covered

    for name in ("test_zero_time_still_creates_a_distinct_clean_output",
                 "test_positive_time_appends_to_the_end",
                 "test_negative_time_trims_from_the_end",
                 "test_an_excessive_trim_fails_safely_with_the_real_occurrence",
                 "test_every_source_hash_is_unchanged_after_a_whole_run"):
        assert callable(getattr(covered, name)), name
    from act.features.mp3 import panel as mp3_tool

    assert not hasattr(mp3_tool.MP3ToolUI, "_time_edit_worker")


@needs_ffmpeg
def test_the_cover_worker_writes_only_into_its_run(output_base, tmp_path):
    from act.features.cover_image import panel as cover_resizer, plan as cover_plan

    Image = pytest.importorskip("PIL.Image")
    src = tmp_path / "shoot"
    src.mkdir(parents=True)
    (src / "sub").mkdir()
    a = src / "cover.jpg"
    b = src / "sub" / "cover.jpg"
    Image.new("RGB", (200, 400), (200, 30, 30)).save(a)
    Image.new("RGB", (400, 200), (30, 200, 30)).save(b)
    before = digest([a, b])

    reservation = op.reserve_run_directory("cover")
    host = _Q()
    cover_resizer.CoverResizerUI.resize_worker(host, {
        "size": 64, "letterbox": True, "mode": cover_plan.MODE_STANDARD,
        "files": [a, b], "run_dir": reservation.run_directory,
        "planner": reservation.planner(), "source_planner": None,
    })

    produced = sorted(p.name for p in reservation.run_directory.iterdir() if p.is_file())
    assert produced == ["cover-1.jpg", "cover.jpg"], host.drain()
    for path, payload in before.items():
        assert path.read_bytes() == payload, "an imported original was modified"
    assert sorted(p.name for p in src.iterdir()) == ["cover.jpg", "sub"], \
        "nothing may be written beside a source in Phase 4"
    with Image.open(reservation.run_directory / "cover.jpg") as img:
        assert img.size == (64, 64)
