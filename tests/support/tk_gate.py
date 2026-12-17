"""Whether a missing Tk is an absence to tolerate or a defect to report.

Every live-Tk module in this suite used to open its own root like this::

    try:
        root = tk.Tk()
    except tk.TclError as exc:
        pytest.skip(f"Tk cannot open a display here: {exc}")

That is right on a headless POSIX box, where no display server is a fact about
the environment rather than a fault. It is wrong on Windows, where the desktop
*is* the platform: there ``tk.Tk()`` failing means Tk is broken, and turning
that into a skip let a whole module of GUI coverage vanish from a run that still
reported success. Phase 14 measured exactly that — one full-suite invocation
silently dropped forty-nine Chatterbox integration tests and still exited zero.

So the classification is made once, here, from the platform rather than from the
text of the error, and the two answers are kept apart:

* where a windowing system is part of the platform, a failed root **fails** the
  run and carries the original exception with it;
* where a display is genuinely optional, it still **skips**, exactly as before.

Only ``TclError`` is classified. Anything else a fixture manages to raise is a
defect in the test code and is left to propagate as itself, because labelling a
programming error "headless" is how the coverage went missing in the first
place.
"""

from __future__ import annotations

import atexit
import collections
import gc
import sys
import threading
import tkinter
import weakref
from tkinter import font as tkfont
from tkinter import ttk

import pytest


def display_is_required() -> bool:
    """True where the platform always provides a windowing system.

    Windows has no headless desktop session in the X11 sense: an interactive
    login always owns a window station, so tkinter importing but refusing to
    open a root is a broken Tcl/Tk installation, not an absent display. macOS
    and Linux keep the tolerant answer — a display server really can be absent
    there, and no repository authority requires one.
    """
    return sys.platform == "win32"


def open_tk_root(tk):
    """A live Tk root, or a loud verdict on why there isn't one.

    *tk* is the caller's already-imported ``tkinter`` module, so a module that
    must tolerate tkinter itself being absent can keep its own
    ``pytest.importorskip`` and still share this rule.
    """
    try:
        return tk.Tk()
    except tk.TclError as exc:
        if display_is_required():
            pytest.fail(
                "Tk could not initialise on a platform where the GUI suite is "
                "required, so this run would otherwise have dropped its live-Tk "
                f"coverage and still reported success: {type(exc).__name__}: {exc}",
                pytrace=False,
            )
        pytest.skip(f"Tk cannot open a display here: {exc}")


#: The one Tcl interpreter this process uses. See :func:`tk_root_session`.
_SHARED_ROOT = None

#: The ttk theme this interpreter started with, captured once from the first
#: real root before any module can call ``ui_theme.apply_theme`` and change
#: it. See :func:`_reset_root`.
_NATIVE_THEME: str | None = None

#: How many gate scopes are open right now. See :func:`finalise_before_thread`.
_OPEN_SCOPES = 0

#: The test currently running, and the test the thread-start boundary last ran
#: for. Set by the suite's autouse fixture; compared by the hook.
_CURRENT_TEST = None
_FINALISED_FOR = None
#: Every root made once the hook is installed, held weakly. One that still exists and is not the shared root may be waiting to be
#: collected. See ``finalise_before_thread``.
_OWN_ROOTS: "weakref.WeakSet" = weakref.WeakSet()


