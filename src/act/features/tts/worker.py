"""The TTS Audiobook's worker side of a run: its items, its pool of file workers, its reporting and its settlement (v0.9.0 P06-F).

Out of ``panel.py``, moved unchanged except for the one place noted below. **Nothing here imports Tk, ``act.ui`` or the panel**:
the worker thread is handed only the frozen parameters of the attempt, the queue the panel's pump drains and the controller
that owns the run's state, so the body cannot reach a widget by construction, and it can be run and tested without a display.

- :func:`run_items` and :func:`run_params` turn an accepted run (the frozen snapshot, where each occurrence goes, the
  controller, the publisher) into what the worker reads: every setting comes from the snapshot, never from a widget, which is
  what makes a retry use the run's own settings and the destinations its original run planned.
- :class:`RunContext` is one attempt's body: it asks the voice once more, sweeps what an interrupted run left, sizes one pool of
  file workers (``worker_limits``), converts every item through :func:`~act.features.tts.dispatch.convert_item` and settles the
  run once. Pause is honoured only *between* source files, and Cancel is cooperative; a run that cannot confirm its processes
  ended fails instead of reporting a clean end.
- :class:`RunPublisher` is the single producer that decides the order one run's events reach the UI: the Tk thread, the
  conversion worker and every pool thread report through it. Only this tool has several producer threads, so it stays here
  rather than in ``act.core``.
- :class:`QueueWriter` is the run's stdout and stderr onto the panel's queue, one whole line at a time, labelled with its file.
- The queue messages the panel's pump reads (:data:`RESULT_MESSAGE`, :data:`TIMING_MESSAGE`, :data:`PARALLELISM_MESSAGE`) and
  the run's one stage and ETA categories are named here, where they are produced.

The one change in the move: the engine ladder that sat inside ``run_all_items`` (which engine converts an item, and the
refusal of a backend that is not a registered engine) is :func:`~act.features.tts.dispatch.convert_item`.
"""

from __future__ import annotations

import contextlib
import io
import queue
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

from act.core import job_reporting
from act.core import work_area
from act.core.cancellation import ConversionCancelled
from act.core.job_reporting import TimingSample
from act.core.jobs import FailureLog, FailureRecord, JobState, RunResult
from act.features.tts import dispatch, publication, worker_limits
from act.features.tts.audio import ffmpeg_watch
from act.features.tts.edge import edge_failures
from act.features.tts.edge.epub2tts_edge import ensure_punkt
from act.features.tts.engines import local_host as local_engine_host
from act.features.tts.voices import require_voice
from act.runtime.process import subprocess_utils as sp

#: v0.8.x P5-I-R3 (macOS): after a Cancel, how long the run waits for its items in progress to stop, measured from the
#: click: each engine's T_stop (plan section 11.2.1, C2). An item still running then is never waited for again: the run
#: fails, naming it, instead of staying "Cancelling" for ever (and is never reported CANCELLED). Windows waits as
#: released (no Windows behaviour change).
ITEM_STOP_S = {"edge": 2.5, "kokoro": 2.0, "omnivoice": 4.0}
#: ... for an engine not in the table: the largest bound.
ITEM_STOP_DEFAULT_S = 5.0
#: A local-engine worker's stop bound (C2: Kokoro -- immediate SIGKILL, 2 s).
LOCAL_ENGINE_STOP_S = 2.0


def _ffmpeg_step_bound() -> float:
    """One FFmpeg step's stop bound (plan section 11.2.1, C2)."""
    return sp.FFMPEG_STOP_S


def _items_wait_bounded() -> bool:
    """Whether a cancelled run's wait for its items is bounded (macOS); Windows waits for every item, as released."""
    return sys.platform != "win32"
#: How often the run looks at its pool while items are in progress.
POOL_LOOK_S = 0.1

#: The one stage name this tool reports. Every progress event, every current-item
#: event and every failure record carries it, so Summary and Details agree.
STAGE_CONVERT = "converting"

#: The two work categories the rolling estimate keeps apart. A whole book through
#: the chapter/pause engine and one file through the chunked batch worker are not
#: comparable units, and :class:`~act.core.job_reporting.EtaEstimator` clears its history
#: when the category changes rather than averaging two different kinds of work.
ETA_CATEGORY_DIRECT = "direct-conversion"
ETA_CATEGORY_FOLDER = "folder-conversion"

#: The queue message carrying one settled :class:`~act.core.jobs.RunResult`.
RESULT_MESSAGE = "result"

