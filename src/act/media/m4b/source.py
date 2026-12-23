"""What one M4B source says about itself: the tags and the cover its streams declare.

Facts, not rules. :mod:`act.media.m4b.probe` reports a source in these types, and whoever converts it decides what to do
with them; the M4B Converter's decisions (its metadata modes, what a split fragment inherits, the command lines) are
:mod:`act.features.m4b_converter.metadata`'s. They were one module until v0.9.0 P05-E, which left shared media code
importing a feature.

Pure: ffprobe's already-read descriptors in, values out. Nothing here probes a file, runs a process or touches the
filesystem.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

#: The book-level text fields a source report carries, and so the only ones a conversion can carry over. Deliberately the
#: same names ``act.media.metadata.ffmpeg_metadata_args`` understands, so there is exactly one field-name-to-ffmpeg-key
#: mapping in the repository. Written out, not borrowed: widening that mapping must not quietly widen what is carried.
BOOK_FIELDS: tuple[str, ...] = ("title", "artist", "album_artist", "album")


@dataclass(frozen=True, slots=True)
class SourceTags:
    """The compatible subset of one source's metadata, already read.

    Only the approved vocabulary is representable here, which is the point: an
    atom this class cannot hold is an atom the Converter cannot accidentally
    write. ``track`` is a bare number — a source ``3/9`` contributes ``3`` and
    the total is discarded, because a total describes a set rather than this
    file.
    """

    title: str = ""
    artist: str = ""
    album_artist: str = ""
    album: str = ""
    track: int | None = None

    def as_dict(self) -> dict[str, object]:
        values: dict[str, object] = {name: getattr(self, name) for name in BOOK_FIELDS}
        if self.track is not None:
            values["track"] = self.track
        return values


@dataclass(frozen=True, slots=True)
class AttachedPicture:
    """One positively identified embedded cover.

    ``stream_index`` is the **absolute** ffprobe stream index, not a
    ``v:``-relative one. That matters: a source can carry ordinary video ahead of
    its cover, and ``-map 0:v:0`` would then select the wrong stream.
    """

    stream_index: int
    codec_name: str = ""


class ArtworkSelectionError(Exception):
    """A source carries more than one embedded cover, so the choice is ambiguous.

    Follows the repository's existing error shape: ``message`` is written for a
    person and ``detail`` keeps the technical remainder for a log or a later
    preflight Details pane.

    **Why this is not simply ``None``.** ``None`` means *this book has no cover*,
    which is an ordinary, valid state that Preserve and Replace handle by
    attaching nothing. Several covers is the opposite situation — artwork exists
    and something must be kept — and collapsing the two would silently discard a
    cover the user has. They are different facts and must stay different.

    **Why no cover is picked.** Preferring the lowest index, the first, the
    largest, or JPEG over PNG would all be inventions: §17 requires artwork to be
    positively identified, and none of the real fixtures inspected during Phase 6
    carried more than one attached picture, so there is no evidence to derive a
    rule from. Guessing here would quietly put the wrong picture on a book. The
    rule stays unwritten until it is decided as product, and until then this
    fails closed.
    """

    def __init__(self, candidates: Sequence[AttachedPicture]):
        #: Sorted for a stable diagnostic only. This ordering is never a
        #: preference — nothing selects from it.
        self.candidates: tuple[AttachedPicture, ...] = tuple(
            sorted(candidates, key=lambda picture: picture.stream_index)
        )
        self.message = (
            "This file contains more than one embedded cover, so there is no "
            "single correct one to keep."
        )
        self.detail = "attached-picture streams: " + ", ".join(
            f"#{picture.stream_index} {picture.codec_name or 'unknown'}"
            for picture in self.candidates
        )
        super().__init__(self.message)


def attached_pictures(streams: Sequence[Mapping]) -> tuple[AttachedPicture, ...]:
    """Every stream positively identified as an embedded cover, in stream order.

    Selection is by **disposition** — ``attached_pic`` must be truthy. Being a
    video stream is not enough, and neither is being the first one: an ordinary
    video track is not artwork, and mapping it would put a moving picture where a
    cover belongs.

    Reads the descriptors and copies out of them; the caller's stream mappings
    are never modified.
    """
    found: list[AttachedPicture] = []
    for stream in streams:
        if stream.get("codec_type") != "video":
            continue
        if not (stream.get("disposition") or {}).get("attached_pic"):
            continue
        found.append(
            AttachedPicture(int(stream["index"]), str(stream.get("codec_name") or ""))
        )
    return tuple(sorted(found, key=lambda picture: picture.stream_index))


def select_attached_picture(streams: Sequence[Mapping]) -> AttachedPicture | None:
    """The one cover among already-probed streams.

    Three outcomes, and they are deliberately distinct:

    * **no attached picture** → ``None``. A book without a cover is valid and
      must not fail; Preserve and Replace simply attach nothing.
    * **exactly one** → that :class:`AttachedPicture`, identified by its absolute
      ffprobe stream index.
    * **more than one** → :class:`ArtworkSelectionError`. See that class for why
      nothing is guessed.
    """
    found = attached_pictures(streams)
    if not found:
        return None
    if len(found) > 1:
        raise ArtworkSelectionError(found)
    return found[0]