def _reset_root(root) -> None:
    """Return the shared root to the state a freshly created one would be in.

    Everything a module can leave behind is taken away here, in the order that
    makes each step safe: the ttk theme first, then pending ``after``
    callbacks, because one firing into a half-dismantled window is exactly the
    class of defect this file exists to prevent; then bindings, then widgets,
    then the window itself.

    **The ttk theme is process-wide, interpreter state, not root state.**
    ``ttk.Style.theme_use(...)`` was missing from this reset (found in v0.6.5
    Phase 8): any module that calls ``act.ui.theme.apply_theme(root, style,
    platform="win32")`` to render the Windows bundle for comparison on this Mac
    -- an established, deliberate convention across the M4B/MP3/launcher UI
    suites -- leaves the *real* ttk theme switched to ``clam`` (there is no
    ``vista`` on macOS) for every module that runs afterward in the same
    process, silently changing every unconverted panel's measured widget
    geometry. A module reading its own layout thresholds from live
    ``winfo_reqwidth``/``winfo_reqheight`` measurements (the TTS Compact UI's
    own convention, precisely so it never hard-codes a platform's pixel
    constants) then measures under whichever theme the *previous* module left
    active, not its own real platform theme -- reproduced by manually
    switching the shared root to ``clam`` before building a panel and watching
    its measured section widths shift. Restored to the theme this interpreter
    actually started with (captured once in :func:`shared_root`, before any
    module could have changed it), so no module ever inherits another's theme.

    Deliberately explicit rather than "close enough". A shared interpreter is
    only safe if the reset is total, and anything this misses would show up as
    one module quietly passing because of another.
    """
    if _NATIVE_THEME is not None:
        try:
            ttk.Style(root).theme_use(_NATIVE_THEME)
        except Exception:
            pass

    try:
        for callback in root.tk.call("after", "info"):
            _cancel_after(root, callback)
    except Exception:
        pass

    for sequence in list(root.bind_all()):
        try:
            root.unbind_all(sequence)
        except Exception:
            pass
    for sequence in list(root.bind()):
        try:
            root.unbind(sequence)
        except Exception:
            pass

    for child in list(root.winfo_children()):
        try:
            child.destroy()
        except Exception:
            pass

    try:
        root.protocol("WM_DELETE_WINDOW", "")
    except Exception:
        pass
    try:
        # ``wm minsize`` is process/window state too, and the real window
        # manager enforces it on every later ``geometry()`` request -- found
        # alongside the theme leak (v0.6.5 Phase 8): test_m4b_layout.py /
        # test_mp3_tool_layout.py set this shared root's minsize to
        # ``ui_theme.AQUA_MIN_SIZE`` (1024x800) to exercise the real aqua
        # floor, and a later module's own smaller ``geometry("920x600")``
        # request was silently clamped back up to 1024x800 by macOS itself --
        # confirmed by reading the toplevel's actual post-resize geometry, not
        # just the request. Reset to no floor, the pristine state, so no
        # module's minsize outlives it. Its own try: a stand-in root built for
        # an unrelated test may not implement it at all, and that must not
        # skip the geometry/withdraw reset right below.
        root.minsize(1, 1)
    except Exception:
        pass
    try:
        root.geometry("")
        root.withdraw()
        root.update_idletasks()
    except Exception:
        pass


def _cancel_after(root, callback) -> None:
    """Cancel one pending ``after`` id where it lives: in the interpreter.

    Not ``root.after_cancel``. That reads the timer's script and hands it to
    ``deletecommand`` before cancelling, and a timer Tk scheduled for itself
    -- ``ttk::progressbar::Autoincrement`` for an animating bar -- carries a
    Tcl *list* as its script, so ``deletecommand`` raises ``TypeError``, which
    ``after_cancel`` does not catch, and the cancel never happens. Measured at
    v0.6.3 Phase 10: three such timers from destroyed progress bars survived
    the boundary and failed the next module's "nothing scheduled" assertion.

    A Python callback's command is still deleted first, exactly as
    ``after_cancel`` would, so a cancelled Tk-side timer leaves no orphaned
    command either. Every step is tolerant: the reset runs at teardown, where
    a timer that fired or a command that went with its widget is ordinary.
    """
    try:
        script = root.tk.splitlist(root.tk.call("after", "info", callback))[0]
        if isinstance(script, str):
            root.deletecommand(script)
    except Exception:
        pass
    try:
        root.tk.call("after", "cancel", callback)
    except Exception:
        pass


