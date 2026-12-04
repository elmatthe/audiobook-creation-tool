"""Desktop GUI for the PDF / TXT → MP3 audiobook engine — one unified queue.

The module and package names (``epub2tts_gui``, ``tts.epub2tts_edge``) are the upstream
project's names and are kept deliberately — see ``md-instructions/Decisions.md``
for the documented compatibility boundary. EPUB itself was retired as an application input
by maintainer decision on 2026-08-11; PDF and TXT are the only supported types.

v0.6.1 Plan 4 Phase 6 replaced this panel's two input models — a Single-file browse
box and a Batch-folder browse box, chosen with a mode radio — with **one unified
PDF/TXT queue** built on the shared Plan 3 importing foundation (drop §4.5, decisions
1A and 2A). The :class:`~shared.importing.ImportedFileManager` is now the only
authority on which files a run converts, in what order; nothing here keeps a parallel
list, and nothing here rediscovers a folder.

The panel also stopped being a closure. ``build_ui(parent)`` used to be a single
function holding ~30 ``tk.*Var``s in scope, which gave the shared adapters nothing to
attach a lifetime to. It is now :class:`TtsPanel`, a frame that owns its importer, its
one :class:`~shared.job_ui.MainThreadPump`, and a ``close()`` that tears both down.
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
through one :class:`RunPublisher`. It holds a single
lock across the whole of minting and publishing, which is what makes the order events
reach the adapter's queue the order the shared reporter numbered them.

Every occurrence's destination is planned once, before the run starts, and stored
**by occurrence id** — because re-running a failure needs identity, and a path is
not one.
The same file may sit in the queue twice, deliberately, as two occurrences with two
collision-safe destinations; a retry reuses the destination its original run planned
and therefore can never overwrite an earlier success.

v0.6.1 Plan 4 Phase 10 added a third engine. The maintainer approved all four
locally cloned Chatterbox voices on 2026-08-15, and they are registered in
``voice_registry`` alongside the Edge and Kokoro rows. What changed here is
deliberately small: the engine choice that used to be one ``is_kokoro`` boolean is
now the run's frozen ``backend``, and the worker makes a **three-way** decision at
the synthesis seam. There is no second queue, no second run, no second controller,
no second progress model and no second output planner — a Chatterbox run is the
same run, taking the same frozen snapshot down the same path, and only the call
that actually produces audio is different.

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
"""

from __future__ import annotations

import contextlib
import io
import math
import os
import queue
import re
import sys
import threading
import time
from dataclasses import dataclass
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
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

# Ensure the scripts/ root is importable so `tts.*` resolves whether this GUI is
# run directly (python scripts/tts/epub2tts_gui.py) or imported by the launcher.
_SCRIPTS_ROOT = Path(__file__).resolve().parent.parent
if str(_SCRIPTS_ROOT) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_ROOT))

from shared import appearance
from shared import config as shared_config
from shared import ffmpeg_utils
from shared import job_control
from shared import job_ui
from shared import nltk_store
from shared import output_paths
from shared import settings
from shared import subprocess_utils as sp
from shared import ui_theme

#: Central tool identifier for the shared output services.
TOOL_KEY = "tts"

# settings.json key (v0.8.1): where the Add Files / Add Folder dialogs open. Only the
# dialog location is remembered; the output folder is not per-tool state.
KEY_INPUT_DIR = "tts.input_dir"
from shared.cancellation import ConversionCancelled
from shared.import_coordination import ImportCoordinator
from shared.importing import (
    ImportedFileManager,
    SupportedType,
    SupportedTypeCatalog,
    planning_groups,
)
from shared.job_control import (
    FailureLog,
    FailureRecord,
    JobAction,
    JobState,
    ProgressMode,
    ProgressView,
    RunResult,
    capture_run,
)
from shared.output_paths import plan_flat, plan_mirrored, plan_multi_root
from shared.paths import RESOURCES_DIR
from tts import edge_failures
from tts import output_names
from tts import ffmpeg_watch, local_engine_host, publication, worker_limits
from shared import work_area
from tts.speech import pipeline as speech_pipeline
from tts.epub2tts_edge.epub2tts_edge import (
    DEFAULT_CHAPTER_PAUSE_MS,
    DEFAULT_END_OF_BOOK_PAUSE_MS,
    DEFAULT_PARAGRAPH_PAUSE_MS,
    DEFAULT_SENTENCE_PAUSE_MS,
    DEFAULT_SPEAKER,
    DEFAULT_TITLE_PAUSE_MS,
    DEFAULT_TRIM_SILENCE_DB,
    ensure_punkt,
)
from shared import engine_policy
from tts.voice_registry import (
    default_voice_label,
    get_voice,
    display_labels,
    offered_labels,
)

#: How long ``close()`` waits for a conversion worker to unwind.
WORKER_JOIN_TIMEOUT = 5.0
#: v0.8.x P5-I-R3 (macOS): after a Cancel, how long the run waits for its items in progress to stop, measured from the
#: click: each engine's T_stop (plan section 11.2.1, C2). An item still running then is never waited for again: the run
#: fails, naming it, instead of staying "Cancelling" for ever (and is never reported CANCELLED). Windows waits as
#: released (no Windows behaviour change).
ITEM_STOP_S = {"edge": 2.5, "kokoro": 2.0, "chatterbox": 2.0, "qwen3": 5.0, "omnivoice": 4.0}
#: ... for an engine not in the table: the largest bound.
ITEM_STOP_DEFAULT_S = 5.0
#: A local-engine worker's stop bound (C2: Kokoro, Chatterbox -- immediate SIGKILL, 2 s).
LOCAL_ENGINE_STOP_S = 2.0


def _ffmpeg_step_bound() -> float:
    """One FFmpeg step's stop bound (plan section 11.2.1, C2)."""
    return sp.FFMPEG_STOP_S


def _items_wait_bounded() -> bool:
    """Whether a cancelled run's wait for its items is bounded (macOS); Windows waits for every item, as released."""
    return sys.platform != "win32"
#: How often the run looks at its pool while items are in progress.
POOL_LOOK_S = 0.1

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

#: The one stage name this tool reports. Every progress event, every current-item
#: event and every failure record carries it, so Summary and Details agree.
STAGE_CONVERT = "converting"

#: The two work categories the rolling estimate keeps apart. A whole book through
#: the chapter/pause engine and one file through the chunked batch worker are not
#: comparable units, and :class:`~shared.job_control.EtaEstimator` clears its history
#: when the category changes rather than averaging two different kinds of work.
ETA_CATEGORY_DIRECT = "direct-conversion"
ETA_CATEGORY_FOLDER = "folder-conversion"

#: The queue message carrying one settled :class:`~shared.job_control.RunResult`.
RESULT_MESSAGE = "result"

#: The queue message carrying one finished file's measured duration.
TIMING_MESSAGE = "timing"


# --------------------------------------------------------------------------- #
# v0.6.5 Phase 6 (P14) -- requested vs. effective file-worker concurrency
#
# ``Workers = X`` is a requested WHOLE-FILE concurrency level, never permission
# to parallelize the chunks inside one source file: one worker owns one file
# and processes that file's synthesis units sequentially/in order, exactly as
# every engine call below already does on its own. v0.7.1: the effective count
# comes from ``tts.worker_limits`` -- min(requested, queued files, engine
# ceiling, Edge service ceiling, processors, free memory for the queued files'
# sizes) -- and is never silently ignored: the run log always states requested
# vs. effective, and which limit applied.
# --------------------------------------------------------------------------- #

#: Hard backend-safety ceilings (the values live in ``tts.worker_limits``). Edge's
#: is the online service ceiling; Kokoro's, Chatterbox's and Qwen3's are
#: correctness/resource constraints, not tuning choices.
#:
#: Kokoro (v0.6.5 Phase 9 fresh-review finding): ``kokoro_synth._get_pipeline``
#: caches one ``KPipeline`` per lang_code and every voice of that language
#: shares it (all five production voices share just two pipelines -- lang "a"
#: for af_heart/af_bella/am_michael, lang "b" for bf_emma/bm_george). That
#: pipeline's out-of-vocabulary fallback G2P (``misaki.espeak.EspeakFallback``,
#: used by every English voice) calls ``phonemizer.backend.EspeakBackend``,
#: whose own vendored source (``phonemizer/backend/espeak/api.py``) states the
#: underlying espeak-ng library is "not designed to be wrapped nor to be used
#: in multithreaded/multiprocess contexts (massive use of global variables)"
#: -- true even per-instance, since the isolation that module gives each
#: *instance* (a private ``dlopen`` copy) does not make one instance's own
#: calls reentrant. The Phase 6 "overlap proof" for Kokoro
#: (``test_tts_worker_concurrency.py``) only proved the executor dispatches
#: concurrently with ``kokoro_file_to_mp3`` stubbed out; it never exercised
#: the real pipeline, so this hazard was never actually ruled out. Any
#: out-of-vocabulary word (a real book's proper nouns, foreign terms, etc.)
#: hits this fallback, so two Kokoro files converting at once can race the
#: same shared, non-reentrant C library. Capped to 1 until a Phase-6-style
#: isolation proof is done for real (own pipeline per worker, or a lock
#: around the G2P call) -- see Decisions.md, 2026-09-26.
#: Chatterbox: see ``chatterbox_synth._get_model``/``load_conditionals``: one cached model
#: instance per device holds mutable conditioning state
#: (``model.conds``) that a second concurrent file would race.
EDGE_BACKEND_SAFE_WORKERS = worker_limits.EDGE_SERVICE_CEILING
KOKORO_BACKEND_SAFE_WORKERS = worker_limits.LOCAL_ENGINE_CEILINGS["kokoro"]
CHATTERBOX_BACKEND_SAFE_WORKERS = worker_limits.LOCAL_ENGINE_CEILINGS["chatterbox"]
#: Qwen3-TTS (v0.6.7 CP6): each file runs in its own worker process holding a multi-gigabyte model on the GPU (about
#: 5.4 GB of VRAM) or the CPU (about 6 GB of memory). A second concurrent file would double that on a machine that
#: has no room for it, and gains nothing on a GPU that is already the bottleneck, so it is one file at a time.
QWEN3_BACKEND_SAFE_WORKERS = worker_limits.LOCAL_ENGINE_CEILINGS["qwen3"]

#: The panel's own Workers box accepts 1 to this; the run then uses what the machine, the engine and the queue allow.
MAX_REQUESTED_WORKERS = 100

#: The queue message telling the main thread how many files the run converts at once (the ETA divides by it).
PARALLELISM_MESSAGE = "parallelism"


#: What the engine line says when a locally cloned voice is selected. Engine
#: wording lives here and never in a voice's name: the four voice labels are the
#: maintainer's own and are shown exactly as approved.
CHATTERBOX_ENGINE_LABEL = "Chatterbox Turbo (Local AI)"


