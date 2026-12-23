"""The M4B Converter's two journey assertions that had no pytest equivalent (v0.9.0 D-90-1-R2).

``converter.whole-book-replace-metadata`` checks that a typed VBR quality reaches the encoded file, and
``converter.cancel-during-encode`` that a Cancel clicked while a late chapter encodes settles within 5 s. Both are held here
on the journeys' own books (``book-m4b``, ``book-plain-m4b``, ``book-long-m4b``, built and validated by the gate's media
fixtures with the pinned FFmpeg), through the real panel, its real worker and real FFmpeg, with the journeys' own criteria
and production's own route choice; the continuous route, which the journey's looped long book cannot take, is held on
``test_m4b_continuous``'s recipe. The journeys stay registered: a physical click on a real window, the real file dialog
and a clean close of the application remain theirs.
"""

from __future__ import annotations

import hashlib
import sys
import threading
import time
import unittest.mock as mock
from pathlib import Path

import pytest

from act.core import jobs as jc
from act.core import output_paths

from act.features.m4b_converter import continuous as m4b_continuous
from act.features.m4b_converter.plan import ConversionMode

from gate_locator import GATE_DIR, REPO_ROOT
from test_m4b_conversion_plan import StubThread, _reservation  # noqa: E402
from test_m4b_continuous import children, make_book, make_panel, tk_root  # noqa: E402,F401  (fixtures are collected by name)
from test_m4b_metadata import require_ffmpeg  # noqa: E402

sys.path.insert(0, str(GATE_DIR))
from helpers import media_fixtures, media_oracle as oracle  # noqa: E402

sys.path.remove(str(GATE_DIR))

#: Every wait is bounded, so a defect fails rather than hangs.
WAIT = 20.0
#: converter.whole-book-replace-metadata: "the typed VBR quality reached the encoder" is a bit rate below this at quality 5.
#: Measured on the journey's own book (D-90-1-R2, Windows, FFmpeg 9.0.1): 51,956 bit/s at quality 5, and 78,524 bit/s at the
#: default 2 -- also below it, so on this mono book the criterion cannot tell a typed value from an ignored one.
TYPED_QUALITY_BELOW_BPS = 160_000
#: What does tell them apart on the same audio: quality 5 encodes it at most this fraction of the default's bit rate
#: (measured 0.66; an ignored or defaulted value gives 1.0).
TYPED_TO_DEFAULT_AT_MOST = 0.80
#: converter.cancel-during-encode: "settled inside the 5 s budget", from the click on Cancel to CANCELLED.
CANCEL_BUDGET_S = 5.0
#: How long the long book may take to reach a late chapter: its first 900 s chapter encodes first.
REACH_LATE_CHAPTER_S = 120.0


@pytest.fixture(scope="module")
def journey_media(tmp_path_factory):
    """The journeys' fixture set, built on demand by the gate's own builders and validated as they are for the journeys."""
    require_ffmpeg()
    tools = oracle.pinned_toolchain(REPO_ROOT)
    manifest = media_fixtures.load_manifest(GATE_DIR / "fixtures" / "manifest.json")
    return tools, media_fixtures.FixtureSet(tools, manifest, tmp_path_factory.mktemp("journey_media"))


@pytest.fixture(scope="module")
def continuous_book(tmp_path_factory) -> Path:
    """A book the continuous route takes when it is forced: ``test_m4b_continuous``'s recipe (seeded noise and tones, AAC-LC,
    validated), four 90 s chapters, so a late chapter keeps its decoder and encoder busy for a while. The journey's long book
    cannot take that route at all: its looped packets are refused ("timestamps not proven", measured in D-90-1-R2)."""
    require_ffmpeg()
    return make_book(tmp_path_factory.mktemp("continuous_media"), "Continuous Book", cover=False, lengths=(90_000,) * 4)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def type_into(widget, text: str) -> None:
    """What typing does to the box: its text replaced through the widget, not the variable."""
    assert widget.instate(["!disabled"]), f"{widget} is not open for typing"
    widget.delete(0, "end")
    widget.insert(0, text)


def add_books(panel, *paths: Path) -> None:
    panel.importer._choose_files = lambda: tuple(str(path) for path in paths)
    panel.importer.add_files()
    assert panel.importer.list.listbox.size() == len(paths), "every book was listed"


