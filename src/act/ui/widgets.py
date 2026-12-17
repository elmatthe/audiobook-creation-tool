"""What every tool's widgets share, whatever they show (v0.9.0 P05-F; out of ``job_ui`` and ``theme``).

One definition each of the small presentation rules the shared controls and the tool panels both need:

* whether a widget still exists, and configuring one that may not (a destroyed widget is an answer, not a crash);
* the style a widget draws by, looked up in the appearance bundle by meaning (:func:`style_name`) or by what a button
  does (:func:`action_style`), never by a literal;
* the ordered-list keyboard contract (:func:`bind_list_shortcuts`) and a yes/no question (:func:`ask_confirm`);
* wheel and trackpad scrolling on both platforms (:func:`enable_mousewheel`, :func:`scroll_by_touchpad`);
* text that must fit a width (:func:`fit_end`, :func:`fit_middle`, :class:`HoverText`);
* the progress bar with its counter (:class:`ProgressIndicator`).

Nothing here knows an import, a job or a Book, and nothing here chooses a colour: palettes and ttk styles are
:mod:`act.ui.appearance`'s, the launcher's shell :mod:`act.ui.theme`'s. Main thread only, like every Tk call.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Mapping
from tkinter import font as tkfont
from tkinter import ttk

from act.ui import appearance

# --------------------------------------------------------------------------- #
# Small widget helpers
# --------------------------------------------------------------------------- #


def alive(widget: object) -> bool:
    """Whether *widget* still exists. A destroyed widget is an answer, not a crash."""
    if widget is None:
        return False
    exists = getattr(widget, "winfo_exists", None)
    if exists is None:
        return False
    try:
        return bool(exists())
    except tk.TclError:
        return False


def configure(widget: object, **options: object) -> bool:
    """Configure *widget* if it is still there. Returns whether anything happened."""
    if not alive(widget):
        return False
    try:
        widget.configure(**options)  # type: ignore[attr-defined]
    except tk.TclError:
        return False
    return True


def enable(widget: object, enabled: bool) -> bool:
    return configure(widget, state="normal" if enabled else "disabled")


def style_name(theme: Mapping[str, object] | None, key: str) -> str:
    """The ttk style *theme* registered for *key*, or ``""`` where it registered none.

    *theme* is an ``act.ui.appearance`` bundle (every tool panel and app-owned dialog holds one). An empty
    style name is exactly what ttk means by "draw this the way the platform draws it", so a caller without a
    bundle still works, and no shared control ever tests ``sys.platform`` for itself.
    """
    styles = (theme or {}).get("styles") or {}
    if not isinstance(styles, Mapping):
        return ""
    name = styles.get(key, "")
    return name if isinstance(name, str) else ""


def action_style(theme: Mapping[str, object] | None, action: str) -> str:
    """The outlined-role style for a stable button *action* key (v0.8.1).

    The role is decided once, in ``appearance.BUTTON_ACTION_ROLES``; a shared
    control names the action it performs, never a colour. An unknown action
    raises rather than quietly drawing a plain button. Like :func:`style_name` it
    returns ``""`` for a theme with no styles; one without role styles gives the
    plain ``button`` style, never a coloured one.
    """
    name = style_name(theme, appearance.button_style_key(action))
    return name or style_name(theme, "button")


# --------------------------------------------------------------------------- #
# The ordered-list keyboard contract
# --------------------------------------------------------------------------- #

#: Select-All as Windows and Linux type it. Bound by hand because Tk binds it to Control-a on Windows only.
_CONTROL_SELECT_ALL = ("<Control-a>", "<Control-A>")
#: Select-All as macOS types it (v0.8.x P1B, MAC-037). Bound only where Tk draws natively on macOS: on Windows Tk maps
#: NumLock to the same modifier bit, so a Command binding there could fire on a plain key.
_COMMAND_SELECT_ALL = ("<Command-a>", "<Command-A>")


def select_all_sequences(widget: tk.Misc) -> tuple[str, ...]:
    """The key sequences that mean Select All for *widget*'s windowing system."""
    return _CONTROL_SELECT_ALL + (_COMMAND_SELECT_ALL if is_aqua(widget) else ())


