"""The Tk adapters of a run: its controls, progress, log and locking, and the one that composes them.

v0.6.0 Drop 3 (Plan 3), Phase 8; the import side, the main-thread rule and the shared widget helpers moved to
:mod:`act.ui.import_ui`, :mod:`act.ui.main_thread` and :mod:`act.ui.widgets` in v0.9.0 P05-F, along the line ``act.core``
already draws between importing and jobs.

Every decision these controls render was already made somewhere else:

===========================  =========================================================
Question                     Who answers it
===========================  =========================================================
What state is the job in?    :class:`~act.core.jobs.JobController`, through its events
Which controls are locked?   :data:`~act.core.jobs.LOCK_MATRIX` / ``is_locked``
Which buttons are offered?   :func:`~act.core.jobs.is_available`
Which events count?          :class:`~act.core.job_reporting.JobEventStream`
What does Summary say?       :func:`~act.core.job_reporting.project_summary`
What does Details say?       :func:`~act.core.job_reporting.detail_lines`
How much progress?           :class:`~act.core.job_reporting.ProgressView`
How long is left?            :class:`~act.core.job_reporting.EtaEstimator`
Where does a log line go?    :class:`~act.core.job_reporting.LoggerBridge`
What does it look like?      the appearance bundle, through :func:`act.ui.widgets.style_name`
===========================  =========================================================

Nothing above is reimplemented here. There is no second cancellation controller, no second event stream, no second
progress implementation, no second logger bridge, no second estimator, no output planner and no job-state authority. If
a question is not answered by one of the services in that table, this module does not answer it either.

Composition, not inheritance
---------------------------
§6.15 asks for "composition and callback/protocol boundaries rather than a universal
base panel or inheritance hierarchy that later tools must fight". So every class here
*owns* a ``frame`` rather than *being* one, every decision a tool must make arrives as
a callback, and nothing is abstract. A panel builds what it wants and hands these
components a parent widget; it never inherits from one, and it is never forced into a
layout this module chose.

What this module does not do
----------------------------
No output is created, reserved, inspected or validated, no source file is touched, no
subprocess runs and no setting is written. Every method that reaches Tk opens with
:meth:`~act.ui.main_thread.MainThreadGuard.require`; worker events arrive on the caller's
:class:`~act.ui.main_thread.MainThreadPump`.

Light/Dark: :meth:`SummaryDetailsView.apply_appearance` re-colours the two classic ``Text`` widgets after a toggle, the
one thing a ``ttk.Style`` change cannot reach.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import replace
from tkinter import font as tkfont
from tkinter import ttk

from act.core.job_reporting import (
    CALCULATING,
    DEFAULT_PUMP_LIMIT,
    EtaEstimator,
    JobEvent,
    JobEventStream,
    LoggerBridge,
    ProgressMode,
    ProgressView,
    SummaryView,
    detail_lines,
    project_summary,
)
from act.core.jobs import ControlKind, JobAction, JobState, RunResult, is_available, is_locked
from act.ui import appearance, widgets
from act.ui.main_thread import MainThreadGuard, MainThreadPump, UiContractError

__all__ = [
    "LockGroup",
    "JobControlBar",
    "JobStatusView",
    "SummaryDetailsView",
    "JobAdapter",
    "eta_is_estimated",
]

# --------------------------------------------------------------------------- #
# Input and processing-option locking
# --------------------------------------------------------------------------- #


class LockGroup:
    """Applies the approved UI-neutral lock contract to real widgets.

    A caller registers widgets under a :class:`~act.core.jobs.ControlKind` and
    calls :meth:`apply` with the job's state. Which kinds lock in which states is not
    decided here — :data:`~act.core.jobs.LOCK_MATRIX` decided it in Phase 6, and
    this only turns the answer into ``state="disabled"``.

    A registered target may be a widget, or any object exposing ``set_locked(bool)``
    (which is how the composite components below register as a single unit).
    """

    __slots__ = ("_guard", "_targets", "_closed", "_last")

    def __init__(self, *, thread_id: int | None = None) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._targets: dict[ControlKind, list[object]] = {}
        self._closed = False
        self._last: Mapping[ControlKind, bool] = {}

    @property
    def last_applied(self) -> Mapping[ControlKind, bool]:
        return dict(self._last)

    @property
    def closed(self) -> bool:
        return self._closed

    def register(self, kind: ControlKind, *targets: object) -> None:
        self._guard.require("register")
        if not isinstance(kind, ControlKind):
            raise UiContractError(f"kind must be a ControlKind, got {type(kind).__name__}")
        if self._closed:
            return
        bucket = self._targets.setdefault(kind, [])
        for target in targets:
            if target is not None and target not in bucket:
                bucket.append(target)

    def registered(self, kind: ControlKind) -> tuple[object, ...]:
        return tuple(self._targets.get(kind, ()))

    def apply(self, state: JobState) -> Mapping[ControlKind, bool]:
        """Lock or unlock every registered target. Returns kind -> locked."""
        self._guard.require("apply")
        if not isinstance(state, JobState):
            raise UiContractError(f"state must be a JobState, got {type(state).__name__}")
        applied: dict[ControlKind, bool] = {}
        for kind in ControlKind:
            locked = is_locked(kind, state)
            applied[kind] = locked
            if self._closed:
                continue
            for target in self._targets.get(kind, ()):
                setter = getattr(target, "set_locked", None)
                if callable(setter):
                    setter(locked)
                else:
                    widgets.enable(target, not locked)
        self._last = applied
        return applied

    def close(self) -> None:
        self._guard.require("close")
        self._closed = True
        self._targets.clear()


# --------------------------------------------------------------------------- #
# Job controls
# --------------------------------------------------------------------------- #


class JobControlBar:
    """Pause / Resume / Cancel / Retry Failed, offered exactly when §6.14 allows.

    Availability is not decided here. :func:`~act.core.jobs.is_available` decided
    it in Phase 6, including the rule that Retry Failed appears only when a completed
    run actually holds a retryable failure, and this turns that answer into button
    state. Pressing a button calls the caller's callback; the adapter never guesses
    what a tool wants pausing or retrying to mean.
    """

    __slots__ = ("_guard", "_theme", "_closed", "_state", "_has_retryable",
                 "_callbacks", "frame", "buttons")

    LABELS = {
        JobAction.PAUSE: "Pause",
        JobAction.RESUME: "Resume",
        JobAction.CANCEL: "Cancel",
        JobAction.RETRY_FAILED: "Retry Failed",
    }

    #: The stable ``appearance.BUTTON_ACTION_ROLES`` key each control draws by.
    STYLE_ACTIONS = {
        JobAction.PAUSE: "pause",
        JobAction.RESUME: "resume",
        JobAction.CANCEL: "cancel",
        JobAction.RETRY_FAILED: "retry",
    }

    def __init__(
        self,
        parent: object,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        on_pause: Callable[[], object] | None = None,
        on_resume: Callable[[], object] | None = None,
        on_cancel: Callable[[], object] | None = None,
        on_retry: Callable[[], object] | None = None,
    ) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._theme = theme
        self._closed = False
        self._state = JobState.IDLE
        self._has_retryable = False
        self._callbacks: dict[JobAction, Callable[[], object] | None] = {
            JobAction.PAUSE: on_pause,
            JobAction.RESUME: on_resume,
            JobAction.CANCEL: on_cancel,
            JobAction.RETRY_FAILED: on_retry,
        }

        self.frame = ttk.Frame(parent, style=widgets.style_name(theme, "card"))
        self.buttons: dict[JobAction, ttk.Button] = {}
        for column, action in enumerate(self.LABELS):
            button = ttk.Button(
                self.frame, text=self.LABELS[action],
                command=lambda bound=action: self.invoke(bound),
                style=widgets.action_style(theme, self.STYLE_ACTIONS[action]))
            button.grid(row=0, column=column, padx=(0 if column == 0 else 6, 0))
            self.buttons[action] = button
        self.apply(JobState.IDLE)

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def state(self) -> JobState:
        return self._state

    @property
    def has_retryable(self) -> bool:
        return self._has_retryable

    def availability(self) -> Mapping[JobAction, bool]:
        return {
            action: is_available(action, self._state, has_retryable=self._has_retryable)
            for action in self.LABELS
        }

    def apply(self, state: JobState, *, has_retryable: bool = False) -> Mapping[JobAction, bool]:
        self._guard.require("apply")
        if not isinstance(state, JobState):
            raise UiContractError(f"state must be a JobState, got {type(state).__name__}")
        self._state = state
        self._has_retryable = bool(has_retryable)
        available = self.availability()
        if not self._closed:
            for action, enabled in available.items():
                widgets.enable(self.buttons.get(action), enabled)
        return available

    def invoke(self, action: JobAction) -> bool:
        """Press one button. A press the current state forbids does nothing at all."""
        self._guard.require("invoke")
        if self._closed or not self.availability().get(action, False):
            return False
        callback = self._callbacks.get(action)
        if callback is None:
            return False
        callback()
        return True

    def set_locked(self, locked: bool) -> None:
        # Job controls are the one kind §6.11 keeps usable during a run: locking them
        # would remove Cancel exactly when it matters. Availability alone governs them.
        self._guard.require("set_locked")

    def close(self) -> None:
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        for button in self.buttons.values():
            widgets.enable(button, False)
        self._callbacks = dict.fromkeys(self._callbacks, None)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"JobControlBar(state={self._state.name}, closed={self._closed})"


class JobStatusView:
    """The shared :class:`~act.ui.widgets.ProgressIndicator`, plus stage, item and ETA.

    The indicator is the existing one — §5.2 forbids a second progress implementation,
    so this creates no progressbar of its own and passes it no style, leaving the five
    unconverted panels' rendering untouched. What is shown is exactly what the
    Phase 7 :class:`~act.core.job_reporting.ProgressView` says: an unknown total stays
    indeterminate, a cancelled or failed run keeps the count it really reached, and
    nothing is ever rounded up to a hundred per cent to make an ending look tidy.
    """

    __slots__ = ("_guard", "_theme", "_closed", "_view", "_status_trace",
                 "frame", "indicator", "var_stage", "var_eta", "var_status",
                 "label_stage", "label_eta", "label_status")

    def __init__(
        self,
        parent: object,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        progress_length: int = 240,
    ) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._theme = theme
        self._closed = False
        self._view: ProgressView | None = None
        self._status_trace: str | None = None

        self.frame = ttk.Frame(parent, style=widgets.style_name(theme, "card"))
        self.indicator = widgets.ProgressIndicator(self.frame, length=progress_length)
        self.indicator.frame.grid(row=0, column=0, columnspan=2, sticky="ew")

        self.var_stage = tk.StringVar(master=self.frame, value="")
        self.label_stage = ttk.Label(self.frame, textvariable=self.var_stage,
                                     style=widgets.style_name(theme, "secondary_label"))
        self.label_stage.grid(row=1, column=0, sticky="w")

        # Empty until a run is working: an idle panel is estimating nothing (ACT72-079).
        self.var_eta = tk.StringVar(master=self.frame, value="")
        self.label_eta = ttk.Label(self.frame, textvariable=self.var_eta,
                                   style=widgets.style_name(theme, "secondary_label"))
        self.label_eta.grid(row=1, column=1, sticky="e")

        self.var_status = tk.StringVar(master=self.frame, value="")
        self.label_status = ttk.Label(self.frame, textvariable=self.var_status,
                                      style=widgets.style_name(theme, "status_label"))
        self.label_status.grid(row=2, column=0, columnspan=2, sticky="w")
        self.frame.columnconfigure(0, weight=1)

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def view(self) -> ProgressView | None:
        return self._view

    @property
    def stage_text(self) -> str:
        return _read_str(self.var_stage)

    @property
    def eta_text(self) -> str:
        return _read_str(self.var_eta)

    @property
    def status_text(self) -> str:
        return _read_str(self.var_status)

    def apply(
        self,
        view: ProgressView,
        *,
        stage: str | None = None,
        item_id: str | None = None,
    ) -> ProgressView:
        self._guard.require("apply")
        if not isinstance(view, ProgressView):
            raise UiContractError(f"view must be a ProgressView, got {type(view).__name__}")
        self._view = view
        if self._closed or not widgets.alive(self.indicator.bar):
            return view
        # The indicator is the shared one and knows nothing about teardown, so the
        # destroyed-widget guard belongs here: a worker's last event can easily arrive
        # after the window went away, and drawing it must be a no-op rather than a
        # traceback out of an ``after`` callback.
        try:
            if view.mode is ProgressMode.DETERMINATE and view.total is not None:
                self.indicator.update(view.completed, view.total)
            elif view.mode is ProgressMode.INDETERMINATE:
                self.indicator.set_indeterminate(view.label or "Working…")
            else:
                self.indicator.reset()
        except tk.TclError:
            return view
        self._write(self.var_stage, _stage_text(stage, item_id))
        return view

    def set_eta(self, text: str) -> None:
        self._guard.require("set_eta")
        self._write(self.var_eta, str(text))

    def set_status(self, text: str) -> None:
        self._guard.require("set_status")
        self._write(self.var_status, str(text))

    @property
    def status_shown(self) -> str:
        """What the status line shows now: :attr:`status_text`, or its fitted form."""
        if self._status_trace is None:
            return self.status_text
        try:
            return str(self.label_status.cget("text"))
        except tk.TclError:
            return ""

    def fit_status(self, enabled: bool) -> None:
        """One line, shortened to the width it is given, or the shared label as it was.

        v0.8.x P1B remediation (ACT72-078): a consumer that sets the status
        beside its controls in a narrow column (the Maker's tight density on
        Aqua) had Tk cut it mid-word ("Book 1: trac"). Fitted, it asks for no
        width and ends in an ellipsis; :attr:`var_status` keeps the whole line,
        which is also the last line of the Summary log. Presentation only.
        """
        self._guard.require("fit_status")
        label = self.label_status
        if enabled and self._status_trace is None:
            label.configure(textvariable="", width=1, wraplength=0)
            label.bind("<Configure>", self._fit_status_label, add="+")
            self._status_trace = self.var_status.trace_add(
                "write", lambda *_a: self._fit_status_label())
            self._fit_status_label()
        elif not enabled and self._status_trace is not None:
            try:
                self.var_status.trace_remove("write", self._status_trace)
            except tk.TclError:
                pass
            self._status_trace = None
            label.configure(textvariable=self.var_status, width=0)

    def _fit_status_label(self, _event: object = None) -> None:
        if self._closed or self._status_trace is None or not widgets.alive(self.label_status):
            return
        label = self.label_status
        try:
            measure = widgets.label_font(label).measure
            room = widgets.text_room(label, measure)
            label.configure(text=widgets.fit_end(_read_str(self.var_status), room, measure))
        except tk.TclError:
            pass

    def finish(self) -> None:
        """End-of-run cleanup. Stops an animation; never invents a completion."""
        self._guard.require("finish")
        if self._closed or not widgets.alive(self.indicator.bar):
            return
        try:
            self.indicator.finish()
        except tk.TclError:
            pass

    def set_locked(self, locked: bool) -> None:
        # Progress and status stay readable in every state, exactly as §6.11 requires.
        self._guard.require("set_locked")

    def close(self) -> None:
        """Retire the view. An animating bar's timer is the view's own and ends here.

        ``ttk.Progressbar.start`` schedules a timer that Tk only stops when told
        to; destroying the bar leaves it pending until it next fires. A view
        retired mid-animation -- the adapter of a run replaced by the next one --
        must not leave that behind, so the animation is stopped before the
        widgets go, never after.
        """
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        if not widgets.alive(self.indicator.bar):
            return
        try:
            self.indicator.finish()
        except tk.TclError:
            pass

    def _write(self, variable: tk.StringVar, value: str) -> None:
        try:
            variable.set(value)
        except tk.TclError:
            pass

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"JobStatusView(eta={self.eta_text!r}, closed={self._closed})"


def _read_str(variable: tk.StringVar) -> str:
    try:
        return str(variable.get())
    except tk.TclError:
        return ""


def _stage_text(stage: str | None, item_id: str | None) -> str:
    if stage and item_id:
        return f"{stage} — {item_id}"
    return stage or item_id or ""


class _LogPane:
    """What one log pane holds, and whether its reader follows it (v0.7.2, ACT72-005).

    ``shown`` is exactly what the widget displays, as entries. ``dropped``
    counts entries that have left the *front* of the content -- history
    trimmed to the limit, or cleared -- and ``drawn_dropped`` how many of
    those the widget has already deleted, so a render removes exactly the
    lines that left instead of rewriting the pane. ``follow`` is the last
    known answer to "is the newest line on screen?"; it is consulted only
    where the pane's geometry cannot answer: before the pane has ever been
    laid out, and in the instant of a resize.
    """

    __slots__ = ("shown", "dropped", "drawn_dropped", "follow")

    def __init__(self) -> None:
        self.shown: tuple[str, ...] = ()
        self.dropped = 0
        self.drawn_dropped = 0
        self.follow = True


def _rows(entries: Sequence[str]) -> int:
    """Text rows these entries take once joined: an entry may hold newlines."""
    return "\n".join(entries).count("\n") + 1 if entries else 0


def _shared_prefix(old: tuple[str, ...], new: tuple[str, ...]) -> int:
    """How many leading entries *old* and *new* have in common."""
    count = min(len(old), len(new))
    if old[:count] == new[:count]:
        return count
    for index in range(count):
        if old[index] != new[index]:
            return index
    return count  # pragma: no cover - the slice comparison above already said so


class SummaryDetailsView:
    """The Summary / Details pair, each fed by its own approved projection.

    Summary renders :func:`~act.core.job_reporting.project_summary`'s lines; Details
    renders :func:`~act.core.job_reporting.detail_lines`. Neither is filtered, reordered or
    embellished here — in particular Summary is never given a diagnostic, because the
    projection that builds it never reads the field diagnostics live in.

    **History (v0.6.3 focused MP3 plan, Phase 9).** A panel that keeps one log
    region across many runs hands each run's adapter this same view. Each pane
    then shows two parts: a frozen *history* — earlier runs, the panel's own
    lines from :meth:`append`, and the :meth:`divider` lines between them — and
    the *live* section, which is whatever the current run's projection last
    handed to :meth:`set_summary` / :meth:`set_details`. A projection is
    cumulative, so re-rendering it replaces the live section and never the
    history. :meth:`clear` empties the visible text only: the frozen history is
    dropped and the live lines already shown are remembered as *seen*, so the
    next cumulative render of the same run shows only what came after. Nothing
    here reaches the event stream, the session log or a settled result.

    A view built the Phase 8 way — no history calls — behaves exactly as before:
    ``set_summary`` replaces everything, and the second tab is ``Details``.

    **Following (v0.7.2 Phase 5, ACT72-005).** Each pane follows on its own. A
    reader at the bottom -- the newest line on screen, even partly -- stays at
    the bottom as lines arrive, through a resize and a tab switch. A reader
    who has scrolled up keeps the same line at the top while lines arrive,
    history is trimmed or the live section re-renders, and follows again on
    returning to the bottom. A render changes only the lines that changed, so
    a long run's log costs one append per render rather than a rewrite.
    """

    __slots__ = ("_guard", "_theme", "_closed", "_summary", "_details",
                 "_summary_history", "_details_history", "_summary_seen",
                 "_details_seen", "_limit", "_summary_pane", "_details_pane",
                 "frame", "summary_text", "details_text",
                 "summary_frame", "details_frame", "_height")

    def __init__(
        self,
        parent: object,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        height: int = 10,
        width: int = 60,
        details_label: str = "Details",
        limit: int | None = None,
    ) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._theme = theme
        self._closed = False
        self._summary: tuple[str, ...] = ()
        self._details: tuple[str, ...] = ()
        # The frozen part of each pane, and how many live lines were already
        # shown before the last freeze -- the mechanism that keeps a cleared
        # run from re-populating when its cumulative projection renders again.
        self._summary_history: list[str] = []
        self._details_history: list[str] = []
        self._summary_seen = 0
        self._details_seen = 0
        self._limit = None if limit is None else max(1, int(limit))
        self._summary_pane = _LogPane()
        self._details_pane = _LogPane()

        self._height = max(1, int(height))

        # ``padding=0`` is a widget option, not a style: the style stays exactly
        # what ``style_name`` chose, so the Windows ``ACT.*`` branch and the
        # native empty-style branch are both untouched.
        #
        # Why it is needed at all: ``aqua`` gives every ``TNotebook`` a padding
        # of ``18 8 18 17`` -- the inset a full-window document tab set wants,
        # and 25 vertical pixels that a status pane inside an already-padded
        # panel does not. At the supported 920x600 minimum that inset was larger
        # than the space this pane is allocated, so the text collapsed to a
        # single pixel while every surrounding control stayed reachable: the
        # view existed and showed nothing. Measured chrome, two tabs, one Text:
        # aqua 59 -> 34 px; ``clam`` 30, ``alt`` 27, ``default`` 25 and
        # ``classic`` 29 are unchanged, because none of them pads a notebook.
        # The *tab* padding is deliberately left alone -- overriding that made
        # those same themes 4 px worse.
        self.frame = ttk.Notebook(parent, style=widgets.style_name(theme, "notebook"),
                                  padding=0)
        # v0.8.2 application closeout (A): Summary lines wrap at word boundaries, so a narrow (minimum-size) window
        # still shows every milestone whole; Detailed keeps one line per entry (tracebacks keep their shape).
        self.summary_frame, self.summary_text = self._page(
            theme, height, width, self._summary_pane, wrap="word")
        self.details_frame, self.details_text = self._page(
            theme, height, width, self._details_pane)
        self.frame.add(self.summary_frame, text="Summary")
        self.frame.add(self.details_frame, text=str(details_label) or "Details")

    def minimum_height(self) -> int:
        """Pixels this notebook needs to keep **one** readable line of text.

        The natural request covers ``height`` lines; give up all but one and the
        remainder is the theme's own chrome — tab strip, border and padding —
        plus a single line and the text widget's own insets. Measured from the
        live widgets rather than assumed, so it is correct under any theme,
        font or scaling rather than being a pixel count that happens to suit one
        machine.
        """
        self._guard.require("minimum_height")
        try:
            line = tkfont.Font(font=self.summary_text.cget("font")).metrics("linespace")
            natural = self.frame.winfo_reqheight()
        except Exception:                      # pragma: no cover - no display
            return 0
        return max(0, natural - (self._height - 1) * int(line))

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def summary(self) -> tuple[str, ...]:
        """What the Summary pane shows: frozen history, then the unseen live lines."""
        return self._visible(self._summary_history, self._summary, self._summary_seen)

    @property
    def details(self) -> tuple[str, ...]:
        return self._visible(self._details_history, self._details, self._details_seen)

    def set_summary(self, lines: Iterable[str]) -> tuple[str, ...]:
        """Replace the live Summary section with this cumulative projection."""
        self._guard.require("set_summary")
        self._summary = tuple(str(line) for line in lines)
        if len(self._summary) < self._summary_seen:
            # A shorter projection is a new source, not a shrunken one: a
            # cumulative stream never loses lines. Nothing of it was seen.
            self._summary_seen = 0
        shown = self.summary
        self._write(self.summary_text, self._summary_pane, shown)
        return shown

    def set_details(self, lines: Iterable[str]) -> tuple[str, ...]:
        """Replace the live Details section with this cumulative projection."""
        self._guard.require("set_details")
        self._details = tuple(str(line) for line in lines)
        if len(self._details) < self._details_seen:
            self._details_seen = 0
        shown = self.details
        self._write(self.details_text, self._details_pane, shown)
        return shown

    # -- history ------------------------------------------------------------ #

    def append(self, line: str, detail: str | None = None) -> None:
        """Add one line of the owner's own to both panes, after what is showing.

        The live section shown so far is frozen into history first, so the line
        lands *after* it; the live projection re-rendering later shows only
        what it gains from here on.
        """
        self._guard.require("append")
        self._freeze()
        self._summary_history.append(str(line))
        self._details_history.append(str(line if detail is None else detail))
        self._trim()
        self._redraw()

    def divider(self, text: str) -> None:
        """Freeze the current run's lines and rule a line under them."""
        self._guard.require("divider")
        self.append(text, text)

    def append_detail(self, lines: str | Iterable[str]) -> None:
        """Add one or more of the owner's own lines to Details only.

        Same freeze-then-extend contract as :meth:`append`, but Summary's
        history and live projection are left untouched -- for raw engine
        chatter that belongs in Details but would just be noise in Summary.
        """
        self._guard.require("append_detail")
        if isinstance(lines, str):
            lines = (lines,)
        self._freeze()
        self._details_history.extend(str(line) for line in lines)
        self._trim()
        self._redraw()

    def clear(self) -> None:
        """Clear the visible text of both panes, and only that.

        The frozen history is dropped and every live line already shown is
        remembered as seen, so a re-render of the same run puts nothing back.
        No event, no result and no session log entry is touched: this is the
        one place the view forgets, and it forgets pixels.
        """
        self._guard.require("clear")
        self._freeze()
        # After the freeze each pane shows exactly its history: all of it leaves.
        self._summary_pane.dropped += len(self._summary_history)
        self._details_pane.dropped += len(self._details_history)
        self._summary_history = []
        self._details_history = []
        self._redraw()

    def _freeze(self) -> None:
        self._summary_history.extend(self._summary[self._summary_seen:])
        self._summary_seen = len(self._summary)
        self._details_history.extend(self._details[self._details_seen:])
        self._details_seen = len(self._details)

    def _trim(self) -> None:
        if self._limit is None:
            return
        for history, pane in ((self._summary_history, self._summary_pane),
                              (self._details_history, self._details_pane)):
            excess = len(history) - self._limit
            if excess > 0:
                del history[:excess]
                pane.dropped += excess

    def _redraw(self) -> None:
        self._write(self.summary_text, self._summary_pane, self.summary)
        self._write(self.details_text, self._details_pane, self.details)

    @staticmethod
    def _visible(history: list[str], live: tuple[str, ...], seen: int) -> tuple[str, ...]:
        return tuple(history) + live[seen:]

    def show_summary(self) -> None:
        self._guard.require("show_summary")
        self._select(0)

    def show_details(self) -> None:
        self._guard.require("show_details")
        self._select(1)

    def selected_tab(self) -> int:
        """Which page is showing. Reads the widget, so: main thread."""
        self._guard.require("selected_tab")
        if not widgets.alive(self.frame):
            return -1
        try:
            return self.frame.index(self.frame.select())
        except tk.TclError:
            return -1

    def rendered(self, widget: tk.Text) -> str:
        """What one pane is actually displaying. Reads the widget, so: main thread."""
        self._guard.require("rendered")
        if not widgets.alive(widget):
            return ""
        try:
            return widget.get("1.0", "end-1c")
        except tk.TclError:
            return ""

    def set_locked(self, locked: bool) -> None:
        # §6.11 keeps the log views usable in every state; they are read-only already.
        self._guard.require("set_locked")

    def apply_appearance(self, theme: Mapping[str, object] | None) -> None:
        """Re-color both raw ``Text`` widgets in place after an appearance change.

        The notebook tabs are ``ttk`` and already repaint from a style-name mutation;
        ``Text`` is classic Tk and needs this one explicit call.
        """
        self._guard.require("apply_appearance")
        self._theme = theme
        if self._closed:
            return
        for widget, pane in ((self.summary_text, self._summary_pane),
                             (self.details_text, self._details_pane)):
            if not widgets.alive(widget):
                continue
            try:
                # A restyle can change the line height without resizing the
                # widget, so a following reader is put back at the bottom.
                follow = self._newest_line_shown(widget, pane)
                appearance.style_tk_widget(widget, theme, "log")
                if follow:
                    widget.yview_moveto(1.0)
                pane.follow = follow
            except tk.TclError:
                continue

    def close(self) -> None:
        self._guard.require("close")
        self._closed = True

    # -- internals --------------------------------------------------------- #

    def _page(
        self, theme: Mapping[str, object] | None, height: int, width: int,
        pane: _LogPane, *, wrap: str = "none",
    ) -> tuple[ttk.Frame, tk.Text]:
        page = ttk.Frame(self.frame, style=widgets.style_name(theme, "surface"))
        text = tk.Text(page, height=max(1, int(height)), width=max(1, int(width)),
                       wrap=wrap, state="disabled")
        appearance.style_tk_widget(text, theme, "log")
        # Read-only is not unselectable: a person sends the log by selecting it.
        # Tk binds Select-All to Control-a on Windows only, so it is bound here
        # for every platform; Copy is the class binding and works when disabled.
        for sequence in widgets.select_all_sequences(text):
            text.bind(sequence, self._select_all)
        text.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(page, orient="vertical", command=text.yview,
                            style=widgets.style_name(theme, "vscrollbar"))
        bar.grid(row=0, column=1, sticky="ns")

        def scrolled(first: str, last: str) -> None:
            # Every view change ends here -- wheel, scrollbar, keys, a drag,
            # a resize and this view's own renders -- so the remembered answer
            # stays current between renders.
            try:
                bar.set(first, last)
                if text.winfo_height() > 1:
                    pane.follow = text.dlineinfo("end-1c") is not None
            except tk.TclError:
                pass

        def resized(_event: object = None) -> None:
            # Tk keeps the top line through a resize, so a shrinking pane
            # would push the newest line off screen: a follower is re-pinned
            # before the pane is redrawn at its new size.
            if self._closed or not pane.follow:
                return
            try:
                text.yview_moveto(1.0)
            except tk.TclError:
                pass

        text.configure(yscrollcommand=scrolled)
        text.bind("<Configure>", resized, add="+")
        page.rowconfigure(0, weight=1)
        page.columnconfigure(0, weight=1)
        return page, text

    @staticmethod
    def _newest_line_shown(widget: tk.Text, pane: _LogPane) -> bool:
        """Whether this pane's reader is at the bottom, from what is on screen.

        At the bottom means the newest line is on screen, even partly: a
        tolerance of under one line. Scrolling up by a line (the wheel moves
        several) hides it and holds the view; a scrollbar thumb dragged to
        within a line of the end still follows. A pane that has never been
        laid out -- one pixel high, as an unopened tab is -- has no geometry
        to ask, and nobody can have scrolled it, so its last answer stands.
        """
        if widget.winfo_height() <= 1:
            return pane.follow
        return widget.dlineinfo("end-1c") is not None

    def _write(self, widget: tk.Text, pane: _LogPane, lines: Sequence[str]) -> None:
        """Bring one pane to *lines* by the smallest edit, then follow or hold.

        A cumulative projection only grows, so the usual render appends the
        new lines and nothing else; a trimmed or cleared history deletes
        exactly the lines that left the front; anything else replaces the
        tail from the first line that differs. Tk keeps the top line through
        an append below the view and a deletion above it (measured on 8.6),
        so a reader who has scrolled up keeps their place, pixel for pixel.
        Only when the tail replaced reaches the reader's top line is the view
        put back on the same line number. A reader at the bottom before the
        edit is put back at the bottom after it.
        """
        if self._closed or not widgets.alive(widget):
            return
        lines = tuple(lines)
        try:
            follow = self._newest_line_shown(widget, pane)
            top = 0 if follow else int(widget.index("@0,0").split(".")[0])
            widget.configure(state="normal")
            try:
                front = self._edit(widget, pane, lines)
            finally:
                widget.configure(state="disabled")
            if follow:
                widget.yview_moveto(1.0)
            else:
                wanted = max(1, top - front)
                if int(widget.index("@0,0").split(".")[0]) != wanted:
                    widget.yview(f"{wanted}.0")
            pane.follow = follow
        except tk.TclError:
            return

    @staticmethod
    def _edit(widget: tk.Text, pane: _LogPane, lines: tuple[str, ...]) -> int:
        """Change only what differs; return how many rows left the front."""
        old = pane.shown
        drop = min(pane.dropped - pane.drawn_dropped, len(old))
        pane.drawn_dropped = pane.dropped
        front = 0
        if drop:
            front = _rows(old[:drop])
            if drop == len(old):
                widget.delete("1.0", "end")
            else:
                widget.delete("1.0", f"{front + 1}.0")
            old = old[drop:]
        keep = _shared_prefix(old, lines)
        if keep < len(old):
            # From the end of the last kept row, its newline included.
            widget.delete(f"{_rows(old[:keep])}.end" if keep else "1.0", "end")
        if len(lines) > keep:
            added = "\n".join(lines[keep:])
            widget.insert("end", "\n" + added if keep else added)
        pane.shown = lines
        return front

    def _select(self, index: int) -> None:
        if self._closed or not widgets.alive(self.frame):
            return
        try:
            self.frame.select(index)
        except tk.TclError:
            pass

    @staticmethod
    def _select_all(event) -> str:
        try:
            event.widget.tag_add("sel", "1.0", "end-1c")
            event.widget.mark_set("insert", "1.0")
        except tk.TclError:
            pass
        return "break"

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"SummaryDetailsView(summary={len(self._summary)}, "
                f"details={len(self._details)}, closed={self._closed})")


