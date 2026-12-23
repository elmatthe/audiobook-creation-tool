"""The M4B Maker production panel — v0.6.4 Phase 6.

``m4b/maker/m4b_maker.py`` is now a thin Tk composition/orchestration adapter
over the completed Maker layers: the shared Plan 6 workspace and its adapters
(``BookNavigator``, ``SharedMetadataSurface``), the Plan 3 importer and job
adapters, the Phase 1 artwork control, the Phase 2 model, the Phase 3 planner
and the Phase 5 ``MakerRun``. No business rule lives in a widget: every edit
asks a model operation and renders the result; Build freezes one plan and
hands it to one ``MakerRun``; Retry Failed re-runs that frozen run.

Import and processing here use placeholder MP3s and the panel's injection
seams (dialogs, scanner, thread factory) exactly as the MP3 Tool's tests do; the
real FFmpeg build path is proved by the Phase 4/5 suites and one end-to-end
case below.
"""

from __future__ import annotations

import ast
import hashlib
import sys
import threading
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
from tkinter import ttk  # noqa: E402

import tk_gate  # noqa: E402

from act.ui import appearance, job_ui, theme as ui_theme
from act.core import book_workspace, output_paths
from act.media.ffmpeg import utils as ffmpeg_utils
from act.media import metadata  # noqa: E402
from act.runtime.process import subprocess_utils as sp  # noqa: E402
from act.core.book_workspace import BookDisposition, has_meaningful_work  # noqa: E402
from act.ui.book_workspace_ui import BookNavigator, SharedMetadataSurface  # noqa: E402
from act.core.jobs import JobState  # noqa: E402
from act.ui.main_thread import MainThreadError  # noqa: E402

from act.ui import artwork_picker as m4b_artwork_ui
from act.features.m4b_maker import panel as m4b_maker, batch  # noqa: E402
from act.features.m4b_maker import plan as mp, workflow as wf  # noqa: E402

from test_button_roles import assert_aqua_button_layout  # noqa: E402
from test_import_coordination import RecordingThreads  # noqa: E402
from test_import_traversal import touch  # noqa: E402
from test_importing import make_config  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC = REPO_ROOT / "src"
MODULE = SRC / "act" / "features" / "m4b_maker" / "panel.py"

windows_only = pytest.mark.skipif(
    sys.platform != "win32", reason="the ACT design system only applies on win32")


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def tk_root():
    yield from tk_gate.tk_root_session(tk)


@pytest.fixture
def windows_theme(tk_root):
    style = ttk.Style(tk_root)
    theme = ui_theme.apply_theme(tk_root, style, platform="win32")
    yield theme
    restore = ttk.Style(tk_root)
    if "vista" in restore.theme_names():
        restore.theme_use("vista")


@pytest.fixture
def output_base(tmp_path, monkeypatch):
    base = tmp_path / "Outputs"
    monkeypatch.setattr(output_paths, "resolve_output_base", lambda effective=None: base)
    return base


@pytest.fixture
def make_panel(tk_root, windows_theme, monkeypatch, output_base):
    """A real ``M4BMakerUI`` on the Windows bundle with deterministic seams."""
    made: list[m4b_maker.M4BMakerUI] = []
    dialogs: list[tuple[str, str]] = []

    def build(**kwargs):
        kwargs.setdefault("theme", windows_theme)
        kwargs.setdefault("effective_config", make_config())
        kwargs.setdefault("clock", lambda: 0.0)
        kwargs.setdefault("home", None)
        kwargs.setdefault("thread_factory", RecordingThreads())
        kwargs.setdefault("choose_files", lambda: ())
        kwargs.setdefault("choose_folder", lambda: ())
        kwargs.setdefault("choose_artwork", lambda: "")
        kwargs.setdefault("choose_destination", lambda: "")
        kwargs.setdefault("confirm_broad_root", lambda roots: False)
        kwargs.setdefault("confirm_large_result", lambda outcome: True)
        kwargs.setdefault("confirm", lambda title, message: True)
        monkeypatch.setattr(m4b_maker.messagebox, "showerror",
                            lambda title, message, **kw: dialogs.append(("error", message)))
        monkeypatch.setattr(m4b_maker.messagebox, "showwarning",
                            lambda title, message, **kw: dialogs.append(("warning", message)))
        panel = m4b_maker.M4BMakerUI(tk_root, **kwargs)
        made.append(panel)
        return panel

    build.dialogs = dialogs  # type: ignore[attr-defined]
    yield build
    for panel in made:
        panel.close()
        try:
            panel.destroy()
        except tk.TclError:
            pass


def tracks(folder: Path, *names: str) -> tuple[Path, ...]:
    """Placeholder MP3s. Never real audio."""
    return tuple(touch(folder / name, "not audio") for name in names)


def tone(path: Path, seconds: float = 1.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    sp.run([ffmpeg_utils.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}",
            "-ac", "2", "-ar", "44100", "-c:a", "libmp3lame", "-b:a", "64k", str(path)],
           check=True)
    return path


def import_folder(panel, root: Path):
    panel._choose_folder = lambda: (str(root),)
    panel.import_folder()
    panel._pump.tick()
    return panel.workspace


def add_files(panel, *paths: Path):
    panel._choose_files = lambda: tuple(str(p) for p in paths)
    panel.add_files()
    return panel.workspace