def chatterbox_status(voice_id: str) -> tuple[bool, str]:
    """The panel's one question to the local cloning engine: can this voice run?

    Everything that makes the answer true or false — where the reference recording
    lives, what it must hash to, what cached voice data is bound to, whether the
    package is installed — belongs to ``tts/chatterbox_synth.py`` and stays there.
    This panel gets a boolean and a sentence fit to show a non-technical user, and
    knows nothing else about it.

    The import is lazy and both failure modes are answered rather than raised, so a
    machine with no local engine installed at all still builds this panel, still
    lists every voice, and still converts with Edge and Kokoro.
    """
    try:
        from tts.chatterbox_synth import voice_availability
    except Exception as exc:  # noqa: BLE001 - a missing engine is a status, not a crash
        return False, (
            "The local voice-cloning engine is not available on this computer "
            f"({exc}). Edge and Kokoro voices are unaffected."
        )
    try:
        return voice_availability(voice_id)
    except Exception as exc:  # noqa: BLE001 - likewise: report it, never crash a panel
        return False, (
            f"This voice could not be checked on this computer ({exc}). "
            "Edge and Kokoro voices are unaffected."
        )


def _default_chatterbox_status(voice_id: str) -> tuple[bool, str]:
    """The panel's default seam — one hop, so the module function stays patchable.

    A constructor keyword of the same name shadows :func:`chatterbox_status` inside
    ``__init__``, and binding the function object there would also freeze it. This
    resolves the name at call time instead.
    """
    return chatterbox_status(voice_id)


#: What the engine line says when a Qwen3-TTS voice is selected (the preset and cloned voices share one engine).
QWEN3_ENGINE_LABEL = "Qwen3-TTS (Local AI)"

#: v0.7.2 Phase 6 (ACT72-058, owner-approved). Where the window is too small for the full hardware and speed disclosure
#: (Decisions Q3/Q7) -- the 920x600 minimum -- it is presented as this button beside Install / repair, and the button
#: shows the complete disclosure. The label stays short enough to share that row in the split arrangement.
QWEN3_DETAILS_LABEL = "Hardware and speed..."
QWEN3_DETAILS_TITLE = "Qwen3 hardware and speed"


def qwen3_status(voice_id: str) -> tuple[bool, str]:
    """The panel's one question to the Qwen3 engine: can this voice run right now?

    Everything that makes the answer true or false -- the platform, the isolated environment, the model files, and for
    a clone its reference recording and approved transcript -- belongs to ``tts/qwen3_runtime.py``. The panel gets a
    boolean and a sentence fit for a non-technical user. The import is lazy and both failure modes are answered rather
    than raised, so a machine with nothing installed still builds this panel and still converts with every other
    engine.
    """
    try:
        from tts.qwen3_runtime import voice_availability
    except Exception as exc:  # noqa: BLE001 - a missing engine is a status, not a crash
        return False, (
            f"The Qwen3 voice engine is not available on this computer ({exc}). "
            "Every other voice is unaffected."
        )
    try:
        return voice_availability(voice_id)
    except Exception as exc:  # noqa: BLE001 - likewise: report it, never crash a panel
        return False, (
            f"This voice could not be checked on this computer ({exc}). "
            "Every other voice is unaffected."
        )


def _default_qwen3_status(voice_id: str) -> tuple[bool, str]:
    """The panel's default seam -- one hop, so the module function stays patchable (see ``_default_chatterbox_status``)."""
    return qwen3_status(voice_id)


def qwen3_hardware_note() -> str:
    """Where Qwen3 will run and how fast to expect it: honest, machine-dependent, never a promise."""
    try:
        from tts.qwen3_runtime import hardware_summary
        return hardware_summary()
    except Exception:  # noqa: BLE001 - a disclosure must never be the thing that breaks voice selection
        return "Qwen3 voices run locally and are slower than real time; speed depends on your computer."


def _default_qwen3_hardware() -> str:
    return qwen3_hardware_note()


def qwen3_setup_offered() -> bool:
    """Whether an "Install / repair Qwen3 voices" action makes sense here (Windows only, for now; never where the
    platform does not offer Qwen3 at all, macOS P4C)."""
    if not engine_policy.is_offered(engine_policy.QWEN3):
        return False
    try:
        from tts.qwen3_runtime import platform_supported
        return bool(platform_supported())
    except Exception:  # noqa: BLE001
        return False


def _default_qwen3_setup_offered() -> bool:
    """One hop, so the module function stays patchable (see _default_chatterbox_status)."""
    return qwen3_setup_offered()


#: What the engine line says when an OmniVoice voice is selected (v0.8.0).
OMNIVOICE_ENGINE_LABEL = "OmniVoice (Local AI)"


def omnivoice_status(voice_id: str) -> tuple[bool, str]:
    """The panel's one question to the OmniVoice engine: can this voice run right now?

    Everything that decides it -- the platform, the GPU, the isolated environment, the model files, the voice's own
    approved recording and transcript -- belongs to ``tts/omnivoice_runtime.py``. Lazy and never raising, like :func:`qwen3_status`, so a
    machine with nothing installed still builds this panel and converts with every other engine.
    """
    try:
        from tts.omnivoice_runtime import voice_availability
    except Exception as exc:  # noqa: BLE001 - a missing engine is a status, not a crash
        return False, (f"The OmniVoice voice engine is not available on this computer ({exc}). "
                       "Every other voice is unaffected.")
    try:
        return voice_availability(voice_id)
    except Exception as exc:  # noqa: BLE001 - likewise: report it, never crash a panel
        return False, f"This voice could not be checked on this computer ({exc}). Every other voice is unaffected."


def _default_omnivoice_status(voice_id: str) -> tuple[bool, str]:
    """One hop, so the module function stays patchable (see _default_chatterbox_status)."""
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


#: v0.7.0: the consent for the Edge voices' English sentence data (``shared.nltk_store``).
SENTENCE_DATA_TITLE = "English sentence data"


#: The only rate form the Edge service takes: a sign, a whole number and a percent sign (edge_tts 7.3.1 checks exactly
#: ``^[+-]\d+%$`` and refuses anything else, for every request of a folder-imported Edge file).
EDGE_RATE = re.compile(r"[+-]\d+%")


def edge_rate_problem(rate: str, imported) -> str:
    """Why the Edge speech rate cannot be used for this queue, or ``""``. v0.7.2 Phase 5, ACT72-044.

    Only folder-imported files send a rate (directly added Edge files keep Edge's natural pace), so a queue of direct
    files never needs one. Asked at Start, before anything is frozen or reserved: a malformed rate used to reserve a
    run folder and then fail every folder-imported Edge file, one service refusal at a time.
    """
    if all(entry.mirroring_root is None for entry in imported.files):
        return ""
    if EDGE_RATE.fullmatch(rate):
        return ""
    return (f"The Edge speech rate {rate!r} is not one the Edge voices accept. Type a sign, a whole number and %, "
            "for example +10% or -5% (+0% is normal speed). Nothing was started.")


#: Every voice family makes 24 kHz speech: Edge's service format, Kokoro's and Chatterbox's model rate, Qwen3's model
#: output (each measured on the app's real output, v0.7.2 Phase 6). Nothing here resamples it.
SPEECH_SAMPLE_RATE = 24000


def mp3_bitrate_ceiling_kbps(sample_rate: int) -> int:
    """The highest bit rate an MP3 at *sample_rate* can have: MPEG-1 Layer III (32, 44.1 and 48 kHz) 320 kbit/s,
    MPEG-2 (16, 22.05 and 24 kHz) 160, MPEG-2.5 (8, 11.025 and 12 kHz) 64."""
    if sample_rate >= 32000:
        return 320
    if sample_rate >= 16000:
        return 160
    return 64


def mp3_bitrate_note(requested: str, sample_rate: int = SPEECH_SAMPLE_RATE) -> str:
    """What to tell the person when *requested* is above what MP3 allows at the speech's sample rate, or ``""``.

    v0.7.2 Phase 6, ACT72-021: a 24 kHz voice asked for 192k or 320k was encoded at MPEG-2 Layer III's 160 kbit/s
    ceiling with no word to the user. The encoding is unchanged (no resampling); the person is told what the files get.
    """
    try:
        kbps = int(str(requested).strip().lower().removesuffix("k"))
    except ValueError:
        return ""
    ceiling = mp3_bitrate_ceiling_kbps(sample_rate)
    if kbps <= ceiling:
        return ""
    return (f"MP3 bitrate {requested}: the voices make {sample_rate / 1000:g} kHz speech, and an MP3 at that rate can "
            f"be at most {ceiling} kbit/s, so the files are written at {ceiling}k.")


#: The Kokoro speeds the panel offers (its spinbox's range; 1.0 is normal speed).
KOKORO_SPEED_MIN = 0.5
KOKORO_SPEED_MAX = 2.0


def kokoro_speed_problem(text: str) -> str:
    """Why a typed Kokoro speed cannot be used, or ``""``. v0.7.2 Phase 6, ACT72-047.

    The spinbox limits only its arrows: a typed 0, a negative number, ``nan`` or ``inf`` reached the engine unchecked,
    and a word silently became 1.0. Asked at Start, before anything is frozen or reserved, like the Edge speech rate.
    """
    raw = str(text).strip()
    try:
        speed = float(raw)
    except ValueError:
        speed = None
    if speed is not None and math.isfinite(speed) and KOKORO_SPEED_MIN <= speed <= KOKORO_SPEED_MAX:
        return ""
    return (f"The Kokoro speed {raw!r} cannot be used. Type a number from {KOKORO_SPEED_MIN} to {KOKORO_SPEED_MAX} "
            "(1.0 is normal speed). Nothing was started.")


def needs_sentence_data(imported) -> bool:
    """Whether an Edge run of this queue (an ``ImportedFileSnapshot``) uses the sentence data: a directly added file
    takes the rich engine, which splits sentences with NLTK; a folder-derived file takes the batch route, which does
    not. The Kokoro, Chatterbox and Qwen3 voices never use it."""
    return any(entry.mirroring_root is None for entry in imported.files)


def sentence_data_question(detail: str) -> str:
    return (f"The Edge voices split text into sentences with the app's English sentence data, and {detail}.\n\n"
            f"Download it now? It is {nltk_store.DOWNLOAD_SIZE_TEXT} from {nltk_store.SOURCE_TEXT}, kept inside this "
            f"folder in {nltk_store.folder_text()}. Nothing else is downloaded.\n\n"
            "Choose No to stop: this conversion is not started.")