def bind_list_shortcuts(
    listbox: tk.Listbox,
    *,
    on_select_all: Callable[[], object] | None = None,
    on_move_up: Callable[[], object] | None = None,
    on_move_down: Callable[[], object] | None = None,
    on_remove: Callable[[], object] | None = None,
) -> None:
    """Bind the frozen ordered-list keyboard contract (§4) to one ``Listbox``.

    * **Ctrl/Cmd+A** selects every row. *on_select_all*, if supplied, is called
      instead of the generic behaviour — :class:`ImportedFileList` uses this to keep
      its manager's own selection in sync rather than only painting the widget.
      Without one, every row in the listbox itself is selected and
      ``<<ListboxSelect>>`` fires, so a caller's own selection-change handler still
      runs.
    * **Delete** / **BackSpace** calls *on_remove*, if supplied.
    * **Alt+Up** / **Alt+Down** calls *on_move_up* / *on_move_down*, if supplied —
      block-move semantics (moving a multi-row selection as one unit while preserving
      internal order) are the callback's own contract, not this function's.

    Every binding is attached to *this one widget*, never to its toplevel, so a
    shortcut here can never reach a focused ``Entry``/``Text``/chapter-edit control
    elsewhere — the "focus-sensitive" half of §4 is this function's binding target,
    not a mode flag. Shift-click range selection and Ctrl/Cmd-click additive/toggle
    selection need no binding: Tk's own ``selectmode="extended"`` already provides
    both natively. Each handler returns ``"break"`` so it never falls through to a
    ``Listbox``'s own default binding for the same key (``BackSpace`` and the arrow
    keys otherwise move the active row without touching the selection).
    """

    def _select_all(_event: object = None) -> str:
        if on_select_all is not None:
            on_select_all()
            return "break"
        if not alive(listbox):
            return "break"
        try:
            listbox.selection_set(0, "end")
            listbox.event_generate("<<ListboxSelect>>")
        except tk.TclError:
            pass
        return "break"

    def _bound(callback: Callable[[], object] | None) -> Callable[[object], str]:
        def _handler(_event: object = None) -> str:
            if callback is not None:
                callback()
            return "break"

        return _handler

    for sequence in select_all_sequences(listbox):
        listbox.bind(sequence, _select_all)
    if on_move_up is not None:
        listbox.bind("<Alt-Up>", _bound(on_move_up))
    if on_move_down is not None:
        listbox.bind("<Alt-Down>", _bound(on_move_down))
    if on_remove is not None:
        for sequence in ("<Delete>", "<BackSpace>"):
            listbox.bind(sequence, _bound(on_remove))


# --------------------------------------------------------------------------- #
# A question
# --------------------------------------------------------------------------- #


def ask_confirm(parent: object, title: str, message: str) -> bool:
    """A yes/no confirmation, on the main thread, before anything is committed."""
    from tkinter import messagebox

    return bool(messagebox.askyesno(title=title, message=message, parent=parent))


# --------------------------------------------------------------------------- #
# The windowing system, and wheel and trackpad scrolling
# --------------------------------------------------------------------------- #

#: Tk 9 delivers a two-finger trackpad scroll as ``<TouchpadScroll>`` (TIP 684), not ``<MouseWheel>``. Tk 8.6 (Windows)
#: has no such event and rejects a binding to it, so every use is guarded by the *running* Tk version (v0.8.x P1B).
TOUCHPAD_SCROLL = "<TouchpadScroll>"


def touchpad_scroll_supported() -> bool:
    """True when the running Tk sends trackpad scrolls as ``<TouchpadScroll>`` (Tk 9 and later)."""
    return tk.TkVersion >= 9.0


def is_aqua(widget) -> bool:
    """True when *widget* is drawn by Tk's native macOS windowing system (``tk windowingsystem`` is ``aqua``)."""
    try:
        return str(widget.tk.call("tk", "windowingsystem")) == "aqua"
    except (tk.TclError, AttributeError):
        return False


def height_in_minimum_window(panel, height: int) -> int:
    """The height *panel* has when its window is at the window's own minimum size (v0.8.2 Revision 51).

    Its live height less what the window has grown by above that minimum: the launcher's chrome around a tool panel does
    not change with the window, so this is the panel's height at the platform minimum (``AQUA_MIN_SIZE`` on macOS). A
    panel not laid out yet, or in a window that declares no minimum, is judged at *height* itself.
    """
    try:
        top = panel.winfo_toplevel()
        minimum = int(top.wm_minsize()[1])
        live, window = int(panel.winfo_height()), int(top.winfo_height())
    except (tk.TclError, AttributeError, TypeError, ValueError, IndexError):
        return height
    if minimum <= 1 or live <= 1 or window <= 1:
        return height
    return live - max(0, window - minimum)


