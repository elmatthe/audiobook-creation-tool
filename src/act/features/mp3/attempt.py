"""MP3 Tool: one attempt at one frozen run -- the facts the panel and the processing worker share, and what that worker does.

Out of ``panel.py`` in v0.9.0 P06-B, unchanged. **Nothing here imports Tk, ``act.ui`` or the panel**, so the worker
thread cannot reach a widget from this module: it speaks through the attempt's ``JobReporter`` (typed events on a
queue the panel drains) and settles through its ``JobController``.

- :class:`Attempt` is one attempt's frozen facts: the plan, the controller and reporter, the Books it runs, and the
  results the engine settles.
- :class:`RunProjection` turns the engine's ``ProcessingEvent`` lines into those shared job events.
- :func:`run` is the worker's whole body: the engine, the containment check, the controller's one terminal verdict.
- The private staging rule (v0.7.2, ACT72-019 / ACT72-037: staging lives exactly as long as a Retry Failed can reach
  it) is :func:`release_attempt_staging` (the worker's half), :func:`abandon` (the main thread's half), both under the one
  lock the panel owns, and :func:`release_superseded` for the run a new one replaced.
"""

from act.core import jobs as job_control
from act.core import logging_setup
from act.core.cancellation import ConversionCancelled
from act.core.jobs import JobState
from act.features.mp3 import plan as mp3_plan
from act.features.mp3 import processing as mp3_processing
from act.runtime.process import subprocess_utils as sp

#: The stage a run announces before its first Book's own.
STAGE_PREPARE = "prepare"
#: What a run that stopped on its own says.
FAULT_MESSAGE = "The run stopped unexpectedly and was not completed."


def _identifier(text: str) -> str:
    """A stage name the shared event vocabulary accepts: no whitespace."""
    return "-".join(str(text).split()) or "processing"


def _one_line(text: str) -> str:
    """A display-safe message: the engine's line, with any break folded away."""
    return " ".join(str(text).splitlines()).strip()


class RunProjection:
    """Projects the engine's ``ProcessingEvent`` lines into shared job events.

    Built on the main thread from the frozen plan, called on the **worker**
    thread by the engine, and it touches nothing but the reporter — which only
    hands typed events to the queue the adapter drains. The engine never learns
    a reporter exists; this is the one translation, and the engine's vocabulary
    (``kind``) is what it reads, never the message text.

    Progress is one determinate count for the whole batch: every track the
    attempt will process is one unit and every Book's finalisation — publish,
    or combine-tag-timestamps-publish — is one more. The stage is the Book
    (``book-<position>``) and the current item the real occurrence, which is
    what the panel's status line turns into ``Book 2 of 10 — Track 14 of 32``.
    """

    def __init__(self, reporter, plan: mp3_plan.RunPlan, *, retry_items=None) -> None:
        self._reporter = reporter
        books = [book for book in plan.books
                 if retry_items is None or book.book_id in retry_items]
        self.count = len(books)
        self._position = {book.book_id: index for index, book in enumerate(books, start=1)}
        self._published_dir = {book.book_id: book.published_dir for book in plan.books}
        self._offset: dict[str, int] = {}
        self._units: dict[str, int] = {}
        total = 0
        for book in books:
            units = (len(book.tracks) if retry_items is None
                     else len(tuple(retry_items[book.book_id]))) + 1
            self._offset[book.book_id] = total
            self._units[book.book_id] = units
            total += units
        self.total = total
        self._started: dict[str, int] = {}
        #: The Books whose processing began (their "started" line), for telling a Book a Cancel stopped part-way
        #: from one never reached (ACT72-004). Written on the worker, read on the main thread after the terminal event.
        self.began: set[str] = set()

    def stage_of(self, book_id: str) -> str:
        return f"book-{self._position.get(book_id, 0)}"

    def __call__(self, event: mp3_processing.ProcessingEvent) -> None:
        reporter = self._reporter
        book_id = event.book_id
        stage = self.stage_of(book_id)
        message = _one_line(event.message)
        kind = event.kind
        if kind == "book":
            self.began.add(book_id)
            reporter.stage_changed(stage, message)
            reporter.progress(self._offset.get(book_id, 0), self.total, stage=stage)
        elif kind == "track":
            started = self._started.get(book_id, 0)
            self._started[book_id] = started + 1
            reporter.current_item(event.occurrence_id, message)
            reporter.progress(self._offset.get(book_id, 0) + started, self.total,
                              item_id=event.occurrence_id, stage=stage)
        elif kind == "kept":
            reporter.technical(message)
        elif kind == "failure":
            reporter.failure(message, event.detail, item_id=event.occurrence_id,
                             stage=_identifier(event.stage))
            if event.occurrence_id is None:
                self._finish(book_id)
        elif kind == "completed":
            location = self._published_dir.get(book_id)
            if location is not None:
                reporter.output_location(location, message)
            else:  # pragma: no cover - every planned Book has a published dir
                reporter.warning(message)
            self._finish(book_id)
        elif kind == "failed":
            reporter.warning(message, event.detail)
            self._finish(book_id)
        elif kind == "warning":
            reporter.warning(message, event.detail)
        else:
            detail = message if not event.detail else f"{message}\n{event.detail}"
            reporter.technical(detail)

    def _finish(self, book_id: str) -> None:
        if book_id not in self._offset:
            return
        reporter = self._reporter
        reporter.progress(self._offset[book_id] + self._units[book_id], self.total,
                          stage=self.stage_of(book_id))


