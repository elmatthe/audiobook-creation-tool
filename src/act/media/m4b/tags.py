"""An existing M4B's tags, read and edited in place with mutagen. The audio is never re-encoded.

ffmpeg writes tags when it encodes (:mod:`act.media.metadata`), but editing a finished M4B (the M4B Metadata Editor, and
the series tags ffmpeg cannot write) needs mutagen. :func:`read_m4b_tags` / :func:`write_m4b_tags` are that canonical
read/write pair. ``write_m4b_tags`` only touches the keys you pass, leaving every other tag in the file intact. Which
picture a file carries is :mod:`act.media.artwork.m4b`'s; only whether there is one is read here.

Series tags (Briefing §6): the canonical write target is the freeform pair
``----:com.apple.iTunes:SERIES`` / ``----:com.apple.iTunes:SERIES-PART`` (UTF-8
bytes), which Audiobookshelf's ffprobe scanner exposes as ``series`` /
``series-part``. Whenever a numeric series part is written, :func:`write_m4b_tags`
ALSO sets the native track atom ``trkn`` (so Windows Explorer's ``#`` column and
generic players show the number) and the native movement atoms ``©mvn`` /
``©mvi`` / ``©mvc`` (a belt-and-suspenders fallback so grouping does not depend on
a single namespace being honoured). :func:`clear_series_numbering` strips all of
these surfaces again for a deterministic re-tag.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from act.media.metadata import clean_text


# Freeform MP4 atoms read by Audiobookshelf's ffprobe-based scanner (Briefing §6).
# These are the canonical atoms we *write* to; on read we accept them first, then
# any other vendor's freeform series atom, then the native movement atoms (below).
SERIES_ATOM = "----:com.apple.iTunes:SERIES"
SERIES_PART_ATOM = "----:com.apple.iTunes:SERIES-PART"

# Native MP4 "movement" atoms (the iTunes ©-prefixed atoms mutagen supports:
# ©mvn = movement name [text], ©mvi = movement index [int], ©mvc = movement count
# [int]). Audiobookshelf reads these as a series fallback and generic players show
# them, so write_m4b_tags writes them ALONGSIDE the canonical freeform atoms
# whenever a numeric series part is supplied (belt-and-suspenders); the read path
# also accepts ©mvn / ©mvi as a series source.
MOVEMENT_NAME_ATOM = "\xa9mvn"
MOVEMENT_INDEX_ATOM = "\xa9mvi"
MOVEMENT_COUNT_ATOM = "\xa9mvc"

# Legacy / non-canonical movement spellings some third-party taggers emit. We do
# not write these, but clear_series_numbering strips them too so a re-tag is
# deterministic regardless of tagger origin.
LEGACY_MOVEMENT_ATOMS = ("mvnm", "mvin", "mvc")

# Album / grouping atoms. Real tagger output (e.g. tone / "Chapter and Verse"
# rips of the Trials of Apollo books) stores the *series name* in the album (and
# grouping) and the book's position only in the track number — carrying no SERIES
# or movement atom at all. We use the album as an *album-implied* series name and
# the grouping as an extra gate when deciding a track number looks series-like.
ALBUM_ATOM = "\xa9alb"
GROUPING_ATOM = "\xa9grp"

# Native MP4 track atom (``[(number, total)]``). Used as the lowest-priority,
# *implied* series-part source: surfaced only when it looks series-like (see
# _resolve_series) and never written (writes stay canonical freeform).
TRACK_ATOM = "trkn"

# Freeform-atom suffixes (the segment after the last ':') that hold a series name
# or part on real files. Audible rips tagged with Libation/tone, for example, use
# the ``----:com.pilabor.tone:SERIES`` / ``:PART`` namespace rather than Apple's.
_SERIES_NAME_SUFFIXES = ("SERIES",)
_SERIES_PART_SUFFIXES = ("SERIES-PART", "PART")

# Mapping of friendly tag name -> native MP4 atom, for mutagen read/write.
# The first four are also the ffmpeg-shared fields; the rest (comment, genre,
# year) are extra text fields the Phase 6 Metadata Editor edits after the fact.
_MP4_TEXT_ATOMS = {
    "title": "\xa9nam",
    "artist": "\xa9ART",
    "album_artist": "aART",
    "album": "\xa9alb",
    "comment": "\xa9cmt",
    "genre": "\xa9gen",
    "year": "\xa9day",
}


def _decode_atom_value(raw: Any) -> str:
    """Decode one raw MP4 atom value to a stripped string.

    Handles freeform ``bytes`` / ``MP4FreeForm`` (UTF-8), plain ``str`` text atoms,
    and ``int`` values (e.g. a movement index). Returns ``""`` for None/blank.
    """
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", "replace").strip()
    return str(raw).strip()


def _freeform_namespace(key: str) -> str:
    """Return a freeform atom's ``mean`` namespace segment, e.g.
    ``com.pilabor.tone`` from ``----:com.pilabor.tone:SERIES`` (``""`` if absent)."""
    parts = key.split(":")
    return parts[1] if len(parts) >= 3 else ""


def _movement_index(mp4tags) -> int | None:
    """Parse the native movement index (``©mvi``) to an int, or ``None``.

    Handles the ``int`` / ``[int]`` / ``[(idx, total)]`` shapes mutagen may hand
    back for the movement-index atom.
    """
    mvals = mp4tags.get(MOVEMENT_INDEX_ATOM) if mp4tags else None
    if not mvals:
        return None
    raw = mvals[0]
    if isinstance(raw, (list, tuple)):
        raw = raw[0] if raw else None
    try:
        return int(raw)
    except (ValueError, TypeError):
        return None


def _track_number(mp4tags) -> tuple[int | None, int | None]:
    """Return ``(track_number, track_total)`` ints from the ``trkn`` atom.

    Either element is ``None`` if absent or unparseable. ``trkn`` is stored as
    ``[(number, total)]`` on MP4, but we tolerate a bare int just in case.
    """
    tvals = mp4tags.get(TRACK_ATOM) if mp4tags else None
    if not tvals:
        return None, None
    raw = tvals[0]
    num = total = None
    if isinstance(raw, (list, tuple)):
        if len(raw) >= 1:
            num = raw[0]
        if len(raw) >= 2:
            total = raw[1]
    else:
        num = raw

    def _int(x):
        try:
            return int(x)
        except (ValueError, TypeError):
            return None

    return _int(num), _int(total)


def _resolve_series(mp4tags) -> dict:
    """Resolve the series name/part from every source Audiobookshelf might use.

    Name and part are resolved on **independent** tracks — a part found without a
    name (or vice-versa) is still returned; part is never gated on name.

    Series **name** priority:
      1. a freeform ``…:SERIES`` atom (canonical ``----:com.apple.iTunes:SERIES``
         first, then any other vendor namespace, e.g. ``----:com.pilabor.tone:SERIES``);
      2. the native movement name atom ``©mvn``;
      3. *album-implied* — if no name was found but a part was, and the file has an
         album, the album is used as the series name (Audiobookshelf groups
         part-only books by their album). This is flagged ``"album-implied"`` so the
         write path never silently persists it.

    Series **part** priority:
      1. a freeform ``…:SERIES-PART`` / ``…:PART`` atom (any namespace);
      2. the native movement index atom ``©mvi``;
      3. *track-implied* — the track number (``trkn``), surfaced ONLY when it looks
         series-like (the track total > 1, or an album/grouping name is present) so
         an incidental track number on a standalone book is not turned into a fake
         part. Flagged ``"track-implied"`` and, like album-implied, never written.

    Returns a dict carrying ``series`` / ``series_part`` **only when found**
    (non-empty), plus the always-present provenance keys ``series_source`` /
    ``series_part_source`` (``"freeform:<ns>"`` | ``"movement"`` | ``"album-implied"``
    | ``"track-implied"`` | ``None``) and ``series_atom`` / ``series_part_atom`` (the
    exact atom key the value came from, or ``None`` for an implied value) so the GUI
    can show the user what is really on the file.
    """
    out: dict[str, Any] = {
        "series_source": None,
        "series_part_source": None,
        "series_atom": None,
        "series_part_atom": None,
    }
    if not mp4tags:
        return out

    freeform = [k for k in mp4tags.keys() if k.startswith("----:")]

    def _val(key) -> str:
        vals = mp4tags.get(key)
        return _decode_atom_value(vals[0]) if vals else ""

    def _find_freeform(suffixes):
        """First non-empty freeform atom matching ``suffixes`` (canonical first)."""
        for suf in suffixes:
            canonical = f"----:com.apple.iTunes:{suf}"
            if canonical in mp4tags:
                v = _val(canonical)
                if v:
                    return canonical, v
            for key in freeform:
                if key.rsplit(":", 1)[-1].upper() == suf:
                    v = _val(key)
                    if v:
                        return key, v
        return None, ""

    # --- series name: freeform …SERIES -> ©mvn (album-implied handled below) ---
    atom, val = _find_freeform(_SERIES_NAME_SUFFIXES)
    if val:
        out["series"] = val
        out["series_atom"] = atom
        out["series_source"] = f"freeform:{_freeform_namespace(atom)}"
    else:
        mv = _val(MOVEMENT_NAME_ATOM)
        if mv:
            out["series"] = mv
            out["series_atom"] = MOVEMENT_NAME_ATOM
            out["series_source"] = "movement"

    # --- series part: freeform …SERIES-PART/…PART -> mvin -> trkn (implied) ---
    atom, val = _find_freeform(_SERIES_PART_SUFFIXES)
    if val:
        out["series_part"] = val
        out["series_part_atom"] = atom
        out["series_part_source"] = f"freeform:{_freeform_namespace(atom)}"
    else:
        mv_idx = _movement_index(mp4tags)
        if mv_idx is not None:
            out["series_part"] = str(mv_idx)
            out["series_part_atom"] = MOVEMENT_INDEX_ATOM
            out["series_part_source"] = "movement"
        else:
            tnum, ttotal = _track_number(mp4tags)
            if tnum:  # non-zero track number
                album = _val(ALBUM_ATOM) or _val(GROUPING_ATOM)
                series_like = (ttotal is not None and ttotal > 1) or bool(album)
                if series_like:
                    out["series_part"] = str(tnum)
                    out["series_part_atom"] = TRACK_ATOM
                    out["series_part_source"] = "track-implied"

    # --- album-implied name: a part with no real name, but an album to group by ---
    if not out.get("series") and out.get("series_part"):
        album = _val(ALBUM_ATOM)
        if album:
            out["series"] = album
            out["series_atom"] = None
            out["series_source"] = "album-implied"

    return out


def _strip_conflicting_series_atoms(mp4tags, suffixes, movement_atom) -> None:
    """Remove freeform/movement atoms that would shadow a freshly written series.

    ffprobe (and so Audiobookshelf) surface a freeform atom under the segment after
    its last ``:`` — so a leftover ``----:com.pilabor.tone:SERIES`` would keep
    shadowing a value we write to ``----:com.apple.iTunes:SERIES`` (they both
    surface as ``SERIES``). When the user actually writes a series value we delete
    every freeform atom whose suffix is in ``suffixes`` (the canonical one is
    re-added by the caller) and the native movement atom, so the write is
    authoritative and the old value cannot win. Only ever called when writing a
    non-empty value — a blank field never reaches here (preserve-by-default).
    """
    if not mp4tags:
        return
    for key in list(mp4tags.keys()):
        if key.startswith("----:") and key.rsplit(":", 1)[-1].upper() in suffixes:
            del mp4tags[key]
    if movement_atom and movement_atom in mp4tags:
        del mp4tags[movement_atom]


def read_m4b_tags(path) -> dict:
    """Read tags from an M4B/MP4 file into a friendly dict.

    Returns keys ``title``, ``artist``, ``album_artist``, ``album``, ``comment``,
    ``genre``, ``year`` (strings), ``track`` (int track number, if present),
    ``series`` / ``series_part`` (strings — resolved independently; name from a
    freeform ``…SERIES`` atom → ``©mvn`` → the album (album-implied); part from a
    freeform ``…SERIES-PART``/``…PART`` atom → ``©mvi`` → the track number
    (track-implied, gated); present only when found), and ``has_cover`` (bool,
    always present). Always includes the series provenance keys ``series_source`` /
    ``series_part_source`` (``"freeform:<ns>"`` | ``"movement"`` | ``"album-implied"``
    | ``"track-implied"`` | ``None``) and ``series_atom`` / ``series_part_atom`` (the
    exact source atom, or ``None`` for an implied value). An ``"album-implied"`` name
    and a ``"track-implied"`` part are display-only and must never be written back.
    Missing text tags are simply absent from the returned dict.
    """
    from mutagen.mp4 import MP4

    mp4 = MP4(str(Path(path)))
    out: dict[str, Any] = {}

    for friendly, atom in _MP4_TEXT_ATOMS.items():
        vals = mp4.tags.get(atom) if mp4.tags else None
        if vals:
            out[friendly] = str(vals[0])

    if mp4.tags:
        trkn = mp4.tags.get("trkn")
        if trkn:
            num = trkn[0][0] if isinstance(trkn[0], tuple) else trkn[0]
            if num:
                out["track"] = int(num)

    # Series can live in several atoms on real files; resolve from all of them.
    out.update(_resolve_series(mp4.tags))
    out["has_cover"] = bool(mp4.tags and mp4.tags.get("covr"))
    return out


def write_m4b_tags(path, tags: dict, total: int | None = None) -> None:
    """Write/update the given tags on an M4B/MP4 file, preserving all others.

    Only keys present in ``tags`` are touched. Recognised keys: ``title``,
    ``artist``, ``album_artist``, ``album``, ``comment``, ``genre``, ``year``
    (text), ``track`` (int), and ``series`` / ``series_part`` (written as the
    freeform Audiobookshelf atoms, UTF-8 bytes). A text/series key whose value
    is empty/None clears that tag. The cover is ``artwork.m4b.embed_cover``'s.

    Writing a non-empty ``series`` / ``series_part`` also strips any *other*
    vendor freeform atom (e.g. ``----:com.pilabor.tone:SERIES``) or movement atom
    that ffprobe/Audiobookshelf would surface under the same name, so the new
    value is authoritative rather than shadowed by a leftover atom. A blank series
    field is never written, so this never disturbs an existing tag (preserve-by-default).

    When a numeric ``series_part`` is written this ADDITIONALLY sets the native
    track atom ``trkn`` = ``(part, total)`` (so Windows Explorer's ``#`` column
    and generic players show the number) and the native movement atoms ``©mvn``
    (series name, if given) / ``©mvi`` (part) / ``©mvc`` (``total``, when known).
    ``total`` is the size of the batch this part belongs to; pass it from the
    caller (the editor passes ``len(files)``). When ``total`` is ``None``/0 the
    track total is written as 0 and ``©mvc`` is omitted, so ``#`` still shows the
    number. These native atoms are written *after* the conflicting-atom strip, so
    they are never removed by it.
    """
    from mutagen.mp4 import MP4

    mp4 = MP4(str(Path(path)))
    if mp4.tags is None:
        mp4.add_tags()

    for friendly, atom in _MP4_TEXT_ATOMS.items():
        if friendly in tags:
            val = clean_text(tags[friendly])
            if val:
                mp4.tags[atom] = [val]
            elif atom in mp4.tags:
                del mp4.tags[atom]

    if "track" in tags:
        track = tags["track"]
        if track in (None, ""):
            if "trkn" in mp4.tags:
                del mp4.tags["trkn"]
        else:
            mp4.tags["trkn"] = [(int(track), 0)]

    for friendly, atom, suffixes, movement_atom in (
        ("series", SERIES_ATOM, _SERIES_NAME_SUFFIXES, MOVEMENT_NAME_ATOM),
        ("series_part", SERIES_PART_ATOM, _SERIES_PART_SUFFIXES, MOVEMENT_INDEX_ATOM),
    ):
        if friendly in tags:
            val = clean_text(tags[friendly])
            if val:
                # Drop any vendor freeform atom (e.g. ----:com.pilabor.tone:SERIES)
                # or movement atom that surfaces under the same ffprobe/ABS name,
                # then write our canonical atom — otherwise the old value shadows
                # the new one and the overwrite silently fails to take effect.
                _strip_conflicting_series_atoms(mp4.tags, suffixes, movement_atom)
                mp4.tags[atom] = [val.encode("utf-8")]
            elif atom in mp4.tags:
                del mp4.tags[atom]

    # Native track + movement atoms (RC1/RC2). When a numeric series part is
    # written, ALSO populate the native ``trkn`` (Explorer's # column / generic
    # players) and the native movement atoms ``©mvn``/``©mvi``/``©mvc`` so
    # Audiobookshelf groups regardless of which mapping its scanner honours. This
    # runs AFTER _strip_conflicting_series_atoms (which removed any stale ©mvn/©mvi
    # for the keys being written), so the values written here are authoritative.
    if "series_part" in tags:
        part_raw = clean_text(tags["series_part"])
        if part_raw:
            try:
                part_int = int(part_raw)
            except ValueError:
                part_int = None
            if part_int is not None:
                try:
                    total_int = int(total) if total not in (None, "") else 0
                except (TypeError, ValueError):
                    total_int = 0
                mp4.tags[TRACK_ATOM] = [(part_int, total_int)]
                mp4.tags[MOVEMENT_INDEX_ATOM] = [part_int]
                if total_int > 0:
                    mp4.tags[MOVEMENT_COUNT_ATOM] = [total_int]
                elif MOVEMENT_COUNT_ATOM in mp4.tags:
                    del mp4.tags[MOVEMENT_COUNT_ATOM]
                name_raw = clean_text(tags["series"]) if "series" in tags else ""
                if name_raw:
                    mp4.tags[MOVEMENT_NAME_ATOM] = [name_raw]

    mp4.save()


def clear_metadata_keep_chapters(path) -> None:
    """Remove every standard + freeform iTunes metadata atom from an M4B while
    PRESERVING chapter markers, their titles, and any bookmark structure.

    Use this on a COPY only — never on an imported original (the Metadata Editor
    copies first, per Phase B).

    Implementation (verified empirically against a real multi-chapter M4B):
      - Chapter data in MP4/M4B lives in a dedicated chapter *track* (a ``trak``
        in ``moov``, referenced by a ``chap`` track reference), NOT in the
        ``ilst`` metadata atoms that ``mutagen.mp4.MP4Tags`` exposes. Clearing
        every ``MP4Tags`` key (title/artist/album/year/genre/comment/cover art,
        the freeform ``----:com.apple.iTunes:SERIES``/``SERIES-PART`` atoms, and
        anything else in ``ilst``) therefore leaves the chapter track — and so
        the chapter count, titles, and timestamps — untouched.
      - We delete keys individually (rather than rely on a full container
        rewrite) so no chapter track is ever dropped. mutagen's ``save`` only
        rewrites the ``ilst``/``udta`` metadata, not the chapter ``trak``.
    """
    from mutagen.mp4 import MP4

    mp4 = MP4(str(Path(path)))
    if mp4.tags:
        for key in list(mp4.tags.keys()):
            del mp4.tags[key]
        mp4.save()


def clear_series_numbering(path, *, keep_series_name: bool = False) -> None:
    """Remove every series / sequence / track numbering atom across all known
    surfaces, leaving all other tags and chapters intact — a deterministic
    baseline before re-tagging a set.

    Strips: the native track atom ``trkn``; the native movement atoms
    ``©mvn`` / ``©mvi`` / ``©mvc`` (and the legacy spellings other taggers emit);
    and every freeform ``----:…`` atom whose final segment names a SERIES or PART
    in any vendor namespace (Apple, tone, etc.). Chapter markers, titles,
    timestamps, cover art, and all other metadata are left untouched — we delete
    individual ``ilst`` keys, never the chapter ``trak`` (same guarantee as
    :func:`clear_metadata_keep_chapters`). Operate on a COPY only — never on an
    imported original (the Metadata Editor copies first).

    With ``keep_series_name=True`` (v0.6.4) the *name* surfaces survive — the
    movement name ``©mvn`` / ``mvnm`` and any freeform atom whose final segment
    is exactly a series-name suffix (``…:SERIES``) — so only the numbering goes
    (``trkn``, movement index/count, ``…:PART`` / ``…:SERIES-PART``). The
    default is unchanged.
    """
    from mutagen.mp4 import MP4

    mp4 = MP4(str(Path(path)))
    if not mp4.tags:
        return
    name_atoms = {MOVEMENT_NAME_ATOM, "mvnm"} if keep_series_name else set()
    # Native + legacy movement/track atoms.
    for key in (TRACK_ATOM, MOVEMENT_NAME_ATOM, MOVEMENT_INDEX_ATOM,
                MOVEMENT_COUNT_ATOM, *LEGACY_MOVEMENT_ATOMS):
        if key not in name_atoms:
            mp4.tags.pop(key, None)
    # Freeform series/part atoms across every vendor namespace.
    for key in list(mp4.tags.keys()):
        if key.startswith("----:"):
            suffix = key.rsplit(":", 1)[-1].upper()
            if keep_series_name and suffix in _SERIES_NAME_SUFFIXES:
                continue
            if "SERIES" in suffix or "PART" in suffix:
                mp4.tags.pop(key, None)
    mp4.save()