def _default_local_assets(backend: str, voice_id: str) -> tuple[bool, str]:
    """Whether a Kokoro/Chatterbox voice's model files are installed (``tts.voice_install``); one hop, patchable."""
    from tts import voice_install
    return voice_install.models_status(backend, voice_id)


def _default_installable(backend: str, voice_id: str, reason: str):
    from tts import voice_install
    return voice_install.installable(backend, voice_id, reason)


def _default_install_dialog(panel, component: str, reason: str) -> dict:
    """Install & Continue: the review-and-install panel for one component, modal. Returns its outcome ({} if closed).

    The panel shows the exact downloads first; only its Install Selected Components button installs anything.
    """
    from shared.optional_setup_panel import OptionalSetupPanel
    from tts import runtime_support

    top = tk.Toplevel(panel)
    top.title("Install & Continue")
    top.geometry("700x580")
    top.minsize(560, 460)
    top.transient(panel.winfo_toplevel())
    theme = getattr(panel, "appearance_bundle", None)
    window_color = ((theme or {}).get("colors") or {}).get("window")
    if window_color:
        top["background"] = window_color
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


def _default_qwen3_setup_dialog(panel) -> None:
    """Open the install/repair dialog modally. The import is lazy: nothing of it loads until it is asked for."""
    from tts import qwen3_install_ui

    qwen3_install_ui.run_dialog(panel, theme=panel.appearance_bundle, confirm=job_ui.ask_confirm,
                                style_name=job_ui.style_name, on_change=panel._on_qwen3_setup_changed)


@dataclass(frozen=True)
class TimingSample:
    """How long one finished file actually took, as plain immutable data.

    The estimate lives in one :class:`~shared.job_control.EtaEstimator` that the
    shared job adapter reads, and that object is compound mutable state belonging
    to the thread that owns the widgets. So the worker never touches it: it
    measures a duration with the run's injected clock and sends *this* through the
    queue the main thread already drains.

    ``run_id`` alone would not make a late sample inert, because a retry re-runs
    the *same* frozen snapshot and carries the same id. ``attempt`` is what tells
    one attempt's leftovers from the attempt now running.
    """

    run_id: str
    attempt: int
    category: str
    duration: float


@dataclass(frozen=True)
class PlannedOutput:
    """One occurrence's frozen place in the run: where it came from, where it goes.

    ``direct`` is provenance, not preference: a file the user pointed at takes the
    rich chapter/pause engine and flat placement, a file found under an imported
    folder takes the chunked batch worker and mirrored placement. It is decided
    once, when the run is planned, and a retry re-uses this value rather than
    asking the imported list again.
    """

    source: Path
    destination: Path
    direct: bool


def build_catalog() -> SupportedTypeCatalog:
    """The two input types this tool accepts, and the only two (drop §4.1).

    There is no EPUB entry, no EPUB extension and no probe behind this: PDF and
    TXT are unconditional, so the offered set is the same on every machine.
    """
    return SupportedTypeCatalog((
        SupportedType("pdf", "PDF document", (".pdf",)),
        SupportedType("txt", "Text file", (".txt",)),
    ))


def _default_timing_preset() -> dict:
    """Defensive fallback matching voice_registry's own Edge defaults.

    Used only if the selected label somehow matches no registered voice,
    which should not happen — the dropdown only ever offers registered
    labels (readonly combobox, values from ``display_labels()``).
    """
    return {
        "sentencepause": str(DEFAULT_SENTENCE_PAUSE_MS),
        "paragraphpause": str(DEFAULT_PARAGRAPH_PAUSE_MS),
        "title_ms": str(DEFAULT_TITLE_PAUSE_MS),
        "chapter_ms": str(DEFAULT_CHAPTER_PAUSE_MS),
        "end_pause": str(DEFAULT_END_OF_BOOK_PAUSE_MS),
        "trim_dbfs": str(int(DEFAULT_TRIM_SILENCE_DB)),
        "trim_edge_chunks": True,
        "rate": "+0%",
        "kokoro_speed": "1.0",
    }


def _identity_buckets(snapshot):
    """Split a snapshot's occurrence ids the way :func:`planning_groups` splits paths.

    Returns ``(direct_ids, grouped_ids)`` — individually added occurrences in queue
    order, then folder-derived occurrences grouped by root and ordered by the root
    order the user imported in, which is exactly the shared function's own rule. The
    caller cross-checks the two against each other, so this cannot quietly drift into
    a second grouping.
    """
    direct: list[str] = []
    buckets: dict[str, list[str]] = {}
    order: list[tuple[int, str]] = []
    for entry in snapshot.files:
        if entry.mirroring_root is None:
            direct.append(entry.occurrence_id)
            continue
        key = entry.source_root.root_id
        if key not in buckets:
            buckets[key] = []
            order.append((entry.source_root.order, key))
        buckets[key].append(entry.occurrence_id)
    order.sort()
    return tuple(direct), tuple(tuple(buckets[key]) for _order, key in order)


def _pair(occurrence_ids, plan, sources, lookup, *, direct: bool) -> dict:
    """Attach one planned destination to each occurrence, or refuse.

    The identity walk and the path walk above are independent, so they are verified
    against each other rather than trusted: if the ids and the paths ever stopped
    lining up, a run would synthesise one occurrence's book into another's file, and
    that has to be a loud error rather than a quiet mix-up.
    """
    if len(occurrence_ids) != len(plan.items):
        raise output_paths.UnsafePathError(
            "the output plan does not cover every imported file",
            f"{len(occurrence_ids)} occurrences, {len(plan.items)} planned outputs",
        )
    mapping: dict[str, PlannedOutput] = {}
    for occurrence_id, item, source in zip(occurrence_ids, plan.items, sources):
        if lookup[occurrence_id] != source:
            raise output_paths.UnsafePathError(
                "an imported file was matched to another file's destination",
                f"{lookup[occurrence_id]} vs {source}",
            )
        mapping[occurrence_id] = PlannedOutput(
            source=item.source, destination=item.destination, direct=direct)
    return mapping


def plan_destinations(snapshot, run_root: Path, *, label: str, planner=None,
                      budget=None, checkpoint=None) -> dict:
    """Where every occurrence of *snapshot* writes inside *run_root*.

    v0.7.0 P02B: every route — Edge direct and folder, Kokoro, Chatterbox, Qwen3 —
    names its file ``<source-stem>-<label>.mp3`` (:mod:`tts.output_names`), where
    *label* is the display label the run froze. The engine does not change the name.

    :func:`~shared.importing.planning_groups` is the only bridge from the imported
    queue to Plan 2, and the three approved planners are the only things that decide
    a destination: directly chosen files land flat (Decision 31A), one folder root
    mirrors its relative parents (Decision 7A), and several roots each get their own
    collision-safe container (Decision 41A).

    All of them share one :class:`~shared.output_paths.DestinationPlanner`, so a flat
    file and a mirrored file can never be planned onto the same path, and ``Book.pdf``
    chosen twice becomes two destinations rather than one overwritten one. Nothing is
    created here: this reserves no directory and opens no file.

    Returns ``occurrence_id -> PlannedOutput``. Keying on identity rather than on the
    path is what Phase 7's retry contract needs: two deliberate duplicates share a path
    and an identity but not an occurrence id, and it is the occurrence id that decides
    which of their two destinations a retried item goes back to.

    v0.8.2 Checkpoint 4: called on the TTS preparation worker, never on Tk. *checkpoint*, when given, is called once
    per source in each naming pass (:func:`~tts.output_names.plan_named`): the worker's cooperative Cancel and its
    progress count. It changes no name.
    """
    root = Path(run_root)
    tracker = output_paths.DestinationPlanner(root) if planner is None else planner
    groups = planning_groups(snapshot)
    direct_ids, grouped_ids = _identity_buckets(snapshot)
    lookup = {entry.occurrence_id: entry.path for entry in snapshot.files}

    named = {"label": label, "planner": tracker, "budget": budget, "checkpoint": checkpoint}

    mapping: dict[str, PlannedOutput] = {}
    if groups.direct:
        plan = output_names.plan_named(plan_flat, root, groups.direct, **named)
        mapping.update(_pair(direct_ids, plan, groups.direct, lookup, direct=True))
    if groups.grouped:
        if groups.needs_multi_root:
            plan = output_names.plan_named(plan_multi_root, root, groups.grouped, **named)
        else:
            source_root, group_sources = groups.grouped[0]
            plan = output_names.plan_named(plan_mirrored, root, group_sources, source_root,
                                           **named)
        flattened_ids = tuple(entry for group in grouped_ids for entry in group)
        flattened_sources = tuple(
            entry for _root, group in groups.grouped for entry in group)
        mapping.update(
            _pair(flattened_ids, plan, flattened_sources, lookup, direct=False))
    return mapping


#: Where an owner's optional ``glossary.user.json`` and ``modes.user.json`` live (ignored by Git, survives updates).
SPEECH_USER_DIR = RESOURCES_DIR / "speech"


def speech_prep_run_lines(snapshot) -> list[str]:
    """What the run's Details say about speech preparation once per attempt: nothing while it is off."""
    if snapshot is None:
        return []
    lines = [f"Speech preparation: {note}" for note in snapshot.notes]
    if snapshot.enabled:
        exceptions = snapshot.exceptions()
        lines.insert(0, f"Speech preparation v1 (ruleset {snapshot.ruleset_version}, "
                        f"version {snapshot.speech_prep_version[:12]}, {len(snapshot.glossary)} glossary entries, "
                        f"{len(exceptions)} of {len(snapshot.cells)} cells not expanded)")
    return lines


def speech_prep_kwargs(params) -> dict:
    """``speech_prep=`` for an engine call only when it is on, so an "off" run makes exactly the calls it made before."""
    snapshot = params.get("speech_prep")
    return {"speech_prep": snapshot} if snapshot is not None and snapshot.enabled else {}


def freeze_tts_options(
    *, speaker: str, backend: str, voice_id: str, label: str, rate: str, resume: bool,
    overwrite: bool, bitrate: str, workers: int, kokoro_speed: float,
    end_pause: int, paragraph_pause: int, pause_kw: dict,
    speech_prep: "speech_pipeline.SpeechPrepSnapshot | None" = None,
) -> dict:
    """Everything about a run that changes what it produces, as plain frozen values.

    Deliberately small and deliberately opaque to the shared foundation: Plan 2 stays
    the only owner of what a destination *means*, so nothing here is a path. These are
    the settings the worker reads instead of reading a widget, and the settings a
    retry re-uses instead of reading today's widget.

    ``backend`` and ``voice_id`` are the run's engine identity, and they are the
    *only* thing that decides which engine synthesises it. They are explicit fields
    rather than something inferred from ``speaker`` or matched out of a display
    label, because a display label is a name shown to a person and names change —
    the maintainer may rename a voice without any run behaving differently.

    ``label`` is the display label chosen when the run was accepted, kept by value
    (v0.7.0 P02B). It is only ever text in the output file names; it selects nothing.

    ``speech_prep`` is the run's speech-preparation snapshot (Plan 01B 4.7): the mode cells and the validated glossary
    themselves, by value, so a glossary edited mid-run or before Retry Failed cannot reach this run.
    """
    return {
        "speech_prep": speech_pipeline.OFF if speech_prep is None else speech_prep,
        "speaker": str(speaker),
        "backend": str(backend),
        "voice_id": str(voice_id),
        "label": str(label),
        "rate": str(rate),
        "resume": bool(resume),
        "overwrite": bool(overwrite),
        "bitrate": str(bitrate),
        "workers": int(workers),
        "kokoro_speed": float(kokoro_speed),
        "end_pause": int(end_pause),
        "paragraph_pause": int(paragraph_pause),
        "pause_kw": dict(pause_kw),
    }


