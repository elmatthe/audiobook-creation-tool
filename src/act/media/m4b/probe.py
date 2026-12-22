"""Reading one source, once, on a worker thread — the act of asking.

``m4b_chapters`` fixed the *shape* of the answer and deliberately runs nothing:
it is stdlib-only and its purity is guarded. This module is the other half — the
one ffprobe call per source that produces that answer, plus the two other facts
preflight needs from the same read: the source's compatible metadata and its
embedded cover.

**Why one call rather than three.** The Converter already had
``ffmpeg_utils.probe_audio_stream`` for the decoder decision, and chapters,
format tags and stream dispositions each need their own ``-show_*``. Asking
three times per book means three process spawns on a queue that may hold
hundreds, and it means three chances for the answers to disagree about the same
file. One ``-print_format json`` read returns format, streams and chapters
together, and every fact below is derived from that single snapshot.

**Why the xHE-AAC decision is not re-derived here.** ``ffmpeg_utils`` already owns
which decoder an audio stream needs, and that logic is shared with the rest of
the application. This builds the small ``info`` mapping that helper expects out
of the JSON it already has and asks it — so there is still exactly one place in
the repository that knows what xHE-AAC requires.

**What this module refuses to do.** It never normalises a chapter list. A failed process, an
unparseable payload, a missing duration and a missing audio stream are four
different answers and stay four different answers; none of them becomes "this
book has no chapters". Usability remains ``validate_chapters``' job. Only after
that validator refuses a chapter list may a bounded MOV read recover a separate
Nero table; that table must pass the same validator. The original answer and
selection diagnostic are retained. An ambiguous cover remains the plan layer's.

Tk-free and widget-free. It runs a subprocess, so it belongs on a worker thread;
:mod:`m4b_plan` consumes what it returns and touches no process at all.
"""

from __future__ import annotations

import json
import struct
from dataclasses import dataclass, field, replace
from typing import Any, Callable

from act.core.cancellation import ConversionCancelled
from act.media.ffmpeg import utils as ffmpeg_utils
from act.runtime.process import subprocess_utils as sp

from act.media.m4b.chapters import ChapterProbe, ProbeStatus, SourceChapter, plan_timeline, validate_chapters
from act.media.m4b.source import ArtworkSelectionError, AttachedPicture, SourceTags, select_attached_picture

#: The one ffprobe question. ``-show_chapters`` is what the legacy audio-stream
#: probe never asked for, and the reason this module exists.
_ARGS = (
    "-v", "error",
    "-print_format", "json",
    "-show_format",
    "-show_streams",
    "-show_chapters",
)

#: v0.9.0 P06-D: how far before its declared end a source is read to find where its audio really ends (:func:`_audio_tail`).
TAIL_SECONDS = 5.0

#: v0.9.0 P08-E: an answer that stops this far short of the declared duration is read once more (:func:`_audio_tail`).
TAIL_CONFIRM_SECONDS = 0.01

#: Source metadata keys ffprobe may use for each approved field. A container is
#: free to spell these several ways, and the first non-blank match wins.
_TAG_KEYS: dict[str, tuple[str, ...]] = {
    "title": ("title",),
    "artist": ("artist", "author", "album_artist"),
    "album_artist": ("album_artist", "albumartist", "artist"),
    "album": ("album",),
}


@dataclass(frozen=True, slots=True)
class ArtworkProblem:
    """Why a cover could not be chosen, carried as data rather than as a raise.

    A live exception is not something a frozen plan may hold, and it is not
    something that should cross a thread boundary. The two strings
    :class:`~act.media.m4b.source.ArtworkSelectionError` already writes -- one
    for a person, one for the Details pane -- are copied out here instead.
    """

    message: str
    detail: str = ""


@dataclass(frozen=True, slots=True)
class AudioStreamFacts:
    """What the same ``-show_streams`` answer says about the audio stream, kept as read (v0.7.2 Phase 7B).

    The continuous route (``m4b_continuous``) may only be chosen when these prove the book is an ordinary AAC-LC stream
    whose samples are numbered from zero, so they are recorded rather than re-asked. Nothing here is a judgement: a field
    ffprobe did not report is ``None`` or empty, and deciding what that means is the route's job.
    """

    audio_streams: int
    codec_name: str = ""
    profile: str = ""
    sample_fmt: str = ""
    sample_rate: int | None = None
    channels: int | None = None
    channel_layout: str = ""
    time_base: str = ""
    start_pts: int | None = None
    duration_ts: int | None = None
    initial_padding: int | None = None


