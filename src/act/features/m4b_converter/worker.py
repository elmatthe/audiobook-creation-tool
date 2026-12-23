"""The M4B Converter's worker side of a run: preflight, the frozen plan, the attempt and its settlement.

Out of ``panel.py`` in v0.9.0 P06-D, unchanged. **Nothing here imports Tk, ``act.ui`` or the panel**: the worker thread
is handed only the three things the panel shares with it -- its Cancel latch, the lock that latch and every publication
decision are taken under, and the queue its pump drains -- so the body cannot reach a widget by construction, and it can
be run and tested without a display.

- :class:`ConversionWorker` is one run's worker body: read every source (preflight), let the plan reserve the run folder
  only once something is usable, then convert what the plan allows or a retry selected, one output at a time through
  :mod:`~act.features.m4b_converter.processing`, and settle the run once.
- :func:`merge_attempt` folds a retry's outcome into what the run already knew.
- The queue messages the panel's pump reads (:data:`RESULT_MESSAGE`, :data:`TIMING_MESSAGE`, :data:`PLAN_MESSAGE`) and
  the run's two stages are named here, where they are produced.

The panel keeps the window: it freezes the options, builds the controller and the reporter, starts this on a thread, and
adopts what comes back on the queue.
"""

from __future__ import annotations

import contextlib
from pathlib import Path

from act.core import numbering as m4b_numbering
from act.core import output_paths
from act.core.cancellation import ConversionCancelled
from act.core.job_reporting import TimingSample
from act.core.jobs import FailureLog, FailureRecord, JobState, RunResult
from act.media.ffmpeg import utils as ffmpeg_utils
from act.runtime.process import subprocess_utils as sp

from act.media.m4b import probe as m4b_probe
from act.media.m4b import winaudio as m4b_winaudio
from act.features.m4b_converter import continuous as m4b_continuous, metadata as m4b_metadata
from act.features.m4b_converter import plan as m4b_plan, processing as m4b_processing
from act.features.m4b_converter.plan import TOOL_KEY, PlanOptions

#: The two stages a run passes through. Preflight reads every source before
#: anything is written; conversion begins only once the whole run is decided.
#: They are separate stages rather than one because their progress means
#: different things: the first has no honest denominator until it finishes.
STAGE_PREFLIGHT = "preflight"
STAGE_CONVERT = "convert"

#: The ETA's unit of comparable work: one planned **segment**. Whole-book mode
#: yields one segment per usable book, so this is the same measurement Phase 9
#: took; naming the unit for what the plan actually counts is what lets the
#: shared estimator drop incomparable history by itself if the unit ever
#: changes again.
ETA_CATEGORY = "segment"

#: The queue message that hands a settled run back to the main thread, and the one
#: that carries a finished book's measured duration. Both travel on the panel's
#: existing worker queue beside "log", "progress" and "done". Neither is a second
#: event vocabulary: the run's *events* go through the shared stream, and nothing
#: here duplicates them.
RESULT_MESSAGE = "result"
TIMING_MESSAGE = "timing"

#: The queue message that hands the finished, immutable conversion plan back to
#: the main thread. It travels rather than being assigned from the worker for
#: the same reason every other result does: the panel's own state belongs to the
#: thread that owns the widgets. The plan itself is frozen, so what crosses is a
#: value, not a handle.
PLAN_MESSAGE = "plan"


def _holds_anything(folder) -> bool:
    """Whether *folder* exists and has anything in it (v0.8.2 application closeout C). Never raises."""
    if folder is None:
        return False
    try:
        return any(Path(folder).iterdir())
    except OSError:
        return False