#: Tk types whose ``__del__`` calls into Tcl, and the attribute that arms it.
#: Widgets are absent on purpose — ``Misc`` has no finaliser, and ``_reset_root``
#: already destroys every child.
_ARMED_ATTRIBUTE = {"Variable": "_tk", "Image": "name"}


def _disarm_variable(variable) -> bool:
    """Do what ``Variable.__del__`` would do, here, and then make it a no-op.

    The unset and the trace-command deletion happen on **this** thread, which is
    the main one; then ``_tk`` is cleared. ``Variable.__del__`` starts with
    ``if self._tk is None: return``, so once that reference is gone the object
    is inert no matter which thread the cyclic collector later runs it on. That
    is the whole guarantee: not "the finaliser will probably run somewhere
    safe", but "there is no longer a finaliser that can call into Tcl at all".
    """
    interpreter = getattr(variable, "_tk", None)
    if interpreter is None:
        return False
    name = getattr(variable, "_name", None)
    try:
        if name and interpreter.getboolean(
                interpreter.call("info", "exists", name)):
            interpreter.globalunsetvar(name)
    except Exception:
        # A variable whose interpreter has already gone is exactly the case
        # this exists to make harmless; there is nothing left to clean up.
        pass
    for command in tuple(getattr(variable, "_tclCommands", None) or ()):
        try:
            interpreter.deletecommand(command)
        except Exception:
            pass
    variable._tclCommands = None
    variable._tk = None
    return True


def _disarm_image(image) -> bool:
    """The same for ``Image``: delete the Tcl image here, then clear ``name``.

    ``Image.__del__`` is guarded by ``if self.name``, so clearing it disarms the
    object the same way.
    """
    name = getattr(image, "name", None)
    if not name:
        return False
    try:
        image.tk.call("image", "delete", name)
    except Exception:
        pass
    image.name = None
    return True


def _live_types(tk):
    """``(Variable, Image)`` for a real tkinter, or ``None`` for a stand-in.

    Several modules hand their fixtures a fake ``tkinter`` — a ``FakeTk`` with
    just the attributes that module needs — and the boundary must be a no-op for
    those rather than an AttributeError. It has nothing to finalise there
    anyway: a fake never created a Tcl interpreter.
    """
    variable = getattr(tk, "Variable", None)
    image = getattr(tk, "Image", None)
    if not isinstance(variable, type) or not isinstance(image, type):
        return None
    return variable, image


def _instances_of(types):
    """Live objects of the given types, tolerating whatever else is on the heap.

    ``isinstance`` is deliberately **not** used. ``gc.get_objects()`` returns
    everything, dead ``weakref.proxy`` objects included, and ``isinstance`` on a
    proxy whose referent has gone raises ``ReferenceError`` — which is how the
    first version of this boundary turned a thousand unrelated tests into setup
    errors. ``type(obj)`` never dereferences anything, so asking whether that
    type is a subclass is both equivalent here (neither class defines
    ``__instancecheck__``) and safe on any object at all.
    """
    for obj in gc.get_objects():
        if issubclass(type(obj), types):
            yield obj


#: Attributes of the shared root that the application keeps its own Tk images in. ``appearance._indicator_images`` makes the
#: check and radio indicator images once per interpreter and hands them to every ttk theme's element (ttk elements belong to a
#: theme, so a later theme switch creates the elements again from the same images). The module boundary below disarms every
#: leftover image while that root lives on, which turns those cached images into objects that cannot be given to
#: ``element_create`` (TypeError: __str__ returned non-string): measured in v0.8.1 Checkpoint F1 as an order-dependent failure
#: of whichever test next built a theme (test_other_shells_keep_their_status_bars after test_mp3_tool_ui, and, in other orders,
#: test_mp3_tool_ui and two test_tts_worker_concurrency tests), before Checkpoint E too. Nothing in the application disarms
#: images, so the fix belongs to the harness that does: forget the stale cache and the application draws fresh images.
#: (The Aqua role images rebuild themselves under a new element generation; that is the application's own guard for them.)
APP_IMAGE_CACHES = ("_compact_indicator_images",)