# --------------------------------------------------------------------------- #
# Preparing one accepted Start off the Tk thread (v0.8.2 Checkpoint 4)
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

#: Seconds between two progress messages of one preparation (the first always goes). Each repaint competes with the
#: planning worker for the GIL, so a few per second are enough for a moving percentage.
PREPARATION_PROGRESS_INTERVAL = 0.25

#: The longest the worker waits for Tk to paint "Preparing job…" before it starts work anyway. CPU-bound planning on
#: the worker competes with Tk for the GIL, so the first repaint goes first (the Checkpoint 2 measurement).
PREPARATION_PAINT_WAIT = 0.25


def voice_readiness(entry, *, qwen3, omnivoice, chatterbox, local_assets) -> tuple[bool, str]:
    """``(ok, reason)`` for *entry* from the engine seams alone, changing nothing on screen.

    Edge is never asked: nothing local has to be present for it. Pure: no Tk, no panel, so the preparation worker can
    ask it again just before it hands a plan over (a voice made unavailable while the job was being prepared stops the
    run there, not inside it).
    """
    if entry is None or entry.backend not in ("kokoro", "chatterbox", "qwen3", "omnivoice"):
        return True, ""
    if entry.backend == "qwen3":
        return qwen3(entry.voice_id)
    if entry.backend == "omnivoice":
        return omnivoice(entry.voice_id)
    if entry.backend == "chatterbox":
        ok, reason = chatterbox(entry.voice_id)
        if not ok:
            return False, reason
    return local_assets(entry.backend, entry.voice_id)


@dataclass(frozen=True)
class PreparedRun:
    """What a preparation hands over: the reserved (still empty) run folder and every occurrence's destination."""

    reservation: output_paths.RunReservation
    destinations: dict


class _Preparation:
    """One accepted Start, from the press until its plan is adopted or it ends.

    Everything the worker reads was frozen on Tk at the press: the run snapshot (sources, settings and the voice label
    the names use), the output configuration in force at the press (the reservation's base, even if Preferences change
    while the worker runs) and the voice-readiness question built from the panel's seams. It reads no widget, no Tk
    variable and no panel state.

    **Who owns the reservation.** The worker, from the moment it reserves until :meth:`offer` hands the finished plan
    over; when the offer is refused (Cancel or Close came first), planning fails, or anything else goes wrong, the
    worker releases the still-empty run folder itself before posting its one ending. Once offered, the panel owns it:
    :meth:`adopt` takes it to run it, :meth:`withdraw` takes it back for the panel to release. One lock makes offer,
    adopt and withdraw one decision each, so exactly one side releases a reservation and a plan nobody adopted can
    never start synthesis.
    """

    def __init__(self, *, snapshot, run_config, readiness, number: int) -> None:
        self.snapshot = snapshot
        self.label = str(snapshot.tool_options["label"])
        self.file_count = len(snapshot.item_ids)
        self.run_config = run_config
        self.readiness = readiness
        self.number = number
        self.cancel_requested = threading.Event()
        #: Set by the panel once Tk has painted the press (an idle callback), or when it stops wanting the result.
        self.painted = threading.Event()
        self._lock = threading.Lock()
        self._offered: PreparedRun | None = None
        self._handed_over = False

    def checkpoint(self) -> None:
        """The worker's cooperative stop: raises once Cancel or Close asked for it."""
        if self.cancel_requested.is_set():
            raise ConversionCancelled("preparation cancelled")

    def offer(self, prepared: PreparedRun) -> bool:
        """Worker: hand the finished plan to the panel. False when the panel no longer wants it.

        Once only: a second offer for the same press (a replayed worker body) is refused, so that worker releases its
        own reservation instead of replacing -- and leaking -- the one already handed over.
        """
        with self._lock:
            if self.cancel_requested.is_set() or self._handed_over:
                return False
            self._handed_over = True
            self._offered = prepared
            return True

    def adopt(self) -> PreparedRun | None:
        """Panel: take the offered plan to run it, or ``None`` when there is none or Cancel came first."""
        with self._lock:
            if self.cancel_requested.is_set():
                return None
            prepared, self._offered = self._offered, None
            return prepared

    def withdraw(self) -> PreparedRun | None:
        """Panel: stop wanting this preparation. Returns an offered plan whose reservation the caller must release."""
        with self._lock:
            self.cancel_requested.set()
            self.painted.set()  # nothing is left to wait for
            prepared, self._offered = self._offered, None
            return prepared

    def wait_until_painted(self) -> None:
        """Worker: let Tk paint the press before CPU-bound planning competes with it for the GIL (bounded).

        A body running on the main thread itself (a test's inline thread) cannot wait for the thread it is blocking.
        """
        if threading.current_thread() is not threading.main_thread():
            self.painted.wait(PREPARATION_PAINT_WAIT)


class _PreparationMessage:
    """What the preparation worker tells the panel: ``progress``, ``prepared``, ``cancelled``, ``refused`` or
    ``fault``. Exactly one non-progress message per preparation, always the last it sends."""

    __slots__ = ("preparation", "kind", "title", "text", "detail", "done", "total")

    def __init__(self, preparation: _Preparation, kind: str, *, title: str = "", text: str = "", detail: str = "",
                 done: int = 0, total: int = 0) -> None:
        self.preparation = preparation
        self.kind = kind
        self.title = title
        self.text = text
        self.detail = detail
        self.done = done
        self.total = total