def merge_attempt(prior, snapshot, *, retried_ids, completed, records, cancelled):
    """One cumulative disposition for a frozen run, across all of its attempts.

    A retry re-executes a **subset** of one run, so settling it from that subset
    alone would report the books it did not touch as ``NOT_ATTEMPTED`` -- turning
    an earlier success into an absence. This folds the attempt into what the run
    already knew:

    * a book that succeeded before still has succeeded;
    * a failure that was **not** retried keeps the record it already had;
    * a retried failure that succeeded loses its record and joins the completed;
    * a retried failure that failed again has its record **replaced** by the new
      attempt's, so Details describes what just happened rather than what used to;
    * a retried book the attempt never reached -- a cancellation partway down the
      list -- keeps its previous failure, because that is still the true and only
      known reason it was a retry candidate. Nothing is invented for it.

    Ordering is the frozen snapshot's, so the same run always settles the same
    way however many attempts it took and in whatever order things failed.

    ``retried_ids`` is the attempt's boundary and is enforced, not assumed: an
    occurrence this attempt was not asked to repeat is settled from *prior*
    alone, whatever the attempt reports about it. So a caller that supplied a
    stray completion or a stray failure record for an untouched book could not
    change that book's cumulative disposition even by accident.

    Pure, and built only from the public immutable shared values: no shared
    contract is extended, and no result is mutated -- ``RunResult.settle`` derives
    the state from the merged facts exactly as it does for a first attempt.
    """
    #: **The attempt boundary, enforced here rather than merely assumed.**
    #: ``retried_ids`` is what this attempt was asked to repeat, and it is the
    #: only thing the attempt is allowed to speak about: both halves of what it
    #: reports are restricted to it, so an occurrence outside the attempt is
    #: settled from *prior* alone no matter what a caller supplies for it. That
    #: is what makes one retry structurally incapable of turning an untouched
    #: book's success into a failure, or an unretried failure into a success.
    #:
    #: Deliberately silent rather than raising. This seam produces the run's one
    #: terminal disposition, so refusing here would leave a finished run with no
    #: result at all and a panel still reporting itself busy -- strictly worse,
    #: for the person waiting, than declining to believe a claim about a book
    #: this attempt never ran. The shared layer keeps its own contract errors for
    #: values it can reject *before* any work has happened; this is after.
    attempted = frozenset(retried_ids)
    position = {item_id: index for index, item_id in enumerate(snapshot.item_ids)}
    fresh = {entry.item_id: entry for entry in records
             if entry.item_id is not None and entry.item_id in attempted}
    succeeded_now = {item_id for item_id in completed if item_id in attempted}

    kept: dict = {}
    for entry in prior.failures.records:
        if entry.item_id is None:
            continue  # job-level; carried separately below, never re-attributed
        if entry.item_id in succeeded_now:
            continue  # retried and earned its way out of the log
        kept[entry.item_id] = fresh.get(entry.item_id, entry)
    for item_id, entry in fresh.items():
        kept.setdefault(item_id, entry)

    fatal = tuple(e for e in prior.failures.records if e.item_id is None)
    fatal += tuple(e for e in records if e.item_id is None)
    ordered = tuple(
        kept[item_id] for item_id in
        sorted(kept, key=lambda value: position.get(value, len(position))))

    earlier = set(prior.completed_ids)
    merged_completed = tuple(
        item_id for item_id in snapshot.item_ids
        if item_id in earlier or item_id in succeeded_now)
    log = FailureLog(snapshot_id=snapshot.snapshot_id, records=fatal + ordered)
    return RunResult.settle(
        snapshot, log, completed_ids=merged_completed, cancelled=cancelled)


def measured_duration(path, *, cancelled=None):
    """How long a produced file is as FFmpeg decodes it, or ``None`` if that could not be established.

    v0.9.0 P06-D: decoded (:func:`~act.features.m4b_converter.processing.decoded_seconds`), where it was the header's
    claim, and stopped by *cancelled* like every other child of the run. Handed to the executor bound to the run's
    latch, so the length check can be exercised without media, and kept at module level because the worker thread
    reaches for exactly three attributes on the panel and this is not going to become a fourth.
    """
    return m4b_processing.decoded_seconds(path, cancelled=cancelled)


