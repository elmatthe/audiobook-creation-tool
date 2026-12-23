"""The M4B Metadata Editor per-Book engine — v0.6.4 Phase 9.

``m4b/metadata/m4b_metadata_processing.py`` executes one frozen Editor ``BookPlan``:
copy the source to **private staging**, perform the frozen action there through
the shared ``metadata`` authorities (Save writes only the frozen intent; Clear
All clears everything, keeps chapters and reapplies only the frozen intent;
Remove Series Numbering strips numbering and keeps the Series Name), apply the
positional chapter edits and the explicit cover through ``m4b_artwork``,
validate the finished copy, and publish it atomically. A failure at any step
publishes nothing; the source is never written; the audio is never re-encoded.

Media are the Phase 7 fixtures: a six-second AAC container with two chapters
and a cover, tagged through the shared writer; vendor atoms via mutagen.
"""

from __future__ import annotations

import ast
import hashlib
import shutil
import subprocess
from pathlib import Path, PurePath

import pytest

from act.media.ffmpeg import utils as ffmpeg_utils
from act.media.m4b import tags as m4b_tags
from act.media.m4b import chapter_titles as m4b_chapter_titles
from act.core import output_paths
from act.core.book_workspace import SharedMetadata, WorkspaceSnapshot, set_shared_metadata
from act.core.cancellation import ConversionCancelled
from act.core.importing.importing import (
    IdFactory, ImportOptions, ImportedFile, ImportedFileSnapshot, ImportRoot, Revision,
)

from act.media.artwork import m4b as m4b_artwork
from act.features.m4b_metadata import plan as mp
from act.features.m4b_metadata import processing as proc
from act.features.m4b_metadata import workflow as wf
from act.features.m4b_metadata.plan import EditorAction, EditorRunOptions
from act.features.m4b_metadata.processing import BookOutcome, ProcessingError
from act.features.m4b_metadata.workflow import ObservationStore

from test_importing import make_config
from test_m4b_chapter_remux_timescale import (
    LEADING_SHORT_CHAPTERS, LONG_CHAPTERS, build_chaptered_m4b, legacy_remux, structure_of,
)
from test_m4b_metadata_workflow import _META, _ff, m4b, require_ffmpeg, vendor_series

REPO_ROOT = Path(__file__).resolve().parents[3]
UNIVERSAL = REPO_ROOT / "src"
MODULE = UNIVERSAL / "act/features/m4b_metadata/processing.py"

_IDS = IdFactory("ex-")


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def container(tmp_path_factory) -> Path:
    require_ffmpeg()
    work = tmp_path_factory.mktemp("editor-engine")
    meta = work / "meta.txt"
    meta.write_text(_META, encoding="utf-8")
    _ff("-f", "lavfi", "-i", "sine=frequency=440:duration=6", "-c:a", "aac", "-b:a", "48k",
        str(work / "audio.m4a"))
    _ff("-f", "lavfi", "-i", "color=c=red:s=32x32:d=1", "-frames:v", "1", str(work / "c.jpg"))
    target = work / "base.m4b"
    _ff("-i", str(work / "audio.m4a"), "-i", str(work / "c.jpg"), "-i", str(meta),
        "-map", "0:a", "-map", "1:v", "-map_metadata", "2", "-map_chapters", "2",
        "-c:a", "copy", "-c:v", "copy", "-disposition:v:0", "attached_pic", str(target))
    return target


@pytest.fixture(scope="module")
def long_container(tmp_path_factory) -> Path:
    """The 2026-09-20 shape: a cover-art video stream and a ten-minute chapter
    between two short ones, written at the movie timescale real sources carry."""
    work = tmp_path_factory.mktemp("editor-long-chapters")
    return build_chaptered_m4b(work, work / "long.m4b", LONG_CHAPTERS)


@pytest.fixture(scope="module")
def leading_short_container(tmp_path_factory) -> Path:
    """The shape a titles-only validation could not see: the short chapter leads."""
    work = tmp_path_factory.mktemp("editor-leading-short")
    return build_chaptered_m4b(work, work / "leading.m4b", LEADING_SHORT_CHAPTERS)


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    root = tmp_path / "Sources"
    root.mkdir()
    return root


@pytest.fixture
def reserve(tmp_path: Path):
    counter = {"n": 0}

    def make(**_kw):
        counter["n"] += 1
        directory = tmp_path / "Outputs" / "M4B-Metadata-Outputs" / f"M4B-Metadata-{counter['n']}"
        directory.mkdir(parents=True)
        return output_paths.RunReservation(
            tool_key="m4b_metadata", base_directory=tmp_path / "Outputs",
            tool_directory=directory.parent, run_directory=directory, run_number=counter["n"])

    return make


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def listing(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*")} if root.exists() else set()


def audio_md5(path: Path) -> str:
    out = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-hide_banner", "-v", "error", "-i", str(path),
                          "-map", "0:a", "-c", "copy", "-f", "md5", "-"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert out.returncode == 0, out.stdout[-400:]
    return out.stdout.decode("ascii", "replace").strip()


def raw_atoms(path: Path) -> dict:
    from mutagen.mp4 import MP4
    tags = MP4(str(path)).tags
    return dict(tags) if tags else {}


def covr_of(path: Path) -> list:
    return list(raw_atoms(path).get("covr", []))


def png(path: Path) -> Path:
    from PIL import Image

    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (16, 12), (10, 200, 30)).save(path, format="PNG")
    return path