#: The queue message carrying one finished file's measured duration.
TIMING_MESSAGE = "timing"

#: The queue message telling the main thread how many files the run converts at once (the ETA divides by it).
PARALLELISM_MESSAGE = "parallelism"


# --------------------------------------------------------------------------- #
# What the worker reads
# --------------------------------------------------------------------------- #


def run_items(planned_outputs: dict, item_ids) -> list[dict]:
    """The items of one attempt, in the order *item_ids* name them, each with the destination its run planned.

    A retry passes the destinations its original run planned, so a retried file lands exactly where it would have landed and
    cannot take a name an earlier success already occupies.
    """
    items = []
    for occurrence_id in tuple(item_ids):
        planned = planned_outputs[occurrence_id]
        items.append({
            "item_id": occurrence_id,
            "source": planned.source,
            "destination": planned.destination,
            "direct": planned.direct,
        })
    return items


def run_params(snapshot, items, *, run_directory, controller, publisher, clock, attempt: int) -> dict:
    """Everything one attempt's worker reads. Every processing setting comes from the frozen snapshot, never from a widget."""
    options = snapshot.tool_options
    return {
        "items": items,
        "run_directory": run_directory,
        "speaker": options["speaker"],
        # The run's engine identity, frozen. A retry re-reads this and never the combobox, so changing the voice after a
        # failure cannot change which engine or which voice the retry uses.
        "backend": options["backend"],
        "voice_id": options["voice_id"],
        "rate": options["rate"],
        "resume": options["resume"],
        "overwrite": options["overwrite"],
        "bitrate": options["bitrate"],
        "workers": options["workers"],
        "kokoro_speed": options["kokoro_speed"],
        "end_pause": options["end_pause"],
        "paragraph_pause": options["paragraph_pause"],
        "pause_kw": dict(options["pause_kw"]),
        # The run's frozen speech-preparation snapshot; a retry re-uses the original one, never today's files.
        "speech_prep": options.get("speech_prep"),
        "snapshot": snapshot,
        "controller": controller,
        # The authority, never the reporter behind it: there must be exactly one way for this run to reach the queue, with
        # nothing to bypass.
        "publisher": publisher,
        # Timing travels back as data, never as a shared estimator: the worker is handed the clock and the labels it needs to
        # stamp a measurement, and nothing it can mutate.
        "clock": clock,
        "run_id": snapshot.snapshot_id,
        "attempt": attempt,
        # A retry is being retried precisely because it failed, so the resume skip -- which exists to avoid redoing finished
        # work -- must not apply.
        "first_attempt": attempt == 1,
    }


# --------------------------------------------------------------------------- #
# The run's one publication authority
# --------------------------------------------------------------------------- #