# --------------------------------------------------------------------------- #
# The job adapter
# --------------------------------------------------------------------------- #


class JobAdapter:
    """One compositional adapter for the whole job side of §6.15.

    Its only source of truth is the :class:`~act.core.job_reporting.JobEventStream`. Every
    state-bearing event in that stream was minted by Phase 7's reporter *from a
    controller snapshot*, so rendering the stream is rendering the controller — and the
    two claims §5.4 forbids are unconstructible rather than merely avoided: a `PAUSED`
    the worker never acknowledged and a `CANCELLED` that came before cleanup cannot
    exist as events, so they cannot be drawn.

    Draining happens on the caller's :class:`MainThreadPump`. A stale-run event, an
    unknown occurrence, a second ending and anything after an ending are rejected by
    the stream itself, and a rejected event is inert here too: it is not rendered, not
    counted, and not logged. Accepted technical events are already forwarded by the
    stream's :class:`~act.core.job_reporting.LoggerBridge`, so this never logs them again.
    """

    __slots__ = (
        "_guard", "_pump", "_stream", "_estimator", "_pull", "_limit", "_closed",
        "_result", "_summary_view", "_verdicts", "_on_event", "_on_terminal",
        "_owns_views", "_context",
        "frame", "controls", "status", "views", "locks",
    )

    def __init__(
        self,
        parent: object,
        *,
        run_id: str,
        pump: MainThreadPump,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        pull: Callable[[], object] | None = None,
        stream: JobEventStream | None = None,
        estimator: EtaEstimator | None = None,
        bridge: LoggerBridge | None = None,
        item_ids: Iterable[str] | None = None,
        limit: int = DEFAULT_PUMP_LIMIT,
        on_pause: Callable[[], object] | None = None,
        on_resume: Callable[[], object] | None = None,
        on_cancel: Callable[[], object] | None = None,
        on_retry: Callable[[], object] | None = None,
        on_event: Callable[[JobEvent], object] | None = None,
        on_terminal: Callable[[JobEvent], object] | None = None,
        details_height: int = 10,
        views: SummaryDetailsView | None = None,
        context: Callable[[str | None, str | None], str] | None = None,
    ) -> None:
        """Build the job side for one run.

        ``views`` (v0.6.3 focused MP3 plan, Phase 9) hands the adapter a
        :class:`SummaryDetailsView` the *caller* owns — one log region that
        outlives the run, so history survives from one adapter to the next.
        It is rendered into, never placed and never closed here. ``context``
        turns the projected stage and current occurrence into the one line the
        status view shows beneath the bar (``"Book 2 of 10 — Track 14 of 32"``
        rather than a raw occurrence id); without it the line is the shared
        default, unchanged.
        """
        if not isinstance(pump, MainThreadPump):
            raise UiContractError(f"pump must be a MainThreadPump, got {type(pump).__name__}")
        if views is not None and not isinstance(views, SummaryDetailsView):
            raise UiContractError(
                f"views must be a SummaryDetailsView, got {type(views).__name__}")
        if context is not None and not callable(context):
            raise UiContractError("context must be callable")
        self._guard = MainThreadGuard(thread_id)
        self._pump = pump
        self._stream = (
            JobEventStream(run_id, item_ids=item_ids, bridge=bridge)
            if stream is None else stream)
        if self._stream.run_id != run_id:
            raise UiContractError(
                f"the supplied stream belongs to run {self._stream.run_id!r}, "
                f"not {run_id!r}")
        self._estimator = estimator
        self._pull = pull
        self._limit = int(limit)
        self._closed = False
        self._result: RunResult | None = None
        self._summary_view: SummaryView | None = None
        self._verdicts: tuple[object, ...] = ()
        self._on_event = on_event
        self._on_terminal = on_terminal
        self._owns_views = views is None
        self._context = context

        self.frame = ttk.Frame(parent, style=widgets.style_name(theme, "surface"))
        try:
            self.controls = JobControlBar(
                self.frame, theme=theme, thread_id=thread_id, on_pause=on_pause,
                on_resume=on_resume, on_cancel=on_cancel, on_retry=on_retry)
            self.status = JobStatusView(self.frame, theme=theme, thread_id=thread_id)
            self.views = (SummaryDetailsView(
                self.frame, theme=theme, thread_id=thread_id, height=details_height)
                if views is None else views)
            self.locks = LockGroup(thread_id=thread_id)

            self.controls.frame.grid(row=0, column=0, sticky="w")
            self.status.frame.grid(row=1, column=0, sticky="ew", pady=(8, 0))
            if self._owns_views:
                self.views.frame.grid(row=2, column=0, sticky="nsew", pady=(8, 0))
                self.frame.rowconfigure(2, weight=1)
            self.frame.columnconfigure(0, weight=1)

            self.locks.register(ControlKind.JOB_CONTROL, self.controls)
            self.locks.register(ControlKind.PROGRESS_STATUS, self.status)
            self.locks.register(ControlKind.LOG_VIEW, self.views)

            pump.add_drain(self.drain)
            self.render()
        except BaseException:
            # v0.8.2 R1: the caller gets no object to close when construction raises, so a failed constructor takes
            # down what it put up -- its pump drain and its frame (with every child in it) -- before the error leaves.
            # A caller-owned ``views`` is the caller's and is left exactly as it was handed in.
            self._discard_unbuilt(pump)
            raise

    def _discard_unbuilt(self, pump: MainThreadPump) -> None:
        """Undo a construction that raised: no drain on the pump, no frame in the parent. Never raises."""
        self._closed = True
        self._pull = None
        self._on_event = None
        self._on_terminal = None
        steps = [lambda: pump.remove_drain(self.drain)]
        for name in ("controls", "status") + (("views",) if self._owns_views else ()):
            part = getattr(self, name, None)
            if part is not None:
                steps.append(part.close)
        steps.append(self.frame.destroy)
        for step in steps:
            try:
                step()
            except Exception:  # noqa: BLE001 - the construction error is the one the caller must see
                pass

    def minimum_height(self) -> int:
        """Pixels this whole job area needs to stay functional.

        The control bar and the status view are fixed-height rows; only the
        Summary/Details notebook is elastic, and :meth:`SummaryDetailsView.
        minimum_height` says how far it may give way. A consumer whose window is
        over-subscribed can hand this to ``rowconfigure(..., minsize=...)`` so
        ``grid`` shrinks its genuinely scrollable regions instead of shrinking
        this one past the point where it shows anything.

        Measured from the live widgets, so it needs no per-platform pixel
        constant. Returns 0 if geometry cannot be read, which leaves the caller
        exactly as it was rather than imposing a wrong floor.
        """
        self._guard.require("minimum_height")
        try:
            controls = self.controls.frame.winfo_reqheight()
            status = self.status.frame.winfo_reqheight()
        except Exception:                      # pragma: no cover - no display
            return 0
        views = self.views.minimum_height()
        if not views:
            return 0
        # The two 8 px gaps are the ones this method's own grid calls set above.
        return controls + 8 + status + 8 + views

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def run_id(self) -> str:
        return self._stream.run_id

    @property
    def stream(self) -> JobEventStream:
        return self._stream

    @property
    def estimator(self) -> EtaEstimator | None:
        return self._estimator

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def state(self) -> JobState:
        view = self._summary_view
        return JobState.IDLE if view is None or view.state is None else view.state

    @property
    def summary_view(self) -> SummaryView | None:
        return self._summary_view

    @property
    def result(self) -> RunResult | None:
        return self._result

    @property
    def last_verdicts(self) -> tuple[object, ...]:
        """What the stream made of the events drained on the most recent tick."""
        return self._verdicts

    # -- draining ---------------------------------------------------------- #

    def drain(self) -> int:
        """One bounded drain of the worker queue, then one render. Main thread only."""
        self._guard.require("drain")
        if self._closed or self._pull is None:
            self._verdicts = ()
            return 0
        before = len(self._stream.events)
        self._verdicts = self._stream.pump(self._pull, limit=self._limit)
        accepted = self._stream.events[before:]
        for entry in accepted:
            if self._estimator is not None:
                self._estimator.observe(entry)
            if self._on_event is not None:
                self._on_event(entry)
        if accepted:
            self.render()
            terminal = self._stream.terminal
            if terminal is not None and terminal in accepted and self._on_terminal:
                self._on_terminal(terminal)
        return len(accepted)

    def render(self) -> SummaryView:
        """Redraw everything from the accepted events. Deterministic and idempotent."""
        self._guard.require("render")
        events = self._stream.events
        view = project_summary(events)
        view = replace(view, eta=self._eta_text(view.state, view.progress))
        self._summary_view = view
        if self._closed:
            return view
        state = view.state or JobState.IDLE
        if self._context is None:
            # v0.8.2 application closeout (B): the line under the bar is the tool's own words for the current item
            # ("Converting chapter.txt"), never an internal occurrence id, and an ended run claims no current item.
            self.status.apply(view.progress, stage=_item_caption(view, state))
        else:
            self.status.apply(view.progress,
                              stage=self._context(view.stage, view.current_item_id))
        self.status.set_eta(view.eta)
        self.status.set_status(view.final or _summary_status(view))
        self.views.set_summary(view.lines)
        self.views.set_details(detail_lines(events))
        self.controls.apply(state, has_retryable=self.has_retryable)
        self.locks.apply(state)
        if state in _ENDED_STATES:
            self.status.finish()
        return view

    @property
    def has_retryable(self) -> bool:
        """Only a settled run can offer Retry Failed, and only if it holds one."""
        result = self._result
        return bool(result is not None and result.has_retryable)

    def set_result(self, result: RunResult | None) -> SummaryView:
        """Hand the adapter the settled run so Retry Failed can become available.

        A :class:`~act.core.jobs.RunResult`, or a settled result composed
        of them that answers ``has_retryable`` the same way — Plan 6's
        ``WorkspaceRunResult`` is one. Nothing else is accepted: the adapter
        asks that one question of the result and decides nothing itself.
        """
        self._guard.require("set_result")
        if result is not None and not isinstance(result, RunResult):
            answer = getattr(result, "has_retryable", None)
            if not isinstance(answer, bool):
                raise UiContractError(
                    f"result must be a RunResult, got {type(result).__name__}")
        self._result = result
        return self.render()

    def register_inputs(self, *targets: object) -> None:
        """Register imported-input widgets so a run locks them through the matrix."""
        self._guard.require("register_inputs")
        self.locks.register(ControlKind.IMPORTED_INPUT, *targets)

    def register_options(self, *targets: object) -> None:
        """Register processing-option widgets so a run locks them through the matrix."""
        self._guard.require("register_options")
        self.locks.register(ControlKind.PROCESSING_OPTION, *targets)

    def close(self) -> None:
        """Detach from the pump and make every later event inert. Idempotent."""
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        self._pump.remove_drain(self.drain)
        self._pull = None
        self.controls.close()
        self.status.close()
        if self._owns_views:
            self.views.close()
        self.locks.close()
        self._on_event = None
        self._on_terminal = None

    # -- internals --------------------------------------------------------- #

    def _eta_text(self, state: JobState | None, progress: ProgressView) -> str:
        """The estimate, only while the run is working; otherwise nothing (ACT72-079).

        Before a run has reported anything there is nothing to estimate from; a
        paused, cancelling or ended run is not working, so there is nothing left
        to estimate. The lifecycle is the stream's: this only chooses the text.
        """
        working = (progress.mode is not ProgressMode.IDLE if state is None
                   else eta_is_estimated(state))
        if not working:
            return ""
        if self._estimator is None:
            return CALCULATING
        remaining: int | None = None
        if progress.mode is ProgressMode.DETERMINATE and progress.total is not None:
            remaining = max(0, progress.total - progress.completed)
        return self._estimator.display(remaining, run_id=self.run_id)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"JobAdapter(run_id={self.run_id!r}, state={self.state.name}, "
                f"closed={self._closed})")


#: The states in which a run is doing work whose remaining time can be estimated
#: (ACT72-079). Pause *requested* is still work: §6.10 lets the stage run on to its
#: checkpoint. Idle, paused, cancelling and every ending estimate nothing.
_ESTIMATED_STATES = frozenset({JobState.RUNNING, JobState.PAUSE_REQUESTED})


def eta_is_estimated(state: JobState) -> bool:
    """Whether a run in *state* shows an estimate (or ``Calculating…`` while one forms)."""
    return state in _ESTIMATED_STATES


#: States in which an animating indeterminate bar should stop. A determinate bar keeps
#: whatever count it genuinely reached — see ``ProgressIndicator.finish``.
_ENDED_STATES = frozenset({
    JobState.SUCCEEDED, JobState.COMPLETED_WITH_FAILURES, JobState.FAILED,
    JobState.CANCELLED,
})


def _item_caption(view: SummaryView, state: JobState) -> str:
    if state in _ENDED_STATES:
        return ""
    return view.current_item_label or view.stage or ""


def _summary_status(view: SummaryView) -> str:
    """A one-line status while a run is still going: the last Summary line."""
    return view.lines[-1] if view.lines else ""