def imported(sources: Path, relative: str, path: Path) -> ImportedFile:
    occurrence = _IDS.next_id("occurrence")
    return ImportedFile(occurrence, path, ImportRoot("r", sources, 0), PurePath(relative),
                        wf.EDITOR_TYPE.type_id, f"id-{occurrence}-{relative.replace('/', '-')}")


def build(container, sources, *specs, unreadable=()):
    entries = []
    for relative, tags in specs:
        path = m4b(container, sources / relative, **tags)
        entries.append(imported(sources, relative, path))
    for relative in unreadable:
        path = sources / relative
        path.write_bytes(b"not an mp4")
        entries.append(imported(sources, relative, path))
    result = wf.import_folder(wf.new_workspace(id_factory=_IDS),
                              ImportedFileSnapshot(Revision(1), tuple(entries)),
                              id_factory=_IDS, store=ObservationStore())
    return result.mutation.workspace, result.store


def shared_with(space: WorkspaceSnapshot, **values) -> WorkspaceSnapshot:
    return set_shared_metadata(
        space, SharedMetadata(fields=wf.SHARED_FIELDS, values=values)).workspace


def plan(space, store, reserve, action=EditorAction.SAVE_TAGS, options=None) -> mp.RunPlan:
    return mp.plan_run(space, store, action=action, options=options or EditorRunOptions(),
                       reservation=reserve(), catalog=wf.EDITOR_CATALOG,
                       import_options=ImportOptions.for_catalog(wf.EDITOR_CATALOG),
                       effective_config=make_config(), id_factory=_IDS)


def run(made: mp.RunPlan, entry: mp.BookPlan, **kwargs) -> BookOutcome:
    return proc.build_book(entry, work_root=made.work_root, **kwargs)


def collect():
    seen = []
    return seen, seen.append


# --------------------------------------------------------------------------- #
# Save Tags
# --------------------------------------------------------------------------- #


def test_save_writes_only_the_frozen_intent_and_preserves_the_rest(container, sources, reserve):
    path = m4b(container, sources / "a.m4b", title="Source T", artist="Source A", album="Alb",
               year="2020", genre="G", comment="C", series="Saga", series_part="2")
    entry_file = imported(sources, "a.m4b", path)
    result = wf.import_folder(wf.new_workspace(id_factory=_IDS),
                              ImportedFileSnapshot(Revision(1), (entry_file,)),
                              id_factory=_IDS, store=ObservationStore())
    space, store = result.mutation.workspace, result.store
    space = wf.set_book_field(space, "title", "New Title").workspace
    before_hash, before_audio = sha(path), audio_md5(path)
    before_atoms = raw_atoms(path)
    made = plan(space, store, reserve)
    entry = made.books[0]
    events, listener = collect()
    outcome = run(made, entry, on_event=listener)
    assert isinstance(outcome, BookOutcome) and outcome.succeeded
    assert outcome.published == entry.published and entry.published.is_file()
    tags = m4b_tags.read_m4b_tags(entry.published)
    assert tags["title"] == "New Title"
    for key in ("artist", "album", "year", "genre", "comment", "series", "series_part"):
        assert tags[key] == m4b_tags.read_m4b_tags(path)[key], key
    assert tags["has_cover"] is True
    assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["Opening", "Closing"]
    after = raw_atoms(entry.published)
    assert {k: v for k, v in before_atoms.items() if k != "\xa9nam"} == {
        k: v for k, v in after.items() if k != "\xa9nam"}, "unrelated atoms untouched"
    assert sha(path) == before_hash and audio_md5(entry.published) == before_audio
    assert not entry.staging_dir.exists()
    assert [e.stage for e in events][-1] == "completed"


def test_save_with_nothing_frozen_copies_the_source_byte_for_byte(container, sources, reserve):
    space, store = build(container, sources, ("a.m4b", dict(title="T")))
    made = plan(space, store, reserve)
    assert run(made, made.books[0]).succeeded
    assert sha(made.books[0].published) == sha(made.books[0].source)