def _native_touchpad_class(widget) -> bool:
    """True when *widget*'s own Tk class already scrolls it by trackpad (Tk 9's Text, Listbox and Treeview)."""
    try:
        return bool(widget.tk.call("bind", widget.winfo_class(), TOUCHPAD_SCROLL))
    except (tk.TclError, AttributeError):
        return False


def scroll_by_touchpad(target, event) -> bool:
    """Scroll *target* vertically by one ``<TouchpadScroll>`` event, as precisely as the widget allows. True if it moved.

    Tk packs both axes into ``%D``; ``tk::PreciseScrollDeltas`` (Tk's own decoder, the one its Text binding uses) turns it
    into pixels. A Text scrolls by those pixels, exactly as Tk's class binding does. A Canvas or Listbox has no pixel unit
    in Tk 9.0, so it moves by the same distance as a fraction of its whole scrollable height. Never raises.
    """
    try:
        _dx, dy = (int(float(value)) for value in
                   target.tk.splitlist(target.tk.call("tk::PreciseScrollDeltas", event.delta)))
    except (tk.TclError, ValueError, TypeError, AttributeError):
        return False
    if not dy:
        return False
    try:
        target.tk.call(target._w, "yview", "scroll", -dy, "pixels")
        return True
    except tk.TclError:
        pass
    try:
        first, last = (float(value) for value in target.yview())
        span = last - first
        if span <= 0.0 or span >= 1.0:
            return False  # everything is already visible
        whole = max(1, target.winfo_height()) / span
        target.yview_moveto(min(1.0, max(0.0, first - dy / whole)))
        return True
    except (tk.TclError, ValueError, ZeroDivisionError):
        return False


def enable_mousewheel(scroll_target, hover_region=None):
    """Make wheel + two-finger trackpad scroll work while the pointer is anywhere
    over hover_region (defaults to scroll_target). scroll_target must support
    yview_scroll (a Canvas, Listbox, or Text)."""
    hover_region = hover_region or scroll_target

    def _on_mousewheel(event):
        # Sign-only scrolling is correct on both macOS raw deltas and the
        # Windows ±120 convention.
        if getattr(event, "delta", 0):
            scroll_target.yview_scroll(-1 if event.delta > 0 else 1, "units")

    def _on_touchpad(event):
        # Tk 9's Text, Listbox and Treeview classes scroll themselves by trackpad, and the class binding runs before
        # this "all" one: scrolling again here would move them twice. Only the pointer over something else in the
        # region (a label, a frame, a canvas) needs this.
        widget = getattr(event, "widget", None)
        if widget is scroll_target or _native_touchpad_class(widget):
            return
        scroll_by_touchpad(scroll_target, event)

    # Tk 8.6 (Windows) has one sequence to own; Tk 9 has the trackpad's as well.
    handlers = {"<MouseWheel>": _on_mousewheel}
    if touchpad_scroll_supported():
        handlers[TOUCHPAD_SCROLL] = _on_touchpad

    # The launcher runs every tool in one root, so "all" holds a single
    # <MouseWheel> slot that all hover regions take turns owning. A region may
    # therefore only ever give back the binding it still holds: the script Tk
    # installs names this region's own registered callback, which makes it a
    # self-describing ownership token. If another region has since been entered
    # the script no longer matches, and this one leaves the wheel alone.
    # (Tk 9: the <TouchpadScroll> slot is owned and given back the same way.)
    owned_scripts: dict[str, str] = {}

    def _claim():
        for sequence, handler in handlers.items():
            scroll_target.bind_all(sequence, handler)
            owned_scripts[sequence] = hover_region.tk.call("bind", "all", sequence)

    def _release():
        if not owned_scripts:
            return
        for sequence, owned_script in list(owned_scripts.items()):
            try:
                if hover_region.tk.call("bind", "all", sequence) == owned_script:
                    hover_region.tk.call("bind", "all", sequence, "")
            except tk.TclError:
                pass  # the interpreter is already going away — nothing left to own
        owned_scripts.clear()

    def _on_enter(_event):
        _claim()

    def _on_leave(detail):
        # Tk fires <Leave detail=NotifyInferior> when the pointer merely
        # crosses into a CHILD widget of hover_region — the pointer is still
        # over the region, so tearing the binding down there would break
        # scroll over the form's own controls.
        if detail == "NotifyInferior":
            return
        _release()

    hover_region.bind("<Enter>", _on_enter, add="+")
    # A region can stop being hovered without ever seeing <Leave>: switching
    # tools unmaps it out from under the pointer and closing one destroys it
    # outright. Both used to strand this region's binding on the shared root —
    # scrolling the tool the user just left, and, once the widget was gone,
    # firing at a Tcl command that no longer existed on every wheel tick.
    hover_region.bind("<Unmap>", lambda _event: _release(), add="+")
    hover_region.bind("<Destroy>", lambda _event: _release(), add="+")
    # tkinter's bind() never substitutes the crossing detail (%d is absent
    # from Misc._subst_format_str, so event.detail does not exist), so the
    # Leave side must be bound at the Tcl level to see NotifyInferior.
    leave_cb = hover_region.register(_on_leave)
    hover_region.tk.call(
        "bind", hover_region._w, "<Leave>", "+%s %%d" % leave_cb
    )


