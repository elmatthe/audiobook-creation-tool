"""The M4B Maker's preparation, worker side: where a Build's output goes and the plan of every Book (v0.9.0 P06-C).

A Build press freezes what it needs on Tk (:class:`BuildInputs`) and hands the shared hand-off
(:mod:`act.core.preparation`) to one short-lived worker, whose whole body is :func:`prepare_build`: reserve the standard
run folder, or validate the custom one and take an owned work-area entry (:func:`reserve_destination`), plan every Book
into it (:func:`plan_build`) and, for a refusal, say it in the Maker's words (:func:`build_refusal`). A plan that nobody
runs gives back what it reserved through :func:`release_unadopted`. Nothing here touches a widget, a Tk variable or the
panel: the worker reads the frozen inputs and writes only the preparation queue it is handed, which is what lets this
module load no Tk and no ``act.ui`` (``tests/features/m4b_maker/test_maker_package.py``).

What stays in the panel is what needs the window: the press and its validation, "Preparing job…", adopting the finished
plan, and starting the one worker thread (and the one that releases) that these functions run on.

The decisions are the ones v0.8.1's Build made on Tk and v0.8.2 Checkpoint 2 moved onto the worker; the texts a refusal
shows are unchanged.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from act.core import output_paths
from act.core import preparation as prep
from act.core import work_area
from act.core.book_workspace import WorkspaceSnapshot
from act.core.importing.importing import IdFactory, ImportOptions
from act.features.m4b_maker import plan as mp
from act.features.m4b_maker import workflow as wf

#: The word every Build message of the job area, the log and a refusal starts with.
BUILD_LABEL = "Build"

#: The staging root a custom build uses, inside its owned work-area entry (v0.7.2, ACT72-031).
CUSTOM_STAGING_NAME = "staging"


@dataclass(frozen=True)
class BuildInputs:
    """What a Build press froze on Tk. The preparation worker reads nothing else.

    Immutable values, plus the panel's ``IdFactory`` (a lock-guarded counter) so the run's snapshot ids come from the
    same sequence as before. The Plan 6 capture is *derived* from the frozen workspace on the worker, inside
    ``plan_run``, exactly as v0.8.1 took it there: it is a pure function of immutable values, and taking it on Tk
    cost one ``RunSnapshot`` per Book there (measured, v0.8.2 Checkpoint 2).
    """

    workspace: WorkspaceSnapshot
    options: mp.MakerRunOptions
    #: The custom folder as typed while the toggle was on, else ``None`` (a standard run).
    custom: str | None
    #: The one output configuration of the press: every Book's run snapshot records it and the reservation
    #: resolves its output base from it.
    run_config: object
    id_factory: IdFactory
    created_at: float


@dataclass(frozen=True)
class Prepared:
    """A finished plan and, for a custom build, the owned work-area entry it stages in."""

    plan: mp.RunPlan
    owned: object | None


def reserve_destination(inputs: BuildInputs):
    """Worker: one reserved standard run, or the validated custom folder with its owned work-area entry.

    The same decisions and the same refusal texts as v0.8.1's ``_destination`` on Tk. Custom mode writes straight into
    the chosen folder: no standard run is reserved, and staging lives elsewhere, never among the user's files -- an
    entry of the owned work area (``act.core.work_area``, kind "maker"; v0.7.2, ACT72-031), listed with this process as
    owner before it exists, closed once no Retry Failed can reach it, and recovered by a later run if this one is
    killed. Never a loose, unowned temporary folder. Returns ``(MakerDestination, owned or None)``.
    """
    if inputs.custom is not None:
        try:
            folder = output_paths.validate_custom_destination(inputs.custom)
        except output_paths.OutputPathError as exc:
            raise prep.Refusal(exc.message, exc.detail) from exc
        try:
            owned = work_area.new_folder("maker")
        except OSError as exc:
            raise prep.Refusal(f"{BUILD_LABEL}: {exc}", f"{type(exc).__name__}: {exc}") from exc
        try:
            return mp.custom_destination(folder, work_root=owned.path / CUSTOM_STAGING_NAME), owned
        except mp.PlanError as exc:
            owned.close()
            raise prep.Refusal(str(exc)) from exc
        except BaseException:
            owned.close()
            raise
    try:
        reservation = output_paths.reserve_run_directory(mp.TOOL_KEY, effective=inputs.run_config)
    except output_paths.OutputPathError as exc:
        raise prep.Refusal(exc.message, exc.detail) from exc
    return mp.standard_destination(reservation), None


def release_destination(holding) -> None:
    """Give back what :func:`reserve_destination` took while nothing was written into it. Any thread; never raises.

    The standard run folder goes only while still empty (``release_if_empty`` leaves links and contents alone); a
    custom build's owned work-area entry is closed. The chosen custom folder itself is never touched.
    """
    destination, owned = holding
    if destination.reservation is not None:
        try:
            output_paths.release_if_empty(destination.reservation)
        except Exception:  # noqa: BLE001 - release_if_empty never raises; still, a worker must not
            pass
    if owned is not None:
        try:
            owned.close()
        except Exception:  # noqa: BLE001
            pass


def release_unadopted(prepared: Prepared) -> None:
    """Give back what a plan nobody will run reserved: its destination, exactly as :func:`release_destination` does.

    A plan offered and then withdrawn (Cancel, Close, a stale ending) or one whose run could not be set up hands what
    it reserved here exactly once (``Preparation.withdraw`` / ``adopt`` decide that under one lock). The panel calls
    this on a short-lived worker, never on Tk.
    """
    release_destination((prepared.plan.destination, prepared.owned))


def plan_build(inputs: BuildInputs, holding, checkpoint, progress) -> Prepared:
    """Worker: plan every Book from the frozen inputs into the destination just reserved."""
    destination, owned = holding
    plan = mp.plan_run(inputs.workspace, options=inputs.options, destination=destination,
                       catalog=wf.MAKER_CATALOG, import_options=ImportOptions.for_catalog(wf.MAKER_CATALOG),
                       effective_config=inputs.run_config, id_factory=inputs.id_factory,
                       created_at=inputs.created_at, checkpoint=checkpoint, progress=progress)
    return Prepared(plan=plan, owned=owned)


def build_refusal(exc: BaseException) -> prep.Refusal | None:
    """The plan's own refusals, worded exactly as v0.8.1's Build reported them; anything else is a fault."""
    if isinstance(exc, (wf.MakerValueError, mp.PlanError, output_paths.OutputPathError)):
        detail = exc.detail if isinstance(exc, output_paths.OutputPathError) else ""
        return prep.Refusal(f"{BUILD_LABEL}: {exc}", detail)
    return None


def recover_owned_temporaries(cancel_check) -> list[str]:
    """What killed runs left in the owned work area, removed only once their owner is provably gone (ACT72-031).

    Called by the run on its worker thread at a custom build's start, bounded by Cancel and by the work area's own
    limit; never touches a running owner's entries or anything the work area did not make."""
    return work_area.recover(cancel_check=cancel_check).log_lines()


def prepare_build(preparation: prep.Preparation, post: Callable[[prep.PreparationMessage], object]) -> None:
    """The preparation worker's whole body: reserve or validate the destination, then plan. Never raises.

    Reads only the frozen *preparation* and writes only through *post* (the panel hands it the preparation queue's
    ``put``) -- no widget, no Tk variable, no panel state.
    """
    inputs = preparation.inputs
    prep.prepare(
        preparation, post,
        reserve=lambda: reserve_destination(inputs),
        build=lambda holding, progress: plan_build(inputs, holding, preparation.checkpoint, progress),
        release=release_destination,
        refusal=build_refusal)
