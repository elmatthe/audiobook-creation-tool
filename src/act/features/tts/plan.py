"""The TTS Audiobook's run before it is prepared: the values a Start checks and freezes, and where every file goes (v0.9.0 P06-F).

Out of ``panel.py``, moved unchanged except where a docstring below says so. Nothing here touches Tk, a widget, a dialog or the
panel: every function takes plain values (or the imported queue's immutable snapshot) and returns plain values, so what a run
*is* can be read and tested without a window. The panel keeps the Tk variables the values are read from and the messages that
show a problem.

- Start's checks of typed values, made before anything is frozen or reserved (:func:`edge_rate_problem`, ACT72-044;
  :func:`kokoro_speed_problem`, ACT72-047) and what Start tells the person about the files it will write
  (:func:`mp3_bitrate_note`, ACT72-021; :func:`needs_sentence_data` and :func:`sentence_data_question`, v0.7.0).
- The run's frozen options (:func:`freeze_tts_options`), built from the voice's own timing preset (:func:`timing_options`)
  and the typed worker count and Kokoro speed (:func:`requested_workers`, :func:`kokoro_speed_value`). ``backend`` and
  ``voice_id`` are the run's engine identity, frozen by value: nothing infers an engine from a label.
- The queue's two accepted types (:func:`build_catalog`) and every occurrence's destination, planned once and stored by
  occurrence id (:func:`plan_destinations`, :class:`PlannedOutput`): what lets Retry Failed go back to the destination its
  original run planned.
- What a run carries to an engine call about speech preparation (:func:`speech_prep_kwargs`, :func:`speech_prep_run_lines`).

Removed here as dead: the panel's ``_default_timing_preset``, a fallback for a voice the registry does not know, which
``TtsPanel.run_job`` refuses before anything is frozen (and which would have failed on the voice's label two lines later).
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from pathlib import Path

from act.core import output_paths
from act.core.importing.importing import SupportedType, SupportedTypeCatalog, planning_groups
from act.core.output_paths import plan_flat, plan_mirrored, plan_multi_root
from act.core.paths import RESOURCES_DIR
from act.features.tts import output_names
from act.features.tts.speech import pipeline as speech_pipeline
from act.runtime.assets import nltk_store

#: Central tool identifier for the shared output services. The one definition: the panel, the preparation worker and the
#: run's own reservation and release all use this.
TOOL_KEY = "tts"

#: Where an owner's optional ``glossary.user.json`` and ``modes.user.json`` live (ignored by Git, survives updates).
SPEECH_USER_DIR = RESOURCES_DIR / "speech"


# --------------------------------------------------------------------------- #
# Start's checks and notes
# --------------------------------------------------------------------------- #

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


#: Every voice family makes 24 kHz speech: Edge's service format and the local engines' model rate (each measured on
#: the app's real output, v0.7.2 Phase 6). Nothing here resamples it.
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
    not. The Kokoro and OmniVoice voices never use it."""
    return any(entry.mirroring_root is None for entry in imported.files)


def sentence_data_question(detail: str) -> str:
    return (f"The Edge voices split text into sentences with the app's English sentence data, and {detail}.\n\n"
            f"Download it now? It is {nltk_store.DOWNLOAD_SIZE_TEXT} from {nltk_store.SOURCE_TEXT}, kept inside this "
            f"folder in {nltk_store.folder_text()}. Nothing else is downloaded.\n\n"
            "Choose No to stop: this conversion is not started.")


# --------------------------------------------------------------------------- #
# The run's frozen options
# --------------------------------------------------------------------------- #


def timing_options(entry, backend: str) -> tuple[dict, int, int]:
    """``(pause_kw, end_pause, paragraph_pause)`` of the voice's own timing preset.

    The maintainer-approved per-voice policy is unchanged (v0.6.5 Phase 7: removing the pause and trim controls was no
    licence to change the policy they used to show); these are fixed literals of the registry, never user input. Only an
    Edge run carries ``pause_kw``: the local engines take the two plain pauses.
    """
    preset = entry.timing_preset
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
    return pause_kw, int(preset["end_pause"]), int(preset["paragraphpause"])


def requested_workers(text: str) -> int:
    """The typed worker count, or 2 when it is not a whole number (Start reads it once; ``worker_limits`` decides the rest)."""
    try:
        return int(text or "2")
    except ValueError:
        return 2


def kokoro_speed_value(text: str) -> float:
    """The typed Kokoro speed, or 1.0 when it is not a finite number.

    Only a Kokoro run uses it, and Start refused a bad one before this (ACT72-047). For any other voice the value is
    unused: a leftover "nan" or "inf" used to stop an Edge run with an OptionFreezeError.
    """
    try:
        speed = float(text)
    except ValueError:
        return 1.0
    return speed if math.isfinite(speed) else 1.0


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


# --------------------------------------------------------------------------- #
# The queue and where each file goes
# --------------------------------------------------------------------------- #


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

    v0.7.0 P02B: every route — Edge direct and folder, Kokoro, OmniVoice —
    names its file ``<source-stem>-<label>.mp3`` (:mod:`act.features.tts.output_names`), where
    *label* is the display label the run froze. The engine does not change the name.

    :func:`~act.core.importing.importing.planning_groups` is the only bridge from the imported
    queue to Plan 2, and the three approved planners are the only things that decide
    a destination: directly chosen files land flat (Decision 31A), one folder root
    mirrors its relative parents (Decision 7A), and several roots each get their own
    collision-safe container (Decision 41A).

    All of them share one :class:`~act.core.output_paths.DestinationPlanner`, so a flat
    file and a mirrored file can never be planned onto the same path, and ``Book.pdf``
    chosen twice becomes two destinations rather than one overwritten one. Nothing is
    created here: this reserves no directory and opens no file.

    Returns ``occurrence_id -> PlannedOutput``. Keying on identity rather than on the
    path is what Phase 7's retry contract needs: two deliberate duplicates share a path
    and an identity but not an occurrence id, and it is the occurrence id that decides
    which of their two destinations a retried item goes back to.

    v0.8.2 Checkpoint 4: called on the TTS preparation worker, never on Tk. *checkpoint*, when given, is called once
    per source in each naming pass (:func:`~act.features.tts.output_names.plan_named`): the worker's cooperative Cancel and its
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