def forget_disarmed_app_image_caches(tk) -> int:
    """Drop each application image cache on the shared root whose images were disarmed. Returns how many were dropped."""
    root = getattr(tk, "_default_root", None)
    if root is None:
        return 0
    forgotten = 0
    for attribute in APP_IMAGE_CACHES:
        cache = getattr(root, attribute, None)
        if cache and any(not getattr(image, "name", None) for image in cache.values()):
            try:
                delattr(root, attribute)
            except AttributeError:
                continue
            forgotten += 1
    return forgotten


def finalise_tk_objects(tk) -> int:
    """Finalise every leftover Tk variable and image **on the main thread**.

    **The defect (L2).** ``_reset_root`` destroys widgets, cancels ``after``
    callbacks and unbinds events, but a ``tkinter.Variable`` is not owned by the
    widget that used it: destroying a frame leaves its variables alive, still
    holding a reference to the shared interpreter. Measured before this fix, one
    short run of three UI modules ended with **90 live variables still armed**
    and a live root. Each of those carries a ``__del__`` that calls into Tcl.

    Nothing decides when that finaliser runs. Reference counting would run it
    on whichever thread dropped the last reference — the main one, in a test —
    but these variables sit inside reference cycles, so it is the **cyclic**
    collector that eventually finalises them, on whichever thread happens to
    allocate enough to trigger a collection. That can be a worker thread, and a
    worker calling into Tcl is at best an ignored ``RuntimeError`` and at worst
    a stall on the interpreter lock. The suite has already paid for this once:
    a bounded five-second thread-start wait in ``test_job_ui.py`` timed out when
    an unrelated change shifted when collection ran.

    **The fix is not to avoid provoking it.** Phase 1 reduced the allocation
    churn so collection was less likely to land badly, which is a smaller
    probability rather than an invariant. This makes it deterministic: every
    surviving Tk object is finalised *here*, at a module boundary, on the main
    thread, and then disarmed — so any later cyclic collection, wherever it
    runs, finds nothing that can call into Tcl.

    Returns how many objects were disarmed, so a regression can assert on it.
    """
    if threading.current_thread() is not threading.main_thread():
        raise RuntimeError(
            "the Tk finalisation boundary must run on the main thread; "
            f"it was called from {threading.current_thread().name!r}")

    types = _live_types(tk)
    if types is None:
        return 0
    variable_type, image_type = types

    # Collect first, so what is severed below is genuinely what survives rather
    # than objects that were already unreachable and about to go anyway. This
    # collection is on the main thread, which is the point.
    gc.collect()

    disarmed = 0
    for obj in list(_instances_of(types)):
        if issubclass(type(obj), variable_type):
            disarmed += _disarm_variable(obj)
        elif issubclass(type(obj), image_type):
            disarmed += _disarm_image(obj)

    forget_disarmed_app_image_caches(tk)

    # And again, so the now-inert cycles are cleared here rather than left for
    # an arbitrary thread to trip over later.
    gc.collect()
    return disarmed


def armed_tk_objects(tk) -> list:
    """Every live Tk object that could still call into Tcl from a finaliser.

    The measurement the regression asserts on, kept beside the fix so the two
    cannot describe different things.
    """
    types = _live_types(tk)
    if types is None:
        return []
    variable_type, image_type = types

    armed = []
    for obj in _instances_of(types):
        if issubclass(type(obj), variable_type):
            if getattr(obj, "_tk", None) is not None:
                armed.append(obj)
        elif getattr(obj, "name", None):
            armed.append(obj)
    return armed


