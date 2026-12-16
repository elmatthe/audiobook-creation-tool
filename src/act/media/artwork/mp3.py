"""MP3 artwork: what a selected image becomes in an ID3 tag.

Which image may be chosen, its bytes and its preview are :mod:`act.media.artwork.images`'s, the same for every container.
What is the MP3's own is the frame: **APIC** is exactly one front-cover frame carrying the intended artwork, and the
intended state *no artwork* leaves no APIC frame at all -- old artwork never survives either way.

Nothing here writes an MP3. :func:`apply_artwork` edits a mutagen ``ID3`` tag object; saving it to a staged copy is the
processing pipelines' job.
"""

from __future__ import annotations

from act.media.artwork.images import Artwork, ArtworkError

__all__ = ["apply_artwork", "FRONT_COVER"]

#: ID3 picture type 3, "Cover (front)".
FRONT_COVER = 3


def apply_artwork(tags, artwork: Artwork | None) -> None:
    """Make *tags* carry exactly the intended artwork: one front cover, or none.

    Every existing APIC frame is removed first, whatever its type or
    description, so the tag's artwork is precisely what this run intends.
    Edits the mutagen ``ID3`` object in place; saving it is the caller's.
    """
    from mutagen.id3 import APIC

    if artwork is not None and not isinstance(artwork, Artwork):
        raise ArtworkError(f"artwork must be an Artwork or None, got {type(artwork).__name__}")
    tags.delall("APIC")
    if artwork is None:
        return
    tags.add(APIC(encoding=3, mime=artwork.mime, type=FRONT_COVER, desc="Cover (front)",
                  data=artwork.data))
