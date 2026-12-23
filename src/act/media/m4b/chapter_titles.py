"""The chapter titles of an existing M4B: reading them, proving the structure around them, and rewriting them.

mutagen does not expose MP4/QuickTime chapter-track titles for editing, so chapter titles are edited with an ffmpeg
ffmetadata round-trip: dump the file's metadata (global tags + [CHAPTER] blocks with exact START/END), rewrite only the
chapter title= lines positionally, then re-mux with ``-c copy`` taking the audio + cover + global metadata from the
original file and the chapters from the edited dump. ``-c copy`` keeps the audio and chapter timestamps byte-stable --
only the title strings change. (Chosen over mutagen because mutagen cannot edit chapter titles; verified empirically
that timestamps and other metadata are preserved.)

Every step is an ffmpeg or ffprobe child, stopped by its run's Cancel: :class:`~act.core.cancellation.ConversionCancelled`
passes straight through and is never a failed read or a failed remux. (:mod:`act.media.m4b.chapters` is another thing: the
M4B Converter's pure model of a source's timeline.)
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from act.media.ffmpeg import utils as ffmpeg_utils
from act.media.metadata import ffmetadata_escape
from act.runtime.process import subprocess_utils as sp


def _ffprobe(path, *show: str) -> dict:
    """One ffprobe read of *path*. Its JSON is taken as bytes, so no title is ever decoded in the locale's code page."""
    return json.loads(sp.check_output([ffmpeg_utils.ffprobe_cmd(), "-v", "error", "-print_format", "json", *show,
                                       str(Path(path))]))


def _titles(chapters) -> list[str]:
    return [str(ch.get("tags", {}).get("title", "")) for ch in chapters]


def read_chapter_titles(path) -> list[str]:
    """Return the ordered list of chapter titles from an M4B.

    Each entry is the chapter's title (``""`` for an untitled chapter). The list
    length equals the file's chapter count.
    """
    return _titles(_ffprobe(path, "-show_chapters").get("chapters", []))


@dataclass(frozen=True)
class ChapterStructure:
    """What an M4B's chapters *are*, beyond their titles — the read-back that
    proves a chapter rewrite kept the structure it was told to keep.

    ``boundaries`` is one ``(start, end)`` pair per chapter in seconds, in the
    file's own order; ``titles`` is what :func:`read_chapter_titles` returns;
    ``track_samples`` is the sample count of the QuickTime chapter text track
    (the ``chap``-referenced track that Apple players navigate by), or ``None``
    when the file carries no such track (a Nero ``chpl``-only file, or no
    chapters at all).

    Why the sample count matters: ffprobe *merges* the ``chpl`` list and the
    text track by chapter id, so a text track that lost samples can still read
    back the right titles. On 2026-09-20 FFmpeg 9's mov muxer dropped every
    chapter sample longer than ~487 s from the text track it wrote (see
    :func:`apply_chapter_titles`), and the merged titles hid all but the
    displaced ones. Only the track's own sample count exposes that truncation.
    """

    boundaries: tuple[tuple[float, float], ...]
    titles: tuple[str, ...]
    track_samples: int | None

    @property
    def count(self) -> int:
        return len(self.boundaries)


def _chapter_track_samples(streams) -> int | None:
    """The sample count of the chapter text track among ffprobe's streams.

    The mov demuxer presents the ``chap``-referenced track as a ``data`` stream
    tagged ``text`` (older builds: a ``subtitle`` stream). Audio and video are
    never it. ``None`` when there is no such stream or ffprobe gave no count.

    A ``text``-tagged stream, when present, is authoritative and the only
    stream considered: if its own frame count cannot be read, that is the
    answer (``None``), never a fall-through to some other, unrelated data or
    subtitle stream's count. Substituting a different stream here would
    silently defeat the truncation check this authority exists for (see
    :class:`ChapterStructure`'s docstring) — an unreadable count on the real
    chapter track must surface as unreadable, not as some other track's
    number that happens to parse.
    """
    candidates = [s for s in streams if s.get("codec_type") in ("data", "subtitle")]
    preferred = [s for s in candidates
                if str(s.get("codec_tag_string", "")).strip() == "text"]
    for stream in (preferred or candidates):
        raw = stream.get("nb_frames")
        try:
            return int(raw)
        except (TypeError, ValueError):
            continue
    return None