#: What a collection on a worker found and left for the main thread: ``(interpreter, kind, name, commands)``. The interpreter is held
#: until then, so the collection cannot free a closed root's on the wrong thread either. See :func:`_leave_collected_tk_objects`.
_DEFERRED: "collections.deque" = collections.deque()
#: The thread a collection is running on, as the interpreter reports it; None between collections.
_COLLECTING_THREAD = None


def _note_collection(phase: str, _info: dict) -> None:
    global _COLLECTING_THREAD
    _COLLECTING_THREAD = threading.get_ident() if phase == "start" else None


def _collected_on_a_worker() -> bool:
    ident = threading.get_ident()
    return ident == _COLLECTING_THREAD and ident != threading.main_thread().ident


def _leave_collected_tk_objects() -> None:
    """A collection on a worker leaves Tk objects to the main thread instead of calling into Tcl (v0.9.0 P04-F27).

    :func:`finalise_before_thread` acts when a worker *starts*. A worker already running is past it, and the process-ownership layer's
    guardian watch runs, polling, for as long as the process does. In the application Tk's main loop answers such a call at once.
    Here no main loop runs, so Tkinter waits a second for one, for each object, and until that collection ends every other
    ``gc.collect()`` does nothing. In both macOS full runs of 2026-12-15 one that began in ``test_tts_appearance`` ran on through 602 and
    815 variables (10 minutes, and the rest of the run), and a test that needs its collection failed.

    Only a finaliser that a *collection* runs on a worker is taken over. A worker that drops the last reference to a Tk object itself
    is a real defect, and still meets Tkinter's own finaliser and its error. :func:`begin_test` finishes what was left.
    """
    if getattr(tkinter.Variable.__del__, "_tk_gate_deferred", False):
        return

    def take_over(cls, kind, armed, interpreter, commands, disarm) -> None:
        real = cls.__del__

        def finalise(self):
            # None: the interpreter is exiting and has already emptied this module. No collection runs on a worker then, so
            # what something still holds is left to its own finaliser, which answers for it.
            if _collected_on_a_worker is not None and _collected_on_a_worker() and armed(self):
                _DEFERRED.append((interpreter(self), kind, str(vars(self).get("_name") or vars(self).get("name")), commands(self)))
                disarm(self)
                return
            real(self)

        finalise._tk_gate_deferred = True  # type: ignore[attr-defined]
        cls.__del__ = finalise

    def no_commands(_self):
        return ()

    take_over(tkinter.Variable, "variable", lambda o: getattr(o, "_tk", None) is not None, lambda o: o._tk,
              lambda o: tuple(getattr(o, "_tclCommands", None) or ()), lambda o: vars(o).update(_tk=None, _tclCommands=None))
    take_over(tkinter.Image, "image", lambda o: bool(getattr(o, "name", None)), lambda o: o.tk, no_commands,
              lambda o: vars(o).update(name=None))
    take_over(tkfont.Font, "font", lambda o: bool(getattr(o, "delete_font", False)), lambda o: o._tk, no_commands,
              lambda o: vars(o).update(delete_font=False))
    gc.callbacks.append(_note_collection)


def finish_deferred() -> int:
    """Finish in Tcl, on the main thread, what collections on workers left. Returns how many objects that was."""
    finished = 0
    while _DEFERRED:
        interpreter, kind, name, commands = _DEFERRED.popleft()
        finished += 1
        try:
            if kind != "variable":
                interpreter.call(kind, "delete", name)
            elif interpreter.getboolean(interpreter.call("info", "exists", name)):
                interpreter.globalunsetvar(name)
            for command in commands:
                interpreter.deletecommand(command)
        except Exception:  # noqa: BLE001 - its interpreter has gone, or its window took it: nothing is left to finish
            continue
    return finished


def begin_test(nodeid: str) -> None:
    """Tell the gate which test is running, and finish what collections on workers left. Called by the suite's autouse fixture."""
    global _CURRENT_TEST
    _CURRENT_TEST = nodeid
    if _DEFERRED:
        finish_deferred()