def pump_until(panel, predicate, seconds: float, message: str) -> float:
    """Tick the panel's pump until *predicate* holds; the monotonic time it was first seen to hold."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        panel._pump.tick()
        if predicate():
            return time.monotonic()
        time.sleep(0.01)
    panel._pump.tick()
    assert predicate(), message
    return time.monotonic()


def published(folder: Path) -> list[str]:
    """What has a final name under the run folder: nothing under ``.work`` and no staging file (``.act-tmp-*``)."""
    return sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*")
                  if path.is_file() and ".work" not in path.parts and not path.name.startswith("."))


def is_ffmpeg(command: list[str]) -> bool:
    return Path(command[0]).stem.lower() == "ffmpeg"


# --------------------------------------------------------------------------- the typed quality reaches the file (C1)


def convert_whole_replacing(panel, source: Path, folder: Path, *, quality: str | None) -> Path:
    """converter.whole-book-replace-metadata's steps on the panel: the book added, Replace chosen, the three values typed and,
    when given, the quality typed into its spinbox; Convert pressed and the run's own worker run to the end."""
    add_books(panel, source)
    assert panel.var_mode.get() == ConversionMode.WHOLE.value, "whole book is the default, which the journey relies on"
    panel.rb_replace.invoke()
    for name, value in (("title_entry", "Replaced Title"), ("artist_entry", "Replaced Artist"),
                        ("album_entry", "Replaced Album")):
        type_into(getattr(panel, name), value)
    if quality is not None:
        type_into(panel.entry_quality, quality)
    panel.start_convert()
    params = StubThread.started[-1].args[0]
    with mock.patch.object(output_paths, "reserve_run_directory", side_effect=_reservation(folder)):
        panel.convert_worker(params)
    panel._pump.tick()
    assert panel.run_result.state is jc.JobState.SUCCEEDED, panel.run_result
    outputs = [folder / name for name in published(folder) if name.endswith(".mp3")]
    assert len(outputs) == 1, outputs
    return outputs[0]


def test_a_typed_quality_reaches_the_encoded_whole_book_at_a_lower_bit_rate_than_the_default(
        journey_media, make_panel, children, tmp_path):
    """ACT.CONVERTER.QUALITY (v0.9.0 D-90-1-R2; the journey ``converter.whole-book-replace-metadata``). The journey's book,
    Replace with three typed values and quality 5 typed into the spinbox: one MP3 whose audio is the whole source, the typed
    tags, and a bit rate below 160 kbit/s, the journey's own criterion. That criterion holds for the default too on this
    book, so the same conversion with the quality left at its default (2) is run beside it: the typed value must encode the
    same audio at no more than 0.80 of the default's bit rate, in a smaller file, which an ignored value or a value that
    fell back to the default cannot. The source is untouched."""
    tools, media = journey_media
    source = media.get("book-m4b").path
    seconds = media_fixtures.seconds_of(media.entries["book-m4b"]["sections"])
    before = sha256(source)
    typed = convert_whole_replacing(make_panel(), source, tmp_path / "typed", quality="5")
    default = convert_whole_replacing(make_panel(), source, tmp_path / "default", quality=None)
    reference = oracle.decode_pcm(tools, source)
    rates = {}
    for label, output in (("typed quality 5", typed), ("default quality", default)):
        report = oracle.Report()
        probed = oracle.inspect_audio(tools, output, report, label=label, codec="mp3", container="mp3", duration=seconds,
                                      duration_tolerance=0.08, tags={"title": "Replaced Title", "artist": "Replaced Artist",
                                                                     "album": "Replaced Album"})
        oracle.inspect_interval(report, label=label, reference=reference, candidate=oracle.decode_pcm(tools, output))
        assert report.failed == [], report.failed
        rates[label] = int(probed["format"]["bit_rate"])
    assert rates["typed quality 5"] < TYPED_QUALITY_BELOW_BPS, f"the journey's criterion: {rates}"
    assert rates["typed quality 5"] <= TYPED_TO_DEFAULT_AT_MOST * rates["default quality"], \
        f"the typed quality did not reach the encoder: {rates}"
    assert typed.stat().st_size < default.stat().st_size, "the same audio, encoded smaller"
    assert sha256(source) == before, "the source is untouched"


# --------------------------------------------------------------------------- Cancel during a late chapter, in 5 s (C2)


def kind_of(command: list[str]) -> str:
    """Which FFmpeg of a split this is: the continuous route's decoder or encoder, or the seeking route's encoder."""
    return "decoder" if "pipe:1" in command else "encoder" if "pipe:0" in command else "seeking encoder"


