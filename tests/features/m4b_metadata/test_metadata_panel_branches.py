"""M4B Metadata Editor panel branches that had no automated check — v0.7.2 Phase 6, ACT72-053.

Import Folder's "Replace the current Books?" question, a run folder that cannot be reserved, a plan refused after its run
was reserved, the all-unreadable refusal releasing its run folder, Clear Log and the per-action divider, and the remembered
file, folder and image folders. The real panel through its own methods on real M4B files; message boxes and dialogs are
the seams the panel takes, so the panel's decision and wording are what is proved here, not a native dialog.
"""

from __future__ import annotations

from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

from act.core import output_paths  # noqa: E402
from act.core import settings as app_settings  # noqa: E402
from act.core.jobs import JobState  # noqa: E402

from act.features.m4b_metadata import panel as editor  # noqa: E402
from act.features.m4b_metadata import workflow as wf  # noqa: E402
from act.features.m4b_metadata.plan import ACTION_LABELS, EditorAction  # noqa: E402

from test_m4b_metadata_editor_ui import (  # noqa: E402,F401  (fixtures are collected by name)
    container,
    import_folder,
    library,
    make_panel,
    output_base,
    run_action,
    tk_root,
    windows_theme,
)
from test_m4b_metadata_processing import png, sha  # noqa: E402
from test_m4b_maker_ui import wait_until_prepared  # noqa: E402 - v0.8.2: the preparation helper

SAVE = ACTION_LABELS[EditorAction.SAVE_TAGS]  # v0.9.0 P06-E: the labels are the plan's


def settle(panel, rounds: int = 20) -> None:
    for _ in range(rounds):
        panel._pump.tick()
        if not panel._coordinator.is_active:
            return


def sources_of(panel) -> list[str]:
    return [wf.source_of(book).path.name for book in panel.workspace.books if wf.source_of(book) is not None]


def runs_under(output_base: Path) -> list[str]:
    tool = output_base / "M4B-Metadata-Outputs"
    return sorted(path.name for path in tool.iterdir()) if tool.exists() else []


def workers(panel) -> list:
    """The processing workers: not the preparation or release workers (v0.8.2)."""
    return [thread for thread in panel._thread_factory.made
            if str(getattr(thread, "name", "")).startswith("m4b-metadata-")
            and not str(getattr(thread, "name", "")).startswith(("m4b-metadata-prepare-", "m4b-metadata-release-"))]


@pytest.fixture
def isolated_settings(tmp_path):
    app_settings.use_path(tmp_path / "runtime-data" / "settings.json")
    try:
        yield
    finally:
        app_settings.use_path(None)


# --------------------------------------------------------------------------- import (ACT.METADATA.IMPORT)


def test_import_folder_asks_before_replacing_books_and_no_keeps_them(make_panel, container, tmp_path):
    asked: list[tuple[str, str]] = []
    answer = {"value": False}
    panel = make_panel(confirm=lambda title, message: asked.append((title, message)) or answer["value"])
    import_folder(panel, library(container, tmp_path / "Library"))
    settle(panel)
    assert asked == [], "a pristine workspace is replaced without a question"
    before = sources_of(panel)
    assert before == ["Alpha.m4b", "Beta.m4b", "Gamma.m4a"]
    other = tmp_path / "Other"
    other.mkdir()
    (other / "Delta.m4b").write_bytes(container.read_bytes())
    chosen: list[int] = []
    panel._choose_folder = lambda: chosen.append(1) or (str(other),)
    panel.import_folder()
    settle(panel)
    assert [title for title, _ in asked] == ["Replace the current Books?"]
    assert "one Book per file" in asked[0][1]
    assert chosen == [] and sources_of(panel) == before, "No keeps every Book and opens no folder dialog"
    answer["value"] = True
    panel.import_folder()
    settle(panel)
    assert len(asked) == 2 and chosen == [1] and sources_of(panel) == ["Delta.m4b"]


# --------------------------------------------------------------------------- starting a run (ACT.METADATA.RUN-START)