class ConversionWorker:
    """One run's worker body, bound to exactly what the panel shares with its worker thread.

    ``_cancel_event`` is the panel's low-level Cancel latch (``close()`` sets it too), ``_cancel_decision`` the lock that
    latch is set under and every publication is decided under (v0.7.2 Phase 9, R9-04), and ``_log_q`` the queue the
    panel's pump drains on the thread that owns the widgets. The names are the panel's own, so the body below reads as
    it did inside the panel; nothing else of the panel crosses.
    """

    def __init__(self, *, cancel_event, cancel_decision, log_q) -> None:
        self._cancel_event = cancel_event
        self._cancel_decision = cancel_decision
        self._log_q = log_q

    def convert(self, params: dict):
        """Run the conversion, and **never let anything escape this thread**.

        The body below is the run. This wrapper exists because the body is not
        the last word on whether the window unlocks: ``done`` is, and ``done`` is
        sent from inside the body. An exception thrown anywhere in the execution
        loop -- the final move meeting a full disk, an ejected volume, or a file
        an antivirus scanner still holds open -- therefore ended the worker
        thread with ``_busy`` still set, the controller still ``RUNNING`` and
        ``Convert`` disabled for the rest of the session, with nothing said to
        the user. A daemon thread dying silently is the one failure a person
        cannot work around.

        So the shape ``JobController`` prescribes for a worker, and that the TTS
        and Cover panels already use, is applied here: settle the run, say so,
        and send ``done`` regardless. The settlement is guarded too, because a
        fault raised while reporting a fault must not be the thing that strands
        the window.
        """
        try:
            # Every continuous decoder this thread starts is closed when the run
            # ends, however it ends (v0.7.2 Phase 7B): the body closes each one on
            # every route out of its book, and this is the backstop for a route
            # the body never reached.
            controller = params.get("controller")
            # v0.8.x P5-I-R3: every contained FFmpeg/ffprobe of this run is ordered against its Cancel and settled with it.
            run = sp.run_context(controller.cancel_check) if controller is not None else contextlib.nullcontext()
            with m4b_continuous.owned_decoders(), run:
                self._run_conversion(params)
        except ConversionCancelled:
            # The body handles its own cancellation and sends ``done``. Reaching
            # here means one escaped a path that does not, so settle it as a
            # cancellation rather than as a fault.
            self._settle_unexpected(params, None)
        except BaseException as exc:  # noqa: BLE001 - deliberately everything
            self._settle_unexpected(params, exc)

    def _settle_unexpected(self, params: dict, exc: BaseException | None) -> None:
        """Close out a run whose worker did not finish, and free the window.

        Every step is independently guarded: a failure while reporting a failure
        must not strand the panel. ``done`` is sent last and unconditionally,
        because that is the message ``_finish_idle`` listens for.
        """
        detail = "" if exc is None else f"{type(exc).__name__}: {exc}"
        message = ("The run stopped unexpectedly and was not completed."
                   if exc is not None else "Cancelled.")
        try:
            self._log_q.put(("log", f"\n  ✗ {message}\n"
                                    + (f"     {detail}\n" if detail else "")))
        except Exception:  # pragma: no cover - a queue that will not take a line
            pass
        controller = params.get("controller")
        reporter = params.get("reporter")
        try:
            problem = (sp.containment_problem(controller.cancel_check) if controller is not None else None)
            if controller is not None and (exc is not None or problem is not None):
                # v0.8.x P5-I-R3: never CANCELLED with a contained process of the run not confirmed ended.
                final = controller.fail(message if exc is not None else sp.CONTAINMENT_FAILED_MESSAGE,
                                        detail if exc is not None else problem)
                if reporter is not None:
                    reporter.completed(final)
            elif controller is not None:
                final = controller.finish_cancelled()
                if reporter is not None:
                    reporter.cancelled(final)
        except Exception:  # pragma: no cover - already failing; do not mask it
            pass
        try:
            self._log_q.put(("done", ("\nThe run did not complete.\n", None)))
        except Exception:  # pragma: no cover
            pass

    def _run_conversion(self, params: dict):
        """Preflight the whole run, plan it, then convert what the plan allows.

        **The order is the contract.** Every source is read first, on this
        thread -- no ffprobe call may ever run on the thread that owns the
        widgets, because a forty-seven-chapter book must not freeze the window.
        Only once every source has been judged is a run directory reserved and
        every destination planned; only then does anything get written. So a
        queue whose books are all unreadable reserves nothing at all and leaves
        no empty numbered folder behind.

        The plan is the single authority from that point on. This body reads no
        widget, no variable and no manager: it was handed frozen occurrences and
        one frozen :class:`~act.features.m4b_converter.plan.PlanOptions`, and it consults
        them and the plan alone.

        **A retry enters below the preflight.** When ``retry_ids`` is present the
        plan already exists and arrived with the call, so nothing here probes a
        source, validates a chapter map, partitions a timeline, selects a cover,
        reserves a directory or plans a destination -- every one of those answers
        was frozen before the first attempt wrote anything, and re-deriving one
        now is exactly how a retry would land somewhere other than the run it is
        repeating. It converts the selected books, at their original names, and
        folds the outcome into what the run already knew.
        """
        imported = params["imported_files"]
        options = params.get("options") or PlanOptions()
        controller = params.get("controller")
        reporter = params.get("reporter")
        snapshot = params.get("snapshot")
        clock = params.get("clock")
        run_id = params.get("run_id")
        attempt = params.get("attempt", 0)
        # A retry arrives with the frozen plan, the ordered subset to re-execute
        # and the run's cumulative disposition so far. All three are ``None`` on
        # a first attempt, and that is the only thing that tells the two apart.
        retry_ids = params.get("retry_ids")
        prior = params.get("prior_result")
        retrying = retry_ids is not None
        timed = clock is not None and run_id is not None
        cancelled = False
        completed: list = []
        failures: list = []
        reservation = None

        def checkpoint() -> None:
            """The one cooperative boundary, and it sits **between sources**.

            An ffprobe read and an ffmpeg encode are both indivisible at this
            phase, so a pause asked for during either is honoured here rather
            than there. The cancel latch is mirrored into the controller instead
            of being acted on directly, so ``checkpoint()`` remains the single
            place that decides what a request means.
            """
            if controller is not None:
                if self._cancel_event.is_set():
                    controller.request_cancel()
                controller.checkpoint()
            elif self._cancel_event.is_set():
                raise ConversionCancelled("Cancelled.")

        def note(item_id, message, detail, stage, *, retryable):
            """Record one failure once, in both the typed log and the report.

            ``retryable`` has **no default on purpose.** The two callers below sit
            at genuinely different stages -- one refuses a source that never got a
            plan entry, the other loses a book that had one -- and a helper that
            stamped the same answer on both is precisely how a preflight failure
            came to be offered a retry it could not possibly execute.
            """
            if snapshot is not None:
                failures.append(FailureRecord(
                    item_id=item_id, stage=stage,
                    display_message=message, technical_detail=detail,
                    retryable=retryable, snapshot_id=snapshot.snapshot_id))
            if reporter is not None:
                reporter.failure(message, detail, item_id=item_id, stage=stage)

        # ------- preflight: read every source before deciding anything -------
        #
        # **Empty on a retry**, which is what skips it: the plan this produces
        # already exists and arrived with the call, and running it again would
        # re-open every question that plan has already answered.
        reports: dict = {}
        # **The audio route of each split book, decided here and frozen into the
        # plan** (v0.7.2 Phase 7B, ACT72-012): decoded once and cut, when the
        # probe and a packet scan prove it gives the same samples, else sought
        # per chapter as before. A scan is a child process like the probe, so it
        # also runs between checkpoints; Cancel stops it at once.
        routes: dict = {}

        def asked_to_stop() -> bool:
            if self._cancel_event.is_set():
                return True
            return controller is not None and controller.cancel_check()

        # v0.8.x P5-I-R3 remediation 2: settle_bound finds the Cancel click through it (the packet scan's stop window).
        asked_to_stop.controller = controller

        try:
            for entry in (() if retrying else imported):
                checkpoint()
                if reporter is not None:
                    reporter.current_item(
                        entry.occurrence_id, f"Examining {entry.path.name}")
                self._log_q.put(("log", f"  Examining {entry.path.name}…\n"))
                # v0.8.x P5-I-R3: a probe answers to the run's Cancel (stopped, raises ConversionCancelled -- handled
                # below); the checkpoint records that this worker saw it, without which the run could not end as cancelled.
                with sp.cancellable(controller.cancel_check if controller is not None else asked_to_stop, checkpoint):
                    reports[entry.occurrence_id] = m4b_probe.probe_source(entry.path)
                recovery = reports[entry.occurrence_id].chapter_recovery
                if recovery:
                    if reports[entry.occurrence_id].original_probe is not None:
                        self._log_q.put(("log", "  Using the independently validated Nero chapter table.\n"))
                    if reporter is not None:
                        reporter.technical(f"{entry.path.name}: {recovery}")
                if options.split:
                    decision = m4b_continuous.qualify(
                        entry.path, reports[entry.occurrence_id], split=True,
                        cancelled=asked_to_stop)
                    if decision.continuous:
                        routes[entry.occurrence_id] = decision.route
                    if reporter is not None:
                        reporter.technical(
                            f"{entry.path.name}: audio route "
                            f"{'decoded once' if decision.continuous else 'seek per chapter'}"
                            f" ({decision.reason})")
        except ConversionCancelled:
            cancelled = True

        plan = params.get("plan")
        if not cancelled and not retrying:
            def _reserve_run():
                """The run's one reservation seam.

                Called *by the plan*, and only once it has found something
                genuinely usable -- which is what puts the folder after
                validation and before any destination is planned.
                """
                nonlocal reservation
                reservation = output_paths.reserve_run_directory(
                    TOOL_KEY, effective=params.get("run_config"))
                return reservation.run_directory, reservation.planner()

            try:
                plan = m4b_plan.assemble_plan(
                    snapshot_id=run_id or "m4b-run",
                    entries=imported,
                    reports=reports,
                    options=options,
                    reserve=_reserve_run,
                    continuous=routes,
                )
            except Exception as exc:
                # Nothing was written, so a directory reserved a moment ago is
                # still empty and is given back rather than left lying about.
                if reservation is not None:
                    output_paths.release_if_empty(reservation)
                detail = f"{type(exc).__name__}: {exc}"
                self._log_q.put(("log", f"\n  ✗ The run could not be planned: {exc}\n"))
                if snapshot is not None:
                    failures.append(FailureRecord(
                        item_id=None, stage=STAGE_PREFLIGHT,
                        display_message="This run could not be planned, so nothing was converted.",
                        technical_detail=detail, retryable=False,
                        snapshot_id=snapshot.snapshot_id))
                if reporter is not None:
                    reporter.failure(
                        "This run could not be planned, so nothing was converted.",
                        detail, stage=STAGE_PREFLIGHT)

        if plan is not None and not retrying:
            self._log_q.put((PLAN_MESSAGE, plan))
            # Every source that will not be converted, reported before any
            # output exists. A preflight failure is typed, keeps its occurrence
            # and never becomes an empty success.
            for failure in plan.unusable:
                self._log_q.put((
                    "log", f"\n  ✗ {failure.source.name}: {failure.message}\n"))
                # Typed, non-fatal, nothing written -- and **not** a Retry Failed
                # candidate, which is the classification itself and not an
                # afterthought: this occurrence has no ``ItemPlan`` and no frozen
                # destination, so there is nothing for an in-place retry to
                # re-execute. A corrected source comes back through a new run.
                note(failure.occurrence_id, failure.message, failure.detail,
                     STAGE_PREFLIGHT, retryable=failure.retryable)

        # **What this attempt runs**, and the only place the two shapes differ:
        # everything the plan found usable, or the frozen subset a retry selected.
        # Either way these are plan entries, in the plan's own order.
        if plan is None:
            run_items: tuple = ()
        elif retrying:
            wanted = set(retry_ids)
            run_items = tuple(
                item for item in plan.items if item.occurrence_id in wanted)
        else:
            run_items = tuple(plan.items)
        # The denominator describes the work about to be done, not the whole run:
        # a retry that converts everything it was asked to must fill the bar.
        total = sum(item.total_segments for item in run_items)
        outdir = plan.run_directory if plan is not None else None
        if plan is not None and run_items:
            if outdir is not None:
                self._log_q.put(("log", f"\nOutput folder: {outdir}\n"))
                if reporter is not None:
                    reporter.output_location(outdir)
            if reporter is not None:
                # **The authoritative denominator, published exactly once per
                # attempt.** It is the segment count of the work this attempt
                # will do, not the imported-file count -- so a first attempt
                # publishes the plan's total and a retry publishes only what it
                # was asked to re-run, and either one fills the bar when it
                # converts everything it set out to.
                reporter.stage_changed(
                    STAGE_CONVERT,
                    "Retrying…" if retrying else "Converting…")
                reporter.progress(0, total, stage=STAGE_CONVERT)

        # ------- execution -------
        #
        # From here on the plan is the only authority. Nothing below re-probes a
        # source, rebuilds a span, renames a segment, re-plans a destination,
        # re-selects a cover or reads a widget: every one of those answers was
        # frozen before the run directory existed, and reinterpreting one now is
        # how a retry would land somewhere different from the run it repeats.
        done = 0
        if run_items and not cancelled:

            def interrupted() -> bool:
                """The low-level latch a running child is polled against.

                Both doors into a cancellation are read: this panel's own event,
                which `close()` also sets, and the controller's request. The
                controller stays the **state** authority -- this is only the
                signal that has to reach a process mid-encode, which a
                checkpoint between segments cannot do on its own.
                """
                if self._cancel_event.is_set():
                    return True
                return controller is not None and controller.cancel_check()

            def authorize_publication() -> bool:
                """Cancel or this output's commit: whichever comes first (v0.7.2 Phase 9, P9-02).

                Asked once per output, immediately before the finished file
                is given its name. ``interrupted`` above is a look, and a look
                followed by the commit leaves a gap: Cancel could latch and
                return, and the file then appeared and the run said it had
                succeeded. The controller decides it in one step under the
                lock its Cancel latch is taken under, and records a commit it
                grants, so ``finish_cancelled`` cannot be reached while one is
                still landing. This panel's own latch is set a moment before
                the controller hears of a Cancel, so it is read too, and read
                under the lock ``_latch_cancel`` sets it under, held until the
                controller has answered: a Cancel whose latch is set first is
                the Cancel that came first (remote re-review R9-04). The lock
                is released before the file is published.
                """
                with self._cancel_decision:
                    if self._cancel_event.is_set():
                        return False
                    return controller is None or controller.authorize_commit()

            def publication_finished() -> None:
                if controller is not None:
                    controller.commit_finished()

            commit_gate = m4b_processing.CommitGate(
                authorize=authorize_publication, finished=publication_finished)

            # Every frozen occurrence's path, normalised once for this attempt (v0.8.2 Checkpoint 5): each output's
            # "never one of the inputs" check is then one lookup. Before, every output normalised every source again
            # (D outputs from N books: D·(N+1) path resolutions per attempt). Same sources, same key, same refusal.
            sources = tuple(entry.path for entry in imported)
            inputs = output_paths.InputIndex(sources)

            def announce(argv) -> None:
                """One command, into the transcript and the Details pane."""
                line = " ".join(str(part) for part in argv)
                self._log_q.put(("log", "  ffmpeg: " + line + "\n"))
                if reporter is not None:
                    reporter.technical(line)

            # **Whole-book sequential numbering (Decision 21A/28A).** One
            # counter for the whole run attempt, started from the frozen
            # `Start #`, and created at all only when this is a whole-book
            # run with Auto-number on.
            #
            # The eligibility test is the run's **mode**, deliberately not
            # `item.fragment`. A chapterless book in split mode is planned as
            # one non-fragment whole-file output, so keying off the item
            # would hand it a whole-run sequence number in a run where
            # auto-numbering does not apply at all.
            #
            # **A retry continues the sequence; it does not restart it.** The
            # counter is per attempt, so a retry gets a new one -- but the run is
            # the same run, and the books that already succeeded already carry
            # their numbers. It therefore starts where the run has actually got
            # to: the frozen ``Start #`` plus however many books this run has
            # successfully written so far, taken from the cumulative result and
            # never from a filename, an output tag or a directory listing.
            first = plan.start_number
            if retrying and prior is not None:
                first += len(prior.completed_ids)
            numbers = (m4b_numbering.SuccessNumbers(first)
                       if plan.auto_number and not plan.split else None)

            for index, item in enumerate(run_items):
                item_id = item.occurrence_id
                in_file = item.source
                finalised: list = []
                failure = None
                # Proposed, not taken. The number has to exist before ffmpeg
                # runs because it is written into the file; it counts only
                # once the file actually exists.
                tentative = None if numbers is None else numbers.propose()

                if reporter is not None:
                    reporter.current_item(item_id, f"Converting {in_file.name}")
                self._log_q.put((
                    "log",
                    f"\n[{index + 1}/{len(run_items)}] {in_file.name} "
                    f"-> {item.total_segments} file(s)\n"))

                if plan.split and not item.chaptered:
                    # Decision 18A: a genuinely chapterless book is a success in
                    # split mode, written whole and named as a whole book.
                    note_text = (f"{in_file.name} has no chapters, so it was "
                                 f"written as one file: "
                                 f"{item.segments[0].destination.name}")
                    self._log_q.put(("log", f"  {note_text}\n"))
                    if reporter is not None:
                        reporter.warning(note_text, "chapterless source (18A)")
                if item.undecodable_xhe and item.windows_decode:
                    # v0.6.2 Plan 5 Phase 15: ffmpeg drops 23.91% of a real
                    # xHE-AAC book's frames, so Windows decodes this one.
                    note_text = (f"{in_file.name} is xHE-AAC, so its audio is "
                                 "decoded by Windows rather than by ffmpeg.")
                    self._log_q.put(("log", f"  {note_text}\n"))
                    if reporter is not None:
                        reporter.warning(note_text, f"codec={item.codec_hint}")
                elif item.undecodable_xhe:
                    trouble = (f"{in_file.name} is xHE-AAC and this ffmpeg "
                               "build has no decoder for it on this platform, "
                               "so the output may be sped up or choppy.")
                    self._log_q.put(("log", f"  \u26a0 WARNING: {trouble}\n"))
                    if reporter is not None:
                        reporter.warning(trouble, f"codec={item.codec_hint}")

                # One decode serves every output of this item. Seeking a USAC
                # decoder costs 0.183s of primed audio per jump -- measured --
                # so a split book is cut in the PCM stream instead, in the
                # frozen order the segments already run in.
                timeline = None
                if item.windows_decode:
                    try:
                        timeline = m4b_winaudio.PcmTimeline(
                            in_file, cancelled=interrupted)
                    except Exception as exc:  # noqa: BLE001
                        note(item_id,
                             f"{in_file.name}: its audio could not be decoded.",
                             f"{type(exc).__name__}: {exc}",
                             STAGE_CONVERT, retryable=True)
                        continue

                # **One decode for the whole book** when preflight proved it
                # (v0.7.2 Phase 7B): each chapter is cut from it at absolute
                # sample positions. Started fresh for every attempt, a retry
                # included, and closed on every route out of this book.
                decoder = None
                if item.continuous is not None:
                    decoder = m4b_continuous.ContinuousDecoder(
                        item.continuous, ffmpeg=ffmpeg_utils.ffmpeg_cmd(),
                        source=in_file, workspace=plan.run_directory)
                    try:
                        announce(decoder.start())
                    except Exception as exc:  # noqa: BLE001
                        decoder.close()
                        note(item_id,
                             f"{in_file.name}: its audio could not be decoded.",
                             f"{type(exc).__name__}: {exc}",
                             STAGE_CONVERT, retryable=True)
                        continue
                    self._log_q.put((
                        "log", f"  {in_file.name} is decoded once for all its "
                               f"chapters.\n"))

                for segment in item.segments:
                    # **The safe checkpoint, and it now sits between segments.**
                    # An ffmpeg encode is indivisible, so a pause asked for
                    # during one is honoured here -- after that segment has been
                    # measured and finalised, never by suspending the process.
                    try:
                        checkpoint()
                    except ConversionCancelled:
                        cancelled = True
                        break

                    if item.fragment:
                        tags = m4b_metadata.segment_tags(
                            plan.metadata_mode,
                            title=segment.title,
                            order=segment.track or segment.order,
                            source=item.tags,
                            replacement=plan.replacement,
                        )
                    else:
                        # Success-only: this is the number the book *would*
                        # carry. Nothing has been consumed yet, so a failure
                        # below leaves it available for the next book and the
                        # run comes out gap-free.
                        number = None if tentative is None else tentative.number
                        tags = m4b_metadata.whole_book_tags(
                            plan.metadata_mode,
                            source=item.tags,
                            replacement=plan.replacement,
                            track=number,
                        )

                    work = m4b_processing.SegmentWork(
                        source=in_file,
                        destination=segment.destination,
                        # v0.9.0 P06-D: what this output must hold, from the frozen plan (its span, or the audio the
                        # source declares), never from the output it is about to judge.
                        expected_duration=item.expected_audio(segment),
                        sample_rate=item.sample_rate,
                        quality=plan.quality,
                        metadata_mode=plan.metadata_mode,
                        tags=tags,
                        decoder_args=item.decoder_args,
                        picture=item.picture,
                        span=((segment.start, segment.end) if item.fragment
                              else None),
                        # Carried, never re-derived: the preflight already
                        # decided this, and it is the only thing that entitles a
                        # duration mismatch to name a cause.
                        undecodable_xhe=item.undecodable_xhe,
                        windows_decode=item.windows_decode,
                        pcm_args=(tuple(item.continuous.pcm_args()) if decoder is not None
                                  else () if timeline is None
                                  else tuple(timeline.format.ffmpeg_input_args())),
                        continuous_decode=decoder is not None and item.fragment,
                        # Frozen at preflight with everything else, so the worker
                        # never re-opens the book to recover what its chapters
                        # were called.
                        chapter_titles=item.chapter_titles,
                        recovered_chapters=item.recovered_chapters,
                    )

                    self._log_q.put((
                        "log", f"  -> {segment.destination}\n"))
                    started = clock() if timed else None
                    feed = None
                    if timeline is not None:
                        wanted = (timeline.bytes_for(segment.end - segment.start)
                                  if item.fragment else None)

                        def feed(write, _wanted=wanted):
                            timeline.feed(write, _wanted)
                    elif decoder is not None:
                        # Absolute positions, never a running sum of rounded
                        # durations: the samples the seek would have kept.
                        first, count = m4b_continuous.chapter_frames(
                            segment.start, segment.end, item.continuous.sample_rate)

                        def feed(write, _first=first, _count=count,
                                 _last=segment is item.segments[-1]):
                            decoder.feed(write, _first, _count, last=_last)

                    outcome = m4b_processing.convert_segment(
                        work,
                        ffmpeg=ffmpeg_utils.ffmpeg_cmd(),
                        cancelled=interrupted,
                        measure=lambda path: measured_duration(path, cancelled=interrupted),
                        sources=sources,
                        inputs=inputs,
                        on_command=announce,
                        feed=feed,
                        stop_feed=None if decoder is None else decoder.close,
                        commit=commit_gate,
                    )
                    ended = clock() if timed else None

                    if outcome.cancelled:
                        cancelled = True
                        break
                    if not outcome.finalised:
                        failure = outcome
                        self._log_q.put(("log", f"  \u2717 {outcome.message}\n"))
                        done += 1
                        if reporter is not None:
                            reporter.progress(done, total, item_id=item_id,
                                              stage=STAGE_CONVERT)
                        break

                    finalised.append(outcome.destination)
                    self._log_q.put(("log", "  \u2713 Done\n"))
                    done += 1
                    if started is not None:
                        self._log_q.put((TIMING_MESSAGE, TimingSample(
                            run_id=run_id, attempt=attempt,
                            category=ETA_CATEGORY,
                            duration=float(ended) - float(started))))
                    if reporter is None:
                        self._log_q.put(("progress", (done, total)))
                    else:
                        reporter.progress(done, total, item_id=item_id,
                                          stage=STAGE_CONVERT)

                if cancelled or failure is not None:
                    # **A partially split book must never look complete.** The
                    # segments already written for *this* item are taken back;
                    # every other book's finished work is untouched.
                    removed = m4b_processing.remove_outputs(
                        finalised, inside=plan.run_directory)
                    if removed:
                        self._log_q.put((
                            "log",
                            f"  {len(removed)} incomplete file(s) for "
                            f"{in_file.name} were removed.\n"))
                    # ...and the folders made for this book, once empty (v0.7.2, ACT72-029): a split book's own
                    # folder stayed behind empty. Never the run folder, never a folder that holds anything.
                    m4b_processing.prune_empty_folders(
                        [segment.destination for segment in item.segments],
                        inside=plan.run_directory)

                if failure is not None:
                    # Named by book *and* by output: a split run has many
                    # outputs per book, and "which file" is the first thing
                    # a person needs to know.
                    # An execution failure **is** retryable: this book has an
                    # executable plan entry and frozen destinations, so repeating
                    # it needs nothing re-decided and lands exactly where the
                    # first attempt was going to put it.
                    note(item_id, f"{in_file.name}: {failure.message}",
                         failure.detail, STAGE_CONVERT, retryable=True)
                elif not cancelled:
                    completed.append(item_id)
                    # **The only place the counter moves.** Reached only when
                    # every segment of this item converted, validated and was
                    # finalised -- so a failure, a drift breach, an occupied
                    # destination or a cancellation all consume nothing.
                    if tentative is not None:
                        numbers.commit(tentative)

                if timeline is not None:
                    # Released on every route out of this item, including a
                    # failure or a cancel: a live decoder is a held file handle.
                    timeline.close()
                if decoder is not None:
                    # The same for the continuous decoder, a process: stopped if
                    # it still runs (a failed or cancelled book) and reaped.
                    if not decoder.close():
                        self._log_q.put((
                            "log", "  \u26a0 The decoder did not exit when asked.\n"))

                if cancelled:
                    # Settled only now: the child is reaped, its temporary file
                    # is gone and the partial book has been taken back. The
                    # checkpoint is what records the acknowledgement, without
                    # which the controller refuses to report CANCELLED at all.
                    try:
                        checkpoint()
                    except ConversionCancelled:
                        pass
                    break

        containment_failed = False
        problem = None
        if snapshot is not None and controller is not None:
            # v0.8.x P5-I-R3: finished or cancelled only once every contained process of the run is confirmed ended --
            # asked BEFORE the result is settled (remediation 9), so the one RunResult and the one terminal event agree.
            problem = sp.containment_problem(controller.cancel_check)
            if problem is not None:
                cancelled, containment_failed = False, True
                failures.append(FailureRecord(
                    item_id=None, stage=STAGE_CONVERT, display_message=sp.CONTAINMENT_FAILED_MESSAGE,
                    technical_detail=problem, retryable=False, snapshot_id=snapshot.snapshot_id))
        if snapshot is not None:
            if retrying and prior is not None:
                # **The run, not the attempt.** A retry re-ran a subset, so
                # settling it from that subset alone would report every book it
                # did not touch as never attempted -- turning an earlier success
                # into an absence.
                settled = merge_attempt(
                    prior, snapshot, retried_ids=retry_ids,
                    completed=tuple(completed), records=tuple(failures),
                    cancelled=cancelled)
            else:
                log = FailureLog(
                    snapshot_id=snapshot.snapshot_id, records=tuple(failures))
                settled = RunResult.settle(
                    snapshot, log, completed_ids=tuple(completed),
                    cancelled=cancelled)
            if controller is not None:
                if problem is not None:
                    if reporter is not None:
                        reporter.technical(problem)
                    final = controller.fail(sp.CONTAINMENT_FAILED_MESSAGE, problem)
                elif cancelled:
                    final = controller.finish_cancelled()
                elif settled.state is JobState.COMPLETED_WITH_FAILURES:
                    final = controller.complete_with_failures()
                elif settled.state is JobState.FAILED:
                    final = controller.fail(
                        "This run could not be planned, so nothing was converted.")
                else:
                    final = controller.succeed()
                if reporter is not None:
                    if cancelled:
                        reporter.cancelled(final)
                    else:
                        reporter.completed(final)
            self._log_q.put((RESULT_MESSAGE, settled))

        if containment_failed:
            self._log_q.put(("done", (f"\n{sp.CONTAINMENT_FAILED_MESSAGE}\n", outdir)))
        elif cancelled and not _holds_anything(outdir):
            # v0.8.2 application closeout (C): a cancelled run that kept nothing gives its empty run folder back, so
            # there is no folder to name or to show.
            self._log_q.put(("done", ("\nCancelled. Nothing was kept, so no output folder remains.\n", None)))
        elif cancelled:
            self._log_q.put(("done", (f"\nCancelled. Output so far: {outdir}\n", outdir)))
        elif outdir is None:
            self._log_q.put((
                "done", ("\nNothing could be converted, so no output folder was "
                         "created.\n", None)))
        else:
            self._log_q.put(("done", (f"\nAll done. Output: {outdir}\n", outdir)))
