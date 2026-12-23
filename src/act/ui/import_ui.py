"""The Tk adapters of importing: the file list, its options, the scan's status, and the one that composes them
(v0.9.0 P05-F; out of ``job_ui``).

Every decision these controls render was already made somewhere else:

===========================  =========================================================
Question                     Who answers it
===========================  =========================================================
What is in the list?         :class:`~act.core.importing.importing.ImportedFileManager`
What may be added?           :func:`~act.core.importing.importing.scan_roots` / ``validate_direct_files``
When may a scan start?       :class:`~act.core.importing.import_coordination.ImportCoordinator`
When is it polled?           :class:`~act.core.importing.import_coordination.ImportPoller`, on the caller's pump
What does it look like?      the appearance bundle, through :func:`act.ui.widgets.style_name`
===========================  =========================================================

Nothing above is reimplemented here, and nothing here knows a job: a run's controls are :mod:`act.ui.job_ui`, and the
two sides meet only in the panel that composes them. The TTS, Converter and Cover Image panels use the whole
:class:`ImportAdapter`; the MP3 Tool, the Maker and the Metadata Editor, whose files belong to Books, use
:class:`ImportStatusBar` alone.

Composition, not inheritance
---------------------------
Every class here *owns* a ``frame`` rather than *being* one, every decision a tool must make arrives as a callback, and
nothing is abstract: a panel builds what it wants and hands these components a parent widget. Every method that reaches
Tk opens with :meth:`~act.ui.main_thread.MainThreadGuard.require`.

Light/Dark: :meth:`ImportedFileList.apply_appearance` re-colours the classic ``Listbox`` after a toggle, the one thing a
``ttk.Style`` change cannot reach. The list's keyboard contract is :func:`act.ui.widgets.bind_list_shortcuts`.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from tkinter import ttk

from act.core.importing.import_coordination import (
    ImportCoordinator,
    ImportOutcome,
    ImportPoller,
    OutcomeStatus,
    StartOutcome,
    TERMINAL_STATUSES,
)
from act.core.importing.importing import (
    IdFactory,
    ImportedFileManager,
    ImportOptions,
    ImportRoot,
    RootKind,
    ScanRequest,
    SupportedTypeCatalog,
)
from act.ui import appearance, widgets
from act.ui.main_thread import MainThreadGuard, MainThreadPump, UiContractError

__all__ = [
    "ImportedFileList",
    "ImportOptionsBar",
    "ImportStatusBar",
    "ImportAdapter",
    "ask_files",
    "ask_folder",
    "import_choice_accepted",
]

#: How many follow-up outcomes one user action may resolve to before the adapter stops
#: chasing them. A confirmation resolves to a commit, and that is the end of it; the
#: bound exists so a future coordinator change can never turn this into a spin.
_MAX_OUTCOME_FOLLOW_UPS = 4

#: Distinguishes "the caller passed nothing" from "the caller passed ``None``", which
#: for ``home`` are genuinely different requests — the same sentinel the coordinator
#: uses, for the same reason.
_UNSET = object()


# --------------------------------------------------------------------------- #
# The imported-file list
# --------------------------------------------------------------------------- #


class ImportedFileList:
    """An extended-selection list over an :class:`ImportedFileManager`.

    The manager owns the order, the occurrences and the selection; this owns pixels.
    Every action delegates — :meth:`move_up` is ``manager.move_selected_up()`` and
    nothing else — and every rebuild restores the selection **by occurrence ID**, so a
    row that moved is still the row that is selected and two deliberate duplicates of
    the same path stay two independently selectable rows.
    """

    __slots__ = (
        "_guard", "_manager", "_theme", "_closed", "_locked", "_order",
        "_on_add_files", "_on_add_folder", "_on_selection_change",
        "frame", "listbox", "scrollbar", "count_label", "buttons",
    )

    #: Action key -> button text, in the order §6.15 lists them.
    ACTIONS = (
        ("add_files", "Add Files…"),
        ("add_folder", "Add Folder…"),
        ("move_up", "Move Up"),
        ("move_down", "Move Down"),
        ("remove", "Remove"),
        # Decision 14A corrects the *visible wording* only. The action key stays
        # "clear", as do ImportedFileList.clear(), ImportedFileManager.clear() and
        # button_states()["clear"] — every existing caller and test reaches this
        # control by that key, so a label fix must not become an API rename.
        ("clear", "Clear All"),
    )

    def __init__(
        self,
        parent: object,
        manager: ImportedFileManager,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        height: int = 10,
        on_add_files: Callable[[], object] | None = None,
        on_add_folder: Callable[[], object] | None = None,
        on_selection_change: Callable[[tuple[str, ...]], object] | None = None,
    ) -> None:
        if not isinstance(manager, ImportedFileManager):
            raise UiContractError(
                f"manager must be an ImportedFileManager, got {type(manager).__name__}")
        self._guard = MainThreadGuard(thread_id)
        self._manager = manager
        self._theme = theme
        self._closed = False
        self._locked = False
        self._order: tuple[str, ...] = ()
        self._on_add_files = on_add_files
        self._on_add_folder = on_add_folder
        self._on_selection_change = on_selection_change

        self.frame = ttk.Frame(parent, style=widgets.style_name(theme, "card"))
        self.count_label = ttk.Label(
            self.frame, text=_count_text(0, 0), style=widgets.style_name(theme, "secondary_label"))
        self.count_label.grid(row=0, column=0, columnspan=2, sticky="w")

        self.listbox = tk.Listbox(
            self.frame, selectmode="extended", exportselection=False,
            height=max(1, int(height)), activestyle="none")
        appearance.style_tk_widget(self.listbox, theme, "list")
        self.listbox.grid(row=1, column=0, sticky="nsew")

        self.scrollbar = ttk.Scrollbar(
            self.frame, orient="vertical", command=self.listbox.yview,
            style=widgets.style_name(theme, "vscrollbar"))
        self.scrollbar.grid(row=1, column=1, sticky="ns")
        self.listbox.configure(yscrollcommand=self.scrollbar.set)

        actions = ttk.Frame(self.frame, style=widgets.style_name(theme, "card"))
        actions.grid(row=2, column=0, columnspan=2, sticky="w")
        handlers = {
            "add_files": self.add_files,
            "add_folder": self.add_folder,
            "move_up": self.move_up,
            "move_down": self.move_down,
            "remove": self.remove_selected,
            "clear": self.clear,
        }
        self.buttons: dict[str, ttk.Button] = {}
        for column, (key, label) in enumerate(self.ACTIONS):
            button = ttk.Button(
                actions, text=label, command=handlers[key],
                style=widgets.action_style(theme, key))
            button.grid(row=0, column=column, padx=(0 if column == 0 else 6, 0))
            self.buttons[key] = button

        self.frame.rowconfigure(1, weight=1)
        self.frame.columnconfigure(0, weight=1)
        self.listbox.bind(
            "<<ListboxSelect>>", lambda _event: self.sync_selection(), add="+")
        widgets.bind_list_shortcuts(
            self.listbox, on_select_all=self.select_all, on_move_up=self.move_up,
            on_move_down=self.move_down, on_remove=self.remove_selected)
        self.refresh()

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def manager(self) -> ImportedFileManager:
        return self._manager

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def locked(self) -> bool:
        return self._locked

    @property
    def order(self) -> tuple[str, ...]:
        """The occurrence IDs currently on screen, top to bottom."""
        return self._order

    @property
    def count(self) -> int:
        return self._manager.count

    @property
    def selected_count(self) -> int:
        return len(self.selection)

    @property
    def selection(self) -> tuple[str, ...]:
        """The selected occurrence IDs, in list order — never indices, never paths."""
        if self._closed or not widgets.alive(self.listbox):
            return ()
        try:
            indices = self.listbox.curselection()
        except tk.TclError:
            return ()
        return tuple(
            self._order[index] for index in indices if 0 <= index < len(self._order))

    def rows(self) -> tuple[str, ...]:
        """The row text currently on screen. Reads the widget, so: main thread."""
        self._guard.require("rows")
        if self._closed or not widgets.alive(self.listbox):
            return ()
        try:
            return tuple(self.listbox.get(0, "end"))
        except tk.TclError:
            return ()

    def button_states(self) -> Mapping[str, bool]:
        """Action key -> enabled. Derived, so the buttons cannot drift from the list."""
        self._guard.require("button_states")
        count = self._manager.count
        # v0.8.2 Checkpoint 6: one set, not one per row -- rebuilt per row it made Select All quadratic (0.75 s at
        # 5,000 imported files).
        selected = set(self.selection)
        indices = tuple(
            index for index, occurrence in enumerate(self._order)
            if occurrence in selected)
        usable = not self._locked and not self._closed
        return {
            "add_files": usable and self._on_add_files is not None,
            "add_folder": usable and self._on_add_folder is not None,
            "move_up": usable and bool(indices) and min(indices) > 0,
            "move_down": usable and bool(indices) and max(indices) < count - 1,
            "remove": usable and bool(indices),
            "clear": usable and count > 0,
        }

    # -- rendering --------------------------------------------------------- #

    def refresh(self, selection: Iterable[str] | None = None) -> tuple[str, ...]:
        """Rebuild every row from the manager and restore the selection by ID."""
        self._guard.require("refresh")
        if self._closed or not widgets.alive(self.listbox):
            return ()
        snapshot = self._manager.snapshot()
        wanted = tuple(self._manager.selection if selection is None else selection)
        self._order = snapshot.occurrence_ids
        try:
            self.listbox.delete(0, "end")
            rows = [_row_text(position, imported) for position, imported in enumerate(snapshot.files, start=1)]
            if rows:
                self.listbox.insert("end", *rows)  # one Tk call for the whole list (v0.8.2 Checkpoint 6)
        except tk.TclError:
            return ()
        restored = self._apply_selection(wanted)
        self._render_count()
        self.apply_button_states()
        return restored

    def select(self, occurrence_ids: Iterable[str]) -> tuple[str, ...]:
        """Select exactly these occurrences, in both the manager and the widget."""
        self._guard.require("select")
        if self._closed:
            return ()
        restored = self._apply_selection(tuple(occurrence_ids))
        self._render_count()
        self.apply_button_states()
        return restored

    def clear_selection(self) -> None:
        self._guard.require("clear_selection")
        self.select(())

    def select_all(self) -> tuple[str, ...]:
        """Select every row. The keyboard contract's Ctrl/Cmd+A, and reusable directly."""
        self._guard.require("select_all")
        selected = self.select(self._order)
        self._notify(selected)
        return selected

    def sync_selection(self) -> tuple[str, ...]:
        """Adopt whatever the widget is showing as selected.

        This is what the ``<<ListboxSelect>>`` binding calls, and it is public because
        that is the one path a click or an arrow key travels: Tk changes the widget,
        and the manager has to follow. Keeping it named means the behaviour can be
        driven in a test without simulating a mouse.
        """
        self._guard.require("sync_selection")
        if self._closed:
            return ()
        selected = self.selection
        self._manager.select(selected)
        self._render_count()
        self.apply_button_states()
        self._notify(selected)
        return selected

    def apply_button_states(self) -> Mapping[str, bool]:
        self._guard.require("apply_button_states")
        states = self.button_states()
        for key, enabled in states.items():
            widgets.enable(self.buttons.get(key), enabled)
        return states

    def set_locked(self, locked: bool) -> None:
        """Lock the whole component as one unit, the way §6.11 locks inputs."""
        self._guard.require("set_locked")
        self._locked = bool(locked)
        if self._closed:
            return
        wanted = "disabled" if self._locked else "normal"
        try:
            showing = str(self.listbox.cget("state"))
        except tk.TclError:
            showing = None
        if showing != wanted:
            # v0.8.2 Checkpoint 4: only a real change reaches Tk. Reconfiguring a Listbox re-measures every row (about
            # 40 ms at 5,000 imported files), and the lock matrix re-applies an unchanged lock on every render.
            widgets.configure(self.listbox, state=wanted)
        self.apply_button_states()

    def focus(self) -> None:
        self._guard.require("focus")
        if self._closed or not widgets.alive(self.listbox):
            return
        try:
            self.listbox.focus_set()
        except tk.TclError:
            pass

    def apply_appearance(self, theme: Mapping[str, object] | None) -> None:
        """Re-color the raw ``Listbox`` in place after an appearance change.

        The buttons and the count label are ``ttk``, so a style-name mutation already
        repaints them; the ``Listbox`` is classic Tk and needs this one explicit call.
        """
        self._guard.require("apply_appearance")
        self._theme = theme
        if self._closed:
            return
        appearance.style_tk_widget(self.listbox, theme, "list")

    # -- actions ----------------------------------------------------------- #

    def add_files(self) -> None:
        self._guard.require("add_files")
        if self._closed or self._locked or self._on_add_files is None:
            return
        self._on_add_files()

    def add_folder(self) -> None:
        self._guard.require("add_folder")
        if self._closed or self._locked or self._on_add_folder is None:
            return
        self._on_add_folder()

    def move_up(self) -> tuple[str, ...]:
        return self._mutate("move_up", self._manager.move_selected_up)

    def move_down(self) -> tuple[str, ...]:
        return self._mutate("move_down", self._manager.move_selected_down)

    def remove_selected(self) -> tuple[str, ...]:
        return self._mutate("remove_selected", self._manager.remove_selected)

    def clear(self) -> tuple[str, ...]:
        return self._mutate("clear", self._manager.clear)

    def close(self) -> None:
        """Stop responding. Idempotent, and safe after the widgets are destroyed."""
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        if widgets.alive(self.listbox):
            try:
                self.listbox.unbind("<<ListboxSelect>>")
            except tk.TclError:
                pass
        self._on_add_files = None
        self._on_add_folder = None
        self._on_selection_change = None

    # -- internals --------------------------------------------------------- #

    def _mutate(self, action: str, operation: Callable[[], object]) -> tuple[str, ...]:
        self._guard.require(action)
        if self._closed or self._locked:
            return self.selection
        result = operation()
        restored = self.refresh(getattr(result, "selection", None))
        self._notify(restored)
        return restored

    def _apply_selection(self, wanted: Sequence[str]) -> tuple[str, ...]:
        present = set(self._order)
        keep = tuple(occurrence for occurrence in wanted if occurrence in present)
        self._manager.select(keep)
        if not widgets.alive(self.listbox):
            return keep
        chosen = set(keep)
        try:
            self.listbox.selection_clear(0, "end")
            # v0.8.2 Checkpoint 6: one set (not one per row), and one Tk call per run of adjacent selected rows.
            first = None
            for index, occurrence in enumerate(self._order):
                if occurrence in chosen:
                    if first is None:
                        first = index
                elif first is not None:
                    self.listbox.selection_set(first, index - 1)
                    first = None
            if first is not None:
                self.listbox.selection_set(first, len(self._order) - 1)
        except tk.TclError:
            return keep
        return keep

    def _notify(self, selected: tuple[str, ...]) -> None:
        if self._on_selection_change is not None:
            self._on_selection_change(selected)

    def _render_count(self) -> None:
        widgets.configure(self.count_label,
                   text=_count_text(self._manager.count, len(self.selection)))

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"ImportedFileList(count={self._manager.count}, "
                f"selected={self.selected_count}, locked={self._locked})")


