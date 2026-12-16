"""The M4B Metadata Editor batch runner — v0.6.4 Phase 9.

``m4b/metadata/m4b_metadata_batch.py`` runs one frozen Editor ``RunPlan`` through
the shared job architecture with no panel involved: one ``JobController`` and
one ``JobReporter`` per attempt, the Phase 9 engine per Book in frozen order,
continue-on-failure, the Plan 6 ``WorkspaceRunResult`` and Retry Failed, and
the shared success-only ``SuccessNumbers`` for Series auto-number. Pause,
Resume and Cancel are the controller's requests, honoured at checkpoints.

Media are the Phase 7 fixtures (real tiny FFmpeg-built containers); every
test proves the sources are never written.
"""

from __future__ import annotations

import ast
import threading
import time
from pathlib import Path

import pytest

from act.media.m4b import tags as m4b_tags
from act.media.m4b import chapter_titles as m4b_chapter_titles
from act.core.book_workspace import BookDisposition, WorkspaceRunResult, remove_book
from act.core.importing.importing import IdFactory
from act.core.job_reporting import JobEventKind
from act.core.jobs import JobController, JobState
from act.runtime.process import subprocess_utils as sp

from act.features.m4b_metadata import batch
from act.features.m4b_metadata import plan as mp
from act.features.m4b_metadata import processing as proc
from act.features.m4b_metadata import workflow as wf
from act.features.m4b_metadata.batch import Attempt, BatchError, EditorRun
from act.features.m4b_metadata.plan import EditorAction, EditorRunOptions