class RunPublisher:
    """The single producer that decides the order one run's events reach the UI.

    ``JobReporter`` allocates an event's number under its own lock and then hands
    the event to the publisher with that lock *released*, because §5.4 forbids
    holding a lock across caller code. Its docstring states the rule that follows:
    one run reports from one producer. This panel has several — the Tk thread while
    a button moves the controller, the conversion worker, and every thread in the
    run's file-worker pool (direct and folder items alike, v0.6.5 Phase 6 onward)
    that reaches a checkpoint and dispatches a state change — so this
    is the one producer they share.

    **Why N + 1 cannot overtake N.** The authority is held across the *whole* of
    minting and publishing, not around the counter alone. A thread that would take
    the next number cannot enter the reporter at all until the thread holding the
    previous one has already put its event on the queue, so the order events enter
    the queue is the order their numbers were allocated, and
    ``JobEventStream`` never has a lower number arriving late to refuse.

    **Why it cannot deadlock.** The guarded region calls exactly two things: one
    shared reporter method, whose own lock is a leaf, and one ``put`` on an
    unbounded queue, which never blocks. It never touches Tk, never touches the
    run's controller, and is never re-entered — so no thread can be waiting here
    for something held by a thread that is waiting for this.

    **Why retirement is not guarded.** Closing sets a flag and takes nothing, so a
    panel being torn down can never be blocked behind a report in flight. A closed
    authority publishes nothing further, and it holds the queue it was built with
    rather than reading the panel's current one — which is what keeps a retry
    clean, since a retry re-uses the original ``RunSnapshot`` and therefore the
    original run id, and a straggler from the attempt being re-run would otherwise
    be indistinguishable from a live report.
    """

    __slots__ = ("_reporter", "_sink", "_lock", "_closed", "_revision")

    def __init__(self, snapshot, *, clock, sink) -> None:
        self._sink = sink
        self._lock = threading.Lock()
        self._closed = threading.Event()
        self._revision = -1
        self._reporter = job_reporting.JobReporter.for_run(
            snapshot, clock=clock, publish=self._deliver)

    # -- what a caller may ask ---------------------------------------------- #

    @property
    def run_id(self) -> str:
        return self._reporter.run_id

    @property
    def lock(self) -> threading.Lock:
        """The ordering authority itself. Held, a publication is in flight."""
        return self._lock

    @property
    def sink(self):
        """The queue this run publishes into, bound when the run was accepted."""
        return self._sink

    @property
    def closed(self) -> bool:
        return self._closed.is_set()

    def close(self) -> None:
        """Retire this attempt. Idempotent, lock-free, and safe from any thread."""
        self._closed.set()

    # -- production --------------------------------------------------------- #

    def state_changed(self, snapshot):
        """Report a controller state — and never one the run has already left.

        The controller dispatches its listener with its own lock released, so two
        threads that moved the run can arrive here in the opposite order to the
        moves themselves: a ``PAUSED`` before the ``PAUSE_REQUESTED`` it answered.
        A snapshot's revision is the controller's own monotonic counter, so a
        snapshot older than the last one reported is simply not reported. Nothing
        is invented in its place and nothing already accepted is re-ordered — the
        run's current state is drawn from the state the run is currently in.
        """
        if self._closed.is_set():
            return None
        with self._lock:
            if self._closed.is_set():
                return None
            revision = snapshot.revision
            if revision <= self._revision:
                return None
            self._revision = revision
            return self._reporter.state_changed(snapshot)

    def progress(self, completed, total=None, *, item_id=None, stage=None,
                 message=""):
        return self._publish(
            lambda: self._reporter.progress(
                completed, total, item_id=item_id, stage=stage, message=message))

    def current_item(self, item_id, message=""):
        return self._publish(
            lambda: self._reporter.current_item(item_id, message))

    def failure(self, message, detail="", *, item_id=None, stage=None):
        return self._publish(
            lambda: self._reporter.failure(
                message, detail, item_id=item_id, stage=stage))

    def output_location(self, location, message=""):
        return self._publish(
            lambda: self._reporter.output_location(location, message))

    def completed(self, snapshot, message=""):
        """The run's one ending. Never revision-guarded: an ending is not a state."""
        return self._publish(lambda: self._reporter.completed(snapshot, message))

    def cancelled(self, snapshot, message=""):
        """The one ending of a run a worker stopped and cleaned up after."""
        return self._publish(lambda: self._reporter.cancelled(snapshot, message))

    # -- internals ---------------------------------------------------------- #

    def _publish(self, mint):
        """Mint and deliver one event as a single indivisible step."""
        if self._closed.is_set():
            return None
        with self._lock:
            if self._closed.is_set():
                return None
            return mint()

    def _deliver(self, entry) -> None:
        """The reporter's publisher, called from inside the guarded region.

        The queue is read at call time rather than bound once, so a test can watch
        this boundary and so nothing here outlives the queue it was given.
        """
        self._sink.put(entry)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"RunPublisher(run_id={self.run_id!r}, closed={self.closed})")


# --------------------------------------------------------------------------- #
# The run body -- worker-thread only
# --------------------------------------------------------------------------- #

# --------------------------------------------------------------------------- #
# v0.6.5 Phase 6 (P14) -- requested vs. effective file-worker concurrency
#
# ``Workers = X`` is a requested WHOLE-FILE concurrency level, never permission
# to parallelize the chunks inside one source file: one worker owns one file
# and processes that file's synthesis units sequentially/in order, exactly as
# every engine call below already does on its own. v0.7.1: the effective count
# comes from ``act.features.tts.worker_limits`` -- min(requested, queued files, engine
# ceiling, Edge service ceiling, processors, free memory for the queued files'
# sizes) -- and is never silently ignored: the run log always states requested
# vs. effective, and which limit applied.
# --------------------------------------------------------------------------- #