@pytest.mark.parametrize("route", ["production", "continuous"])
def test_cancel_clicked_while_a_late_chapter_encodes_settles_within_5_s_and_keeps_the_finished_book(
        journey_media, continuous_book, make_panel, children, tmp_path, monkeypatch, route):
    """ACT.CONVERTER.CANCEL (v0.9.0 D-90-1-R2; the journey ``converter.cancel-during-encode``, at its own 5 s budget).
    Split by chapter, the journey's finished book first. ``production``: the journey's two books on the route production
    chooses for them, as in the journey (the seeking route, measured on Windows: too little to gain), the late chapter one
    of the long book's 900 s chapters. ``continuous``: the route forced, as ``test_m4b_continuous``'s late-chapter Cancel
    forces it, with a book that route takes (``continuous_book``), so the book's decoder and its late chapter's encoder are
    both running when Cancel is clicked; on a build the route is not qualified for, production keeps the book on the
    seeking route, and that is asserted instead. So on macOS, whose Converter is seeking-only for v0.9.0 (P04-F26), the
    ``continuous`` case is evidence of Cancel on the seeking fallback, never of the continuous route. The run's worker runs on its own thread as in the application. Once the
    interrupted book's first chapter is published and FFmpeg is encoding a later one, Cancel is clicked through the run's
    own control on the Tk thread: CANCELLED within 5 s of the click, every FFmpeg of the run reaped by then, the finished
    book's two chapters kept and valid, nothing of the interrupted book left, staged or published, the sources untouched."""
    continuous_qualified = m4b_continuous.build_refusal() is None
    tools, media = journey_media
    done_book = media.get("book-plain-m4b").path
    if route == "continuous":
        monkeypatch.setattr(m4b_continuous, "MIN_SAVED_PREFIX_SECONDS", float("-inf"))
        late_book = continuous_book
    else:
        late_book = media.get("book-long-m4b").path
    sources = {path: sha256(path) for path in (done_book, late_book)}
    panel = make_panel()
    add_books(panel, done_book, late_book)
    panel.rb_split.invoke()
    assert panel.var_mode.get() == ConversionMode.SPLIT.value
    panel.start_convert()
    params = StubThread.started[-1].args[0]
    folder = tmp_path / "out"
    ended: dict = {}

    def worker() -> None:
        try:
            with mock.patch.object(output_paths, "reserve_run_directory", side_effect=_reservation(folder)):
                panel.convert_worker(params)
        except BaseException as exc:  # noqa: BLE001 - judged below
            ended["error"] = exc

    thread = threading.Thread(target=worker, name="d901r2-converter-run", daemon=True)
    thread.start()
    clicked = None
    try:
        def encoding() -> list:
            """A chapter's encoder at work: on the continuous route the book's decoder runs between chapters too."""
            return [proc for command, proc in list(children)
                    if is_ffmpeg(command) and kind_of(command) != "decoder" and proc.poll() is None]

        def a_late_chapter_is_encoding() -> bool:
            return (panel.jobs.state is jc.JobState.RUNNING and bool(encoding())
                    and any(name.split("/")[-1].startswith("01 - ") for name in published(folder)
                            if f"/{late_book.stem}/" in f"/{name}"))

        pump_until(panel, a_late_chapter_is_encoding, REACH_LATE_CHAPTER_S,
                   "the interrupted book's first chapter never finished with a later one encoding")
        at_click = {"published": published(folder),
                    "running": sorted(kind_of(command) for command, proc in list(children)
                                      if is_ffmpeg(command) and proc.poll() is None)}
        button = panel.jobs.controls.buttons[jc.JobAction.CANCEL]
        assert at_click["running"] and not button.instate(["disabled"]), at_click
        if route == "continuous" and continuous_qualified:
            assert {"decoder", "encoder"} <= set(at_click["running"]), f"both of the route's processes run: {at_click}"
        clicked = time.monotonic()
        button.invoke()
        settled = pump_until(panel, lambda: panel.jobs.state is jc.JobState.CANCELLED, CANCEL_BUDGET_S + 10.0,
                             f"the run never reached CANCELLED; it is {panel.jobs.state}")
        left_running = [proc.pid for _command, proc in list(children) if proc.poll() is None]
    finally:
        if clicked is None:
            panel.cancel()  # whatever failed above, the run does not outlive the test
        deadline = time.monotonic() + WAIT
        while thread.is_alive() and time.monotonic() < deadline:
            panel._pump.tick()
            thread.join(0.05)
        panel._pump.tick()
    seconds = settled - clicked
    assert not thread.is_alive() and "error" not in ended, ended
    assert seconds <= CANCEL_BUDGET_S, f"CANCELLED {seconds:.2f} s after the click"
    assert left_running == [], f"FFmpeg still running when the run said CANCELLED: {left_running}"
    assert panel.run_result.cancelled
    if route == "continuous":
        took = panel.run_plan.items[1].continuous is not None
        assert took is continuous_qualified, "continuous only on a build qualified for it; otherwise the seeking route"
    after = published(folder)
    kept = [folder / name for name in after if "/Plain Book/" in f"/{name}" and name.endswith(".mp3")]
    assert len(kept) == 2, after
    for output, section in zip(sorted(kept), media.entries["book-plain-m4b"]["sections"]):
        report = oracle.Report()
        oracle.inspect_audio(tools, output, report, label=output.name, codec="mp3", duration=section["seconds"],
                             duration_tolerance=0.06)
        assert report.failed == [], report.failed
    leftovers = [path.relative_to(folder).as_posix() for path in folder.rglob("*")
                 if path.is_file() and late_book.stem in path.parts]
    assert leftovers == [], f"the interrupted book left {leftovers}, staged or published"
    assert {path: sha256(path) for path in sources} == sources, "the sources are untouched"