#: v0.8.2 Checkpoint 2: the threads the two M4B panels start that are not a processing worker -- one preparation
#: worker per accepted press, and short-lived workers that release what an unused or superseded run held.
SIDE_THREADS = ("m4b-maker-prepare-", "m4b-maker-release-", "m4b-metadata-prepare-", "m4b-metadata-release-")


def wait_until_prepared(panel, timeout: float = 20.0) -> None:
    """v0.8.2 Checkpoint 2: a Build (or Editor action) press is accepted at once and prepared off the Tk thread; pump
    until that preparation has ended (its plan adopted and the run started, or refused or cancelled). Inline and real
    thread factories alike."""
    import time

    deadline = time.monotonic() + timeout
    while panel.is_preparing:
        if time.monotonic() > deadline:
            raise AssertionError("the preparation did not end in time")
        panel._pump.tick()
        if panel.is_preparing:
            time.sleep(0.005)


def processing_workers(panel) -> list:
    """The processing workers (``m4b-<run id>`` / ``m4b-metadata-<run id>``) the panel's thread factory made: not the
    preparation or release workers (v0.8.2) and not the import scans."""
    return [made for made in panel._thread_factory.made
            if str(made.name).startswith("m4b-") and not str(made.name).startswith(SIDE_THREADS)]


def processing_bodies(panel) -> list:
    """The bodies of :func:`processing_workers`, in the order they were made."""
    return [made.target for made in processing_workers(panel)]


class ParkedProcessing:
    """A thread kind that runs a preparation or release worker inline at ``start()`` and parks everything else
    (the processing worker, an import scan) so a test can inspect the RUNNING state and run the body itself."""

    def __init__(self, target, name: str) -> None:
        self.target = target
        self.name = name
        self.starts = 0

    def start(self) -> None:
        self.starts += 1
        if str(self.name).startswith(SIDE_THREADS):
            self.target()

    def is_alive(self) -> bool:
        return False

    def join(self, timeout: float | None = None) -> None:
        return None


def track_names(panel) -> list[str]:
    return [entry.name for entry in panel.workspace.current.files.files]


def widgets_of(widget, kind) -> list:
    found = []
    for child in widget.winfo_children():
        if isinstance(child, kind):
            found.append(child)
        found += widgets_of(child, kind)
    return found


def png(path: Path, size=(24, 16)) -> Path:
    from PIL import Image

    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", size, (200, 30, 30)).save(path, format="PNG")
    return path


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def library(root: Path) -> Path:
    tracks(root / "Vol 1", "01.mp3", "02.mp3")
    tracks(root / "Vol 2", "1.mp3", "2.mp3", "10.mp3")
    return root


# --------------------------------------------------------------------------- #
# The workspace replaces the raw file list
# --------------------------------------------------------------------------- #


def test_the_panel_starts_with_one_empty_book_and_no_raw_file_list(make_panel):
    panel = make_panel()
    assert panel.workspace.count == 1
    assert panel.workspace.current.is_empty
    assert not hasattr(panel, "files"), "the raw list is gone; the Books are the list"
    assert isinstance(panel.navigator, BookNavigator)
    assert isinstance(panel.surface, SharedMetadataSurface)
    assert panel.navigator.position_text == "Book 1 of 1"
    assert panel.navigator.actions == BookNavigator.BOOK_ACTIONS


def test_import_folder_makes_one_book_per_directory_in_natural_order(make_panel, tmp_path):
    panel = make_panel()
    space = import_folder(panel, library(tmp_path / "Library"))
    assert space.count == 2
    assert [[f.name for f in book.files.files] for book in space.books] == [
        ["01.mp3", "02.mp3"], ["1.mp3", "2.mp3", "10.mp3"]]
    assert panel.navigator.position_text == "Book 1 of 2"
    assert panel.track_list.size() == 2


def test_add_files_targets_only_the_current_book(make_panel, tmp_path):
    panel = make_panel()
    import_folder(panel, library(tmp_path / "Library"))
    panel.on_next()
    extra = tracks(tmp_path / "Loose", "05.mp3", "03.mp3")
    space = add_files(panel, *extra)
    assert [f.name for f in space.books[0].files.files] == ["01.mp3", "02.mp3"]
    assert [f.name for f in space.books[1].files.files] == [
        "1.mp3", "2.mp3", "10.mp3", "03.mp3", "05.mp3"], "natural order within the addition"


def test_add_duplicate_remove_and_navigation_are_the_shared_operations(make_panel, tmp_path):
    panel = make_panel()
    import_folder(panel, library(tmp_path / "Library"))
    panel.set_book_field("title", "First")
    first_id = panel.workspace.current.book_id
    second_id = panel.workspace.books[1].book_id
    panel.on_duplicate()
    copy = panel.workspace.current
    assert copy.book_id != first_id and copy.is_empty
    assert copy.configuration["title"] == "First"
    assert [b.book_id for b in panel.workspace.books] == [first_id, copy.book_id, second_id]
    panel.on_add()
    assert panel.workspace.count == 4 and panel.workspace.current.is_empty
    panel.on_previous()
    assert panel.workspace.current.book_id == second_id
    panel.on_select(copy.book_id)
    assert panel.workspace.current is copy
    panel.on_select(first_id)
    assert panel.workspace.current.book_id == first_id
    panel.on_remove(has_meaningful_work(panel.workspace.current))
    assert panel.workspace.count == 3
    assert first_id not in {book.book_id for book in panel.workspace.books}


