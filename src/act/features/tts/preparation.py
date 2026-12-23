"""The TTS Audiobook's preparation, worker side: where a run goes, the plan of every file and the last look at the voice (v0.9.0 P06-F).

A Start press freezes what it needs on Tk (:class:`RunInputs`) and hands the shared hand-off (:mod:`act.core.preparation`)
to one short-lived worker, whose whole body is :func:`prepare_start`: reserve the numbered run folder (:func:`reserve_run`), plan
every occurrence's destination into it (:func:`plan_run`), ask the voice's readiness once more after the seconds that can
take, and, for a refusal, say it in the tool's words (:func:`start_refusal`). A plan that nobody runs gives back what it
reserved through :func:`release_unadopted`. Nothing here touches a widget, a Tk variable or the panel: the worker reads the
frozen inputs and writes only the preparation queue it is handed, which is what lets this module load no Tk and no
``act.ui`` (``tests/features/tts/test_tts_package.py``).

Until v0.9.0 P06-F the panel held its own copy of the shared hand-off (``_Preparation``, ``_PreparationMessage`` and
``prepare_run``): the same one-lock offer, adopt and withdraw, the same one ending, the same paint wait. They are the shared
service's now. What stays the TTS's own, because it is the tool's contract and not a copy: its 0.25 s cadence of progress messages
(each repaint competes with CPU-bound planning for the GIL; the shared 0.1 s gate lets every one of them through), its
wording, the voice-readiness question asked again after planning, and the empty-only release of the reserved folder.

What stays in the panel is what needs the window: the press and its validation, "Preparing job…", adopting the finished plan,
and starting the one worker thread (and the one that releases) that these functions run on.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from act.core import output_paths
from act.core import preparation as prep
from act.features.tts import plan as run_plan

#: What the shared hand-off calls this operation in a message it words itself (a fault is shown in the tool's own words below).
CONVERSION_LABEL = "Conversion"

#: What the person is told when the preparation itself broke (the technical detail goes to the log).
FAULT_TEXT = "The conversion could not be prepared, so it was not started and nothing was created."

#: Seconds between two progress messages of one preparation (the first always goes). Each repaint competes with the
#: planning worker for the GIL, so a few per second are enough for a moving percentage.
PROGRESS_INTERVAL = 0.25


def voice_readiness(entry, *, omnivoice, local_assets) -> tuple[bool, str]:
    """``(ok, reason)`` for *entry* from the engine seams alone, changing nothing on screen.

    Edge is never asked: nothing local has to be present for it. Pure: no Tk, no panel, so the preparation worker can
    ask it again just before it hands a plan over (a voice made unavailable while the job was being prepared stops the
    run there, not inside it).
    """
    if entry is None or entry.backend not in ("kokoro", "omnivoice"):
        return True, ""
    if entry.backend == "omnivoice":
        return omnivoice(entry.voice_id)
    return local_assets(entry.backend, entry.voice_id)


@dataclass(frozen=True)
class RunInputs:
    """Everything the preparation worker reads, frozen on Tk at the press.

    The run snapshot (sources, settings and the voice label the names use), the output configuration in force at the press (the
    reservation's base, even if Preferences change while the worker runs) and the voice-readiness question built from the panel's
    seams. It reads no widget, no Tk variable and no panel state.
    """

    snapshot: object
    run_config: object
    readiness: Callable[[], tuple[bool, str]]

    @property
    def label(self) -> str:
        """The voice's display label frozen with the run: only ever text in the output names."""
        return str(self.snapshot.tool_options["label"])

    @property
    def file_count(self) -> int:
        return len(self.snapshot.item_ids)


@dataclass(frozen=True)
class PreparedRun:
    """What a preparation hands over: the reserved (still empty) run folder and every occurrence's destination."""

    reservation: output_paths.RunReservation
    destinations: dict


def reserve_run(inputs: RunInputs) -> output_paths.RunReservation:
    """Worker: the numbered run folder, reserved from the configuration frozen at the press."""
    return output_paths.reserve_run_directory(run_plan.TOOL_KEY, effective=inputs.run_config)


def release_run(reservation: output_paths.RunReservation) -> None:
    """Give back the run folder of a plan nobody will run, only while it is still empty. Any thread; never raises.

    ``release_if_empty`` leaves links and anything inside alone, and no source is ever touched.
    """
    try:
        output_paths.release_if_empty(reservation)
    except Exception:  # noqa: BLE001 - release_if_empty never raises; still, a worker must not
        pass


def release_unadopted(prepared: PreparedRun) -> None:
    """Give back what a plan nobody will run reserved. The panel calls this on a short-lived worker, never on Tk.

    A plan offered and then withdrawn (Cancel, Close, a stale ending) or one whose run could not be set up hands its
    reservation here exactly once (``Preparation.withdraw`` and ``adopt`` decide that under one lock).
    """
    release_run(prepared.reservation)


def plan_run(inputs: RunInputs, reservation: output_paths.RunReservation, checkpoint, progress) -> PreparedRun:
    """Worker: plan every occurrence's destination inside the reserved folder, then ask the voice again.

    The names are :func:`~act.features.tts.plan.plan_destinations`' own, with every containment and link check; each source
    is named twice (the folder-finding pass and the real pass), so the progress counts ``2 * file_count`` and never goes
    past it. A voice whose files went away meanwhile stops the run here, with nothing synthesised, rather than failing inside
    it: that is a refusal shown as a warning (``warning=True``), the one ending the panel words as "Voice unavailable".
    """
    total = 2 * inputs.file_count
    count = {"done": 0, "last": float("-inf")}

    def tick() -> None:
        checkpoint()
        count["done"] += 1
        now = time.monotonic()
        if now - count["last"] >= PROGRESS_INTERVAL:
            count["last"] = now
            progress(min(count["done"], total), total)

    destinations = run_plan.plan_destinations(
        inputs.snapshot.files,
        reservation.run_directory,
        label=inputs.label,
        planner=reservation.planner(),
        checkpoint=tick,
    )
    checkpoint()
    ok, reason = inputs.readiness()
    if not ok:
        raise prep.Refusal(reason, f"voice no longer available: {reason}", warning=True)
    return PreparedRun(reservation=reservation, destinations=destinations)


def start_refusal(exc: BaseException) -> prep.Refusal | None:
    """The output folder's own refusals, worded as the press worded them when it reserved on Tk; anything else is a fault."""
    if isinstance(exc, output_paths.OutputPathError):
        return prep.Refusal(exc.message, exc.detail)
    return None


def prepare_start(preparation: prep.Preparation, post: Callable[[prep.PreparationMessage], object]) -> None:
    """The preparation worker's whole body: reserve, then plan. Never raises.

    Reads only the frozen *preparation* and writes only through *post* (the panel hands it the preparation queue's ``put``):
    no widget, no Tk variable, no panel state. Its last message is always exactly one ending, and a reservation it made but did
    not hand over is released before that ending is posted.
    """
    inputs = preparation.inputs
    prep.prepare(
        preparation, post,
        reserve=lambda: reserve_run(inputs),
        build=lambda holding, progress: plan_run(inputs, holding, preparation.checkpoint, progress),
        release=release_run,
        refusal=start_refusal)
