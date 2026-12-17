"""Cover Image's source browser: Details, List and Medium Thumbnails over the one imported list (Decision 17A).

Out of ``panel.py`` in v0.9.0 P06-A, unchanged. This is the Tk half: :class:`CoverBrowser` draws what
:mod:`act.features.cover_image.browser_model` reads and decides. Every view is a projection of the shared
``ImportedFileManager``'s snapshot, keyed by occurrence id; the browser keeps no list of its own, schedules nothing (its
drain rides the panel's one pump) and builds every Tk image on the main thread.
"""

import math
import queue
import threading
from pathlib import Path

import tkinter as tk
from tkinter import ttk

from act.core.importing.importing import ImportedFileManager
from act.features.cover_image import browser_model as model
from act.runtime.process import subprocess_utils as sp
from act.ui import appearance, main_thread, widgets as ui_widgets

# ---------- the imported-image browser (Decision 17A) ----------
#
# Three ways to look at one list. Details is the default because Decision 17A
# made thumbnails opt-in: decoding a large import is slow, so the view that
# costs nothing is the one a user lands on.
#
# Everything below is *presentation*. The ImportedFileManager that Phase 2 made
# the single source of truth stays the single source of truth: every view reads
# its snapshot, every row and tile is keyed by occurrence id, and no view sorts,
# filters or caches a rival copy of the list.


VIEW_DETAILS = "details"
VIEW_LIST = "list"
VIEW_THUMBNAILS = "thumbnails"

#: (view id, button label), in the order the switch offers them. Details first.
BROWSER_VIEWS = (
    (VIEW_DETAILS, "Details"),
    (VIEW_LIST, "List"),
    (VIEW_THUMBNAILS, "Medium Thumbnails"),
)
VIEW_IDS = tuple(view for view, _label in BROWSER_VIEWS)
DEFAULT_VIEW = VIEW_DETAILS

#: (column key, heading, width). The five fields Decision 17A names, in order.
DETAILS_COLUMNS = (
    ("filename", "Filename", 160),
    ("dimensions", "Dimensions", 85),
    ("format", "Format", 60),
    ("size", "File size", 70),
    ("folder", "Folder", 160),
)

#: Space around a tile's image, and room under it for the filename.
THUMBNAIL_PADDING = 10
THUMBNAIL_LABEL_HEIGHT = 18

#: How long :meth:`CoverBrowser.close` waits for one decoder batch to finish.
#: Bounded rather than indefinite, and bounded rather than abandoned: a thread
#: left running past teardown outlives the widgets it was decoding for.
WORKER_JOIN_TIMEOUT = 5.0

#: Keyboard actions, and the sequences that raise them in every view.
KEY_BINDINGS = (
    ("<Up>", "up"),
    ("<Down>", "down"),
    ("<Left>", "up"),
    ("<Right>", "down"),
    ("<Shift-Up>", "extend_up"),
    ("<Shift-Down>", "extend_down"),
    ("<Shift-Left>", "extend_up"),
    ("<Shift-Right>", "extend_down"),
    ("<Home>", "home"),
    ("<End>", "end"),
    ("<Control-a>", "select_all"),
    ("<Command-a>", "select_all"),
)

#: Click sequences, and the modifier each one means.
CLICK_BINDINGS = (
    ("<Button-1>", model.SELECT_REPLACE),
    ("<Control-Button-1>", model.SELECT_TOGGLE),
    ("<Command-Button-1>", model.SELECT_TOGGLE),
    ("<Shift-Button-1>", model.SELECT_EXTEND),
)


