#!/usr/bin/env python3
"""Cover Image Resizer — batch resize cover art to a square (letterbox or crop).

Refactored for the unified launcher: the UI is built by :func:`build_ui` into
any parent frame, so it can live inside the launcher's content panel. Running
this file directly still opens it in its own window via :func:`main`.

Phase 5: Cancel button (cooperative, checked between images) and a remembered
input folder via act.core.settings (default = home).

v0.6.0 Drop 2 Phase 4 moved standard output off the source folder: a validated
resize reserves one run under ``<output base>/Cover-Image-Outputs/Cover-Image-N/``
and writes there.

v0.6.0 Drop 2 Phase 5 adds the two source-side modes of Decision 10A, behind
three independent gates. Replacement happens only when **all** of these hold:

1. ``Save beside source images`` is enabled (off on every fresh build);
2. ``Replace original files`` is selected (``Create numbered copies`` is the
   default, and switching the toggle off resets to it);
3. the per-run confirmation is accepted — Cancel is the focused default, Escape
   and closing the window cancel, and nothing about it can be remembered.

Numbered-copy mode writes ``stem-1.ext`` beside each source, never the
unnumbered name, because that name *is* the source. Replacement writes a
complete temporary sibling, validates the finished image, and only then
installs it with a single atomic ``os.replace`` — never delete-then-rename. A
failure before that boundary leaves the original byte-for-byte unchanged and
removes only this operation's own temporary file.

v0.6.1 Plan 4 Phase 2 replaced this panel's hand-written imported-file list with
the shared Plan 3 importing foundation, making the ``ImportedFileManager`` the
one authority on which files are imported and in what order.

v0.6.1 Plan 4 Phase 3 adds Decision 17A's three ways to look at that list —
Details, List and Medium Thumbnails — as :class:`CoverBrowser`. All three are
projections of the same manager snapshot, keyed by occurrence id; previews are
decoded off the main thread for visible tiles only and held in one bounded
cache.

v0.6.1 Plan 4 Phase 4 moves the run itself onto the shared job-control
foundation. One run is frozen once by ``capture_run``; a ``JobController`` owns
its cooperative pause, resume and cancel; a ``JobAdapter`` renders its whole
event stream — controls, progress, the estimate, Summary and Details — and the
shared lock matrix decides what a running job takes ownership of. Standard
output is planned before the worker starts, through ``planning_groups`` and the
three Plan 2 planners, so every occurrence has one collision-free destination
that a later retry re-uses rather than re-invents. The two source-side modes and
their four-gate destructive contract are unchanged.

v0.9.0 P06-A made this module the panel alone: the window, its layout, what a
press does and the panel's lifecycle. What the tool decides and does without a
window lives beside it, one direction, none of it importing this module or Tk:
``plan`` (what a run is and where it writes), ``processing`` (one resize, one
batch) and ``browser_model`` (what the source browser shows and decides);
``browser`` draws that model's three views. The standard run is prepared
through the shared ``act.core.preparation`` hand-off the M4B tools use.
"""

# --- ACT script-entry prologue (v0.9.0 P04-A): keep identical in every process entry ---
import sys
from pathlib import Path


def _act_source_root() -> Path:
    here = Path(__file__).resolve()
    for folder in here.parents:
        if folder.name == "act" and folder.parent.name == "src" and (folder / "__init__.py").is_file():
            return folder.parent
    raise SystemExit(f"ACT cannot start: {here} is not inside an app copy's src/act package.")


def _inside_act(entry: str) -> bool:
    place = Path(entry or ".").resolve()
    return place == _SRC / "act" or _SRC / "act" in place.parents


_SRC = _act_source_root()
sys.path[:] = [str(_SRC)] + [entry for entry in sys.path if not _inside_act(entry)]
import act  # noqa: E402

if Path(act.__file__).resolve() != _SRC / "act" / "__init__.py":
    raise SystemExit(f"ACT cannot start: act was imported from {act.__file__}, not from {_SRC / 'act'}.")
# --- end of the ACT script-entry prologue ---

import gc
import queue
import threading
import time
from dataclasses import dataclass

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from tkinter import font as tkfont

from act.ui import appearance, destination_hints, import_ui, job_ui, main_thread, widgets as ui_widgets
from act.core import config as shared_config
from act.core import job_reporting, jobs as job_control
from act.core import output_paths
from act.core import preparation as prep
from act.core import settings
from act.runtime.process import subprocess_utils as sp
from act.core.importing.import_coordination import ImportCoordinator
from act.core.importing.importing import ImportedFileManager
from act.core.job_reporting import ProgressMode, ProgressView, TimingSample
from act.core.jobs import FailureLog, FailureRecord, JobAction, JobState, RunResult, capture_run
from act.features.cover_image import browser as cover_browser
from act.features.cover_image import plan as cover_plan
from act.features.cover_image import processing as cover_processing

APP_TITLE = "Audiobook Cover Resizer v1.1"

#: This tool's key in the shared output tables: its run folders are reserved, settled and shown under it.
TOOL_KEY = "cover"

SOURCE_SIDE_LABEL = "Save beside source images"

#: The settings.json key of the folder the import dialogs open in (Phase 5).
KEY_INPUT_DIR = "cover_resizer.input_dir"

#: The run id the controls carry before anything has been started. Every real run
#: uses its own frozen snapshot id instead.
IDLE_RUN_ID = "cover-idle"

#: Title of the per-run replacement confirmation.
REPLACEMENT_TITLE = "Confirm replacement of original images"


def replacement_message(count: int) -> str:
    """The approved confirmation wording, with singular/plural grammar.

    Kept as a function so the dialog and the suite read the *same* text — a
    test that restates the wording would let the two drift apart, and this is
    the one message a user relies on before an irreversible action.
    """
    plural = "" if count == 1 else "s"
    return (
        f"You selected Replace original files for {count} image{plural}.\n\n"
        "This will permanently replace the selected source image files. "
        "Audiobook Creation Tool cannot undo this action.\n\n"
        "Each replacement is written to a temporary file first and installed "
        "only after successful processing. Files already replaced before a "
        "later failure or cancellation remain replaced.\n\n"
        "Continue?"
    )


def replacement_button_label(count: int) -> str:
    """The destructive button's label — never a bare "OK"."""
    return ("Replace 1 Original File" if count == 1
            else f"Replace {count} Original Files")


def build_replacement_dialog(parent, title: str, message: str, confirm_label: str,
                             theme: dict | None = None):
    """Build the confirmation window and return it, without waiting on it.

    Separated from :func:`_ask_replacement` purely so the suite can inspect the
    wording, the focused widget and each button's effect without driving a
    modal event loop, which is unreliable headlessly. The window carries its own
    ``result`` dict, so a test reads the same answer the modal caller would.

    ``theme`` is the v0.6.6 compact appearance bundle. This is an app-owned
    dialog under the frozen contract, so it follows Light/Dark like the rest of
    the panel that opens it; a raw ``Toplevel``'s own background is the one
    thing a ttk style-name mutation cannot reach, so it is set directly here
    rather than left to repaint itself later.
    """
    answer = {"ok": False}
    win = tk.Toplevel(parent)
    appearance.apply_native_appearance(win, theme or {})
    win.title(title)
    try:
        win.transient(parent.winfo_toplevel())
    except tk.TclError:
        pass
    win.resizable(False, False)
    colors = (theme or {}).get("colors") or {}
    if colors:
        try:
            win.configure(background=colors["window"])
        except tk.TclError:
            pass

    body = ttk.Frame(win, padding=16, style=ui_widgets.style_name(theme, "window"))
    body.pack(fill=tk.BOTH, expand=True)
    label = ttk.Label(body, text=message, wraplength=460, justify="left",
                      style=ui_widgets.style_name(theme, "label"))
    label.pack(anchor="w")
    win.label_message = label

    actions = ttk.Frame(body, style=ui_widgets.style_name(theme, "window"))
    actions.pack(anchor="e", pady=(16, 0))

    def cancel(*_a):
        answer["ok"] = False
        win.destroy()

    def confirm(*_a):
        answer["ok"] = True
        win.destroy()

    btn_cancel = ttk.Button(actions, text="Cancel", command=cancel,
                            style=ui_widgets.action_style(theme, "cancel"))
    btn_cancel.pack(side=tk.RIGHT)
    btn_confirm = ttk.Button(actions, text=confirm_label, command=confirm,
                             style=ui_widgets.action_style(theme, "confirm_destructive"))
    btn_confirm.pack(side=tk.RIGHT, padx=(0, 8))
    # Exposed so a headless test can drive the dialog without a display server.
    win.btn_cancel = btn_cancel
    win.btn_confirm = btn_confirm
    win.result = answer

    win.protocol("WM_DELETE_WINDOW", cancel)
    win.bind("<Escape>", cancel)

    def press_focused(_event=None):
        # Return presses the button that holds the keyboard, as on any Windows dialog: Cancel unless the person moved to
        # Replace. Tk gives a ttk button Space but no Return, so before v0.7.2 (ACT72-060) Enter here did nothing at all.
        focused = win.focus_get()
        (btn_confirm if focused is not None and str(focused) == str(btn_confirm) else btn_cancel).invoke()
        return "break"

    win.bind("<Return>", press_focused)
    win.bind("<KP_Enter>", press_focused)
    win.cancel = cancel
    # Cancel is the initial focus, so Return activates the safe answer. Recorded
    # explicitly as well: Tk defers focus on an unmapped window, so the intent
    # has to be inspectable without a mapped display.
    win.default_widget = btn_cancel
    btn_cancel.focus_set()
    return win


def _ask_replacement(parent, title: str, message: str, confirm_label: str,
                     theme: dict | None = None) -> bool:
    """A modal confirm whose safe answer is the default and holds focus.

    Deliberately not ``messagebox.askyesno``: the destructive action needs its
    own explicit label ("Replace 3 Original Files"), and Cancel must hold focus
    so a stray Enter cannot start a replacement. Escape and the window close
    both cancel, and the window is rebuilt for every run — there is nothing to
    remember, suppress or reuse.
    """
    win = build_replacement_dialog(parent, title, message, confirm_label, theme=theme)
    try:
        win.grab_set()
    except tk.TclError:
        pass
    win.wait_window()
    return bool(win.result["ok"])


# --------------------------------------------------------------------------- #
# Preparation off the Tk thread (v0.8.2 Checkpoint 5)
# --------------------------------------------------------------------------- #
#
# A standard-output Start used to reserve the run folder and plan every destination inside the button's Tk callback:
# one shared-planner pass, with a containment and link check (two OS path resolutions) per image. The press now
# validates and freezes on Tk exactly as before, shows "Preparing job…" and returns; one short-lived worker reserves
# and plans from the frozen values alone and hands the result back through the panel's preparation queue; the pump
# adopts it on Tk and only then creates the run's controller and job area and starts the resize worker. Every check is
# still made, on the worker. The two source-side modes reserve nothing and plan nothing at Start, so they are
# unchanged: numbered copies are planned by the resize worker, and a replacement is validated and confirmed on Tk.
#
# v0.9.0 P06-A: the hand-off itself -- one accepted press, its cancel event, the offer, adopt and withdraw that give a
# reservation exactly one owner, and the worker body that always posts exactly one ending after releasing what it did
# not hand over -- is ``act.core.preparation``, the service the M4B Maker and the Metadata Editor share. This panel
# kept a copy of it until then. What is Cover Image's own stays here: what a press freezes, what the worker reserves and
# plans, and what the window says.

