"""What metadata and artwork each conversion mode writes — decided, never executed.

Three batch-wide modes (Preserve / Replace / Strip) times two scopes (whole book /
split segment) give six cells, and this module is the single place each cell's
answer lives.

**Why Preserve is an explicit allowlist and not ``-map_metadata 0``.** That was
measured, not assumed. Blanket-copying a real audiobook's metadata into the MP3
put 23 format tags and 25 ID3 frames into the output, and among them were
statements that are simply false about the file that was produced:

* ``AUDIBLE_DRM_TYPE=Adrm`` — declaring DRM on a DRM-free MP3;
* ``major_brand=isom``, ``minor_version=512``, ``compatible_brands=…M4A M4B`` —
  **MP4 container brands stamped onto an MPEG audio file**;
* ``AUDIBLE_ACR`` / ``AUDIBLE_ASIN`` / ``AUDIBLE_LOCALE`` — identifiers for the
  Audible product, not for this file;
* ``creation_time`` — the M4B's encode date;
* replaygain values computed for the AAC stream, invalid once re-encoded;
* AAC ``Encoding Params``, meaningless in an MP3.

Twelve of those frames were ``TXXX:`` freeform junk. So Preserve carries the
fields the Converter's own vocabulary can vouch for and drops the rest.

**Fields that are true but still dropped.** The real fixtures also carry
narrator, publisher, series, subtitle, copyright, comment, genre, year, language
and description. Those are accurate about the book, and they are *still* dropped,
because §15 locks the Converter's encode-time vocabulary to what
``act.media.metadata`` already supports. Widening it is a decision for a later plan,
not something this module may do quietly.

**The one tag nobody can remove.** ffmpeg stamps its own ``encoder`` / ``TSSE``
marker on everything it muxes. It appears even in Strip. It is the muxer
describing itself, not source metadata leaking, and it is left alone.

Pure: values in, values out. Nothing here probes a file, runs a process, touches
the filesystem or reads configuration. The source facts arrive already known.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import Enum

from act.media.metadata import ffmpeg_metadata_args
from act.features.m4b_converter import commands as m4b_commands
from act.media.m4b.source import BOOK_FIELDS, AttachedPicture, SourceTags


class MetadataMode(Enum):
    """The batch-wide metadata mode, frozen into a run."""

    PRESERVE = "preserve"
    REPLACE = "replace"
    STRIP = "strip"


#: What a *fragment* may inherit from the book it came from. ``title`` is absent
#: on purpose: a split output is not the book, so it must never claim the book's
#: title. Its own title and track are regenerated instead (§16).
FRAGMENT_INHERITED: tuple[str, ...] = ("artist", "album_artist", "album")


def _clean_overrides(values: Mapping | None, allowed: Sequence[str]) -> dict[str, str]:
    """Non-blank user values, restricted to the approved names."""
    if not values:
        return {}
    out: dict[str, str] = {}
    for name in allowed:
        raw = values.get(name)
        text = "" if raw is None else str(raw).strip()
        if text:
            out[name] = text
    return out


def whole_book_tags(
    mode: MetadataMode,
    *,
    source: SourceTags | None = None,
    replacement: Mapping | None = None,
    track: int | None = None,
) -> dict[str, object]:
    """The tags one whole-book output carries.

    Preserve starts from the source's approved fields and lets a non-blank user
    value override its own field. Replace starts from nothing, so a field the
    user left blank stays absent rather than falling back to the source. Strip
    writes nothing at all.
    """
    if mode is MetadataMode.STRIP:
        return {}

    tags: dict[str, object] = {}
    if mode is MetadataMode.PRESERVE and source is not None:
        tags.update(source.as_dict())
    tags.update(_clean_overrides(replacement, BOOK_FIELDS))
    if track is not None:
        tags["track"] = track
    return {name: value for name, value in tags.items() if value not in ("", None)}


def segment_tags(
    mode: MetadataMode,
    *,
    title: str,
    order: int,
    source: SourceTags | None = None,
    replacement: Mapping | None = None,
) -> dict[str, object]:
    """The tags one split output carries.

    A fragment inherits only book-level identity — artist, album artist, album —
    and regenerates the two fields that describe *it*: its own title and its
    structural position. Those two always win, which is Decision 47A's narrow
    exception: a Replace run may supply a whole-book title, and it must not
    become the segment's title.

    Strip regenerates nothing, deliberately unlike the other two modes.
    """
    if mode is MetadataMode.STRIP:
        return {}

    tags: dict[str, object] = {}
    if mode is MetadataMode.PRESERVE and source is not None:
        for name in FRAGMENT_INHERITED:
            tags[name] = getattr(source, name)
    tags.update(_clean_overrides(replacement, FRAGMENT_INHERITED))
    tags["title"] = title
    tags["track"] = order
    return {name: value for name, value in tags.items() if value not in ("", None)}


def retains_chapters(mode: MetadataMode, *, split: bool) -> bool:
    """Whether the source chapter map survives (Decision 6A).

    A whole-book output *is* the whole book and its timeline is unchanged, so the
    map still describes it accurately — under Replace as much as under Preserve,
    because replacing text does not invalidate navigation. A split output is a
    fragment and the book's map would describe something it is not.
    """
    if split:
        return False
    return mode is not MetadataMode.STRIP


def wants_artwork(mode: MetadataMode) -> bool:
    """Preserve and Replace keep the cover; Strip removes it (Decision 2)."""
    return mode is not MetadataMode.STRIP


def metadata_args(tags: Mapping, *, keep_chapters: bool,
                  chapter_titles: Sequence[str] = ()) -> list[str]:
    """Output-side arguments carrying a decided tag set.

    ``-map_metadata -1`` is unconditional and is what makes every cell an
    allowlist: nothing reaches the output unless it was named above. The
    ``-metadata`` pairs come from ``act.media.metadata.ffmpeg_metadata_args`` so the
    friendly-name-to-ffmpeg-key mapping exists in exactly one place.

    **Chapter titles have to be named too, and that is not obvious.**
    ``-map_metadata -1`` silences *chapter* metadata as well as global metadata,
    so ``-map_chapters 0`` on its own copies the boundaries and drops every
    title: v0.6.2 Plan 5 Phase 16 measured a real 7.3-hour Whole+Preserve output
    that kept all 17 timing spans to the millisecond and carried **zero** TIT2
    subframes, so a reader showed seventeen anonymous points. Removing the
    ``-map_metadata -1`` firewall does restore the titles, and was rejected: the
    same measurement showed it also leaking ``comment`` and ``genre`` past the
    §16 allowlist. So each retained title is written back explicitly, per output
    chapter, which keeps the firewall absolute and still lands the text.

    The titles arrive already frozen in the plan -- this asks the source nothing
    and re-probes nothing -- and an untitled source chapter is passed over rather
    than being given an invented name. ``-metadata:c:N`` names the *output*
    chapter, so it is independent of which input supplied the map; the Windows
    xHE route can strip ``-map_chapters`` from these args and still keep every
    title.
    """
    args = ["-map_metadata", "-1", "-map_chapters", "0" if keep_chapters else "-1"]
    args += ffmpeg_metadata_args(dict(tags))
    if keep_chapters:
        for index, title in enumerate(chapter_titles):
            # Built through the same shared mapping as every other tag and then
            # re-aimed at one chapter, rather than spelling ``title=`` again
            # here: this module deliberately holds no second friendly-name to
            # ffmpeg-key table, and ``test_the_shared_mapping_is_consumed_not_
            # reimplemented`` fails if one appears.
            pair = ffmpeg_metadata_args({"title": title})
            if pair:
                args += [f"-metadata:c:{index}", pair[1]]
    return args


@dataclass(frozen=True, slots=True)
class ConversionCommands:
    """The ffmpeg invocations one output needs, in order.

    Split Preserve/Replace on a source that has a cover need two: the audio pass
    cannot carry the artwork, because the cover frame sits at timestamp zero and
    the approved output-side ``-ss`` discards everything before the segment
    start. Every other case needs one.

    This is a command list, not a run plan — it owns no paths, no temp names and
    no lifecycle. Phase 11 must treat ``audio`` plus an optional ``artwork`` as a
    single transaction for one segment, including cleanup when the first
    succeeds and the second does not.
    """

    audio: tuple[str, ...]
    artwork: tuple[str, ...] | None = None

    @property
    def passes(self) -> tuple[tuple[str, ...], ...]:
        return (self.audio,) if self.artwork is None else (self.audio, self.artwork)

    @property
    def needs_artwork_pass(self) -> bool:
        return self.artwork is not None


def whole_book_commands(
    mode: MetadataMode,
    *,
    ffmpeg: str,
    source,
    destination: str,
    quality: int,
    tags: Mapping,
    decoder_args: Sequence[str] = (),
    picture: AttachedPicture | None = None,
    chapter_titles: Sequence[str] = (),
) -> ConversionCommands:
    """One whole-book output. Always a single pass.

    Artwork rides along in the same encode here — there is no seek to discard it.

    *chapter_titles* are the source's own, already frozen by the plan; they are
    written back explicitly because ``-map_metadata -1`` would otherwise strip
    them off the copied map. See :func:`metadata_args`.
    """
    keep = picture if wants_artwork(mode) else None
    argv = m4b_commands.whole_book_argv(
        ffmpeg=ffmpeg,
        source=source,
        destination=destination,
        quality=quality,
        decoder_args=decoder_args,
        output_args=metadata_args(tags,
                                  keep_chapters=retains_chapters(mode, split=False),
                                  chapter_titles=chapter_titles),
        attached_picture=None if keep is None else keep.stream_index,
    )
    return ConversionCommands(tuple(argv))


def segment_commands(
    mode: MetadataMode,
    *,
    ffmpeg: str,
    source,
    destination: str,
    quality: int,
    start: float,
    end: float,
    tags: Mapping,
    decoder_args: Sequence[str] = (),
    picture: AttachedPicture | None = None,
    staged: str | None = None,
) -> ConversionCommands:
    """One split output — one pass, or two when a cover has to be attached.

    *staged* is where the audio pass writes when a second pass will follow; the
    second reads it back and writes *destination*. Naming and placing that file
    belongs to the execution phase, so it is supplied rather than invented here.
    """
    keep = picture if wants_artwork(mode) else None
    first_target = destination if keep is None else staged
    if keep is not None and not first_target:
        raise ValueError("a staged path is required when an artwork pass will follow")

    audio = m4b_commands.segment_argv(
        ffmpeg=ffmpeg,
        source=source,
        destination=first_target,
        quality=quality,
        start=start,
        end=end,
        decoder_args=decoder_args,
        output_args=metadata_args(tags, keep_chapters=retains_chapters(mode, split=True)),
    )
    if keep is None:
        return ConversionCommands(tuple(audio))

    attach = m4b_commands.attach_artwork_argv(
        ffmpeg=ffmpeg,
        audio=first_target,
        artwork_source=source,
        artwork_stream=keep.stream_index,
        destination=destination,
    )
    return ConversionCommands(tuple(audio), tuple(attach))
