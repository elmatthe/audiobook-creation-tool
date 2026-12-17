"""Who may touch Tk, and the one ``after`` chain worker results arrive on (v0.9.0 P05-F; out of ``job_ui``).

Every adapter of the import side (:mod:`act.ui.import_ui`), the job side (:mod:`act.ui.job_ui`), the Book workspace
(:mod:`act.ui.book_workspace_ui`) and the artwork picker stands on this module; it knows none of them.

The main-thread rule, made testable
-----------------------------------
Widgets, Tk variables, dialogs, styles, ``ProgressIndicator`` and ``after`` scheduling
are touched on the thread that constructed the adapter, and on no other. That is not
left to convention: every method that could reach Tk begins with
:meth:`MainThreadGuard.require`, so a call from a worker raises :class:`MainThreadError`
*before* a widget is read or written, and a test can prove it by calling from a thread
and finding the widget unchanged. Workers communicate one way only — by putting
immutable values on a queue that the main thread drains.

One scheduled callback
----------------------
:class:`MainThreadPump` owns the single ``after`` chain. Import polling and job event
draining both ride on it, so "how often does this adapter wake up" has exactly one
answer and "is anything still scheduled after close" has exactly one place to look.
:class:`~act.core.importing.import_coordination.ImportPoller` is composed rather than replaced: it
is handed the pump's ``schedule``/``cancel`` seam, which is the same shape as
``root.after``/``root.after_cancel``, so its approved Phase 4 lifecycle keeps running
while the pump keeps the promise that at most one Tk callback is ever outstanding.
"""

from __future__ import annotations

import queue
import threading
import tkinter as tk
from collections.abc import Callable

from act.core.importing.import_coordination import DEFAULT_POLL_INTERVAL_MS
from act.ui import widgets

__all__ = [
    "UiContractError",
    "MainThreadError",
    "MainThreadGuard",
    "DEFAULT_PUMP_INTERVAL_MS",
    "queue_pull",
    "MainThreadPump",
]

#: How often the single ``after`` chain wakes up. The same default the approved Phase 4
#: poller already uses, so composing the two changes nobody's cadence.
DEFAULT_PUMP_INTERVAL_MS = DEFAULT_POLL_INTERVAL_MS


class UiContractError(RuntimeError):
    """Raised when an adapter is used in a way its contract forbids."""


class MainThreadError(UiContractError):
    """Raised when Tk would have been touched from somewhere other than its thread."""


# --------------------------------------------------------------------------- #
# Thread ownership
# --------------------------------------------------------------------------- #


class MainThreadGuard:
    """Remembers which thread owns Tk, and refuses every other one.

    Constructed by each adapter on the thread that built its widgets, which in a Tk
    application is the main thread. ``thread_id`` exists so a test can construct an
    adapter on one thread and still assert what a *different* identity would be told;
    production code never passes it.

    :meth:`require` raises rather than returning a flag on purpose. A guard that can
    be ignored is a comment, and the whole point of §5.1 is that the boundary holds
    even when somebody forgets it exists.
    """

    __slots__ = ("_thread_id",)

    def __init__(self, thread_id: int | None = None) -> None:
        self._thread_id = threading.get_ident() if thread_id is None else int(thread_id)

    @property
    def thread_id(self) -> int:
        return self._thread_id

    @property
    def is_current(self) -> bool:
        return threading.get_ident() == self._thread_id

    def require(self, action: str) -> None:
        if not self.is_current:
            raise MainThreadError(
                f"{action}() touches Tk and must run on the thread that owns it "
                f"(owner={self._thread_id}, caller={threading.get_ident()}); a worker "
                "puts immutable values on a queue and the main thread drains them")

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"MainThreadGuard(thread_id={self._thread_id})"


