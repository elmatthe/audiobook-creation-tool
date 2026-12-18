"""One run, decided completely, before anything is written.

Every earlier phase produced one piece of this: the probe model and its verdict,
the complete-timeline partition, the naming seam, the metadata/chapter/artwork
rules, and the provenance-aware destination planner. This module is where they
meet and become a single immutable answer to "what is this run going to do?".

**Why immutability is the whole point.** A run reads the imported queue and the
widgets once. Everything after that -- execution, reporting, and eventually a
retry -- reads *this* object. So a book cannot move because the user reordered
the list mid-run, an output cannot land somewhere new because a preference
changed, and a retry cannot quietly convert something different from what
failed. Nothing here is a live handle: no widget, no variable, no thread, no
queue, no logger, no controller, no process. It is values.

**Why probing is not done here.** ``m4b_probe`` runs ffprobe and returns
immutable reports; this module consumes them. That keeps the whole planning
contract testable without media, and it keeps the one place that spawns
processes clearly separated from the one place that decides what they mean.

**The three answers a source can get**, and they stay three:

* **chaptered** -- ``OK``, a usable duration, structurally valid starts. In split
  mode it becomes one output per chapter, tiling ``[0, D]``.
* **chapterless** -- ``OK``, a usable duration, genuinely no chapters. Decision
  18A: a success, one output covering the whole book, in either mode.
* **unusable** -- anything else, including a malformed chapter map. It fails
  before a directory is reserved, and it never becomes "chapterless".

**One derivation this module had to make explicit.** The drop pins the
chapterless split *filename* -- the whole-book name, no order prefix (§13, §14)
-- but not its tags. The answer follows from §16 rather than being invented: the
fragment rules exist because a split output "must never describe the unsplit
book", and a chapterless split output *is* the unsplit book -- one file covering
``[0, D]``. So it is not a fragment, and :attr:`ItemPlan.fragment` says so. That
one flag, rather than the run's mode, is what later phases ask when they decide
whether the source chapter map survives and whether a structural track is
written.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from fractions import Fraction
from pathlib import Path
from types import MappingProxyType

from act.core.importing.importing import ImportRoot
from act.core.output_paths import InputIndex

from act.features.m4b_converter import destinations as m4b_destinations
from act.media.m4b.chapters import ChapterSpan, ChapterUsability, plan_timeline, validate_chapters
from act.features.m4b_converter.metadata import MetadataMode
from act.features.m4b_converter.naming import segment_filename
from act.media.m4b.probe import SourceReport
from act.media.m4b.source import BOOK_FIELDS, AttachedPicture, SourceTags

#: The tool's one key: its run folders are reserved, shown and given back under it
#: (``<output base>/M4B-Converter-Outputs/M4B-Converter-N/``). The sources are only ever read.
TOOL_KEY = "m4b_converter"

#: The extension every Converter output carries.
_EXTENSION = ".mp3"

#: The reason recorded when a source carries several embedded covers. Not a
#: :class:`~act.media.m4b.chapters.InvalidReason`: nothing is wrong with the
#: *chapter* map, so borrowing that vocabulary would misdescribe the defect.
ARTWORK_AMBIGUOUS = "artwork_ambiguous"
#: The source is xHE-AAC, ffmpeg cannot decode it completely, and this
#: machine has no decoder that can. v0.6.2 Plan 5 Phase 15: refusing here is
#: the whole point -- ffmpeg would exit 0 having silently dropped 23.91% of
#: the audio, and the person would wait out a full encode to be told so.
UNDECODABLE_SOURCE = "undecodable_source"

#: v0.9.0 P06-D: the file's audio ends before the end it declares (``SourceReport.audio_tail``): it was cut short, most
#: likely an unfinished download or copy. Refused here because FFmpeg converts such a file without a word, short.
INCOMPLETE_SOURCE = "incomplete_source"
#: How far short of its declared end a source's last packet may stop, in samples at its rate: one HE-AAC frame. A whole
#: file's packets run exactly to it; a cut one stops a packet or more early.
TAIL_SLACK_SAMPLES = 2048

#: The reason recorded when an occurrence never produced a report at all. A
#: defensive route: preflight probes every frozen occurrence, so reaching this
#: means the two fell out of step, which must be visible rather than silent.
NOT_PROBED = "not_probed"


class ConversionMode(Enum):
    """The batch-wide output shape, frozen into a run (Decision 44A)."""

    WHOLE = "whole"
    SPLIT = "split"


@dataclass(frozen=True, slots=True)
class PlanOptions:
    """Every run-wide choice, read from the widgets once and never again.

    Built on the main thread and handed to the worker as a value. ``quality``,
    ``auto_number`` and ``start_number`` are carried even though this phase does
    not allocate a success number -- freezing the configuration is Decision 37A,
    and the allocator that consumes it arrives later.
    """

    mode: ConversionMode = ConversionMode.WHOLE
    metadata_mode: MetadataMode = MetadataMode.PRESERVE
    replacement: Mapping[str, str] = field(default_factory=dict)
    #: Off, matching the panel's own fresh default (Phase 16 maintainer ruling).
    #: A bare ``PlanOptions()`` is a fallback, and a fallback that silently
    #: renumbers a library is the wrong way to be wrong.
    auto_number: bool = False
    start_number: int = 1
    quality: int = 2

    def __post_init__(self) -> None:
        if not isinstance(self.mode, ConversionMode):
            raise TypeError("mode must be a ConversionMode")
        if not isinstance(self.metadata_mode, MetadataMode):
            raise TypeError("metadata_mode must be a MetadataMode")
        # A fresh copy behind a read-only view: the caller keeps no reference
        # that could still edit what the run believes it was given.
        object.__setattr__(self, "replacement", MappingProxyType({
            name: str(self.replacement.get(name, "") or "").strip()
            for name in BOOK_FIELDS
            if str(self.replacement.get(name, "") or "").strip()
        }))
        object.__setattr__(self, "auto_number", bool(self.auto_number))
        object.__setattr__(self, "start_number", int(self.start_number))
        object.__setattr__(self, "quality", int(self.quality))

    @property
    def split(self) -> bool:
        return self.mode is ConversionMode.SPLIT


@dataclass(frozen=True, slots=True)
class SegmentPlan:
    """One output file, decided: where it comes from, and where it goes.

    ``order`` is 1-based **within its own item** and restarts for every book.
    ``track`` is the structural split track (Decision 19A/47A) and is ``None``
    for anything that is not a fragment -- a whole book's optional sequential
    number is a different concept entirely, allocated only on success, and is
    deliberately absent here.
    """

    order: int
    start: float
    end: float
    title: str
    destination: Path
    track: int | None = None

    @property
    def duration(self) -> float:
        """Length of this output. Derived, so it cannot disagree with the span."""
        return self.end - self.start


@dataclass(frozen=True, slots=True)
class ItemPlan:
    """One usable occurrence and everything its outputs need.

    Carries provenance rather than only a path: two deliberate duplicates of one
    file are two occurrences, and every decision below is keyed on the identity,
    never on where the file happens to live.
    """

    occurrence_id: str
    source: Path
    source_root: ImportRoot
    relative_path: str | None
    duration: float
    chaptered: bool
    fragment: bool
    tags: SourceTags
    picture: AttachedPicture | None
    decoder_args: tuple[str, ...]
    undecodable_xhe: bool
    codec_hint: str
    segments: tuple[SegmentPlan, ...]
    #: Decode this one through Windows Media Foundation rather than ffmpeg.
    #: Decided once, at preflight, from the probe and the machine's actual
    #: capability -- never from a filename, never re-derived after Start, and
    #: never true for a source ffmpeg decodes correctly.
    windows_decode: bool = False
    #: The source's own chapter titles, in source order, frozen here at preflight
    #: from the same probe every other field came from. They exist because
    #: ``-map_metadata -1`` strips the titles off a chapter map that
    #: ``-map_chapters 0`` copied, so a whole-book output has to name them again
    #: explicitly -- and execution must not re-open the source to find out what
    #: they were. Empty for a split run, whose outputs drop the map entirely.
    chapter_titles: tuple[str, ...] = ()
    #: Decode this split book once and cut its chapters from the decoded samples
    #: (``m4b_continuous``, v0.7.2 Phase 7B) rather than seeking per chapter.
    #: The route's frozen facts, decided at preflight from the probe and a packet
    #: scan, or ``None`` for the seeking route. Never re-derived after Start, so a
    #: retry takes the same route with a fresh decoder.
    continuous: object | None = None
    #: Recovered Whole navigation, replacing the contradictory input map.
    #: Empty for ordinary books and split fragments, which keep existing policy.
    recovered_chapters: tuple[ChapterSpan, ...] = ()
    #: v0.9.0 P06-D: where the source's audio stream says its samples are, ``(first, end)`` in source seconds, from the
    #: same probe (:func:`declared_audio`), or ``None`` when it did not say. What each output must hold is decided from
    #: this and the frozen spans (:meth:`expected_audio`), never from the output.
    audio_extent: tuple[float, float] | None = None
    #: The audio stream's sample rate from the same probe, or ``None``: the unit of the length check's allowance.
    sample_rate: int | None = None

    @property
    def total_segments(self) -> int:
        return len(self.segments)

    def expected_audio(self, segment: SegmentPlan) -> float:
        """How many seconds of audio *segment*'s output must hold (v0.9.0 P06-D).

        A whole book is read to its end, so its one output holds all the audio the stream declares. A fragment is cut
        to its span, so it holds the span, ending early only where the declared audio itself ends. Without the stream's
        facts, the planned span.
        """
        if self.audio_extent is None:
            return segment.duration
        first, end = self.audio_extent
        if not self.fragment:
            return end - first
        return max(0.0, min(segment.end, end) - segment.start)


def declared_audio(stream) -> tuple[float, float] | None:
    """``(first, end)`` of the audio a probe's stream facts declare, in seconds, or ``None`` when they do not say.

    ``start_pts`` and ``duration_ts`` counted in ``time_base``, exactly as FFprobe reported them (a missing start is
    zero). Nothing is estimated: without a duration and a time base there is no declared extent.
    """
    if stream is None or not getattr(stream, "duration_ts", None) or not getattr(stream, "time_base", ""):
        return None
    try:
        base = Fraction(stream.time_base)
    except (ValueError, ZeroDivisionError):
        return None
    if base <= 0 or stream.duration_ts <= 0:
        return None
    first = Fraction(stream.start_pts or 0) * base
    return float(first), float(first + stream.duration_ts * base)


@dataclass(frozen=True, slots=True)
class ItemFailure:
    """One occurrence that will not be converted, and why.

    Typed rather than a string, and it keeps the occurrence identity so a report
    can point at the row the user actually chose. ``message`` is written for a
    person; ``detail`` holds the technical remainder that only Details reads.
    """

    occurrence_id: str
    source: Path
    reason: str
    message: str
    detail: str = ""
    #: **Not** a Retry Failed candidate, and the default says so (Phase 13).
    #:
    #: A preflight-unusable occurrence never obtains an executable ``ItemPlan``,
    #: so it has no frozen ``SegmentPlan``, no frozen destination, and -- once
    #: Start-time planning is over -- no retained collision planner either.
    #: Re-running it in place would therefore mean re-probing it, rebuilding the
    #: plan, or planning a destination after Start, and the frozen-plan retry
    #: contract forbids all three. The failure stays typed, stays visible and
    #: stays non-fatal; a corrected source is submitted through a **new run**,
    #: which probes and plans it normally.
    retryable: bool = False


@dataclass(frozen=True, slots=True)
class ConversionPlan:
    """The whole run, frozen. The only thing execution and reporting may read.

    ``run_directory`` is ``None`` when nothing is usable, because no directory is
    reserved for a run that will write nothing -- an empty numbered folder is a
    side effect, and preflight failures must leave none.
    """

    snapshot_id: str
    mode: ConversionMode
    metadata_mode: MetadataMode
    replacement: Mapping[str, str]
    auto_number: bool
    start_number: int
    quality: int
    run_directory: Path | None
    items: tuple[ItemPlan, ...] = ()
    unusable: tuple[ItemFailure, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "replacement", MappingProxyType(dict(self.replacement)))

    @property
    def total_segments(self) -> int:
        """The authoritative progress denominator, published once after preflight.

        Counts only outputs that will actually be attempted. An unusable
        occurrence contributes nothing: it has no segment, and inventing one so
        the bar could tick would be counting work that is never done.
        """
        return sum(len(item.segments) for item in self.items)

    @property
    def split(self) -> bool:
        return self.mode is ConversionMode.SPLIT

    @property
    def has_work(self) -> bool:
        return bool(self.items)

    def item_for(self, occurrence_id: str) -> ItemPlan | None:
        for item in self.items:
            if item.occurrence_id == occurrence_id:
                return item
        return None


def missing_tail(report: SourceReport) -> str | None:
    """Why *report*'s file is incomplete -- its audio ends before the end it declares -- or ``None`` (v0.9.0 P06-D).

    The declared end is the audio stream's own (:func:`declared_audio`), else the container's duration; where the audio
    really ends is what the probe read near that end (``SourceReport.audio_tail``). Nothing read decides nothing.
    """
    tail = getattr(report, "audio_tail", None)
    if tail is None or report.probe.duration is None:
        return None
    extent = declared_audio(report.stream)
    declared = extent[1] if extent is not None else float(report.probe.duration)
    rate = (report.stream.sample_rate if report.stream is not None else None) or 8000
    if float(tail) >= declared - TAIL_SLACK_SAMPLES / rate:
        return None
    return (f"no audio after {float(tail):.3f}s is in the file, but it declares {declared:.3f}s: "
            f"at least {declared - float(tail):.3f}s of the book is missing")


def _failure(entry, reason: str, message: str, detail: str = "") -> ItemFailure:
    """The one place a source is classified unusable -- and it is not retryable.

    Stated here rather than left to a default, because this is the classification
    point: every caller of this helper is refusing a source *before* a plan entry
    or a destination exists for it, and that is exactly the condition that makes
    an in-place retry impossible.
    """
    return ItemFailure(
        occurrence_id=entry.occurrence_id,
        source=Path(entry.path),
        reason=reason,
        message=message,
        detail=detail,
        retryable=False,
    )


def _spans(entry, report: SourceReport, chaptered: bool, split: bool):
    """The (order, start, end, title, filename, track) tuples for one item.

    Three shapes, and the third is the one worth reading twice:

    * whole book -- one output over ``[0, D]``, named for the source;
    * split and chaptered -- one output per chapter, tiling ``[0, D]``, named
      with its structural order prefix and carrying that order as ``track``;
    * split and chapterless -- one output over ``[0, D]``. Decision 18A makes
      this a success, §13 gives it the whole-book name, and it is **not** a
      fragment, so it carries no regenerated track. See the module docstring.
    """
    duration = float(report.probe.duration)  # validated usable before we get here
    stem = Path(entry.path).stem

    if split and chaptered:
        timeline = plan_timeline(report.probe)
        total = len(timeline)
        return [
            (span.order, span.start, span.end, span.title,
             segment_filename(span.order, total, span.title), span.order)
            for span in timeline
        ]
    return [(1, 0.0, duration, "", f"{stem}{_EXTENSION}", None)]


def assemble_plan(
    *,
    snapshot_id: str,
    entries: Sequence,
    reports: Mapping[str, SourceReport],
    options: PlanOptions,
    reserve,
    windows_decoder=None,
    continuous: Mapping[str, object] | None = None,
) -> ConversionPlan:
    """Turn one frozen queue plus its probe reports into one immutable plan.

    *entries* is the committed ``ImportedFile`` snapshot, in its own order;
    *reports* maps each occurrence id to what preflight actually read.

    *reserve* is called **once, and only if at least one occurrence is usable**,
    and must return ``(run_directory, DestinationPlanner)``. That is the approved
    lifecycle in one line: sources are validated first, the run directory appears
    second, destinations are planned third, and nothing is written until all
    three are done. A run whose every item is unusable reserves nothing at all,
    so a failed preflight leaves no empty numbered folder behind.

    *windows_decoder* answers "can this machine decode what ffmpeg cannot?".
    It is a seam so both answers are testable and so this module still runs no
    process of its own; production passes
    :func:`act.media.m4b.winaudio.available`.

    *continuous* maps an occurrence id to the continuous-decode route preflight
    proved for it (``m4b_continuous.qualify``); it is frozen into that item only
    when the item is a chaptered fragment of a split run that FFmpeg decodes.
    Every other item, and every occurrence not named, keeps the seeking route.

    Runs no process, reads no file, creates no directory and touches no widget.
    """
    if windows_decoder is None:
        from act.media.m4b import winaudio as m4b_winaudio

        windows_decoder = m4b_winaudio.available
    entries = tuple(entries)
    usable: list[tuple] = []
    failures: list[ItemFailure] = []

    for entry in entries:
        report = reports.get(entry.occurrence_id)
        if report is None:
            failures.append(_failure(
                entry, NOT_PROBED,
                "This file was not examined, so it was not converted.",
                "no probe report was produced for this occurrence"))
            continue

        # One authority on usability, consulted once. A malformed chapter map is
        # refused here and never routed to the chapterless fallback.
        validation = validate_chapters(report.probe)
        if validation.usability is ChapterUsability.UNUSABLE:
            reason = validation.reason.value if validation.reason else "unusable"
            failures.append(_failure(
                entry, reason, validation.message,
                validation.detail + (f"; {report.chapter_recovery}" if report.chapter_recovery else "")))
            continue

        # Several embedded covers is not a chapter defect, so it gets its own
        # reason. It fails closed in every mode: choosing between them would be
        # an invented preference, and Phase 6 refused to invent one.
        if report.artwork is not None:
            failures.append(_failure(
                entry, ARTWORK_AMBIGUOUS,
                report.artwork.message, report.artwork.detail))
            continue

        # v0.9.0 P06-D: a file cut short after its index was written still reads and declares the whole book, and
        # FFmpeg converts it to the cut without a word. Refused before anything is reserved, and not retryable: the
        # file itself is short.
        incomplete = missing_tail(report)
        if incomplete is not None:
            failures.append(_failure(
                entry, INCOMPLETE_SOURCE,
                "This file ends before the audio it declares, so it is incomplete (it may not have finished "
                "downloading or copying). Nothing was converted from it.",
                incomplete))
            continue

        # xHE-AAC that ffmpeg cannot decode completely. On Windows the
        # built-in Media Foundation decoder handles it; with no such capability
        # the honest answer is to refuse now, before a run directory is
        # reserved, rather than hand back a 76%-complete audiobook.
        route = False
        if report.undecodable_xhe:
            if not windows_decoder():
                failures.append(_failure(
                    entry, UNDECODABLE_SOURCE,
                    "This audiobook uses xHE-AAC audio that this computer "
                    "cannot decode completely. No output was created.",
                    "ffmpeg's decoder drops a large fraction of xHE-AAC "
                    "(MPEG-D USAC) frames, and no Media Foundation decoder is "
                    "available here; the source was left unchanged"))
                continue
            route = True

        usable.append((entry, report, validation.usability is ChapterUsability.CHAPTERED,
                       route))

    if not usable:
        return ConversionPlan(
            snapshot_id=snapshot_id,
            mode=options.mode,
            metadata_mode=options.metadata_mode,
            replacement=options.replacement,
            auto_number=options.auto_number,
            start_number=options.start_number,
            quality=options.quality,
            run_directory=None,
            items=(),
            unusable=tuple(failures),
        )

    shapes = {
        entry.occurrence_id: _spans(entry, report, chaptered, options.split)
        for entry, report, chaptered, _route in usable
    }

    # **One index of the run's inputs, for the whole plan** (v0.8.2 Checkpoint 5). Every frozen occurrence, usable
    # or not -- an unusable book is still a file on disk that must not be written over -- normalised once, in queue
    # order, with the one-shot guard's key and refusal. Built before the reservation, so a source that cannot be
    # normalised refuses the plan with nothing reserved. Both checks below are one lookup per output; before, each
    # normalised every source again for every output (D outputs from N books: 2·D·(N+1) path resolutions).
    inputs = InputIndex(Path(entry.path) for entry in entries)

    run_directory, planner = reserve()
    planned = m4b_destinations.plan_outputs(
        [entry for entry, _report, _chaptered, _route in usable],
        {occurrence: tuple(shape[4] for shape in shapes[occurrence])
         for occurrence in shapes},
        run_root=Path(run_directory),
        planner=planner,
        # The batch-wide mode, not a per-item shape: a chapterless book in a
        # split run produces one output and still belongs in its own book
        # folder alongside the books that produced many.
        split=bool(options.split),
        inputs=inputs,
    )
    destinations = {item.occurrence_id: item.destinations for item in planned}

    proven = dict(continuous or {})
    items: list[ItemPlan] = []
    for entry, report, chaptered, route in usable:
        shape = shapes[entry.occurrence_id]
        paths = destinations[entry.occurrence_id]
        if len(paths) != len(shape):
            raise ValueError(
                f"{entry.occurrence_id} planned {len(paths)} destinations "
                f"for {len(shape)} outputs")
        decoded_once = (proven.get(entry.occurrence_id)
                        if options.split and chaptered and not route else None)
        items.append(ItemPlan(
            occurrence_id=entry.occurrence_id,
            source=Path(entry.path),
            source_root=entry.source_root,
            relative_path=entry.relative_path,
            duration=float(report.probe.duration),
            chaptered=chaptered,
            fragment=bool(options.split and chaptered),
            tags=report.tags,
            picture=report.picture,
            decoder_args=tuple(report.decoder_args),
            undecodable_xhe=bool(report.undecodable_xhe),
            codec_hint=str(report.codec_name),
            windows_decode=bool(route),
            # Frozen from the probe that is already in hand. A whole-book output
            # keeps the map and therefore needs these; a split run drops the map,
            # so they are deliberately not carried into one.
            chapter_titles=(() if (options.split and chaptered) else
                            tuple(chapter.title for chapter in report.probe.chapters)),
            continuous=decoded_once,
            recovered_chapters=(plan_timeline(report.probe)
                                if report.original_probe is not None
                                and not (options.split and chaptered) else ()),
            audio_extent=declared_audio(report.stream),
            sample_rate=(report.stream.sample_rate if report.stream is not None else None),
            segments=tuple(
                SegmentPlan(
                    order=order,
                    start=start,
                    end=end,
                    title=title,
                    destination=path,
                    track=track,
                )
                for (order, start, end, title, _name, track), path in zip(shape, paths)
            ),
        ))

    # Checked against **every** source in the run, not only the usable ones: an
    # unusable book is still a file on disk that must not be written over.
    for item in items:
        for segment in item.segments:
            inputs.assert_not_input(segment.destination)

    return ConversionPlan(
        snapshot_id=snapshot_id,
        mode=options.mode,
        metadata_mode=options.metadata_mode,
        replacement=options.replacement,
        auto_number=options.auto_number,
        start_number=options.start_number,
        quality=options.quality,
        run_directory=Path(run_directory),
        items=tuple(items),
        unusable=tuple(failures),
    )