def _row_text(position: int, imported: object) -> str:
    """One row. The relative path when there is one, so mirrored roots read clearly."""
    relative = getattr(imported, "relative_path", None)
    label = str(relative) if relative is not None else getattr(imported, "path").name
    return f"{position}. {label}"


def _count_text(count: int, selected: int) -> str:
    noun = "file" if count == 1 else "files"
    if selected:
        return f"{count:,} {noun} imported — {selected:,} selected"
    return f"{count:,} {noun} imported"


# --------------------------------------------------------------------------- #
# Import options
# --------------------------------------------------------------------------- #


class ImportOptionsBar:
    """Supported-type checkboxes plus the three frozen per-import options.

    The catalog is supplied by the adopting tool, never invented here: §6.2 is explicit
    that the shared layer contains no universal media list. Every supplied type starts
    selected, any combination is representable including none, and
    :meth:`options` captures the Tk variables into a frozen
    :class:`~act.core.importing.importing.ImportOptions` **on the main thread** so a worker only
    ever sees immutable values.
    """

    __slots__ = (
        "_guard", "_catalog", "_theme", "_closed", "_locked", "_on_change",
        "frame", "type_vars", "type_buttons", "var_hidden", "var_duplicates",
        "check_hidden", "check_duplicates", "var_subfolders", "check_subfolders",
    )

    def __init__(
        self,
        parent: object,
        catalog: SupportedTypeCatalog,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        include_hidden_folders: bool = False,
        allow_duplicate_files: bool = False,
        include_subfolders: bool = True,
        on_change: Callable[[ImportOptions], object] | None = None,
    ) -> None:
        if not isinstance(catalog, SupportedTypeCatalog):
            raise UiContractError(
                f"catalog must be a SupportedTypeCatalog, got {type(catalog).__name__}")
        self._guard = MainThreadGuard(thread_id)
        self._catalog = catalog
        self._theme = theme
        self._closed = False
        self._locked = False
        self._on_change = on_change

        self.frame = ttk.Frame(parent, style=widgets.style_name(theme, "card"))
        selected = set(catalog.default_selection())
        self.type_vars: dict[str, tk.BooleanVar] = {}
        self.type_buttons: dict[str, ttk.Checkbutton] = {}
        for column, supported in enumerate(catalog.types):
            variable = tk.BooleanVar(master=self.frame,
                                     value=supported.type_id in selected)
            button = ttk.Checkbutton(
                self.frame, text=supported.label, variable=variable,
                command=self._changed, style=widgets.style_name(theme, "checkbutton"))
            button.grid(row=0, column=column, sticky="w", padx=(0 if column == 0 else 10, 0))
            self.type_vars[supported.type_id] = variable
            self.type_buttons[supported.type_id] = button

        self.var_hidden = tk.BooleanVar(master=self.frame, value=bool(include_hidden_folders))
        self.check_hidden = ttk.Checkbutton(
            self.frame, text="Include hidden folders", variable=self.var_hidden,
            command=self._changed, style=widgets.style_name(theme, "checkbutton"))
        self.check_hidden.grid(row=1, column=0, columnspan=max(1, len(catalog.types)),
                               sticky="w", pady=(6, 0))

        self.var_duplicates = tk.BooleanVar(master=self.frame,
                                            value=bool(allow_duplicate_files))
        self.check_duplicates = ttk.Checkbutton(
            self.frame, text="Allow duplicate files", variable=self.var_duplicates,
            command=self._changed, style=widgets.style_name(theme, "checkbutton"))
        self.check_duplicates.grid(row=2, column=0, columnspan=max(1, len(catalog.types)),
                                   sticky="w")

        # Appended below the existing options rather than inserted among them, so
        # no existing widget's grid position moves. Adopting panels arrange their
        # own layout; this bar only guarantees the control exists and freezes.
        self.var_subfolders = tk.BooleanVar(master=self.frame,
                                            value=bool(include_subfolders))
        self.check_subfolders = ttk.Checkbutton(
            self.frame, text="Include subfolders", variable=self.var_subfolders,
            command=self._changed, style=widgets.style_name(theme, "checkbutton"))
        self.check_subfolders.grid(row=3, column=0, columnspan=max(1, len(catalog.types)),
                                   sticky="w")

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def catalog(self) -> SupportedTypeCatalog:
        return self._catalog

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def locked(self) -> bool:
        return self._locked

    def selected_type_ids(self) -> frozenset[str]:
        self._guard.require("selected_type_ids")
        return frozenset(
            type_id for type_id, variable in self.type_vars.items()
            if _read_bool(variable))

    def options(self) -> ImportOptions:
        """Freeze the current widget values. Main thread only, by construction."""
        self._guard.require("options")
        return ImportOptions(
            selected_type_ids=self.selected_type_ids(),
            include_hidden_folders=_read_bool(self.var_hidden),
            allow_duplicate_files=_read_bool(self.var_duplicates),
            include_subfolders=_read_bool(self.var_subfolders),
        )

    # -- writing ----------------------------------------------------------- #

    def set_types(self, type_ids: Iterable[str]) -> frozenset[str]:
        self._guard.require("set_types")
        wanted = set(type_ids)
        for type_id, variable in self.type_vars.items():
            _write_bool(variable, type_id in wanted)
        return self.selected_type_ids()

    def set_include_hidden(self, value: bool) -> None:
        self._guard.require("set_include_hidden")
        _write_bool(self.var_hidden, bool(value))

    def set_allow_duplicates(self, value: bool) -> None:
        self._guard.require("set_allow_duplicates")
        _write_bool(self.var_duplicates, bool(value))

    def set_include_subfolders(self, value: bool) -> None:
        self._guard.require("set_include_subfolders")
        _write_bool(self.var_subfolders, bool(value))

    def set_locked(self, locked: bool) -> None:
        self._guard.require("set_locked")
        self._locked = bool(locked)
        if self._closed:
            return
        for button in (*self.type_buttons.values(), self.check_hidden,
                       self.check_duplicates, self.check_subfolders):
            widgets.enable(button, not self._locked)

    def close(self) -> None:
        self._guard.require("close")
        self._closed = True
        self._on_change = None

    # -- internals --------------------------------------------------------- #

    def _changed(self) -> None:
        if self._closed or self._on_change is None:
            return
        self._on_change(self.options())

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"ImportOptionsBar(types={len(self.type_vars)}, locked={self._locked})"