def test_a_run_folder_that_cannot_be_reserved_starts_nothing_and_says_why(make_panel, container, tmp_path, monkeypatch,
                                                                          output_base):
    panel = make_panel()
    import_folder(panel, library(container, tmp_path / "Library"))
    settle(panel)
    hashes = {name: sha(path) for name, path in ((p.name, p) for p in (tmp_path / "Library").rglob("*.m4*"))}

    def refuse(tool_key, **kwargs):
        raise output_paths.OutputPathError("The output folder cannot be created.", "denied for this test")

    monkeypatch.setattr(output_paths, "reserve_run_directory", refuse)
    # v0.8.2: the press is accepted and the run is reserved off the Tk thread; the refusal arrives through the pump.
    assert panel.save() is True
    wait_until_prepared(panel)
    assert make_panel.dialogs[-1] == ("error", "The output folder cannot be created.")
    assert workers(panel) == [] and panel.last_plan is None and panel.run is None and not panel.is_running
    assert panel.job_controller is None, "no run was started"
    assert panel.status.status_text == editor.STATUS_PREPARATION_FAILED
    assert {p.name: sha(p) for p in (tmp_path / "Library").rglob("*.m4*")} == hashes


def test_a_plan_refused_after_reserving_releases_the_empty_run_and_says_why(make_panel, container, tmp_path,
                                                                            monkeypatch, output_base):
    panel = make_panel()
    import_folder(panel, library(container, tmp_path / "Library"))
    settle(panel)

    def refuse(*args, **kwargs):
        raise editor.mp.PlanError("two Books would write the same file")

    monkeypatch.setattr(editor.mp, "plan_run", refuse)
    assert panel.save() is True  # v0.8.2: accepted; planned off the Tk thread
    wait_until_prepared(panel)
    assert make_panel.dialogs[-1] == ("error", f"{SAVE}: two Books would write the same file")
    assert runs_under(output_base) == [], "the run it reserved was empty and is released"
    assert workers(panel) == [] and panel.last_plan is None and not panel.is_running


def test_when_no_imported_file_can_be_read_the_reserved_run_is_released(make_panel, tmp_path, output_base):
    """ACT.METADATA.UNREADABLE: the refusal used to be checked only for "no .m4b written" by a journey."""
    root = tmp_path / "Unreadable"
    root.mkdir()
    (root / "Broken One.m4b").write_bytes(b"not an mp4 container at all")
    (root / "Broken Two.m4b").write_bytes(b"\x00" * 512)
    panel = make_panel()
    import_folder(panel, root)
    settle(panel)
    assert panel.log.summary[-1].endswith("2 could not be read and will be skipped."), panel.log.summary[-1]
    assert panel.save() is True  # v0.8.2: accepted; the plan is found to hold nothing readable off the Tk thread
    wait_until_prepared(panel)
    assert make_panel.dialogs[-1] == ("warning", "None of the imported files could be read, so there is nothing to write.")
    assert runs_under(output_base) == [], "the run folder it reserved is released"
    assert workers(panel) == [] and panel.last_plan is None
    assert (root / "Broken One.m4b").read_bytes() == b"not an mp4 container at all"


# --------------------------------------------------------------------------- declined confirmation (ACT.METADATA.DECLINED)


def type_pending_edits(panel) -> None:
    """Unsaved work of each kind the pages hold: a shared value, a field of Book 1, and on Book 2 a field and chapter
    titles, left with Book 2 showing. Typed through the entries, so the model hears them as it hears a person."""
    panel.surface.set_shared_text("genre", "Pending Genre")
    panel.surface.set_book_text("title", "Pending title of the first Book")
    panel.on_next()
    panel.surface.set_book_text("title", "Pending title of the second Book")
    panel.type_chapter_titles("Pending chapter one\nPending chapter two")


def source_hashes(root: Path) -> dict:
    return {path: sha(path) for path in sorted(root.rglob("*")) if path.is_file()}


def workspace_and_page(panel) -> dict:
    """What a person's unsaved work consists of: the model, and what the pages show of it."""
    return {"workspace": panel.workspace, "store": panel.store, "book_numbers": dict(panel.book_numbers),
            "position": panel.navigator.position_text,
            "shared": {name: panel.surface.shared_value(name) for name in panel.surface.fields},
            "page": {name: panel.book_value(name) for name in panel.surface.fields},
            "chapters": panel.chapter_titles_text(), "source": panel.source_text(), "facts": panel.facts_text(),
            "series": panel.series_readback_text(), "book_status": panel.book_status_text()}


