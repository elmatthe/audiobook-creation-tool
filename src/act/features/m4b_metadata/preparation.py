"""The M4B Metadata Editor's preparation, worker side: where an action's run goes and the plan of every Book (v0.9.0 P06-E).

An action press freezes what it needs on Tk (:class:`ActionInputs`) and hands the shared hand-off
(:mod:`act.core.preparation`) to one short-lived worker, whose whole body is :func:`prepare_action`: reserve the standard
numbered run folder (:func:`reserve_run`), plan every Book into it (:func:`plan_action`) and, for a refusal, say it in the
Editor's words (:func:`action_refusal`). A run folder nobody will write into -- a plan offered and then withdrawn, one whose
run could not be set up, or the reservation of a plan that came to nothing -- goes back through :func:`release_run`. Nothing
here touches a widget, a Tk variable or the panel: the worker reads the frozen inputs and writes only the preparation queue it
is handed, which is what lets this module load no Tk and no ``act.ui`` (``tests/features/m4b_metadata/test_metadata_package.py``).

What stays in the panel is what needs the window: the press, its validation and its two confirmations, "Preparing job…",
adopting the finished plan, and starting the one worker thread (and the one that releases) that these functions run on. The
run itself (``batch.EditorRun``) and the background read-back of an import's sources are not here: they have their own
lifecycles and their own modules.

The decisions are the ones v0.8.1's actions made on Tk and v0.8.2 Checkpoint 2 moved onto the worker; the texts a refusal shows
are unchanged.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from act.core import output_paths
from act.core import preparation as prep
from act.core.book_workspace import WorkspaceSnapshot
from act.core.importing.importing import IdFactory, ImportOptions
from act.features.m4b_metadata import plan as mp
from act.features.m4b_metadata import workflow as wf

#: What a refusal says when every imported file turned out to be unreadable: there is nothing to write, so no run is started.
NOTHING_READABLE = "None of the imported files could be read, so there is nothing to write."


@dataclass(frozen=True)
class ActionInputs:
    """What an action press froze on Tk. The preparation worker reads nothing else.

    Immutable values, plus the panel's ``IdFactory`` (a lock-guarded counter) so the run's snapshot ids come from the same
    sequence as before. The Plan 6 capture -- with the frozen store's readable/unreadable answer -- is *derived* from the
    frozen workspace on the worker, inside ``plan_run``, exactly as v0.8.1 took it there: it is a pure function of immutable
    values, and taking it on Tk cost one ``RunSnapshot`` per file there (about 100 ms at 5,000 files, measured in v0.8.2
    Checkpoint 2).
    """

    action: mp.EditorAction
    workspace: WorkspaceSnapshot
    store: wf.ObservationStore
    options: mp.EditorRunOptions
    #: The one output configuration of the press: every Book's run snapshot records it and the reservation
    #: resolves its output base from it.
    run_config: object
    id_factory: IdFactory
    created_at: float


def reserve_run(inputs: ActionInputs) -> output_paths.RunReservation:
    """Worker: the one standard numbered run of this action, the only kind the Editor has. v0.8.1's refusal text."""
    try:
        return output_paths.reserve_run_directory(mp.TOOL_KEY, effective=inputs.run_config)
    except output_paths.OutputPathError as exc:
        raise prep.Refusal(exc.message, exc.detail) from exc


def release_run(reservation: output_paths.RunReservation) -> bool:
    """Give back a run nothing was written into: removed only while still empty. Any thread; never raises.

    Returns whether the folder went (``release_if_empty`` leaves links and anything inside alone, and never touches a source),
    so the panel can name a run it had to leave in place.
    """
    try:
        return bool(output_paths.release_if_empty(reservation))
    except Exception:  # noqa: BLE001 - release_if_empty never raises; still, a worker must not
        return False


def plan_action(inputs: ActionInputs, reservation, checkpoint, progress) -> mp.RunPlan:
    """Worker: plan every Book from the frozen inputs into the run just reserved.

    A plan with no Book to write (every source unreadable) is refused here with v0.8.1's warning, so its run is released by
    the worker before the panel hears of it.
    """
    plan = mp.plan_run(inputs.workspace, inputs.store, action=inputs.action, options=inputs.options,
                       reservation=reservation, catalog=wf.EDITOR_CATALOG,
                       import_options=ImportOptions.for_catalog(wf.EDITOR_CATALOG),
                       effective_config=inputs.run_config, id_factory=inputs.id_factory,
                       created_at=inputs.created_at, checkpoint=checkpoint, progress=progress)
    if not plan.books:
        raise prep.Refusal(NOTHING_READABLE, warning=True)
    return plan


def action_refusal(action: mp.EditorAction) -> Callable[[BaseException], prep.Refusal | None]:
    """The plan's own refusals, worded exactly as v0.8.1 reported them; anything else is a fault."""
    def refusal(exc: BaseException) -> prep.Refusal | None:
        if isinstance(exc, (wf.EditorValueError, mp.PlanError, output_paths.OutputPathError)):
            detail = exc.detail if isinstance(exc, output_paths.OutputPathError) else ""
            return prep.Refusal(f"{mp.ACTION_LABELS[action]}: {exc}", detail)
        return None
    return refusal


def prepare_action(preparation: prep.Preparation, post: Callable[[prep.PreparationMessage], object]) -> None:
    """The preparation worker's whole body: reserve the run, then plan. Never raises.

    Reads only the frozen *preparation* and writes only through *post* (the panel hands it the preparation queue's ``put``) --
    no widget, no Tk variable, no panel state.
    """
    inputs = preparation.inputs
    prep.prepare(
        preparation, post,
        reserve=lambda: reserve_run(inputs),
        build=lambda reservation, progress: plan_action(inputs, reservation, preparation.checkpoint, progress),
        release=release_run,
        refusal=action_refusal(inputs.action))