class Attempt:
    """The facts one attempt shares between the worker and the main thread.

    Everything here is frozen before the worker starts, except ``results``:
    the worker appends each Book's settled ``RunResult`` there — through the
    engine's own per-Book callback, in frozen order — as soon as the Book
    returns, before the next Book's first event and before the terminal
    event. The main thread only ever reads it while draining an event, so
    by the time the terminal event is drained every result is there.
    """

    def __init__(self, *, label: str, plan: mp3_plan.RunPlan, run_id: str, number: int,
                 controller, reporter, retry_items=None, prior=None, superseded=None) -> None:
        self.label = label
        self.plan = plan
        #: v0.8.2: the previous run's plan this one replaced, whose kept staging no Retry Failed can reach any more.
        #: Its private staging is removed by this attempt's worker before the engine starts, off the Tk thread.
        self.superseded = superseded
        self.run_id = run_id
        self.number = number
        self.controller = controller
        self.reporter = reporter
        self.retry_items = None if retry_items is None else dict(retry_items)
        self.prior = prior
        self.books = tuple(book for book in plan.books
                           if retry_items is None or book.book_id in retry_items)
        self.projection = RunProjection(reporter, plan, retry_items=self.retry_items)
        self.results: list[tuple[str, job_control.RunResult]] = []
        self.report = None
        #: Read and written only under the panel's staging lock (v0.7.2, ACT72-019): ``running`` until the worker has
        #: released what this attempt cannot retry; ``abandoned`` once no Retry Failed can reach the plan.
        self.running = True
        self.abandoned = False

    def record(self, report) -> None:
        """The engine's per-Book callback. Worker thread; append only."""
        self.results.append((report.book_id, report.result))

    def settled(self, book_id: str):
        for candidate, result in tuple(self.results):
            if candidate == book_id:
                return result
        return None

    def position_of(self, book_id: str) -> int:
        for index, book in enumerate(self.books, start=1):
            if book.book_id == book_id:
                return index
        return 0

    def track_context(self, item_id: str | None) -> str:
        if not item_id:
            return ""
        for book in self.plan.books:
            track = book.track_for(item_id)
            if track is not None:
                return f"Track {track.position} of {len(book.tracks)}"
        return ""


def run(attempt: Attempt, staging_lock) -> None:
    """Run the attempt, and **never let anything escape this thread**.

    Whatever happens in the engine, the controller settles and the one
    terminal event is sent, because that event is what frees the panel. A
    cancellation raised at a checkpoint settles as cancelled; anything
    else as failed, with the fault kept to the Detailed pane and the
    session log. Nothing here reaches a widget.
    """
    controller = attempt.controller
    reporter = attempt.reporter
    try:
        release_superseded(attempt)
        _run_engine(attempt, staging_lock)
    except ConversionCancelled:
        # Plan 3 offers no Retry Failed after a Cancel, so nothing staged is kept (ACT72-037).
        # v0.8.x P5-I-R3: CANCELLED only once every contained process of the run is confirmed ended.
        problem = sp.containment_problem(controller.cancel_check)
        release_attempt_staging(attempt, staging_lock, keep=())
        try:
            if problem is not None:
                reporter.technical(problem)
                reporter.completed(controller.fail(sp.CONTAINMENT_FAILED_MESSAGE, problem))
            else:
                reporter.cancelled(controller.finish_cancelled())
        except Exception:  # pragma: no cover - already stopping; do not mask it
            pass
    except BaseException as exc:  # noqa: BLE001 - deliberately everything
        detail = f"{type(exc).__name__}: {exc}"
        try:
            reporter.technical(detail)
        except Exception:  # pragma: no cover - already failing; do not mask it
            pass
        release_attempt_staging(attempt, staging_lock, keep=())
        try:
            reporter.completed(controller.fail(FAULT_MESSAGE, detail))
        except Exception:  # pragma: no cover - already failing; do not mask it
            pass


