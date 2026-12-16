"""The book-level text fields the audio tools write through FFmpeg, and how their values are spelled.

``m4b_maker`` embeds metadata in an ffmetadata file it hands to ffmpeg; ``m4b_converter`` passes ``-metadata`` flags on
the ffmpeg command line. Both need the *same* set of fields written the *same* way, so the field list, the key names and
the ffmetadata escape live in one place here (:func:`ffmpeg_metadata_args`, :func:`ffmetadata_header_lines`,
:func:`ffmetadata_escape`).

Pure: values in, values out. Nothing here opens a file, starts a process or imports a media library. What an existing
M4B carries is read and edited by :mod:`act.media.m4b.tags` and :mod:`act.media.m4b.chapter_titles` (v0.9.0 P05-E; all
three were this module).
"""

from __future__ import annotations

from typing import Any

# Canonical text fields shared by both M4B tools, in the order they are written.
# These keys are the friendly names callers use; the values are the matching
# ffmpeg metadata key (ffmpeg uses the same spellings on the CLI and in an
# ffmetadata file).
_FFMPEG_TEXT_FIELDS = ("title", "artist", "album_artist", "album")


def clean_text(value: Any) -> str:
    """Return ``value`` as a stripped string, or ``""`` for None/blank."""
    if value is None:
        return ""
    return str(value).strip()


def ffmpeg_metadata_args(tags: dict) -> list[str]:
    """Build ``-metadata key=value`` ffmpeg CLI args from a friendly tag dict.

    Only non-empty fields are emitted. Recognises the four shared text fields
    plus an optional integer ``track``. Order is stable so callers (and tests)
    get deterministic command lines.
    """
    args: list[str] = []
    for key in _FFMPEG_TEXT_FIELDS:
        val = clean_text(tags.get(key))
        if val:
            args += ["-metadata", f"{key}={val}"]
    track = tags.get("track")
    if track not in (None, ""):
        args += ["-metadata", f"track={track}"]
    return args


def ffmetadata_header_lines(tags: dict) -> list[str]:
    """Build the global-metadata lines for an ffmetadata file.

    Returns ``key=value`` lines for the non-empty shared text fields (no
    ``;FFMETADATA1`` header, no chapters — the caller owns the file layout).
    """
    lines: list[str] = []
    for key in _FFMPEG_TEXT_FIELDS:
        val = clean_text(tags.get(key))
        if val:
            # ``=``, ``;``, ``#``, a backslash and a newline are ffmetadata
            # syntax: unescaped, FFmpeg truncates or mangles the value
            # (v0.6.4 Phase 11 finding -- "Harry Potter #1" lost its number).
            lines.append(f"{key}={ffmetadata_escape(val)}")
    return lines


def ffmetadata_escape(value: str) -> str:
    """Escape *value* for an ffmetadata file (``=``, ``;``, ``#``, backslash, newline).

    The one escape, for every ffmetadata writer: the Maker's chapter/tag file, the Edge command line's, and the
    chapter-title remux.
    """
    out = []
    for ch in value:
        if ch in "=;#\\" or ch == "\n":
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)