@dataclass(frozen=True, slots=True)
class SourceReport:
    """Everything one preflight read of one source produced.

    Immutable, and free of anything live: no process, no handle, no stream
    mapping the caller could mutate. This is what crosses from the worker into
    the plan.
    """

    probe: ChapterProbe
    tags: SourceTags = field(default_factory=SourceTags)
    picture: AttachedPicture | None = None
    artwork: ArtworkProblem | None = None
    decoder_args: tuple[str, ...] = ()
    codec_name: str = ""
    #: True when the source is xHE-AAC and this build has no decoder for it. The
    #: existing conversion warning is raised from this rather than by asking
    #: ffmpeg_utils a second time during execution.
    undecodable_xhe: bool = False
    #: The audio stream's own facts from the same read, for the continuous route's eligibility (v0.7.2 Phase 7B).
    stream: AudioStreamFacts | None = None
    #: v0.9.0 P06-D: where the audio this file actually holds ends, in seconds, read near its declared end
    #: (:func:`_audio_tail`), or ``None`` when that could not be read. A file cut short after its index was written ends
    #: early here while its declared duration still claims the whole book.
    audio_tail: float | None = None
    #: Only set after independently recovering a strictly valid Nero table.
    #: The contradictory FFprobe answer remains available verbatim for diagnosis.
    original_probe: ChapterProbe | None = None
    chapter_recovery: str = ""

    @property
    def ok(self) -> bool:
        return self.probe.ok


def _text(value: Any) -> str:
    return "" if value is None else str(value).strip()


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number


def _track(value: Any) -> int | None:
    """A bare track number. ``3/9`` contributes ``3``; the total is discarded."""
    text = _text(value)
    if not text:
        return None
    head = text.split("/", 1)[0].strip()
    try:
        number = int(head)
    except ValueError:
        return None
    return number if number > 0 else None


def _tags_from(format_block: dict) -> SourceTags:
    """The approved subset of the source's own metadata, and nothing else.

    Keys are matched case-insensitively because containers disagree about case,
    and an atom outside :data:`~act.media.m4b.source.BOOK_FIELDS` is simply not
    representable here -- which is what stops an unknown freeform atom reaching
    an output by accident.
    """
    raw = format_block.get("tags") or {}
    lowered = {str(key).lower(): value for key, value in raw.items()}
    chosen: dict[str, str] = {}
    for name, candidates in _TAG_KEYS.items():
        for key in candidates:
            value = _text(lowered.get(key))
            if value:
                chosen[name] = value
                break
    return SourceTags(track=_track(lowered.get("track")), **chosen)


def _chapters_from(blocks: list) -> tuple[SourceChapter, ...]:
    """Every chapter the source declared, in the order it declared them.

    Nothing is sorted, deduplicated, clamped or dropped: a malformed map has to
    survive intact this far so ``validate_chapters`` can refuse the real thing
    rather than a tidied-up version of it. A chapter whose start cannot be read
    at all is recorded as NaN, which the validator rejects explicitly.
    """
    found: list[SourceChapter] = []
    for position, block in enumerate(blocks):
        start = _number(block.get("start_time"))
        index = block.get("id")
        try:
            index = int(index)
        except (TypeError, ValueError):
            index = position
        title = _text((block.get("tags") or {}).get("title"))
        found.append(SourceChapter(
            index=index,
            start=float("nan") if start is None else start,
            title=title,
        ))
    return tuple(found)


def _audio_stream(streams: list) -> dict | None:
    for stream in streams:
        if stream.get("codec_type") == "audio":
            return stream
    return None