def test_removing_a_meaningful_book_asks_and_a_refusal_keeps_it(make_panel, tmp_path):
    asked: list[str] = []
    panel = make_panel(confirm=lambda title, message: asked.append(title) or False)
    import_folder(panel, library(tmp_path / "Library"))
    panel.navigator.invoke(BookNavigator.REMOVE)
    assert asked and "Remove" in asked[0]
    assert panel.workspace.count == 2


def test_book_values_files_and_chapters_survive_navigation(make_panel, tmp_path):
    panel = make_panel()
    import_folder(panel, library(tmp_path / "Library"))
    panel.set_book_field("title", "One")
    panel.set_book_field("series_part", "1")
    panel.set_book_field("output_filename", "first")
    panel.type_chapter_titles("Alpha\nBeta")
    panel.on_next()
    assert panel.chapter_titles_text() == "1\n2\n10", "defaults from the Phase 2 rule"
    panel.set_book_field("title", "Two")
    panel.on_previous()
    book = panel.workspace.current
    assert (book.configuration["title"], book.configuration["series_part"],
            book.configuration["output_filename"]) == ("One", "1", "first")
    assert panel.chapter_titles_text() == "Alpha\nBeta"
    assert track_names(panel) == ["01.mp3", "02.mp3"]
    assert panel.book_title_text() == "One"


def test_track_move_and_remove_are_per_book_and_reorder_default_chapters(make_panel, tmp_path):
    panel = make_panel()
    import_folder(panel, library(tmp_path / "Library"))
    panel.on_next()
    panel.select_tracks(2)
    panel.move_up()
    assert track_names(panel) == ["1.mp3", "10.mp3", "2.mp3"]
    assert panel.chapter_titles_text() == "1\n10\n2"
    panel.select_tracks(0)
    panel.remove_selected_tracks()
    assert track_names(panel) == ["10.mp3", "2.mp3"]
    panel.on_previous()
    assert track_names(panel) == ["01.mp3", "02.mp3"]


# --------------------------------------------------------------------------- #
# Shared and Book fields
# --------------------------------------------------------------------------- #


def test_the_shared_surface_is_exactly_the_maker_vocabulary(make_panel):
    panel = make_panel()
    assert panel.surface.fields == tuple(k for k in wf.SHARED_FIELDS if k != "artwork")
    assert set(panel.shared_field_keys()) == set(wf.SHARED_FIELDS)
    for foreign in ("time_delta", "title", "series_part", "output_filename",
                    "chapter_titles", "year", "genre", "comment"):
        assert foreign not in panel.surface.fields
    assert set(panel.book_field_keys()) == set(wf.SHARED_FIELDS) | set(wf.BOOK_ONLY_FIELDS)


def test_a_populated_shared_value_overrides_and_disables_the_book_control(make_panel, tmp_path):
    panel = make_panel()
    import_folder(panel, library(tmp_path / "Library"))
    panel.set_book_field("artist", "Book Artist")
    panel.on_shared_change("artist", "Shared Artist")
    assert panel.workspace.shared.values["artist"] == "Shared Artist"
    assert panel.book_field_enabled("artist") is False
    assert panel.workspace.current.configuration["artist"] == "Book Artist"
    assert wf.effective_values(panel.workspace.shared, panel.workspace.current)["artist"] == (
        "Shared Artist")
    panel.on_shared_change("artist", "")
    assert panel.book_field_enabled("artist") is True
    assert panel.surface.book_value("artist") == "Book Artist"


def test_shared_silence_and_artwork_override_their_book_controls(make_panel, tmp_path):
    art = png(tmp_path / "shared.png")
    panel = make_panel(choose_artwork=lambda: str(art))
    panel.set_book_field("silence", "1")
    panel.set_book_field("artwork", str(png(tmp_path / "book.png")))
    panel.on_shared_change("silence", "0.5")
    assert panel.book_field_enabled("silence") is False
    assert panel.book_artwork.enabled
    panel.choose_shared_artwork()
    assert panel.workspace.shared.values["artwork"] == str(art)
    assert not panel.book_artwork.enabled
    assert panel.shared_artwork.has_preview
    panel.clear_shared_artwork()
    assert panel.book_artwork.enabled
    assert panel.workspace.current.configuration["artwork"].endswith("book.png")


def test_the_artwork_controls_are_the_common_m4b_adapter(make_panel, tmp_path):
    panel = make_panel()
    assert isinstance(panel.shared_artwork, m4b_artwork_ui.ArtworkControl)
    assert isinstance(panel.book_artwork, m4b_artwork_ui.ArtworkControl)
    bad = tmp_path / "bad.jpg"
    bad.write_bytes(b"not an image")
    panel._choose_artwork = lambda: str(bad)
    panel.choose_book_artwork()
    assert panel.workspace.current.configuration.get("artwork", "") == ""
    assert make_panel.dialogs and make_panel.dialogs[-1][0] == "error"


