"""Desktop GUI for the PDF / TXT → MP3 audiobook engine — one unified queue.

The module and package names (``epub2tts_gui``, ``tts.epub2tts_edge``) are the upstream
project's names and are kept deliberately — see ``md-instructions/Decisions.md``
for the documented compatibility boundary. EPUB itself was retired as an application input
by maintainer decision on 2026-08-11; PDF and TXT are the only supported types.

v0.6.1 Plan 4 Phase 6 replaced this panel's two input models — a Single-file browse
box and a Batch-folder browse box, chosen with a mode radio — with **one unified
PDF/TXT queue** built on the shared Plan 3 importing foundation (drop §4.5, decisions
1A and 2A). The :class:`~act.core.importing.importing.ImportedFileManager` is now the only
authority on which files a run converts, in what order; nothing here keeps a parallel
list, and nothing here rediscovers a folder.

The panel also stopped being a closure. ``build_ui(parent)`` used to be a single
function holding ~30 ``tk.*Var``s in scope, which gave the shared adapters nothing to
attach a lifetime to. It is now :class:`TtsPanel`, a frame that owns its importer, its
one :class:`~act.ui.main_thread.MainThreadPump`, and a ``close()`` that tears both down.
``build_ui`` itself is unchanged from the launcher's point of view.

**Provenance selects the processing path**, which is exactly the distinction the
retired radio used to make. A directly added file is a file the user pointed at, so it
takes the rich chapter/pause engine and lands flat in the run (Decision 31A). A file
found under an imported folder is one of many, so it takes the chunked batch worker and
mirrors its folder's shape (Decision 7A); several folders each keep their own container
(Decision 41A). Both kinds live in one queue and convert in **one** run.

v0.6.1 Plan 4 Phase 7 moved the *run* onto the shared job foundation. One accepted
run is frozen once by ``capture_run``; a ``JobController`` owns its cooperative
pause, resume and cancel; a ``JobReporter`` mints every event from a controller
snapshot; a ``JobAdapter`` renders the whole processing side — controls, progress,
the rolling estimate, Summary and Details — and a settled ``RunResult`` is what lets
a failed item be re-run. Phase 6's separate ``threading.Event`` processing cancel is
gone: there is one cancellation authority for a run, and ``CANCELLED`` means a worker
acknowledged it at a checkpoint and cleaned up, never that a button was pressed.

Several threads have something to report — the Tk thread while a button moves the
controller, the conversion worker, and every file-worker pool thread (v0.6.5 Phase 6
onward: direct and folder items alike) that reaches a checkpoint — so they all report
through one :class:`~act.features.tts.worker.RunPublisher`. It holds a single
lock across the whole of minting and publishing, which is what makes the order events
reach the adapter's queue the order the shared reporter numbered them.

Every occurrence's destination is planned once, before the run starts, and stored
**by occurrence id** — because re-running a failure needs identity, and a path is
not one.
The same file may sit in the queue twice, deliberately, as two occurrences with two
collision-safe destinations; a retry reuses the destination its original run planned
and therefore can never overwrite an earlier success.

v0.6.1 Plan 4 Phase 10 added a third engine (Chatterbox Turbo, removed again in
v0.9.0 P01-D; OmniVoice, v0.8.0, is the cloned engine today). What changed here was
deliberately small: the engine choice that used to be one ``is_kokoro`` boolean is
now the run's frozen ``backend``, and the worker decides by it at the synthesis
seam. There is no second queue, no second run, no second controller, no second
progress model and no second output planner — a local-engine run is the same run,
taking the same frozen snapshot down the same path, and only the call that
actually produces audio is different.

Two things are genuinely new. **A registered voice is not necessarily an available
one**: the cloning voices are backed by local reference recordings that exist only
where the maintainer put them, so a voice whose recording is missing or altered is
shown as setup-required and refuses to start a run — rather than being offered,
accepted, and failing partway through. And the engine choice is frozen as an
explicit ``backend``/``voice_id`` pair, so a retry re-runs the voice the original
run used even if the dropdown has moved on since.

The conversion engines themselves are untouched: ``run_conversion_job``,
``convert_single_pdf``, ``kokoro_file_to_mp3`` and ``pdf_to_txt`` are consumed exactly
as they were, with their timing constants, retry counts and per-source temp-chunk
isolation unchanged. They receive ``controller.cancel_check`` through the same
``cancel_check`` seam their existing chapter/chunk checkpoints already use, so
cancellation inside a conversion is as responsive as it has always been. Pause is a
coarser thing by design and happens only **between source files** — never inside a
chapter, a synthesis chunk, a network call or a PDF extraction.

v0.9.0 P06-F: what is not the window moved out of this module, unchanged, into four that load no Tk, no ``act.ui`` and not
this panel: ``plan`` (what a run is, frozen, and where each file goes), ``preparation`` (the worker side of Start, on the
shared ``act.core.preparation``), ``worker`` (the run's pool of file workers, its reporting and its settlement) and
``dispatch`` (which engine converts an item). What remains is the window: the widgets and their layout, the voice's status,
the press and its validation, the Tk side of the preparation and of the job controls, and the teardown.
"""

from __future__ import annotations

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

import os
import queue
import threading
import time
try:
    import tkinter as tk
except (ImportError, ModuleNotFoundError) as _tk_err:  # Tk-less / headless Python
    sys.stderr.write(
        "\n[Audiobook Creation Tool] The graphical interface cannot start because\n"
        "this Python build has no working Tk (tkinter) support.\n\n"
        "To enable the window, install Tk and relaunch:\n"
        "  - macOS (Homebrew):  brew install python-tk@3.12\n"
        "  - then double-click Setup_and_Run-audiobook-creation-tool again.\n\n"
        f"(details: {_tk_err})\n"
    )
    raise SystemExit(1)
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

# Ensure the scripts/ root is importable so `tts.*` resolves whether this GUI is
# run directly (python src/act/features/tts/panel.py) or imported by the launcher.
from act.ui import (
    appearance,
    destination_hints,
    import_ui,
    job_ui,
    main_thread,
    theme as ui_theme,
    widgets as ui_widgets,
)
from act.core import config as shared_config
from act.media.ffmpeg import utils as ffmpeg_utils
from act.core import job_reporting, jobs as job_control
from act.runtime.assets import nltk_store
from act.core import output_paths
from act.core import preparation as prep
from act.core import settings
from act.runtime.process import subprocess_utils as sp

# settings.json key (v0.8.1): where the Add Files / Add Folder dialogs open. Only the
# dialog location is remembered; the output folder is not per-tool state.
KEY_INPUT_DIR = "tts.input_dir"
from act.core.importing.import_coordination import ImportCoordinator
from act.core.importing.importing import ImportedFileManager
from act.core.job_reporting import ProgressMode, ProgressView, TimingSample
from act.core.jobs import JobAction, JobState, capture_run
from act.features.tts import plan as run_plan
from act.features.tts import preparation as tts_prep
from act.features.tts import worker as tts_worker
from act.features.tts import worker_limits
from act.features.tts.audio import ffmpeg_watch
from act.features.tts.engines import local_host as local_engine_host
from act.features.tts.speech import pipeline as speech_pipeline
from act.features.tts.edge.epub2tts_edge import DEFAULT_SPEAKER
from act.features.tts.voices import (
    default_voice_label,
    get_voice,
    display_labels,
    unavailable_voice_message,
    voice_refusal,
)

#: How long ``close()`` waits for a conversion worker to unwind.
WORKER_JOIN_TIMEOUT = 5.0

#: Visible rows in the imported-file list before it scrolls locally.
IMPORTER_LIST_HEIGHT = 6

#: History cap for the one Summary/Detailed log region -- matches the sibling
#: MP3 Tool/M4B Maker/M4B Metadata Editor convention (job_ui.SummaryDetailsView).
LOG_LIMIT = 400

#: The rule printed between one attempt's history and the next -- identical to
#: the sibling tools' own constant, so a maintainer sees one visual convention
#: across every panel that shares this log region.
DIVIDER_MARK = "────"

#: The log's natural size, in text lines and characters. The width is the one
#: layout number that is a content decision rather than a measurement: 52
#: characters holds a typical Detailed line ("[12:00:01] Chapter 01.txt —
#: completed") and is the narrowest the Activity column may be before the
#: panel stops putting it beside the workflow. Every other threshold is
#: measured from the live widgets (see ``TtsPanel._measure_layout``).
LOG_HEIGHT = 12
LOG_WIDTH_CHARS = 52

#: Lines of log that must stay visible however small the window gets.
LOG_FLOOR_LINES = 3

#: Visible rows the imported list keeps however small the window gets.
IMPORTER_FLOOR_ROWS = 2

#: v0.6.6 Phase 3. In the small-window "split" arrangement the list is the one
#: region the maintainer allowed to give way (2026-09-28), so it may shrink to
#: a single visible row -- it still scrolls, and every control stays on screen
#: -- when a tall voice notice (Kokoro's) needs the height at 920x600.
IMPORTER_SPLIT_FLOOR_ROWS = 1

#: Most rows the imported list shows beside Activity. Enough to see a handful
#: of queued files at once; a longer queue scrolls locally rather than turning
#: Sources into a tall, mostly empty pane that pushes sections 2 and 3 down.
#: The pixel height comes from the list's own measured row height.
WIDE_LIST_ROWS = 8

#: Breathing room the workflow column gets beyond its measured natural width
#: when there is spare width; everything else goes to Activity.
WORKFLOW_BREATHING = 48

#: v0.6.5 Phase 8 macOS remediation. The shared status view's progress bar
#: defaults to 240px (job_ui.JobStatusView); narrower here only keeps the run
#: row from being the widest thing in Output & Run under native aqua metrics.
#: (v0.8.2 Revision 51: the run controls keep their approved outline roles.)
PROGRESS_BAR_AQUA_LENGTH = 140

#: v0.8.x P1B remediation (ACT72-078). Characters the Voice list asks for on
#: aqua (44 elsewhere). At 44 its aqua request alone (~427 pt) kept the
#: small-window "split" arrangement from fitting the 1120x800 minimum, so the
#: panel fell back to "stacked", where Sources showed two rows and Activity
#: fell below the window. It still stretches to its column, and its drop-down
#: lists every voice whole.
VOICE_COMBO_AQUA_CHARS = 30

#: v0.6.6 Phase 3. The progress bar's requested length in the small-window
#: "split" arrangement, where Output & Run shares the right column with
#: Activity. It still stretches to the width it is given; this only stops its
#: request from deciding that column's width (Cover Image uses the same 110).
PROGRESS_BAR_SPLIT_LENGTH = 110

#: v0.6.6 Phase 3. The frozen contract's own order for a tight window (§1):
#: reduce padding/chrome and reflow compact controls before any required
#: control may disappear. In "split" the sections' vertical padding and the
#: in-section gaps tighten by these amounts, and the read-only Output path asks
#: for fewer characters (it still stretches to its column). Nothing is hidden.
SPLIT_SECTION_PADDING = (10, 4, 10, 5)
SPLIT_OUTDIR_CHARS = 12
OUTDIR_CHARS = 24

#: Outer margin, gap between the two columns/stacked regions, and gap between
#: sections inside the workflow. Pixels, matching the sibling tools' spacing.
OUTER_PAD = 10
COLUMN_GAP = 10
SECTION_GAP = 8
SECTION_PADDING = (10, 6, 10, 8)

#: A wrapped caption's width while the layout is being measured, so a long
#: caption can never be what decides how wide a section must be.
WRAP_WHILE_MEASURING = 220

#: The run id the shared controls carry before the first conversion. A panel that
#: has never run still shows its Pause/Cancel/Retry row, uniformly disabled.
IDLE_RUN_ID = "tts-idle"


#: The panel's own Workers box accepts 1 to this; the run then uses what the machine, the engine and the queue allow.
MAX_REQUESTED_WORKERS = 100

#: What the engine line says when an OmniVoice voice is selected (v0.8.0).
OMNIVOICE_ENGINE_LABEL = "OmniVoice (Local AI)"


def omnivoice_status(voice_id: str) -> tuple[bool, str]:
    """The panel's one question to the OmniVoice engine: can this voice run right now?

    Everything that decides it -- the platform, the GPU, the isolated environment, the model files, the voice's own
    approved recording and transcript -- belongs to ``tts/omnivoice_runtime.py``. Lazy and never raising, so a machine
    with nothing installed still builds this panel and converts with every other engine.
    """
    try:
        from act.features.tts.engines.omnivoice.runtime import voice_availability
    except Exception as exc:  # noqa: BLE001 - a missing engine is a status, not a crash
        return False, (f"The OmniVoice voice engine is not available on this computer ({exc}). "
                       "Every other voice is unaffected.")
    try:
        return voice_availability(voice_id)
    except Exception as exc:  # noqa: BLE001 - likewise: report it, never crash a panel
        return False, f"This voice could not be checked on this computer ({exc}). Every other voice is unaffected."


def _default_omnivoice_status(voice_id: str) -> tuple[bool, str]:
    """The panel's default seam -- one hop, so the module function stays patchable.

    A constructor keyword of the same name shadows :func:`omnivoice_status` inside ``__init__``, and binding the
    function object there would also freeze it. This resolves the name at call time instead.
    """
    return omnivoice_status(voice_id)


def _source_signatures(snapshot) -> tuple:
    """``(path, size, mtime_ns)`` of every frozen source (``None`` for a missing one): what Install & Continue compares
    before resuming, so a file edited or removed during the install is never narrated silently."""
    signatures = []
    for item in snapshot.files.files:
        try:
            st = os.stat(item.path)
            signatures.append((str(item.path), st.st_size, st.st_mtime_ns))
        except OSError:
            signatures.append((str(item.path), None, None))
    return tuple(signatures)


#: v0.7.0: the consent for the Edge voices' English sentence data (``act.runtime.assets.nltk_store``).
SENTENCE_DATA_TITLE = "English sentence data"
def _default_local_assets(backend: str, voice_id: str) -> tuple[bool, str]:
    """Whether a Kokoro voice's model files are installed (``act.features.tts.voice_install``); one hop, patchable."""
    from act.features.tts import voice_install
    return voice_install.models_status(backend, voice_id)


def _default_installable(backend: str, voice_id: str, reason: str):
    from act.features.tts import voice_install
    return voice_install.installable(backend, voice_id, reason)