# ---------------------------------------------------------------------------
# Text that must fit a width (v0.8.x P1B remediation, ACT72-078)
# ---------------------------------------------------------------------------
#
# A Tk label given less room than its text needs cuts the text at the edge,
# whatever its anchor -- which is how a Book counter became "(1 of" and a
# source path lost its status. These choose what to keep instead: the part
# that must stay whole (a counter, a status) is kept, the rest yields behind
# an ellipsis. Pure: *measure* is the label's own font (``Font.measure``), so
# the rule is tested without a display. A width of 1 or less means "not laid
# out yet" and the text comes back whole.

ELLIPSIS = "\u2026"


def _longest(count: int, fits) -> int:
    """The largest ``k`` in ``0..count`` with ``fits(k)`` true (``fits`` is monotone)."""
    low, high = 0, count
    while low < high:
        middle = (low + high + 1) // 2
        if fits(middle):
            low = middle
        else:
            high = middle - 1
    return low


def label_font(label) -> tkfont.Font:
    """The font a ttk label draws its text in (its style's, else Tk's default), for measuring that text."""
    described = ttk.Style(label).lookup(str(label.cget("style")) or "TLabel", "font")
    return tkfont.Font(font=described or "TkDefaultFont")


def text_room(label, measure) -> int:
    """The width a label really has for its text: its width less its own padding.

    A ttk label draws its text inside padding of its own (2 pt a side on Aqua,
    measured), so text fitted to the whole widget width lost the end of its
    last glyph (the output-folder hint's final "s"). The padding is read from
    the label itself: its request less what its text, or its ``-width`` in
    average characters, needs.
    """
    width = label.winfo_width()
    if width <= 1:
        return width
    try:
        chars = int(str(label.cget("width")) or 0)
        shown = str(label.cget("text"))
    except (tk.TclError, ValueError):
        return width
    natural = measure("0") * chars if chars > 0 else measure(shown)
    return max(1, width - max(0, label.winfo_reqwidth() - natural))


def fit_end(text: str, width: int, measure, *, suffix: str = "") -> str:
    """*text* then *suffix*, or as much of *text* as fits, an ellipsis, then *suffix* whole."""
    whole = text + suffix
    if width <= 1 or measure(whole) <= width:
        return whole
    keep = _longest(len(text), lambda k: measure(text[:k].rstrip() + ELLIPSIS + suffix) <= width)
    return text[:keep].rstrip() + ELLIPSIS + suffix


def fit_middle(text: str, width: int, measure, *, prefix: str = "", suffix: str = "") -> str:
    """*prefix* + *text* + *suffix*, or with the middle of *text* replaced by an ellipsis so it fits.

    The start and the end of *text* are kept in equal measure (the end of a path
    names the folder, its start where it lives). At the least, *text* becomes the
    ellipsis alone; whether that fits is the caller's to judge.
    """
    whole = prefix + text + suffix
    if width <= 1 or measure(whole) <= width:
        return whole

    def shown(k: int) -> str:
        head, tail = (k + 1) // 2, k // 2
        return prefix + text[:head] + ELLIPSIS + (text[len(text) - tail:] if tail else "") + suffix

    return shown(_longest(len(text) - 1, lambda k: measure(shown(k)) <= width))