def test_auto_number_disables_the_manual_series_part_control(make_panel, tmp_path):
    panel = make_panel()
    import_folder(panel, library(tmp_path / "Library"))
    panel.set_book_field("series_part", "4")
    assert panel.book_field_enabled("series_part") is True
    panel.var_auto_number.set(True)
    panel.on_auto_number()
    assert panel.book_field_enabled("series_part") is False
    assert panel.workspace.current.configuration["series_part"] == "4", "the value survives"
    panel.var_auto_number.set(False)
    panel.on_auto_number()
    assert panel.book_field_enabled("series_part") is True


# --------------------------------------------------------------------------- #
# Output controls
# --------------------------------------------------------------------------- #


def test_the_custom_destination_toggle_is_off_hidden_and_never_persisted(make_panel, tmp_path):
    from act.core import settings as app_settings

    panel = make_panel()
    assert panel.chk_custom_dest.cget("text") == m4b_maker.CUSTOM_DEST_LABEL
    assert panel.var_custom_dest.get() is False and panel.custom_destination() is None
    panel.update_idletasks()
    assert not panel.customrow.winfo_manager()
    panel.var_custom_dest.set(True)
    panel._on_custom_dest_change()
    panel.var_custom_path.set(str(tmp_path / "Chosen"))
    panel.update_idletasks()
    assert panel.customrow.winfo_manager()
    assert not any("custom" in str(k).lower() for k in app_settings.all_settings())
    panel.var_custom_dest.set(False)
    assert panel.custom_destination() is None


# --------------------------------------------------------------------------- #
# Build: one frozen plan, one MakerRun, one worker
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("silence", ["abc", "-1", "nan"])
def test_build_refuses_an_empty_workspace_and_a_bad_silence_before_reserving(make_panel, tmp_path,
                                                                              output_base, silence):
    """It used to check only the empty workspace (v0.7.2 Phase 6, ACT72-032): a bad Book Silence and a bad Shared
    Silence are each refused with the Book named, before any run folder is reserved or any worker starts."""
    panel = make_panel()
    assert panel.build() is False
    assert make_panel.dialogs[-1][0] == "warning"
    assert not output_base.exists()
    tracks(tmp_path / "Library" / "A", "01.mp3")
    import_folder(panel, tmp_path / "Library")
    panel.set_book_field("silence", silence)
    assert panel.build() is False
    kind, text = make_panel.dialogs[-1]
    assert kind == "error" and text.startswith("Silence for Book 1:"), text
    assert not output_base.exists() and panel.run is None
    panel.set_book_field("silence", "")
    panel.surface.set_shared_text("silence", silence)
    assert panel.build() is False
    kind, text = make_panel.dialogs[-1]
    assert kind == "error" and text.startswith("Silence for Book 1:"), "a Shared Silence is judged for each Book"
    assert not output_base.exists() and panel.run is None
    assert not [t for t in panel._thread_factory.made if str(getattr(t, "name", "")).startswith("m4b-")], "no build worker"


def test_a_silence_refusal_names_the_book_by_its_stable_number_after_a_removal(make_panel, tmp_path, output_base):
    """v0.7.2 Phase 6, ACT72-036 (as in the MP3 Tool): the refusal named a Book by its position."""
    root = tmp_path / "Library"
    for folder in ("A", "B", "C"):
        tracks(root / folder, "01.mp3")
    panel = make_panel()
    import_folder(panel, root)
    first, second, _third = panel.workspace.books
    assert panel.book_numbers[second.book_id] == 2
    panel.on_select(first.book_id)
    panel.on_remove(False)
    panel.on_select(second.book_id)
    panel.set_book_field("silence", "abc")
    assert panel.build() is False
    kind, text = make_panel.dialogs[-1]
    assert kind == "error" and text.startswith("Silence for Book 2:"), text
    assert not output_base.exists()


def test_build_freezes_one_plan_reserves_one_run_and_runs_every_book(make_panel, tmp_path,
                                                                     output_base):
    root = tmp_path / "Library"
    tone(root / "A" / "01.mp3")
    tone(root / "B" / "01.mp3")
    panel = make_panel()
    import_folder(panel, root)
    panel.set_book_field("title", "Alpha")
    panel.on_next()
    panel.set_book_field("title", "Beta")
    assert panel.build() is True
    wait_until_prepared(panel)  # v0.8.2: accepted at once; the plan exists once the pump adopted it
    plan = panel.last_plan
    assert isinstance(plan, mp.RunPlan) and plan.mode is mp.DestinationMode.STANDARD
    assert plan.root == output_base / "M4B-Maker-Outputs" / "M4B-Maker-1"
    assert [entry.title for entry in plan.books] == ["Alpha", "Beta"]
    assert isinstance(panel.run, batch.MakerRun) and len(panel.run.attempts) == 1
    # The worker body ran inline through the thread factory: one processing worker
    # per attempt (the import scan and the preparation have their own threads before it).
    assert len(processing_workers(panel)) == 1
    # Editing after Start reaches nothing the run reads.
    panel.set_book_field("title", "Changed")
    panel.on_shared_change("artist", "Late")
    assert [entry.title for entry in plan.books] == ["Alpha", "Beta"]
    panel._pump.tick()
    result = panel.last_result
    assert result is not None and result.state is JobState.SUCCEEDED
    assert sorted(p.name for p in plan.root.iterdir() if p.is_file()) == ["Alpha.m4b", "Beta.m4b"]
    assert panel.book_status_for(plan.books[0].book_id) == m4b_maker.STATUS_COMPLETED
    assert not panel.is_running
    assert len(list((output_base / "M4B-Maker-Outputs").iterdir())) == 1, "one reservation"