from test_m4b_metadata_processing import (  # noqa: F401 - fixtures by import
    audio_md5, build, container, plan, png, reserve, sha, shared_with, sources,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
SRC = REPO_ROOT / "src"
MODULE = SRC / "act" / "features" / "m4b_metadata" / "batch.py"

_IDS = IdFactory("eb-")


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #


class Events:
    """Everything the reporter published, in order. No queue, no thread hop."""

    def __init__(self) -> None:
        self.seen = []

    def __call__(self, event) -> None:
        self.seen.append(event)

    def of(self, kind):
        return [e for e in self.seen if e.kind == kind]


def three_books(container, sources, reserve, *, action=EditorAction.SAVE_TAGS,
                genre="Shared G", **options):
    """Three tagged Books with a Shared Genre so every Save writes something."""
    space, store = build(container, sources,
                         ("A.m4b", dict(title="A", series="Saga", series_part="7")),
                         ("B.m4b", dict(title="B", series="Saga", series_part="8")),
                         ("C.m4b", dict(title="C", series="Saga", series_part="9")))
    if genre:
        space = shared_with(space, genre=genre)
    made = plan(space, store, reserve, action, EditorRunOptions(**options))
    return made, space, store


def make_run(made: mp.RunPlan, **kwargs) -> tuple[EditorRun, Events]:
    events = Events()
    run = EditorRun(made, id_factory=_IDS, clock=time.monotonic, publish=events, **kwargs)
    return run, events


def break_tags_of(monkeypatch, entry: mp.BookPlan) -> None:
    """Make exactly one Book's tag write fail, through the shared writer seam."""
    real = m4b_tags.write_m4b_tags

    def broken(path, tags, total=None):
        if Path(path) == entry.staged:
            raise RuntimeError("tag write refused")
        return real(path, tags, total=total)

    monkeypatch.setattr(m4b_tags, "write_m4b_tags", broken)


def dispositions(result: WorkspaceRunResult) -> list[BookDisposition]:
    return [d for _id, d in result.dispositions]


def series_part(path: Path) -> str:
    return str(m4b_tags.read_m4b_tags(path).get("series_part", "") or "")


def source_hashes(made: mp.RunPlan) -> dict[str, str]:
    return {entry.book_id: sha(entry.source) for entry in made.books}


def wait_for(predicate, *, seconds: float = 10.0) -> None:
    deadline = time.monotonic() + seconds
    while not predicate():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


# --------------------------------------------------------------------------- #
# One batch: frozen order, continue after failure, correct settlement
# --------------------------------------------------------------------------- #


def test_all_books_succeed_in_frozen_order_under_one_controller(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve)
    before = source_hashes(made)
    run, events = make_run(made)
    attempt = run.start()
    assert isinstance(attempt, Attempt)
    assert isinstance(attempt.controller, JobController)
    assert attempt.controller.state is JobState.RUNNING
    result = attempt.run()
    assert isinstance(result, WorkspaceRunResult)
    assert result.state is JobState.SUCCEEDED
    assert dispositions(result) == [BookDisposition.SUCCEEDED] * 3
    assert [entry.published.is_file() for entry in made.books] == [True, True, True]
    assert all(m4b_tags.read_m4b_tags(e.published)["genre"] == "Shared G" for e in made.books)
    assert run.result is result and run.active is None
    assert attempt.controller.state is JobState.SUCCEEDED
    assert {e.run_id for e in events.seen} == {attempt.run_id}
    assert events.of(JobEventKind.COMPLETED)[-1].state is JobState.SUCCEEDED
    stages = [e.stage for e in events.of(JobEventKind.STAGE_CHANGED) if e.stage.startswith("book-")]
    assert stages == ["book-1", "book-2", "book-3"]
    assert len(events.of(JobEventKind.OUTPUT_LOCATION)) >= 3
    assert source_hashes(made) == before, "sources never written"
    assert not made.work_root.exists(), "the work area is gone once every Book is done"


def test_a_failed_book_does_not_stop_later_books(container, sources, reserve, monkeypatch):
    made, _, _ = three_books(container, sources, reserve)
    b = made.books[1]
    break_tags_of(monkeypatch, b)
    run, events = make_run(made)
    result = run.start().run()
    assert result.state is JobState.COMPLETED_WITH_FAILURES
    assert dispositions(result) == [BookDisposition.SUCCEEDED, BookDisposition.FAILED,
                                    BookDisposition.SUCCEEDED]
    assert made.books[0].published.is_file() and made.books[2].published.is_file()
    assert not b.published.exists() and not b.staging_dir.exists()
    failed = result.result_for(b.book_id)
    assert failed.state is JobState.COMPLETED_WITH_FAILURES
    assert set(failed.retryable_ids) == {b.occurrence_id}, "attributed to the real occurrence"
    assert result.retryable_book_ids == (b.book_id,)
    failures = events.of(JobEventKind.FAILURE)
    assert failures and all(e.item_id == b.occurrence_id for e in failures)
    assert all(e.stage == "tags" for e in failures)


def test_a_fatal_book_failure_is_item_less_and_not_retryable(container, sources, reserve):
    bad_art = sources / "art.png"
    bad_art.write_bytes(b"not an image")
    space, store = build(container, sources, ("A.m4b", {}), ("B.m4b", {}))
    space = wf.set_book_field(space, "artwork", str(bad_art)).workspace
    made = plan(space, store, reserve)
    run, _ = make_run(made)
    result = run.start().run()
    assert result.state is JobState.COMPLETED_WITH_FAILURES
    a = result.result_for(made.books[0].book_id)
    assert a.state is JobState.FAILED and a.failures.fatal
    assert all(entry.item_id is None for entry in a.failures.records)
    assert not a.has_retryable
    assert result.retryable_book_ids == ()
    assert made.books[1].published.is_file()


def test_an_unreadable_source_keeps_its_skipped_invalid_disposition(container, sources, reserve):
    space, store = build(container, sources, ("A.m4b", dict(title="A")), unreadable=("bad.m4b",))
    space = shared_with(space, genre="G")
    made = plan(space, store, reserve)
    assert len(made.books) == 1
    run, _ = make_run(made)
    result = run.start().run()
    assert result.state is JobState.SUCCEEDED
    assert dispositions(result) == [BookDisposition.SUCCEEDED, BookDisposition.SKIPPED_INVALID]
    assert (sources / "bad.m4b").read_bytes() == b"not an mp4"


def test_the_worker_body_runs_exactly_once_per_attempt(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve)
    run, _ = make_run(made)
    attempt = run.start()
    attempt.run()
    with pytest.raises(BatchError):
        attempt.run()
    with pytest.raises(BatchError):
        run.start()


def test_a_second_start_while_an_attempt_is_active_is_refused(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve)
    run, _ = make_run(made)
    run.start()
    with pytest.raises(BatchError):
        run.start()
    with pytest.raises(BatchError):
        run.retry_failed()


def test_the_run_refuses_anything_but_an_editor_plan():
    with pytest.raises(BatchError):
        EditorRun("nope", id_factory=_IDS)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- #
# Series auto-number: success-only, through the shared allocator
# --------------------------------------------------------------------------- #


def test_auto_number_off_preserves_the_source_series_part(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve)
    run, _ = make_run(made)
    assert run.numbers is None
    run.start().run()
    assert [series_part(e.published) for e in made.books] == ["7", "8", "9"]


def test_auto_number_gives_consecutive_parts_to_successes_only(container, sources, reserve,
                                                               monkeypatch):
    made, _, _ = three_books(container, sources, reserve, auto_number=True, start_part_text="5")
    b = made.books[1]
    break_tags_of(monkeypatch, b)
    run, events = make_run(made)
    assert run.numbers.next_number == 5
    result = run.start().run()
    assert dispositions(result) == [BookDisposition.SUCCEEDED, BookDisposition.FAILED,
                                    BookDisposition.SUCCEEDED]
    assert series_part(made.books[0].published) == "5"
    assert series_part(made.books[2].published) == "6", "the failure consumed no number"
    assert run.numbers.consumed == 2 and run.numbers.next_number == 7
    tags = m4b_tags.read_m4b_tags(made.books[2].published)
    assert tags["series"] == "Saga", "the source Series Name stays beside the new part"
    assert [r.part for r in run.attempts[0].records] == [5, None, 6]


def test_clear_all_with_auto_number_numbers_the_cleared_copy(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve, action=EditorAction.CLEAR_ALL_TAGS,
                             genre="", auto_number=True, start_part_text="1")
    run, _ = make_run(made)
    result = run.start().run()
    assert result.state is JobState.SUCCEEDED
    for expected, entry in zip(("1", "2", "3"), made.books):
        tags = m4b_tags.read_m4b_tags(entry.published)
        assert series_part(entry.published) == expected
        assert not tags.get("title") and not tags.get("series")
        assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["Opening", "Closing"]


def test_remove_series_numbering_never_creates_the_allocator(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve,
                             action=EditorAction.REMOVE_SERIES_NUMBERING, genre="",
                             auto_number=True, start_part_text="1")
    assert made.auto_number is False
    run, _ = make_run(made)
    assert run.numbers is None
    result = run.start().run()
    assert result.state is JobState.SUCCEEDED
    for entry in made.books:
        tags = m4b_tags.read_m4b_tags(entry.published)
        assert not tags.get("series_part") and tags["series"] == "Saga"


def test_a_publication_failure_commits_no_number_and_retains_the_candidate(
        container, sources, reserve, monkeypatch):
    made, _, _ = three_books(container, sources, reserve, auto_number=True, start_part_text="1")
    b = made.books[1]
    real = proc.publish_book

    def refuse_b(entry, *, work_root):
        if entry.book_id == b.book_id:
            raise proc.ProcessingError("destination refused", stage="publish", detail="x")
        return real(entry, work_root=work_root)

    monkeypatch.setattr(proc, "publish_book", refuse_b)
    run, _ = make_run(made)
    result = run.start().run()
    assert dispositions(result) == [BookDisposition.SUCCEEDED, BookDisposition.FAILED,
                                    BookDisposition.SUCCEEDED]
    assert run.numbers.consumed == 2
    assert series_part(made.books[2].published) == "2", "B's tentative 2 was never committed"
    assert b.staged.is_file(), "the validated candidate is retained for the retry"
    assert series_part(b.staged) == "2", "it still carries the stale tentative part"
    assert not b.published.exists()
    assert result.retryable_book_ids == (b.book_id,)


# --------------------------------------------------------------------------- #
# Retry Failed
# --------------------------------------------------------------------------- #


def test_retry_failed_reruns_only_the_failed_book_and_takes_the_next_part(
        container, sources, reserve, monkeypatch):
    made, _, _ = three_books(container, sources, reserve, auto_number=True, start_part_text="1")
    b = made.books[1]
    break_tags_of(monkeypatch, b)
    run, events = make_run(made)
    first = run.start().run()
    assert dispositions(first) == [BookDisposition.SUCCEEDED, BookDisposition.FAILED,
                                   BookDisposition.SUCCEEDED]
    before = {e.book_id: (sha(e.published), e.published.stat().st_mtime_ns)
              for e in (made.books[0], made.books[2])}
    consumed = run.numbers.consumed
    monkeypatch.undo()
    retry = run.retry_failed()
    assert isinstance(retry, Attempt) and retry.is_retry
    assert run.numbers.consumed == consumed and run.numbers.next_number == 3
    assert [entry.book_id for entry in retry.books] == [b.book_id]
    assert retry.run_id == events.seen[0].run_id, "a retry is a new attempt at the same run"
    assert retry.controller is not run.attempts[0].controller

    result = retry.run()
    assert result.state is JobState.SUCCEEDED
    assert dispositions(result) == [BookDisposition.SUCCEEDED] * 3
    assert b.published.is_file() and series_part(b.published) == "3"
    assert run.numbers.consumed == 3
    assert {e.book_id: (sha(e.published), e.published.stat().st_mtime_ns)
            for e in (made.books[0], made.books[2])} == before, "successes untouched"
    assert result.result_for(made.books[0].book_id) is first.result_for(made.books[0].book_id)


def test_a_retained_candidate_gets_its_stale_part_rewritten_before_publication(
        container, sources, reserve, monkeypatch):
    made, _, _ = three_books(container, sources, reserve, auto_number=True, start_part_text="1")
    b = made.books[1]
    real = proc.publish_book

    def refuse_b_once(entry, *, work_root):
        if entry.book_id == b.book_id and not refuse_b_once.done:
            refuse_b_once.done = True
            raise proc.ProcessingError("destination refused", stage="publish", detail="x")
        return real(entry, work_root=work_root)

    refuse_b_once.done = False
    monkeypatch.setattr(proc, "publish_book", refuse_b_once)
    ran: list[str] = []
    real_stage = proc.stage_book

    def spy_stage(entry, **kwargs):
        ran.append(entry.book_id)
        return real_stage(entry, **kwargs)

    monkeypatch.setattr(proc, "stage_book", spy_stage)
    run, _ = make_run(made)
    run.start().run()
    assert series_part(b.staged) == "2"
    ran.clear()
    result = run.retry_failed().run()
    assert result.state is JobState.SUCCEEDED
    assert ran == [], "the retained, validated candidate was reused; nothing re-copied"
    assert series_part(b.published) == "3"
    assert not b.staged.exists() and not b.staging_dir.exists()


def test_retry_reuses_the_retained_candidate_when_the_source_has_vanished(
        container, sources, reserve, monkeypatch):
    """A retained candidate already proved against the source once must not
    need the source again: Retry Failed still publishes it after the source
    disappears (ejected, moved, or otherwise unreadable) between attempts."""
    made, _, _ = three_books(container, sources, reserve, auto_number=True, start_part_text="1")
    b = made.books[1]
    real = proc.publish_book

    def refuse_b(entry, *, work_root):
        if entry.book_id == b.book_id:
            raise proc.ProcessingError("destination refused", stage="publish", detail="x")
        return real(entry, work_root=work_root)

    monkeypatch.setattr(proc, "publish_book", refuse_b)
    run, _ = make_run(made)
    first = run.start().run()
    assert dispositions(first) == [BookDisposition.SUCCEEDED, BookDisposition.FAILED,
                                    BookDisposition.SUCCEEDED]
    assert b.staged.is_file(), "the validated candidate is retained for the retry"
    monkeypatch.undo()

    b.source.unlink()
    assert not b.source.exists(), "the source is gone before the retry runs"

    result = run.retry_failed().run()
    assert result.state is JobState.SUCCEEDED
    assert dispositions(result) == [BookDisposition.SUCCEEDED] * 3
    assert b.published.is_file() and series_part(b.published) == "3"
    assert not b.staged.exists() and not b.staging_dir.exists()


def test_retry_uses_the_original_frozen_plan_whatever_changed_since(container, sources, reserve,
                                                                     monkeypatch):
    made, space, _ = three_books(container, sources, reserve, auto_number=True,
                                 start_part_text="1")
    b = made.books[1]
    break_tags_of(monkeypatch, b)
    run, _ = make_run(made)
    run.start().run()
    monkeypatch.undo()
    edited = wf.set_book_field(space, "title", "Renamed").workspace
    edited = shared_with(edited, genre="Other", series="Other Saga")
    edited = remove_book(edited, id_factory=_IDS).workspace
    assert edited.count == 2
    retry = run.retry_failed()
    assert retry.books[0] is b, "the same frozen BookPlan object"
    result = retry.run()
    assert result.state is JobState.SUCCEEDED
    tags = m4b_tags.read_m4b_tags(b.published)
    assert tags["title"] == "B" and tags["genre"] == "Shared G" and tags["series"] == "Saga"
    assert tags["series_part"] == "3"


def test_retry_is_refused_when_nothing_is_retryable(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve)
    run, _ = make_run(made)
    with pytest.raises(BatchError):
        run.retry_failed()
    run.start().run()
    with pytest.raises(BatchError):
        run.retry_failed()


# --------------------------------------------------------------------------- #
# Pause / Resume / Cancel through the shared controller
# --------------------------------------------------------------------------- #


def test_pause_is_acknowledged_at_a_checkpoint_and_resume_continues(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve)
    run, events = make_run(made)
    attempt = run.start()
    asked = {"done": False}

    def on_event(event):
        if event.kind is JobEventKind.OUTPUT_LOCATION and not asked["done"]:
            asked["done"] = True
            run.pause()

    run.add_listener(on_event)
    worker = threading.Thread(target=attempt.run, name="editor-batch-test")
    worker.start()
    wait_for(lambda: attempt.controller.state is JobState.PAUSED)
    states = [e.state for e in events.of(JobEventKind.STATE_CHANGED)]
    assert JobState.PAUSE_REQUESTED in states and states[-1] is JobState.PAUSED
    assert not made.books[2].published.exists(), "nothing runs while paused"
    run.resume()
    worker.join(timeout=30)
    assert not worker.is_alive()
    assert run.result.state is JobState.SUCCEEDED
    assert dispositions(run.result) == [BookDisposition.SUCCEEDED] * 3


def test_cancel_stops_at_the_next_checkpoint_and_leaves_the_rest_not_attempted(
        container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve)
    run, events = make_run(made)
    attempt = run.start()

    def on_event(event):
        if event.kind is JobEventKind.OUTPUT_LOCATION:
            run.cancel()

    run.add_listener(on_event)
    result = attempt.run()
    assert result.state is JobState.CANCELLED
    assert dispositions(result) == [BookDisposition.SUCCEEDED, BookDisposition.NOT_ATTEMPTED,
                                    BookDisposition.NOT_ATTEMPTED]
    assert made.books[0].published.is_file()
    assert not made.books[1].published.exists() and not made.books[2].published.exists()
    assert not made.work_root.exists() or not any(made.work_root.iterdir())
    assert events.of(JobEventKind.CANCELLED)
    assert attempt.controller.state is JobState.CANCELLED
    assert result.not_attempted_count == 2


@pytest.mark.parametrize("numbered, read", [(False, 1), (False, 2), (False, 3), (True, 4), (True, 5), (True, 6)])
def test_a_cancel_that_stops_the_read_back_is_a_cancel_never_a_failed_book(
        container, sources, reserve, monkeypatch, numbered, read):
    """v0.9.0 P05-E: each ffprobe read of the last Book's check in turn (after the action, and again after its number). On
    macOS those reads are children the run's Cancel stops; the Book read "has no readable audio stream" and was offered to
    Retry Failed, and a run whose last Book it was ended completed with failures."""
    made, _, _ = three_books(container, sources, reserve, auto_number=numbered)
    before, last = source_hashes(made), made.books[2]
    run, events = make_run(made)
    attempt = run.start()
    real, seen = sp.check_output, []

    def check_output(cmd, **kwargs):
        if str(cmd[-1]) in (str(last.staged), str(last.source)):
            seen.append(cmd)
            if len(seen) == read:
                run.cancel()
                return sp.run_supervised(cmd).stdout  # as macOS runs it: the Cancel stops it and is raised
        return real(cmd, **kwargs)

    monkeypatch.setattr(sp, "check_output", check_output)
    result = attempt.run()
    assert len(seen) == read, "the read that was to be stopped was reached, and nothing read after it"
    assert result.state is JobState.CANCELLED and attempt.controller.state is JobState.CANCELLED
    assert dispositions(result) == [BookDisposition.SUCCEEDED] * 2 + [BookDisposition.NOT_ATTEMPTED]
    assert not events.of(JobEventKind.FAILURE) and not result.can_retry_failed
    assert not last.published.exists() and not last.staging_dir.exists()
    assert run.numbers is None or run.numbers.consumed == 2, "a cancelled Book commits no Series Part"
    assert source_hashes(made) == before


def test_cancel_mid_book_publishes_no_partial_work(container, sources, reserve):
    made, _, _ = three_books(container, sources, reserve)
    before = source_hashes(made)
    run, _ = make_run(made)
    attempt = run.start()
    calls = {"n": 0}
    real_checkpoint = attempt.controller.checkpoint

    def checkpoint():
        calls["n"] += 1
        if calls["n"] == 3:      # after the copy landed in staging
            run.cancel()
        real_checkpoint()

    attempt.checkpoint = checkpoint
    result = attempt.run()
    assert result.state is JobState.CANCELLED
    assert dispositions(result) == [BookDisposition.NOT_ATTEMPTED] * 3
    assert not made.books[0].published.exists()
    assert not made.books[0].staging_dir.exists()
    # v0.8.2 application closeout (C): nothing published and nothing to retry, so the empty run folder is given back.
    assert not made.run_directory.exists() and made.run_directory.parent.is_dir()
    assert source_hashes(made) == before


# --------------------------------------------------------------------------- #
# Structure: one framework, Tk-free
# --------------------------------------------------------------------------- #


def test_the_runner_composes_the_shared_framework_and_defines_none_of_it():
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            modules.add(node.module or "")
            modules |= {f"{node.module}.{alias.name}" for alias in node.names}
    for banned in ("tkinter", "threading", "queue", "shutil", "subprocess", "mutagen",
                   "act.ui.job_ui", "act.ui.theme", "act.core.importing.import_coordination",
                   "act.media.ffmpeg.utils",
                   "act.features.m4b_metadata.panel", "act.features.m4b_maker.panel",
                   "act.features.m4b_maker.batch", "act.features.m4b_maker.processing",
                   "act.features.mp3.panel", "act.features.mp3.processing", "act.features.mp3.plan",
                   "act.features.m4b_metadata.workflow", "m4b.m4b_numbering"):
        assert banned not in modules, banned
    for required in ("act.core.jobs", "act.core.book_workspace", "act.core.numbering",
                     "act.media.m4b.tags", "act.features.m4b_metadata.plan",
                     "act.features.m4b_metadata.processing"):
        assert required in modules, required
    # Since v0.7.2 Phase 6D (ACT72-033) the runner opens the attempt's Cancel scope for the remux's FFmpeg steps,
    # and that is all it may use subprocess_utils for: it starts no process itself. v0.8.x P5-I-R3: it also asks the
    # run's settlement (``containment_problem``) before its terminal event -- a question, still no process started.
    via_sp = {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
              and isinstance(node.value, ast.Name) and node.value.id == "sp"}
    assert via_sp <= {"cancellable", "containment_problem", "CONTAINMENT_FAILED_MESSAGE"}, sorted(via_sp)
    declared = {node.name for node in ast.walk(tree)
                if isinstance(node, (ast.ClassDef, ast.FunctionDef))}
    for owned_elsewhere in ("JobController", "JobReporter", "JobEventStream", "RunResult",
                            "FailureRecord", "RetryRequest", "WorkspaceRunResult",
                            "SuccessNumbers", "Tentative", "BookDisposition",
                            "retry_failed_books", "propose", "commit", "stage_book",
                            "publish_book", "build_book", "validate_staged", "plan_run",
                            "capture_workspace_run", "MakerRun"):
        assert owned_elsewhere not in declared, owned_elsewhere
    called = {node.func.id for node in ast.walk(tree)
              if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    called |= {node.func.attr for node in ast.walk(tree)
               if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)}
    for reused in ("retry_failed_books", "propose", "commit", "settle", "stage_book",
                   "publish_book", "validate_staged", "write_m4b_tags", "checkpoint"):
        assert reused in called, reused
    assert "Thread" not in called, "the worker thread is the caller's"
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    names |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    for live in ("WorkspaceSnapshot", "BookJob", "ObservationStore", "StringVar", "current"):
        assert live not in names, live
    sites = [node for node in ast.walk(tree)
             if isinstance(node, ast.Call) and ast.unparse(node.func).endswith("JobController")]
    assert len(sites) == 1
    for loop in (n for n in ast.walk(tree) if isinstance(n, (ast.For, ast.While))):
        assert sites[0] not in ast.walk(loop)


def test_the_runner_is_registered_as_a_plan3_adopter():
    from test_plan3_boundaries import ADOPTED

    assert "act/features/m4b_metadata/batch.py" in ADOPTED


def test_the_editor_panel_now_runs_through_this_module():
    """Phase 9 built the runner behind an untouched panel; v0.6.4 Phase 10 made
    the panel its consumer (the old byte-identity pin retired with the conversion)."""
    from test_plan6_boundaries import EDITOR_PHASE0_HASH, sha256_as_checked_out_on_windows

    panel = SRC / "act" / "features" / "m4b_metadata" / "panel.py"
    assert sha256_as_checked_out_on_windows(panel) != EDITOR_PHASE0_HASH
    tree = ast.parse(panel.read_text(encoding="utf-8"))
    modules = {f"{node.module}.{alias.name}" for node in ast.walk(tree)
               if isinstance(node, ast.ImportFrom) for alias in node.names}
    modules |= {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    modules |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                for alias in node.names}
    assert "act.features.m4b_metadata.batch" in modules
    built = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and ast.unparse(node.func).endswith(("EditorRun", "_run_factory"))]
    assert len(built) == 1, "one EditorRun construction site"
    references = {ast.unparse(node) for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    assert "self.run.retry_failed" in references, "Retry Failed forwards to the run"
    # v0.8.2 Checkpoint 2: the adopted run is started through its own ``start`` as its job area goes up, just before
    # it becomes ``self.run``.
    assert "run.start" in references