def _read_bool(variable: tk.BooleanVar) -> bool:
    try:
        return bool(variable.get())
    except tk.TclError:
        return False


def _write_bool(variable: tk.BooleanVar, value: bool) -> None:
    try:
        variable.set(bool(value))
    except tk.TclError:
        pass


# --------------------------------------------------------------------------- #
# Import status and Cancel Import
# --------------------------------------------------------------------------- #


class ImportStatusBar:
    """Live import status, the discovered count, and a *separate* Cancel Import.

    §6.7 is emphatic that this button controls the scan and only the scan. There is
    nothing here that could reach a processing job: the callback is supplied by the
    import adapter, which wires it to
    :meth:`~act.core.importing.import_coordination.ImportCoordinator.request_cancel` and to
    nothing else.
    """

    __slots__ = ("_guard", "_theme", "_closed", "_on_cancel", "_count",
                 "frame", "var_status", "label", "button_cancel")

    IDLE_TEXT = "No import running."
    CANCELLING_TEXT = "Cancelling the import…"

    def __init__(
        self,
        parent: object,
        *,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        on_cancel: Callable[[], object] | None = None,
    ) -> None:
        self._guard = MainThreadGuard(thread_id)
        self._theme = theme
        self._closed = False
        self._on_cancel = on_cancel
        self._count = 0

        self.frame = ttk.Frame(parent, style=widgets.style_name(theme, "card"))
        self.var_status = tk.StringVar(master=self.frame, value=self.IDLE_TEXT)
        self.label = ttk.Label(self.frame, textvariable=self.var_status,
                               style=widgets.style_name(theme, "secondary_label"))
        self.label.grid(row=0, column=0, sticky="w")
        self.button_cancel = ttk.Button(
            self.frame, text="Cancel Import", command=self.cancel,
            style=widgets.action_style(theme, "cancel_import"))
        self.button_cancel.grid(row=0, column=1, padx=(10, 0))
        self.frame.columnconfigure(0, weight=1)
        widgets.enable(self.button_cancel, False)

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def discovered_count(self) -> int:
        return self._count

    @property
    def text(self) -> str:
        try:
            return str(self.var_status.get())
        except tk.TclError:
            return ""

    @property
    def cancel_enabled(self) -> bool:
        if not widgets.alive(self.button_cancel):
            return False
        try:
            return "disabled" not in self.button_cancel.state()
        except tk.TclError:
            return False

    def set_message(self, message: str) -> None:
        self._guard.require("set_message")
        if self._closed:
            return
        try:
            self.var_status.set(str(message))
        except tk.TclError:
            pass

    def set_idle(self, message: str = "") -> None:
        self._guard.require("set_idle")
        self._count = 0
        self.set_message(message or self.IDLE_TEXT)
        self.set_cancel_enabled(False)

    def set_scanning(self, discovered: int) -> None:
        """The live count: compatible candidates found so far, never an estimate."""
        self._guard.require("set_scanning")
        self._count = max(0, int(discovered))
        noun = "file" if self._count == 1 else "files"
        self.set_message(f"Scanning… {self._count:,} {noun} found")
        self.set_cancel_enabled(True)

    def set_cancelling(self) -> None:
        self._guard.require("set_cancelling")
        self.set_message(self.CANCELLING_TEXT)
        self.set_cancel_enabled(False)

    def set_cancel_enabled(self, enabled: bool) -> None:
        self._guard.require("set_cancel_enabled")
        widgets.enable(self.button_cancel, bool(enabled) and not self._closed)

    def set_locked(self, locked: bool) -> None:
        # The import status is a report, not an input: a running *job* does not disable
        # it, and Cancel Import stays governed by whether an import is actually running.
        self._guard.require("set_locked")

    def cancel(self) -> None:
        self._guard.require("cancel")
        if self._closed or self._on_cancel is None:
            return
        self._on_cancel()

    def close(self) -> None:
        self._guard.require("close")
        self._closed = True
        self._on_cancel = None
        widgets.enable(self.button_cancel, False)

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return f"ImportStatusBar(count={self._count}, closed={self._closed})"