def test_custom_destination_builds_directly_into_the_chosen_folder(make_panel, tmp_path,
                                                                    output_base):
    root = tmp_path / "Library"
    tone(root / "A" / "01.mp3")
    chosen = tmp_path / "Chosen"
    chosen.mkdir()
    panel = make_panel(choose_destination=lambda: str(chosen))
    import_folder(panel, root)
    panel.set_book_field("title", "Direct")
    panel.var_custom_dest.set(True)
    panel._on_custom_dest_change()
    panel.choose_custom_dest()
    assert panel.build() is True
    wait_until_prepared(panel)
    plan = panel.last_plan
    assert plan.mode is mp.DestinationMode.CUSTOM and plan.root == chosen
    with pytest.raises(output_paths.UnsafePathError):
        output_paths.assert_contained(chosen, plan.work_root)
    panel._pump.tick()
    assert (chosen / "Direct.m4b").is_file()
    assert not (chosen / "M4B-Maker-1").exists()
    assert not output_base.exists(), "no standard run was reserved"
    assert not plan.work_root.exists(), "the operation-owned staging is gone"


def test_an_invalid_custom_destination_reserves_nothing(make_panel, tmp_path, output_base):
    root = tmp_path / "Library"
    tracks(root / "A", "01.mp3")
    panel = make_panel()
    import_folder(panel, root)
    panel.var_custom_dest.set(True)
    panel.var_custom_path.set(str(tmp_path / "missing"))
    # v0.8.2: the folder is validated off the Tk thread; the press is accepted and the refusal arrives by the pump.
    assert panel.build() is True
    wait_until_prepared(panel)
    assert make_panel.dialogs[-1][0] == "error"
    assert not output_base.exists() and panel.run is None
    assert processing_workers(panel) == [] and not panel.is_running
    assert panel.status.status_text == m4b_maker.STATUS_PREPARATION_FAILED


def test_one_failed_book_does_not_stop_the_next_and_statuses_come_from_the_result(
        make_panel, tmp_path, output_base):
    root = tmp_path / "Library"
    tone(root / "A" / "01.mp3")
    touch(root / "B" / "01.mp3", "not audio")
    tone(root / "C" / "01.mp3")
    panel = make_panel()
    import_folder(panel, root)
    assert panel.build() is True
    wait_until_prepared(panel)
    panel._pump.tick()
    result = panel.last_result
    assert result.state is JobState.COMPLETED_WITH_FAILURES
    ids = [book.book_id for book in panel.workspace.books]
    assert [panel.book_status_for(i) for i in ids] == [
        m4b_maker.STATUS_COMPLETED, m4b_maker.STATUS_FAILED, m4b_maker.STATUS_COMPLETED]
    assert [d for _i, d in result.dispositions] == [
        BookDisposition.SUCCEEDED, BookDisposition.FAILED, BookDisposition.SUCCEEDED]
    from act.core.jobs import JobAction

    assert panel.jobs.controls.availability()[JobAction.RETRY_FAILED] is True


def test_retry_failed_reruns_only_the_failed_book_from_the_frozen_run(make_panel, tmp_path,
                                                                       output_base):
    root = tmp_path / "Library"
    tone(root / "A" / "01.mp3")
    bad = touch(root / "B" / "01.mp3", "not audio")
    panel = make_panel()
    import_folder(panel, root)
    panel.build()
    wait_until_prepared(panel)
    panel._pump.tick()
    plan = panel.last_plan
    published_a = plan.books[0].published
    before = (sha(published_a), published_a.stat().st_mtime_ns)
    # Repair the source in place and edit the workspace every way there is.
    tone(bad)
    panel.set_book_field("title", "Renamed")
    panel.on_remove(True)
    assert panel.retry_failed() is True
    assert panel.last_plan is plan and len(panel.run.attempts) == 2
    assert [b.book_id for b in panel.run.attempts[1].books] == [plan.books[1].book_id]
    panel._pump.tick()
    result = panel.last_result
    assert result.state is JobState.SUCCEEDED
    assert plan.books[1].published.is_file()
    assert (sha(published_a), published_a.stat().st_mtime_ns) == before
    assert len(list((output_base / "M4B-Maker-Outputs").iterdir())) == 1, "no new run"