class CoverBrowser:
    """Decision 17A's three views of the imported list.

    Details is the default and shows filename, dimensions, format, file size and
    folder. List is the same occurrences as plain paths. Medium Thumbnails draws
    them as tiles. Switching between them is presentation and nothing else: it
    reads the manager again, so order and selection survive by construction
    rather than by being copied across.

    Three rules hold everywhere:

    * **the manager decides.** Rows and tiles are keyed by occurrence id, the
      snapshot supplies the order, and a click ends up in ``manager.select``.
      Two deliberate duplicates of one path are two independently selectable
      rows because they are two occurrence ids.
    * **decoding is lazy and bounded.** Only the visible span is asked for, that
      span is capped, previews are decoded off the main thread, and the images
      live in one bounded cache that is their only owner.
    * **nothing schedules itself.** :meth:`drain` is registered on the panel's
      existing pump. There is no second ``after`` chain here.
    """

    def __init__(
        self,
        parent: tk.Misc,
        manager: ImportedFileManager,
        *,
        pump: main_thread.MainThreadPump,
        thread_id: int | None = None,
        runner=None,
        viewport=None,
        thumbnail_size: int = model.THUMBNAIL_SIZE,
        cache_limit: int | None = None,
        max_visible: int = model.MAX_VISIBLE_ITEMS,
        height: int = 8,
        on_selection_change=None,
        theme: dict | None = None,
    ) -> None:
        self._guard = main_thread.MainThreadGuard(thread_id)
        self._manager = manager
        self._pump = pump
        self._theme = theme
        self._colors = (theme or {}).get("colors") or {}
        self._runner = model.run_previews_in_thread if runner is None else runner
        self._viewport = viewport
        self._thumbnail_size = int(thumbnail_size)
        self._max_visible = max(1, int(max_visible))
        self._on_selection_change = on_selection_change

        self._closed = False
        self._locked = False
        self._view = DEFAULT_VIEW
        self._order: tuple[str, ...] = ()
        self._sources: dict[str, Path] = {}
        self._facts: dict[str, model.ImageFacts] = {}
        self._inflight: set[str] = set()
        self._results: queue.Queue = queue.Queue()
        self._rendered_revision = -1
        self._rendered_selection: tuple[str, ...] = ()
        #: Last span hydrated, so repeated scroll callbacks are near-free.
        self._rendered_span: tuple[int, int] | None = None
        #: Re-entrancy guard: repainting tiles re-fires ``yscrollcommand``.
        self._scrolling = False
        self._anchor: str | None = None
        self._cursor: str | None = None
        self._tiles: tuple[str, ...] = ()
        self._tile_selection: tuple[str, ...] = ()
        self._workers: list[threading.Thread] = []

        self.cache = model.ThumbnailCache(
            limit=model.THUMBNAIL_CACHE_LIMIT if cache_limit is None else cache_limit)

        # --- widgets ------------------------------------------------------- #
        # A plain frame, not a bordered box of its own: since v0.6.6 the browser
        # lives inside the panel's "1. Sources" section, and TTS -- the visual
        # reference -- never nests one bordered section inside another.
        self.frame = ttk.Frame(parent, style=ui_widgets.style_name(theme, "surface"))

        switch = ttk.Frame(self.frame, style=ui_widgets.style_name(theme, "surface"))
        switch.pack(side=tk.TOP, fill=tk.X, pady=(0, 4))
        # The three labelled choices name themselves; a separate "View:"
        # caption would only make this row -- and so Sources -- wider.
        self.var_view = tk.StringVar(value=DEFAULT_VIEW)
        self.view_buttons: dict[str, ttk.Radiobutton] = {}
        for index, (view_id, label) in enumerate(BROWSER_VIEWS):
            button = ttk.Radiobutton(
                switch, text=label, value=view_id, variable=self.var_view,
                command=lambda chosen=view_id: self.set_view(chosen),
                style=ui_widgets.style_name(theme, "radiobutton"))
            button.pack(side=tk.LEFT, padx=(0 if index == 0 else 10, 0))
            self.view_buttons[view_id] = button

        self.body = ttk.Frame(self.frame, style=ui_widgets.style_name(theme, "surface"))
        self.body.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.body.rowconfigure(0, weight=1)
        self.body.columnconfigure(0, weight=1)

        self._pages: dict[str, ttk.Frame] = {}
        self.details = self._treeview(
            VIEW_DETAILS,
            [key for key, _heading, _width in DETAILS_COLUMNS], height)
        for key, heading, width in DETAILS_COLUMNS:
            self.details.heading(key, text=heading)
            self.details.column(key, width=width, stretch=(key == "folder"))
        self.details_xbar = None
        if ui_widgets.is_aqua(self.frame):
            # v0.8.x P1B remediation (ACT72-078): at the Aqua 1120x800 minimum
            # the Sources column shows Filename, Dimensions and a sliver of
            # Format; File size and Folder could not be reached at all. The
            # five columns now scroll sideways there. Windows is unchanged.
            self.details_xbar = ttk.Scrollbar(
                self.details.master, orient="horizontal", command=self.details.xview,
                style=ui_widgets.style_name(theme, "hscrollbar"))
            self.details_xbar.grid(row=1, column=0, sticky="ew")
            self.details.configure(xscrollcommand=self.details_xbar.set)

        self.simple = self._treeview(VIEW_LIST, ["path"], height)
        self.simple.heading("path", text="File")
        self.simple.column("path", width=300, stretch=True)

        self.canvas = self._tile_canvas(VIEW_THUMBNAILS)

        for widget in (self.details, self.simple, self.canvas):
            self._bind_surface(widget)

        #: Each view's own Tab behaviour, restored whenever it is the one shown.
        self._takefocus = {view_id: self.surface(view_id).cget("takefocus")
                           for view_id in VIEW_IDS}
        self._raise_view(DEFAULT_VIEW)
        self._pump.add_drain(self.drain)
        self.placeholder = self._build_placeholder()
        self.refresh()

    # -- construction helpers ---------------------------------------------- #

    def _page(self, view_id: str) -> ttk.Frame:
        page = ttk.Frame(self.body, style=ui_widgets.style_name(self._theme, "surface"))
        page.grid(row=0, column=0, sticky="nsew")
        page.rowconfigure(0, weight=1)
        page.columnconfigure(0, weight=1)
        self._pages[view_id] = page
        return page

    def _treeview(self, view_id: str, columns, height: int) -> ttk.Treeview:
        """A row view. ``selectmode="none"`` because selection is decided here.

        Letting Tk own it would give three views three sets of rules and would
        anchor ranges on widget order; one engine gives all three the same
        behaviour, anchored on the manager.
        """
        page = self._page(view_id)
        tree = ttk.Treeview(page, columns=list(columns), show="headings",
                            selectmode="none", height=height,
                            style=ui_widgets.style_name(self._theme, "treeview"))
        tree.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(page, orient="vertical", command=tree.yview,
                            style=ui_widgets.style_name(self._theme, "vscrollbar"))
        bar.grid(row=0, column=1, sticky="ns")
        tree.configure(yscrollcommand=self._scroll_reporter(bar))
        return tree

    def _tile_canvas(self, view_id: str) -> tk.Canvas:
        page = self._page(view_id)
        canvas = tk.Canvas(page, highlightthickness=0, takefocus=True)
        appearance.style_tk_widget(canvas, self._theme, "field")
        canvas.grid(row=0, column=0, sticky="nsew")
        bar = ttk.Scrollbar(page, orient="vertical", command=canvas.yview,
                            style=ui_widgets.style_name(self._theme, "vscrollbar"))
        bar.grid(row=0, column=1, sticky="ns")
        canvas.configure(yscrollcommand=self._scroll_reporter(bar))
        # ``ttk.Treeview`` gets <MouseWheel> from its Tk *class* bindings, which is
        # why Details and List always scrolled. ``tk.Canvas`` has no such class
        # binding, so without this the wheel did nothing over the thumbnail
        # viewport while the scrollbar worked — exactly the Block 1 report. Bound
        # on the canvas itself, never with ``bind_all``: a global binding would
        # steal the wheel from every other panel in the launcher. The tiles are
        # canvas *items*, not child widgets, so this one binding covers the whole
        # viewport including the images and their labels.
        canvas.bind("<MouseWheel>", self._wheel_handler(canvas), add="+")
        for button, direction in (("<Button-4>", -1), ("<Button-5>", 1)):
            canvas.bind(button, self._wheel_handler(canvas, units=direction),
                        add="+")
        # Tk 9 (macOS) sends a two-finger trackpad scroll as <TouchpadScroll>,
        # never as <MouseWheel>; Tk 8.6 has no such event (v0.8.x P1B).
        if ui_widgets.touchpad_scroll_supported():
            canvas.bind(ui_widgets.TOUCHPAD_SCROLL, self._touchpad_handler(canvas), add="+")
        return canvas

    @staticmethod
    def _touchpad_handler(canvas):
        def handle(event):
            ui_widgets.scroll_by_touchpad(canvas, event)
            return "break"
        return handle

    def _scroll_reporter(self, bar):
        """Keep the scrollbar in step, and tell the browser the viewport moved.

        Hooking ``yscrollcommand`` catches **every** way a view can scroll — the
        wheel, dragging the scrollbar, keyboard navigation, a programmatic
        ``yview`` — from one place per view, instead of chasing each input.
        """
        def report(first, last):
            bar.set(first, last)
            self.notify_scrolled()
        return report

    def _wheel_handler(self, canvas, units: int | None = None):
        def handle(event):
            if units is not None:
                step = units
            else:
                # Windows reports multiples of 120; macOS reports small integers.
                delta = int(event.delta)
                step = -(delta // 120) if abs(delta) >= 120 else -delta
            if step:
                canvas.yview_scroll(step, "units")
            return "break"
        return handle

    def _build_placeholder(self) -> tk.PhotoImage:
        """One shared image for everything that cannot be decoded.

        Built once and held for the browser's life, so a hundred unreadable
        files cost one Tk image between them rather than a hundred.
        """
        return tk.PhotoImage(data=model.placeholder_png(self._thumbnail_size), master=self.frame)

    def _bind_surface(self, widget) -> None:
        for sequence, modifier in CLICK_BINDINGS:
            widget.bind(sequence, self._click_handler(widget, modifier), add="+")
        for sequence, action in KEY_BINDINGS:
            widget.bind(sequence, self._key_handler(action), add="+")

    def _click_handler(self, widget, modifier):
        def handle(event):
            self._focus_active()
            occurrence_id = self._locate(widget, event)
            if occurrence_id is not None:
                self.click(occurrence_id, modifier)
            return "break"
        return handle

    def _focus_active(self) -> None:
        """Give the keyboard to whichever view was just clicked."""
        try:
            self.surface(self._view).focus_set()
        except tk.TclError:  # pragma: no cover - a destroyed widget
            pass

    def _key_handler(self, action: str):
        def handle(_event):
            self.key(action)
            return "break"
        return handle

    def _locate(self, widget, event) -> str | None:
        """Which occurrence the pointer is over, in whichever view it landed in."""
        if widget is self.canvas:
            return self._tile_at(event.x, self.canvas.canvasy(event.y))
        row = widget.identify_row(event.y)
        return row or None

    # -- reading ------------------------------------------------------------ #

    @property
    def guard(self) -> main_thread.MainThreadGuard:
        return self._guard

    @property
    def manager(self) -> ImportedFileManager:
        return self._manager

    @property
    def view(self) -> str:
        return self._view

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def locked(self) -> bool:
        return self._locked

    @property
    def order(self) -> tuple[str, ...]:
        """The occurrence ids this browser is projecting, in manager order."""
        return self._order

    @property
    def selection(self) -> tuple[str, ...]:
        return self._manager.selection

    def surface(self, view_id: str):
        """The widget that draws *view_id*. Exposed so a test can inspect bindings."""
        return {VIEW_DETAILS: self.details, VIEW_LIST: self.simple,
                VIEW_THUMBNAILS: self.canvas}[view_id]

    def facts_for(self, occurrence_id: str) -> model.ImageFacts | None:
        return self._facts.get(occurrence_id)

    def details_row(self, occurrence_id: str) -> tuple[str, ...]:
        """The five values the Details view is showing for one occurrence."""
        try:
            return tuple(str(value) for value in self.details.item(occurrence_id, "values"))
        except tk.TclError:
            return ()

    def rendered_ids(self) -> tuple[str, ...]:
        """What the active view has actually laid out.

        For the two row views that is every occurrence. For tiles it is the
        visible band, because drawing five thousand tiles to show twenty is the
        cost Decision 17A was avoiding.
        """
        if self._closed:
            return ()
        if self._view == VIEW_THUMBNAILS:
            return self._tiles
        widget = self.surface(self._view)
        try:
            return tuple(widget.get_children(""))
        except tk.TclError:  # pragma: no cover - a destroyed widget
            return ()

    def painted_selection(self) -> tuple[str, ...]:
        """The selection the active view is actually showing, in manager order."""
        if self._closed:
            return ()
        if self._view == VIEW_THUMBNAILS:
            shown = set(self._tile_selection)
        else:
            try:
                shown = set(self.surface(self._view).selection())
            except tk.TclError:  # pragma: no cover - a destroyed widget
                return ()
        return tuple(o for o in self._order if o in shown)

    def tile_image(self, occurrence_id: str):
        """The image a tile is showing: its decoded preview, or the placeholder."""
        cached = self.cache.peek(occurrence_id)
        return self.placeholder if cached is None else cached

    def visible_range(self) -> tuple[int, int]:
        """Which indices the active view is showing, capped."""
        count = len(self._order)
        if self._viewport is not None:
            first, last = self._viewport(self._view, count)
        else:
            first, last = self._scroll_fractions()
        return model.visible_span(first, last, count, maximum=self._max_visible)

    # -- rendering ---------------------------------------------------------- #

    def set_view(self, view_id: str) -> str:
        """Show a different view. Presentation only — the manager is not touched."""
        self._guard.require("set_view")
        if view_id not in VIEW_IDS:
            raise ValueError(f"unknown view {view_id!r}; expected one of {VIEW_IDS}")
        if self._closed:
            return self._view
        self._view = view_id
        if self.var_view.get() != view_id:
            self.var_view.set(view_id)
        self._raise_view(view_id)
        self.refresh()
        return self._view

    def _raise_view(self, view_id: str) -> None:
        """Show *view_id*'s page and make it the only view in the Tab order.

        The three pages share one grid cell, so the two lowered ones stay
        mapped beneath the raised one. Left in the traversal they were two
        invisible Tab stops (v0.6.6 Phase 9); a keyboard already inside a
        lowered view follows to the one now shown.
        """
        hidden = [self.surface(other) for other in VIEW_IDS if other != view_id]
        try:
            focused = self.frame.focus_get()
        except (KeyError, tk.TclError):  # pragma: no cover - a foreign popdown
            focused = None
        self._pages[view_id].tkraise()
        for other in VIEW_IDS:
            self.surface(other).configure(
                takefocus=self._takefocus[other] if other == view_id else 0)
        if focused is not None and focused in hidden:
            self.surface(view_id).focus_set()

    def refresh(self) -> tuple[str, ...]:
        """Rebuild the active view from the manager, and ask for what is visible."""
        self._guard.require("refresh")
        if self._closed:
            return ()
        snapshot = self._manager.snapshot()
        self._order = snapshot.occurrence_ids
        self._sources = {entry.occurrence_id: entry.path for entry in snapshot.files}
        self._rendered_revision = snapshot.revision.value
        live = set(self._order)
        # A removed occurrence releases its image and its metadata here, which is
        # the only place either is dropped for that reason.
        self.cache.retain(self._order)
        self._facts = {key: value for key, value in self._facts.items() if key in live}
        if self._anchor not in live:
            self._anchor = None
        if self._cursor not in live:
            self._cursor = None

        self._render_rows(snapshot)
        self._rendered_selection = self._manager.selection
        self._paint_selection()
        self._rendered_span = self.visible_range()
        self.request_visible()
        self._consume()
        return self._order

    def apply_appearance(self, theme: dict | None) -> None:
        """Re-color the raw ``Canvas`` in place, and redraw its tiles.

        Every ``ttk``-styled widget above (the ``Radiobutton``\\ s, the
        ``Treeview``\\ s, the frames) already repainted itself the moment
        ``act.ui.appearance`` reconfigured the ``Compact.*`` styles the
        constructor named. The thumbnail canvas is classic Tk and its tile
        colors are baked into each ``create_rectangle``/``create_text`` call at
        draw time, so both need this explicit call.
        """
        self._guard.require("apply_appearance")
        self._theme = theme
        self._colors = (theme or {}).get("colors") or {}
        if self._closed:
            return
        appearance.style_tk_widget(self.canvas, theme, "field")
        self._render_tiles()

    def _render_rows(self, snapshot) -> None:
        if self._view == VIEW_THUMBNAILS:
            self._render_tiles()
            return
        tree = self.surface(self._view)
        try:
            tree.delete(*tree.get_children(""))
            for entry in snapshot.files:
                facts = self._facts.get(entry.occurrence_id) or model.path_facts(entry.path)
                values = (facts.columns if self._view == VIEW_DETAILS
                          else (str(entry.path),))
                tree.insert("", "end", iid=entry.occurrence_id, values=values)
        except tk.TclError:  # pragma: no cover - a destroyed widget
            return

    def _render_one(self, occurrence_id: str) -> None:
        """Update one row or tile in place, after its facts or preview arrived."""
        if self._view == VIEW_THUMBNAILS:
            self._render_tiles()
            return
        if self._view != VIEW_DETAILS:
            return
        facts = self._facts.get(occurrence_id)
        if facts is None:
            return
        try:
            self.details.item(occurrence_id, values=facts.columns)
        except tk.TclError:  # pragma: no cover - a destroyed widget
            pass

    def _tile_geometry(self) -> tuple[int, int, int]:
        cell = self._thumbnail_size + THUMBNAIL_PADDING * 2
        height = cell + THUMBNAIL_LABEL_HEIGHT
        try:
            width = max(1, int(self.canvas.winfo_width()))
        except tk.TclError:  # pragma: no cover - a destroyed widget
            width = cell
        return (max(1, width // cell), cell, height)

    def _render_tiles(self) -> None:
        columns, cell, cell_height = self._tile_geometry()
        try:
            self.canvas.delete("all")
        except tk.TclError:  # pragma: no cover - a destroyed widget
            return
        start, stop = self.visible_range()
        visible = self._order[start:stop]
        selected = set(self._manager.selection)
        painted: list[str] = []
        for offset, occurrence_id in enumerate(visible):
            index = start + offset
            row, column = divmod(index, columns)
            left = column * cell
            top = row * cell_height
            if occurrence_id in selected:
                self.canvas.create_rectangle(
                    left + 2, top + 2, left + cell - 2, top + cell_height - 2,
                    fill=self._colors.get("selection", "#cde3f7"),
                    outline=self._colors.get("accent", "#3b7dd8"),
                    tags=("tile", occurrence_id))
                painted.append(occurrence_id)
            self.canvas.create_image(
                left + cell // 2, top + cell // 2,
                image=self.tile_image(occurrence_id),
                tags=("tile", occurrence_id))
            source = self._sources.get(occurrence_id)
            if source is not None:
                self.canvas.create_text(
                    left + cell // 2, top + cell_height - THUMBNAIL_LABEL_HEIGHT // 2,
                    text=source.name, width=cell - 6, tags=("tile", occurrence_id),
                    fill=self._colors.get("text", "black"))
        self._tiles = tuple(visible)
        self._tile_selection = tuple(painted)
        rows = math.ceil(len(self._order) / columns) if self._order else 0
        self.canvas.configure(
            scrollregion=(0, 0, columns * cell, max(1, rows * cell_height)))

    def _tile_at(self, x: float, y: float) -> str | None:
        columns, cell, cell_height = self._tile_geometry()
        if x < 0 or y < 0:
            return None
        column, row = int(x // cell), int(y // cell_height)
        if column >= columns:
            return None
        index = row * columns + column
        if 0 <= index < len(self._order):
            return self._order[index]
        return None

    def _paint_selection(self) -> None:
        # v0.8.2 Checkpoint 6: one set, not one per row (Select All on 5,000 images spent 0.27 s here on Tk).
        chosen = set(self._manager.selection)
        selected = tuple(o for o in self._order if o in chosen)
        if self._view == VIEW_THUMBNAILS:
            self._render_tiles()
            return
        widget = self.surface(self._view)
        try:
            widget.selection_set(selected)
        except tk.TclError:  # pragma: no cover - a destroyed widget
            pass

    # -- selection ---------------------------------------------------------- #

    def click(self, occurrence_id: str, modifier: str = model.SELECT_REPLACE):
        """The one selection entry point every binding in every view goes through."""
        self._guard.require("click")
        if self._closed or self._locked:
            return self._manager.selection
        selection, anchor = model.resolve_selection(
            self._order, self._manager.selection, self._anchor, occurrence_id, modifier)
        self._anchor = anchor
        if occurrence_id in set(self._order):
            self._cursor = occurrence_id
        return self._commit_selection(selection)

    def key(self, action: str):
        """Keyboard navigation and selection, identical in all three views."""
        self._guard.require("key")
        if self._closed or self._locked:
            return self._manager.selection
        selection, anchor, cursor = model.resolve_key(
            self._order, self._manager.selection, self._anchor, self._cursor, action)
        self._anchor, self._cursor = anchor, cursor
        return self._commit_selection(selection)

    def _commit_selection(self, selection):
        """The manager records it; the widget only shows it."""
        applied = self._manager.select(selection)
        self._rendered_selection = applied
        self._paint_selection()
        if self._on_selection_change is not None:
            self._on_selection_change(applied)
        return applied

    def set_locked(self, locked: bool) -> None:
        """Lock selection while a resize runs. Switching view stays available.

        Looking is not mutating: a view switch reads the manager and changes
        nothing, so blinding the user during a run would buy no safety.
        """
        self._guard.require("set_locked")
        self._locked = bool(locked)
        # The row views also *look* locked, so a click that does nothing is not
        # mistaken for a click that failed.
        flag = "disabled" if self._locked else "!disabled"
        for widget in (self.details, self.simple):
            try:
                widget.state([flag])
            except tk.TclError:  # pragma: no cover - a destroyed widget
                pass

    # -- the decoder, and the one pump -------------------------------------- #

    def notify_scrolled(self) -> bool:
        """The viewport moved: hydrate whatever is now on screen.

        Before this existed, ``request_visible()`` was reachable only from
        ``refresh()`` — construction, a view switch, or a manager *revision*
        change. Scrolling is none of those, so the visible span was computed once
        and never again: with 34 images the first screenful hydrated and every row
        below it kept its ``…`` for good, and the thumbnail canvas showed blank
        space because ``_render_tiles`` paints only the visible span while sizing
        ``scrollregion`` for every row.

        Cheap on the common path. The span is compared against the last one
        rendered and an unchanged span returns immediately, so the many
        ``yscrollcommand`` callbacks a single drag produces cost one tuple compare
        each. Already-decoded occurrences are skipped by ``request_visible``
        itself, so hydration stays lazy and nothing is decoded twice.

        Returns True when this call actually did something.
        """
        if self._closed or not self._order:
            return False
        # Re-entrancy: repainting tiles reconfigures ``scrollregion``, which fires
        # ``yscrollcommand`` again. Without this guard that is an endless loop.
        if self._scrolling:
            return False
        span = self.visible_range()
        if span == self._rendered_span:
            return False
        self._scrolling = True
        try:
            self._rendered_span = span
            if self._view == VIEW_THUMBNAILS:
                self._render_tiles()
            self.request_visible()
            self._consume()
        finally:
            self._scrolling = False
        return True

    def request_visible(self) -> tuple[str, ...]:
        """Ask the decoder for whatever the visible span still needs, and no more."""
        if self._closed or not self._order:
            return ()
        start, stop = self.visible_range()
        want_image = self._view == VIEW_THUMBNAILS
        wanted = []
        for occurrence_id in self._order[start:stop]:
            if occurrence_id in self._inflight:
                continue
            facts = self._facts.get(occurrence_id)
            if want_image:
                if facts is not None and self.cache.peek(occurrence_id) is not None:
                    continue
            elif facts is not None:
                continue
            source = self._sources.get(occurrence_id)
            if source is None:  # pragma: no cover - order and sources move together
                continue
            wanted.append(model.PreviewRequest(
                occurrence_id, source, self._rendered_revision, want_image,
                self._thumbnail_size))
        if not wanted:
            return ()
        self._inflight.update(request.occurrence_id for request in wanted)
        self._workers = [worker for worker in self._workers if worker.is_alive()]
        started = self._runner(tuple(wanted), self._results.put)
        if isinstance(started, threading.Thread):
            self._workers.append(started)
        return tuple(request.occurrence_id for request in wanted)

    def drain(self) -> int:
        """Consume finished previews and follow the manager. Runs on the panel's pump.

        Registered once with ``add_drain``; it schedules nothing and owns no
        callback, so the panel still has exactly one ``after`` chain.
        """
        if self._closed:
            return 0
        applied = self._consume()
        self._sync_if_stale()
        return applied

    def _consume(self) -> int:
        applied = 0
        while True:
            try:
                result = self._results.get_nowait()
            except queue.Empty:
                break
            self._inflight.discard(result.occurrence_id)
            if self._accept(result):
                applied += 1
        return applied

    def _accept(self, result: model.PreviewResult) -> bool:
        """Take one result, or drop it inertly if the world moved on.

        Three ways a result is late: its occurrence was removed, the manager
        moved to a newer revision while it was decoding, or the browser closed.
        None of them is an error and none of them loses anything permanently —
        the next refresh asks again for whatever is still visible.
        """
        if self._closed:
            return False
        if result.occurrence_id not in set(self._order):
            return False
        if result.revision != self._rendered_revision:
            return False
        self._facts[result.occurrence_id] = result.facts
        if result.image_data is not None:
            try:
                image = tk.PhotoImage(data=result.image_data, master=self.frame)
            except tk.TclError:  # pragma: no cover - a destroyed interpreter
                image = None
            if image is not None:
                self.cache.put(result.occurrence_id, image)
        self._render_one(result.occurrence_id)
        return True

    def _sync_if_stale(self) -> bool:
        """Follow the manager without reaching into the shared adapter.

        Every mutation the importer offers — Remove, Clear, Move Up, Move Down,
        a committed import — advances the manager's revision, and every
        selection change shows in ``manager.selection``. Comparing those two on
        the tick this browser already rides keeps the projection honest without
        a second callback chain and without monkey-patching a private hook.
        """
        revision = self._manager.revision.value
        if revision != self._rendered_revision:
            self.refresh()
            return True
        selection = self._manager.selection
        if selection != self._rendered_selection:
            self._rendered_selection = selection
            self._paint_selection()
            return True
        return False

    # -- teardown ----------------------------------------------------------- #

    def close(self) -> None:
        """Release every image, drop the drain, and make later results inert.

        Idempotent. Afterwards the cache is empty, the placeholder is released,
        the pump no longer calls back into here, and no decoder thread is still
        running: each is joined within a bounded timeout, the way the import
        coordinator joins its own worker. A batch is capped at
        :data:`MAX_VISIBLE_ITEMS`, so the wait is short and finite.
        """
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        self._pump.remove_drain(self.drain)
        workers, self._workers = self._workers, []
        for worker in workers:
            worker.join(sp.close_budget(WORKER_JOIN_TIMEOUT))  # v0.8.x P5-I-R3: the orderly end's one deadline
        try:
            self.canvas.delete("all")
        except tk.TclError:  # pragma: no cover - already destroyed
            pass
        self.cache.clear()
        self.placeholder = None
        self._facts.clear()
        self._inflight.clear()
        self._tiles = ()
        self._tile_selection = ()
        self._rendered_span = None
        self._on_selection_change = None
        while True:
            try:
                self._results.get_nowait()
            except queue.Empty:
                break

    def _scroll_fractions(self) -> tuple[float, float]:
        """What the active widget says it is showing, as (first, last) fractions.

        An unmapped widget has no real viewport — Tk answers from a size it has
        not been given yet, which is neither "everything" nor anything useful.
        Saying "assume it is all visible" is the honest answer there, and it is
        safe precisely because :func:`visible_span` caps the result at
        :data:`MAX_VISIBLE_ITEMS`.
        """
        widget = self.surface(self._view)
        try:
            if not widget.winfo_ismapped():
                return (0.0, 1.0)
            first, last = widget.yview()
        except (tk.TclError, ValueError):  # pragma: no cover - a destroyed widget
            return (0.0, 1.0)
        return (float(first), float(last))

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"CoverBrowser(view={self._view}, count={len(self._order)}, "
                f"cached={self.cache.size}, closed={self._closed})")