def decline_with_pending_edits(make_panel, container, tmp_path) -> tuple:
    """Three imported Books with unsaved edits; Remove Series Numbering pressed and answered No. Returns the panel, the
    questions asked, and the workspace and page before and after."""
    root = library(container, tmp_path / "Library")
    sources = source_hashes(root)
    asked: list[str] = []
    panel = make_panel(confirm=lambda title, message: asked.append(title) or False)
    import_folder(panel, root)
    assert len(panel.workspace.books) == 3 and asked == [], "the import itself asked nothing"
    type_pending_edits(panel)
    settle(panel)
    before = workspace_and_page(panel)
    assert before["position"] == "Book 2 of 3" and before["shared"]["genre"] == "Pending Genre"
    assert before["page"]["title"] == "Pending title of the second Book"
    assert before["chapters"].startswith("Pending chapter one") and asked == [], "the typing asked nothing"
    assert not panel.btn_remove_numbering.instate(["disabled"]), "the button a person presses is live"

    panel.btn_remove_numbering.invoke()
    settle(panel)
    assert source_hashes(root) == sources, "a source file changed"
    return panel, asked, before, workspace_and_page(panel)


def test_declining_remove_series_numbering_starts_nothing_reserves_nothing_and_writes_nothing(make_panel, container, tmp_path,
                                                                                             output_base, monkeypatch):
    """ACT.METADATA.DECLINED (v0.9.0 D-90-1 E4, closed in D-90-1-R1): the journey ``metadata.confirmation-declined``
    answered No in the real Remove Series Numbering question. Here the panel's own button asks through its confirmation
    seam, the answer is No, and nothing follows: the run stays idle, no run folder is reserved, no worker starts, no file
    anywhere changes, and the workspace with its unsaved edits is exactly as it was."""
    reservations: list = []
    real_reserve = output_paths.reserve_run_directory

    def counting_reserve(*args, **kwargs):
        reservations.append(args)
        return real_reserve(*args, **kwargs)

    monkeypatch.setattr(output_paths, "reserve_run_directory", counting_reserve)

    panel, asked, before, after = decline_with_pending_edits(make_panel, container, tmp_path)

    assert asked == ["Remove series numbering?"], asked
    assert panel.is_running is False and panel.jobs.state is JobState.IDLE
    assert reservations == [] and runs_under(output_base) == [], "no run folder was reserved"
    assert workers(panel) == [] and panel.last_plan is None, "no run was prepared or started"
    assert not output_base.exists() or not any(output_base.rglob("*")), "nothing was written under the output folder"
    assert after == before, "the workspace or what its pages show changed"
    panel.on_previous()
    assert panel.book_value("title") == "Pending title of the first Book", "the other page kept its edit"


def test_a_decline_that_quietly_drops_a_pending_edit_is_seen_by_the_comparison(make_panel, container, tmp_path,
                                                                              output_base, monkeypatch):
    """The control of E4 (D-90-1-R1): a decline that clears one unsaved field still starts no run, reserves nothing and
    writes nothing, so only the before-and-after comparison of the workspace can see it."""
    real = editor.M4BMetadataEditorUI.on_remove_series_numbering

    def declines_and_forgets(panel):
        started = real(panel)
        if not started:
            panel.set_book_field("title", "")
        return started

    monkeypatch.setattr(editor.M4BMetadataEditorUI, "on_remove_series_numbering", declines_and_forgets)
    panel, asked, before, after = decline_with_pending_edits(make_panel, container, tmp_path)

    assert asked == ["Remove series numbering?"] and panel.jobs.state is JobState.IDLE
    assert workers(panel) == [] and runs_under(output_base) == [], "what the earlier assertions look at is untouched"
    assert after != before and after["workspace"] != before["workspace"], "the dropped edit was not seen"


# --------------------------------------------------------------------------- activity log (ACT.METADATA.ACTIVITY-LOG)