def test_pause_resume_and_cancel_reach_the_shared_controller(make_panel, tmp_path, output_base):
    root = tmp_path / "Library"
    tone(root / "A" / "01.mp3")
    tone(root / "B" / "01.mp3")
    calls: list[str] = []

    class Recording(batch.MakerRun):
        def pause(self):
            calls.append("pause")
            super().pause()

        def resume(self):
            calls.append("resume")
            super().resume()

        def cancel(self):
            calls.append("cancel")
            super().cancel()

    threads = RecordingThreads()
    panel = make_panel(thread_factory=threads, run_factory=Recording)
    import_folder(panel, root)
    # A processing worker that does not start: the run stays RUNNING for inspection (v0.8.2: the preparation runs).
    panel._thread_factory = RecordingThreads(kind=ParkedProcessing)
    assert panel.build() is True
    wait_until_prepared(panel)
    assert panel.is_running
    controller = panel.job_controller
    panel.pause()
    assert controller.state is JobState.PAUSE_REQUESTED
    panel.resume()
    assert controller.state is JobState.RUNNING
    panel.cancel()
    assert controller.state is JobState.CANCEL_REQUESTED
    assert calls == ["pause", "resume", "cancel"]
    # Now the worker runs and honours the cancel at its first checkpoint.
    processing_bodies(panel)[0]()
    panel._pump.tick()
    result = panel.last_result
    assert result.state is JobState.CANCELLED
    assert [d for _i, d in result.dispositions] == [BookDisposition.NOT_ATTEMPTED] * 2
    assert panel.book_status_for(panel.workspace.books[0].book_id) == m4b_maker.STATUS_NOT_ATTEMPTED


def test_the_ui_locks_through_the_shared_matrix_while_running(make_panel, tmp_path, output_base):
    root = tmp_path / "Library"
    tone(root / "A" / "01.mp3")
    panel = make_panel()
    import_folder(panel, root)
    panel._thread_factory = RecordingThreads(kind=ParkedProcessing)
    assert panel.build() is True
    wait_until_prepared(panel)
    assert panel.lock_group.last_applied
    assert "disabled" in panel.btn_build.state()
    assert "disabled" in panel.btn_import_folder.state()
    assert "disabled" in panel.btn_add_files.state()
    assert "disabled" in panel.navigator.buttons[BookNavigator.ADD].state()
    assert panel.book_field_enabled("title") is False
    assert not panel.book_artwork.enabled
    processing_bodies(panel)[0]()
    panel._pump.tick()
    assert "disabled" not in panel.btn_build.state()
    assert "disabled" not in panel.btn_import_folder.state()


def test_the_worker_body_reaches_no_tk(make_panel, tmp_path, output_base):
    root = tmp_path / "Library"
    tone(root / "A" / "01.mp3")
    panel = make_panel()
    import_folder(panel, root)
    panel._thread_factory = RecordingThreads(kind=ParkedProcessing)
    assert panel.build() is True
    wait_until_prepared(panel)
    body = processing_bodies(panel)[0]
    raised: list[BaseException] = []

    def run():
        try:
            body()
        except BaseException as exc:  # noqa: BLE001
            raised.append(exc)

    worker = threading.Thread(target=run, name="maker-ui-test")
    worker.start()
    worker.join(timeout=60)
    assert not worker.is_alive() and not raised
    panel._pump.tick()
    assert panel.last_result is not None and panel.last_result.state is JobState.SUCCEEDED


# --------------------------------------------------------------------------- #
# Log, layout and presentation
# --------------------------------------------------------------------------- #


def test_one_summary_detailed_region_and_no_whole_form_scrollbar(make_panel):
    panel = make_panel()
    assert isinstance(panel.log, job_ui.SummaryDetailsView)
    assert len(widgets_of(panel, tk.Text)) == 3, "chapter box, Summary, Detailed"
    canvases = widgets_of(panel, tk.Canvas)
    assert canvases == [], "no whole-tool canvas scroller"
    scrollbars = widgets_of(panel, ttk.Scrollbar)
    assert len(scrollbars) == 4, "track list, chapter titles, Summary, Detailed"


@windows_only
def test_the_windows_minimum_geometry_keeps_every_region_reachable(tk_root, make_panel):
    """Deiconified: ``winfo_ismapped`` on a withdrawn toplevel says nothing.

    A claim about the accepted Windows composition at the Windows minimum, so
    Windows only (v0.6.4 Phase 13): the Windows bundle asked for through the
    theme seam on a Mac still draws with native aqua buttons, entries and
    fonts (``clam`` + the system font, no Segoe UI), where the row navigator
    alone runs to ~936 px and the Shared/Book band asks for ~1080 — numbers
    that describe the host's metrics, not the composition. The aqua
    composition has its own gate in ``test_m4b_layout.py``.
    """
    panel = make_panel()
    tk_root.deiconify()
    try:
        panel.pack(fill="both", expand=True)
        tk_root.geometry("920x600")
        for _ in range(6):
            tk_root.update_idletasks()
            tk_root.update()
        height, width = tk_root.winfo_height(), tk_root.winfo_width()
        top, left = tk_root.winfo_rooty(), tk_root.winfo_rootx()
        assert width >= 920 and height >= 600
        for widget in (panel.btn_build, panel.jobs.controls.frame, panel.log.frame,
                       panel.navigator.frame, panel.btn_import_folder, panel.chk_custom_dest,
                       panel.check_fast_first, panel.track_list, panel.chapter_text,
                       panel.book_artwork.btn_choose, panel.book_entries["output_filename"],
                       panel.navigator.buttons[BookNavigator.REMOVE]):
            assert widget.winfo_ismapped(), widget
            bottom = widget.winfo_rooty() - top + widget.winfo_height()
            right = widget.winfo_rootx() - left + widget.winfo_width()
            assert bottom <= height + 1, (widget, bottom, height)
            assert right <= width + 1, (widget, right, width)
        # The Shared/Book band is the row this panel widened (five text fields
        # against the MP3 Tool's four); it must fit inside the padded 920.
        assert panel.surface.frame.winfo_reqwidth() <= 900, panel.surface.frame.winfo_reqwidth()
    finally:
        panel.pack_forget()
        tk_root.withdraw()