class RunContext:
    """One attempt's worker-side state. Holds no panel and no Tk object.

    Everything here came from the frozen snapshot by way of ``params``, plus the
    queue the main thread drains and the controller that owns the run's state. It
    exists so the worker body can be read as a sequence of steps rather than one
    long function, and so that the panel attribute surface a worker touches stays a
    single queue.
    """

    def __init__(self, params: dict, log_q) -> None:
        self.params = params
        self.log_q = log_q
        self.writer = QueueWriter(log_q)
        self.controller = params["controller"]
        self.publisher = params["publisher"]
        self.snapshot = params["snapshot"]
        self.clock = params["clock"]
        self.run_id = params["run_id"]
        self.attempt = params["attempt"]
        self.cancel_check = self.controller.cancel_check
        self.items = list(params["items"])
        self.completed: list[str] = []
        self.failures: list = []
        self.cancelled = False
        #: Files a Cancel stopped part-way, and files it kept from starting (v0.7.2, ACT72-004): both stay
        #: NOT_ATTEMPTED in the result (Decisions 2026-11-05); the closing line counts them apart.
        self.stopped = 0
        self.not_started = 0
        #: v0.8.x P5-I-R3: items still running ITEM_STOP_S after the Cancel click (never waited for again).
        self.unstopped: list[str] = []
        self._done = 0
        self._total = len(self.items)
        self._counter = threading.Lock()

    # -- reporting ---------------------------------------------------------- #

    def log(self, message: str) -> None:
        self.log_q.put(("log", message + "\n"))

    def advance(self, item) -> None:
        """One file finished, however it finished. Progress is truthful, not tidy."""
        with self._counter:
            self._done += 1
            done = self._done
        self.publisher.progress(done, self._total, item_id=item["item_id"],
                               stage=STAGE_CONVERT)

    def record_success(self, item, duration: float, category: str) -> None:
        self.completed.append(item["item_id"])
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log(f"[{stamp}] {item['source'].name} — completed")
        self.log_q.put((TIMING_MESSAGE, TimingSample(
            run_id=self.run_id, attempt=self.attempt, category=category,
            duration=float(duration))))

    def record_failure(self, item, detail: str) -> None:
        """One source that would not convert. An item failure, never a job failure."""
        trouble = f"{item['source'].name} could not be converted."
        advice = edge_failures.split_failure_text(detail)  # an Edge service failure carries its own one-line advice
        if not advice:
            # v0.8.2 application closeout (D): every failed file's Summary line says why, briefly and without paths;
            # the whole detail stays in Detailed and the session log.
            advice = job_reporting.concise_reason(detail)
            if advice and not advice.endswith((".", "!", "?", "…")):
                advice = f"{advice}."
        if advice:
            trouble = f"{trouble} {advice}"
        self.failures.append(FailureRecord(
            item_id=item["item_id"], stage=STAGE_CONVERT,
            display_message=trouble, technical_detail=detail,
            retryable=True, snapshot_id=self.snapshot.snapshot_id))
        self.publisher.failure(trouble, detail, item_id=item["item_id"],
                              stage=STAGE_CONVERT)
        stamp = datetime.now().strftime("%H:%M:%S")
        self.log(f"[{stamp}] {item['source'].name} — FAILED: {detail}")

    # -- the run ------------------------------------------------------------ #

    def execute(self) -> None:
        try:
            try:
                # The frozen voice is asked once more, on the worker and before any engine module is imported, so no
                # route -- a retry, a restored run, a direct call -- runs a retired or unknown engine, or a voice id its
                # engine does not have (v0.9.0 P01-E). The refusal settles as a job failure; nothing is converted or
                # published.
                require_voice(self.params["backend"], self.params["voice_id"])
                if self.params["backend"] == "edge" and any(item["direct"] for item in self.items):
                    # v0.7.0: proves the verified local sentence data (offered at Create); never downloads. Missing
                    # here (removed since), it settles as a job failure whose message says what to do.
                    ensure_punkt()
                self.filter_resumable()
                self.run_all_items()
            finally:
                self.writer.flush_all()  # every engine line reaches the log before the run settles
        except ConversionCancelled:
            self.cancelled = True
        except Exception as exc:  # noqa: BLE001 - settled as a job failure below
            self.finish(lambda: self.settle_fatal(exc))  # noqa: F821 - finish() calls it before this handler ends
            return
        self.finish(self.settle)

    def finish(self, settler) -> None:
        """Settle the run, and release the panel whatever settling does.

        The ``done`` message is what returns the panel to idle, so it has to be sent
        even if settlement itself goes wrong. Without this, a contract error here
        would leave a non-technical user looking at a window that never unlocks and
        never says why.
        """
        try:
            settler()
        except Exception as exc:  # noqa: BLE001 - the last line of defence
            self.log_q.put(("log", f"The run could not be settled: {exc!r}\n"))
            self.log_q.put(("done", "The run could not be settled."))

    def filter_resumable(self) -> None:
        """Resume keeps its exact meaning: skip a folder target that already exists.

        A first attempt reserves a fresh numbered directory, so in the GUI this stays
        the no-op it has always been. A **retry** never applies it: a retried
        occurrence is being retried precisely because it failed, and the remains of
        that failure must not be mistaken for finished work.
        """
        if not self.params["resume"] or not self.params["first_attempt"]:
            return
        kept = []
        for item in self.items:
            if not item["direct"] and item["destination"].exists():
                self.log(f"Skipping (already exists): {item['source'].name}")
                continue
            kept.append(item)
        self.items = kept
        self._total = len(self.items)

    def run_all_items(self) -> None:
        """Every queued item -- direct and folder alike -- through one resolved
        pool of file-level workers (P14).

        One worker owns one whole source file through completion; a file's own
        synthesis units stay strictly sequential/in-order inside whichever
        engine call handles it (unchanged, below). Concurrency exists only
        *between* files. Pause is honoured at the one cooperative boundary
        each task hits before it starts real work -- ``controller.checkpoint()``
        -- so a task not yet dispatched waits there while paused, and a task
        already inside an indivisible engine call finishes it, exactly as
        this run has always behaved for a folder-pooled item.

        Every submitted future's result is drained, even one that finishes
        after cancellation was noticed elsewhere: silently discarding an
        already-completed conversion would leave a real output file on disk
        that this run never counted, logged or could retry -- an orphan, not
        a clean stop.
        """
        if not self.items:
            return
        from act.features.tts.edge import batch_convert

        params = self.params
        backend = params["backend"]
        if params["run_directory"] is not None:
            # An attempt the OS would not let go of, or a run that was killed, may have left a staging file in this run's
            # folder or a sibling's. It cannot be mistaken for an output, but nothing else would ever remove it.
            for leftover in publication.sweep_orphans(Path(params["run_directory"]).parent):
                self.log(f"Removed an unfinished file left by an interrupted run: {leftover.name}")
            for leftover in batch_convert.sweep_stale_chunk_folders(Path(params["run_directory"]).parent):
                self.log(f"Removed working files left by an interrupted run: {leftover.name}")
        # The temp folder's share (v0.7.2, ACT72-009): only workspaces of this tool whose owner is provably gone, bounded in
        # time and stopped by Cancel. Anything it cannot prove is this tool's and finished stays, and is named.
        for line in work_area.recover(cancel_check=self.cancel_check).log_lines():
            self.log(line)
        # v0.7.1: direct and folder items alike, sized by the queued files themselves, their frozen settings and this
        # machine. A worker thread, so this may take a moment; it stops looking if the run is cancelled meanwhile.
        plan = worker_limits.plan_for_sources(
            int(params["workers"]), backend,
            [worker_limits.QueuedSource(item["source"], direct=bool(item["direct"])) for item in self.items],
            settings=worker_limits.NarrationSettings.for_run(params["pause_kw"], params["rate"],
                                                             params.get("speech_prep")),
            should_stop=self.cancel_check)
        for line in plan.log_lines():
            self.log(line)
        effective = plan.effective
        self.log_q.put((PARALLELISM_MESSAGE, effective))

        def convert(item):
            try:
                # The one cooperative boundary, and it sits *between* source
                # files: a pause or cancellation asked for during a chapter/
                # chunk is honoured here, not there.
                self.controller.checkpoint()
            except ConversionCancelled:
                return "cancelled", item, None, None
            self.publisher.current_item(
                item["item_id"], f"Converting {item['source'].name}")
            started = self.clock()
            with self.writer.file_scope(item["source"].name):
                return convert_one(item, started)

        def convert_one(item, started):
            # Every engine publishes through ``act.features.tts.publication``, so a failed attempt never leaves anything at its
            # destination, and must never touch what is there: a path matching a plan proves nothing about who wrote it.
            try:
                status, message = dispatch.convert_item(item, params, self.log_q, self.log, self.cancel_check)
            except ConversionCancelled:
                return "cancelled", item, "stopped", None
            except Exception as exc:  # noqa: BLE001 - one item, not the run
                return "failed", item, f"{type(exc).__name__}: {exc}", None
            if status != "success":
                # A file the folder route stopped for a Cancel had started: "stopped", not "skipped", below.
                return status, item, message, None
            category = ETA_CATEGORY_DIRECT if item["direct"] else ETA_CATEGORY_FOLDER
            return "success", item, None, (self.clock() - started, category)

        def take(status, item, message, extra):
            if status == "success":
                duration, category = extra
                self.record_success(item, duration, category)
            elif status == "cancelled":
                self.cancelled = True
                stamp = datetime.now().strftime("%H:%M:%S")
                # Two truths, told apart: a file that never started was skipped; one that had started was stopped,
                # and nothing of it was saved (v0.7.2). Neither is a failure, and Retry Failed offers neither.
                what = ("stopped (cancelled); nothing unfinished was saved" if message == "stopped"
                        else "skipped (cancelled)")
                if message == "stopped":
                    self.stopped += 1
                else:
                    self.not_started += 1
                self.log(f"[{stamp}] {item['source'].name} — {what}")
            else:
                self.record_failure(item, message or "the conversion failed")
            if status != "cancelled":
                # v0.8.2 application closeout (B): a file Cancel stopped or skipped is not progress, so a cancelled
                # run never reads "2/2 100%" (the Converter already counts this way).
                self.advance(item)
            if self.cancel_check():
                self.cancelled = True

        # v0.8.x P5-I-R3: never an unbounded wait for an item after a Cancel (``as_completed`` waited for ever on an
        # engine that did not stop). Past ITEM_STOP_S from the click, items not yet started are skipped and those
        # still running are named (``self.unstopped``): the run then fails, and the pool is not joined.
        stop_s = ITEM_STOP_S.get(backend, ITEM_STOP_DEFAULT_S) if isinstance(ITEM_STOP_S, dict) else ITEM_STOP_S
        bounded = _items_wait_bounded()  # Windows: every item is waited for, exactly as released
        pool = ThreadPoolExecutor(max_workers=effective)
        try:
            futures = {pool.submit(convert, item): item for item in self.items}
            pending = set(futures)
            while pending:
                try:
                    for future in as_completed(pending, timeout=POOL_LOOK_S):  # completion order, as before
                        pending.discard(future)
                        take(*future.result())
                except TimeoutError:  # concurrent.futures' own, the built-in one since 3.11
                    pass
                if pending and bounded and self.cancel_check():
                    self.cancelled = True
                    clicked = self.controller.cancel_clicked_at
                    # An FFmpeg step of the run still being stopped has its own bound (C2: one FFmpeg step, 4 s).
                    bound = (max(stop_s, _ffmpeg_step_bound()) if ffmpeg_watch.stopping_for(self.cancel_check)
                             else stop_s)
                    if clicked is not None and time.monotonic() - clicked >= bound:
                        for future in list(pending):
                            if future.cancel():  # never started: skipped, exactly as convert() says it
                                pending.discard(future)
                                take("cancelled", futures[future], None, None)
                        self.unstopped = [futures[f]["source"].name for f in pending]
                        break
        finally:
            pool.shutdown(wait=not self.unstopped, cancel_futures=bool(self.unstopped))
        if params["run_directory"] is not None:
            # Each folder item removed its own working folder; nothing else is using this one now.
            with contextlib.suppress(OSError):
                (Path(params["run_directory"]) / ".tmp_chunks").rmdir()

    # -- settlement --------------------------------------------------------- #

    def settle(self) -> None:
        """Turn what happened into one terminal result, and settle the controller.

        Cancellation is claimed only if the controller genuinely acknowledged it at
        a checkpoint. If the work stopped because an engine raised at its own
        chapter/chunk checkpoint, the acknowledgement has not happened yet — so it
        is taken here, *after* this attempt's cleanup, which is exactly the order
        ``finish_cancelled`` insists on.

        v0.8.x P5-H-R1: a run with an FFmpeg it killed that is still running is
        neither cancelled nor finished: it fails as a whole, not retryable, naming
        the process, so nothing reports a clean end while it may still be at work.

        v0.8.x P5-I: on a Mac this includes every process of the run the containment
        owner still owes cleanup (a child whose registration failed, one created as the
        Cancel latched), after the owner has retired them and waited, bounded, for
        their ends to be confirmed.
        """
        # v0.8.x P5-I-R3 remediation 3: a Cancel's retirement of an idle local-engine worker is waited for (its stop
        # bound, from the click) before anything is reported; one still running then fails the run.
        # Remediation 4 (finding 4): a cancelled run begins that retirement itself (idempotent) -- the panel's own call
        # comes after its Cancel latch and may not have happened yet when the run settles.
        if self.cancelled or self.cancel_check():
            backend = getattr(getattr(self.snapshot, "tool_options", None), "get", lambda *_: "")("backend", "")
            with contextlib.suppress(Exception):  # noqa: BLE001 - the wait below and the settlement still judge it
                local_engine_host.cancel_requested(str(backend or ""))
        if local_engine_host.cancel_retirement_pending(sp.settle_bound(self.cancel_check, LOCAL_ENGINE_STOP_S)):
            self.settle_fatal(ffmpeg_watch.ProcessNotStopped(
                "The voice engine was asked to stop and could not be confirmed stopped in time, so this run is not "
                "reported as cancelled or finished. Nothing unfinished was saved. Quit the application before "
                "converting again."))
            return
        stuck = ffmpeg_watch.settle_children(self.cancel_check)
        if stuck:
            self.settle_unstoppable(stuck)
            return
        faults = sp.run_faults(self.cancel_check)  # v0.8.x P5-I-R3: a start that could not be kept contained
        if faults:
            self.settle_fatal(ffmpeg_watch.ProcessNotStopped(
                "A program of this run may have started after it was cancelled, so this run is not reported as "
                f"cancelled or finished ({'; '.join(faults)}). Quit the application before converting again."))
            return
        if self.unstopped:
            self.settle_fatal(ffmpeg_watch.ProcessNotStopped(
                f"{', '.join(self.unstopped)}: still being converted when its engine's stop bound after the Cancel had "
                "passed, so this run is "
                "not reported as cancelled or finished. Nothing unfinished was saved. Quit the application before "
                "converting again."))
            return
        if self.cancelled and not self.controller.cancel_acknowledged:
            try:
                self.controller.checkpoint()
            except ConversionCancelled:
                pass
        cancelled = bool(self.controller.cancel_acknowledged)

        failures = FailureLog(snapshot_id=self.snapshot.snapshot_id,
                              records=tuple(self.failures))
        settled = RunResult.settle(self.snapshot, failures,
                                   completed_ids=tuple(self.completed),
                                   cancelled=cancelled)
        if cancelled:
            final = self.controller.finish_cancelled()
            self.publisher.cancelled(final)
        else:
            if settled.state is JobState.COMPLETED_WITH_FAILURES:
                final = self.controller.complete_with_failures()
            else:
                final = self.controller.succeed()
            self.publisher.completed(final)
        self.log_q.put((RESULT_MESSAGE, settled))
        if cancelled:
            # What happened to each file, not just that the run was cancelled (ACT72-004). A file that finished before
            # the Cancel is kept; a stopped one left nothing unfinished behind.
            failed = f", {len(self.failures)} failed" if self.failures else ""
            done = (f"Cancelled: {len(self.completed)} finished{failed}, {self.stopped} stopped (nothing unfinished was "
                    f"saved), {self.not_started} not started.")
        else:
            done = f"Conversion finished: {len(self.completed)} ok, {len(self.failures)} failed."
        self.log_q.put(("done", done))

    def settle_unstoppable(self, pids: list) -> None:
        """v0.8.x P5-H-R1: the run's ending when an FFmpeg it killed did not end (``ffmpeg_watch.ProcessNotStopped``);
        v0.8.x P5-I: or any process of the run whose end the containment owner could not confirm."""
        self.settle_fatal(ffmpeg_watch.ProcessNotStopped(
            f"FFmpeg (process {', '.join(map(str, pids))}) was stopped and has not been confirmed ended, so this run is not "
            "reported as cancelled or finished. Nothing unfinished was saved. Quit the application before converting again."))

    def settle_unstarted(self, exc: BaseException) -> None:
        """v0.8.2 Checkpoint 4: the conversion worker could not be started. A job failure, never retryable.

        Called on the main thread by ``TtsPanel._launch``: no engine ran and no process was started, so there is no
        containment to settle (unlike :meth:`settle_fatal`, which may wait for this run's processes)."""
        detail = f"the conversion worker could not be started: {type(exc).__name__}: {exc}"
        message = "The conversion run could not be started."
        if self.controller.state is JobState.IDLE:
            self.controller.start()  # a run that never started cannot fail; IDLE -> RUNNING -> FAILED
        fatal = FailureRecord(
            item_id=None, stage=STAGE_CONVERT, display_message=message,
            technical_detail=detail, retryable=False,
            snapshot_id=self.snapshot.snapshot_id)
        failures = FailureLog(snapshot_id=self.snapshot.snapshot_id, records=(fatal,))
        settled = RunResult.settle(self.snapshot, failures, completed_ids=())
        self.publisher.failure(message, detail, stage=STAGE_CONVERT)
        final = self.controller.fail(message, detail)
        self.publisher.completed(final)
        self.log_q.put((RESULT_MESSAGE, settled))
        self.log_q.put(("done", message))

    def settle_fatal(self, exc: BaseException) -> None:
        """The run itself broke. A job failure, and never retryable.

        v0.8.x P5-I-R3: the run's contained processes are settled here too (bounded from the Cancel click), so what the
        run still owns is ended and named in the failure rather than left to the owner's background retirement."""
        detail = f"{type(exc).__name__}: {exc}"
        with contextlib.suppress(Exception):  # settling must never stop the failure from being reported
            stuck = ffmpeg_watch.settle_children(self.cancel_check)
            if stuck:
                detail += f" [containment: process(es) {', '.join(map(str, stuck))} not confirmed ended; still owned]"
        message = "The conversion run could not be completed."
        fatal = FailureRecord(
            item_id=None, stage=STAGE_CONVERT, display_message=message,
            technical_detail=detail, retryable=False,
            snapshot_id=self.snapshot.snapshot_id)
        failures = FailureLog(snapshot_id=self.snapshot.snapshot_id,
                              records=tuple(self.failures) + (fatal,))
        settled = RunResult.settle(self.snapshot, failures,
                                   completed_ids=tuple(self.completed))
        self.publisher.failure(message, detail, stage=STAGE_CONVERT)
        final = self.controller.fail(message, detail)
        self.publisher.completed(final)
        self.log_q.put((RESULT_MESSAGE, settled))
        self.log_q.put(("done", message))