def finalise_before_thread() -> int:
    """The thread-start boundary (v0.6.3 Phase 10). Returns what the collection freed.

    :func:`finalise_tk_objects` ran only around a *module*, and the hazard it
    exists for does not respect that boundary: a variable one test leaves in a
    cycle can be collected during the very next test of the same module, on
    whatever thread happens to allocate -- the scan worker
    ``test_job_ui::test_cancel_import_stops_the_scan_and_touches_no_job_
    controller`` starts, for one, which then blocks inside
    ``Variable.__del__`` waiting for a main thread that is waiting for it.
    Which test the collector picks depends on allocation history, so merely
    collecting another module first was enough to turn the stall on.

    The hazard has exactly one precondition: a worker thread starts while an
    armed Tk object is waiting to be collected. So this runs at that moment
    and no other -- from the ``Thread.start`` hook the suite installs, on the
    main thread, once per test, and only while a gate scope is open. A test
    that starts no thread pays nothing; a pure module pays nothing; running
    a boundary after *every* test instead was measured at more than double
    the whole suite's time, because a full collection over a heap this size
    is not ten milliseconds by the end of a run.

    What it does is one main-thread ``gc.collect``, and deliberately **not**
    what the module boundary does: the module boundary disarms every live Tk
    object because every widget is gone by then, whereas here the running
    test's own variables are alive and in use. Collecting is enough. Every
    unreachable cycle -- the leftovers -- is finalised right here, on this
    thread, before the worker exists; whatever is still reachable is exactly
    what cannot be collected on the worker.

    **A root of its own (v0.7.2 Phase 2).** Code that opens its own root, as
    ``TkPlanningHarness`` does, has no scope open, so this used to do nothing for
    it, and that is worse than a stray variable. When the collector frees a
    closed root on a worker, the interpreter goes with it, on the wrong thread:
    ``Tcl_AsyncDelete: async handler deleted by the wrong thread``, and the
    process ends with ``0x80000003``. A variable in the same cycle raises the
    ``RuntimeError`` first, and pytest's unraisable hook keeps that exception, whose
    traceback happens to keep the root alive until the main thread lets it go. So
    the warning the gate's logs carried was this crash being prevented by accident,
    and disarming the variable would have removed the accident. Whether the next
    collection landed on the main thread or a worker was allocation history, so
    the warning came and went with unrelated changes.

    So the rule is the same one, on a test that may hold such a root: while a root
    other than the shared one exists, collect here first. A closed root is then
    gone before the worker exists, and a root still in use is one no worker can
    collect. Almost no test has one, so nearly every test pays one ``any`` over an
    empty or one-element set, and nothing else. Closing a root reopens this
    boundary within the same test, for a worker started after the close.

    Returns how many objects the collection freed.
    """
    global _FINALISED_FOR
    in_a_scope = _OPEN_SCOPES > 0 and _SHARED_ROOT is not None
    if not in_a_scope and not any(root is not _SHARED_ROOT for root in _OWN_ROOTS):
        return 0
    if _FINALISED_FOR == _CURRENT_TEST:
        return 0
    if threading.current_thread() is not threading.main_thread():
        return 0
    _FINALISED_FOR = _CURRENT_TEST
    return gc.collect()


def _track_own_roots() -> None:
    """Note each root as it is made, even one whose construction goes on to fail, and reopen the boundary when one closes."""
    if getattr(tkinter.Tk.__init__, "_tk_gate_tracked", False):
        return
    real_init, real_destroy = tkinter.Tk.__init__, tkinter.Tk.destroy

    def init(self, *args, **kwargs):
        _OWN_ROOTS.add(self)
        real_init(self, *args, **kwargs)

    def destroy(self):
        global _FINALISED_FOR
        try:
            real_destroy(self)
        finally:
            _FINALISED_FOR = None

    init._tk_gate_tracked = True  # type: ignore[attr-defined]
    tkinter.Tk.__init__, tkinter.Tk.destroy = init, destroy  # type: ignore[method-assign]