def _aqua_bundle(root) -> dict:
    """The macOS bundle inherits native controls through its own namespace."""
    return appearance.build_bundle(ttk.Style(root), appearance.LIGHT,
                                   platform="darwin", root=root)


def test_aqua_uses_the_stacked_hints_through_the_existing_seam(tk_root):
    aqua = {"mode": "aqua", "geometry": ui_theme.DEFAULT_GEOMETRY,
            "min_size": ui_theme.AQUA_MIN_SIZE,
            "metrics": {"navigator_layout": "stacked", "actions_layout": "stacked",
                        "artwork_buttons": "natural", "content_pad": 12}}
    panel = m4b_maker.M4BMakerUI(tk_root, theme=aqua, effective_config=make_config(),
                                 thread_factory=RecordingThreads(),
                                 choose_files=lambda: (), choose_folder=lambda: (),
                                 appearance_bundle=_aqua_bundle(tk_root))
    try:
        assert panel.navigator.layout == "stacked"
        name = panel.appearance_bundle["styles"]["button_green"]
        assert str(panel.btn_build.cget("style")) == name
        assert_aqua_button_layout(ttk.Style(tk_root), panel.appearance_bundle, name, "green")
        assert str(panel.book_artwork.btn_choose.cget("width")) in ("", "0")
        # Without the Phase 13 hints the composition is the compact one
        # (v0.6.6 Phase 7): the options on one line, and the Book-only row
        # the full width beneath the artwork, its Title stretching.
        assert panel.chk_custom_dest.grid_info()["row"] == 0
        assert panel.chk_custom_dest.grid_info()["column"] == 4
        assert panel.book_artwork.frame.grid_info()["rowspan"] == 2
        own = panel.book_entries["title"].master
        assert own.grid_info()["row"] == 2 and own.grid_info()["columnspan"] == 6
        assert int(panel.book_entries["title"].cget("width")) == 12
        assert panel.book_entries["title"].grid_info()["sticky"] == "ew"
    finally:
        panel.close()
        panel.destroy()


def test_the_phase_13_aqua_hints_fold_the_composition_through_the_same_seam(tk_root):
    """v0.6.4 Phase 13 (macOS parity): the real aqua bundle's hints, read with
    the Windows values as defaults. Measured in the real shell by
    ``test_m4b_layout.py``; pinned here as the seam's contract on any host."""
    aqua = {"mode": "aqua", "geometry": ui_theme.AQUA_GEOMETRY,
            "min_size": ui_theme.AQUA_MIN_SIZE,
            "metrics": {"navigator_layout": "stacked", "actions_layout": "stacked",
                        "artwork_buttons": "natural", "content_pad": 12,
                        "field_label_wrap": 155, "field_label_wrap_narrow": 100,
                        "field_label_wrap_short": 110,
                        "import_band_layout": "compact", "group_pad": 4, "field_gap": 6,
                        "book_fields_span": "wide", "options_layout": "stacked",
                        # Editor-only hints the Maker must ignore.
                        "field_columns": 4, "actions_columns": 2,
                        "navigator_layout_one_action": "row"}}
    panel = m4b_maker.M4BMakerUI(tk_root, theme=aqua, effective_config=make_config(),
                                 thread_factory=RecordingThreads(),
                                 choose_files=lambda: (), choose_folder=lambda: (),
                                 appearance_bundle=_aqua_bundle(tk_root))
    try:
        assert panel.navigator.layout == "stacked", "a three-action navigator still stacks"
        # Import band: the status bar keeps its width, the hint yields.
        top = panel.btn_import_folder.master
        assert int(top.grid_columnconfigure(2)["weight"]) == 0
        assert int(top.grid_columnconfigure(3)["weight"]) == 1
        assert panel.output_label.grid_info()["sticky"] == "ew"
        assert panel.import_status.frame.grid_info()["sticky"] == "w"
        # Five fields stay on one line; the Silence caption folds at the
        # short width, the others at the narrow one.
        assert panel.surface.field_columns == 5 and panel.surface.field_lines == 1
        assert int(panel.surface._row("silence").label.cget("wraplength")) == 110
        assert int(panel.surface._row("artist").label.cget("wraplength")) == 100
        # The Book-only row runs the full width beneath the artwork, its
        # Title stretching; Series Part and Output Filename keep their widths.
        assert panel.book_artwork.frame.grid_info()["rowspan"] == 2
        own = panel.book_entries["title"].master
        assert own.grid_info()["row"] == 2 and own.grid_info()["columnspan"] == 6
        assert panel.book_entries["title"].grid_info()["sticky"] == "ew"
        assert int(own.grid_columnconfigure(1)["weight"]) == 1
        assert int(panel.book_entries["series_part"].cget("width")) == 5
        assert int(panel.book_entries["output_filename"].cget("width")) == 16
        # The destination toggle has its own line; its path row appears beneath.
        assert panel.chk_custom_dest.grid_info()["row"] == 1
        assert panel.chk_custom_dest.grid_info()["column"] == 0
        assert not panel.customrow.winfo_manager()
        panel.var_custom_dest.set(True)
        panel._on_custom_dest_change()
        assert panel.customrow.grid_info()["row"] == 2
        panel.var_custom_dest.set(False)
        panel._on_custom_dest_change()
        assert not panel.customrow.winfo_manager()
        assert str(panel.btn_build.cget("style")) == panel.appearance_bundle["styles"]["button_green"]
    finally:
        panel.close()
        panel.destroy()