def test_save_never_migrates_an_observed_vendor_series_but_writes_an_explicit_one(
        container, sources, reserve):
    path = vendor_series(m4b(container, sources / "v.m4b", album="Alb"), name="Tone Saga", part="3")
    entry_file = imported(sources, "v.m4b", path)
    result = wf.import_folder(wf.new_workspace(id_factory=_IDS),
                              ImportedFileSnapshot(Revision(1), (entry_file,)),
                              id_factory=_IDS, store=ObservationStore())
    space, store = result.mutation.workspace, result.store
    space = wf.set_book_field(space, "title", "Only Title").workspace
    made = plan(space, store, reserve)
    assert run(made, made.books[0]).succeeded
    atoms = raw_atoms(made.books[0].published)
    assert "----:com.pilabor.tone:SERIES" in atoms and "----:com.apple.iTunes:SERIES" not in atoms
    edited = wf.set_book_field(space, "series", "Canon Saga").workspace
    made2 = plan(edited, store, reserve)
    assert run(made2, made2.books[0]).succeeded
    tags = m4b_tags.read_m4b_tags(made2.books[0].published)
    assert tags["series"] == "Canon Saga" and tags["series_source"] == "freeform:com.apple.iTunes"
    assert "----:com.pilabor.tone:SERIES" not in raw_atoms(made2.books[0].published), (
        "the shared writer's conflict handling applies to an explicit write")


def test_save_replaces_artwork_only_when_frozen(container, sources, reserve, tmp_path):
    art = png(tmp_path / "new.png")
    space, store = build(container, sources, ("a.m4b", {}), ("b.m4b", {}))
    space = wf.set_book_field(space, "artwork", str(art)).workspace   # Book 1 only
    made = plan(space, store, reserve)
    for entry in made.books:
        assert run(made, entry).succeeded
    replaced, kept = made.books
    assert bytes(covr_of(replaced.published)[0]) == art.read_bytes()
    assert covr_of(kept.published) == covr_of(kept.source), "no replacement → preserved"
    assert audio_md5(replaced.published) == audio_md5(replaced.source), "cover embed: no re-encode"


def test_save_applies_positional_chapter_edits_without_touching_the_audio(container, sources,
                                                                          reserve):
    space, store = build(container, sources, ("a.m4b", dict(series="Saga")))
    space = wf.set_book_field(space, "chapter_titles", "\nThe End").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    before_audio = audio_md5(entry.source)
    assert entry.chapter_edits == (None, "The End")
    assert run(made, entry).succeeded
    assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["Opening", "The End"]
    assert audio_md5(entry.published) == before_audio
    assert m4b_tags.read_m4b_tags(entry.published)["series"] == "Saga", "freeform atoms survive"
    assert covr_of(entry.published), "the cover survives the chapter remux"


# --------------------------------------------------------------------------- #
# Clear All Tags (keep chapters)
# --------------------------------------------------------------------------- #


def test_clear_all_removes_metadata_and_artwork_but_keeps_chapters(container, sources, reserve):
    space, store = build(container, sources, ("a.m4b", dict(title="T", artist="A", series="Saga",
                                                             series_part="2", year="2020")))
    made = plan(space, store, reserve, EditorAction.CLEAR_ALL_TAGS)
    entry = made.books[0]
    before_audio = audio_md5(entry.source)
    assert run(made, entry).succeeded
    tags = m4b_tags.read_m4b_tags(entry.published)
    for key in ("title", "artist", "year", "series", "series_part"):
        assert not tags.get(key), key
    assert tags["has_cover"] is False
    assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["Opening", "Closing"]
    assert audio_md5(entry.published) == before_audio
    assert sha(entry.source) != sha(entry.published)
    assert m4b_tags.read_m4b_tags(entry.source)["title"] == "T", "source untouched"


def test_clear_all_reapplies_only_explicit_values_and_artwork(container, sources, reserve,
                                                             tmp_path):
    art = png(tmp_path / "again.png")
    space, store = build(container, sources, ("a.m4b", dict(title="Source T", artist="A",
                                                             genre="Old")))
    space = wf.set_book_field(space, "title", "Kept").workspace
    space = wf.set_book_field(space, "artist", "A").workspace      # equal → not reapplied
    space = wf.set_book_field(space, "chapter_titles", "First\n").workspace
    space = shared_with(space, comment="Shared C", artwork=str(art))
    made = plan(space, store, reserve, EditorAction.CLEAR_ALL_TAGS)
    entry = made.books[0]
    assert run(made, entry).succeeded
    tags = m4b_tags.read_m4b_tags(entry.published)
    assert tags["title"] == "Kept" and tags["comment"] == "Shared C"
    assert not tags.get("artist") and not tags.get("genre"), "prefilled-but-unchanged stays cleared"
    assert bytes(covr_of(entry.published)[0]) == art.read_bytes()
    assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["First", "Closing"]


# --------------------------------------------------------------------------- #
# Long chapters beside a cover — the 2026-09-20 defect, end to end
# --------------------------------------------------------------------------- #


def assert_same_boundaries(found, expected):
    assert len(found) == len(expected)
    for (a0, a1), (b0, b1) in zip(found, expected):
        assert abs(a0 - b0) <= proc.CHAPTER_BOUNDARY_TOLERANCE, (found, expected)
        assert abs(a1 - b1) <= proc.CHAPTER_BOUNDARY_TOLERANCE, (found, expected)