def _default_install_dialog(panel, component: str, reason: str) -> dict:
    """Install & Continue: the review-and-install panel for one component, modal. Returns its outcome ({} if closed).

    The panel shows the exact downloads first; only its Install Selected Components button installs anything.
    """
    from act.ui.setup_panel import OptionalSetupPanel
    from act.runtime import support as runtime_support

    top = tk.Toplevel(panel)
    top.title("Install & Continue")
    top.geometry("700x580")
    top.minsize(560, 460)
    top.transient(panel.winfo_toplevel())
    theme = getattr(panel, "appearance_bundle", None)
    window_color = ((theme or {}).get("colors") or {}).get("window")
    if window_color:
        top["background"] = window_color
        appearance.apply_native_appearance(top, theme)  # macOS: the window itself is Light or Dark too
    outcome: dict = {}

    def done(result: dict) -> None:
        outcome.update(result)
        try:
            top.destroy()
        except tk.TclError:
            pass

    view = OptionalSetupPanel(
        top, runtime_support.repo_root(), [component], on_done=done, theme=theme,
        intro=(f"{reason}\n\nYour conversion starts by itself, once, when the voice is installed and checked. "
               "Skip or Cancel stops it; nothing is created."))
    view.pack(fill="both", expand=True, padx=12, pady=12)

    def on_close() -> None:
        if view.close_requested():
            done({"state": "cancelled"})

    top.protocol("WM_DELETE_WINDOW", on_close)
    top.grab_set()
    view.start()
    panel.wait_window(top)
    return outcome


# --------------------------------------------------------------------------- #
# Preparing one accepted Start off the Tk thread (v0.8.2 Checkpoint 4; the worker side is ``preparation.py`` since P06-F)
# --------------------------------------------------------------------------- #
#
# Start used to reserve the run folder and plan every destination inside the button's Tk callback. Planning proves
# every destination stays inside the run folder and crosses no link (two containment checks per file, each resolving
# paths through the OS), so at 2,341 files the window froze about 3.8 s and at 5,000 files in sub-folders about 12 s,
# with nothing painted. The press now validates and freezes on Tk exactly as before, shows "Preparing job…" and
# returns; one short-lived worker reserves and plans from the frozen values alone and hands the result back through
# the panel's preparation queue; the pump adopts it on Tk and only then creates the run's one controller, job area and
# conversion worker. Every check is still made, on the worker.

#: What the job area says between an accepted Start and the plan's adoption.
STATUS_PREPARING = "Preparing job…"
STATUS_CANCELLING_PREPARATION = "Cancelling preparation…"
STATUS_PREPARATION_CANCELLED = "Cancelled — nothing was started"
STATUS_PREPARATION_FAILED = "Not started"

#: How many preparation messages one pump tick handles at most (progress is throttled, so normally a handful).
PREPARATION_DRAIN_LIMIT = 256

class _AttemptNotStarted(Exception):
    """An attempt's job area could not be built, and nothing changed hands (v0.8.2 Checkpoint 4).

    Raised by ``TtsPanel._install_jobs`` only while the previous job area, run, result and Retry Failed are all still
    exactly as they were, so the caller can report it and carry on as if the press had been refused.
    """

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def _default_thread(target, name: str):
    """The panel's production thread factory: a daemon thread as a backstop, never the mechanism (Cancel is)."""
    return threading.Thread(target=target, name=name, daemon=True)