#: What the job area says between an accepted Start and the plan's adoption.
STATUS_PREPARING = "Preparing job…"
STATUS_CANCELLING_PREPARATION = "Cancelling preparation…"
STATUS_PREPARATION_CANCELLED = "Cancelled — nothing was started"
STATUS_PREPARATION_FAILED = "Not started"

#: The queue message that carries one :class:`~act.core.preparation.PreparationMessage`. It travels on the panel's
#: existing worker queue beside "log", "progress", "timing", "result" and "done", drained by the panel's one drain: no
#: second queue, drain or callback chain.
PREPARATION_MESSAGE = "preparation"

#: Seconds between two progress messages of one preparation (the first always goes).
PREPARATION_PROGRESS_INTERVAL = 0.25

#: The name the shared hand-off gives this tool's preparations.
PREPARATION_LABEL = "Resize Covers"


@dataclass(frozen=True)
class PreparationInputs:
    """What a standard-output press froze on Tk for its preparation worker, which reads nothing else: the run snapshot
    (sources and settings) and the output configuration in force at the press (the reservation's base, even if
    Preferences change while the worker runs)."""

    snapshot: object
    run_config: object

    @property
    def file_count(self) -> int:
        return len(self.snapshot.item_ids)


@dataclass(frozen=True)
class PreparedRun:
    """What one preparation hands the panel: the reserved run and every occurrence's destination in it."""

    reservation: output_paths.RunReservation
    destinations: dict


#: What a preparation that could not finish says, and the dialog it shows.
_NOT_PREPARED = "The resize could not be prepared, so it was not started and nothing was created."


def _output_refusal(exc: BaseException) -> prep.Refusal | None:
    """The press's own "Output folder" refusal, unchanged: a reservation or a destination the shared output rules
    refuse. Anything else ends the preparation as a fault."""
    if isinstance(exc, output_paths.OutputPathError):
        return prep.Refusal(exc.message, exc.detail)
    return None


def prepare_run(preparation: prep.Preparation, post) -> None:
    """Reserve the run folder and plan every destination. **The preparation worker's whole body**; never raises.

    Reads only the frozen *preparation*; speaks only through *post* (the panel's worker queue). The reservation
    uses the configuration frozen at the press, and the destinations are :func:`cover_plan.plan_destinations`' own,
    unchanged, with every containment and link check. :func:`act.core.preparation.prepare` runs it: its last message is
    always exactly one ending, and a reservation it made but did not hand over is released (only while still empty,
    v0.7.2 ACT72-061) before that ending is posted.
    """
    inputs: PreparationInputs = preparation.inputs
    total = inputs.file_count
    count = {"done": 0, "last": float("-inf")}

    def build(reservation, progress):
        def tick() -> None:
            preparation.checkpoint()
            count["done"] += 1
            now = time.monotonic()
            if now - count["last"] >= PREPARATION_PROGRESS_INTERVAL:
                count["last"] = now
                progress(min(count["done"], total), total)

        destinations = cover_plan.plan_destinations(
            inputs.snapshot.files, reservation.run_directory,
            planner=reservation.planner(), checkpoint=tick)
        preparation.checkpoint()
        return PreparedRun(reservation=reservation, destinations=destinations)

    prep.prepare(
        preparation, post,
        reserve=lambda: output_paths.reserve_run_directory(TOOL_KEY, effective=inputs.run_config),
        build=build,
        release=lambda reservation: output_paths.release_if_empty(reservation),
        refusal=_output_refusal)


class _AttemptNotStarted(Exception):
    """An attempt's job area could not be built, and nothing changed hands (v0.8.2 Checkpoint 5).

    Raised by ``CoverResizerUI._install_jobs`` only while the previous job area, run, result and Retry Failed are all
    still exactly as they were, so the caller can report it and carry on as if the press had been refused.
    """

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


# ---------- GUI ----------

#: Spacing, identical to the TTS panel's own layout constants:
#: the maintainer's 2026-09-27 ruling makes TTS the exact visual reference, so
#: these numbers are copied rather than re-chosen. Pixels.
OUTER_PAD = 10
COLUMN_GAP = 10
SECTION_GAP = 8
SECTION_PADDING = (10, 6, 10, 8)

#: The Output & Run caption's wrap width, so prose can never be what decides
#: how wide the section must be (TTS's own rule for its captions).
OUTPUT_NOTE_WRAP = 200

#: Wrap width for status lines that change during a session (import status,
#: run stage/status), so a long message adds a line rather than a column.
STATUS_WRAP = 190

#: Rows the source browser asks for at its natural size, and the rows it keeps
#: however small the window gets. It is Sources' flexible region.
BROWSER_ROWS = 8
BROWSER_FLOOR_ROWS = 2

#: The browser height an arrangement with Sources on top must leave: one full
#: Medium Thumbnails row (image, padding and filename) plus the view switch.
BROWSER_COMFORT_HEIGHT = 200

#: The width the browser *asks* for. Its three views grow with the window, so
#: their many columns never decide how wide Sources must be.
BROWSER_REQ_WIDTH = 230

#: The shared importer's own list is withdrawn from view (the browser is the
#: list), so its requested height is irrelevant; kept small regardless.
IMPORTER_LIST_HEIGHT = 2

#: The Activity log: natural size in lines/characters, the lines it keeps at
#: the smallest window, and the history cap shared with the sibling tools.
LOG_HEIGHT = 12
LOG_WIDTH_CHARS = 40
LOG_FLOOR_LINES = 3
LOG_LIMIT = 400

#: The narrowest Activity column worth putting beside the workflow. Below this
#: the log would be a sliver, so the panel stacks Activity underneath instead.
ACTIVITY_MIN_WIDTH = 150

#: The Activity caption's wrap width at its narrowest; it follows the column.
ACTIVITY_NOTE_MIN_WRAP = 60

#: Share of the panel the workflow column takes on a wide window, when that is
#: more than its measured natural width -- the frozen contract's 32-35%.
WORKFLOW_SHARE = 0.34

#: The shared status view's progress bar defaults to 240 px; that alone would
#: decide how wide Output & Run must be. Narrower reads the same.
PROGRESS_BAR_LENGTH = 110