def test_save_retitles_long_chapters_beside_a_cover_through_the_real_writer(
        long_container, sources, reserve):
    """Six real audiobooks failed exactly here: Save Tags with two positional
    renames on a file whose middle chapter is longer than ~487 s. The real
    ``apply_chapter_titles`` runs; every chapter, boundary and text-track
    sample must survive and only the two named positions may change."""
    space, store = build(long_container, sources, ("long.m4b", dict(series="Saga")))
    space = wf.set_book_field(space, "chapter_titles", "Opening\n\nClosing").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    assert entry.chapter_edits == ("Opening", None, "Closing")
    before_audio, before_source = audio_md5(entry.source), sha(entry.source)
    events, listener = collect()
    outcome = run(made, entry, on_event=listener)
    assert outcome.succeeded, outcome.failure_detail
    assert "chapters" in [e.stage for e in events]
    assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["Opening", "Chapter 1", "Closing"]
    seen = m4b_chapter_titles.read_chapter_structure(entry.published)
    assert seen.count == 3 and seen.track_samples == 3
    assert_same_boundaries(seen.boundaries, structure_of(LONG_CHAPTERS))
    assert audio_md5(entry.published) == before_audio, "no re-encode"
    assert covr_of(entry.published), "the cover survives the remux"
    assert m4b_tags.read_m4b_tags(entry.published)["series"] == "Saga"
    assert not entry.staging_dir.exists()
    assert sha(entry.source) == before_source, "the source is untouched"


def test_clear_all_keeps_long_chapter_structure_and_reapplies_only_the_explicit_edit(
        long_container, sources, reserve):
    space, store = build(long_container, sources, ("long.m4b", dict(title="T", artist="A")))
    space = wf.set_book_field(space, "chapter_titles", "\n\nClosing").workspace
    made = plan(space, store, reserve, EditorAction.CLEAR_ALL_TAGS)
    entry = made.books[0]
    assert entry.chapter_edits == (None, None, "Closing")
    before_audio = audio_md5(entry.source)
    outcome = run(made, entry)
    assert outcome.succeeded, outcome.failure_detail
    assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["Intro", "Chapter 1", "Closing"]
    seen = m4b_chapter_titles.read_chapter_structure(entry.published)
    assert seen.count == 3 and seen.track_samples == 3
    assert_same_boundaries(seen.boundaries, structure_of(LONG_CHAPTERS))
    assert audio_md5(entry.published) == before_audio
    tags = m4b_tags.read_m4b_tags(entry.published)
    assert not tags.get("title") and not tags.get("artist") and tags["has_cover"] is False


def test_save_with_unchanged_chapter_lines_never_runs_the_remux(long_container, sources,
                                                               reserve, monkeypatch):
    """Lines equal to the source preserve; the remux does not run at all, and the
    structural check then asks only that the copy be the same file."""
    space, store = build(long_container, sources, ("long.m4b", {}))
    space = wf.set_book_field(space, "chapter_titles", "Intro\nChapter 1\nOutro").workspace
    space = wf.set_book_field(space, "title", "Only the title").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    assert entry.chapter_edits == (None, None, None) and not proc.chapter_titles_retitled(entry)
    monkeypatch.setattr(m4b_chapter_titles, "apply_chapter_titles",
                        lambda *a, **k: (_ for _ in ()).throw(AssertionError("must not run")))
    outcome = run(made, entry)
    assert outcome.succeeded, outcome.failure_detail
    seen = m4b_chapter_titles.read_chapter_structure(entry.published)
    assert seen == m4b_chapter_titles.read_chapter_structure(entry.source)


def test_a_truncated_chapter_track_whose_merged_titles_match_is_refused(
        leading_short_container, sources, reserve, monkeypatch):
    """The false pass the titles-only validation allowed: the remux at the
    timescale FFmpeg 9 chose leaves one text-track sample that happens to carry
    the planned title at id 0. The structural read-back refuses it and nothing
    is published."""
    space, store = build(leading_short_container, sources, ("leading.m4b", {}))
    space = wf.set_book_field(space, "chapter_titles", "Opening\n").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    assert entry.chapter_edits == ("Opening", None)

    def broken_writer(path, new_titles):
        # The title edit reaches the chpl atom either way; the text track loses
        # the long chapter — the shape of the shipped 2026-09-20 remux.
        real(path, new_titles)
        legacy_remux(Path(path))

    real = m4b_chapter_titles.apply_chapter_titles
    monkeypatch.setattr(m4b_chapter_titles, "apply_chapter_titles", broken_writer)
    outcome = run(made, entry)
    assert not outcome.succeeded and outcome.failure_stage == "validate"
    assert "chapter track is incomplete" in outcome.failure_message, outcome.failure_message
    assert "1 samples for 2 chapters" in outcome.failure_detail
    assert not entry.published.exists() and not entry.staging_dir.exists()
    assert listing(made.run_directory) == set()


def test_a_displaced_chapter_track_is_refused_before_the_titles_are_compared(
        long_container, sources, reserve, monkeypatch):
    """The reproduced displacement itself: titles *and* structure are wrong;
    whichever check fires, the Book fails at validation and publishes nothing."""
    space, store = build(long_container, sources, ("long.m4b", {}))
    space = wf.set_book_field(space, "chapter_titles", "Opening\n\nClosing").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    real = m4b_chapter_titles.apply_chapter_titles

    def broken_writer(path, new_titles):
        real(path, new_titles)
        legacy_remux(Path(path))

    monkeypatch.setattr(m4b_chapter_titles, "apply_chapter_titles", broken_writer)
    outcome = run(made, entry)
    assert not outcome.succeeded and outcome.failure_stage == "validate"
    assert not entry.published.exists() and listing(made.run_directory) == set()