def _run_engine(attempt: Attempt, staging_lock) -> None:
    """The worker's body: the engine, then the controller's verdict."""
    plan = attempt.plan
    engine = (mp3_processing.combine_run
              if plan.operation is mp3_plan.MP3Operation.COMBINE
              else mp3_processing.write_id3_run)
    # cancel_check, not checkpoint, is what a running FFmpeg step watches: Cancel stops it (ACT72-023), Pause waits.
    report = engine(plan, checkpoint=attempt.controller.checkpoint,
                    cancel_check=attempt.controller.cancel_check,
                    on_event=attempt.projection, on_book=attempt.record,
                    retry_items=attempt.retry_items)
    attempt.report = report
    controller = attempt.controller
    # v0.8.x P5-I-R3: never finished with a contained process of the run not confirmed ended.
    problem = sp.containment_problem(controller.cancel_check)
    if problem is not None:
        attempt.reporter.technical(problem)
        final = controller.fail(sp.CONTAINMENT_FAILED_MESSAGE, problem)
    else:
        final = (controller.complete_with_failures() if report.failed_book_ids
                 else controller.succeed())
    # Retry Failed is offered only after a run completed with failures, and re-runs only Books with a retryable
    # failure: their good pieces stay staged for it; every other Book's staging goes before the terminal event.
    keep = ({book.book_id for book in report.books if not book.succeeded and book.result.has_retryable}
            if final.state is JobState.COMPLETED_WITH_FAILURES else ())
    release_attempt_staging(attempt, staging_lock, keep=keep)
    attempt.reporter.completed(final)


def release_attempt_staging(attempt: Attempt, staging_lock, *, keep) -> None:
    """The worker's half of the staging rule (v0.7.2, ACT72-019 / ACT72-037). Worker thread; touches no widget.

    Called once per attempt, before its terminal event, with the Books this attempt can still retry: everything
    else the plan staged goes now, so a run that cannot be retried leaves no ``.work``. A plan the main thread
    already let go (:func:`abandon`) keeps nothing. Never raises; what could not be removed is named in
    the Detailed pane and stays where it is.
    """
    try:
        with staging_lock:
            attempt.running = False
            problems = mp3_plan.release_staging(
                attempt.plan, keep=() if attempt.abandoned else frozenset(keep))
    except Exception as exc:  # noqa: BLE001 - the terminal event must still be sent
        problems = (f"{type(exc).__name__}: {exc}",)
    for line in problems:
        try:
            attempt.reporter.technical(f"Private staging left in place: {line}")
        except Exception:  # pragma: no cover - reporting is best effort here
            pass


def release_superseded(attempt: Attempt) -> None:
    """Remove the kept staging of the run this attempt replaced (v0.8.2). Any thread; touches no widget.

    That run is abandoned and finished, and nothing else holds or will release it, so the staging lock (which
    orders one attempt's worker against Tk) is not taken: a large old ``.work`` is removed without making Tk wait.
    Runs once, at most. Never raises; what could not be removed is named and stays where it is.
    """
    plan, attempt.superseded = attempt.superseded, None
    if plan is None:
        return
    try:
        problems = mp3_plan.release_staging(plan)
    except Exception as exc:  # noqa: BLE001 - the new run must still go on
        problems = (f"{type(exc).__name__}: {exc}",)
    for line in problems:
        # The session log always hears of it; the run's own Detailed pane does while the run is still open.
        logging_setup.get_logger().warning(
            "MP3 Tool: private staging of the previous run left in place (its .work folder): %s", line)
        try:
            attempt.reporter.technical(
                f"Private staging of the previous run left in place (its .work folder): {line}")
        except Exception:  # pragma: no cover - reporting is best effort here
            pass


def abandon(attempt: Attempt, staging_lock, *, defer: bool = False):
    """The main thread's half: no Retry Failed can reach *attempt*'s plan any more. Main thread only.

    Clear All Imports, a new run and closing the tool all drop the run. A worker still running keeps nothing
    when it ends; otherwise the kept Books go now. Never raises.

    ``defer=True`` (v0.8.2, a new run adopting its plan): nothing is removed here; the plan whose kept staging
    must go is returned for the new attempt's worker to remove (:func:`release_superseded`), off the Tk thread.

    Returns ``(plan, problems)``: the plan left for a worker to remove (``None`` when there is nothing left for anyone),
    and the lines naming what could not be removed, for the panel to report.
    """
    try:
        with staging_lock:
            attempt.abandoned = True
            if attempt.running:
                return None, ()
            if defer:
                return attempt.plan, ()
            problems = mp3_plan.release_staging(attempt.plan)
    except Exception as exc:  # noqa: BLE001 - closing must go on
        problems = (f"{type(exc).__name__}: {exc}",)
    return None, problems