def read_chapter_structure(path) -> ChapterStructure:
    """Read the chapter boundaries, titles and text-track sample count of an M4B
    in one ffprobe call. Read-only; raises when the file cannot be probed."""
    data = _ffprobe(path, "-show_chapters", "-show_streams")
    chapters = data.get("chapters", [])
    boundaries = [(float(ch.get("start_time", "nan")), float(ch.get("end_time", "nan")))
                  for ch in chapters]
    return ChapterStructure(boundaries=tuple(boundaries), titles=tuple(_titles(chapters)),
                            track_samples=_chapter_track_samples(data.get("streams", [])))


class ChapterRemuxError(RuntimeError):
    """The chapter-title remux reported an FFmpeg error while still exiting 0."""


#: The MOV/MP4 movie timescale the chapter-title remux pins. FFmpeg 9 changed the
#: mov muxer's ``-movie_timescale`` default from 1000 to 0 = *auto*: the least
#: common multiple of every mapped stream's timescale. With 44.1 kHz AAC beside
#: the cover-art video stream (1/90000) that is 4,410,000 ticks per second — and
#: the chapter text track inherits it, so any chapter longer than
#: INT_MAX / 4,410,000 ≈ 487 s becomes an "Application provided duration … is
#: invalid" sample the muxer drops while still exiting 0 (2026-09-20, six real
#: audiobooks: every hour-long chapter vanished from the text track and the
#: short survivors were re-keyed onto chapters 0..k-1). 1000 is what every
#: earlier FFmpeg wrote and what the sources themselves carry; at 1000 a single
#: chapter may be ~24 days long before the same limit applies.
CHAPTER_REMUX_MOVIE_TIMESCALE = "1000"


def _run_chapter_remux_step(argv, *, what: str) -> None:
    """Run one ``-loglevel error`` ffmpeg step of the chapter-title remux and
    refuse it when ffmpeg *reported* an error, whatever its exit status.

    ffmpeg exits 0 after the mov muxer drops a chapter sample it could not
    represent — it only *logs* the refusal. At ``-loglevel error`` the only
    thing ffmpeg can print is an error, so any stderr at all means the step did
    not do what it was told; treating it as success was how a truncated chapter
    track reached validation (2026-09-20). A non-zero exit still raises
    ``CalledProcessError`` exactly as before.

    The step runs through ``subprocess_utils.run_supervised`` (v0.7.2 Phase 6D,
    ACT72-033). Inside a worker's ``cancellable`` block (the Metadata Editor's
    attempt) a Cancel stops this very FFmpeg at once, and a Cancel already
    requested starts no further step; either way ``ConversionCancelled`` is
    raised, never ``CalledProcessError`` or ``ChapterRemuxError``, so a Cancel
    can never read as a failed remux. Outside such a block it runs to its end.
    """
    from subprocess import CalledProcessError

    argv = list(argv)
    result = sp.run_supervised(argv)
    if result.returncode != 0:
        raise CalledProcessError(result.returncode, argv, output=result.stdout,
                                 stderr=result.stderr)
    reported = (result.stderr or b"")
    if isinstance(reported, bytes):
        reported = reported.decode("utf-8", "replace")
    reported = reported.strip()
    if reported:
        raise ChapterRemuxError(f"ffmpeg reported an error while {what}: {reported}")