def prepare_run(preparation: _Preparation, post) -> None:
    """Reserve the run folder and plan every destination. **The preparation worker's whole body**; never raises.

    Reads only the frozen *preparation*; speaks only through *post* (the panel's preparation queue). The reservation
    uses the configuration frozen at the press, and the names are :func:`plan_destinations`' own, unchanged, with every
    containment and link check. Its last message is always exactly one ending, and a reservation it made but did not
    hand over is released (only while still empty) before that ending is posted.
    """
    reservation = None
    ending: _PreparationMessage | None = None
    total = 2 * preparation.file_count  # each source is named twice: the folder-finding pass and the real pass
    count = {"done": 0, "last": float("-inf")}

    def tick() -> None:
        preparation.checkpoint()
        count["done"] += 1
        now = time.monotonic()
        if now - count["last"] >= PREPARATION_PROGRESS_INTERVAL:
            count["last"] = now
            post(_PreparationMessage(preparation, "progress", done=min(count["done"], total), total=total))

    try:
        preparation.wait_until_painted()
        preparation.checkpoint()
        try:
            reservation = output_paths.reserve_run_directory(TOOL_KEY, effective=preparation.run_config)
        except output_paths.OutputPathError as exc:
            ending = _PreparationMessage(preparation, "refused", title="Output folder", text=exc.message,
                                         detail=exc.detail)
            return
        destinations = plan_destinations(
            preparation.snapshot.files,
            reservation.run_directory,
            label=preparation.label,
            planner=reservation.planner(),
            checkpoint=tick,
        )
        preparation.checkpoint()
        # Asked again here, after the seconds planning can take: a voice whose files went away meanwhile stops the run
        # now, with nothing synthesised, rather than failing inside it.
        ok, reason = preparation.readiness()
        if not ok:
            ending = _PreparationMessage(preparation, "refused", title="Voice unavailable", text=reason,
                                         detail=f"voice no longer available: {reason}")
            return
        if preparation.offer(PreparedRun(reservation=reservation, destinations=destinations)):
            reservation = None  # the panel owns it now
            ending = _PreparationMessage(preparation, "prepared")
        else:
            ending = _PreparationMessage(preparation, "cancelled")
    except ConversionCancelled:
        ending = _PreparationMessage(preparation, "cancelled")
    except output_paths.OutputPathError as exc:
        # Refused before anything was synthesised; the empty folder is not left behind (released below).
        ending = _PreparationMessage(preparation, "refused", title="Output folder", text=exc.message,
                                     detail=exc.detail)
    except BaseException as exc:  # noqa: BLE001 - deliberately everything: the panel must hear an ending
        ending = _PreparationMessage(
            preparation, "fault", title="Conversion not started",
            text="The conversion could not be prepared, so it was not started and nothing was created.",
            detail=f"{type(exc).__name__}: {exc}")
    finally:
        if reservation is not None:
            try:
                output_paths.release_if_empty(reservation)
            except Exception:  # noqa: BLE001 - release_if_empty never raises; the ending must still go
                pass
        post(ending if ending is not None else _PreparationMessage(
            preparation, "fault", title="Conversion not started",
            text="The conversion could not be prepared, so it was not started and nothing was created.",
            detail="the preparation ended without a result"))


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
        self._reporter = job_control.JobReporter.for_run(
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
        chatterbox_status=None,
        qwen3_status=None,
        qwen3_hardware=None,
        qwen3_setup_offered=None,
        qwen3_setup_dialog=None,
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
        super().__init__(parent, style=job_ui.style_name(appearance_bundle, "window"))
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
        self._destinations: dict[str, PlannedOutput] = {}
        self._run_directory: Path | None = None

        # v0.8.2 Checkpoint 4: one accepted Start is prepared (reserved and planned) on a short-lived worker. The
        # worker speaks only through this queue, which the one pump drains; ``_preparing`` is the current press, and a
        # message from any other preparation is stale. The same seam as the importer's threads (``thread_factory``).
        self._thread_factory = thread_factory if thread_factory is not None else _default_thread
        self._prep_q: queue.Queue = queue.Queue()
        self._preparing: _Preparation | None = None
        self._preparations = 0
        self._releases = 0
        self._paint_after = None
        # v0.8.2 application closeout (C): a failed or cancelled run's empty run folder is given back (kept while
        # Retry Failed can still use it).
        self._run_folders = output_paths.SettledRunFolder(TOOL_KEY, thread_factory=self._thread_factory)

        self._clock = time.monotonic if clock is None else clock
        self._effective_config = (shared_config.get_effective()
                                  if effective_config is None else effective_config)

        # The whole of this panel's knowledge about whether a locally cloned voice
        # can run: one seam that answers, one boolean, one message. Not a second
        # registry and not a second state machine — a registered voice stays
        # registered whatever this says.
        self._chatterbox_status = (chatterbox_status if chatterbox_status is not None
                                   else _default_chatterbox_status)
        # The same shape for the Qwen3 voices (v0.6.7 CP6): one seam that answers, one boolean, one sentence, plus the
        # hardware/speed disclosure shown beside a selected Qwen3 voice.
        self._qwen3_status = (qwen3_status if qwen3_status is not None
                              else _default_qwen3_status)
        self._qwen3_hardware = (qwen3_hardware if qwen3_hardware is not None
                                else _default_qwen3_hardware)
        # The in-app install/repair route (the only way the Qwen3 voices are ever acquired): whether to offer it, and
        # how to open it. Both are seams so the suite never opens a real dialog or touches the real installer.
        self._qwen3_setup_offered = (qwen3_setup_offered if qwen3_setup_offered is not None
                                     else _default_qwen3_setup_offered)
        self._qwen3_setup_dialog = (qwen3_setup_dialog if qwen3_setup_dialog is not None
                                    else _default_qwen3_setup_dialog)
        # The same seam shape for the six OmniVoice voices (v0.8.0).
        self._omnivoice_status = (omnivoice_status if omnivoice_status is not None
                                  else _default_omnivoice_status)
        # v0.7.0 Install & Continue: whether a Kokoro/Chatterbox voice's model files are installed (they are never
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
        self.var_outdir = tk.StringVar(value=output_paths.destination_hint(TOOL_KEY))
        # Preferences & Data can change the base while this panel is alive; the
        # shared registry re-points this display the moment that happens.
        output_paths.register_destination_hint(TOOL_KEY, self.var_outdir)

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
        self._pump = job_ui.MainThreadPump(self)
        self.import_catalog = build_catalog()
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
        self.importer = job_ui.ImportAdapter(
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
            values=offered_labels(),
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

        # The Qwen3 actions' row. Its own frame, so that the row's width -- both buttons side by side -- is part of
        # what the layout measures, and so that it takes no height at all while neither button shows.
        self.qwen3_actions = ttk.Frame(voice, style=st("surface"))
        self.qwen3_actions.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.qwen3_actions.grid_remove()
        # The one in-app way to install or repair the Qwen3 voices (the same action for a first-time user and an
        # existing one). Shown only while a Qwen3 voice is selected and the platform offers it.
        self.qwen3_setup_btn = ttk.Button(
            self.qwen3_actions, text="Install / repair Qwen3 voices...", command=self.open_qwen3_setup,
            style=self._action_style("repair"))
        self.qwen3_setup_btn.grid(row=0, column=0, sticky="w")
        self.qwen3_setup_btn.grid_remove()
        # The compact presentation of the hardware and speed disclosure (ACT72-058): shown instead of the notice line
        # only where the full text cannot fit (_layout_for), never at the same time as it. After Install in Tab order.
        self.qwen3_details_btn = ttk.Button(
            self.qwen3_actions, text=QWEN3_DETAILS_LABEL, command=self.show_qwen3_details,
            style=self._action_style("details"))
        self.qwen3_details_btn.grid(row=0, column=1, sticky="w", padx=(6, 0))
        self.qwen3_details_btn.grid_remove()
        # Whether a Qwen3 disclosure is being shown, and whether it is shown compactly.
        self._qwen3_disclosure = False
        self._disclosure_compact = False

        self.voice_separator = ttk.Separator(voice, orient=tk.HORIZONTAL,
                                             style=st("separator"))
        self.voice_separator.grid(row=5, column=0, columnspan=2, sticky="ew", pady=(8, 6))

        # Audio (§10): MP3 bitrate and requested file workers side by side,
        # then the one rate control the selected backend actually supports
        # (Edge %, Kokoro speed, or neither for Chatterbox Turbo — never a fake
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
        # backend in _on_voice_selected(); Chatterbox Turbo shows neither, since
        # the pinned engine exposes no rate/speed parameter at all.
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
        return job_ui.style_name(self.appearance_bundle, key)

    def _action_style(self, action: str) -> str:
        """The outlined role style for a stable button action (v0.8.1)."""
        return job_ui.action_style(self.appearance_bundle, action)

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
        ``shared.appearance`` reconfigured those in place before calling this,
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
        accepted = job_ui.import_choice_accepted(outcome)
        if accepted is None:
            return
        folder, self._pending_input_dir = self._pending_input_dir, None
        if accepted and folder:
            settings.set(KEY_INPUT_DIR, folder)

    def _confirm_broad_root(self, roots) -> bool:
        """Asked before a scan thread exists, so declining starts no worker."""
        listed = "\n".join(str(entry) for entry in roots)
        return job_ui.ask_confirm(
            self,
            "Scan a very broad folder?",
            "This covers a whole drive or your home folder:\n\n"
            f"{listed}\n\nScanning it can take a long time. Continue?",
        )

    def _confirm_large_result(self, outcome) -> bool:
        """Answered after the scan and before anything is committed."""
        return job_ui.ask_confirm(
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
            return
        if not engine_policy.is_offered(entry.backend):
            # macOS P4C (plan §12.F): the list never shows a voice of an engine this platform does not offer, so this
            # is a restored, imported or otherwise stale selection. It becomes the default voice and the log says so;
            # its engine is asked nothing. Start (run_job) and the worker (_RunContext) refuse such a voice as well.
            entry = get_voice(default_voice_label())
            self.selected_voice_label.set(entry.display_label)
            log = getattr(self, "log", None)
            if log is not None:
                log.append(f"The voice \"{label}\" is not available on {engine_policy.platform_name()}; the default "
                           f"voice, {entry.display_label}, is selected instead.")
        # macOS (v0.8.x P2): a warm local-engine worker of another engine is released, off this thread; never one that
        # is serving a run. Nothing happens on Windows, where no worker exists.
        local_engine_host.engine_selected(entry.backend)

        self.voice_var.set(entry.voice_id)
        if entry.backend == "qwen3" and self._qwen3_setup_offered():
            self.qwen3_setup_btn.grid()
        else:
            self.qwen3_setup_btn.grid_remove()
        self._qwen3_disclosure = False

        # Only the two retained, user-editable controls (Band 3) take a default
        # from the preset now; the pause/trim fields Phase 7 removed are read
        # directly from entry.timing_preset in options() instead, at run time.
        preset = entry.timing_preset
        self.rate_var.set(preset["rate"])
        self.kokoro_speed_var.set(preset["kokoro_speed"])

        if entry.backend == "chatterbox":
            # No speed/rate control at all: the pinned engine exposes no such
            # parameter, so showing Kokoro's (or Edge's) would be a lie about
            # what it does. No temperature, exaggeration or cfg_weight control
            # either — the maintainer approved these voices at the engine's own
            # defaults, and this phase integrates them rather than building a
            # tuning console.
            self.backend_label_var.set(
                f"Engine: {CHATTERBOX_ENGINE_LABEL}  |  Voice: {entry.voice_id}  "
                f"|  Group: {entry.group_label}"
            )
            self.kokoro_speed_frm.grid_remove()
            self.edge_rate_frm.grid_remove()
            self.kokoro_notice_lbl.grid_remove()
            self._refresh_voice_status(entry)
        elif entry.backend == "qwen3":
            # No speed/rate control: the Qwen3 API exposes none, so showing Kokoro's (or Edge's) would misstate what
            # it does. The notice line carries the hardware and speed disclosure the owner required (Q3/Q7).
            self.backend_label_var.set(
                f"Engine: {QWEN3_ENGINE_LABEL}  |  Voice: {entry.voice_id}  "
                f"|  Group: {entry.group_label}"
            )
            self.kokoro_speed_frm.grid_remove()
            self.edge_rate_frm.grid_remove()
            note = self._qwen3_hardware()
            self.kokoro_notice_var.set(note)
            # Shown in full, or compactly where it cannot fit (_show_disclosure). Without a note -- e.g. a platform
            # where the voices are not yet available -- the status line says so, and nothing else does.
            self._qwen3_disclosure = bool(note)
            if not note:
                self.kokoro_notice_lbl.grid_remove()
            self._refresh_voice_status(entry)
        elif entry.backend == "omnivoice":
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
        # In the presentation the current size last called for; _content_changed decides it again just below.
        self._show_disclosure(self._disclosure_compact)
        # A notice or setup message may have appeared or gone: the sections'
        # heights changed, so the layout's floors (and possibly its
        # arrangement) are re-derived from the widgets as they now are.
        self._content_changed()

    def _show_disclosure(self, compact: bool) -> None:
        """Present a Qwen3 voice's hardware and speed disclosure in full, or compactly (ACT72-058).

        Compact is the owner-approved presentation for a window too small for the full text: the notice line steps
        aside and the "Hardware and speed..." button beside Install / repair shows the complete disclosure. The text
        itself is never cut -- ``kokoro_notice_var`` keeps all of it. Main thread only; grid positions only.
        """
        self._disclosure_compact = bool(compact)
        if self._qwen3_disclosure and self._disclosure_compact:
            self.kokoro_notice_lbl.grid_remove()
            self.qwen3_details_btn.grid()
        else:
            self.qwen3_details_btn.grid_remove()
            if self._qwen3_disclosure:
                self.kokoro_notice_lbl.grid()
        # The actions' row takes no height while neither of its buttons shows.
        if self.qwen3_setup_btn.winfo_manager() or self.qwen3_details_btn.winfo_manager():
            self.qwen3_actions.grid()
        else:
            self.qwen3_actions.grid_remove()

    def show_qwen3_details(self) -> None:
        """The complete hardware and speed disclosure, from the compact presentation's button. Main thread only."""
        messagebox.showinfo(QWEN3_DETAILS_TITLE, self.kokoro_notice_var.get(), parent=self)

    def open_qwen3_setup(self) -> None:
        """Open the install/repair dialog. Main thread only.

        Refused while a conversion is running: the dialog may replace the very files a running Qwen3 worker is reading.
        When the dialog closes, the selected voice's availability is asked again, so installing makes the voice usable
        without reselecting it.
        """
        if self._busy.is_set():
            messagebox.showinfo(
                "Conversion in progress",
                "Install or repair the Qwen3 voices when the current conversion has finished, or cancel it first.")
            return
        self._qwen3_setup_dialog(self)
        self._on_qwen3_setup_changed()

    def _on_qwen3_setup_changed(self) -> None:
        entry = get_voice(self.selected_voice_label.get())
        self._refresh_voice_status(entry)
        self._content_changed()

    def _voice_status(self, entry) -> tuple[bool, str]:
        """``(ok, reason)`` for *entry* from the engine seams alone, changing nothing on screen."""
        return self._readiness_question(entry)()

    def _readiness_question(self, entry):
        """:func:`voice_readiness` for *entry*, bound to this panel's seams and nothing else of it (v0.8.2 CP4).

        The callable holds the seam functions, not the panel, so the preparation worker can ask it again without
        reaching any widget, Tk variable or panel state.
        """
        seams = {"qwen3": self._qwen3_status, "omnivoice": self._omnivoice_status,
                 "chatterbox": self._chatterbox_status, "local_assets": self._local_assets}
        return lambda: voice_readiness(entry, **seams)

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
        A Qwen3 voice asks the Qwen3 seam, never the Chatterbox one, and the reverse.
        """
        ok, reason = self._voice_status(entry)
        if entry is None or entry.backend not in ("kokoro", "chatterbox", "qwen3", "omnivoice"):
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
        ``QueueWriter``, and the worker's own milestone strings (``_RunContext.
        log``) arrive through the same ``"log"`` queue kind; both belong in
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
            target = output_paths.reveal_target(self._run_directory, TOOL_KEY)
        except output_paths.OutputPathError as exc:
            messagebox.showerror("Output folder", exc.message)
            return
        sp.reveal_in_file_manager(target)

    def _drain_worker_queue(self) -> None:
        """Drain the conversion worker's queue. Registered once, on the pump.

        The single :class:`~shared.job_ui.MainThreadPump` calls this on every tick,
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
                elif kind == TIMING_MESSAGE:
                    self._record_timing(payload)
                elif kind == PARALLELISM_MESSAGE:
                    # The run's effective workers: files finish side by side, so the ETA divides by them.
                    if self._estimator is not None:
                        self._estimator.set_parallelism(int(payload))
                elif kind == RESULT_MESSAGE:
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
        # here (v0.7.2, ACT72-014): left editable they looked live and changed nothing. The Hardware and speed button
        # only shows text, and Open Output Folder and Clear Log are not options, so none of them locks.
        for widget in (self.go_btn, self.spin_workers, self.chk_overwrite, self.qwen3_setup_btn,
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
        estimator = job_control.EtaEstimator(run_id, clock=self._clock)
        bundle = self.appearance_bundle
        # --- BUILD -------------------------------------------------------------- #
        try:
            jobs = job_ui.JobAdapter(
                self.job_area,
                run_id=run_id,
                pump=self._pump,
                # The shared compact bundle, exactly as Cover Image's controls use it.
                theme=bundle,
                pull=job_ui.queue_pull(event_q),
                estimator=estimator,
                # The one session log this application already opens. Technical detail
                # and failures reach it through the stream; milestones deliberately do
                # not, because they are already on screen.
                bridge=job_control.LoggerBridge(),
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
            progress.frame.configure(style=job_ui.style_name(bundle, "card"))
            progress.bar.configure(style=job_ui.style_name(bundle, "progressbar"))
            progress.label.configure(style=job_ui.style_name(bundle, "secondary_label"))
            jobs.status.label_status.configure(
                style=job_ui.style_name(bundle, "secondary_label"))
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
        per_row = 3 if narrow else len(job_ui.ImportedFileList.ACTIONS)
        for index, (key, _label) in enumerate(job_ui.ImportedFileList.ACTIONS):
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
        # Every arrangement is measured with a Qwen3 disclosure in full; the
        # compact presentation is measured once more below (ACT72-058), and
        # whatever was on screen is put back at the end.
        presented_compact = self._disclosure_compact
        self._show_disclosure(False)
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
                # ACT72-058: Voice & Audio again with a Qwen3 disclosure shown
                # compactly, which only "split" may use (_layout_for).
                if self._qwen3_disclosure:
                    self._show_disclosure(True)
                    self.update_idletasks()
                    needs["voice_compact"] = (
                        max(widths["voice"], self.voice_section.winfo_reqwidth()),
                        self.voice_section.winfo_reqheight())
                    self._show_disclosure(False)
        row_px = listbox.winfo_reqheight() / IMPORTER_LIST_HEIGHT
        needs["list_row_px"] = row_px
        needs["list_give"] = int(row_px * (IMPORTER_LIST_HEIGHT - IMPORTER_FLOOR_ROWS))
        needs["list_give_split"] = int(
            row_px * (IMPORTER_LIST_HEIGHT - IMPORTER_SPLIT_FLOOR_ROWS))
        line = tkfont.Font(font=self.log.summary_text.cget("font")).metrics("linespace")
        needs["log_give"] = int(line) * (LOG_HEIGHT - LOG_FLOOR_LINES)
        self._needs = needs
        self._show_disclosure(presented_compact)
        if self._layout_mode is not None:
            self._arrange_sections(self._layout_mode[1])
            self._size_list()

    def _workflow_needs(self, inner: str, compact: bool = False) -> tuple[int, int]:
        """The workflow column's natural width and its floor height.

        ``compact`` asks for the split arrangement's left column with a Qwen3
        disclosure shown compactly (ACT72-058); without one it changes nothing.
        """
        n = self._needs
        sources, voice, run = n[inner]["sources"], n[inner]["voice"], n[inner]["run"]
        floor = sources[1] - n["list_give"]
        if inner == "narrow":
            # The split arrangement's left column: 1 over 2 only, the list at
            # its split floor.
            if compact and "voice_compact" in n:
                voice = n["voice_compact"]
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
        """
        return self._layout_for(width, height)[0]

    def _layout_for(self, width: int, height: int) -> tuple[tuple[str, str], bool]:
        """The arrangement for a panel of this size, and whether a Qwen3
        disclosure is shown compactly in it. A pure function of the size.

        v0.7.2 Phase 6 (ACT72-058, owner-approved): compact only when "split"
        fits with the compact presentation and not with the full one -- the
        920x600 minimum. Wherever the full disclosure fits, it is shown in full;
        "wide" and "stacked" always show it in full.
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
            return ("wide", "stack"), False
        right_w, right_floor = self._split_right_needs()
        for compact in ((False, True) if "voice_compact" in self._needs else (False,)):
            left_w, left_floor = self._workflow_needs("narrow", compact)
            if (room_w - COLUMN_GAP >= left_w + right_w
                    and max(left_floor, right_floor) <= room_h):
                return ("split", "narrow"), compact
        side_w, _ = self._workflow_needs("side")
        return ("stacked", "side" if room_w >= side_w else "stack"), False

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
        flow_w, _ = self._workflow_needs(inner, self._disclosure_compact)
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
        mode, compact = self._layout_for(width, height)
        if force or mode != self._layout_mode or compact != self._disclosure_compact:
            # Before the layout is applied, so its floors are measured from the
            # presentation actually on screen.
            self._show_disclosure(compact)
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

        Everything comes from the settled :class:`~shared.job_control.RunResult`: the
        snapshot the run was accepted with, the failures it actually recorded, and
        the destinations that run planned. Nothing is read from the imported list,
        the widgets or the configuration as they stand now — which is what keeps a
        retried file landing where it would originally have landed, and what stops it
        overwriting an output that already succeeded.
        """
        result = self._result
        if result is None or self._busy.is_set() or self._preparing is not None or not result.has_retryable:
            return None
        backend = result.snapshot.tool_options["backend"]
        if not engine_policy.is_offered(backend):
            # macOS P4C: a frozen run is never retried with an engine this platform does not offer, nor switched.
            messagebox.showwarning("Voice unavailable", engine_policy.not_offered_message(backend))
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
                                   "The selected voice is not in the voice list. Choose a voice, then start again.")
            return
        if not engine_policy.is_offered(current_voice_entry.backend):
            # macOS P4C: a voice of an engine this platform does not offer is refused here, before anything is frozen,
            # reserved, installed or synthesised, and is never swapped for another voice.
            messagebox.showwarning("Voice unavailable",
                                   engine_policy.not_offered_message(current_voice_entry.backend))
            return
        speaker = self.voice_var.get().strip() or DEFAULT_SPEAKER
        backend = "edge" if current_voice_entry is None else current_voice_entry.backend
        voice_id = (speaker if current_voice_entry is None
                    else current_voice_entry.voice_id)
        if backend == "edge":
            # The same value _freeze_run will freeze, judged before anything is frozen or reserved (ACT72-044).
            problem = edge_rate_problem(self.rate_var.get().strip() or "+0%", snapshot)
            if problem:
                messagebox.showwarning("Edge speech rate", problem)
                return
        elif backend == "kokoro":
            # The same value _freeze_run will freeze, judged before anything is frozen or reserved (ACT72-047).
            problem = kokoro_speed_problem(self.kokoro_speed_var.get())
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
        if backend == "edge" and needs_sentence_data(snapshot) and not self._sentence_data_ready_or_installed():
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
        if not messagebox.askyesno(SENTENCE_DATA_TITLE, sentence_data_question(detail)):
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
        # v0.6.5 Phase 7 removed the user-editable pause/trim controls this used
        # to read from widgets; the maintainer-approved per-voice policy behind
        # them is unchanged and is applied here directly from the registry
        # instead (P9/P11 — removing a control is not license to change the
        # policy it used to show). These values are fixed, known-good literals
        # from voice_registry.py, never user input, so there is nothing left to
        # validate here the way the removed widgets once needed.
        preset = (current_voice_entry.timing_preset if current_voice_entry is not None
                 else _default_timing_preset())
        pause_kw: dict = {}
        if backend == "edge":
            pause_kw = {
                "sentencepause": int(preset["sentencepause"]),
                "paragraphpause": int(preset["paragraphpause"]),
                "title_trailing_pause": int(preset["title_ms"]),
                "chapter_trailing_pause": int(preset["chapter_ms"]),
                "end_of_book_pause": int(preset["end_pause"]),
                "trim_tts_padding": bool(preset["trim_edge_chunks"]),
                "trim_silence_db": float(preset["trim_dbfs"]),
            }

        # Read every remaining Tk variable here on the main thread. The worker runs
        # off-thread, and touching Tk vars/widgets from another thread raises "main
        # thread is not in main loop"; the worker must use these plain copies and
        # talk to the GUI only through the thread-safe queues the pump drains.
        try:
            workers = int(self.workers_var.get() or "2")
        except ValueError:
            workers = 2
        try:
            kokoro_speed = float(self.kokoro_speed_var.get())
        except ValueError:
            kokoro_speed = 1.0
        if not math.isfinite(kokoro_speed):
            # Only a Kokoro run uses the speed, and run_job refused a bad one before this (ACT72-047). For any other voice
            # the value is unused: a leftover "nan" or "inf" used to stop an Edge run with an OptionFreezeError.
            kokoro_speed = 1.0
        end_pause = int(preset["end_pause"])
        paragraph_pause = int(preset["paragraphpause"])
        # Speech preparation (Plan 01B 4.7): the glossary and mode files are read and validated once, here, and the run
        # keeps the result by value. "off" (the default) reads nothing and changes nothing.
        speech_prep = speech_pipeline.build_snapshot(
            getattr(getattr(self._effective_config, "tts", None), "speech_prep", speech_pipeline.SETTING_OFF),
            user_dir=SPEECH_USER_DIR)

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
            tool_options=freeze_tts_options(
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
        destination are decided on the preparation worker (:func:`prepare_run`), through Plan 2's planners and one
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
        preparation = _Preparation(snapshot=snapshot, run_config=run_config,
                                   readiness=self._readiness_question(entry), number=self._preparations)
        self._preparing = preparation
        try:
            self._show_preparing(preparation)
            thread = self._thread_factory(lambda: prepare_run(preparation, self._prep_q.put),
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

    def _show_preparing(self, preparation: _Preparation) -> None:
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
        self._show_preparation_progress(f"Preparing {preparation.file_count} file(s): planning output names")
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

    def _on_preparation(self, message: _PreparationMessage) -> None:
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
        if kind == "progress":
            if message.total and not preparation.cancel_requested.is_set():
                percent = min(100, int(100 * message.done / message.total))
                # Only the stage line changes: one Tcl call. The bar is already moving, and every Tcl call made while
                # the worker plans has to win the GIL back from it (a full status repaint measured about 30 ms).
                try:
                    self.jobs.status.var_stage.set(
                        f"Preparing {preparation.file_count} file(s): planning output names ({percent}%)")
                except tk.TclError:
                    pass
            return
        self._preparing = None
        if kind == "prepared":
            prepared = preparation.adopt()
            if prepared is not None:
                self._adopt(preparation, prepared)
                return
            kind = "cancelled"
        if kind == "cancelled" or preparation.cancel_requested.is_set():
            self._end_preparation(STATUS_PREPARATION_CANCELLED,
                                  "Cancelled before anything was started; nothing was created.",
                                  f"preparation cancelled{f' ({message.text})' if message.text else ''}")
            return
        self._end_preparation(STATUS_PREPARATION_FAILED, f"Conversion not started: {message.text}",
                              message.detail or message.text)
        # The same dialog titles the press used when it reserved and planned on Tk.
        if message.title == "Voice unavailable":
            # The projection catches up with what the worker found (main thread; the seams answer again).
            self._refresh_voice_status(get_voice(self.selected_voice_label.get()))
            self._content_changed()
            messagebox.showwarning("Voice unavailable", message.text)
        elif message.title == "Output folder":
            messagebox.showerror("Output folder", message.text)
        else:
            messagebox.showerror("Conversion not started", message.text)

    def _end_preparation(self, status: str, line: str, detail: str) -> None:
        """Put the job area back exactly as the previous run left it, then say why nothing started."""
        self.jobs.render()
        self.jobs.status.set_status(status)
        self.log.append(line, detail)

    def _adopt(self, preparation: _Preparation, prepared: PreparedRun) -> None:
        """The prepared plan becomes the run. Main thread only; never raises.

        If the new attempt's job area cannot be built, nothing changed hands: the preparation ends as a failed one
        does -- the previous run, its result and Retry Failed untouched, the panel unlocked, the error shown -- and the
        reservation nobody will use is released off the Tk thread.
        """
        run_directory = prepared.reservation.run_directory
        try:
            self._launch(preparation.snapshot, preparation.snapshot.item_ids,
                         destinations=prepared.destinations, run_directory=run_directory)
        except Exception as exc:  # noqa: BLE001 - _AttemptNotStarted, or anything before the run took over
            if self._busy.is_set():
                raise  # the attempt owns the run: _launch settles its own failures from there on
            self._release_unadopted(prepared)
            text = "The conversion could not be started, so nothing was created."
            detail = exc.detail if isinstance(exc, _AttemptNotStarted) else f"{type(exc).__name__}: {exc}"
            self._end_preparation(STATUS_PREPARATION_FAILED, text, detail)
            messagebox.showerror("Conversion not started", text)

    def _release_unadopted(self, prepared: PreparedRun) -> None:
        """Release the still-empty run folder of a plan nobody will run, **off the Tk thread**. Main thread.

        A plan offered and then withdrawn (Cancel, Close, a stale ending) or one whose run could not be set up hands
        its reservation here exactly once -- :meth:`_Preparation.withdraw` and :meth:`_Preparation.adopt` decide that
        under the preparation's lock -- and a short-lived worker removes the folder only while it is still empty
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
            self._thread_factory(release, f"tts-release-{self._releases}").start()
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

        wanted = tuple(item_ids)
        options = snapshot.tool_options
        items = []
        for occurrence_id in wanted:
            planned = planned_outputs[occurrence_id]
            items.append({
                "item_id": occurrence_id,
                "source": planned.source,
                "destination": planned.destination,
                "direct": planned.direct,
            })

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
        note = mp3_bitrate_note(options["bitrate"])
        if note:
            self.log.append(note)
        for line in speech_prep_run_lines(options.get("speech_prep")):
            self.log.append_detail(line)
        # Built after the adapter, so it binds *this* attempt's queue, and before
        # the controller is started, so the very first state change is published.
        self._publisher = RunPublisher(
            snapshot, clock=self._clock, sink=self._event_q)

        params = {
            "items": items,
            "run_directory": self._run_directory,
            # Every processing setting comes from the frozen snapshot, never from a
            # widget — which is what makes a retry use the run's own settings.
            "speaker": options["speaker"],
            # The run's engine identity, frozen. A retry re-reads this and never
            # the combobox, so changing the voice after a failure cannot change
            # which engine or which voice the retry uses.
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
            "controller": self._controller,
            # The authority, never the reporter behind it: there must be exactly
            # one way for this run to reach the queue, with nothing to bypass.
            "publisher": self._publisher,
            # Timing travels back as data, never as a shared estimator: the worker
            # is handed the clock and the labels it needs to stamp a measurement,
            # and nothing it can mutate.
            "clock": self._clock,
            "run_id": snapshot.snapshot_id,
            "attempt": self._attempt,
            # A retry is being retried precisely because it failed, so the resume
            # skip — which exists to avoid redoing finished work — must not apply.
            "first_attempt": self._attempt == 1,
        }

        self._busy.set()
        try:
            self.go_btn.configure(state=tk.DISABLED)
            self.set_locked(True)
            self._controller.start()
            if self._run_directory is not None:
                self._publisher.output_location(self._run_directory)
            self._publisher.progress(0, len(items), stage=STAGE_CONVERT)
            self._worker = threading.Thread(
                target=self.conversion_worker, args=(params,), daemon=True)
            self._worker.start()
        except Exception as exc:  # noqa: BLE001 - v0.8.2 CP4: the run is settled, never left busy
            # Nothing was converted and no file was opened: the attempt settles as a failure through its own
            # controller and terminal event, and the "done" message returns the panel to idle on the next drain.
            self._worker = None
            run = _RunContext(params, self._log_q)
            run.finish(lambda: run.settle_unstarted(exc))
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
        """Convert every frozen item, cooperatively, on a worker thread.

        Touches no widget, no Tk variable, no estimator and no object the main
        thread also mutates — **including the imported-file manager**: everything it
        needs arrived in *params* as frozen values, and everything it says goes out
        through the panel's queue and the run's reporter. The conversion helpers it
        calls are module-level functions taking that queue, deliberately: a worker
        that can only reach ``_log_q`` is a worker that cannot read a Tk variable by
        accident.

        Every item -- direct and folder-derived alike -- goes through one pool of
        file-level workers (P14): a directly added file still takes the rich
        chapter/pause engine and a folder-derived file still takes the chunked
        batch worker, exactly as before, but both provenances now share one
        resolved effective-worker count instead of running direct items strictly
        one at a time ahead of a separately pooled folder half. Both engines are
        called unchanged, each with the destination the main thread planned for
        it and each with the controller's own cancel predicate.
        """
        log_q = self._log_q
        run = _RunContext(params, log_q)
        with contextlib.redirect_stdout(run.writer), \
                contextlib.redirect_stderr(run.writer):
            run.execute()


# --------------------------------------------------------------------------- #
# The run body — worker-thread only, and deliberately outside the panel
# --------------------------------------------------------------------------- #


class _RunContext:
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
            advice = job_control.concise_reason(detail)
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
                # macOS P4C: the frozen engine is asked once more, on the worker and before any engine module is
                # imported, so no route -- a retry, a restored run, a direct call -- runs an engine this platform does
                # not offer. The refusal settles as a job failure; nothing is converted or published.
                engine_policy.require_offered(self.params["backend"])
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
            self.finish(lambda: self.settle_fatal(exc))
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
        from tts import batch_convert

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
            # Every engine publishes through ``tts.publication``, so a failed attempt never leaves anything at its
            # destination, and must never touch what is there: a path matching a plan proves nothing about who wrote it.
            try:
                # The one place the engines differ -- three calls deep in one
                # shared dispatch, not three pipelines. A direct Edge file
                # takes the rich chapter/pause engine; a folder-derived Edge
                # file takes the chunked batch worker. Kokoro/Chatterbox take
                # the same engine call regardless of provenance (P10).
                if backend == "kokoro":
                    convert_with_kokoro(item, params, self.log_q, self.log,
                                        self.cancel_check)
                elif backend == "chatterbox":
                    convert_with_chatterbox(item, params, self.log_q, self.log,
                                            self.cancel_check)
                elif backend == "qwen3":
                    convert_with_qwen3(item, params, self.log_q, self.log,
                                       self.cancel_check)
                elif backend == "omnivoice":
                    convert_with_omnivoice(item, params, self.log_q, self.log,
                                           self.cancel_check)
                elif item["direct"]:
                    convert_with_edge_engine(item, params, self.log_q,
                                             self.cancel_check)
                else:
                    status, _path, message = batch_convert.convert_single_pdf(
                        item["source"], params["run_directory"], params["speaker"],
                        params["rate"], self.log, None, self.cancel_check,
                        item["destination"], bitrate=params["bitrate"], overwrite=params["overwrite"],
                        **speech_prep_kwargs(params),
                    )
                    if status != "success":
                        # A file the folder route stopped for a Cancel had started: "stopped", not "skipped", below.
                        return status, item, ("stopped" if status == "cancelled" else message), None
            except ConversionCancelled:
                return "cancelled", item, "stopped", None
            except Exception as exc:  # noqa: BLE001 - one item, not the run
                return "failed", item, f"{type(exc).__name__}: {exc}", None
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


# --------------------------------------------------------------------------- #
# Conversion helpers — worker-thread only, and deliberately outside the panel
# --------------------------------------------------------------------------- #
#
# None of these takes the panel. They take the frozen parameters, the queue the
# pump drains and the cancel predicate, which is the whole of what a worker is
# allowed to hold. Each one calls an existing engine entry point, unchanged.
#
# **None of them checkpoints.** Pause is a boundary between source files; asking
# for one inside a chapter, a synthesis chunk, a network call or a PDF extraction
# would mean suspending an indivisible operation, which this design does not do.


def convert_with_edge_engine(item, params, log_q, cancel_check) -> None:
    """One directly added file through ``run_conversion_job``, unchanged.

    The engine names its own artifact — ``<stem> (<speaker>).mp3`` — and places it
    in whatever directory it is handed. It is therefore handed a private scratch
    directory, so that engine-private name is never published: the finished file
    is published onto the ``<stem>-<label>.mp3`` destination the shared planner
    reserved for this occurrence (v0.7.0 P02B), through :mod:`tts.publication`, so
    the name appears only complete and the run's frozen ``overwrite`` is enforced
    (v0.7.1). The planned name is what keeps two directly
    added files with the same stem from writing the same name: the one queue can
    now hold both, where the retired single-file mode could only ever hold one.

    ``progress_callback`` is deliberately not supplied. The run has one progress
    model now — the shared job status view, counting completed *source files* — and
    a second stream counting paragraphs into the same bar would contradict it. Which
    file is being converted is reported instead, as a current-item event.
    """
    from tts.epub2tts_edge import runner

    pause_kw = dict(params["pause_kw"])
    skip = {"trim_tts_padding", "trim_silence_db"}
    destination = item["destination"]
    publication.refuse_existing(destination, params["overwrite"])  # before hours of synthesis it could never publish
    # A private folder of the TTS work area (v0.7.2): listed with its owner, so a killed program's is removed by a later run.
    # Its removal never fails the item: once the file is published, a scanner holding the scratch copy only delays it.
    with work_area.conversion_folder("direct") as stage:
        produced = runner.run_conversion_job(
            str(item["source"]),
            output_dir=str(stage),
            speaker=params["speaker"],
            audio_format="mp3",
            mp3_bitrate=params["bitrate"],
            cover=None,
            overwrite=params["overwrite"],
            trim_tts_padding=pause_kw.get("trim_tts_padding", True),
            trim_silence_db=pause_kw.get(
                "trim_silence_db", float(DEFAULT_TRIM_SILENCE_DB)),
            cancel_check=cancel_check,
            progress_callback=None,
            **{k: v for k, v in pause_kw.items() if k not in skip},
            **speech_prep_kwargs(params),
        )
        publication.publish_file(produced, destination, overwrite=params["overwrite"], cancel_check=cancel_check)


def _convert_with_local_engine(item, params, log, synthesize, cancel_check=None) -> None:
    """What the local engines share: their one PDF-to-text seam, and publication.

    Each engine writes one MP3 to the path it is given, and would truncate or replace whatever is there. It is given a
    private scratch path instead, and the finished file reaches the planned destination through :mod:`tts.publication`,
    under the run's frozen ``overwrite``: never over an existing file unless the person ticked the box for this run, and
    nothing at all at the destination from a failed or cancelled attempt. Checked first as well, so a doomed conversion
    never loads a model.

    ``synthesize(text_path, output_path)`` calls the engine. A PDF is extracted to a temporary ``.txt`` first, exactly as
    before; a TXT is handed over as it stands.
    """
    source = item["source"]
    destination = item["destination"]
    overwrite = params.get("overwrite", False)
    publication.refuse_existing(destination, overwrite)
    # The engine's own encode WAV goes here too (work_area.current_folder), so nothing of this file lies loose in the temp folder.
    with work_area.conversion_folder("local") as scratch:
        output = str(Path(scratch) / "output.mp3")
        if source.suffix.lower() == ".txt":
            synthesize(str(source), output)
        else:
            from tts.pdf_extractor import pdf_to_txt

            text_path = str(Path(scratch) / f"{source.stem}.txt")
            pdf_to_txt(str(source), text_path)
            synthesize(text_path, output)
        publication.publish_file(output, destination, overwrite=overwrite, cancel_check=cancel_check)
    log(f"Saved: {destination}")


def convert_with_kokoro(item, params, log_q, log, cancel_check) -> None:
    """One file through ``kokoro_file_to_mp3``, unchanged.

    A PDF is extracted to a temporary ``.txt`` first, exactly as before; a TXT is
    handed over as it stands. The import stays inside the function so loading the
    local model stack is still deferred to the first Kokoro conversion.
    """
    from tts.kokoro_synth import kokoro_file_to_mp3

    # No fine-grained callback, for the same reason as the Edge path: one run has
    # one progress model, and it counts completed source files.
    progress = None

    def synthesize(text_path: str, output: str) -> None:
        kokoro_file_to_mp3(
            text_path,
            output,
            voice_id=params["voice_id"],
            speed=params["kokoro_speed"],
            end_silence_ms=params["end_pause"],
            chunk_pause_ms=params["paragraph_pause"],
            log=log,
            cancel_check=cancel_check,
            progress_callback=progress,
            # The run's own "MP3 bitrate" choice. Until the Phase 12 audio audit
            # only the Edge direct path read it, so the local engines silently
            # produced whatever ffmpeg defaulted to.
            bitrate=params["bitrate"],
            **speech_prep_kwargs(params),
        )

    # The engine's one encode goes through pydub, so under this control a Cancel kills it within one look (v0.7.2).
    with ffmpeg_watch.controlled(cancel_check):
        _convert_with_local_engine(item, params, log, synthesize, cancel_check)


def convert_with_chatterbox(item, params, log_q, log, cancel_check) -> None:
    """One file through ``chatterbox_file_to_mp3``, the engine's own entry point.

    Deliberately the same shape as :func:`convert_with_kokoro`, because the two are
    the same *kind* of thing: a local model that wants plain text and writes one
    MP3. A PDF therefore takes the **same** extractor the Kokoro path takes — there
    is one PDF-to-text seam in this tool and this adds no second one — and a TXT is
    handed over as it stands.

    The import stays inside the function so a machine without the local engine
    installed never loads the model stack to open this panel, and so nothing is
    imported at all unless a run actually selected this backend.

    ``progress_callback`` is deliberately not supplied, for exactly the reason the
    Kokoro path gives: the run has one progress model — the shared job status view,
    counting completed *source files* — and a second stream counting synthesis
    chunks into the same bar would contradict it. Cancellation does reach the
    engine, through the controller's own predicate, and is honoured between chunks.
    """
    from tts.chatterbox_synth import chatterbox_file_to_mp3

    progress = None

    def synthesize(text_path: str, output: str) -> None:
        chatterbox_file_to_mp3(
            text_path,
            output,
            voice_id=params["voice_id"],
            end_silence_ms=params["end_pause"],
            chunk_pause_ms=params["paragraph_pause"],
            log=log,
            cancel_check=cancel_check,
            progress_callback=progress,
            # The run's own "MP3 bitrate" choice. Until the Phase 12 audio audit
            # only the Edge direct path read it, so the local engines silently
            # produced whatever ffmpeg defaulted to.
            bitrate=params["bitrate"],
            **speech_prep_kwargs(params),
        )

    # The engine's one encode goes through pydub, so under this control a Cancel kills it within one look (v0.7.2).
    with ffmpeg_watch.controlled(cancel_check):
        _convert_with_local_engine(item, params, log, synthesize, cancel_check)


def convert_with_qwen3(item, params, log_q, log, cancel_check) -> None:
    """One file through ``qwen3_file_to_mp3``, the Qwen3 engine's own entry point.

    The same shape as :func:`convert_with_chatterbox` -- both are local engines that want plain text and write one MP3
    -- so a PDF takes the **same** extractor the other local engines take (one PDF-to-text seam in this tool) and a TXT
    is handed over as it stands. The import stays inside the function so a machine without Qwen3 never loads it to open
    this panel.

    Pauses come from the run's frozen voice preset exactly as for Kokoro and Chatterbox: the paragraph pause between
    chunks (owner ruling Q6) and no closing pause (v0.7.0 Q1; the preset's end pause is 0).

    Progress: the bar still counts completed *source files* -- one progress model per run -- but a Qwen3 file takes
    minutes to hours, so each finished chunk also refreshes the current-item message ("... chunk 3/25"). That reuses the
    publisher's existing CURRENT_ITEM event and adds no second bar. The engine runs the model in a separate worker
    process; cancellation reaches it through the controller's own predicate and stops it within a few seconds.
    """
    from tts.qwen3_synth import qwen3_file_to_mp3

    source = item["source"]
    publisher = params.get("publisher")

    def progress(done: int, total: int) -> None:
        if publisher is not None:
            publisher.current_item(item["item_id"], f"Converting {source.name} — chunk {done}/{total}")

    def synthesize(text_path: str, output: str) -> None:
        qwen3_file_to_mp3(
            text_path,
            output,
            voice_id=params["voice_id"],
            end_silence_ms=params["end_pause"],
            chunk_pause_ms=params["paragraph_pause"],
            log=log,
            cancel_check=cancel_check,
            progress_callback=progress,
            bitrate=params["bitrate"],
            **speech_prep_kwargs(params),
        )

    _convert_with_local_engine(item, params, log, synthesize, cancel_check)


def convert_with_omnivoice(item, params, log_q, log, cancel_check) -> None:
    """One file through ``omnivoice_file_to_mp3``, the OmniVoice engine's own entry point (v0.8.0).

    The same shape as :func:`convert_with_qwen3`: a PDF takes the one shared extractor, a TXT is handed over as it stands,
    pauses come from the run's frozen voice preset, the run's frozen speech-preparation snapshot is passed on (the engine
    prepares the text once), and each finished chunk refreshes the current-item message. The import stays inside the
    function so a machine without OmniVoice never loads it to open this panel.
    """
    from tts.omnivoice_synth import omnivoice_file_to_mp3

    source = item["source"]
    publisher = params.get("publisher")

    def progress(done: int, total: int) -> None:
        if publisher is not None:
            publisher.current_item(item["item_id"], f"Converting {source.name} — chunk {done}/{total}")

    def synthesize(text_path: str, output: str) -> None:
        omnivoice_file_to_mp3(
            text_path,
            output,
            voice_id=params["voice_id"],
            end_silence_ms=params["end_pause"],
            chunk_pause_ms=params["paragraph_pause"],
            log=log,
            cancel_check=cancel_check,
            progress_callback=progress,
            bitrate=params["bitrate"],
            **speech_prep_kwargs(params),
        )

    _convert_with_local_engine(item, params, log, synthesize, cancel_check)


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