# --------------------------------------------------------------------------- #
# The structural comparison itself, with no media
# --------------------------------------------------------------------------- #


def _structure(boundaries, titles=None, samples=None):
    titles = tuple(titles or ("" for _ in boundaries))
    return m4b_chapter_titles.ChapterStructure(boundaries=tuple(boundaries), titles=titles,
                                     track_samples=samples)


def _book_like(retitled: bool, action=EditorAction.SAVE_TAGS):
    class Plan:
        pass
    plan_ = Plan()
    plan_.action = action
    plan_.chapter_edits = ("X", None) if retitled else (None, None)
    return plan_


@pytest.mark.parametrize("retitled", [True, False])
def test_structure_a_changed_chapter_count_is_refused(retitled):
    source = _structure([(0.0, 30.0), (30.0, 630.0)], samples=2)
    found = _structure([(0.0, 30.0)], samples=1)
    with pytest.raises(ProcessingError, match="chapter count changed"):
        proc.validate_chapter_structure(_book_like(retitled), Path("x.m4b"),
                                        source=source, found=found)


def test_structure_a_moved_boundary_is_refused_but_a_rescale_is_not():
    source = _structure([(0.0, 30.0), (30.0, 630.0)], samples=2)
    within = _structure([(0.0, 30.0004), (30.0004, 630.0)], samples=2)
    proc.validate_chapter_structure(_book_like(True), Path("x.m4b"), source=source, found=within)
    moved = _structure([(0.0, 0.000001), (0.000001, 630.0)], samples=2)
    with pytest.raises(ProcessingError, match="chapter 1 boundaries moved"):
        proc.validate_chapter_structure(_book_like(True), Path("x.m4b"),
                                        source=source, found=moved)


def test_structure_a_rebuilt_track_must_hold_one_sample_per_chapter():
    source = _structure([(0.0, 30.0), (30.0, 630.0)], samples=2)
    short = _structure([(0.0, 30.0), (30.0, 630.0)], samples=1)
    with pytest.raises(ProcessingError, match="chapter track is incomplete"):
        proc.validate_chapter_structure(_book_like(True), Path("x.m4b"),
                                        source=source, found=short)
    complete = _structure([(0.0, 30.0), (30.0, 630.0)], samples=2)
    proc.validate_chapter_structure(_book_like(True), Path("x.m4b"), source=source, found=complete)


def test_structure_a_chpl_only_source_is_fine_untouched_and_gains_a_full_track_when_retitled():
    nero = _structure([(0.0, 30.0), (30.0, 630.0)], samples=None)
    proc.validate_chapter_structure(_book_like(False), Path("x.m4b"), source=nero, found=nero)
    rebuilt = _structure([(0.0, 30.0), (30.0, 630.0)], samples=2)
    proc.validate_chapter_structure(_book_like(True), Path("x.m4b"), source=nero, found=rebuilt)
    with pytest.raises(ProcessingError, match="chapter track changed"):
        proc.validate_chapter_structure(_book_like(False), Path("x.m4b"),
                                        source=nero, found=rebuilt)


def test_structure_remove_series_numbering_never_counts_as_a_retitle():
    plan_ = _book_like(True, EditorAction.REMOVE_SERIES_NUMBERING)
    assert not proc.chapter_titles_retitled(plan_)
    source = _structure([(0.0, 30.0), (30.0, 630.0)], samples=2)
    proc.validate_chapter_structure(plan_, Path("x.m4b"), source=source, found=source)


def test_structure_nan_boundaries_are_the_same_only_as_each_other():
    nan = float("nan")
    source = _structure([(0.0, nan)], samples=1)
    proc.validate_chapter_structure(_book_like(False), Path("x.m4b"), source=source, found=source)
    with pytest.raises(ProcessingError, match="boundaries moved"):
        proc.validate_chapter_structure(_book_like(False), Path("x.m4b"), source=source,
                                        found=_structure([(0.0, 30.0)], samples=1))


# --------------------------------------------------------------------------- #
# Remove Series Numbering
# --------------------------------------------------------------------------- #