class QueueWriter(io.TextIOBase):
    """The run's stdout/stderr, onto the worker->GUI queue.

    v0.7.1: several files convert at once and all of them print through this one object (``print`` writes the text
    and its newline separately), so each thread's text is held until it completes a line and only whole lines are
    queued; while a file converts (:meth:`file_scope`) its lines carry that file's name. One file's engine output
    therefore never splits another's line, and every line says which file it is about.
    """

    def __init__(self, q: queue.Queue) -> None:
        self._q = q
        self._lock = threading.Lock()
        self._pending: dict[int, str] = {}   # thread -> text after its last newline
        self._prefixes: dict[int, str] = {}  # thread -> "[<file>] " while that thread converts a file

    def write(self, s: str) -> int:
        if not s:
            return 0
        thread = threading.get_ident()
        with self._lock:
            *lines, rest = (self._pending.get(thread, "") + s).split("\n")
            self._pending[thread] = rest
            prefix = self._prefixes.get(thread, "")
        if lines:
            # A blank line stays blank: a bare "[file] " would say nothing and only crowd the bounded log.
            self._q.put(("log", "".join(f"{prefix if line else ''}{line}\n" for line in lines)))
        return len(s)

    def flush(self) -> None:
        pass  # whole lines only; a partial line waits for its newline, its file's end, or flush_all

    @contextlib.contextmanager
    def file_scope(self, name: str):
        """Label this thread's lines with *name* while it converts that file; release its partial line after."""
        thread = threading.get_ident()
        prefix = f"[{name}] "
        with self._lock:
            self._prefixes[thread] = prefix
        try:
            yield
        finally:
            with self._lock:
                rest = self._pending.pop(thread, "")
                self._prefixes.pop(thread, None)
            if rest:
                self._q.put(("log", f"{prefix}{rest}\n"))

    def flush_all(self) -> None:
        """Queue every thread's unfinished line (end of run), so nothing written is lost."""
        with self._lock:
            pending = [(self._prefixes.get(thread, ""), rest) for thread, rest in self._pending.items() if rest]
            self._pending.clear()
        for prefix, rest in pending:
            self._q.put(("log", f"{prefix}{rest}\n"))


def run_attempt(params: dict, log_q) -> None:
    """Convert every frozen item, cooperatively, on a worker thread. The body of the conversion worker thread.

    Touches no widget, no Tk variable, no estimator and no object the main thread also mutates -- **including the
    imported-file manager**: everything it needs arrived in *params* as frozen values, and everything it says goes out through
    *log_q* and the run's publisher. A worker that can only reach that queue is a worker that cannot read a Tk variable by
    accident.

    Every item -- direct and folder-derived alike -- goes through one pool of file-level workers (P14): a directly added file
    still takes the rich chapter/pause engine and a folder-derived file still takes the chunked batch worker, exactly as
    before, but both provenances share one resolved effective-worker count. Both engines are called unchanged, each with the
    destination the main thread planned for it and each with the controller's own cancel predicate.
    """
    run = RunContext(params, log_q)
    with contextlib.redirect_stdout(run.writer), \
            contextlib.redirect_stderr(run.writer):
        run.execute()