class CoverResizerUI(ttk.Frame):
    """The Cover Resizer tool as an embeddable frame.

    v0.6.1 Plan 4 Phase 2 replaced this panel's own imported-file list — a
    ``list[Path]``, a ``tk.Listbox`` and three hand-written buttons — with the
    shared Plan 3 importing foundation. The
    :class:`~act.core.importing.importing.ImportedFileManager` is now the **only**
    authority on which files are imported, in what order, and which are
    selected; nothing here keeps a parallel copy.

    Every keyword below is a **seam with a production default**, present so the
    suite can drive a real panel deterministically — a fake dialog, a stub
    thread factory, an injected clock, an in-memory configuration — without a
    display server, a real home directory or a real broad filesystem root. The
    launcher passes none of them.
    """

    def __init__(
        self,
        parent: tk.Misc,
        *,
        effective_config: object | None = None,
        clock=None,
        id_factory=None,
        scanner=None,
        thread_factory=None,
        home: object | None = None,
        choose_files=None,
        choose_folder=None,
        confirm_broad_root=None,
        confirm_large_result=None,
        preview_runner=None,
        viewport=None,
        cache_limit=None,
        job_runner=None,
        appearance_bundle: dict | None = None,
    ):
        # v0.6.6 Phase 2 (remediated per the maintainer's 2026-09-27 ruling —
        # see Decisions.md): this whole panel's *interior* now uses the compact
        # Compact.* control language every widget below is built with, the same
        # visual language TTS is the reference for -- not only the two shared
        # job_ui components a first pass limited itself to. That first pass left
        # every other widget here classic/native, which is coherent in Light but
        # leaves large unstyled light regions inside an otherwise-Dark panel; the
        # ruling is explicit that no app-owned tool interior may do that. Full
        # Family-A *layout* reorganization is still Phase 5's job -- nothing
        # below moves a grid position, only what each widget is styled with.
        # ``appearance_bundle`` is a seam like every other keyword above: the
        # production default reads the real remembered setting, and the suite
        # may inject an exact Light or Dark bundle to check coherence
        # deterministically, without touching real settings state.
        if appearance_bundle is None:
            appearance_bundle = appearance.build_bundle(
                ttk.Style(parent), appearance.get_appearance(),
                root=parent.winfo_toplevel())
        self.appearance_bundle = appearance_bundle
        super().__init__(parent, style=ui_widgets.style_name(self.appearance_bundle, "window"))
        appearance.register_listener(self._on_appearance_changed)

        self._closed = False

        # Cancellation / worker plumbing (mirrors the TTS tool's pattern). This
        # event belongs to the *processing* run and to nothing else: `Cancel
        # Import` goes to the coordinator and never reaches it.
        self._busy = threading.Event()
        self._cancel_event = threading.Event()
        self._log_q: queue.Queue = queue.Queue()

        # --- one run at a time, frozen once ------------------------------- #
        self._clock = time.monotonic if clock is None else clock
        self._effective_config = (shared_config.get_effective()
                                  if effective_config is None else effective_config)
        self._job_runner = job_runner
        self._worker = None
        # v0.8.2 Checkpoint 5: a standard Start's reservation and planning run on a short-lived preparation worker. The
        # worker speaks only through the panel's worker queue (PREPARATION_MESSAGE), which the one drain handles;
        # ``_preparing`` is the current press, and a message from any other preparation is stale. The same thread
        # factory seam the importer uses starts it (and the release workers); production makes daemon threads.
        self._thread_factory = _daemon_thread if thread_factory is None else thread_factory
        # v0.8.2 application closeout (C): a failed or cancelled run's empty run folder is given back (kept while
        # Retry Failed can use it).
        self._run_folders = output_paths.SettledRunFolder(TOOL_KEY, thread_factory=self._thread_factory)
        self._preparing: prep.Preparation | None = None
        self._preparations = 0
        self._releases = 0
        self._run_count = 0
        # Every acceptance of a run, first attempt or retry. A retry re-uses the
        # original snapshot id, so this — not the run id — is what tells a
        # retired attempt's late timing sample from the one now running.
        self._attempt = 0
        self._snapshot = None
        self._controller = None
        self._reporter = None
        self._estimator = None
        self._result = None
        self._destinations: dict = {}
        self._event_q: queue.Queue = queue.Queue()

        # Where the next run will go, shown read-only. The numbered run folder
        # is reserved when a validated resize starts, so building this panel
        # creates nothing. The base is changed in Preferences & Data.
        # It follows Preferences & Data for as long as this panel lives.
        self.var_outdir = destination_hints.display(self, TOOL_KEY)
        self._last_run_dir = None
        self._run_folder: Path | None = None  # this run's own numbered folder (closeout C)

        # --- the shared importing foundation ------------------------------ #
        # One pump owns this panel's whole scheduled-callback chain: the import
        # poller rides its `schedule` seam and the processing worker's queue is
        # registered as a drain. There is no second `after` loop.
        self._pump = main_thread.MainThreadPump(self)
        self.import_catalog = cover_plan.build_catalog()
        self._manager = ImportedFileManager(id_factory=id_factory)
        self._coordinator = ImportCoordinator(
            self._manager,
            scanner=scanner,
            clock=self._clock,
            id_factory=id_factory,
            # Handed to the coordinator rather than the adapter deliberately:
            # the coordinator asks it *before* it creates a thread, so a decline
            # starts no worker at all.
            confirm_broad_root=(self._confirm_broad_root if confirm_broad_root is None
                                else confirm_broad_root),
            thread_factory=thread_factory,
            **({} if home is None else {"home": home}),
        )
        # ---- layout: the Family-A workflow, TTS's own composition --------- #
        # v0.6.6 Phase 2 remediation (maintainer sequencing override, see
        # Decisions.md 2026-09-27): Cover adopts the frozen contract's Family-A
        # layout now, rather than in Phase 5, with the TTS panel as the exact
        # visual reference:
        #
        #   1. Sources         -- the source browser (the panel's list), the six
        #                         import actions, the import options, Cancel Import
        #   2. Resize Options  -- every resize/source-side control, no scrolling
        #   3. Output & Run    -- destination, Resize Covers, the shared controls
        #   Activity           -- the one Summary | Detailed log, on the right
        #
        # 1-3 are the workflow, read top to bottom. How they sit depends only on
        # the panel's size (_choose_layout), from the sections' own measured
        # sizes -- never a whole-panel scrollbar, never a scrolling options form:
        #
        #   wide     1 over 2 over 3 on the left, Activity on the right
        #   split    1 over (2 beside 3) on the left, Activity on the right --
        #            the 920x600 minimum, where the vertical column is too tall
        #   stacked  the same workflow above Activity; a last resort only for a
        #            panel too narrow to put anything beside the workflow
        #
        # Only the browser's views and the log scroll, and each keeps a measured
        # floor so neither collapses.
        bundle = self.appearance_bundle
        self._needs: dict | None = None
        self._layout_mode: str | None = None
        self._is_aqua = ui_widgets.is_aqua(self)  # v0.8.2 Revision 51: _choose_layout
        self.workflow = ttk.Frame(self, style=ui_widgets.style_name(bundle, "window"))
        self.sources_section = ttk.LabelFrame(
            self.workflow, text="1. Sources", padding=SECTION_PADDING,
            style=ui_widgets.style_name(bundle, "labelframe"))
        self.options_section = ttk.LabelFrame(
            self.workflow, text="2. Resize Options", padding=SECTION_PADDING,
            style=ui_widgets.style_name(bundle, "labelframe"))
        self.run_section = ttk.LabelFrame(
            self.workflow, text="3. Output & Run", padding=SECTION_PADDING,
            style=ui_widgets.style_name(bundle, "labelframe"))
        self.activity = ttk.LabelFrame(
            self, text="Activity", padding=SECTION_PADDING,
            style=ui_widgets.style_name(bundle, "labelframe"))

        # ---- 1. Sources --------------------------------------------------- #
        sources = self.sources_section
        sources.columnconfigure(0, weight=1)
        sources.rowconfigure(0, weight=1)
        # The folder an import dialog chose, held until its import settles (v0.8.1).
        self._pending_input_dir: str | None = None
        self.importer = import_ui.ImportAdapter(
            sources,
            catalog=self.import_catalog,
            effective_config=self._effective_config,
            pump=self._pump,
            manager=self._manager,
            coordinator=self._coordinator,
            theme=bundle,
            clock=self._clock,
            id_factory=id_factory,
            choose_files=self._choose_files if choose_files is None else choose_files,
            choose_folder=self._choose_folder if choose_folder is None else choose_folder,
            on_outcome=self._settle_import_dir,
            confirm_large_result=(self._confirm_large_result
                                  if confirm_large_result is None
                                  else confirm_large_result),
            list_height=IMPORTER_LIST_HEIGHT,
        )
        # The browser *is* this panel's list (the frozen contract's
        # "[list/browser]" convention): it projects the very manager the
        # importer's actions mutate, and every selection it makes is written to
        # that manager and mirrored into the importer (_on_browser_selection).
        # So the importer's own duplicate listbox is withdrawn from view --
        # never destroyed, and still kept in step -- while its count line, its
        # six actions, its options and Cancel Import stay exactly where the
        # shared component puts them.
        self.browser = cover_browser.CoverBrowser(
            sources,
            self._manager,
            pump=self._pump,
            runner=preview_runner,
            viewport=viewport,
            cache_limit=cache_limit,
            height=BROWSER_ROWS,
            on_selection_change=self._on_browser_selection,
            theme=bundle,
        )
        self.browser.frame.grid(row=0, column=0, sticky="nsew")
        self.importer.frame.grid(row=1, column=0, sticky="ew", pady=(6, 0))
        imported = self.importer.list
        imported.listbox.grid_remove()
        imported.scrollbar.grid_remove()
        imported.frame.rowconfigure(1, weight=0)
        self.importer.frame.rowconfigure(0, weight=0)
        imported.count_label.grid_configure(pady=(0, 4))
        # A long status ("... files need confirmation, which is not available
        # here. Nothing was added.") wraps onto a second line instead of
        # widening Sources mid-session, which would squeeze Activity.
        imported.count_label.configure(wraplength=STATUS_WRAP)
        self.importer.status.label.configure(wraplength=STATUS_WRAP)
        self._arrange_import_controls()
        # §4's keyboard contract on the three views, routed to the same guarded
        # actions the buttons call. Select-all keeps the browser's own anchored
        # behaviour, which it already bound on every view.
        for view in (self.browser.details, self.browser.simple, self.browser.canvas):
            ui_widgets.bind_list_shortcuts(
                view,
                on_select_all=lambda: self.browser.key("select_all"),
                on_move_up=imported.move_up,
                on_move_down=imported.move_down,
                on_remove=imported.remove_selected,
            )

        # ---- 2. Resize Options -------------------------------------------- #
        # The form itself is unchanged -- same controls, same variables, same
        # enable/disable relationships -- and is now simply always visible:
        # no canvas, no scrollbar of its own.
        options = self.options_section
        options.columnconfigure(1, weight=1)
        ttk.Label(options, text="Target size (square, px)",
                  style=ui_widgets.style_name(bundle, "label")).grid(
            row=0, column=0, sticky="w")
        self.var_size = tk.IntVar(value=cover_plan.TARGET_SIZE)
        self.entry_size = ttk.Spinbox(
            options, from_=cover_plan.MIN_SIZE, to=cover_plan.MAX_SIZE, textvariable=self.var_size, width=6,
            increment=64, style=ui_widgets.style_name(bundle, "spinbox"),
        )
        self.entry_size.grid(row=0, column=1, sticky="w", padx=(8, 0))

        self.var_letterbox = tk.BooleanVar(value=True)
        self.chk_letterbox = ttk.Checkbutton(
            options,
            text="Keep full image\n(letterbox into square, no cropping)",
            variable=self.var_letterbox,
            style=ui_widgets.style_name(bundle, "checkbutton"),
        )
        self.chk_letterbox.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))

        ttk.Separator(options, orient=tk.HORIZONTAL,
                      style=ui_widgets.style_name(bundle, "separator")).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(4, 3))

        # --- source-side mode (Decision 10A) ---------------------------------
        # Off by default, and the safe numbered-copy action is preselected.
        # Replacement needs all three of: this toggle on, that radio chosen,
        # and the per-run confirmation accepted.
        self.var_source_side = tk.BooleanVar(value=False)
        self.chk_source_side = ttk.Checkbutton(
            options,
            text=SOURCE_SIDE_LABEL,
            variable=self.var_source_side,
            command=self._on_source_side_change,
            style=ui_widgets.style_name(bundle, "checkbutton"),
        )
        self.chk_source_side.grid(row=3, column=0, columnspan=2, sticky="w")

        self.var_source_action = tk.StringVar(value=cover_plan.ACTION_NUMBERED)
        self.rb_numbered = ttk.Radiobutton(
            options,
            text="Create numbered copies",
            variable=self.var_source_action,
            value=cover_plan.ACTION_NUMBERED,
            style=ui_widgets.style_name(bundle, "radiobutton"),
        )
        self.rb_numbered.grid(row=4, column=0, columnspan=2, sticky="w", padx=(20, 0))
        self.rb_replace = ttk.Radiobutton(
            options,
            text="Replace original files",
            variable=self.var_source_action,
            value=cover_plan.ACTION_REPLACE,
            style=ui_widgets.style_name(bundle, "radiobutton"),
        )
        self.rb_replace.grid(row=5, column=0, columnspan=2, sticky="w", padx=(20, 0))
        self._on_source_side_change()

        # ---- 3. Output & Run ---------------------------------------------- #
        run = self.run_section
        run.columnconfigure(1, weight=1)
        ttk.Label(run, text="Output", style=ui_widgets.style_name(bundle, "label")).grid(
            row=0, column=0, sticky="w")
        self.entry_outdir = ttk.Entry(
            run, textvariable=self.var_outdir, state="readonly", width=24,
            style=ui_widgets.style_name(bundle, "entry"),
        )
        self.entry_outdir.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        self.output_note = ttk.Label(
            run,
            text="Each resize gets its own numbered run folder here. "
                 "Change the location in Preferences & Data.",
            style=ui_widgets.style_name(bundle, "secondary_label"),
            justify=tk.LEFT,
            wraplength=OUTPUT_NOTE_WRAP,
        )
        self.output_note.grid(row=1, column=0, columnspan=2, sticky="w", pady=(2, 0))

        ttk.Separator(run, orient=tk.HORIZONTAL,
                      style=ui_widgets.style_name(bundle, "separator")).grid(
            row=2, column=0, columnspan=2, sticky="ew", pady=(4, 4))

        # Resize Covers is the primary action: it leads the run row and is the
        # panel's default button, exactly as TTS's Start is. Pause, Resume,
        # Cancel and Retry Failed belong to the shared control bar beside it,
        # which offers each of them exactly when the approved availability
        # rules say it is meaningful.
        self.run_row = ttk.Frame(run, style=ui_widgets.style_name(bundle, "surface"))
        self.run_row.grid(row=3, column=0, columnspan=2, sticky="ew")
        self.run_row.columnconfigure(0, weight=1)
        self.btn_convert = ttk.Button(
            self.run_row, text="Resize Covers", command=self.start_resize,
            default="active", width=14, style=ui_widgets.action_style(bundle, "run"))
        self.btn_convert.grid(row=0, column=0, sticky="w")
        # The shared run controls and status view (progress, stage, ETA),
        # directly beneath the primary action. The adapter is rebuilt for each
        # run -- one run, one event stream, one estimate -- so this container
        # holds its place in the layout.
        self.job_area = ttk.Frame(self.run_row, style=ui_widgets.style_name(bundle, "surface"))
        self.job_area.grid(row=1, column=0, sticky="ew", pady=(4, 0))
        self.job_area.columnconfigure(0, weight=1)

        # ---- Activity: the one Summary | Detailed log --------------------- #
        # Built once and handed to every run's JobAdapter, so a fresh adapter's
        # empty first render can never drop an earlier run's lines -- the same
        # contract TTS, MP3 Tool, M4B Maker and M4B Metadata Editor share. The
        # worker's own transcript goes to Detailed (log_write), never Summary.
        act = self.activity
        act.columnconfigure(0, weight=1)
        act.rowconfigure(1, weight=1)
        bar = ttk.Frame(act, style=ui_widgets.style_name(bundle, "surface"))
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        bar.columnconfigure(0, weight=1)
        self.activity_note = ttk.Label(
            bar,
            text="Summary: progress and results.  Detailed: every step.",
            style=ui_widgets.style_name(bundle, "secondary_label"),
            justify=tk.LEFT,
            wraplength=ACTIVITY_NOTE_MIN_WRAP,
        )
        self.activity_note.grid(row=0, column=0, sticky="w")
        self.btn_clear_log = ttk.Button(
            bar, text="Clear Log", command=self.clear_log,
            style=ui_widgets.action_style(bundle, "clear_log"))
        self.btn_clear_log.grid(row=0, column=1, sticky="e", padx=(8, 0))
        self.log = job_ui.SummaryDetailsView(
            act, theme=bundle, height=LOG_HEIGHT, width=LOG_WIDTH_CHARS,
            details_label="Detailed", limit=LOG_LIMIT)
        self.log.frame.grid(row=1, column=0, sticky="nsew")

        self.bind("<Configure>", self._on_panel_configure, add="+")

        # The worker->GUI queue is a drain on the one pump, not a second chain.
        self._pump.add_drain(self._drain_worker_queue)
        self._install_jobs(IDLE_RUN_ID, ())
        # Measured once everything exists, then placed; the first <Configure>
        # of a mapped panel re-decides the arrangement for the real size.
        self._measure_layout()
        self._apply_layout("columns")
        self._pump.start()

    # ------- the imported list (owned by the shared manager) -------

    @property
    def manager(self) -> ImportedFileManager:
        """The single authority on the imported list. Read it; never shadow it."""
        return self._manager

    def imported_files(self) -> list[Path]:
        """The imported paths, in list order, from the manager's snapshot.

        Main thread only, and the list it returns is a plain copy: what a run
        freezes is this value, so a later import mutates the manager and never
        a run that has already started.
        """
        return [imported.path for imported in self._manager.snapshot().files]

    def _on_browser_selection(self, occurrence_ids) -> None:
        """Keep the shared list showing the selection the browser just made.

        The manager already has it — the browser wrote there first. This only
        repaints the importer's own rows so the two views of one selection do
        not disagree on screen.
        """
        self.importer.list.select(occurrence_ids)

    # ------- the run: what it is, and who is driving it -------

    @property
    def run_snapshot(self):
        """The frozen configuration of the current or most recent run, if any."""
        return self._snapshot

    @property
    def run_result(self):
        """How the most recent run was settled, or ``None`` before the first."""
        return self._result

    @property
    def job_controller(self):
        """The cooperative controller of the current run, or ``None``."""
        return self._controller

    @property
    def job_estimator(self):
        """The current run's rolling estimate, or ``None`` before the first run."""
        return self._estimator

    def destinations(self) -> dict:
        """Occurrence id to planned destination, for the frozen standard run.

        Empty for the two source-side modes, which place each output beside its
        own source at the moment it is written and therefore have no plan to
        make in advance.
        """
        return dict(self._destinations)

    def _install_jobs(self, run_id: str, item_ids) -> None:
        """Point the shared run controls at one run. Main thread only.

        A run owns its event stream and its estimate, and neither can be rebound,
        so a new run gets a new adapter in the same container. The retired one is
        closed once the new one is in place, which is what drops its drain — the
        pump keeps exactly one job drain however many runs a session performs.

        v0.8.2 Checkpoint 5: **build, swap, retire** (the MP3 Tool's and TTS's
        order). The new adapter is built completely -- constructed, dressed,
        placed, rendered and registered -- while the previous one is untouched and
        live; only then do plain assignments make it the panel's, and the previous
        one is retired as cleanup. If building fails, :class:`_AttemptNotStarted`
        is raised and nothing has changed: the previous job area, its run, its
        result and its Retry Failed are exactly as they were.
        """
        previous = getattr(self, "jobs", None)
        event_q: queue.Queue = queue.Queue()
        estimator = job_reporting.EtaEstimator(run_id, clock=self._clock)
        bundle = self.appearance_bundle
        # --- BUILD -------------------------------------------------------------- #
        try:
            jobs = job_ui.JobAdapter(
                self.job_area,
                run_id=run_id,
                pump=self._pump,
                theme=bundle,
                pull=main_thread.queue_pull(event_q),
                estimator=estimator,
                item_ids=item_ids,
                on_pause=self.pause,
                on_resume=self.resume,
                on_cancel=self.cancel,
                on_retry=self.retry_failed,
                # The panel's one persistent Summary/Detailed log in Activity, not a
                # fresh view per adapter: the adapter renders into it, and neither
                # places nor closes it.
                views=self.log,
            )
        except Exception as exc:  # noqa: BLE001 - JobAdapter undoes its own failed construction
            raise _AttemptNotStarted(f"the job area could not be built ({type(exc).__name__}: {exc})") from exc
        try:
            jobs.frame.grid(row=0, column=0, sticky="nsew")
            # One progress model, not two: the panel's indicator *is* the shared
            # status view's, so nothing can draw a second, disagreeing bar.
            progress = jobs.status.indicator
            # Per-instance restyling only, the way MP3 Tool and the M4B Metadata
            # Editor do it: the shared indicator stays generic for every panel that
            # has not adopted the compact system, but inside this one an unstyled
            # native frame would be a light island in Dark. Aqua's names inherit
            # native control layouts, with the same semantic surface colors.
            progress.frame.configure(style=ui_widgets.style_name(bundle, "card"))
            progress.bar.configure(style=ui_widgets.style_name(bundle, "progressbar"),
                                   length=PROGRESS_BAR_LENGTH)
            progress.label.configure(style=ui_widgets.style_name(bundle, "secondary_label"))
            # Same rule as the import status: long run text wraps, never widens.
            # The status line sits on the section surface, so it takes the same
            # secondary-label style as its neighbours rather than the shared
            # view's window-toned status style (a visible sliver otherwise).
            for label in (jobs.status.label_stage, jobs.status.label_status):
                label.configure(wraplength=STATUS_WRAP)
            jobs.status.label_status.configure(
                style=ui_widgets.style_name(bundle, "secondary_label"))
            jobs.render()
            # Registered after the adapter's own render (as TTS does since v0.8.2 CP4): a run's job area first applies
            # the lock matrix at the run's first state, so a run accepted from a locked preparation is never unlocked
            # and locked again in between. The job area built at construction renders once more with them.
            jobs.register_inputs(self.importer, self.browser)
            jobs.register_options(self)
            if previous is None:
                jobs.render()
        except Exception as exc:  # noqa: BLE001 - the half-built adapter goes; the previous one stays
            self._retire_adapter(jobs)
            raise _AttemptNotStarted(f"the job area could not be built ({type(exc).__name__}: {exc})") from exc
        # --- SWAP: plain assignments, nothing that can fail half-way ------------ #
        self.jobs = jobs
        self._event_q = event_q
        self._estimator = estimator
        self.progress = progress
        # --- RETIRE: cleanup, never a decision ---------------------------------- #
        problems: list[str] = []
        if previous is not None:
            problems.extend(self._retire_adapter(previous))
        try:
            self._arrange_job_controls()
        except Exception as exc:  # noqa: BLE001 - layout only; the job area works without it
            problems.append(f"layout: {type(exc).__name__}: {exc}")
        if problems:
            self.log.append_detail(f"The previous job area was not fully retired: {'; '.join(problems)}")

    def _retire_adapter(self, adapter) -> tuple[str, ...]:
        """Close an adapter the panel does not (or no longer) own and take its frame down. Main thread; never raises.

        Each step is tried on its own, so one failure cannot skip the next: ``close`` drops the adapter's pump drain
        first (one pump, one job drain), then the frame is destroyed; a frame Tk will not destroy is taken out of the
        layout and its progress bar stopped. Returns one line per failed step for the caller to report once.
        """
        problems: list[str] = []
        try:
            adapter.close()
        except Exception as exc:  # noqa: BLE001 - reported by the caller; the frame must still go
            problems.append(f"close: {type(exc).__name__}: {exc}")
            try:
                self._pump.remove_drain(adapter.drain)
            except Exception:  # noqa: BLE001
                pass
        try:
            adapter.frame.destroy()
        except Exception as exc:  # noqa: BLE001 - reported by the caller
            problems.append(f"destroy: {type(exc).__name__}: {exc}")
            for fallback in (adapter.frame.grid_forget, adapter.frame.lower):
                try:
                    fallback()
                    break
                except Exception:  # noqa: BLE001 - try the next way of getting it out of sight
                    continue
            try:
                adapter.status.indicator.bar.stop()
            except Exception:  # noqa: BLE001
                pass
        return tuple(problems)

    def _publish(self, event) -> None:
        """Hand one produced event to the queue the shared adapter drains.

        Called from whichever thread produced it — the worker for progress and
        failures, the main thread for a button press that moved the controller.
        A queue is the only thing that crosses that boundary.
        """
        self._event_q.put(event)

    def _on_state(self, snapshot) -> None:
        """The controller's listener: copy its state into the event stream.

        The reporter mints the event *from this snapshot*, so the UI can never
        show a state the controller did not actually reach.
        """
        reporter = self._reporter
        if reporter is not None:
            reporter.state_changed(snapshot)

    def pause(self) -> None:
        """Ask the run to pause at its next boundary between images."""
        controller = self._controller
        if controller is not None:
            controller.request_pause()

    def resume(self) -> None:
        """Return a paused run to running and wake its worker."""
        controller = self._controller
        if controller is not None:
            controller.resume()

    def retry_failed(self):
        """Re-run only the retryable failures, against the exact original run.

        Everything comes from the settled :class:`~act.core.jobs.RunResult`:
        the snapshot the run was accepted with, the failures it actually
        recorded, and the destinations that run planned. Nothing is read from the
        imported list, the widgets or the configuration as they stand now — which
        is what keeps a retried item landing where it would originally have
        landed, and what stops it overwriting an output that already succeeded.
        """
        result = self._result
        if (result is None or self._closed or self._busy.is_set() or self._preparing is not None
                or not result.has_retryable):
            return None
        request = result.retry()
        try:
            return self._launch(request.snapshot, request.item_ids)
        except _AttemptNotStarted as exc:
            self._not_started(exc)
            return None

    def set_locked(self, locked: bool) -> None:
        """The shared lock matrix's hook onto this panel's own option controls."""
        self.disable_inputs(bool(locked))

    # ------- dialogs and confirmations, all on the owner thread -------

    def _choose_files(self) -> tuple[str, ...]:
        """The Add Files dialog. Order is the dialog's, and it is preserved."""
        chosen = tuple(filedialog.askopenfilenames(
            parent=self,
            title="Select cover images",
            initialdir=str(settings.remembered_dir(KEY_INPUT_DIR)),
            filetypes=cover_plan.image_filetypes(),
        ) or ())
        # Remembered only once the import commits (_settle_import_dir).
        self._pending_input_dir = settings.selected_dir(chosen, is_file=True)
        return chosen

    def _choose_folder(self) -> tuple[str, ...]:
        """The Add Folder dialog. One root, returned as the tuple the seam wants."""
        chosen = filedialog.askdirectory(
            parent=self,
            title="Select a folder of cover images",
            initialdir=str(settings.remembered_dir(KEY_INPUT_DIR)),
            mustexist=True,
        )
        self._pending_input_dir = settings.selected_dir(chosen, is_file=False)
        if not chosen:
            return ()
        return (str(chosen),)

    def _settle_import_dir(self, outcome) -> None:
        """The importer's outcome hook: remember the import dialog's folder once its selection
        committed, forget it otherwise (v0.8.1: a declined or rejected selection is never remembered)."""
        accepted = import_ui.import_choice_accepted(outcome)
        if accepted is None:
            return
        folder, self._pending_input_dir = self._pending_input_dir, None
        if accepted and folder:
            settings.set(KEY_INPUT_DIR, folder)

    def _confirm_broad_root(self, roots) -> bool:
        """Asked before a scan thread exists, so declining starts no worker."""
        listed = "\n".join(str(entry) for entry in roots)
        return ui_widgets.ask_confirm(
            self,
            "Scan a very broad folder?",
            "This covers a whole drive or your home folder:\n\n"
            f"{listed}\n\nScanning it can take a long time. Continue?",
        )

    def _confirm_large_result(self, outcome) -> bool:
        """Answered after the scan and before anything is committed."""
        return ui_widgets.ask_confirm(
            self,
            "Add a large number of images?",
            f"{outcome.proposed_count:,} images are ready to be added.\n\n"
            "Adding this many at once can make the list slow to work with. "
            "Add them?",
        )

    # ------- UI callbacks -------

    def _on_source_side_change(self):
        """Enable the two choices only while source-side mode is on.

        Turning the mode off also resets the action to numbered copies, so a
        Replace selection can never survive as a hidden active mode.
        """
        on = bool(self.var_source_side.get())
        if not on:
            self.var_source_action.set(cover_plan.ACTION_NUMBERED)
        state = tk.NORMAL if on else tk.DISABLED
        for widget in (self.rb_numbered, self.rb_replace):
            widget.configure(state=state)

    def effective_mode(self) -> str:
        """The route this panel would actually take right now.

        Replacement requires the toggle *and* the radio; either alone yields a
        safe mode, so a stale radio value behind a switched-off toggle is inert.
        """
        if not self.var_source_side.get():
            return cover_plan.MODE_STANDARD
        return (cover_plan.ACTION_REPLACE if self.var_source_action.get() == cover_plan.ACTION_REPLACE
                else cover_plan.ACTION_NUMBERED)

    def confirm_replacement(self, count: int) -> bool:
        """The approved strong confirmation. Required once per replace run.

        Cancel is the default and holds focus, Escape and the window close both
        cancel, and there is no remembered or suppressible path — the dialog is
        rebuilt for every run.
        """
        return _ask_replacement(
            self,
            REPLACEMENT_TITLE,
            replacement_message(count),
            replacement_button_label(count),
            theme=self.appearance_bundle,
        )

    def _gate_replacement(self, files):
        """The complete replacement chain, or ``None`` if it does not open.

        Every source is validated *before* the dialog, so the count shown is the
        count that can actually be processed and a rejected import can never
        reach the replacement boundary. Both a first run and a retry come through
        here, which is why the confirmation is asked for from exactly one place
        and a retry can never inherit an earlier answer.
        """
        try:
            validated = cover_plan.validated_replacement_sources(files)
        except output_paths.OutputPathError as exc:
            messagebox.showerror("Cannot replace originals", exc.message)
            return None
        if not self.confirm_replacement(len(validated)):
            self._log_q.put(("log", "\nReplacement cancelled. Nothing was changed.\n"))
            return None
        return validated

    def start_resize(self):
        if self._closed or self._busy.is_set() or self._preparing is not None:
            return
        # The manager's snapshot is the input, captured here on the main thread.
        # Everything below works on this frozen copy.
        files = self.imported_files()
        if not files:
            messagebox.showwarning("No files", "Please import images first.")
            return

        # The text as typed (v0.7.2, ACT72-025): the spinbox's range limits only its arrows.
        size, problem = cover_plan.target_size_problem(self.entry_size.get())
        if problem:
            messagebox.showerror("Bad size", problem + " Nothing was started.")
            return

        mode = self.effective_mode()
        self._run_count += 1
        # Decision 9A, in one call: the imported list, the catalog, the import
        # options, the effective configuration and every output-affecting setting
        # are copied here, on the main thread, and never consulted again.
        snapshot = capture_run(
            snapshot_id=f"cover-run-{self._run_count}",
            files=self._manager,
            catalog=self.import_catalog,
            import_options=self.importer.options.options(),
            effective_config=self._effective_config,
            tool_options=cover_plan.freeze_cover_options(size, self.var_letterbox.get(), mode),
            created_at=float(self._clock()),
        )

        if mode == cover_plan.MODE_STANDARD:
            # Only the standard route reserves a run; an exception-mode
            # operation must not leave an unused numbered folder behind.
            # v0.8.2 Checkpoint 5: the reservation and every destination are
            # decided on the preparation worker (:func:`prepare_run`), from this
            # frozen snapshot, through the same planners; the pump adopts the plan.
            self._start_preparation(snapshot)
            return None

        where = ("beside each source image"
                 if mode == cover_plan.ACTION_NUMBERED else "over each original")
        self._log_q.put(("log", f"\nWriting {where}.\n"))
        try:
            return self._launch(snapshot, snapshot.item_ids, destinations={})
        except _AttemptNotStarted as exc:
            self._not_started(exc)
            return None

    # ------- the preparation: Tk side (v0.8.2 Checkpoint 5) -------

    def _start_preparation(self, snapshot) -> bool:
        """Show "Preparing job…" and hand the standard run's reservation and planning to a worker. Main thread.

        The configuration in force at the press is the one the reservation resolves its base from, even if
        Preferences change while the worker prepares (the press used to reserve at once, with the same answer).
        """
        run_config = shared_config.get_effective()
        self._preparations += 1
        preparation = prep.Preparation(label=PREPARATION_LABEL, inputs=PreparationInputs(snapshot=snapshot, run_config=run_config),
                                       number=self._preparations)
        self._preparing = preparation
        try:
            self._show_preparing(preparation)
            thread = self._thread_factory(lambda: prepare_run(preparation, self._post_preparation),
                                          f"cover-prepare-{self._preparations}")
            # The worker waits (bounded) until the pump's next tick has painted the press (_release_painted).
            thread.start()
        except Exception as exc:  # noqa: BLE001 - nothing was reserved yet; the panel must not stay locked
            if self._preparing is preparation:
                self._preparing = None
                left = preparation.withdraw()
                if left is not None:  # an inline body may already have offered its plan
                    self._release_unadopted(left)
                self._end_preparation(STATUS_PREPARATION_FAILED,
                                      "The resize could not be prepared, so it was not started.",
                                      f"preparation worker could not start: {type(exc).__name__}: {exc}")
                messagebox.showerror("Resize not started", _NOT_PREPARED)
            return False
        return True

    def _show_preparing(self, preparation: prep.Preparation) -> None:
        """Lock the workspace and options, offer Cancel, and say "Preparing job…". Main thread only.

        The job area keeps the previous run's adapter: its stream, result and Retry Failed stay untouched behind this
        presentation and come back with one ``jobs.render()`` if the preparation ends without a run.
        """
        jobs = self.jobs
        jobs.locks.apply(JobState.RUNNING)
        jobs.controls.apply(JobState.RUNNING)
        # Cancel is the one control a preparation honours; Pause has no checkpoint to wait at here.
        pause = jobs.controls.buttons.get(JobAction.PAUSE)
        if pause is not None:
            try:
                pause.configure(state="disabled")
            except tk.TclError:
                pass
        jobs.status.apply(ProgressView(ProgressMode.INDETERMINATE, label=STATUS_PREPARING),
                          stage=f"Preparing {preparation.inputs.file_count} image(s): planning output names")
        jobs.status.set_eta("")
        jobs.status.set_status(STATUS_PREPARING)

    def _post_preparation(self, message: prep.PreparationMessage) -> None:
        """The preparation worker's one way to speak: the panel's existing worker queue (any thread)."""
        self._log_q.put((PREPARATION_MESSAGE, message))

    def _release_painted(self) -> None:
        """Let a waiting preparation worker start, once Tk has painted the press. Main thread, from the one drain.

        The first drain after a press flushes Tk's pending redraw of "Preparing job…" and then tells the worker the
        press is painted: CPU-bound planning competes with Tk for the GIL, so the repaint goes first (v0.8.2
        Checkpoint 2's measurement). Through the one pump, so this panel schedules no callback of its own.
        """
        waiting = self._preparing
        if waiting is not None and not waiting.painted.is_set():
            try:
                self.update_idletasks()
            except tk.TclError:
                pass
            waiting.painted.set()

    def _handle_preparation(self, message: prep.PreparationMessage) -> None:
        """One message of a preparation worker, from the one drain. Main thread only; never raises."""
        current = message.preparation is self._preparing
        try:
            self._on_preparation(message)
        except Exception as exc:  # noqa: BLE001 - one bad message must not stop the drain that frees the panel
            # The current preparation's ending must free the panel even if handling it failed part-way, as long as no
            # run took over; a plan it offered is released off Tk.
            if current and not self._busy.is_set() and not self._closed:
                if self._preparing is message.preparation:
                    self._preparing = None
                left = message.preparation.withdraw()
                if left is not None:
                    self._release_unadopted(left)
                try:
                    self._end_preparation(STATUS_PREPARATION_FAILED,
                                          "The resize could not be prepared, so it was not started.",
                                          f"{type(exc).__name__}: {exc}")
                except Exception:  # noqa: BLE001 - the drain must keep running
                    pass

    def _on_preparation(self, message: prep.PreparationMessage) -> None:
        """Adopt a finished plan and start the run, or end the preparation. Main thread only.

        A message from any preparation but the current one is stale: it is never acted on, and a plan it offered is
        taken back and its reservation released. A plan Cancel or Close withdrew is never adopted, so no resize
        starts.
        """
        preparation = message.preparation
        if self._closed or preparation is not self._preparing:
            left = preparation.withdraw()
            if left is not None:
                self._release_unadopted(left)
            return
        kind = message.kind
        if kind == prep.PROGRESS:
            if message.total and not preparation.cancel_requested.is_set():
                percent = min(100, int(100 * message.done / message.total))
                # Only the stage line changes: one Tcl call, which must win the GIL back from the planning worker.
                try:
                    self.jobs.status.var_stage.set(
                        f"Preparing {preparation.inputs.file_count} image(s): planning output names ({percent}%)")
                except tk.TclError:
                    pass
            return
        self._preparing = None
        if kind == prep.PREPARED:
            prepared = preparation.adopt()
            if prepared is not None:
                self._adopt(preparation, prepared)
                return
            kind = prep.CANCELLED
        if kind == prep.CANCELLED or preparation.cancel_requested.is_set():
            self._end_preparation(STATUS_PREPARATION_CANCELLED,
                                  "Cancelled before anything was started; nothing was created.",
                                  "preparation cancelled")
            return
        if kind == prep.REFUSED:
            # The shared output rules' own refusal, under the same dialog title and text the press showed when it
            # reserved and planned on Tk.
            self._end_preparation(STATUS_PREPARATION_FAILED, f"Resize not started: {message.text}",
                                  message.detail or message.text)
            messagebox.showerror("Output folder", message.text)
            return
        # Anything else is a fault, with this tool's own words for it.
        self._end_preparation(STATUS_PREPARATION_FAILED, f"Resize not started: {_NOT_PREPARED}",
                              message.detail or _NOT_PREPARED)
        messagebox.showerror("Resize not started", _NOT_PREPARED)

    def _end_preparation(self, status: str, line: str, detail: str) -> None:
        """Put the job area back exactly as the previous run left it, then say why nothing started."""
        self.jobs.render()
        self.jobs.status.set_status(status)
        self.log.append(line, detail)

    def _adopt(self, preparation: prep.Preparation, prepared: PreparedRun) -> None:
        """The prepared plan becomes the run. Main thread only; never raises.

        If the new attempt's job area cannot be built, nothing changed hands: the preparation ends as a failed one
        does -- the previous run, its result, its output folder and Retry Failed untouched, the panel unlocked, the
        error shown -- and the reservation nobody will use is released off the Tk thread.
        """
        try:
            self._launch(preparation.inputs.snapshot, preparation.inputs.snapshot.item_ids,
                         destinations=prepared.destinations, reservation=prepared.reservation)
        except Exception as exc:  # noqa: BLE001 - _AttemptNotStarted, or anything before the run took over
            if self._busy.is_set():
                raise  # the attempt owns the run: _launch settles its own failures from there on
            self._release_unadopted(prepared)
            text = "The resize could not be started, so nothing was created."
            detail = exc.detail if isinstance(exc, _AttemptNotStarted) else f"{type(exc).__name__}: {exc}"
            self._end_preparation(STATUS_PREPARATION_FAILED, text, detail)
            messagebox.showerror("Resize not started", text)

    def _release_unadopted(self, prepared: PreparedRun) -> None:
        """Release the still-empty run folder of a plan nobody will run, **off the Tk thread**. Main thread.

        A plan offered and then withdrawn (Cancel, Close, a stale ending) or one whose run could not be set up hands
        its reservation here exactly once -- the preparation's ``withdraw`` and ``adopt`` decide that under its
        lock -- and a short-lived worker removes the folder only while it is still empty
        (``output_paths.release_if_empty``: links and anything inside are left alone; no source is ever touched). The
        call returns at once whatever the storage does; the worker needs neither Tk nor the pump.
        """
        reservation = prepared.reservation
        self._releases += 1

        def release() -> None:
            try:
                output_paths.release_if_empty(reservation)
            except Exception:  # noqa: BLE001 - release_if_empty never raises; still, a worker must not
                pass

        try:
            self._thread_factory(release, f"cover-release-{self._releases}").start()
        except Exception as exc:  # noqa: BLE001 - an empty folder left behind is harmless; a frozen window is not
            if not self._closed:
                self.log.append_detail(
                    f"An unused, empty run folder was left in place: {reservation.run_directory} "
                    f"({type(exc).__name__}: {exc})")

    def _not_started(self, exc: _AttemptNotStarted) -> None:
        """A numbered, replacement or retry attempt whose job area could not be built. Nothing changed; say so."""
        text = "The resize could not be started, so nothing was changed."
        self.log.append(text, exc.detail)
        messagebox.showerror("Resize not started", text)

    def _settle_unstarted(self, snapshot, controller, reporter, exc: BaseException) -> None:
        """The resize worker could not be started (v0.8.2 Checkpoint 5). A job failure, never retryable.

        Main thread. No image was read and nothing was written, so the attempt settles FAILED through the same
        result and ``done`` messages a finished worker sends, and the drain unlocks the panel.
        """
        detail = f"the resize worker could not be started: {type(exc).__name__}: {exc}"
        message = "The resize run could not be started."
        if controller.state is JobState.IDLE:
            controller.start()  # a run that never started cannot fail; IDLE -> RUNNING -> FAILED
        fatal = FailureRecord(
            item_id=None, stage=cover_processing.STAGE_RESIZE, display_message=message,
            technical_detail=detail, retryable=False, snapshot_id=snapshot.snapshot_id)
        settled = RunResult.settle(
            snapshot, FailureLog(snapshot_id=snapshot.snapshot_id, records=(fatal,)), completed_ids=())
        reporter.failure(message, detail, stage=cover_processing.STAGE_RESIZE)
        final = controller.fail(message, detail)
        reporter.completed(final)
        self._log_q.put((cover_processing.RESULT_MESSAGE, settled))
        self._log_q.put(("done", f"\n{message}\n"))

    def _launch(self, snapshot, item_ids, *, destinations=None, reservation=None):
        """Accept one run — first attempt or retry — and hand it to a worker.

        The frozen snapshot decides everything: which occurrences run, in which
        order, at what size, in which mode, and where each output goes. A retry
        re-uses the destinations its original run planned, so a retried item
        lands exactly where it would have landed and cannot take a name an
        earlier success already occupies.

        v0.8.2 Checkpoint 5: nothing of the panel's run state changes until the
        new attempt's job area is built (:meth:`_install_jobs` raises
        :class:`_AttemptNotStarted` before that, with the previous run, result,
        output folder and Retry Failed untouched). *reservation* is the adopted
        standard run's, whose folder becomes the run's output folder only then.
        After that the attempt owns the run: a resize worker that cannot start
        settles it FAILED and unlocks the panel.
        """
        wanted = tuple(item_ids)
        sources = {entry.occurrence_id: entry.path for entry in snapshot.files.files}
        files = [sources[occurrence_id] for occurrence_id in wanted]
        mode = snapshot.tool_options["mode"]

        if mode == cover_plan.ACTION_REPLACE:
            validated = self._gate_replacement(files)
            if validated is None:
                return None
            files = validated

        controller = job_control.JobController(
            snapshot.snapshot_id, listener=self._on_state, cancel_clock=time.monotonic)
        reporter = job_reporting.JobReporter.for_run(
            snapshot, clock=self._clock, publish=self._publish)
        # BUILD (raises _AttemptNotStarted with nothing changed), SWAP, RETIRE.
        self._install_jobs(snapshot.snapshot_id, snapshot.item_ids)
        # From here the attempt owns the run.
        if destinations is not None:
            self._destinations = dict(destinations)
            # A fresh run (a retry brings no destinations): the previous run can no longer be retried.
            self._run_folder = None if reservation is None else reservation.run_directory
            self._run_folders.superseded(self._run_folder)
        if reservation is not None:
            self._last_run_dir = reservation.run_directory
            self.var_outdir.set(str(reservation.run_directory))
            self._log_q.put(("log", f"\nOutput folder: {reservation.run_directory}\n"))
        self._snapshot = snapshot
        self._result = None
        self._attempt += 1
        self._controller = controller
        self._reporter = reporter

        params = {
            "size": snapshot.tool_options["size"],
            "letterbox": snapshot.tool_options["letterbox"],
            "mode": mode,
            "files": files,
            "run_dir": self._last_run_dir if mode == cover_plan.MODE_STANDARD else None,
            "planner": None,
            "source_planner": (None if mode == cover_plan.MODE_STANDARD
                               else output_paths.SourceSidePlanner()),
            "item_ids": wanted,
            "destinations": dict(self._destinations),
            "snapshot": snapshot,
            "controller": self._controller,
            "reporter": self._reporter,
            # Timing travels back as data, never as a shared estimator: the
            # worker is handed the clock and the two labels it needs to stamp a
            # measurement, and nothing it can mutate.
            "clock": self._clock,
            "run_id": snapshot.snapshot_id,
            "attempt": self._attempt,
        }

        self._busy.set()
        self._cancel_event.clear()
        runner = self._job_runner
        try:
            self._controller.start()
            if mode == cover_plan.MODE_STANDARD and self._last_run_dir is not None:
                self._reporter.output_location(self._last_run_dir)
            self._reporter.progress(0, len(files), stage=cover_processing.STAGE_RESIZE)
            self.disable_inputs(True)
            self._worker = (self.run_resize_in_thread(params) if runner is None
                            else runner(self, params))
        except Exception as exc:  # noqa: BLE001 - a worker that never started must still end the attempt
            if self._controller is not controller or controller.is_terminal:
                raise  # an inline runner that ran (and ended) the attempt itself failed afterwards
            self._worker = None
            self._settle_unstarted(snapshot, controller, reporter, exc)
            if reservation is not None:
                self._release_unadopted(PreparedRun(reservation=reservation, destinations={}))
            return None
        return self._worker

    def run_resize_in_thread(self, params: dict):
        """Start the processing worker. The one place a resize thread is made."""
        worker = threading.Thread(target=self.resize_worker, args=(params,),
                                  daemon=True, name="cover-resize")
        worker.start()
        return worker

    def cancel(self):
        # v0.8.2 Checkpoint 5: during a preparation there is no run yet. Cancel asks the preparation worker to stop at
        # its next checkpoint and says so at once; the panel ends the preparation when the worker acknowledges (its
        # empty run folder released, nothing started, the previous run as it was). A plan already offered is taken
        # back here and its empty folder released off Tk, so it can never start.
        preparation = self._preparing
        if preparation is not None:
            if preparation.cancel_requested.is_set():
                return
            left = preparation.withdraw()
            if left is not None:
                self._release_unadopted(left)  # off Tk: Cancel never waits on the output storage
            if not self._closed:
                self.jobs.controls.apply(JobState.CANCEL_REQUESTED)
                self.jobs.status.set_status(STATUS_CANCELLING_PREPARATION)
            return
        if not self._busy.is_set() or self._cancel_event.is_set():
            return
        self._cancel_event.set()
        controller = self._controller
        if controller is not None:
            # Cooperative, and it wakes a worker already waiting at a paused
            # checkpoint. Nothing is suspended or killed.
            controller.request_cancel()
        self._log_q.put(("log", "Cancelling… will stop after the current image.\n"))

    def disable_inputs(self, state: bool):
        """Lock or unlock this panel's inputs and processing options.

        Which states lock is not decided here — the shared matrix decided it, and
        the shared lock group calls this through :meth:`set_locked` whenever a
        run moves. It stays callable directly because locking is also what stops
        a *new* import starting mid-resize.
        """
        # The imported list and the import options lock as one unit through the
        # adapter. The import *status* bar deliberately does not: a scan that was
        # already running when a resize started can still be cancelled, and that
        # cancellation reaches the coordinator only — never this panel's
        # processing cancel event.
        self.importer.set_locked(state)
        # The browser locks its selection with them; changing *view* stays
        # available, because looking at the queue mutates nothing.
        self.browser.set_locked(state)
        widgets = [
            self.entry_size,
            self.chk_letterbox,
            self.btn_convert,
        ]
        widgets.append(self.chk_source_side)
        for w in widgets:
            w.configure(state=tk.DISABLED if state else tk.NORMAL)
        # The two source-side choices follow the toggle, not the busy state, so
        # they never come back enabled while the mode is off.
        if state:
            for w in (self.rb_numbered, self.rb_replace):
                w.configure(state=tk.DISABLED)
        else:
            self._on_source_side_change()
        # The destination display is never typeable; it only greys out.
        self.entry_outdir.configure(state=tk.DISABLED if state else "readonly")

    def _render_job_events(self) -> None:
        """Render every job event already published, now (main thread). Bounded; each drain renders what it took."""
        jobs = getattr(self, "jobs", None)
        if jobs is None:
            return
        for _ in range(1000):
            if not jobs.drain():
                return

    def log_write(self, text: str, *, summary: bool = False) -> None:
        """Add the worker's own transcript text to the Activity log.

        Detailed only by default -- the per-image transcript is technical
        detail, and Summary is the shared adapter's own projection of the run.
        ``summary=True`` puts a line in both panes; the run's closing line uses
        it, so "All done." / "Cancelled." is visible without switching tabs.
        Blank lines the worker uses as spacing are dropped: each view line is
        already its own row.
        """
        lines = [line for line in str(text).splitlines() if line.strip()]
        if self._closed or not lines:
            return
        if summary:
            for line in lines:
                self.log.append(line)
        else:
            self.log.append_detail(lines)

    def clear_log(self) -> None:
        """Clear the visible Summary + Detailed text only. The run's own event
        stream, the session log and any settled result are untouched."""
        if not self._closed:
            self.log.clear()

    # ------- worker -> GUI queue drain (main thread, on the one pump) -------

    def _drain_worker_queue(self):
        """Drain the processing worker's queue. Registered once, on the pump.

        This is the same body the panel's own ``after(150, ...)`` chain used to
        run; what changed is that it no longer reschedules itself. The single
        :class:`~act.ui.main_thread.MainThreadPump` calls it on every tick, alongside
        the import poller, so exactly one Tk callback is ever outstanding.
        """
        self._release_painted()
        try:
            while True:
                kind, payload = self._log_q.get_nowait()
                if kind == PREPARATION_MESSAGE:
                    self._handle_preparation(payload)
                elif kind == "log":
                    self.log_write(payload)
                elif kind == "progress":
                    try:
                        self.progress.update(*payload)
                    except tk.TclError:  # pragma: no cover - a destroyed indicator
                        pass
                elif kind == cover_processing.TIMING_MESSAGE:
                    self._record_timing(payload)
                elif kind == cover_processing.RESULT_MESSAGE:
                    self._settle(payload)
                elif kind == "done":
                    # The run's own lines first, then this closing line under them (v0.7.2, ACT72-018): the ending event
                    # was published before this line was queued, but the job drain had not rendered it yet.
                    self._render_job_events()
                    self.log_write(payload, summary=True)
                    self._finish_idle()
        except queue.Empty:
            pass

    def _record_timing(self, sample: TimingSample) -> bool:
        """Apply one measured duration to this run's estimate. Main thread only.

        Reached only from the drain above, which the one pump calls on the thread
        that owns the widgets — so this is the single place any estimator is ever
        mutated, and the worker never holds one at all.

        A sample is dropped, inertly, if the panel has closed, if it belongs to a
        run this panel has moved on from, or if it belongs to an earlier attempt
        of the same run. None of those is an error: the sample simply describes
        work whose estimate no longer exists.
        """
        if self._closed:
            return False
        estimator = self._estimator
        if estimator is None:
            return False
        if sample.run_id != estimator.run_id or sample.attempt != self._attempt:
            return False
        return estimator.record(sample.category, sample.duration) is not None

    def _settle(self, result) -> None:
        """Take the settled run and let the shared controls offer what it allows.

        The result is the only authority on what failed and what may be retried;
        this panel keeps no rival list beside it.
        """
        self._result = result
        jobs = getattr(self, "jobs", None)
        if jobs is not None and not jobs.closed:
            jobs.set_result(result)
        self._run_folders.settled(self._run_folder, keep_for_retry=bool(getattr(result, "has_retryable", False)))

    def _finish_idle(self):
        self._busy.clear()
        self._cancel_event.clear()
        self.disable_inputs(False)

    def _on_appearance_changed(self, bundle: dict) -> None:
        """Re-color every raw Tk widget a ttk style-name mutation cannot reach.

        v0.6.6 Phase 2 remediation (2026-09-27 maintainer ruling — see
        Decisions.md): this panel's entire interior is now built from
        ``self.appearance_bundle``, so almost everything below already
        repainted itself the moment ``act.ui.appearance`` reconfigured the
        ``Compact.*`` styles in place — that includes every ``Radiobutton``,
        ``Checkbutton``, ``Entry``, ``Spinbox``, ``Labelframe``, ``Treeview``
        and ``Button`` this class or its browser built with a style
        name. Only the classic Tk widgets that were colored directly rather
        than through a ttk style need this explicit call: the importer's
        withdrawn-but-live ``Listbox``; the browser's thumbnail ``Canvas``
        (the browser's own ``apply_appearance``, which also redraws its tiles'
        baked-in selection/text colors); and the Activity log's two ``Text``
        panes. Nothing is rebuilt, so no import, selection, view, setting,
        log line or run state moves.
        """
        self.appearance_bundle = bundle
        if self._closed:
            return
        importer = getattr(self, "importer", None)
        if importer is not None:
            importer.list.apply_appearance(bundle)
        browser = getattr(self, "browser", None)
        if browser is not None and not browser.closed:
            browser.apply_appearance(bundle)
        log = getattr(self, "log", None)
        if log is not None:
            log.apply_appearance(bundle)

    # ------- layout: measured, responsive, never a whole-panel scrollbar -------

    def _arrange_import_controls(self, narrow: bool = False) -> None:
        """Place the shared importer's actions and options compactly.

        Only grid positions change -- the same six buttons, the same options,
        the same commands and variables, and nothing of the importer's state.
        The six actions keep the frozen §4 order (Add Files, Add Folder, Move
        Up, Move Down, Remove, Clear All), three per row -- or two per row when
        Sources is its own narrow column (``narrow``). The import options take
        TTS's own two-row arrangement -- the file types with Include
        subfolders, then Include hidden folders with Allow duplicate files --
        or, narrow, one option per row beneath the file types.
        """
        per_row = 2 if narrow else 3
        for index, key in enumerate(key for key, _label in import_ui.ImportedFileList.ACTIONS):
            row, column = divmod(index, per_row)
            self.importer.list.buttons[key].grid_configure(
                row=row, column=column, padx=(0 if column == 0 else 4, 0),
                pady=(0 if row == 0 else 4, 0), sticky="ew")
        options = self.importer.options
        types = list(options.type_buttons.values())
        count = len(types)
        if narrow:
            # File types two to a row, then one option per row.
            for index, button in enumerate(types):
                row, column = divmod(index, 2)
                button.grid_configure(row=row, column=column, columnspan=1, sticky="w",
                                      padx=(0 if column == 0 else 8, 0),
                                      pady=(0 if row == 0 else 2, 0))
            first = (count + 1) // 2
            for row, check in enumerate((options.check_subfolders, options.check_hidden,
                                         options.check_duplicates), start=first):
                check.grid_configure(row=row, column=0, columnspan=2, sticky="w",
                                     padx=0, pady=(2, 0))
        else:
            for column, button in enumerate(types):
                button.grid_configure(row=0, column=column, columnspan=1, sticky="w",
                                      padx=(0 if column == 0 else 8, 0), pady=0)
            options.check_subfolders.grid_configure(
                row=0, column=count, columnspan=1, sticky="w", padx=(14, 0), pady=0)
            options.check_hidden.grid_configure(
                row=1, column=0, columnspan=count, sticky="w", padx=0, pady=(2, 0))
            options.check_duplicates.grid_configure(
                row=1, column=count, columnspan=1, sticky="w", padx=(14, 0), pady=(2, 0))
        options.frame.grid_configure(pady=(4, 0))
        self.importer.status.frame.grid_configure(pady=(4, 0))

    def _arrange_job_controls(self) -> None:
        """Pause | Resume above Cancel | Retry Failed: two compact rows, so Output
        & Run stays narrow enough to share a column with Resize Options at the
        920x600 minimum. Grid positions only -- the shared bar still decides
        which of them is available."""
        for index, button in enumerate(self.jobs.controls.buttons.values()):
            row, column = divmod(index, 2)
            button.grid_configure(row=row, column=column,
                                  padx=(0 if column == 0 else 4, 0),
                                  pady=(0 if row == 0 else 4, 0), sticky="ew")
        self.jobs.status.frame.grid_configure(pady=(4, 0))

    def _measure_layout(self) -> None:
        """Measure each section's natural size and each flexible region's floor.

        Every threshold :meth:`_choose_layout` uses comes from the live widgets,
        so the breakpoints follow the platform's real fonts and scaling rather
        than pixel constants. The browser asks for BROWSER_REQ_WIDTH and its
        natural rows; the log for its natural lines; each keeps a floor.
        """
        tree = self.browser.details
        self.update_idletasks()
        body = self.browser.body
        body.configure(width=BROWSER_REQ_WIDTH, height=max(1, tree.winfo_reqheight()))
        body.grid_propagate(False)
        style = ttk.Style(self)
        try:
            row_px = int(float(style.lookup(str(tree.cget("style")) or "Treeview",
                                            "rowheight") or 0))
        except (tk.TclError, ValueError):
            row_px = 0
        if row_px <= 0:
            row_px = int(tkfont.nametofont("TkDefaultFont").metrics("linespace")) + 4
        browser_give = row_px * (BROWSER_ROWS - BROWSER_FLOOR_ROWS)
        line = int(tkfont.Font(font=self.log.summary_text.cget("font")).metrics("linespace"))
        log_give = line * (LOG_HEIGHT - LOG_FLOOR_LINES)
        needs: dict = {}
        for narrow in (True, False):
            self._arrange_import_controls(narrow)
            self.update_idletasks()
            key = "sources_narrow" if narrow else "sources"
            needs[key] = (self.sources_section.winfo_reqwidth(),
                          self.sources_section.winfo_reqheight() - browser_give)
        needs["options"] = (self.options_section.winfo_reqwidth(),
                            self.options_section.winfo_reqheight())
        needs["run"] = (self.run_section.winfo_reqwidth(), self.run_section.winfo_reqheight())
        needs["browser_floor"] = max(0, self.browser.frame.winfo_reqheight() - browser_give)
        needs["log_floor"] = max(0, self.log.frame.winfo_reqheight() - log_give)
        needs["activity_floor"] = self.activity.winfo_reqheight() - log_give
        self._needs = needs
        self._arrange_import_controls(self._layout_mode == "columns")

    def _workflow_needs(self, mode: str) -> tuple[int, int]:
        """The workflow's natural width and its floor height in *mode*.

        ``sources`` heights are already floors: the browser at BROWSER_FLOOR_ROWS.
        """
        n = self._needs
        options, run = n["options"], n["run"]
        if mode == "columns":
            sources = n["sources_narrow"]
            return (sources[0] + SECTION_GAP + max(options[0], run[0]),
                    max(sources[1], options[1] + SECTION_GAP + run[1]))
        sources = n["sources"]
        if mode == "split":
            return (max(sources[0], options[0] + SECTION_GAP + run[0]),
                    sources[1] + SECTION_GAP + max(options[1], run[1]))
        return (max(sources[0], options[0], run[0]),
                sources[1] + 2 * SECTION_GAP + options[1] + run[1])

    def _browser_height(self, mode: str, height: int) -> int:
        """How tall the source browser would be in *mode* at this panel height."""
        _, flow_floor = self._workflow_needs(mode)
        room_h = height - 2 * OUTER_PAD
        if mode == "columns":
            fixed = self._needs["sources_narrow"][1] - self._needs["browser_floor"]
        else:
            fixed = flow_floor - self._needs["browser_floor"]
        return room_h - fixed

    def _choose_layout(self, width: int, height: int) -> str:
        """Pick the arrangement for a panel of this size. A pure function of it.

        Activity stays on the right whenever the workflow fits beside a usable
        log. Sources on top of the other two sections -- one vertical column
        (``wide``), or Resize Options beside Output & Run beneath it
        (``split``) -- is used only while the source browser, Sources'
        flexible region, still gets BROWSER_COMFORT_HEIGHT: a browser squeezed
        to a sliver would defeat the point of the layout. Otherwise Sources
        takes its own full-height column beside Resize Options over Output &
        Run (``columns`` -- the default and minimum windows). Only a panel too
        small for all three puts Activity underneath (``stacked``). On macOS
        (v0.8.2 Revision 51) Sources on top also needs the browser to keep its
        height in the minimum window, read from the live window
        (``ui_widgets.height_in_minimum_window``); elsewhere it is a pure function
        of the size.
        """
        room_w = width - 2 * OUTER_PAD
        room_h = height - 2 * OUTER_PAD
        activity_floor = self._needs["activity_floor"]
        for mode in ("wide", "split", "columns"):
            flow_w, flow_floor = self._workflow_needs(mode)
            fits = (flow_w + COLUMN_GAP + ACTIVITY_MIN_WIDTH <= room_w
                    and max(flow_floor, activity_floor) <= room_h)
            comfortable = (mode == "columns"
                           or self._browser_height(mode, height) >= BROWSER_COMFORT_HEIGHT)
            if comfortable and mode != "columns" and self._is_aqua:
                # v0.8.2 Revision 51 (owner decision): on macOS a larger window
                # never shrinks a list -- Sources on top only once the browser is
                # at least as tall as its own column gives it in the minimum
                # window. A maximized Mac window adds mostly width.
                minimum = ui_widgets.height_in_minimum_window(self, height)
                comfortable = (self._browser_height(mode, height)
                               >= self._browser_height("columns", minimum))
            if fits and comfortable:
                return mode
        return "stacked"

    def _left_width(self, width: int) -> int:
        """The workflow's width beside Activity: its natural width, or -- one
        vertical column on a wide window -- WORKFLOW_SHARE of the panel when
        that is more, never leaving Activity less than ACTIVITY_MIN_WIDTH."""
        mode = self._layout_mode or "columns"
        flow_w, _ = self._workflow_needs(mode)
        if mode != "wide":
            return flow_w
        room_w = width - 2 * OUTER_PAD
        share = int(room_w * WORKFLOW_SHARE)
        return max(flow_w, min(share, room_w - COLUMN_GAP - ACTIVITY_MIN_WIDTH))

    def _grid_workflow(self, mode: str) -> None:
        flow = self.workflow
        for index in (0, 1, 2, 3):
            flow.rowconfigure(index, weight=0, minsize=0)
        for index in (0, 1):
            flow.columnconfigure(index, weight=0, minsize=0)
        self._arrange_import_controls(mode == "columns")
        if mode == "columns":
            self.sources_section.grid(row=0, column=0, rowspan=3, columnspan=1,
                                      sticky="nsew", padx=(0, SECTION_GAP), pady=0)
            self.options_section.grid(row=0, column=1, columnspan=1, sticky="nsew",
                                      padx=0, pady=0)
            self.run_section.grid(row=1, column=1, columnspan=1, sticky="nsew",
                                  padx=0, pady=(SECTION_GAP, 0))
            flow.columnconfigure(0, weight=1)
            flow.rowconfigure(2, weight=1)
        else:
            self.sources_section.grid(row=0, column=0, rowspan=1, columnspan=2,
                                      sticky="nsew", padx=0, pady=0)
            flow.rowconfigure(0, weight=1, minsize=self._needs["sources"][1])
            if mode == "split":
                self.options_section.grid(row=1, column=0, columnspan=1, sticky="nsew",
                                          padx=(0, SECTION_GAP), pady=(SECTION_GAP, 0))
                self.run_section.grid(row=1, column=1, columnspan=1, sticky="nsew",
                                      padx=0, pady=(SECTION_GAP, 0))
                flow.columnconfigure(0, weight=1)
                flow.columnconfigure(1, weight=1)
            else:
                self.options_section.grid(row=1, column=0, columnspan=2, sticky="nsew",
                                          padx=0, pady=(SECTION_GAP, 0))
                self.run_section.grid(row=2, column=0, columnspan=2, sticky="nsew",
                                      padx=0, pady=(SECTION_GAP, 0))
                flow.columnconfigure(0, weight=1)
        # The browser is Sources' flexible region; everything else in the
        # section keeps its requested height.
        self.sources_section.rowconfigure(0, weight=1, minsize=self._needs["browser_floor"])
        self.sources_section.rowconfigure(1, weight=0)

    def _apply_layout(self, mode: str) -> None:
        """Grid the workflow and Activity for one arrangement, then set floors."""
        if self._needs is None:
            return
        self._grid_workflow(mode)
        for index in (0, 1):
            self.columnconfigure(index, weight=0, minsize=0)
            self.rowconfigure(index, weight=0, minsize=0)
        half = COLUMN_GAP // 2
        self.activity.rowconfigure(1, weight=1, minsize=self._needs["log_floor"])
        if mode == "stacked":
            self.workflow.grid(row=0, column=0, sticky="nsew",
                               padx=OUTER_PAD, pady=(OUTER_PAD, half))
            self.activity.grid(row=1, column=0, sticky="nsew",
                               padx=OUTER_PAD, pady=(COLUMN_GAP - half, OUTER_PAD))
            self.columnconfigure(0, weight=1)
            self.rowconfigure(0, weight=1)
            self.rowconfigure(1, weight=1, minsize=self._needs["activity_floor"])
        else:
            self.workflow.grid(row=0, column=0, sticky="nsew",
                               padx=(OUTER_PAD, half), pady=OUTER_PAD)
            self.activity.grid(row=0, column=1, sticky="nsew",
                               padx=(COLUMN_GAP - half, OUTER_PAD), pady=OUTER_PAD)
            self.columnconfigure(1, weight=1)
            self.rowconfigure(0, weight=1)
        self._layout_mode = mode
        self._size_columns()

    def _size_columns(self) -> None:
        """Beside Activity, fix the workflow column's width from the layout math
        -- never from ``grid`` weights, so the log, not the controls, takes the
        room a wider window adds."""
        if self._layout_mode in (None, "stacked") or self._needs is None:
            return
        minsize = self._left_width(self.winfo_width()) + OUTER_PAD + COLUMN_GAP // 2
        if int(self.grid_columnconfigure(0)["minsize"]) != minsize:
            self.columnconfigure(0, weight=0, minsize=minsize)

    def _rewrap(self) -> None:
        """Wrap the two prose captions to the width their section actually has,
        so a wide window shows them on one line and the minimum on several --
        never letting a caption decide a column's width (TTS's rule)."""
        if self._needs is None or self._layout_mode is None:
            return
        width = self.winfo_width()
        if width <= 1:
            return
        room_w = width - 2 * OUTER_PAD
        if self._layout_mode == "stacked":
            activity = room_w
        else:
            activity = room_w - COLUMN_GAP - self._left_width(width)
        button = self.btn_clear_log.winfo_reqwidth()
        note_wrap = max(ACTIVITY_NOTE_MIN_WRAP, activity - button - 40)
        if int(float(str(self.activity_note.cget("wraplength")) or 0)) != note_wrap:
            self.activity_note.configure(wraplength=note_wrap)
        if self._layout_mode == "wide":
            output_wrap = max(OUTPUT_NOTE_WRAP, self._left_width(width) - 30)
        else:
            output_wrap = OUTPUT_NOTE_WRAP
        if int(float(str(self.output_note.cget("wraplength")) or 0)) != output_wrap:
            self.output_note.configure(wraplength=output_wrap)

    def _reflow(self, force: bool = False) -> None:
        width, height = self.winfo_width(), self.winfo_height()
        if width <= 1 or height <= 1 or self._needs is None:
            return
        mode = self._choose_layout(width, height)
        if force or mode != self._layout_mode:
            self._apply_layout(mode)
        else:
            self._size_columns()
        self._rewrap()

    def _on_panel_configure(self, event) -> None:
        if event.widget is self and not self._closed:
            self._reflow()

    @property
    def layout_mode(self) -> str | None:
        """The arrangement currently applied: ``wide``, ``split`` or ``stacked``."""
        return self._layout_mode

    # ------- teardown -------

    def close(self):
        """Close the import side and stop the pump. Idempotent, and safe late.

        A processing run is asked to stop first, which is what makes closing a
        *paused* run safe: the request wakes a worker waiting at a checkpoint, so
        the bounded join below finds a thread that is already unwinding rather
        than one that will never be woken.

        Closing the adapter cancels any running scan, joins its worker within
        the coordinator's bounded timeout and makes every later event inert;
        closing the browser releases every cached Tk image and drops its drain;
        closing the job adapter drops its drain and makes every later event
        inert; closing the pump cancels the outstanding callback and forgets
        every drain. Nothing is left scheduled and no image is left held.
        """
        if self._closed:
            return
        self._closed = True
        appearance.unregister_listener(self._on_appearance_changed)
        # v0.8.2 Checkpoint 5: a preparation still going stops at its next checkpoint and releases its own empty run
        # folder; a plan it already offered is taken back here and released off Tk, so nothing it planned can start
        # after the panel closed. Close never waits for the preparation worker.
        preparation, self._preparing = self._preparing, None
        if preparation is not None:
            left = preparation.withdraw()
            if left is not None:
                self._release_unadopted(left)
        controller = self._controller
        if controller is not None and not controller.is_terminal:
            self._cancel_event.set()
            controller.request_cancel()
        worker = self._worker
        if worker is not None and hasattr(worker, "join"):
            worker.join(sp.close_budget(cover_browser.WORKER_JOIN_TIMEOUT))  # v0.8.x P5-I-R3: the orderly end's one deadline
        self._worker = None
        self._run_folders.close()
        jobs = getattr(self, "jobs", None)
        if jobs is not None:
            jobs.close()
        importer = getattr(self, "importer", None)
        if importer is not None:
            importer.close()
        browser = getattr(self, "browser", None)
        if browser is not None:
            browser.close()
        pump = getattr(self, "_pump", None)
        if pump is not None:
            pump.close()

    def destroy(self):
        """Tear the panel down, and finish the teardown on this thread.

        The explicit collection is not tidiness. Destroying the shared job
        widgets leaves Tk variables in reference cycles, so they survive
        ``destroy`` and are freed later by the cyclic collector — which runs on
        whichever thread happens to cross its threshold. A Tk variable finalized
        off the main thread raises "main thread is not in main loop", and it
        surfaces in whatever unrelated code was running at the time. Collecting
        here, on the thread that owns the widgets, is the same discipline
        Phase 3 applied to its decoder threads: finish deterministically rather
        than leave it to chance.
        """
        self.close()
        super().destroy()
        gc.collect()

    # ------- worker (thread) -------

    def resize_worker(self, params: dict):
        """Resize every frozen item, cooperatively, on a worker thread: :func:`cover_processing.run_batch`.

        The batch is handed this panel's processing-cancel event and its queue's ``put``, and nothing else of the
        panel: no widget, no Tk variable and no estimator can be reached from there.
        """
        cover_processing.run_batch(params, cancel_event=self._cancel_event, post=self._log_q.put)


def _daemon_thread(target, name: str) -> threading.Thread:
    """The production thread factory for the panel's short-lived preparation and release workers."""
    return threading.Thread(target=target, name=name, daemon=True)


def build_ui(parent: tk.Misc) -> CoverResizerUI:
    """Build the Cover Resizer UI into ``parent`` and return the frame."""
    ui = CoverResizerUI(parent)
    ui.pack(fill=tk.BOTH, expand=True)
    return ui


def main():
    root = tk.Tk()
    root.title(APP_TITLE)
    root.geometry("900x640")
    root.minsize(900, 640)
    ui = build_ui(root)

    def _close():
        ui.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _close)
    root.mainloop()


if __name__ == "__main__":
    main()