def test_remove_series_numbering_strips_numbering_and_keeps_the_name(container, sources, reserve):
    path = m4b(container, sources / "a.m4b", title="T", series="Saga", series_part="4",
               comment="keep me")
    entry_file = imported(sources, "a.m4b", path)
    result = wf.import_folder(wf.new_workspace(id_factory=_IDS),
                              ImportedFileSnapshot(Revision(1), (entry_file,)),
                              id_factory=_IDS, store=ObservationStore())
    space, store = result.mutation.workspace, result.store
    assert "trkn" in raw_atoms(path) and "\xa9mvi" in raw_atoms(path)
    space = wf.set_book_field(space, "title", "Pending").workspace   # must NOT be applied
    made = plan(space, store, reserve, EditorAction.REMOVE_SERIES_NUMBERING)
    entry = made.books[0]
    before_audio = audio_md5(entry.source)
    assert run(made, entry).succeeded
    tags = m4b_tags.read_m4b_tags(entry.published)
    assert tags["series"] == "Saga" and tags["series_source"] == "freeform:com.apple.iTunes"
    assert not tags.get("series_part")
    atoms = raw_atoms(entry.published)
    assert "trkn" not in atoms and "\xa9mvi" not in atoms and "\xa9mvc" not in atoms
    assert "----:com.apple.iTunes:SERIES-PART" not in atoms
    assert tags["title"] == "T" and tags["comment"] == "keep me"
    assert tags["has_cover"] is True
    assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["Opening", "Closing"]
    assert audio_md5(entry.published) == before_audio


def test_remove_series_numbering_keeps_a_vendor_or_movement_series_name(container, sources,
                                                                        reserve):
    vendor = vendor_series(m4b(container, sources / "v.m4b"), name="Tone Saga", part="3")
    moved = vendor_series(m4b(container, sources / "m.m4b"), movement=("Moves", 4))
    entries = (imported(sources, "v.m4b", vendor), imported(sources, "m.m4b", moved))
    result = wf.import_folder(wf.new_workspace(id_factory=_IDS),
                              ImportedFileSnapshot(Revision(1), entries),
                              id_factory=_IDS, store=ObservationStore())
    made = plan(result.mutation.workspace, result.store, reserve,
                EditorAction.REMOVE_SERIES_NUMBERING)
    for entry in made.books:
        assert run(made, entry).succeeded
    v_tags = m4b_tags.read_m4b_tags(made.books[0].published)
    assert v_tags["series"] == "Tone Saga" and not v_tags.get("series_part")
    assert "----:com.pilabor.tone:PART" not in raw_atoms(made.books[0].published)
    m_tags = m4b_tags.read_m4b_tags(made.books[1].published)
    assert m_tags["series"] == "Moves" and m_tags["series_source"] == "movement"
    assert not m_tags.get("series_part")


def test_remove_series_numbering_on_an_album_implied_series_keeps_the_album_and_publishes(container, sources, reserve):
    """The tone / "Chapter and Verse" shape (P06-E): the series name is only the album, the position only the track number.

    Removing the numbering takes the track number, so the name the reader inferred from it is no longer inferred -- while the album,
    the one tag that "carried" it, is untouched. Until P06-E validation looked for the *inferred* name in the finished copy and
    failed the Book with "lost its Series Name"; an inference is not a value the source carries (``SourceObservation.source_value``).
    """
    path = m4b(container, sources / "i.m4b", title="Gamma", album="Gamma Series", series_part="2")
    seen = m4b_tags.read_m4b_tags(path)
    assert seen["series"] == "Gamma Series" and seen["series_source"] == "album-implied", "the fixture is the shape under test"
    result = wf.import_folder(wf.new_workspace(id_factory=_IDS), ImportedFileSnapshot(Revision(1), (imported(sources, "i.m4b", path),)),
                              id_factory=_IDS, store=ObservationStore())
    made = plan(result.mutation.workspace, result.store, reserve, EditorAction.REMOVE_SERIES_NUMBERING)
    entry = made.books[0]
    assert run(made, entry).succeeded
    tags = m4b_tags.read_m4b_tags(entry.published)
    assert tags["album"] == "Gamma Series" and tags["title"] == "Gamma" and tags["has_cover"] is True
    assert not tags.get("series_part") and "trkn" not in raw_atoms(entry.published)
    assert audio_md5(entry.published) == audio_md5(path)
    assert m4b_chapter_titles.read_chapter_titles(entry.published) == ["Opening", "Closing"]


def test_validation_still_refuses_a_remove_that_lost_an_explicit_series_name(container, sources, reserve):
    """The protection the album-implied case does not touch: a series name the source really carries must survive the removal."""
    path = m4b(container, sources / "a.m4b", series="Saga", series_part="4")
    result = wf.import_folder(wf.new_workspace(id_factory=_IDS), ImportedFileSnapshot(Revision(1), (imported(sources, "a.m4b", path),)),
                              id_factory=_IDS, store=ObservationStore())
    made = plan(result.mutation.workspace, result.store, reserve, EditorAction.REMOVE_SERIES_NUMBERING)
    entry = made.books[0]
    assert proc.stage_book(entry, work_root=made.work_root).succeeded
    proc.validate_staged(entry, entry.staged)  # the copy as the action made it passes
    m4b_tags.clear_series_numbering(entry.staged)  # the shared default strips the name as well: what the action must never do
    with pytest.raises(ProcessingError, match="lost its Series Name"):
        proc.validate_staged(entry, entry.staged)