class HoverText:
    """The whole of a shortened label, shown while the pointer rests on it (ACT72-078).

    A label that elides its text must still give the full value. *full* returns
    it; nothing appears when the label already shows all of it. A borderless
    window beside the pointer, built on the main thread from the label's own
    events and gone on Leave, a press or the label's destruction.
    """

    DELAY_MS = 500
    WRAP = 640

    def __init__(self, widget, full, *, colors: tuple[str, str] = ("#ffffe1", "#000000")) -> None:
        self.widget = widget
        self._full = full
        self._colors = colors
        self._after: str | None = None
        self.window: tk.Toplevel | None = None
        widget.bind("<Enter>", self._schedule, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<ButtonPress>", self.hide, add="+")
        widget.bind("<Destroy>", self.hide, add="+")

    def text(self) -> str:
        """The full value, or ``""`` when the label already shows it."""
        try:
            full = str(self._full())
            shown = str(self.widget.cget("text"))
        except tk.TclError:
            return ""
        return "" if full == shown else full

    def _schedule(self, _event=None) -> None:
        self._cancel()
        try:
            self._after = self.widget.after(self.DELAY_MS, self.show)
        except tk.TclError:
            self._after = None

    def _cancel(self) -> None:
        if self._after is not None:
            try:
                self.widget.after_cancel(self._after)
            except tk.TclError:
                pass
            self._after = None

    def show(self) -> None:
        self._after = None
        text = self.text()
        if not text or self.window is not None:
            return
        try:
            x = self.widget.winfo_pointerx() + 12
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
            window = tk.Toplevel(self.widget)
            window.wm_overrideredirect(True)
            background, foreground = self._colors
            tk.Label(window, text=text, justify="left", wraplength=self.WRAP, padx=6, pady=3,
                     background=background, foreground=foreground, relief="solid", borderwidth=1).pack()
            window.wm_geometry(f"+{x}+{y}")
        except tk.TclError:
            return
        self.window = window

    def hide(self, _event=None) -> None:
        self._cancel()
        window, self.window = self.window, None
        if window is not None:
            try:
                window.destroy()
            except tk.TclError:
                pass


# --------------------------------------------------------------------------- #
# Progress
# --------------------------------------------------------------------------- #


class ProgressIndicator:
    """A ttk.Progressbar plus a counter/percentage label, shared by all tools.

    MAIN-THREAD ONLY: every method here touches Tk widgets, so workers must
    never call them directly. A worker enqueues e.g. ``("progress", (done,
    total))`` on its tool's existing queue and the main-thread drain loop
    calls ``update`` — the same path that feeds the tool's Log box.

    ``self.frame`` is the widget to pack/grid into the tool's layout.
    """

    def __init__(self, parent, *, length: int = 240):
        self.frame = ttk.Frame(parent)
        self.bar = ttk.Progressbar(
            self.frame, mode="determinate", length=length
        )
        self.bar.pack(side="left", fill="x", expand=True)
        self.label = ttk.Label(self.frame, text="", width=14, anchor="e")
        self.label.pack(side="left", padx=(6, 0))
        self._indeterminate = False

    def _stop_indeterminate(self) -> None:
        if self._indeterminate:
            self.bar.stop()
            self.bar.configure(mode="determinate")
            self._indeterminate = False

    def update(self, done, total) -> None:
        """Show determinate progress: done/total items and a percentage."""
        self._stop_indeterminate()
        total = max(1, int(total))
        done = min(max(0, int(done)), total)
        self.bar.configure(maximum=total, value=done)
        pct = round(100 * done / total)
        self.label.configure(text=f"{done}/{total}  {pct}%")

    def set_indeterminate(self, text: str = "Working…") -> None:
        """Animate the bar when no meaningful total exists."""
        if not self._indeterminate:
            self.bar.configure(mode="indeterminate")
            self.bar.start(60)
            self._indeterminate = True
        self.label.configure(text=text)

    def reset(self) -> None:
        """Return to the idle state (empty bar, blank label)."""
        self._stop_indeterminate()
        self.bar.configure(maximum=100, value=0)
        self.label.configure(text="")

    def finish(self) -> None:
        """End-of-run cleanup: a still-animating indeterminate bar resets to
        idle; a determinate bar keeps its final value on screen."""
        if self._indeterminate:
            self.reset()