def test_the_panel_asks_for_compact_styles_and_declares_no_colour_or_platform_branch(
        make_panel, tk_root):
    """v0.6.6 Phase 7: every widget is on the shared compact system, never on
    ``ACT.*`` and never on a generic style; Build is the one run action, the
    compact button with the restrained accent outline, and no button is a
    filled primary."""
    bundle = appearance.build_bundle(ttk.Style(tk_root), appearance.LIGHT,
                                     platform="win32", root=tk_root)
    panel = make_panel(appearance_bundle=bundle)
    styles = bundle["styles"]
    assert str(panel.cget("style")) == styles["window"]
    assert str(panel.btn_build.cget("style")) == styles["button_green"]
    assert str(panel.btn_build.cget("default")) == "active"
    assert [b for b in widgets_of(panel, ttk.Button)
            if str(b.cget("default")) == "active"] == [panel.btn_build]
    assert str(panel.navigator.frame.cget("style")).startswith("Compact.")
    generic = [str(w) for w in widgets_of(panel, ttk.Widget) if not str(w.cget("style"))]
    assert generic == [], f"widgets left on generic styles: {generic}"
    act = [str(w) for w in widgets_of(panel, ttk.Widget)
           if str(w.cget("style")).startswith("ACT.")]
    assert act == [], f"widgets still on the retired ACT interior: {act}"
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    literals = {node.value for node in ast.walk(tree)
                if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    for hexish in literals:
        assert not (hexish.startswith("#") and len(hexish) in (4, 7)), hexish
    names = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert "platform" not in names and "sys.platform" not in literals
    calls = {ast.unparse(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    assert not any(c.endswith("theme_use") or c.endswith("Style().configure") for c in calls)


# --------------------------------------------------------------------------- #
# Structure: thin adapter, the four layers, one framework
# --------------------------------------------------------------------------- #


def test_the_panel_composes_the_four_layers_and_defines_no_business_rule():
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            modules.add(node.module or "")
            modules |= {f"{node.module}.{alias.name}" for alias in node.names}
    for required in ("act.core.book_workspace", "act.ui.book_workspace_ui", "act.ui.job_ui",
                     "act.core.jobs", "act.core.importing.import_coordination", "act.core.importing.importing",
                     "act.features.m4b_maker.workflow", "act.features.m4b_maker.plan",
                     "act.features.m4b_maker.batch", "act.ui.artwork_picker"):
        assert required in modules, required
    for banned in ("wave", "json", "act.media.ffmpeg.utils",
                   "act.media.metadata", "act.media.m4b.tags", "act.media.m4b.chapter_titles",
                   "mutagen", "act.features.mp3.workflow",
                   "act.features.mp3.plan", "act.features.mp3.processing", "act.features.mp3.panel",
                   "act.features.m4b_metadata.panel"):
        assert banned not in modules, banned
    declared = {node.name for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    for gone in ("_build_worker", "_pump_queue", "run_fast_concat", "run_safe_concat",
                 "normalize_to_wav", "create_silence_wav", "compute_starts_total_fast",
                 "compute_audio_starts_with_silence", "ffprobe_duration_ms", "compute_titles",
                 "normalize_title", "strip_leading_numbers", "build_ffmetadata_from_starts",
                 "write_concat_list", "wav_duration_ms", "natural_key", "disable_inputs"):
        assert gone not in declared, gone
    for owned_elsewhere in ("BookNavigator", "SharedMetadataSurface", "ArtworkControl",
                            "JobController", "JobAdapter", "MakerRun", "Attempt",
                            "ImportedFileManager", "ImportCoordinator", "plan_run",
                            "DestinationPlanner", "SuccessNumbers"):
        assert owned_elsewhere not in declared, owned_elsewhere
    calls = {node.func.attr for node in ast.walk(tree)
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
    for write in ("rmtree", "replace", "unlink", "write_bytes", "Popen", "run"):
        assert write not in calls, write
    names = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    for private in ("_busy", "_cancel_event", "_log_q"):
        assert private not in names, private
    # Exactly one MakerRun construction, one thread start per attempt, no Thread here.
    built = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and ast.unparse(node.func).endswith(("MakerRun", "_run_factory"))]
    assert len(built) == 1, "one MakerRun construction site, through the injectable seam"


def test_the_public_surface_the_launcher_expects_is_intact(tk_root):
    # v0.9.0 P06-C: the tool's key has one definition, in the plan; the panel's unused ``SLUG`` is gone.
    assert callable(m4b_maker.build_ui) and callable(m4b_maker.main)
    assert mp.TOOL_KEY == "m4b_maker"
    ui = m4b_maker.build_ui(ttk.Frame(tk_root))
    try:
        assert isinstance(ui, m4b_maker.M4BMakerUI)
    finally:
        ui.close()
        ui.master.destroy()