def test_the_shared_authority_gained_a_keep_series_name_option_with_the_old_default(
        container, sources):
    path = m4b(container, sources / "a.m4b", series="Saga", series_part="4")
    kept = sources / "kept.m4b"
    shutil.copy2(path, kept)
    m4b_tags.clear_series_numbering(path)
    assert not m4b_tags.read_m4b_tags(path).get("series"), "the default still strips the name"
    m4b_tags.clear_series_numbering(kept, keep_series_name=True)
    tags = m4b_tags.read_m4b_tags(kept)
    assert tags["series"] == "Saga" and not tags.get("series_part")


# --------------------------------------------------------------------------- #
# Staging, atomic publication and failure safety
# --------------------------------------------------------------------------- #


def test_the_copy_lands_in_staging_and_never_directly_at_the_destination(container, sources,
                                                                          reserve, monkeypatch):
    space, store = build(container, sources, ("a.m4b", dict(title="T")))
    space = wf.set_book_field(space, "title", "X").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    copies: list[Path] = []
    real = shutil.copy2

    def spy(src, dst, *a, **k):
        copies.append(Path(dst))
        return real(src, dst, *a, **k)

    monkeypatch.setattr(proc.shutil, "copy2", spy)
    staged = proc.stage_book(entry, work_root=made.work_root)
    assert staged.succeeded and copies == [entry.staged]
    assert entry.staged.is_file() and not entry.published.exists()
    assert output_paths.assert_contained(made.work_root, entry.staged)
    proc.discard_staging(entry, work_root=made.work_root)


def test_a_tag_write_failure_after_the_copy_publishes_nothing(container, sources, reserve,
                                                             monkeypatch):
    space, store = build(container, sources, ("a.m4b", dict(title="T")))
    space = wf.set_book_field(space, "title", "X").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]

    def explode(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(m4b_tags, "write_m4b_tags", explode)
    outcome = run(made, entry)
    assert not outcome.succeeded and outcome.failure_stage == "tags"
    assert "boom" in outcome.failure_detail
    assert not entry.published.exists() and not entry.staging_dir.exists()
    assert listing(made.run_directory) == set(), "no visible copy merely because copy2 succeeded"


def test_a_chapter_write_failure_after_the_tags_publishes_nothing(container, sources, reserve,
                                                                 monkeypatch):
    space, store = build(container, sources, ("a.m4b", {}))
    space = wf.set_book_field(space, "chapter_titles", "New\n").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    monkeypatch.setattr(m4b_chapter_titles, "apply_chapter_titles",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("chap")))
    outcome = run(made, entry)
    assert not outcome.succeeded and outcome.failure_stage == "chapters"
    assert not entry.published.exists() and not entry.staging_dir.exists()


def test_a_cover_embed_failure_after_the_tags_publishes_nothing(container, sources, reserve,
                                                               tmp_path, monkeypatch):
    art = png(tmp_path / "ok.png")
    space, store = build(container, sources, ("a.m4b", {}))
    space = wf.set_book_field(space, "title", "X").workspace
    space = wf.set_book_field(space, "artwork", str(art)).workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    monkeypatch.setattr(m4b_artwork, "embed_cover",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("covr")))
    outcome = run(made, entry)
    assert not outcome.succeeded and outcome.failure_stage == "cover"
    assert not entry.published.exists() and not entry.staging_dir.exists()
    assert listing(made.run_directory) == set()


def test_an_unusable_cover_fails_before_the_copy_and_publishes_nothing(container, sources,
                                                                       reserve, tmp_path):
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"nope")
    space, store = build(container, sources, ("a.m4b", {}))
    space = wf.set_book_field(space, "artwork", str(bad)).workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    outcome = run(made, entry)
    assert not outcome.succeeded and outcome.failure_stage == "artwork"
    assert not entry.published.exists() and not entry.staging_dir.exists()


def test_a_validation_failure_publishes_nothing(container, sources, reserve, monkeypatch):
    space, store = build(container, sources, ("a.m4b", {}))
    made = plan(space, store, reserve, EditorAction.CLEAR_ALL_TAGS)
    entry = made.books[0]

    def refuse(*a, **k):
        raise ProcessingError("not usable", stage="validate", detail="x")

    monkeypatch.setattr(proc, "validate_staged", refuse)
    outcome = run(made, entry)
    assert not outcome.succeeded and outcome.failure_stage == "validate"
    assert not entry.published.exists() and not entry.staging_dir.exists()


def test_validation_catches_a_clear_that_left_metadata_behind(container, sources, reserve,
                                                             monkeypatch):
    space, store = build(container, sources, ("a.m4b", dict(title="T")))
    made = plan(space, store, reserve, EditorAction.CLEAR_ALL_TAGS)
    entry = made.books[0]
    monkeypatch.setattr(m4b_tags, "clear_metadata_keep_chapters", lambda path: None)
    outcome = run(made, entry)
    assert not outcome.succeeded and outcome.failure_stage == "validate"
    assert not entry.published.exists()


def test_a_source_that_vanished_after_planning_fails_safely(container, sources, reserve):
    space, store = build(container, sources, ("a.m4b", {}), ("b.m4b", {}))
    made = plan(space, store, reserve)
    made.books[0].source.unlink()
    first = run(made, made.books[0])
    assert not first.succeeded and first.failure_stage == "source"
    assert run(made, made.books[1]).succeeded
    assert not made.books[0].published.exists() and made.books[1].published.is_file()