def install_thread_start_boundary() -> None:
    """Make every ``Thread.start`` from the main thread pass the boundary first.

    Installed once per process by the suite's ``conftest``; idempotent. The
    wrapper is the whole hook: it adds nothing to the thread and changes
    nothing about how it runs.
    """
    _track_own_roots()
    _leave_collected_tk_objects()
    if getattr(threading.Thread.start, "_tk_gate_boundary", False):
        return
    real_start = threading.Thread.start

    def start(self, *args, **kwargs):
        finalise_before_thread()
        return real_start(self, *args, **kwargs)

    start._tk_gate_boundary = True  # type: ignore[attr-defined]
    start._tk_gate_real = real_start  # type: ignore[attr-defined]
    threading.Thread.start = start  # type: ignore[method-assign]


def shared_root(tk):
    """The one live root for this process, created on first use.

    **Why one interpreter and not one per module.** Creating a Tcl interpreter,
    destroying it and creating another inside a pytest process fails on Windows:
    measured at Phase 10 HEAD, a throwaway root followed by a second root failed
    5 of 5 times, and the same churn across module boundaries turned the GUI gate
    into a coin flip — the "missing" ``init.tcl`` / ``scrlbar.tcl`` / ``sizegrip.tcl``
    it reported are all physically present and readable. Outside pytest the same
    churn is harmless, which is why it only ever surfaced as flakiness.

    So the interpreter is created once and reused. It is **not** shared state:
    :func:`_reset_root` returns it to a pristine condition around every module,
    so a module still gets a root with no widgets, no bindings, no scheduled
    callbacks and no geometry of anyone else's.

    Creation still goes through :func:`open_tk_root`, so a Windows Tk that
    genuinely cannot start still fails the run loudly. Nothing here retries,
    sleeps, skips or swallows a ``TclError``.
    """
    global _SHARED_ROOT, _NATIVE_THEME
    if _SHARED_ROOT is None:
        root = open_tk_root(tk)
        root.withdraw()
        _SHARED_ROOT = root
        # Captured here, before any test's fixture can reach this root, so it
        # is the platform's own real starting theme -- never a leaked one.
        try:
            _NATIVE_THEME = ttk.Style(root).theme_use()
        except Exception:
            _NATIVE_THEME = None
        atexit.register(_close_shared_root)
    return _SHARED_ROOT


def _close_shared_root() -> None:
    """Destroy the one interpreter, once, when the process ends."""
    global _SHARED_ROOT
    root, _SHARED_ROOT = _SHARED_ROOT, None
    if root is not None:
        try:
            root.destroy()
        except Exception:
            pass


def tk_root_session(tk, *, before_destroy=None):
    """The shared fixture body: one hidden root, reset around every scope.

    Used as ``yield from tk_gate.tk_root_session(tk)`` so each module keeps
    ownership of its own fixture name and scope. *before_destroy* runs while the
    interpreter still owns a live Tk, which is what the dialog modules need in
    order to finalise their Tk variables safely — and now it always does, which
    makes that hook strictly safer than it was.

    The root itself is the process-wide one (see :func:`shared_root`) and is
    destroyed once at exit rather than at the end of every scope. What each
    scope gets is a *pristine* root, not a new interpreter.
    """
    global _OPEN_SCOPES
    root = shared_root(tk)
    _reset_root(root)
    finalise_tk_objects(tk)
    _OPEN_SCOPES += 1
    try:
        yield root
    finally:
        _OPEN_SCOPES -= 1
        if before_destroy is not None:
            before_destroy()
        _reset_root(root)
        # Widgets are gone by now; their variables are not, because a variable
        # is not owned by the widget that used it. Finalise them here, on the
        # main thread, rather than leaving them for whichever thread the cyclic
        # collector next runs on. See :func:`finalise_tk_objects`.
        finalise_tk_objects(tk)