def test_each_action_starts_under_its_own_divider_and_clear_log_clears_only_the_view(make_panel, container, tmp_path,
                                                                                    output_base):
    panel = make_panel()
    import_folder(panel, library(container, tmp_path / "Library"))
    settle(panel)
    assert run_action(panel, "save") is True
    first_run = panel.last_plan.run_directory
    assert panel.last_result.state is JobState.SUCCEEDED
    panel.surface.set_shared_text("genre", "New")
    assert run_action(panel, "save") is True
    second_run = panel.last_plan.run_directory
    assert first_run != second_run and panel.last_result.state is JobState.SUCCEEDED
    summary = list(panel.log.summary)
    first = f"{editor.DIVIDER_MARK} {SAVE} — {first_run.name}"
    second = f"{editor.DIVIDER_MARK} {SAVE} — {second_run.name}"
    assert first in summary and second in summary, summary
    a, b = summary.index(first), summary.index(second)
    assert a < b and any(line.startswith(SAVE + ":") for line in summary[a + 1:b]), "the first action's lines sit under its divider"
    assert any(line.startswith(SAVE + ":") for line in summary[b + 1:]), "and the second's under its own, after them"
    result = panel.last_result
    outputs = sorted(path.name for path in second_run.rglob("*") if path.is_file())
    panel.clear_log()
    assert panel.log.summary == () and panel.log.details == ()
    assert panel.log.summary_text.get("1.0", "end-1c") == "" and panel.log.details_text.get("1.0", "end-1c") == ""
    assert panel.last_result is result
    assert sorted(path.name for path in second_run.rglob("*") if path.is_file()) == outputs, "outputs stay"
    panel._pump.tick()
    assert panel.log.summary == (), "a re-render of the same run puts nothing back"


# --------------------------------------------------------------------------- remembered folders (ACT.METADATA.REMEMBERED-FOLDERS)


def test_file_folder_and_image_choices_are_remembered_and_a_vanished_folder_falls_back_to_home(
        make_panel, container, tmp_path, monkeypatch, isolated_settings):
    library_root = library(container, tmp_path / "Library")
    images = tmp_path / "Images"
    picture = png(images / "cover.png")
    home = tmp_path / "TheHome"
    home.mkdir()
    opened: list[tuple[str, str]] = []

    def askdirectory(**kwargs):
        opened.append(("folder", kwargs["initialdir"]))
        return str(library_root)

    def askopenfilenames(**kwargs):
        opened.append(("files", kwargs["initialdir"]))
        return (str(library_root / "More" / "Gamma.m4a"),)

    def ask_artwork(parent, *, initialdir=None, title=""):
        opened.append(("image", str(initialdir)))
        return str(picture)

    monkeypatch.setattr(editor.filedialog, "askdirectory", askdirectory)
    monkeypatch.setattr(editor.filedialog, "askopenfilenames", askopenfilenames)
    monkeypatch.setattr(editor.m4b_artwork_ui, "ask_artwork", ask_artwork)
    monkeypatch.setattr(editor.Path, "home", classmethod(lambda cls: home))
    panel = make_panel(choose_folder=None, choose_files=None, choose_artwork=None)

    panel.import_folder()
    settle(panel)
    assert opened[-1] == ("folder", str(home)) and app_settings.get(editor.KEY_INPUT_DIR) == str(library_root)
    panel.add_files()
    settle(panel)
    assert opened[-1] == ("files", str(library_root)), "the file dialog opens where the folder dialog chose"
    assert app_settings.get(editor.KEY_INPUT_DIR) == str(library_root / "More")
    panel.choose_shared_artwork()
    assert opened[-1] == ("image", str(home)) and app_settings.get(editor.KEY_COVER_DIR) == str(images)
    panel.choose_shared_artwork()
    assert opened[-1] == ("image", str(images)), "the image dialog opens where the last image was"

    picture.unlink()
    images.rmdir()
    panel.choose_shared_artwork()
    assert opened[-1] == ("image", str(home)), "a folder that is gone falls back to home"
    monkeypatch.setattr(editor.filedialog, "askdirectory", lambda **kwargs: opened.append(("folder", kwargs["initialdir"])) or "")
    app_settings.set(editor.KEY_INPUT_DIR, str(tmp_path / "Gone"))
    panel.import_folder()
    assert opened[-1] == ("folder", str(home))