# --------------------------------------------------------------------------- #
# The imported-file adapter
# --------------------------------------------------------------------------- #


class ImportAdapter:
    """One compositional adapter for the whole imported-file side of §6.15.

    It owns three components (list, options, status), composes one
    :class:`~act.core.importing.import_coordination.ImportCoordinator` and one
    :class:`~act.core.importing.import_coordination.ImportPoller`, and rides the caller's
    :class:`MainThreadPump`. Everything the user can decide arrives as a main-thread
    callback:

    * ``choose_files`` / ``choose_folder`` open the dialogs, and are called on the main
      thread before any worker exists;
    * ``confirm_broad_root`` is handed straight to the coordinator, which calls it
      *before* creating a thread and refuses the scan if it says no;
    * ``confirm_large_result`` answers Plan 2's captured threshold after the scan has
      completed and before anything is committed.

    A missing confirmer fails closed. An import that would need a decision nobody wired
    up is declined and says so, rather than being taken silently.
    """

    __slots__ = (
        "_guard", "_pump", "_catalog", "_effective_config", "_clock", "_ids",
        "_manager", "_coordinator", "_poller", "_choose_files", "_choose_folder",
        "_confirm_large", "_on_outcome", "_closed", "_reason",
        "frame", "list", "options", "status",
    )

    def __init__(
        self,
        parent: object,
        *,
        catalog: SupportedTypeCatalog,
        effective_config: object,
        pump: MainThreadPump,
        manager: ImportedFileManager | None = None,
        coordinator: ImportCoordinator | None = None,
        theme: Mapping[str, object] | None = None,
        thread_id: int | None = None,
        clock: Callable[[], float] | None = None,
        id_factory: IdFactory | None = None,
        choose_files: Callable[[], Iterable[object]] | None = None,
        choose_folder: Callable[[], Iterable[object]] | None = None,
        confirm_broad_root: Callable[[tuple[Path, ...]], bool] | None = None,
        confirm_large_result: Callable[[ImportOutcome], bool] | None = None,
        on_outcome: Callable[[ImportOutcome], object] | None = None,
        home: object = _UNSET,
        list_height: int = 10,
    ) -> None:
        if not isinstance(pump, MainThreadPump):
            raise UiContractError(f"pump must be a MainThreadPump, got {type(pump).__name__}")
        self._guard = MainThreadGuard(thread_id)
        self._pump = pump
        self._catalog = catalog
        self._effective_config = effective_config
        self._clock = (lambda: 0.0) if clock is None else clock
        self._ids = IdFactory() if id_factory is None else id_factory
        self._choose_files = choose_files
        self._choose_folder = choose_folder
        self._confirm_large = confirm_large_result
        self._on_outcome = on_outcome
        self._closed = False
        # Why the *adapter* refused, when that is more informative than the coordinator's
        # own "nothing was added" — a decline nobody chose should say so.
        self._reason = ""

        if coordinator is None:
            self._manager = ImportedFileManager() if manager is None else manager
            extra = {} if home is _UNSET else {"home": home}
            self._coordinator = ImportCoordinator(
                self._manager,
                clock=self._clock,
                confirm_broad_root=confirm_broad_root,
                **extra,
            )
        else:
            if manager is None:
                raise UiContractError(
                    "a supplied coordinator must arrive with the manager it commits to; "
                    "the adapter renders that list and never reaches inside for it")
            self._manager = manager
            self._coordinator = coordinator

        self.frame = ttk.Frame(parent, style=widgets.style_name(theme, "surface"))
        self.list = ImportedFileList(
            self.frame, self._manager, theme=theme, thread_id=thread_id,
            height=list_height, on_add_files=self.add_files,
            on_add_folder=self.add_folder)
        self.options = ImportOptionsBar(
            self.frame, catalog, theme=theme, thread_id=thread_id)
        self.status = ImportStatusBar(
            self.frame, theme=theme, thread_id=thread_id, on_cancel=self.cancel_import)

        self.list.frame.grid(row=0, column=0, sticky="nsew")
        self.options.frame.grid(row=1, column=0, sticky="w", pady=(8, 0))
        self.status.frame.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self.frame.rowconfigure(0, weight=1)
        self.frame.columnconfigure(0, weight=1)

        self._poller = ImportPoller(
            self._coordinator, pump.schedule, cancel=pump.cancel,
            interval_ms=pump.interval_ms, on_outcome=self._handle_outcome)

    # -- reading ----------------------------------------------------------- #

    @property
    def guard(self) -> MainThreadGuard:
        return self._guard

    @property
    def coordinator(self) -> ImportCoordinator:
        return self._coordinator

    @property
    def poller(self) -> ImportPoller:
        return self._poller

    @property
    def manager(self) -> ImportedFileManager:
        return self._manager

    @property
    def closed(self) -> bool:
        return self._closed

    @property
    def count(self) -> int:
        return self.manager.count

    @property
    def selected_count(self) -> int:
        return self.list.selected_count

    @property
    def is_importing(self) -> bool:
        return self._coordinator.is_active

    # -- actions ----------------------------------------------------------- #

    def add_files(self) -> ImportOutcome | None:
        """Add individually chosen files, in the order the dialog returned them."""
        self._guard.require("add_files")
        if self._closed or self._choose_files is None or self._refuse_while_active():
            return None
        paths = tuple(self._choose_files() or ())
        if not paths:
            return None
        root = ImportRoot(root_id=self._ids.next_id("root"), path=None, order=0,
                          kind=RootKind.DIRECT_FILES)
        outcome = self._coordinator.import_files(self._request((root,)), paths)
        return self._handle_outcome(outcome)

    def add_folder(self) -> ImportOutcome | None:
        """Start a background scan of one or more chosen roots, in chosen order."""
        self._guard.require("add_folder")
        if self._closed or self._choose_folder is None or self._refuse_while_active():
            return None
        chosen = tuple(self._choose_folder() or ())
        if not chosen:
            return None
        roots = tuple(
            ImportRoot(root_id=self._ids.next_id("root"), path=Path(entry),
                       order=order, kind=RootKind.FOLDER)
            for order, entry in enumerate(chosen))
        report = self._coordinator.start(self._request(roots))
        if report.outcome is StartOutcome.STARTED:
            self.status.set_scanning(0)
            self._poller.start()
            return None
        self.status.set_idle(report.display_message)
        return None

    def cancel_import(self) -> bool:
        """`Cancel Import`. Touches this scan and nothing else, ever."""
        self._guard.require("cancel_import")
        if self._closed:
            return False
        cancelled = self._coordinator.request_cancel()
        if cancelled:
            self.status.set_cancelling()
        return cancelled

    def refresh(self) -> tuple[str, ...]:
        self._guard.require("refresh")
        return self.list.refresh()

    def set_locked(self, locked: bool) -> None:
        """Lock the imported inputs and the import options as one unit."""
        self._guard.require("set_locked")
        self.list.set_locked(locked)
        self.options.set_locked(locked)

    def close(self) -> None:
        """Cancel any scan, stop polling, and make every later event inert.

        Idempotent. The coordinator's own close cancels the worker, joins it within its
        bounded timeout and empties its queue, so nothing published during teardown can
        be mistaken for live work — and nothing here claims an indivisible ``scandir``
        was interrupted, because it was not.
        """
        self._guard.require("close")
        if self._closed:
            return
        self._closed = True
        self._poller.close()
        self.list.close()
        self.options.close()
        self.status.close()
        self._choose_files = None
        self._choose_folder = None
        self._confirm_large = None
        self._on_outcome = None

    # -- internals --------------------------------------------------------- #

    def _refuse_while_active(self) -> bool:
        """Refuse an overlapping Add Files / Add Folder *before* any chooser opens.

        The coordinator would refuse it as busy anyway, but only after the tool's chooser
        had overwritten the one remembered-folder candidate the running import is waiting
        to settle (v0.8.1 review M1). Asking first means a cancelled or rejected second
        dialog can neither discard the accepted import's history nor become the next
        initial folder. Touches the status line only; the running import is left alone.
        """
        if not self._coordinator.is_active:
            return False
        self.status.set_message("An import is already running.")
        return True

    def _request(self, roots: tuple[ImportRoot, ...]) -> ScanRequest:
        """Freeze the widgets into an immutable request, on this thread."""
        return ScanRequest(
            request_id=self._ids.next_id("req"),
            roots=roots,
            catalog=self._catalog,
            options=self.options.options(),
            effective_config=self._effective_config,
            created_at=self._clock(),
        )

    def _handle_outcome(self, outcome: ImportOutcome) -> ImportOutcome:
        """Render one coordinator outcome, and resolve any decision it asked for."""
        if self._closed:
            return outcome
        for _ in range(_MAX_OUTCOME_FOLLOW_UPS):
            status = outcome.status
            if status is OutcomeStatus.RUNNING:
                self.status.set_scanning(outcome.discovered_count)
                break
            if status is OutcomeStatus.AWAITING_CONFIRMATION:
                follow_up = self._resolve_confirmation(outcome)
                if follow_up is None:
                    break
                outcome = follow_up
                continue
            if status in TERMINAL_STATUSES or status is OutcomeStatus.CLOSED:
                self._poller.stop()
                self.list.refresh()
                reason, self._reason = self._reason, ""
                self.status.set_idle(reason or outcome.display_message)
                break
            if status in (OutcomeStatus.BUSY, OutcomeStatus.NO_TYPES_SELECTED):
                self.status.set_message(outcome.display_message)
                break
            # ``IDLE`` — nothing was drained and nothing is waiting. Say nothing.
            break
        if self._on_outcome is not None:
            self._on_outcome(outcome)
        return outcome

    def _resolve_confirmation(self, outcome: ImportOutcome) -> ImportOutcome | None:
        proposed = outcome.proposed_count
        if self._confirm_large is None:
            # Fail closed, exactly as the coordinator does for an unwired broad-root
            # warning: a threshold nobody can answer must not be answered by silence.
            self._reason = (
                f"{proposed:,} files need confirmation, which is not available here. "
                "Nothing was added.")
            self.status.set_message(self._reason)
            return self._coordinator.decline_pending()
        self.status.set_message(f"{proposed:,} files found — waiting for confirmation…")
        if self._confirm_large(outcome):
            return self._coordinator.confirm_pending()
        return self._coordinator.decline_pending()

    def __repr__(self) -> str:  # pragma: no cover - debugging aid
        return (f"ImportAdapter(count={self.count}, importing={self.is_importing}, "
                f"closed={self._closed})")