def _integer(value: Any) -> int | None:
    """An integer ffprobe reported, or ``None``: never a float rounded into one."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    text = _text(value)
    digits = text.removeprefix("-")
    if not (digits.isascii() and digits.isdigit()):
        return None
    return int(text)


def _stream_facts(streams: list, audio: dict) -> AudioStreamFacts:
    return AudioStreamFacts(
        audio_streams=sum(1 for stream in streams if isinstance(stream, dict) and stream.get("codec_type") == "audio"),
        codec_name=_text(audio.get("codec_name")),
        profile=_text(audio.get("profile")),
        sample_fmt=_text(audio.get("sample_fmt")),
        sample_rate=_integer(audio.get("sample_rate")),
        channels=_integer(audio.get("channels")),
        channel_layout=_text(audio.get("channel_layout")),
        time_base=_text(audio.get("time_base")),
        start_pts=_integer(audio.get("start_pts")),
        duration_ts=_integer(audio.get("duration_ts")),
        initial_padding=_integer(audio.get("initial_padding")),
    )


def _audio_tail(path, duration: float, runner) -> float | None:
    """Where the audio *path* actually holds ends near its declared end, in seconds; ``None`` when that could not be read.

    v0.9.0 P06-D. A file cut short after its index was written -- an unfinished download or copy of a book whose index
    is at the front -- still reads, still declares the whole book, and FFmpeg decodes it to the cut without one error or
    warning and exits 0 (measured on the pinned build, at every strictness). So the file is asked directly: FFprobe seeks
    by the index to :data:`TAIL_SECONDS` before the declared end and lists the audio packets it can read from there. A
    whole file answers with packets running to its end; a cut one with none, or with packets that stop where it does.

    The same *runner* as the main read (one seam for the tests), and the same reader: ``json.loads`` owns the decoding
    here too. The answer always carries a ``packets`` list, empty when nothing is there; an answer without one, or one
    that does not read (``None``), decides nothing. Only the run's own Cancel is raised.

    **An answer that stops short is read once more** (v0.9.0 P08-E). FFprobe was measured listing no packets for a
    whole file, with exit 0 and nothing on stderr (2 of 12,744 identical reads), and one such answer refused the book
    as cut short. A packet either read lists is in the file, so the further end decides; a second read that does not
    read leaves the first. A file that is really cut answers the same twice and is still refused.
    """
    start = max(0.0, float(duration) - TAIL_SECONDS)
    argv = [ffmpeg_utils.ffprobe_cmd(), "-v", "error", "-select_streams", "a:0", "-read_intervals", f"{start:.6f}%",
            "-show_entries", "packet=pts_time,duration_time", "-of", "json", str(path)]

    def read() -> float | None:
        try:
            raw = runner(argv) if runner is not None else sp.check_output(argv)
            packets = json.loads(raw or "")["packets"]
            ends = [float(packet["pts_time"]) + float(packet["duration_time"]) for packet in packets]
        except ConversionCancelled:
            raise
        except Exception:
            return None
        return max(ends, default=start)

    end = read()
    if end is None or end >= float(duration) - TAIL_CONFIRM_SECONDS:
        return end
    again = read()
    return end if again is None else max(end, again)


def _failed(detail: str) -> SourceReport:
    return SourceReport(
        probe=ChapterProbe(status=ProbeStatus.PROBE_FAILED, duration=None, detail=detail))


def _recover_chapters(path, report: SourceReport, streams: list) -> SourceReport:
    original = report.probe
    validation = validate_chapters(original)
    # Ordinary valid files (including chapterless files) never open this path.
    if validation.usable or not original.ok or not original.chapters:
        return report
    try:
        from act.media.m4b.nero import read_nero_chapters
        from act.media.m4b.chapters import chapter_frames

        # A recovered table cannot vouch for a missing/contradictory audio extent.
        # Exact comparisons only; no duration or timestamp tolerance is invented.
        audio = [stream for stream in streams if stream.get("codec_type") == "audio"]
        if (len(audio) != 1 or _number(audio[0].get("start_time")) != 0.0
                or _number(audio[0].get("duration")) != original.duration):
            raise ValueError("recovery requires one zero-based audio stream matching source duration")
        track_id = int(_text(audio[0].get("id")), 0)
        chapters = read_nero_chapters(path, audio_track_id=track_id)
        recovered = ChapterProbe(ProbeStatus.OK, original.duration, chapters)
        verdict = validate_chapters(recovered)
        if not verdict.chaptered:
            raise ValueError(f"Nero table failed strict validation: {verdict.detail}")
        if recovered.chapters[0].start != 0.0:
            raise ValueError("Nero table does not explicitly cover the source beginning")
        rate = _integer(audio[0].get("sample_rate"))
        if rate is None or rate <= 0 or any(
                chapter_frames(span.start, span.end, rate)[1] == 0
                for span in plan_timeline(recovered)):
            raise ValueError("Nero table cannot produce a positive audio sample span for every chapter")
    except (OSError, ValueError, TypeError, IndexError, struct.error) as exc:
        return replace(report, chapter_recovery=f"Nero recovery refused: {exc}")
    return replace(report, probe=recovered, original_probe=original,
                   chapter_recovery=f"Recovered {len(recovered.chapters)} Nero chapters from "
                   f"moov/udta/chpl with a separate QuickTime chapter track; "
                   f"original {validation.reason.value}: {validation.detail}")


def probe_source(path, *, runner: Callable[[list[str]], str | bytes] | None = None
                 ) -> SourceReport:
    """Read one source and report what it actually contains.

    *runner* is the seam the tests drive: it receives the finished argument list
    and returns ffprobe's stdout, as ``bytes`` or ``str``. Production passes
    nothing and the call goes through ``act.runtime.process.subprocess_utils`` so no console
    window flashes on Windows.

    **Bytes, not text, and the reason matters.** ffprobe writes its JSON as
    UTF-8. Asking ``check_output`` for ``text=True`` without naming an encoding
    made Python decode it with ``locale.getpreferredencoding(False)`` -- cp1252
    on a stock English Windows install -- and a real audiobook whose chapter
    titles hold typographic quotes was refused at preflight with *'charmap'
    codec can't decode byte 0x9d*. The book was valid and ffprobe had exited 0;
    the failure was this line. Worse, cp1252 *maps* most of the bytes it should
    not touch, so a book that avoided the few unmapped ones converted with
    mojibake in every chapter name instead of failing loudly.

    ``json.loads`` accepts bytes and decodes JSON's own way (UTF-8/16/32), so
    the payload is read as the JSON it is rather than as text in whatever code
    page the user happens to run. ``chapter_titles.read_chapter_titles``
    already did exactly this. Output that is genuinely not valid JSON -- or not
    valid UTF-8 -- still fails closed below, unrepaired: no ``errors=`` mode is
    used anywhere here, because silently substituting characters in a chapter
    title is a corruption, not a recovery.

    Every failure route -- the process, the payload, the duration, the audio
    stream -- produces its own :class:`~act.media.m4b.chapters.ProbeStatus`,
    because a caller that cannot tell them apart cannot report truthfully on what
    went wrong. Only the run's own Cancel is raised (``ConversionCancelled``): on
    macOS it stops the read, and a read somebody stopped is not an unreadable
    book, which is what it was reported as until v0.9.0 P05-E.
    """
    argv = [ffmpeg_utils.ffprobe_cmd(), *_ARGS, str(path)]
    try:
        raw = runner(argv) if runner is not None else sp.check_output(argv)
    except ConversionCancelled:
        raise
    except Exception as exc:
        return _failed(f"{type(exc).__name__}: {exc}")

    try:
        payload = json.loads(raw or "")
    except Exception as exc:
        return _failed(f"ffprobe output could not be parsed: {type(exc).__name__}: {exc}")
    if not isinstance(payload, dict):
        return _failed("ffprobe returned no object")

    streams = payload.get("streams") or []
    format_block = payload.get("format") or {}
    if not isinstance(streams, list) or not isinstance(format_block, dict):
        return _failed("ffprobe returned an unexpected shape")

    audio = _audio_stream(streams)
    if audio is None:
        return SourceReport(
            probe=ChapterProbe(
                status=ProbeStatus.NO_AUDIO, duration=None,
                detail="no audio stream was found"))

    # Format duration first: it describes the container, which is what a chapter
    # timeline is measured against. The audio stream's own duration is the
    # fallback for a container that does not report one.
    duration = _number(format_block.get("duration"))
    if duration is None:
        duration = _number(audio.get("duration"))

    # The decoder question is asked of the shared helper, in the shape it
    # already understands, so xHE-AAC is decided in exactly one place.
    info = {
        "codec_name": _text(audio.get("codec_name")) or None,
        "profile": _text(audio.get("profile")) or None,
        "sample_rate": None,
        "channels": None,
        "channel_layout": None,
        "duration": duration,
    }
    decoder_args = tuple(ffmpeg_utils.input_decoder_args(info))
    undecodable = bool(
        not decoder_args and ffmpeg_utils.needs_special_aac_decoder(info))

    picture: AttachedPicture | None = None
    artwork: ArtworkProblem | None = None
    try:
        picture = select_attached_picture(streams)
    except ArtworkSelectionError as exc:
        artwork = ArtworkProblem(exc.message, exc.detail)

    if duration is None:
        status = ProbeStatus.NO_DURATION
        detail = "no usable duration was reported"
    else:
        status = ProbeStatus.OK
        detail = ""

    report = SourceReport(
        probe=ChapterProbe(
            status=status,
            duration=duration,
            chapters=_chapters_from(payload.get("chapters") or []),
            detail=detail,
        ),
        tags=_tags_from(format_block),
        picture=picture,
        artwork=artwork,
        decoder_args=decoder_args,
        codec_name=_text(audio.get("codec_name")),
        undecodable_xhe=undecodable,
        stream=_stream_facts(streams, audio),
        audio_tail=None if duration is None else _audio_tail(path, duration, runner),
    )
    return _recover_chapters(path, report, streams)