def apply_chapter_titles(path, new_titles) -> None:
    """Positionally overwrite chapter titles on the M4B at ``path`` (a COPY).

    ``new_titles[i]`` replaces chapter ``i``'s title. Rules:
      - entries past the file's chapter count are ignored;
      - a blank/empty entry leaves that chapter's title unchanged;
      - chapters, their count, order and timestamps, the audio, the cover art,
        and all global metadata are left untouched — only the title strings of
        the supplied positions change.

    Does nothing if ``new_titles`` is empty or every supplied entry is blank.
    Operate on a COPY only — never on an imported original.
    """
    import os
    import shutil
    import tempfile

    from mutagen.mp4 import MP4

    path = Path(path)
    if not any((t or "").strip() for t in new_titles):
        return

    # ffmpeg's mov muxer drops freeform iTunes atoms (e.g. the Audiobookshelf
    # ----:com.apple.iTunes:SERIES / SERIES-PART) on a -c copy re-mux, so snapshot
    # every freeform atom now and restore it with mutagen afterwards.
    _src = MP4(str(path))
    freeform = {
        k: list(v) for k, v in (_src.tags or {}).items() if k.startswith("----:")
    }

    work = Path(tempfile.mkdtemp(prefix="chaptitles_"))
    try:
        # 1) Dump the file's ffmetadata (global tags + [CHAPTER] blocks).
        meta_in = work / "in.ffmeta"
        _run_chapter_remux_step(
            [ffmpeg_utils.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error",
             "-y", "-i", str(path), "-f", "ffmetadata", str(meta_in)],
            what="reading the chapter list")
        lines = meta_in.read_text(encoding="utf-8").splitlines()

        # 2) Split into the global preamble + one list of lines per [CHAPTER].
        first = next((i for i, ln in enumerate(lines) if ln.strip() == "[CHAPTER]"), None)
        if first is None:
            return  # no chapters — nothing to do
        preamble = lines[:first]
        blocks: list[list[str]] = []
        cur: list[str] | None = None
        for ln in lines[first:]:
            if ln.strip() == "[CHAPTER]":
                if cur is not None:
                    blocks.append(cur)
                cur = []
            else:
                cur.append(ln)
        if cur is not None:
            blocks.append(cur)

        # 3) Apply the new titles positionally (skip blanks; only non-blank wins).
        changed = False
        for i, block in enumerate(blocks):
            if i >= len(new_titles):
                break
            nt = (new_titles[i] or "").strip()
            if not nt:
                continue
            block[:] = [b for b in block if not b.startswith("title=")]
            block.append("title=" + ffmetadata_escape(nt))
            changed = True
        if not changed:
            return

        # 4) Reassemble the edited ffmetadata.
        out_lines = list(preamble)
        for block in blocks:
            out_lines.append("[CHAPTER]")
            out_lines.extend(block)
        meta_out = work / "out.ffmeta"
        meta_out.write_text("\n".join(out_lines) + "\n", encoding="utf-8")

        # 5) Re-mux: take the audio and (optional) cover-art video from the file
        #    plus its global metadata, and a freshly built chapter track from the
        #    edited dump. We deliberately map only ``0:a`` + ``0:v?`` and NOT the
        #    file's existing chapter text/data stream — copying that stream makes
        #    the ipod/mov muxer reject it ("Tag text incompatible…"); -map_chapters
        #    rebuilds the chapter track instead. ``-c copy`` keeps audio + chapter
        #    timestamps byte-stable. A temp output beside the file keeps os.replace
        #    on the same filesystem (avoids cross-drive errors).
        #    ``-movie_timescale`` is pinned (see CHAPTER_REMUX_MOVIE_TIMESCALE):
        #    left to FFmpeg 9's *auto* default the chapter track inherits the lcm
        #    of the audio and cover-video timescales and every long chapter is
        #    dropped from it with exit status 0.
        tmp_out = path.with_name(path.stem + ".retitle.tmp" + path.suffix)
        try:
            _run_chapter_remux_step(
                [ffmpeg_utils.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y",
                 "-i", str(path), "-i", str(meta_out),
                 "-map", "0:a", "-map", "0:v?", "-map_metadata", "0", "-map_chapters", "1",
                 "-c", "copy", "-movie_timescale", CHAPTER_REMUX_MOVIE_TIMESCALE,
                 str(tmp_out)],
                what="rebuilding the chapter track")
        except Exception:
            # The copy under ``path`` is untouched until os.replace below; a
            # refused remux leaves no half-written sibling behind either, nor
            # does a cancelled one (``ConversionCancelled`` is an Exception, and
            # the stopped FFmpeg has been waited for, so its file is closed).
            try:
                tmp_out.unlink()
            except OSError:
                pass
            raise
        os.replace(tmp_out, path)

        # Restore the freeform atoms the re-mux dropped.
        if freeform:
            dst = MP4(str(path))
            if dst.tags is None:
                dst.add_tags()
            for key, value in freeform.items():
                dst.tags[key] = value
            dst.save()
    finally:
        shutil.rmtree(work, ignore_errors=True)