class TtsPanel(ttk.Frame):
    """The TTS tool as an embeddable, state-owning frame.

    Every keyword below is a **seam with a production default**, present so the
    suite can drive a real panel deterministically — a fake dialog, a stub thread
    factory, an injected clock, an in-memory configuration — without a display
    server, a real home directory or a real broad filesystem root. The launcher
    passes none of them.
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
        omnivoice_status=None,
        local_assets=None,
        installable=None,
        install_dialog=None,
        appearance_bundle: dict | None = None,
    ):
        # v0.6.6 Phase 3: the whole interior is built from the shared compact
        # appearance bundle -- the same Compact.* control language the approved
        # Cover Image panel uses (Decisions.md 2026-09-28) -- so Light and Dark
        # both reach every widget this panel owns. ``appearance_bundle`` is a
        # seam like every keyword above: the production default reads the real
        # remembered setting, and the suite injects an exact Light or Dark
        # bundle. On Aqua the styles inherit native control layouts and
        # metrics, with the same app appearance as the classic Tk content.
        if appearance_bundle is None:
            appearance_bundle = appearance.build_bundle(
                ttk.Style(parent), appearance.get_appearance(),
                root=parent.winfo_toplevel())
        self.appearance_bundle = appearance_bundle
        super().__init__(parent, style=ui_widgets.style_name(appearance_bundle, "window"))
        appearance.register_listener(self._on_appearance_changed)
        ffmpeg_utils.configure_pydub()

        self._closed = False

        # Conversion plumbing. Processing cancellation belongs to the run's
        # JobController and to nothing else — the import side's own cancellation
        # goes to the coordinator and the two never meet.
        self._busy = threading.Event()
        self._log_q: queue.Queue[tuple[str, object]] = queue.Queue()
        self._event_q: queue.Queue = queue.Queue()
        self._worker = None
        # Line-buffers raw engine stdout/stderr between drain ticks, so a
        # fragment split mid-line by the queue does not turn into two ragged
        # Detailed entries -- see _append_engine_output.
        self._engine_output_buffer = ""

        # One run's job-control state. All of it is replaced wholesale when a run
        # is accepted; a controller belongs to one attempt and is never revived.
        self._run_count = 0
        self._attempt = 0
        self._controller = None
        self._publisher = None
        self._estimator = None
        self._snapshot = None
        self._result = None
        self._destinations: dict[str, run_plan.PlannedOutput] = {}
        self._run_directory: Path | None = None

        # v0.8.2 Checkpoint 4: one accepted Start is prepared (reserved and planned) on a short-lived worker. The
        # worker speaks only through this queue, which the one pump drains; ``_preparing`` is the current press, and a
        # message from any other preparation is stale. The same seam as the importer's threads (``thread_factory``).
        self._thread_factory = thread_factory if thread_factory is not None else _default_thread
        self._prep_q: queue.Queue = queue.Queue()
        self._preparing: prep.Preparation | None = None
        self._preparations = 0
        self._releases = 0
        self._paint_after = None
        # v0.8.2 application closeout (C): a failed or cancelled run's empty run folder is given back (kept while
        # Retry Failed can still use it).
        self._run_folders = output_paths.SettledRunFolder(run_plan.TOOL_KEY, thread_factory=self._thread_factory)

        self._clock = time.monotonic if clock is None else clock
        self._effective_config = (shared_config.get_effective()
                                  if effective_config is None else effective_config)

        # The whole of this panel's knowledge about whether a locally cloned (OmniVoice, v0.8.0) voice can run: one
        # seam that answers, one boolean, one message. Not a second registry and not a second state machine -- a
        # registered voice stays registered whatever this says.
        self._omnivoice_status = (omnivoice_status if omnivoice_status is not None
                                  else _default_omnivoice_status)
        # v0.7.0 Install & Continue: whether a Kokoro voice's model files are installed (they are never
        # downloaded on first use), which optional component installs a missing voice, and the review-and-install
        # dialog. All seams, so the suite never reads the real model cache or opens a real installer.
        self._local_assets = local_assets if local_assets is not None else _default_local_assets
        self._installable = installable if installable is not None else _default_installable
        self._install_dialog = install_dialog if install_dialog is not None else _default_install_dialog
        self._pending_install = False
        self._voice_available = True

        # ---- Tk state ---------------------------------------------------- #
        # Where the next run will go, shown read-only. The numbered run folder is
        # reserved atomically when a validated conversion starts, so building this
        # panel creates nothing and promises no run number. The base is changed in
        # Preferences & Data.
        # It follows Preferences & Data for as long as this panel lives.
        self.var_outdir = destination_hints.display(self, run_plan.TOOL_KEY)

        self.bitrate_var = tk.StringVar(value="192k")
        self.voice_var = tk.StringVar(value=DEFAULT_SPEAKER)
        # Off unless the person ticks it for a run: without it no existing output is ever replaced, a retry included.
        self.overwrite_var = tk.BooleanVar(value=False)
        self.workers_var = tk.StringVar(value="2")
        self.resume_var = tk.BooleanVar(value=True)
        # v0.6.5 Phase 7 (Compact TTS UI, P1/P10/P14): sentence/paragraph/title/
        # chapter pause, end-silence and trim-threshold/trim-edge-chunks are no
        # longer user-editable Tk state. The maintainer-approved per-voice
        # policy behind them (voice_registry.VoiceEntry.timing_preset) is
        # applied directly in options() from the selected voice at run time --
        # unchanged in value, no longer exposed as a control (P9/P11: removing
        # a control is not license to change the policy it used to show).
        # rate/kokoro_speed remain live, user-editable controls (Band 3 keeps
        # them) and still take their per-voice default from the same preset.
        self.rate_var = tk.StringVar(value="+0%")
        self.kokoro_speed_var = tk.StringVar(value="1.0")
        self.selected_voice_label = tk.StringVar(value=default_voice_label())

        # ---- the shared importing foundation ------------------------------ #
        # One pump owns this panel's whole scheduled-callback chain: the import
        # poller rides its `schedule` seam and the conversion worker's queue is
        # registered as a drain. There is no second `after` loop.
        self._pump = main_thread.MainThreadPump(self)
        self.import_catalog = run_plan.build_catalog()
        self._manager = ImportedFileManager(id_factory=id_factory)
        self._coordinator = ImportCoordinator(
            self._manager,
            scanner=scanner,
            clock=self._clock,
            id_factory=id_factory,
            # Handed to the coordinator rather than the adapter deliberately: the
            # coordinator asks it *before* it creates a thread, so a decline starts
            # no worker at all.
            confirm_broad_root=(self._confirm_broad_root if confirm_broad_root is None
                                else confirm_broad_root),
            thread_factory=thread_factory,
            **({} if home is None else {"home": home}),
        )

        # ---- layout ------------------------------------------------------- #
        # v0.6.5 Phase 7 UI/UX redesign. The panel is four sections:
        #
        #   1. Sources        -- the imported queue and its import options
        #   2. Voice & Audio  -- voice, engine status, bitrate, workers, rate
        #   3. Output & Run   -- destination, run options, Start + job controls
        #   Activity          -- the one persistent Summary | Detailed log
        #
        # 1-3 are the workflow, read top to bottom; Activity is where a run is
        # watched. *How* they are arranged depends only on the panel's size,
        # decided by _choose_layout from the sections' own measured natural
        # sizes -- never a whole-tool scrollbar in any of them:
        #
        #   wide     workflow left as one vertical column (1 over 2 over 3), near
        #            its natural width with a compact list (at most
        #            WIDE_LIST_ROWS rows); Activity takes all remaining width
        #            and the full height -- wherever it fits (in the real
        #            launcher, 1280x900 up to maximized windows)
        #   split    v0.6.6 Phase 3 (maintainer ruling 2026-09-28): 1 over 2
        #            on the left, 3 over Activity on the right -- the real
        #            launcher's 920x600 and 1024x720 content areas, where
        #            the vertical workflow's floor alone is taller than the
        #            panel. Sources' actions take two rows of three and the
        #            job controls two rows of two; nothing is hidden
        #   stacked  workflow on top with 2 and 3 side by side, Activity
        #            beneath -- a last resort only, for a panel too small for
        #            either of the above
        #
        # Sections 2 and 3 are never side by side while Activity is beside them.
        # Only the imported list and the log scroll, and each keeps a measured
        # floor (IMPORTER_FLOOR_ROWS / LOG_FLOOR_LINES) so neither collapses.
        self._needs: dict | None = None
        self._layout_mode: tuple[str, str] | None = None
        self._wrapped: list[tuple[ttk.Label, tk.Misc, int]] = []
        # v0.6.5 Phase 8 macOS remediation. Native aqua controls (wider fonts,
        # roomier button/checkbutton padding) measure wider than the same rows
        # under Windows' ttk metrics; asked once here and read by
        # ``_arrange_sections``/``_left_width`` rather than every
        # caller re-querying Tcl. The real windowing system decides, never
        # ``sys.platform`` (matches the aqua-only test convention already used
        # for the M4B/MP3 layout regressions).
        self._is_aqua = self.tk.call("tk", "windowingsystem") == "aqua"

        bundle = self.appearance_bundle
        st = self._style
        tone = self._tone
        self.workflow = ttk.Frame(self, style=st("window"))
        self.sources_section = ttk.LabelFrame(
            self.workflow, text="1. Sources", padding=SECTION_PADDING,
            style=st("labelframe"))
        self.voice_section = ttk.LabelFrame(
            self.workflow, text="2. Voice & Audio", padding=SECTION_PADDING,
            style=st("labelframe"))
        # A child of the panel rather than of the workflow frame: beside
        # Activity (wide) and above it (stacked) it is gridded *into* the
        # workflow frame (grid's ``in_``, which Tk allows for a descendant of
        # the parent), while the v0.6.6 small-window arrangement ("split")
        # stands it above Activity in the right-hand column. Created after the
        # workflow and before Activity, so both stacking and Tab order still
        # read 1, 2, 3, Activity.
        self.run_section = ttk.LabelFrame(
            self, text="3. Output & Run", padding=SECTION_PADDING,
            style=st("labelframe"))
        self.activity = ttk.LabelFrame(self, text="Activity", padding=SECTION_PADDING,
                                       style=st("labelframe"))

        # ---- 1. Sources --------------------------------------------------- #
        self.sources_section.columnconfigure(0, weight=1)
        self.sources_section.rowconfigure(0, weight=1)
        # The folder an import dialog chose, held until its import settles (v0.8.1).
        self._pending_input_dir: str | None = None
        self.importer = import_ui.ImportAdapter(
            self.sources_section,
            catalog=self.import_catalog,
            effective_config=self._effective_config,
            pump=self._pump,
            manager=self._manager,
            coordinator=self._coordinator,
            # The shared compact bundle: the importer's list, actions, options and
            # status all take the same Compact.* styles as the rest of the panel,
            # and the list carries the shared §4 keyboard contract itself.
            theme=bundle,
            clock=self._clock,
            id_factory=id_factory,
            choose_files=self._choose_files if choose_files is None else choose_files,
            choose_folder=(self._choose_folder if choose_folder is None
                           else choose_folder),
            confirm_large_result=(self._confirm_large_result
                                  if confirm_large_result is None
                                  else confirm_large_result),
            on_outcome=self._settle_import_dir,
            list_height=IMPORTER_LIST_HEIGHT,
        )
        self.importer.frame.grid(row=0, column=0, sticky="nsew")
        # The shared list spans both importer columns so the options and the
        # import status bar can share one row when there is width for it
        # (_arrange_sections). ImportOptionsBar leaves this to its adopter.
        self.importer.list.frame.grid_configure(columnspan=2)

        # ---- 2. Voice & Audio --------------------------------------------- #
        # Built before Band 3's dependants are wired: the rate control shown
        # depends on which backend the voice selects, so every dependent widget
        # exists before _on_voice_selected() first runs (at the end of this band).
        voice = self.voice_section
        voice.columnconfigure(1, weight=1)
        ttk.Label(voice, text="Voice", style=st("label")).grid(row=0, column=0, sticky="w")
        self.voice_combo = ttk.Combobox(
            voice,
            textvariable=self.selected_voice_label,
            # macOS P4C: the voices this platform offers (all 34 on Windows; Edge, Kokoro and OmniVoice on a Mac).
            values=display_labels(),
            state="readonly",
            width=VOICE_COMBO_AQUA_CHARS if self._is_aqua else 44,
            style=st("combobox"),
        )
        self.voice_combo.grid(row=0, column=1, sticky="ew", padx=(8, 0))

        self.backend_label_var = tk.StringVar(value="")
        self.backend_lbl = ttk.Label(voice, textvariable=self.backend_label_var,
                                     justify=tk.LEFT, **tone("link_label", "navy"))
        self.backend_lbl.grid(row=1, column=0, columnspan=2, sticky="w", pady=(4, 0))
        self._wrap(self.backend_lbl, voice)

        self.kokoro_notice_var = tk.StringVar(value="")
        self.kokoro_notice_lbl = ttk.Label(
            voice,
            textvariable=self.kokoro_notice_var,
            justify=tk.LEFT,
            **tone("warning_label", "darkorange"),
        )
        self.kokoro_notice_lbl.grid(row=2, column=0, columnspan=2, sticky="w",
                                    pady=(4, 0))
        self.kokoro_notice_lbl.grid_remove()
        self._wrap(self.kokoro_notice_lbl, voice)

        # The truthful "this voice cannot run here" line. Same frame as every
        # other voice message — this is the existing pattern, not a new
        # voice-management screen. It is empty and hidden unless the selected
        # voice genuinely needs setting up on this computer.
        self.voice_status_var = tk.StringVar(value="")
        self.voice_status_lbl = ttk.Label(
            voice,
            textvariable=self.voice_status_var,
            justify=tk.LEFT,
            **tone("danger_label", "firebrick"),
        )
        self.voice_status_lbl.grid(row=3, column=0, columnspan=2, sticky="w",
                                   pady=(4, 0))
        self.voice_status_lbl.grid_remove()
        self._wrap(self.voice_status_lbl, voice)

        self.voice_separator = ttk.Separator(voice, orient=tk.HORIZONTAL,
                                             style=st("separator"))
        self.voice_separator.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(8, 6))

        # Audio (§10): MP3 bitrate and requested file workers side by side,
        # then the one rate control the selected backend actually supports
        # (Edge %, Kokoro speed, or neither for OmniVoice — never a fake
        # control). Bitrate and workers apply to every queued item regardless
        # of provenance (Phase 6 unified direct/folder dispatch).
        self.audio_group = ttk.Frame(voice, style=st("surface"))
        self.audio_group.grid(row=6, column=0, columnspan=2, sticky="ew")
        audio = self.audio_group
        # A wrapped caption spans the controls' columns; without a weighted
        # filler column grid would share its extra width among those columns
        # and push the controls apart. Column 4 takes it instead.
        audio.columnconfigure(4, weight=1)
        ttk.Label(audio, text="MP3 bitrate", style=st("label")).grid(
            row=0, column=0, sticky="w")
        self.combo_bitrate = ttk.Combobox(
            audio,
            textvariable=self.bitrate_var,
            values=("128k", "192k", "320k"),
            width=7,
            state="readonly",
            style=st("combobox"),
        )
        self.combo_bitrate.grid(row=0, column=1, sticky="w", padx=(6, 18))
        self.label_workers = ttk.Label(audio, text="File workers (requested)", style=st("label"))
        self.label_workers.grid(row=0, column=2, sticky="w")
        self.spin_workers = ttk.Spinbox(
            audio, from_=1, to=MAX_REQUESTED_WORKERS, textvariable=self.workers_var, width=4,
            style=st("spinbox"))
        self.spin_workers.grid(row=0, column=3, sticky="w", padx=(6, 0))
        self.workers_note = ttk.Label(
            audio,
            text=("Whole files only, never within one — effective count shown "
                  "in the Detailed log."),
            justify=tk.LEFT,
            **tone("secondary_label", "gray"),
        )
        self.workers_note.grid(row=1, column=0, columnspan=5, sticky="w", pady=(2, 0))
        self._wrap(self.workers_note, voice)

        # Exactly one of these two is shown, chosen by the selected voice's
        # backend in _on_voice_selected(); OmniVoice shows neither (its plan adds
        # no rate/speed control).
        self.edge_rate_frm = ttk.Frame(audio, style=st("surface"))
        # Row 3, not 2: row 2 is where the workers note moves when the narrow
        # aqua arrangement folds File workers under MP3 bitrate (_arrange_audio).
        # An empty grid row takes no space, so nothing else moves.
        self.edge_rate_frm.grid(row=3, column=0, columnspan=5, sticky="ew", pady=(6, 0))
        self.edge_rate_frm.columnconfigure(3, weight=1)
        ttk.Label(self.edge_rate_frm, text="Edge speech rate", style=st("label")).grid(
            row=0, column=0, sticky="w")
        self.entry_rate = ttk.Entry(self.edge_rate_frm, textvariable=self.rate_var,
                                    width=7, style=st("entry"))
        self.entry_rate.grid(row=0, column=1, sticky="w", padx=(6, 0))
        ttk.Label(self.edge_rate_frm, text="e.g. +0%, -10%",
                  **tone("secondary_label", "gray")).grid(
            row=0, column=2, sticky="w", padx=(6, 0))
        self.edge_rate_note = ttk.Label(
            self.edge_rate_frm,
            text=("Folder-imported Edge files only — directly added Edge files "
                  "always use Edge's own natural pace."),
            justify=tk.LEFT,
            **tone("secondary_label", "gray"),
        )
        self.edge_rate_note.grid(row=1, column=0, columnspan=4, sticky="w", pady=(2, 0))
        self._wrap(self.edge_rate_note, voice)

        self.kokoro_speed_frm = ttk.Frame(audio, style=st("surface"))
        self.kokoro_speed_frm.grid(row=3, column=0, columnspan=5, sticky="ew",
                                   pady=(6, 0))
        ttk.Label(self.kokoro_speed_frm, text="Kokoro speed", style=st("label")).grid(
            row=0, column=0, sticky="w")
        self.spin_kokoro_speed = ttk.Spinbox(
            self.kokoro_speed_frm,
            from_=0.5,
            to=2.0,
            increment=0.05,
            textvariable=self.kokoro_speed_var,
            width=5,
            format="%.2f",
            style=st("spinbox"),
        )
        self.spin_kokoro_speed.grid(row=0, column=1, sticky="w", padx=(6, 0))
        ttk.Label(self.kokoro_speed_frm, text="0.5 – 2.0  (1.0 = normal)",
                  **tone("secondary_label", "gray")).grid(
            row=0, column=2, sticky="w", padx=(6, 0))

        self.voice_combo.bind("<<ComboboxSelected>>", self._on_voice_selected)
        # The two drop-down lists are classic Tk listboxes no ttk style
        # reaches; without this a Dark combobox would open a white list.
        for combo in (self.voice_combo, self.combo_bitrate):
            appearance.style_combobox_popdown(combo, bundle)
        self._on_voice_selected()

        # ---- 3. Output & Run ---------------------------------------------- #
        run = self.run_section
        run.columnconfigure(1, weight=1)
        ttk.Label(run, text="Output", style=st("label")).grid(row=0, column=0, sticky="w")
        # Where the next run will go, read-only. The numbered run folder is
        # reserved atomically when a validated conversion starts.
        self.entry_outdir = ttk.Entry(run, textvariable=self.var_outdir,
                                      state="readonly", width=OUTDIR_CHARS,
                                      style=st("entry"))
        self.entry_outdir.grid(row=0, column=1, sticky="ew", padx=(8, 6))
        # Neither this nor Clear Log is a processing option, so neither locks
        # through the shared matrix — matching the sibling MP3/M4B tools' own
        # convention (m4b_converter.py/mp3_tool.py): opening the output folder
        # or clearing the visible log never interferes with a run in flight.
        self.btn_open_out = ttk.Button(
            run, text="Open Output Folder", command=self.open_output_folder,
            style=self._action_style("open_output"))
        self.btn_open_out.grid(row=0, column=2, sticky="e")
        self.output_note = ttk.Label(
            run,
            text=("Each run gets its own numbered folder here. Change the "
                  "location in Preferences & Data."),
            justify=tk.LEFT,
            **tone("secondary_label", "gray"),
        )
        self.output_note.grid(row=1, column=1, columnspan=2, sticky="w",
                              padx=(8, 0), pady=(2, 0))
        # Starts under the path field, so it shares no row but loses the
        # "Output" label's column to its left.
        self._wrap(self.output_note, run, reserve=55)

        self.run_options = ttk.Frame(run, style=st("surface"))
        self.run_options.grid(row=2, column=0, columnspan=3, sticky="w", pady=(6, 0))
        self.chk_resume = ttk.Checkbutton(
            # ACT72-046 (v0.7.2 Phase 6): "Resume" promised to continue an earlier run, which a new run never does: each
            # first attempt starts in a newly reserved folder. The behaviour is unchanged; the words say what it is.
            self.run_options, text="Skip MP3s already in this run",
            variable=self.resume_var, style=st("checkbutton"))
        self.chk_overwrite = ttk.Checkbutton(
            self.run_options, text="Overwrite existing outputs without asking",
            variable=self.overwrite_var, style=st("checkbutton"))

        self.run_separator = ttk.Separator(run, orient=tk.HORIZONTAL,
                                           style=st("separator"))
        self.run_separator.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(8, 8))

        # Start is the primary action, so it leads the run row and is the
        # window's default button; the shared JobControlBar beside it owns
        # Pause, Resume, Cancel and Retry Failed but deliberately not Start.
        # Start locks through the shared matrix all the same, as a processing
        # option (set_locked).
        self.run_row = ttk.Frame(run, style=st("surface"))
        self.run_row.grid(row=4, column=0, columnspan=3, sticky="ew")
        self.run_row.columnconfigure(1, weight=1)
        self.go_btn = ttk.Button(self.run_row, text="Start", command=self.run_job,
                                 default="active", width=10,
                                 style=self._action_style("run"))
        self.go_btn.grid(row=0, column=0, sticky="nw", padx=(0, 12))
        # The shared run controls: the JobAdapter's control bar and status view
        # (progress, stage, ETA). Its Summary/Details view is *not* here -- the
        # one persistent log lives in Activity and is handed to every adapter.
        self.job_area = ttk.Frame(self.run_row, style=st("surface"))
        self.job_area.grid(row=0, column=1, sticky="nsew")
        self.job_area.rowconfigure(0, weight=1)
        self.job_area.columnconfigure(0, weight=1)

        # ---- Activity: the one Summary | Detailed log --------------------- #
        # Built once and handed to every run's JobAdapter via views= below, so a
        # fresh adapter's empty first render can never drop an earlier run's
        # lines (job_ui.SummaryDetailsView's own history/divider contract).
        # Summary is the adapter's own state/progress/warnings/failures/
        # completion projection; Detailed is that same technical detail plus
        # the raw engine stdout/stderr transcript, routed in through
        # _append_engine_output/append_detail so it never reaches Summary.
        act = self.activity
        act.columnconfigure(0, weight=1)
        act.rowconfigure(1, weight=1)
        bar = ttk.Frame(act, style=st("surface"))
        bar.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        bar.columnconfigure(0, weight=1)
        self.activity_note = ttk.Label(
            bar,
            text="Summary: progress and results.  Detailed: every step and the "
                 "engine transcript.",
            justify=tk.LEFT,
            **tone("secondary_label", "gray"),
        )
        self.activity_note.grid(row=0, column=0, sticky="w")
        self._wrap(self.activity_note, act, reserve=110)
        self.btn_clear_log = ttk.Button(bar, text="Clear Log", command=self.clear_log,
                                        style=self._action_style("clear_log"))
        self.btn_clear_log.grid(row=0, column=1, sticky="e", padx=(8, 0))
        self.log = job_ui.SummaryDetailsView(
            act, theme=bundle, height=LOG_HEIGHT, width=LOG_WIDTH_CHARS,
            details_label="Detailed", limit=LOG_LIMIT)
        self.log.frame.grid(row=1, column=0, sticky="nsew")

        self.bind("<Configure>", self._on_panel_configure, add="+")

        # The worker->GUI queues are drains on the one pump, not a second chain: the preparation worker's first, so
        # an adopted plan's run exists before the conversion worker's queue is read on the same tick.
        self._pump.add_drain(self._drain_preparation)
        self._pump.add_drain(self._drain_worker_queue)
        self._install_jobs(IDLE_RUN_ID, ())
        # The layout is measured once everything exists, then placed; the
        # first <Configure> of a mapped panel re-decides it for the real size.
        self._measure_layout()
        self._apply_layout(("stacked", "side"))
        self._pump.start()

    # ------- appearance: the shared compact control language -------

    def _style(self, key: str) -> str:
        """The shared compact style for *key* (native control inheritance on Aqua)."""
        return ui_widgets.style_name(self.appearance_bundle, key)

    def _action_style(self, action: str) -> str:
        """The outlined role style for a stable button action (v0.8.1)."""
        return ui_widgets.action_style(self.appearance_bundle, action)

    def _tone(self, key: str, fallback: str) -> dict:
        """Keyword arguments for a toned caption (secondary, link, warning, danger).

        Where the compact styles are active the caption takes the shared
        palette's role style, so it follows Light/Dark with everything else.
        Aqua also supplies semantic caption colors while keeping native
        control layouts and metrics.
        """
        name = self._style(key)
        return {"style": name} if name else {"foreground": fallback}

    def _on_appearance_changed(self, bundle: dict) -> None:
        """Re-color the few raw Tk widgets a ttk style mutation cannot reach.

        Every ttk widget here names a ``Compact.*`` style, and
        ``act.ui.appearance`` reconfigured those in place before calling this,
        so they have already repainted. What is left is classic Tk: the
        importer's ``Listbox``, the Activity log's two ``Text`` panes and the
        two comboboxes' drop-down lists. Nothing is rebuilt, so no import,
        selection, entered value, voice, worker count, log line, progress or
        running job moves.
        """
        self.appearance_bundle = bundle
        if getattr(self, "_closed", True):
            return
        importer = getattr(self, "importer", None)
        if importer is not None:
            importer.list.apply_appearance(bundle)
        log = getattr(self, "log", None)
        if log is not None:
            log.apply_appearance(bundle)
        for name in ("voice_combo", "combo_bitrate"):
            combo = getattr(self, name, None)
            if combo is not None:
                appearance.style_combobox_popdown(combo, bundle)

    # ------- the imported queue (owned by the shared manager) -------

    @property
    def manager(self) -> ImportedFileManager:
        """The single authority on the imported queue. Read it; never shadow it."""
        return self._manager

    def imported_files(self) -> list[Path]:
        """The imported paths, in queue order, from the manager's snapshot.

        Main thread only, and the list it returns is a plain copy: what a run
        freezes is this value, so a later import mutates the manager and never a
        run that has already started.
        """
        return [imported.path for imported in self._manager.snapshot().files]

    # ------- dialogs and confirmations, all on the owner thread -------

    def _choose_files(self) -> tuple[str, ...]:
        """The Add Files dialog. Order is the dialog's, and it is preserved."""
        chosen = tuple(filedialog.askopenfilenames(
            parent=self,
            title="Source files",
            initialdir=str(settings.remembered_dir(KEY_INPUT_DIR)),
            filetypes=[
                ("Audiobook sources", "*.pdf *.txt"),
                ("All files", "*.*"),
            ],
        ) or ())
        # Remembered only once the import commits (_settle_import_dir).
        self._pending_input_dir = settings.selected_dir(chosen, is_file=True)
        return chosen

    def _choose_folder(self) -> tuple[str, ...]:
        """The Add Folder dialog. One root, returned as the tuple the seam wants."""
        chosen = filedialog.askdirectory(
            parent=self, title="Folder of PDF / TXT files",
            initialdir=str(settings.remembered_dir(KEY_INPUT_DIR)), mustexist=True)
        self._pending_input_dir = settings.selected_dir(chosen, is_file=False)
        return (str(chosen),) if chosen else ()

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
            "Add a large number of files?",
            f"{outcome.proposed_count:,} files are ready to be added.\n\n"
            "Adding this many at once can make the queue slow to work with. "
            "Add them?",
        )

    # ------- voice selection -------

    def _on_voice_selected(self, event: object | None = None) -> None:
        label = self.selected_voice_label.get()
        entry = get_voice(label)
        if entry is None:
            # A label that names no registered voice (a removed voice's, or a stale one) selects nothing: the voice
            # behind it is not substituted, and Start refuses it with :func:`voice_registry.unavailable_voice_message`.
            # (Every registered voice is offered on every platform since v0.9.0 P01-E, so the macOS P4C substitution of
            # the default for a voice of an engine a Mac did not offer is gone with that case.)
            return
        # macOS (v0.8.x P2): a warm local-engine worker of another engine is released, off this thread; never one that
        # is serving a run. Nothing happens on Windows, where no worker exists.
        local_engine_host.engine_selected(entry.backend)

        self.voice_var.set(entry.voice_id)

        # Only the two retained, user-editable controls (Band 3) take a default
        # from the preset now; the pause/trim fields Phase 7 removed are read
        # directly from entry.timing_preset in options() instead, at run time.
        preset = entry.timing_preset
        self.rate_var.set(preset["rate"])
        self.kokoro_speed_var.set(preset["kokoro_speed"])

        if entry.backend == "omnivoice":
            # No speed/rate control (plan section 3 adds no tuning controls) and no notice line of its own: only the
            # status line, which appears when the voice cannot run here and says why.
            self.backend_label_var.set(
                f"Engine: {OMNIVOICE_ENGINE_LABEL}  |  Voice: {entry.voice_id}  "
                f"|  Group: {entry.group_label}"
            )
            self.kokoro_speed_frm.grid_remove()
            self.edge_rate_frm.grid_remove()
            self.kokoro_notice_lbl.grid_remove()
            self._refresh_voice_status(entry)
        elif entry.backend == "kokoro":
            self.backend_label_var.set(
                f"Engine: Kokoro local AI  |  Voice code: {entry.voice_id}  "
                f"|  Group: {entry.group_label}"
            )
            self.edge_rate_frm.grid_remove()
            self.kokoro_speed_frm.grid()
            # v0.7.2 Phase 5 (ACT72-007). Since v0.7.0 the model files are
            # installed only through Install & Continue's reviewed download and
            # never fetched by a run, so the old "the first Kokoro run may
            # download ~300 MB" was untrue. And when they are missing, the
            # status line below already says what to do: the notice then
            # steps aside, so the two never stack and push Start off a
            # 920x600 window.
            notice = "Kokoro voices run locally on this computer, from their installed model files. "
            if sys.version_info >= (3, 13):
                notice += (
                    "WARNING: PyPI 'kokoro' currently requires Python 3.10–3.12. "
                    "Use a Python 3.12 virtual environment for Kokoro voices."
                )
            self.kokoro_notice_var.set(notice.strip())
            self._refresh_voice_status(entry)
        else:
            self.backend_label_var.set(
                f"Engine: Microsoft Edge TTS  |  Voice ID: {entry.voice_id}  "
                f"|  Group: {entry.group_label}"
            )
            self.kokoro_speed_frm.grid_remove()
            self.edge_rate_frm.grid()
            self.kokoro_notice_lbl.grid_remove()
            self._refresh_voice_status(entry)
        # A notice or setup message may have appeared or gone: the sections'
        # heights changed, so the layout's floors (and possibly its
        # arrangement) are re-derived from the widgets as they now are.
        self._content_changed()

    def _voice_status(self, entry) -> tuple[bool, str]:
        """``(ok, reason)`` for *entry* from the engine seams alone, changing nothing on screen."""
        return self._readiness_question(entry)()

    def _readiness_question(self, entry):
        """:func:`~act.features.tts.preparation.voice_readiness` for *entry*, bound to this panel's seams and nothing else of it (v0.8.2 CP4).

        The callable holds the seam functions, not the panel, so the preparation worker can ask it again without
        reaching any widget, Tk variable or panel state.
        """
        seams = {"omnivoice": self._omnivoice_status, "local_assets": self._local_assets}
        return lambda: tts_prep.voice_readiness(entry, **seams)

    def _voice_projection(self) -> tuple:
        """What the voice-status projection shows now: the message and which of its two lines are placed."""
        return (self.voice_status_var.get(), bool(self.voice_status_lbl.grid_info()),
                bool(self.kokoro_notice_lbl.grid_info()))

    def _refresh_voice_status(self, entry) -> tuple[bool, str]:
        """Project the selected voice's real availability onto this panel.

        Main thread only, and deliberately the *whole* of the projection: one
        boolean and one message, recomputed from the engine's own answer. There is
        no second registry here and no second state machine — a voice stays
        registered whatever this returns, and this returns what the engine says
        rather than deciding anything itself.

        Asked again at Start as well as at selection, because the answer can change
        while the panel is open: a reference recording the maintainer moves between
        picking a voice and pressing Start must stop the run, not fail inside it.

        Edge is never asked: nothing local has to be present for it. Since v0.7.0 a
        Kokoro voice is asked whether its verified model files are installed (they
        are never downloaded on first use), without loading or importing the engine.
        An OmniVoice voice asks the OmniVoice seam.
        """
        ok, reason = self._voice_status(entry)
        if entry is None or entry.backend not in ("kokoro", "omnivoice"):
            self._voice_available = True
            self.voice_status_var.set("")
            self.voice_status_lbl.grid_remove()
            return True, ""
        self._voice_available = bool(ok)
        if self._voice_available:
            self.voice_status_var.set("")
            self.voice_status_lbl.grid_remove()
        else:
            self.voice_status_var.set(reason)
            self.voice_status_lbl.grid()
        if entry.backend == "kokoro":
            # One Kokoro message at a time (ACT72-007): the notice while the voice
            # can run, the setup line while it cannot. Every caller re-measures.
            if self._voice_available:
                self.kokoro_notice_lbl.grid()
            else:
                self.kokoro_notice_lbl.grid_remove()
        return self._voice_available, reason

    # ------- worker -> GUI queue drain (main thread, on the one pump) -------

    def _append_engine_output(self, chunk: str) -> None:
        """Route raw engine stdout/stderr text into Detailed only, line-buffered.

        The engines write partial lines and multi-line bursts through
        ``QueueWriter``, and the worker's own milestone strings (``RunContext.log``) arrive through the same ``"log"`` queue kind; both belong in
        Detailed, never Summary, which is why this never touches
        ``self.log.append``/``set_summary``. Buffering until a complete line is
        seen avoids one full-widget redraw per ragged fragment -- no worse than
        the single insert per queue item this replaces -- and ``LOG_LIMIT``
        keeps the total bounded exactly as the sibling tools' own log does.
        """
        self._engine_output_buffer += chunk
        if "\n" not in self._engine_output_buffer:
            return
        *complete, self._engine_output_buffer = self._engine_output_buffer.split("\n")
        if complete:
            self.log.append_detail(complete)

    def _flush_engine_output_buffer(self) -> None:
        """Push any partial, not-yet-newline-terminated engine text to Detailed."""
        if self._engine_output_buffer:
            self.log.append_detail(self._engine_output_buffer)
            self._engine_output_buffer = ""

    def clear_log(self) -> None:
        """Clear the visible Summary + Detailed text only. The run's own
        history — its event stream, its frozen result — is untouched."""
        self.log.clear()

    def open_output_folder(self) -> None:
        """Reveal this run's own numbered output folder, or the tool's parent
        folder before any run has reserved one -- matching the sibling MP3/M4B
        tools' own Open Output Folder behavior."""
        try:
            target = output_paths.reveal_target(self._run_directory, run_plan.TOOL_KEY)
        except output_paths.OutputPathError as exc:
            messagebox.showerror("Output folder", exc.message)
            return
        sp.reveal_in_file_manager(target)

    def _drain_worker_queue(self) -> None:
        """Drain the conversion worker's queue. Registered once, on the pump.

        The single :class:`~act.ui.main_thread.MainThreadPump` calls this on every tick,
        alongside the import poller and the job adapter's own drain, so exactly one
        Tk callback is ever outstanding. It carries the engine transcript, the
        measured timings and the settled result — never a state claim, which only a
        controller snapshot may make.
        """
        try:
            while True:
                kind, payload = self._log_q.get_nowait()
                if kind == "log":
                    self._append_engine_output(payload)
                elif kind == tts_worker.TIMING_MESSAGE:
                    self._record_timing(payload)
                elif kind == tts_worker.PARALLELISM_MESSAGE:
                    # The run's effective workers: files finish side by side, so the ETA divides by them.
                    if self._estimator is not None:
                        self._estimator.set_parallelism(int(payload))
                elif kind == tts_worker.RESULT_MESSAGE:
                    self._settle(payload)
                elif kind == "done":
                    self._flush_engine_output_buffer()
                    self.log.append_detail(str(payload))
                    self._finish_idle()
        except queue.Empty:
            pass

    def _record_timing(self, sample: TimingSample) -> bool:
        """Apply one measured duration to this run's estimate. Main thread only.

        Reached only from the drain above, so this is the single place any estimator
        is ever mutated and the worker never holds one at all. A sample is dropped,
        inertly, if the panel has closed, if it belongs to a run this panel has moved
        on from, or if it belongs to an earlier attempt of the same run — none of
        which is an error, because the estimate it described no longer exists.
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
        """Take the settled run so the shared controls can offer what it allows.

        The result is the only authority on what failed and what may be retried;
        this panel keeps no rival list beside it.
        """
        self._result = result
        jobs = getattr(self, "jobs", None)
        if jobs is not None and not jobs.closed:
            jobs.set_result(result)
        self._run_folders.settled(self._run_directory, keep_for_retry=bool(getattr(result, "has_retryable", False)))

    def _finish_idle(self) -> None:
        self._busy.clear()
        self.go_btn.configure(state=tk.NORMAL)

    def set_locked(self, locked: bool) -> None:
        """The shared lock matrix's hook onto this panel's processing options.

        The imported queue is *not* locked here: it is registered with the adapter
        as imported input and locks through the same matrix as a separate kind. The
        import *status* bar deliberately stays live either way — a scan that was
        already running when a conversion started can still be stopped, and that stop
        reaches the coordinator only, never this run's controller.
        """
        # Resume, the Edge speech rate and the Kokoro speed are frozen into the run at Start like every other option
        # here (v0.7.2, ACT72-014): left editable they looked live and changed nothing. Open Output Folder and Clear
        # Log are not options, so neither locks.
        for widget in (self.go_btn, self.spin_workers, self.chk_overwrite,
                       self.chk_resume, self.entry_rate, self.spin_kokoro_speed):
            widget.configure(state=tk.DISABLED if locked else tk.NORMAL)
        # The two dropdowns are pick-one lists, never typeable: unlocking them
        # returns them to "readonly", not to "normal".
        for combo in (self.combo_bitrate, self.voice_combo):
            combo.configure(state=tk.DISABLED if locked else "readonly")

    # ------- the shared run controls -------

    @property
    def job_estimator(self):
        """The current run's rolling estimate, or ``None`` before the first run."""
        return self._estimator

    def destinations(self) -> dict:
        """Occurrence id to planned output, for the frozen run. A copy, always."""
        return dict(self._destinations)

    def _install_jobs(self, run_id: str, item_ids) -> None:
        """Point the shared run controls at one run. Main thread only.

        A run owns its event stream and its estimate, and neither can be rebound, so
        a new run gets a new adapter in the same container. The retired one is closed
        once the new one is in place, which is what drops its drain — the pump keeps
        exactly one job drain however many runs a session performs.

        This is also the one point at which an attempt's publication authority is
        retired. It matters because a retry re-uses the original ``RunSnapshot`` and
        therefore the original run id: without retirement, a late report from the
        attempt being re-run would carry the live run's id and be indistinguishable
        from a live one.

        v0.8.2 Checkpoint 4: **build, swap, retire** (the MP3 Tool's R1 order). The new
        adapter is built completely -- constructed, dressed, registered, placed and
        rendered -- while the previous one is untouched and live; only then do plain
        assignments make it the panel's, and the previous one is retired as cleanup.
        If building fails, :class:`_AttemptNotStarted` is raised and nothing has
        changed: the previous job area, its run, its result and its Retry Failed are
        exactly as they were.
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
                # The shared compact bundle, exactly as Cover Image's controls use it.
                theme=bundle,
                pull=main_thread.queue_pull(event_q),
                estimator=estimator,
                # The one session log this application already opens. Technical detail
                # and failures reach it through the stream; milestones deliberately do
                # not, because they are already on screen.
                bridge=job_reporting.LoggerBridge(),
                item_ids=item_ids,
                on_pause=self.pause,
                on_resume=self.resume,
                on_cancel=self.cancel_job,
                on_retry=self.retry_failed,
                # The panel's one persistent Summary/Detailed log, not a fresh view
                # per adapter -- matches the MP3 Tool/M4B Maker/M4B Metadata Editor
                # pattern. The adapter renders into it; it neither places nor closes it.
                views=self.log,
            )
        except Exception as exc:  # noqa: BLE001 - JobAdapter undoes its own failed construction
            raise _AttemptNotStarted(f"the job area could not be built ({type(exc).__name__}: {exc})") from exc
        try:
            # One progress model, not two: this panel's indicator *is* the shared status
            # view's, so nothing can draw a second, disagreeing bar.
            progress = jobs.status.indicator
            # Per-instance restyling only, exactly as Cover Image does it: the shared
            # indicator stays generic for every panel that has not adopted the
            # compact system, but inside this one an unstyled native frame would be
            # a light island in Dark, and the status line sits on the section
            # surface rather than the window. Aqua names inherit native controls.
            progress.frame.configure(style=ui_widgets.style_name(bundle, "card"))
            progress.bar.configure(style=ui_widgets.style_name(bundle, "progressbar"))
            progress.label.configure(style=ui_widgets.style_name(bundle, "secondary_label"))
            jobs.status.label_status.configure(
                style=ui_widgets.style_name(bundle, "secondary_label"))
            if self._is_aqua:
                # v0.8.2 Revision 51: the run controls keep the outline roles the
                # shared job bar gives them (Pause/Resume/Retry Failed yellow,
                # Cancel red; Appendix A). The v0.6.5 Toolbutton restyle that
                # replaced them on aqua predates the v0.8.1 role buttons, which
                # Converter and Cover already show here at the same native size.
                # The status row's progress bar defaults to 240px (job_ui.py's own
                # ``JobStatusView``); at that length it, not the button row above,
                # is what keeps Output & Run wide on aqua. Narrower still reads
                # fine -- it is a bare progress bar, no tick marks or labels of
                # its own to lose -- and the done/total/percent text stays in its
                # separate label untouched.
                progress.bar.configure(length=PROGRESS_BAR_AQUA_LENGTH)
            # The bar's request outside the split arrangement, whatever the platform
            # made it above; _arrange_job_controls narrows it only in split.
            progress_length = int(float(str(progress.bar.cget("length"))))
            jobs.frame.grid(row=0, column=0, sticky="nsew")
            jobs.render()
            # Registered after the adapter's renders (v0.8.2 CP4): a run's job area first applies the lock matrix to
            # these at the run's first state change, so a run accepted from a locked preparation is never unlocked and
            # locked again in between -- each flip of the imported list re-measures every row in Tk (about 40 ms at
            # 5,000 files). The job area built at construction renders once more with them, exactly as before.
            jobs.register_inputs(self.importer)
            jobs.register_options(self)
            if previous is None:
                jobs.render()
        except Exception as exc:  # noqa: BLE001 - the half-built adapter goes; the previous one stays
            self._retire_adapter(jobs)
            raise _AttemptNotStarted(f"the job area could not be built ({type(exc).__name__}: {exc})") from exc
        # --- SWAP: plain assignments, nothing that can fail half-way ------------ #
        retiring = getattr(self, "_publisher", None)
        self._publisher = None
        self.jobs = jobs
        self._event_q = event_q
        self._estimator = estimator
        self.progress = progress
        self._progress_length = progress_length
        # --- RETIRE: cleanup, never a decision ---------------------------------- #
        problems: list[str] = []
        if retiring is not None:
            try:
                retiring.close()
            except Exception as exc:  # noqa: BLE001 - closing sets a flag; reported, never fatal
                problems.append(f"publisher: {type(exc).__name__}: {exc}")
        if previous is not None:
            problems.extend(self._retire_adapter(previous))
        try:
            self._arrange_job_controls(
                self._layout_mode[1] if self._layout_mode is not None else "stack")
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

    # ------- layout: measured, responsive, never a whole-tool scrollbar -------

    def _wrap(self, label: ttk.Label, container: tk.Misc, reserve: int = 0) -> None:
        """Register a caption whose wraplength follows ``container``'s width.

        ``reserve`` is the room the caption shares its row with (a button
        beside it). A caption registered here can never force its section
        wider, which is what lets the controls alone decide the layout.
        """
        self._wrapped.append((label, container, reserve))

    def _wrap_target(self, owner_width: int, reserve: int) -> int:
        inset = SECTION_PADDING[0] + SECTION_PADDING[2] + 6
        return max(WRAP_WHILE_MEASURING, int(owner_width) - inset - reserve)

    def _intended_widths(self) -> dict | None:
        """Each section's width in the current layout, from the layout's own math.

        Deliberately *not* read back from ``winfo_width``: a wrapped caption's
        requested width follows its wraplength, so wrapping to the allocated
        width would let a section's request chase its previous allocation and
        ratchet one column wider on every resize.
        """
        width = self.winfo_width()
        if width <= 1 or self._layout_mode is None or self._needs is None:
            return None
        panel_mode, inner = self._layout_mode
        full = width - 2 * OUTER_PAD
        if panel_mode == "split":
            left = self._left_width(width, inner)
            right = full - COLUMN_GAP - left
            return {self.sources_section: left, self.voice_section: left,
                    self.run_section: right, self.activity: right}
        if panel_mode == "wide":
            left = self._left_width(width, inner)
            activity = full - COLUMN_GAP - left
        else:
            left = activity = full
        if inner == "side":
            half = left // 2
            voice, run = half - SECTION_GAP, left - half
        else:
            voice = run = left
        return {self.sources_section: left, self.voice_section: voice,
                self.run_section: run, self.activity: activity}

    def _rewrap(self) -> bool:
        """Wrap every caption to its section's intended width. True if any moved."""
        widths = self._intended_widths()
        if widths is None:
            return False
        changed = False
        for label, owner, reserve in self._wrapped:
            target = self._wrap_target(widths[owner], reserve)
            if int(float(str(label.cget("wraplength")) or 0)) != target:
                label.configure(wraplength=target)
                changed = True
        return changed

    def _arrange_sections(self, inner: str) -> None:
        """Re-grid the few controls whose best arrangement depends on width.

        ``"side"`` is the arrangement used when Voice & Audio and Output & Run
        sit side by side: the whole Sources section is then wide, so the import
        options take one row with the import status bar beside them, and the
        narrower Output & Run section stacks its two run options. ``"stack"``
        is the reverse. ``"narrow"`` is the small-window split arrangement:
        Sources shares its column with Voice & Audio and Output & Run shares
        its column with Activity, so the six import actions take two rows of
        three, the options take the ``"stack"`` rows, the run options stack
        and the job controls take two rows of two. Only grid positions change
        -- no widget, variable or callback is created, and nothing here
        reaches the shared importer's state (ImportOptionsBar leaves its
        layout to the adopting panel).
        """
        narrow = inner == "narrow"
        # §1's first two steps for a tight window, in split only: less padding
        # and chrome, and a path field that asks for less (it still stretches).
        padding = SPLIT_SECTION_PADDING if narrow else SECTION_PADDING
        for section in (self.sources_section, self.voice_section, self.run_section,
                        self.activity):
            section.configure(padding=padding)
        self.voice_separator.grid_configure(pady=(4, 3) if narrow else (8, 6))
        self.run_separator.grid_configure(pady=(4, 4) if narrow else (8, 8))
        self.entry_outdir.configure(width=SPLIT_OUTDIR_CHARS if narrow else OUTDIR_CHARS)
        gap = 3 if narrow else 6
        per_row = 3 if narrow else len(import_ui.ImportedFileList.ACTIONS)
        for index, (key, _label) in enumerate(import_ui.ImportedFileList.ACTIONS):
            row, column = divmod(index, per_row)
            self.importer.list.buttons[key].grid_configure(
                row=row, column=column, padx=(0 if column == 0 else 6, 0),
                pady=(0 if row == 0 else gap, 0), sticky="ew" if narrow else "")
        options = self.importer.options
        types = list(options.type_buttons.values())
        count = len(types)
        for column, button in enumerate(types):
            button.grid_configure(row=0, column=column, columnspan=1, sticky="w",
                                  padx=(0 if column == 0 else 10, 0), pady=0)
        self._arrange_job_controls(inner)
        self._arrange_audio(fold=narrow and self._is_aqua)
        if narrow:
            options.check_subfolders.grid_configure(
                row=0, column=count, columnspan=1, sticky="w", padx=(18, 0), pady=0)
            options.check_hidden.grid_configure(
                row=1, column=0, columnspan=count, sticky="w", padx=0, pady=(1, 0))
            options.check_duplicates.grid_configure(
                row=1, column=count, columnspan=1, sticky="w", padx=(18, 0), pady=(1, 0))
            options.frame.grid_configure(row=1, column=0, columnspan=2, sticky="w",
                                         pady=(gap, 0))
            self.importer.status.frame.grid_configure(
                row=2, column=0, columnspan=2, sticky="ew", padx=0, pady=(gap, 0))
            self.chk_resume.grid(row=0, column=0, sticky="w", padx=0, pady=0)
            self.chk_overwrite.grid(row=1, column=0, sticky="w", padx=0, pady=(1, 0))
        elif inner == "side":
            extras = (options.check_subfolders, options.check_hidden,
                      options.check_duplicates)
            for offset, check in enumerate(extras):
                check.grid_configure(row=0, column=count + offset, columnspan=1,
                                     sticky="w", padx=(18 if offset == 0 else 12, 0),
                                     pady=0)
            options.frame.grid_configure(row=1, column=0, columnspan=1, sticky="w",
                                         pady=(6, 0))
            self.importer.status.frame.grid_configure(
                row=1, column=1, columnspan=1, sticky="e", padx=(12, 0), pady=(6, 0))
            self.chk_resume.grid(row=0, column=0, sticky="w", padx=0, pady=0)
            self.chk_overwrite.grid(row=1, column=0, sticky="w", padx=0, pady=(2, 0))
        else:
            options.check_subfolders.grid_configure(
                row=0, column=count, columnspan=1, sticky="w", padx=(18, 0), pady=0)
            options.check_hidden.grid_configure(
                row=1, column=0, columnspan=count, sticky="w", padx=0, pady=(4, 0))
            options.check_duplicates.grid_configure(
                row=1, column=count, columnspan=1, sticky="w", padx=(18, 0), pady=(4, 0))
            options.frame.grid_configure(row=1, column=0, columnspan=2, sticky="w",
                                         pady=(6, 0))
            self.importer.status.frame.grid_configure(
                row=2, column=0, columnspan=2, sticky="ew", padx=0, pady=(6, 0))
            self.chk_resume.grid(row=0, column=0, sticky="w", padx=0, pady=0)
            self.chk_overwrite.grid(row=0, column=1, sticky="w", padx=(18, 0), pady=0)

    def _arrange_audio(self, fold: bool) -> None:
        """MP3 bitrate and File workers side by side, or -- narrow, on aqua -- File workers beneath.

        v0.8.x P1B remediation (ACT72-078): under aqua metrics the side-by-side
        pair was the widest thing left in Voice & Audio, and with the Voice list
        it kept "split" from fitting the 1120x800 minimum. Grid positions only;
        Windows never folds.
        """
        label = getattr(self, "label_workers", None)
        if label is None:
            return
        if fold:
            label.grid_configure(row=1, column=0, sticky="w", pady=(4, 0))
            self.spin_workers.grid_configure(row=1, column=1, sticky="w", padx=(6, 0), pady=(4, 0))
            self.workers_note.grid_configure(row=2)
        else:
            label.grid_configure(row=0, column=2, sticky="w", pady=0)
            self.spin_workers.grid_configure(row=0, column=3, sticky="w", padx=(6, 0), pady=0)
            self.workers_note.grid_configure(row=1)

    def _arrange_job_controls(self, inner: str) -> None:
        """The shared job controls: one row, or two rows of two in ``"narrow"``.

        Pause | Resume above Cancel | Retry Failed keeps Output & Run narrow
        enough to share the right column with Activity, and the progress bar's
        *request* shrinks with it (it still stretches to the width it gets).
        Grid positions and a requested length only -- the shared control bar
        still decides which of the four is available.
        """
        jobs = getattr(self, "jobs", None)
        if jobs is None:
            return
        narrow = inner == "narrow"
        for index, button in enumerate(jobs.controls.buttons.values()):
            row, column = divmod(index, 2) if narrow else (0, index)
            button.grid_configure(row=row, column=column,
                                  padx=(0 if column == 0 else 6, 0),
                                  pady=(0 if row == 0 else 4, 0),
                                  sticky="ew" if narrow else "")
        length = PROGRESS_BAR_SPLIT_LENGTH if narrow else self._progress_length
        if int(float(str(self.progress.bar.cget("length")))) != length:
            self.progress.bar.configure(length=length)

    def _grid_workflow(self, panel_mode: str, inner: str) -> None:
        """Place the three workflow sections.

        Beside Activity ("wide") they are always one vertical column --
        Sources, then Voice & Audio, then Output & Run -- anchored to the top,
        with an empty spacer row taking any leftover height so the three read
        as one continuous workflow instead of drifting apart. Only when
        Activity sits beneath (the 920x600 minimum) may sections 2 and 3 share
        a row, because stacked they cannot fit that height at all.
        """
        flow = self.workflow
        for index in (0, 1, 2, 3):
            flow.rowconfigure(index, weight=0, minsize=0)
        for index in (0, 1):
            flow.columnconfigure(index, weight=0, minsize=0, uniform="")
        self.sources_section.grid(row=0, column=0, columnspan=2, sticky="nsew")
        if panel_mode == "split":
            # 1 over 2 only; 3 stands above Activity (_apply_layout places it).
            self.voice_section.grid(row=1, column=0, columnspan=2, sticky="nsew",
                                    padx=0, pady=(SECTION_GAP, 0))
            flow.columnconfigure(0, weight=1)
            flow.rowconfigure(0, weight=1)
            return
        if inner == "side":
            self.voice_section.grid(row=1, column=0, columnspan=1, sticky="nsew",
                                    padx=(0, SECTION_GAP), pady=(SECTION_GAP, 0))
            self.run_section.grid(in_=flow, row=1, column=1, columnspan=1,
                                  sticky="nsew", padx=0, pady=(SECTION_GAP, 0))
            # Equal halves: two cards of one width read as one deliberate row.
            flow.columnconfigure(0, weight=1, uniform="sections")
            flow.columnconfigure(1, weight=1, uniform="sections")
        else:
            self.voice_section.grid(row=1, column=0, columnspan=2, sticky="nsew",
                                    padx=0, pady=(SECTION_GAP, 0))
            self.run_section.grid(in_=flow, row=2, column=0, columnspan=2,
                                  sticky="nsew", padx=0, pady=(SECTION_GAP, 0))
            flow.columnconfigure(0, weight=1)
        if panel_mode == "wide":
            flow.rowconfigure(3, weight=1)
        else:
            flow.rowconfigure(0, weight=1)

    def _measure_layout(self) -> None:
        """Measure what each arrangement needs, from the live widgets.

        Every threshold :meth:`_choose_layout` uses comes from here -- the
        three sections' natural sizes in both inner arrangements, the Activity
        column's natural size, the imported list's row height, and how much
        height the list and the log may give up before their floors -- so the
        breakpoints follow the platform's real fonts and scaling rather than
        pixel constants. Widths are read with every caption narrowed to
        WRAP_WHILE_MEASURING, so prose never decides a section's width;
        heights are then read with each caption wrapped at the narrowest width
        its section will actually get. The list is measured at its natural
        IMPORTER_LIST_HEIGHT whatever it currently shows.
        """
        listbox = self.importer.list.listbox
        listbox.configure(height=IMPORTER_LIST_HEIGHT)
        needs: dict = {}
        sections = {"sources": self.sources_section, "voice": self.voice_section,
                    "run": self.run_section}
        for inner in ("stack", "side", "narrow"):
            self._arrange_sections(inner)
            for label, _owner, _reserve in self._wrapped:
                label.configure(wraplength=WRAP_WHILE_MEASURING)
            self.update_idletasks()
            widths = {name: widget.winfo_reqwidth() for name, widget in sections.items()}
            column = max(widths.values())
            if inner == "narrow":
                # Split: Sources and Voice & Audio share the left column,
                # Output & Run and Activity the right.
                left = max(widths["sources"], widths["voice"])
                narrowest = {self.sources_section: left, self.voice_section: left,
                             self.run_section: widths["run"],
                             self.activity: widths["run"]}
            else:
                narrowest = {
                    self.sources_section: (column if inner == "stack"
                                           else widths["sources"]),
                    self.voice_section: column if inner == "stack" else widths["voice"],
                    self.run_section: column if inner == "stack" else widths["run"],
                    self.activity: self.activity.winfo_reqwidth(),
                }
            for label, owner, reserve in self._wrapped:
                label.configure(wraplength=self._wrap_target(narrowest[owner], reserve))
            self.update_idletasks()
            needs[inner] = {name: (widths[name], widget.winfo_reqheight())
                            for name, widget in sections.items()}
            if inner == "side":
                # Activity at its own natural width -- what "wide" is judged by.
                needs["activity"] = (self.activity.winfo_reqwidth(),
                                     self.activity.winfo_reqheight())
            elif inner == "narrow":
                # Activity sharing the right column with Output & Run: its
                # caption wrapped to that column, so its height is the one
                # "split" has to fit beneath Output & Run.
                needs["activity_narrow"] = (self.activity.winfo_reqwidth(),
                                            self.activity.winfo_reqheight())
        row_px = listbox.winfo_reqheight() / IMPORTER_LIST_HEIGHT
        needs["list_row_px"] = row_px
        needs["list_give"] = int(row_px * (IMPORTER_LIST_HEIGHT - IMPORTER_FLOOR_ROWS))
        needs["list_give_split"] = int(
            row_px * (IMPORTER_LIST_HEIGHT - IMPORTER_SPLIT_FLOOR_ROWS))
        line = tkfont.Font(font=self.log.summary_text.cget("font")).metrics("linespace")
        needs["log_give"] = int(line) * (LOG_HEIGHT - LOG_FLOOR_LINES)
        self._needs = needs
        if self._layout_mode is not None:
            self._arrange_sections(self._layout_mode[1])
            self._size_list()

    def _workflow_needs(self, inner: str) -> tuple[int, int]:
        """The workflow column's natural width and its floor height."""
        n = self._needs
        sources, voice, run = n[inner]["sources"], n[inner]["voice"], n[inner]["run"]
        floor = sources[1] - n["list_give"]
        if inner == "narrow":
            # The split arrangement's left column: 1 over 2 only, the list at
            # its split floor.
            floor = sources[1] - n["list_give_split"]
            return (max(sources[0], voice[0]), floor + SECTION_GAP + voice[1])
        if inner == "side":
            # Two equal halves, each holding the wider of the two sections
            # (voice's half also carries the gap between them).
            half = max(voice[0] + SECTION_GAP, run[0])
            return (max(sources[0], 2 * half),
                    floor + SECTION_GAP + max(voice[1], run[1]))
        return (max(sources[0], voice[0], run[0]),
                floor + 2 * SECTION_GAP + voice[1] + run[1])

    def _split_right_needs(self) -> tuple[int, int]:
        """The split arrangement's right column: 3 over Activity at its floor."""
        n = self._needs
        run_w, run_h = n["narrow"]["run"]
        activity_floor = n["activity_narrow"][1] - n["log_give"]
        return run_w, run_h + SECTION_GAP + activity_floor

    def _choose_layout(self, width: int, height: int) -> tuple[str, str]:
        """Pick the arrangement for a panel of this size. A pure function of it.

        Activity goes beside the workflow only when the *vertical* workflow
        (Sources, Voice & Audio, Output & Run, one above the next) and the log
        both fit at their natural widths and the workflow's floor fits the
        height. Beside Activity the sections are never side by side.

        v0.6.6 Phase 3 (maintainer ruling 2026-09-28): where that cannot fit
        -- the real launcher's 920x600 and 1024x720 content areas, where the
        vertical workflow's floor alone is taller than the panel -- Activity
        still stays on the right: 1 over 2 on the left, 3 over Activity on the
        right ("split"), when both columns' measured floors fit. Only a panel
        too small even for that drops Activity beneath the workflow.

        (v0.7.2 Phase 6, ACT72-058, also chose a compact presentation of the
        Qwen3 voices' hardware disclosure here; it went with those voices in
        v0.9.0 P01-C.)
        """
        room_w = width - 2 * OUTER_PAD
        room_h = height - 2 * OUTER_PAD
        activity_w, activity_h = self._needs["activity"]
        activity_floor = activity_h - self._needs["log_give"]
        flow_w, flow_floor = self._workflow_needs("stack")
        # v0.8.2 Revision 51 (owner decision): on macOS a larger window never
        # shrinks a list, so TTS keeps the split arrangement at every size. Beside
        # Activity the list is capped at WIDE_LIST_ROWS, fewer than the split
        # list shows in the 1120x800 minimum window, and a maximized Mac window
        # adds mostly width (1512x842 on a 1512x982-point display).
        if (not self._is_aqua and room_w - COLUMN_GAP >= flow_w + activity_w
                and max(flow_floor, activity_floor) <= room_h):
            return ("wide", "stack")
        right_w, right_floor = self._split_right_needs()
        left_w, left_floor = self._workflow_needs("narrow")
        if (room_w - COLUMN_GAP >= left_w + right_w
                and max(left_floor, right_floor) <= room_h):
            return ("split", "narrow")
        side_w, _ = self._workflow_needs("side")
        return ("stacked", "side" if room_w >= side_w else "stack")

    def _apply_layout(self, mode: tuple[str, str]) -> None:
        """Grid the workflow and Activity for one arrangement, then set floors."""
        panel_mode, inner = mode
        self._arrange_sections(inner)
        self._grid_workflow(panel_mode, inner)
        for index in (0, 1):
            self.columnconfigure(index, weight=0, minsize=0)
            self.rowconfigure(index, weight=0, minsize=0)
        half = COLUMN_GAP // 2
        if panel_mode == "split":
            # 1 over 2 on the left, spanning the panel's height; 3 over
            # Activity on the right, Activity taking whatever height is left.
            self.workflow.grid(row=0, column=0, rowspan=2, sticky="nsew",
                               padx=(OUTER_PAD, half), pady=OUTER_PAD)
            self.run_section.grid(in_=self, row=0, column=1, columnspan=1,
                                  sticky="nsew", padx=(COLUMN_GAP - half, OUTER_PAD),
                                  pady=(OUTER_PAD, 0))
            self.activity.grid(row=1, column=1, sticky="nsew",
                               padx=(COLUMN_GAP - half, OUTER_PAD),
                               pady=(SECTION_GAP, OUTER_PAD))
            self.columnconfigure(1, weight=1)
            self.rowconfigure(1, weight=1)
        elif panel_mode == "wide":
            self.workflow.grid(row=0, column=0, rowspan=1, sticky="nsew",
                               padx=(OUTER_PAD, half), pady=OUTER_PAD)
            self.activity.grid(row=0, column=1, sticky="nsew",
                               padx=(COLUMN_GAP - half, OUTER_PAD), pady=OUTER_PAD)
            self.columnconfigure(1, weight=1)
            self.rowconfigure(0, weight=1)
        else:
            self.workflow.grid(row=0, column=0, rowspan=1, sticky="nsew",
                               padx=OUTER_PAD, pady=(OUTER_PAD, half))
            self.activity.grid(row=1, column=0, sticky="nsew",
                               padx=OUTER_PAD, pady=(COLUMN_GAP - half, OUTER_PAD))
            self.columnconfigure(0, weight=1)
            self.rowconfigure(0, weight=1)
            self.rowconfigure(1, weight=2)
        self._layout_mode = mode
        self._size_columns()
        self._size_list()
        self._rewrap()
        self._apply_floors()

    def _size_columns(self) -> None:
        """In the two-column layout, set the workflow column's width explicitly.

        The workflow gets its measured natural width plus a little breathing
        room (``_left_width``); Activity gets everything else. Set here rather
        than left to ``grid`` weights because the wrapped captions re-wrap to
        whatever width their column has, which makes a column's *request*
        follow its *allocation* -- with weights alone the workflow would
        ratchet wider on every resize at the log's expense.
        """
        if self._layout_mode is None or self._layout_mode[0] not in ("wide", "split"):
            return
        minsize = (self._left_width(self.winfo_width(), self._layout_mode[1])
                   + OUTER_PAD + COLUMN_GAP // 2)
        if int(self.grid_columnconfigure(0)["minsize"]) != minsize:
            self.columnconfigure(0, weight=0, minsize=minsize)

    def _left_width(self, width: int, inner: str) -> int:
        """The workflow column's width: natural, plus at most WORKFLOW_BREATHING.

        The workflow's controls are fixed-size, so width beyond what they need
        is empty band; the log is what turns room into readable lines. So the
        workflow takes half of any spare width up to WORKFLOW_BREATHING, and
        Activity takes all the rest.

        v0.6.5 Phase 8 macOS remediation: no breathing room on aqua. Native
        aqua metrics already measure each section's natural width generously
        (wider fonts, roomier control padding) -- the bonus this grants on
        Windows to keep a comparatively narrow natural column from looking
        cramped would only shrink Activity's share further here, on the
        platform where it can least afford it (plan Section 11's "Activity is
        dominant").
        """
        flow_w, _ = self._workflow_needs(inner)
        if width <= 1 or self._is_aqua:
            return flow_w
        # In split the right column's own need is Output & Run's measured
        # width (Activity shares it and simply takes that column's width).
        right_w = (self._split_right_needs()[0] if inner == "narrow"
                   else self._needs["activity"][0])
        spare = width - 2 * OUTER_PAD - COLUMN_GAP - flow_w - right_w
        return flow_w + min(WORKFLOW_BREATHING, max(0, spare) // 2)

    def _list_rows(self, height: int) -> int:
        """How many rows the imported list shows beside Activity at this height.

        As many as fit above sections 2 and 3, between IMPORTER_FLOOR_ROWS and
        WIDE_LIST_ROWS, in whole rows of the list's own measured row height.
        A pure function of the height, like the rest of the layout.
        """
        _, floor_h = self._workflow_needs("stack")
        room_h = height - 2 * OUTER_PAD
        spare_rows = int(max(0, room_h - floor_h) // self._needs["list_row_px"])
        return max(IMPORTER_FLOOR_ROWS,
                   min(WIDE_LIST_ROWS, IMPORTER_FLOOR_ROWS + spare_rows))

    def _size_list(self) -> None:
        """Beside Activity the list shows a fixed, compact number of rows and
        does not stretch; beneath it (the minimum) it keeps its natural request
        and gives way under weight down to its floor."""
        if self._needs is None or self._layout_mode is None:
            return
        listbox = self.importer.list.listbox
        if self._layout_mode[0] == "wide" and self.winfo_height() > 1:
            rows = self._list_rows(self.winfo_height())
        else:
            rows = IMPORTER_LIST_HEIGHT
        if int(listbox.cget("height")) != rows:
            listbox.configure(height=rows)

    def _apply_floors(self) -> None:
        """Keep the list and the log from being squeezed below their floors.

        ``grid`` takes a shortfall out of weighted rows only, and below a row's
        minsize it clips rather than shrinks -- so every elastic row gets a
        floor measured from the live widgets: the imported list keeps
        IMPORTER_FLOOR_ROWS rows, the log keeps LOG_FLOOR_LINES lines, and the
        panel's own rows keep their whole region at that floor. Measured after
        wrapping, so a caption that grew a line is already counted. Beside
        Activity the list is not elastic at all (``_size_list`` sets its rows),
        so there the Sources row has no weight and no floor.
        """
        if self._needs is None or self._layout_mode is None:
            return
        try:
            self.update_idletasks()
        except tk.TclError:  # pragma: no cover - torn down
            return
        give_list = self._needs["list_give"]
        give_log = self._needs["log_give"]
        self.activity.rowconfigure(
            1, weight=1, minsize=max(0, self.log.frame.winfo_reqheight() - give_log))
        activity_floor = max(0, self.activity.winfo_reqheight() - give_log)
        half = COLUMN_GAP // 2
        if self._layout_mode[0] == "wide":
            self.workflow.rowconfigure(0, weight=0, minsize=0)
            self.rowconfigure(0, weight=1, minsize=activity_floor + 2 * OUTER_PAD)
        elif self._layout_mode[0] == "split":
            # Left: the list gives way first, down to its floor. Right: Output
            # & Run keeps its natural height and Activity gives way to its
            # floor -- it is the row that takes, and gives up, the height.
            self.workflow.rowconfigure(
                0, weight=1,
                minsize=max(0, self.sources_section.winfo_reqheight()
                            - self._needs["list_give_split"]))
            self.workflow.rowconfigure(1, weight=0, minsize=0)
            self.rowconfigure(0, weight=0, minsize=0)
            self.rowconfigure(1, weight=1,
                              minsize=activity_floor + SECTION_GAP + OUTER_PAD)
        else:
            self.workflow.rowconfigure(
                0, weight=1,
                minsize=max(0, self.sources_section.winfo_reqheight() - give_list))
            flow_floor = max(0, self.workflow.winfo_reqheight() - give_list)
            self.rowconfigure(0, weight=1, minsize=flow_floor + OUTER_PAD + half)
            self.rowconfigure(1, weight=2,
                              minsize=activity_floor + OUTER_PAD + COLUMN_GAP - half)

    def _reflow(self, force: bool = False) -> None:
        width, height = self.winfo_width(), self.winfo_height()
        if width <= 1 or height <= 1:
            return
        mode = self._choose_layout(width, height)
        if force or mode != self._layout_mode:
            self._apply_layout(mode)
            return
        self._size_columns()
        self._size_list()
        if self._rewrap():
            self._apply_floors()

    def _on_panel_configure(self, event) -> None:
        if event.widget is not self or self._closed or self._needs is None:
            return
        self._reflow()

    def _content_changed(self) -> None:
        """A voice message appeared or went away: re-measure, then re-decide."""
        if self._closed or self._needs is None:
            return
        self._measure_layout()
        if self.winfo_width() > 1:
            self._reflow(force=True)
        elif self._layout_mode is not None:
            self._apply_layout(self._layout_mode)

    def _on_state(self, snapshot):
        """The controller's listener: copy its state into the event stream.

        The event is minted *from this snapshot*, so the UI can never show a state
        the controller did not actually reach; and it goes through the run's one
        publication authority, so it cannot overtake — or be overtaken by — a
        report the worker is making at the same moment.

        Called from whichever thread moved the run: the Tk thread for a button
        press, the worker or a pool thread for a checkpoint or a settlement.
        """
        publisher = self._publisher
        return None if publisher is None else publisher.state_changed(snapshot)

    def pause(self) -> None:
        """Ask the run to pause at its next boundary between source files."""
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

        Everything comes from the settled :class:`~act.core.jobs.RunResult`: the
        snapshot the run was accepted with, the failures it actually recorded, and
        the destinations that run planned. Nothing is read from the imported list,
        the widgets or the configuration as they stand now — which is what keeps a
        retried file landing where it would originally have landed, and what stops it
        overwriting an output that already succeeded.
        """
        result = self._result
        if result is None or self._busy.is_set() or self._preparing is not None or not result.has_retryable:
            return None
        options = result.snapshot.tool_options
        refusal = voice_refusal(options["backend"], options["voice_id"])
        if refusal is not None:
            # A frozen run is retried only with the registered voice it froze, never switched (plan section 7.5): a
            # retired or unknown engine, or a voice id its engine does not have (v0.9.0 P01-E), starts nothing.
            messagebox.showwarning("Voice unavailable", refusal)
            return None
        request = result.retry()
        try:
            return self._launch(request.snapshot, request.item_ids)
        except _AttemptNotStarted as exc:
            # v0.8.2 CP4: nothing changed hands -- the settled run and its Retry Failed are exactly as they were.
            self.log.append("Retry Failed could not be started; the previous result is unchanged.", exc.detail)
            messagebox.showerror("Retry not started", "Retry Failed could not be started. Nothing was changed.")
            return None

    # ------- starting and cancelling a conversion -------

    def run_job(self) -> None:
        """Validate, freeze the queue and settings, and hand the run to a preparation worker.

        v0.8.2 Checkpoint 4: every check below is made here, on Tk, exactly as before; the reservation and destination
        planning that used to follow in this same callback now run on the preparation worker (:meth:`_start_frozen`).
        """
        if self._busy.is_set() or self._preparing is not None:
            return
        snapshot = self._manager.snapshot()
        if snapshot.is_empty:
            messagebox.showwarning("Missing input", "Add at least one PDF or TXT file.")
            return

        # One backend value decides everything downstream: which engine converts,
        # which controls applied, how a destination is named. It comes from the
        # registry entry, never from the label the user sees, and a run carries it
        # frozen so a retry cannot be answered by today's dropdown.
        current_voice_entry = get_voice(self.selected_voice_label.get())
        if current_voice_entry is None:
            # v0.7.0 P02A: a label that names no registered voice is refused, never run as an Edge voice by default:
            # a renamed or reordered registry must not be able to switch the engine behind the person's back.
            messagebox.showwarning("Voice not recognised",
                                   unavailable_voice_message(self.selected_voice_label.get()))
            return
        speaker = self.voice_var.get().strip() or DEFAULT_SPEAKER
        backend = current_voice_entry.backend
        voice_id = current_voice_entry.voice_id
        if backend == "edge":
            # The same value _freeze_run will freeze, judged before anything is frozen or reserved (ACT72-044).
            problem = run_plan.edge_rate_problem(self.rate_var.get().strip() or "+0%", snapshot)
            if problem:
                messagebox.showwarning("Edge speech rate", problem)
                return
        elif backend == "kokoro":
            # The same value _freeze_run will freeze, judged before anything is frozen or reserved (ACT72-047).
            problem = run_plan.kokoro_speed_problem(self.kokoro_speed_var.get())
            if problem:
                messagebox.showwarning("Kokoro speed", problem)
                return

        # A locally cloned voice needs its reference recording on *this* computer.
        # Asked here rather than trusted from selection time, and before anything is
        # frozen, reserved or synthesised — so an unavailable voice stops the run at
        # the button instead of failing partway through a conversion. Nothing falls
        # back to another voice or another engine.
        shown = self._voice_projection()
        available, unavailable_reason = self._refresh_voice_status(current_voice_entry)
        if self._voice_projection() != shown:
            # v0.8.2 CP4: re-measured only when the voice message really appeared, changed or went away; an unchanged
            # projection cannot change the layout, and the full measurement held Tk about 0.2-0.3 s on every press.
            self._content_changed()
        component = None
        if not available:
            # v0.7.0 Install & Continue: a voice whose models are simply not installed is offered for installation;
            # anything installing cannot fix (a missing reference, an unsupported platform) is refused as before.
            component = self._installable(backend, voice_id, unavailable_reason)
            if component is None:
                messagebox.showwarning("Voice unavailable", unavailable_reason)
                return
            if self._pending_install:
                return

        # v0.7.0: an Edge conversion of a directly added file splits its sentences with the app's own verified English
        # sentence data. Missing or damaged, it is offered here -- asked, never fetched silently -- before anything is
        # frozen or reserved, so declining (or a failed download) leaves nothing behind.
        if backend == "edge" and run_plan.needs_sentence_data(snapshot) and not self._sentence_data_ready_or_installed():
            return

        snapshot = self._freeze_run(current_voice_entry, speaker, backend, voice_id)
        if component is not None:
            self._install_and_continue(component, unavailable_reason, snapshot, current_voice_entry)
            return
        self._start_frozen(snapshot, current_voice_entry)

    def _install_and_continue(self, component: str, reason: str, snapshot, entry) -> None:
        """Install the frozen run's voice, then start that SAME run exactly once.

        The run was captured before anything was installed (sources, settings, voice identity), so nothing the person
        changes meanwhile is read again, and no output folder is reserved until the voice is installed and re-checked.
        Skip, Cancel, a failure or closing the window abandons the run: it is never started later by itself.
        """
        before = _source_signatures(snapshot)
        self._pending_install = True
        try:
            outcome = self._install_dialog(self, component, reason) or {}
        finally:
            self._pending_install = False
        if self._closed:
            return
        if outcome.get("state") not in ("installed", "ready"):
            messagebox.showinfo("Conversion not started",
                                "The voice was not installed, so this conversion was not started and nothing was "
                                "created. Press Start again whenever you are ready.")
            return
        ok, why = self._refresh_voice_status(entry)
        self._content_changed()
        if not ok:
            messagebox.showwarning("Voice unavailable", why)
            return
        if _source_signatures(snapshot) != before:
            # The frozen run would narrate material that is no longer what was chosen: never silently.
            messagebox.showinfo("Conversion not started",
                                "The voice is installed, but a source file changed or was removed while it was being "
                                "installed, so this conversion was not started. Press Start again to narrate the "
                                "files as they are now.")
            return
        if self._busy.is_set() or self._preparing is not None:
            return
        self._start_frozen(snapshot, entry)

    def _sentence_data_ready_or_installed(self) -> bool:
        """True when the verified English sentence data is in place, or the person agreed and it was just installed.

        Asked, never assumed: No (or a failed or cancelled download) starts nothing and says so, and the next Create
        asks again. Nothing else is downloaded and nothing outside the app's folder is written.
        """
        detail = nltk_store.problem()
        if not detail:
            return True
        if self._pending_install:
            return False
        if not messagebox.askyesno(SENTENCE_DATA_TITLE, run_plan.sentence_data_question(detail)):
            messagebox.showinfo("Conversion not started",
                                "The English sentence data was not downloaded, so this conversion was not started and "
                                "nothing was created. Press Start again whenever you are ready.")
            return False
        self._pending_install = True
        try:
            error = self._fetch_sentence_data()
        finally:
            self._pending_install = False
        if self._closed:
            return False
        if error:
            messagebox.showwarning("Sentence data not installed",
                                   f"{error}\n\nThis conversion was not started. Check the internet connection and "
                                   "press Start again.")
            return False
        return True

    def _download_sentence_data(self, cancel) -> None:
        """The download itself (worker thread: no Tk object is touched)."""
        nltk_store.download(cancel=cancel)

    def _fetch_sentence_data(self) -> str:
        """Run :meth:`_download_sentence_data` behind a small modal window. Returns "" or why it failed."""
        # A plain flag, not another threading.Event: this module's two events are the run's busy and retirement flags.
        state: dict = {"cancel": False}

        def work() -> None:
            try:
                self._download_sentence_data(lambda: state["cancel"])
            except nltk_store.SentenceDataError as exc:
                state["error"] = str(exc)
            except Exception as exc:  # noqa: BLE001 - reported to the person, never swallowed
                state["error"] = f"The sentence data could not be installed ({type(exc).__name__}: {exc})."
            finally:
                state["done"] = True

        top = tk.Toplevel(self)
        top.title(SENTENCE_DATA_TITLE)
        top.transient(self.winfo_toplevel())
        top.resizable(False, False)
        ttk.Label(top, text=f"Downloading the English sentence data ({nltk_store.DOWNLOAD_SIZE_TEXT})…",
                  padding=(16, 16, 16, 8)).pack()
        bar = ttk.Progressbar(top, mode="indeterminate", length=300)
        bar.pack(padx=16, pady=(0, 8))
        cancel_button = ttk.Button(top, text="Cancel", command=lambda: (state.__setitem__("cancel", True),
                                                                         cancel_button.state(["disabled"])))
        cancel_button.pack(pady=(0, 16))
        top.protocol("WM_DELETE_WINDOW", lambda: state.__setitem__("cancel", True))
        bar.start(12)
        threading.Thread(target=work, daemon=True, name="sentence-data").start()

        def poll() -> None:
            if state.get("done"):
                bar.stop()
                top.destroy()
            else:
                top.after(100, poll)

        top.after(100, poll)
        try:
            top.grab_set()
        except tk.TclError:
            pass
        self.wait_window(top)
        return state.get("error", "")

    def _freeze_run(self, current_voice_entry, speaker: str, backend: str, voice_id: str):
        """Freeze everything this run will use (Decision 9A), on the main thread, and return the snapshot."""
        # v0.6.5 Phase 7 removed the user-editable pause/trim controls this used to read from widgets; the maintainer-approved
        # per-voice policy behind them is unchanged and is applied here directly from the registry instead (P9/P11 -- removing
        # a control is not license to change the policy it used to show).
        pause_kw, end_pause, paragraph_pause = run_plan.timing_options(current_voice_entry, backend)

        # Read every remaining Tk variable here on the main thread. The worker runs
        # off-thread, and touching Tk vars/widgets from another thread raises "main
        # thread is not in main loop"; the worker must use these plain copies and
        # talk to the GUI only through the thread-safe queues the pump drains.
        workers = run_plan.requested_workers(self.workers_var.get())
        kokoro_speed = run_plan.kokoro_speed_value(self.kokoro_speed_var.get())
        # Speech preparation (Plan 01B 4.7): the glossary and mode files are read and validated once, here, and the run
        # keeps the result by value. "off" (the default) reads nothing and changes nothing.
        speech_prep = speech_pipeline.build_snapshot(
            getattr(getattr(self._effective_config, "tts", None), "speech_prep", speech_pipeline.SETTING_OFF),
            user_dir=run_plan.SPEECH_USER_DIR)

        # Decision 9A, in one call: the imported queue, the catalog, the import
        # options, the effective configuration and every output-affecting setting
        # are copied here, on the main thread, and never consulted again.
        self._run_count += 1
        snapshot = capture_run(
            snapshot_id=f"tts-run-{self._run_count}",
            files=self._manager,
            catalog=self.import_catalog,
            import_options=self.importer.options.options(),
            effective_config=self._effective_config,
            tool_options=run_plan.freeze_tts_options(
                speaker=speaker,
                backend=backend,
                voice_id=voice_id,
                label=current_voice_entry.display_label,
                rate=self.rate_var.get().strip() or "+0%",
                resume=self.resume_var.get(),
                overwrite=self.overwrite_var.get(),
                bitrate=self.bitrate_var.get(),
                workers=workers,
                kokoro_speed=kokoro_speed,
                end_pause=end_pause,
                paragraph_pause=paragraph_pause,
                pause_kw=pause_kw,
                speech_prep=speech_prep,
            ),
            created_at=float(self._clock()),
        )
        return snapshot

    def _start_frozen(self, snapshot, entry=None) -> bool:
        """Accept the frozen *snapshot*: show "Preparing job…" and hand reservation and planning to a worker.

        v0.8.2 Checkpoint 4. Input is validated and the run frozen; only now is a run directory reserved -- merely
        opening the tool, importing, browsing or switching panels creates nothing. The reservation and every
        destination are decided on the preparation worker (:func:`~act.features.tts.preparation.prepare_start`), through Plan 2's planners and one
        shared collision tracker, keyed by occurrence id, named from the label frozen in *snapshot* -- exactly the
        names this panel planned on Tk before. This callback only freezes the output configuration in force now, shows
        the preparation, starts the worker and returns; the pump adopts the plan (:meth:`_on_preparation`).
        """
        if self._closed or self._busy.is_set() or self._preparing is not None:
            return False
        # The configuration in force at the press is the one the reservation resolves its base from, even if
        # Preferences change while the worker prepares (the press used to reserve at once, with the same answer).
        run_config = shared_config.get_effective()
        if entry is None:
            entry = get_voice(str(snapshot.tool_options.get("label", "")))
        self._preparations += 1
        preparation = prep.Preparation(
            label=tts_prep.CONVERSION_LABEL, number=self._preparations,
            inputs=tts_prep.RunInputs(snapshot=snapshot, run_config=run_config, readiness=self._readiness_question(entry)))
        self._preparing = preparation
        try:
            self._show_preparing(preparation)
            thread = self._thread_factory(lambda: tts_prep.prepare_start(preparation, self._prep_q.put),
                                          f"tts-prepare-{self._preparations}")
            # The worker lets Tk paint the press first (bounded): an idle callback, after the redraws queued above.
            try:
                self._paint_after = self.after_idle(preparation.painted.set)
            except tk.TclError:
                preparation.painted.set()
            thread.start()
        except Exception as exc:  # noqa: BLE001 - nothing was reserved yet; the panel must not stay locked
            if self._preparing is preparation:
                self._preparing = None
                left = preparation.withdraw()
                if left is not None:  # an inline body may already have offered its plan
                    self._release_unadopted(left)
                self._end_preparation(STATUS_PREPARATION_FAILED,
                                      "The conversion could not be prepared, so it was not started.",
                                      f"preparation worker could not start: {type(exc).__name__}: {exc}")
                messagebox.showerror("Conversion not started",
                                     "The conversion could not be prepared, so it was not started and nothing was "
                                     "created.")
            return False
        return True

    # ------- the preparation: Tk side -------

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
        self._show_preparation_progress(f"Preparing {preparation.inputs.file_count} file(s): planning output names")
        jobs.status.set_eta("")
        jobs.status.set_status(STATUS_PREPARING)

    def _show_preparation_progress(self, stage: str) -> None:
        self.jobs.status.apply(ProgressView(ProgressMode.INDETERMINATE, label=STATUS_PREPARING), stage=stage)

    def _drain_preparation(self) -> None:
        """The pump's preparation drain: handle what preparation workers said. Main thread only; never raises."""
        for _ in range(PREPARATION_DRAIN_LIMIT):
            try:
                message = self._prep_q.get_nowait()
            except queue.Empty:
                return
            current = message.preparation is self._preparing
            try:
                self._on_preparation(message)
            except Exception as exc:  # noqa: BLE001 - one bad message must not stop the pump that frees the panel
                # The current preparation's ending must free the panel even if handling it failed part-way (by then
                # ``_on_preparation`` may already have cleared ``_preparing``), as long as no run took over; a plan
                # it offered is released off Tk.
                if current and not self._busy.is_set() and not self._closed:
                    if self._preparing is message.preparation:
                        self._preparing = None
                    left = message.preparation.withdraw()
                    if left is not None:
                        self._release_unadopted(left)
                    try:
                        self._end_preparation(STATUS_PREPARATION_FAILED,
                                              "The conversion could not be prepared, so it was not started.",
                                              f"{type(exc).__name__}: {exc}")
                    except Exception:  # noqa: BLE001 - the pump must keep running
                        pass

    def _on_preparation(self, message: prep.PreparationMessage) -> None:
        """Adopt a finished plan and start the run, or end the preparation. Main thread only.

        A message from any preparation but the current one is stale: it is never acted on, and a plan it offered is
        taken back and its reservation released. A plan Cancel or Close withdrew is never adopted, so no synthesis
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
                # Only the stage line changes: one Tcl call. The bar is already moving, and every Tcl call made while
                # the worker plans has to win the GIL back from it (a full status repaint measured about 30 ms).
                try:
                    self.jobs.status.var_stage.set(
                        f"Preparing {preparation.inputs.file_count} file(s): planning output names ({percent}%)")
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
                                  f"preparation cancelled{f' ({message.text})' if message.text else ''}")
            return
        # A fault is worded by this tool, not by the shared hand-off.
        text = tts_prep.FAULT_TEXT if kind == prep.FAULT else message.text
        self._end_preparation(STATUS_PREPARATION_FAILED, f"Conversion not started: {text}",
                              message.detail or text)
        # The same dialog titles the press used when it reserved and planned on Tk: a refusal that is a warning is the
        # voice's, any other refusal the output folder's, and a fault is "Conversion not started".
        if kind == prep.REFUSED and message.warning:
            # The projection catches up with what the worker found (main thread; the seams answer again).
            self._refresh_voice_status(get_voice(self.selected_voice_label.get()))
            self._content_changed()
            messagebox.showwarning("Voice unavailable", text)
        elif kind == prep.REFUSED:
            messagebox.showerror("Output folder", text)
        else:
            messagebox.showerror("Conversion not started", text)

    def _end_preparation(self, status: str, line: str, detail: str) -> None:
        """Put the job area back exactly as the previous run left it, then say why nothing started."""
        self.jobs.render()
        self.jobs.status.set_status(status)
        self.log.append(line, detail)

    def _adopt(self, preparation: prep.Preparation, prepared: tts_prep.PreparedRun) -> None:
        """The prepared plan becomes the run. Main thread only; never raises.

        If the new attempt's job area cannot be built, nothing changed hands: the preparation ends as a failed one
        does -- the previous run, its result and Retry Failed untouched, the panel unlocked, the error shown -- and the
        reservation nobody will use is released off the Tk thread.
        """
        run_directory = prepared.reservation.run_directory
        try:
            self._launch(preparation.inputs.snapshot, preparation.inputs.snapshot.item_ids,
                         destinations=prepared.destinations, run_directory=run_directory)
        except Exception as exc:  # noqa: BLE001 - _AttemptNotStarted, or anything before the run took over
            if self._busy.is_set():
                raise  # the attempt owns the run: _launch settles its own failures from there on
            self._release_unadopted(prepared)
            text = "The conversion could not be started, so nothing was created."
            detail = exc.detail if isinstance(exc, _AttemptNotStarted) else f"{type(exc).__name__}: {exc}"
            self._end_preparation(STATUS_PREPARATION_FAILED, text, detail)
            messagebox.showerror("Conversion not started", text)

    def _release_unadopted(self, prepared: tts_prep.PreparedRun) -> None:
        """Release the still-empty run folder of a plan nobody will run, **off the Tk thread**. Main thread.

        A plan offered and then withdrawn (Cancel, Close, a stale ending) or one whose run could not be set up hands
        its reservation here exactly once -- :meth:`~act.core.preparation.Preparation.withdraw` and
        :meth:`~act.core.preparation.Preparation.adopt` decide that under the preparation's lock -- and a short-lived
        worker removes the folder only while it is still empty (``output_paths.release_if_empty``: links and anything
        inside are left alone; no source is ever touched). The call returns at once whatever the storage does; the
        worker needs neither Tk nor the pump.
        """
        reservation = prepared.reservation
        self._releases += 1

        try:
            self._thread_factory(lambda: tts_prep.release_unadopted(prepared), f"tts-release-{self._releases}").start()
        except Exception as exc:  # noqa: BLE001 - an empty folder left behind is harmless; a frozen window is not
            if not self._closed:
                self.log.append_detail(
                    f"An unused, empty run folder was left in place: {reservation.run_directory} "
                    f"({type(exc).__name__}: {exc})")

    def _launch(self, snapshot, item_ids, *, destinations=None, run_directory=None):
        """Accept one run — first attempt or retry — and hand it to a worker.

        The frozen snapshot decides everything: which occurrences run, in which
        order, with which voice, at which bitrate, with which pauses, and where each
        output goes. A retry re-uses the destinations its original run planned, so a
        retried file lands exactly where it would have landed and cannot take a name
        an earlier success already occupies.

        v0.8.2 Checkpoint 4: nothing of the panel's run state changes until the new
        attempt's job area is built (:meth:`_install_jobs` raises
        :class:`_AttemptNotStarted` before that, with the previous run, result and
        Retry Failed untouched). After it, the attempt owns the run: a conversion
        worker that cannot be started settles the attempt as failed through its own
        controller, so the panel never stays busy.
        """
        planned_outputs = self._destinations if destinations is None else dict(destinations)
        run_directory_now = self._run_directory if run_directory is None else run_directory

        options = snapshot.tool_options
        items = tts_worker.run_items(planned_outputs, item_ids)

        attempt = self._attempt + 1
        # The divider first: it freezes the previous attempt's lines into the
        # log's history, so the fresh adapter's empty first render cannot drop
        # them (mirrors the MP3 Tool/M4B Maker/M4B Metadata Editor convention).
        # ``run_directory`` is only ever non-None from a fresh run_job() call;
        # retry_failed() passes neither it nor destinations, which is exactly
        # the distinction a retry heading needs.
        heading = (f"Retry Failed — attempt {attempt}"
                  if run_directory is None
                  else f"Run {self._run_count} — {run_directory.name}")
        self.log.divider(f"{DIVIDER_MARK} {heading}")
        controller = job_control.JobController(
            snapshot.snapshot_id, listener=self._on_state, cancel_clock=time.monotonic)
        # BUILD (raises _AttemptNotStarted with nothing changed), SWAP, RETIRE.
        self._install_jobs(snapshot.snapshot_id, snapshot.item_ids)
        # From here the attempt owns the run.
        if run_directory is not None:
            self._run_folders.superseded(run_directory)  # a fresh run: the previous one can no longer be retried
        self._destinations = planned_outputs
        self._run_directory = run_directory_now
        self._snapshot = snapshot
        self._result = None
        self._attempt = attempt
        self._controller = controller
        if run_directory is not None:
            self.var_outdir.set(str(run_directory))
        # The bitrate the files will really have, when the one asked for is above what MP3 allows (v0.7.2, ACT72-021).
        note = run_plan.mp3_bitrate_note(options["bitrate"])
        if note:
            self.log.append(note)
        for line in run_plan.speech_prep_run_lines(options.get("speech_prep")):
            self.log.append_detail(line)
        # Built after the adapter, so it binds *this* attempt's queue, and before
        # the controller is started, so the very first state change is published.
        self._publisher = tts_worker.RunPublisher(
            snapshot, clock=self._clock, sink=self._event_q)

        params = tts_worker.run_params(
            snapshot, items, run_directory=self._run_directory, controller=self._controller,
            publisher=self._publisher, clock=self._clock, attempt=self._attempt)

        self._busy.set()
        try:
            self.go_btn.configure(state=tk.DISABLED)
            self.set_locked(True)
            self._controller.start()
            if self._run_directory is not None:
                self._publisher.output_location(self._run_directory)
            self._publisher.progress(0, len(items), stage=tts_worker.STAGE_CONVERT)
            self._worker = threading.Thread(
                target=self.conversion_worker, args=(params,), daemon=True)
            self._worker.start()
        except Exception as exc:  # noqa: BLE001 - v0.8.2 CP4: the run is settled, never left busy
            # Nothing was converted and no file was opened: the attempt settles as a failure through its own
            # controller and terminal event, and the "done" message returns the panel to idle on the next drain.
            self._worker = None
            run = tts_worker.RunContext(params, self._log_q)
            run.finish(lambda: run.settle_unstarted(exc))  # noqa: F821 - finish() calls it before this handler ends
            if self._controller.state is JobState.IDLE:
                # The controller itself never started, so no terminal event can unlock the options: do it here.
                try:
                    self.set_locked(False)
                    self.jobs.render()
                except tk.TclError:
                    pass
        return self._worker

    def cancel_job(self) -> None:
        """Ask the run to stop. Cooperative, and it wakes a paused worker.

        The controller is the only authority here. Pressing this does not make the
        run cancelled — it makes it *cancel-requested*, and only a worker arriving at
        a checkpoint, cleaning up and settling can make it ``CANCELLED``.

        v0.8.2 Checkpoint 4: during preparation there is no run yet. Cancel asks the
        preparation worker to stop at its next checkpoint and says so at once; the
        panel ends the preparation when the worker acknowledges (its empty run folder
        released, nothing started, the previous run as it was). A plan already offered
        is taken back here and its empty folder released off Tk, so it can never start.
        """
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
        controller = self._controller
        if controller is None or controller.is_terminal:
            return
        controller.request_cancel()
        # Whoever is asleep until its next poll learns of the latch now: the FFmpeg watchdog kills any encoder or decoder of
        # this run within one look, and a file waiting at the memory gate leaves it (v0.7.2). Both are no-ops when idle.
        ffmpeg_watch.wake()
        worker_limits.ASSEMBLY_GATE.wake()
        # macOS (v0.8.x P2): this run's local-engine worker ends too when it is not mid-request (paused, or finishing a
        # file); mid-request, the request's own Cancel poll ends it. Nothing on Windows, where there is no worker.
        snapshot = self._snapshot
        if snapshot is not None:
            local_engine_host.cancel_requested(str(snapshot.tool_options.get("backend", "")))
        # A panel-authored status line, not engine transcript: it belongs in
        # both panes, matching the sibling tools' own ``_say``/``append`` use.
        self.log.append("Cancelling… stopping the files being converted now; nothing unfinished will be saved.")

    # ------- teardown -------

    def close(self) -> None:
        """Close the import side and stop the pump. Idempotent, and safe late.

        A conversion is asked to stop first, which is what makes closing a *paused*
        run safe: the request wakes a worker waiting at a checkpoint, so the bounded
        join below finds a thread already unwinding rather than one that will never
        be woken. Closing the import adapter cancels any running scan, joins its
        worker within the coordinator's bounded timeout and makes every later event
        inert; closing the job adapter drops its drain and makes every later event
        inert; closing the pump cancels the outstanding callback and forgets every
        drain. Nothing is left scheduled.
        """
        if self._closed:
            return
        self._closed = True
        appearance.unregister_listener(self._on_appearance_changed)
        # v0.8.2 Checkpoint 4: a preparation still going stops at its next checkpoint and releases its own empty run
        # folder; a plan it already offered is taken back here and released off Tk, so nothing it planned can start
        # after the panel closed. Close never waits for the preparation worker.
        preparation, self._preparing = self._preparing, None
        if preparation is not None:
            left = preparation.withdraw()
            if left is not None:
                self._release_unadopted(left)
        if self._paint_after is not None:
            try:
                self.after_cancel(self._paint_after)  # a destroyed panel must leave no idle callback behind
            except tk.TclError:
                pass
            self._paint_after = None
        # Retired *before* the run is asked to stop, and deliberately so. Closing
        # takes no lock, so it cannot be blocked behind a report already in flight;
        # and a panel that is going away must draw nothing further, so the state
        # changes the cancellation below provokes have nowhere to go.
        publisher = self._publisher
        if publisher is not None:
            publisher.close()
        controller = self._controller
        if controller is not None and not controller.is_terminal:
            controller.request_cancel()
        worker = self._worker
        if worker is not None and hasattr(worker, "join"):
            worker.join(sp.close_budget(WORKER_JOIN_TIMEOUT))  # v0.8.x P5-I-R3: the orderly end's one deadline
        self._worker = None
        self._run_folders.close()
        importer = getattr(self, "importer", None)
        if importer is not None:
            importer.close()
        jobs = getattr(self, "jobs", None)
        if jobs is not None:
            jobs.close()
        pump = getattr(self, "_pump", None)
        if pump is not None:
            pump.close()

    def destroy(self):
        self.close()
        super().destroy()

    # ------- worker (thread) -------

    def conversion_worker(self, params: dict) -> None:
        """The conversion worker thread's entry: one attempt's body, handed the one queue this panel reads.

        Touches no widget, no Tk variable, no estimator and no object the main thread also mutates -- **including the
        imported-file manager**: everything it needs arrived in *params* as frozen values, and the only thing it reads of this
        panel is its queue, so a worker that can only reach ``_log_q`` is a worker that cannot read a Tk variable by accident.
        The body is :func:`~act.features.tts.worker.run_attempt` (v0.9.0 P06-F; it was this method).
        """
        tts_worker.run_attempt(params, self._log_q)


def build_ui(parent: tk.Misc) -> TtsPanel:
    """Build the TTS tool UI into ``parent`` and return the panel frame."""
    panel = TtsPanel(parent)
    panel.pack(fill=tk.BOTH, expand=True)
    return panel


def main() -> None:
    root = tk.Tk()
    root.title("TTS Audiobook — PDF / TXT → MP3")
    # The sibling tools' shared window contract. The panel's layout follows the
    # window's size, so the window must not be sized by the panel's request.
    root.geometry(ui_theme.DEFAULT_GEOMETRY)
    root.minsize(*ui_theme.MIN_SIZE)
    panel = build_ui(root)

    def _close():
        panel.close()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", _close)
    root.mainloop()


if __name__ == "__main__":
    main()