def test_publication_refuses_an_existing_destination_and_keeps_the_candidate(container, sources,
                                                                             reserve):
    space, store = build(container, sources, ("a.m4b", {}))
    made = plan(space, store, reserve)
    entry = made.books[0]
    assert proc.stage_book(entry, work_root=made.work_root).succeeded
    entry.published.write_bytes(b"someone else's")
    with pytest.raises(ProcessingError):
        proc.publish_book(entry, work_root=made.work_root)
    assert entry.published.read_bytes() == b"someone else's" and entry.staged.is_file()
    proc.discard_staging(entry, work_root=made.work_root)


def test_cancellation_at_a_checkpoint_removes_only_operation_owned_state(container, sources,
                                                                        reserve):
    space, store = build(container, sources, ("a.m4b", dict(title="T")))
    space = wf.set_book_field(space, "title", "X").workspace
    made = plan(space, store, reserve)
    entry = made.books[0]
    before = sha(entry.source)
    calls = {"n": 0}

    def checkpoint():
        calls["n"] += 1
        if calls["n"] >= 2:
            raise ConversionCancelled()

    outcome = run(made, entry, checkpoint=checkpoint)
    assert outcome.cancelled and not outcome.succeeded
    assert not entry.published.exists() and not entry.staging_dir.exists()
    assert made.run_directory.is_dir() and listing(made.run_directory) == set()
    assert sha(entry.source) == before


def test_build_refuses_anything_but_an_editor_book_plan(container, sources, reserve):
    space, store = build(container, sources, ("a.m4b", {}))
    made = plan(space, store, reserve)
    with pytest.raises(ProcessingError):
        proc.build_book("nope", work_root=made.work_root)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- #
# Structure
# --------------------------------------------------------------------------- #


def test_the_engine_uses_the_shared_authorities_and_re_encodes_nothing():
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    modules = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            modules.add(node.module or "")
            modules |= {f"{node.module}.{alias.name}" for alias in node.names}
    for banned in ("tkinter", "threading", "queue", "subprocess", "act.core.book_workspace",
                   "act.ui.job_ui", "act.core.jobs", "act.core.importing.importing",
                   "act.core.importing.import_coordination", "act.core.numbering", "act.runtime.process.subprocess_utils",
                   "mutagen", "PIL", "act.features.m4b_metadata.panel",
                   "act.features.m4b_metadata.workflow", "act.features.m4b_maker.processing",
                   "act.features.mp3.processing", "wave", "json"):
        assert banned not in modules, banned
    for required in ("act.media.m4b.tags", "act.media.m4b.chapter_titles",
                     "act.media.ffmpeg.utils", "act.core.cancellation",
                     "act.media.artwork.m4b", "act.core.staging",
                     "act.features.m4b_metadata.plan"):
        assert required in modules, required
    calls = {ast.unparse(node.func) for node in ast.walk(tree) if isinstance(node, ast.Call)}
    # The authorities are handed to one guarded step runner, so they appear as
    # attribute references rather than direct call heads.
    references = {ast.unparse(node) for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
    for authority in ("m4b_tags.write_m4b_tags", "m4b_tags.clear_metadata_keep_chapters",
                      "m4b_tags.clear_series_numbering", "m4b_chapter_titles.apply_chapter_titles",
                      "m4b_artwork.embed_cover", "m4b_artwork.load_cover",
                      "shutil.copy2"):
        assert authority in references, authority
    for never in ("sp.run", "subprocess.run", "ffmpeg_cmd", "run_ffmpeg"):
        assert not any(c.endswith(never) for c in calls), never
    declared = {node.name for node in ast.walk(tree)
                if isinstance(node, (ast.FunctionDef, ast.ClassDef))}
    for owned_elsewhere in ("JobController", "SuccessNumbers", "publish_staged",
                            "require_owned", "RunResult"):
        assert owned_elsewhere not in declared, owned_elsewhere


def test_the_editor_panel_reaches_this_engine_only_through_the_runner():
    """Phase 9 built the engine behind an untouched panel; v0.6.4 Phase 10 made
    the runner its one consumer — the panel still names no engine call."""
    from test_plan6_boundaries import EDITOR_PHASE0_HASH, sha256_as_checked_out_on_windows

    panel = UNIVERSAL / "act/features/m4b_metadata/panel.py"
    assert sha256_as_checked_out_on_windows(panel) != EDITOR_PHASE0_HASH
    tree = ast.parse(panel.read_text(encoding="utf-8"))
    modules = {f"{node.module}.{alias.name}" for node in ast.walk(tree)
               if isinstance(node, ast.ImportFrom) for alias in node.names}
    modules |= {node.module or "" for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
    modules |= {alias.name for node in ast.walk(tree) if isinstance(node, ast.Import)
                for alias in node.names}
    assert "act.features.m4b_metadata.processing" not in modules
    assert "act.features.m4b_metadata.batch" in modules