def queue_pull(source: "queue.Queue | queue.SimpleQueue") -> Callable[[], object]:
    """Wrap a queue as the ``pull`` seam :meth:`JobEventStream.pump` expects.

    Returns the next item, or ``None`` when the queue is empty. Never blocks and never
    asks how many items are waiting — ``qsize`` is unreliable under concurrency and
    the whole draining contract is written to avoid needing it.
    """
    get_nowait = source.get_nowait

    def pull() -> object:
        try:
            return get_nowait()
        except queue.Empty:
            return None

    return pull


# --------------------------------------------------------------------------- #
# The one main-thread pump
# --------------------------------------------------------------------------- #


class _Handle:
    """A cancellable token for one scheduled callback. Deliberately opaque."""

    __slots__ = ("callback", "cancelled")

    def __init__(self, callback: Callable[[], object]) -> None:
        self.callback = callback
        self.cancelled = False

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"_Handle(cancelled={self.cancelled})"


class MainThreadPump:
    """The single ``after`` chain every adapter drains on.

    Two kinds of work ride it:

    * **drains** — registered once with :meth:`add_drain` and run on every tick, in
      registration order. The job adapter's queue drain is one of these.
    * **scheduled callbacks** — one-shot, registered through :meth:`schedule`, which
      has the exact shape of ``root.after``. :class:`ImportPoller` re-registers itself
      through this seam on every tick, so the approved Phase 4 lifecycle runs unchanged
      while still costing no second ``after`` handle.

    Guarantees, all of them checked by ``tests/ui/test_job_ui.py``:

    * at most one Tk callback is outstanding at any moment;
    * insertion order is preserved and draining is deterministic;
    * an empty tick is legal and does nothing;
    * :meth:`stop` and :meth:`close` are idempotent, cancel the outstanding callback,
      and leave nothing scheduled;
    * a tick that arrives after :meth:`close` returns immediately;
    * a destroyed widget stops the chain instead of raising through it.
    """

    __slots__ = (
        "_widget", "_guard", "_interval_ms", "_drains", "_due", "_handle",
        "_running", "_closed", "_ticks",
    )

    def __init__(
        self,
        widget: object,
        *,
        interval_ms: int = DEFAULT_PUMP_INTERVAL_MS,
        thread_id: int | None = None,
    ) -> None:
        if not callable(getattr(widget, "after", None)):
            raise UiContractError("a pump needs a Tk widget or root with .after()")
        interval = int(interval_ms)
        if interval < 1:
            raise UiContractError(f"interval_ms must be at least 1, got {interval_ms!r}")
        self._widget = widget
        self._guard = MainThreadGuard(thread_id)
        self._interval_ms = interval
        self._drains: list[Callable[[], object]] = []
        self._due: list[_Handle] = []
        self._handle: object | None = None
        self._running = False
        self._closed = False
        self._ticks = 0

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def interval_ms(self) -> int:
        return self._interval_ms

    @property
    def running(self) -> bool:
        return self._running

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def pending(self) -> object | None:
        """The outstanding ``after`` id, or ``None``. There is never more than one."""
        return self._handle

    @property
    def scheduled_count(self) -> int:
        """How many one-shot callbacks are waiting for the next tick."""
        return sum(1 for handle in self._due if not handle.cancelled)

    @property
    def drain_count(self) -> int:
        return len(self._drains)

    @property
    def ticks(self) -> int:
        return self._ticks

    # -- registration ------------------------------------------------------ #

    def add_drain(self, drain: Callable[[], object]) -> None:
        """Run *drain* on every tick, after any earlier-registered drain."""
        self._guard.require("add_drain")
        if not callable(drain):
            raise UiContractError("a drain must be callable")
        if self._closed:
            return
        if drain not in self._drains:
            self._drains.append(drain)

    def remove_drain(self, drain: Callable[[], object]) -> None:
        self._guard.require("remove_drain")
        if drain in self._drains:
            self._drains.remove(drain)

    def schedule(self, delay_ms: int, callback: Callable[[], object]) -> object:
        """The ``root.after`` seam. Runs *callback* on the next tick of this chain.

        The pump's own cadence is the delay: a caller asking for "about 120 ms" is
        answered by the chain that already wakes up on that interval, which is what
        keeps the single-outstanding-callback promise true. The returned handle is
        accepted by :meth:`cancel`.
        """
        self._guard.require("schedule")
        if not callable(callback):
            raise UiContractError("a scheduled callback must be callable")
        handle = _Handle(callback)
        if self._closed:
            handle.cancelled = True
            return handle
        self._due.append(handle)
        if self._running:
            self._reschedule()
        return handle

    def cancel(self, handle: object) -> None:
        """The ``root.after_cancel`` seam. Idempotent, and safe for a stale handle."""
        if isinstance(handle, _Handle):
            handle.cancelled = True

    # -- running ----------------------------------------------------------- #

    def start(self) -> bool:
        """Begin ticking. ``False`` when already running or already closed."""
        self._guard.require("start")
        if self._closed or self._running:
            return False
        self._running = True
        self._reschedule()
        return True

    def tick(self) -> int:
        """Run every drain, then every one-shot callback. Returns how many ran.

        Exposed publicly because a deterministic test needs to advance the adapter
        without a real event loop, and because a manual harness occasionally wants to
        flush before it asks a question.
        """
        self._guard.require("tick")
        if self._closed:
            return 0
        self._ticks += 1
        ran = 0
        for drain in tuple(self._drains):
            if self._closed:
                break
            drain()
            ran += 1
        due, self._due = self._due, []
        for handle in due:
            if self._closed:
                break
            if handle.cancelled:
                continue
            handle.callback()
            ran += 1
        if self._running and not self._closed:
            self._reschedule()
        return ran

    def stop(self) -> None:
        """Stop ticking and cancel the outstanding callback. Idempotent."""
        self._guard.require("stop")
        self._running = False
        self._cancel_pending()

    def close(self) -> None:
        """Stop, forget every drain and callback, and refuse all further work.

        Idempotent. Afterwards :attr:`pending` is ``None``, no drain remains
        registered, and a late Tk callback that was already in flight returns without
        touching anything.
        """
        self._guard.require("close")
        if self._closed:
            return
        self._running = False
        self._cancel_pending()
        self._closed = True
        self._drains.clear()
        for handle in self._due:
            handle.cancelled = True
        self._due.clear()

    # -- internals --------------------------------------------------------- #

    def _reschedule(self) -> None:
        if self._handle is not None or self._closed or not self._running:
            return
        if not widgets.alive(self._widget):
            self._running = False
            return
        try:
            self._handle = self._widget.after(  # type: ignore[attr-defined]
                self._interval_ms, self._on_after)
        except tk.TclError:
            # The root went away between the liveness check and the call. Stopping is
            # the honest response; resurrecting the chain is not.
            self._running = False
            self._handle = None

    def _on_after(self) -> None:
        self._handle = None
        if self._closed or not self._running:
            return
        self.tick()

    def _cancel_pending(self) -> None:
        handle, self._handle = self._handle, None
        if handle is None:
            return
        if widgets.alive(self._widget):
            cancel = getattr(self._widget, "after_cancel", None)
            if cancel is None:
                return
            try:
                cancel(handle)
            except tk.TclError:
                pass
            return
        # The widget is gone; the timer is not. An ``after`` id belongs to the
        # interpreter, and destroying the widget only deleted the command it
        # would call -- so left alone it fires into a deleted command and Tk
        # reports a background error. Cancel it where it lives.
        interpreter = getattr(self._widget, "tk", None)
        call = getattr(interpreter, "call", None)
        if call is None:
            return
        try:
            call("after", "cancel", handle)
        except tk.TclError:
            pass

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"MainThreadPump(running={self._running}, closed={self._closed}, "
                f"pending={self._handle is not None}, drains={len(self._drains)})")