# --------------------------------------------------------------------------- #
# Optional main-thread dialog helpers
# --------------------------------------------------------------------------- #
#
# The adapters take their dialogs as callbacks so a test can drive them without a
# single modal window. These three are what a real panel — or the developer harness —
# passes in. Every one of them imports its Tk dialog module *inside* the function, so
# merely importing this module opens nothing, and the adapters keep working on a host
# where no dialog can be shown.


def ask_files(parent: object, title: str = "Add files",
              filetypes: Sequence[tuple[str, str]] = ()) -> tuple[str, ...]:
    """Ask for files. The dialog's filter is convenience; Phase 3 revalidates them."""
    from tkinter import filedialog

    chosen = filedialog.askopenfilenames(
        parent=parent, title=title, filetypes=tuple(filetypes) or [("All files", "*.*")])
    return tuple(chosen or ())


def ask_folder(parent: object, title: str = "Add folder") -> tuple[str, ...]:
    """Ask for one folder root. Returns a tuple so it matches ``choose_folder``."""
    from tkinter import filedialog

    chosen = filedialog.askdirectory(parent=parent, title=title, mustexist=True)
    return (chosen,) if chosen else ()


def import_choice_accepted(outcome: ImportOutcome) -> bool | None:
    """Whether an import outcome settled what the chooser behind it offered.

    ``True`` once the selection was committed, ``False`` once it ended any other way
    (nothing added, declined, cancelled, failed, a conflict, busy, no type ticked,
    closed), ``None`` while it is still running or waiting for a confirmation. A tool
    remembers a dialog's folder only on ``True`` (v0.8.1 file-dialog history), so a
    rejected or declined selection never moves where its dialog opens next.
    """
    status = outcome.status
    if status is OutcomeStatus.COMMITTED:
        return True
    if status in TERMINAL_STATUSES or status in (
            OutcomeStatus.CLOSED, OutcomeStatus.BUSY, OutcomeStatus.NO_TYPES_SELECTED):
        return False
    return None
