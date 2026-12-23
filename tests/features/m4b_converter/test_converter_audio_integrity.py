"""The M4B Converter publishes only complete audio (v0.9.0 P06-D).

Until P06-D a damaged book converted "successfully". FFmpeg's decoder dropped every frame it could not read, the encode
went on and exited 0, and the produced file was judged by a 3 % allowance on its header's duration -- nothing under one
second was judged at all, and a file that could not be measured was passed. One bad AAC frame lost 1,024 samples, 43 lost
44,032, a book cut short by 2.9 % lost 1.7 s; all were published and the run said SUCCEEDED (evidence:
``files/dev-work/p06d/``).

What replaced it, each held here against real FFmpeg and media generated in ``tmp_path`` (no committed media):

* **FFmpeg's own decoder is strict** (``commands.STRICT_DECODE``, ``-max_error_rate 0``): a frame it rejects fails the
  output with a message that says the source is damaged, on the whole-book and the seeking routes alike.
* **A file cut short is refused at preflight** (``plan.missing_tail``): its index still promises the whole book and
  FFmpeg converts it to the cut without a word, so the probe reads where its audio really ends.
* **Every output is measured by decoding it** (``processing.decoded_seconds``: an owned, stoppable child) and must hold
  what the plan froze from the source's own facts (``ItemPlan.expected_audio``) within ``allowed_difference`` -- one
  HE-AAC frame, and one more per minute, the legitimate timing measured (a book stream-copied from joined pieces) --
  and at most ``EXCESS_SECONDS`` more, at any length.
* **An output whose length cannot be established is refused**, never assumed good.

Every refusal has its control: the same route, with sound media, publishes, and decodes to exactly what it should.
"""

from __future__ import annotations

import ast
import hashlib
import json
import subprocess
import sys
import unittest.mock as mock
from pathlib import Path

import pytest

from act.core import jobs as jc
from act.core import output_paths
from act.core.cancellation import ConversionCancelled
from act.media.ffmpeg import utils as ffmpeg_utils
from act.media.m4b import execution as m4b_execution
from act.media.m4b.probe import AudioStreamFacts
from act.features.m4b_converter import commands as m4b_commands
from act.features.m4b_converter import panel as m4b_converter
from act.features.m4b_converter import plan as m4b_plan
from act.features.m4b_converter import processing as m4b_processing
from act.features.m4b_converter import worker as m4b_worker
from act.features.m4b_converter.metadata import MetadataMode
from act.features.m4b_converter.plan import ConversionMode
from act.features.m4b_converter.processing import SegmentWork, convert_segment

from test_m4b_continuous import _ThreadShim  # noqa: E402
from test_m4b_conversion_plan import StubThread, _reservation  # noqa: E402
from test_m4b_converter_importing import add_files  # noqa: E402
from test_m4b_converter_jobs import logger, make_panel, output_base, tk_root  # noqa: E402,F401  (fixtures)
from test_m4b_metadata import require_ffmpeg  # noqa: E402

SECONDS = (2.0, 2.0, 1.5)  # three chapters, each its own tone
TONES = (440, 660, 880)
RATE = 44100


# --------------------------------------------------------------------------- #
# Media: a chaptered AAC-LC book, and the same book with one frame damaged
# --------------------------------------------------------------------------- #


def _ff(*args: str) -> None:
    done = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-hide_banner", "-v", "error", "-y", *args],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    assert done.returncode == 0, done.stdout.decode("utf-8", "replace")[-800:]


def _packets(path: Path) -> list[tuple[int, int]]:
    """``(pos, size)`` of every audio packet, from FFprobe."""
    out = subprocess.run([ffmpeg_utils.ffprobe_cmd(), "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "packet=pos,size", "-of", "json", str(path)], stdout=subprocess.PIPE, check=True).stdout
    return [(int(p["pos"]), int(p["size"])) for p in json.loads(out)["packets"]]


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope="module")
def books(tmp_path_factory) -> dict:
    require_ffmpeg()
    w = tmp_path_factory.mktemp("integrity_media")
    parts = []
    for index, (seconds, tone) in enumerate(zip(SECONDS, TONES)):
        part = w / f"part{index}.wav"
        _ff("-f", "lavfi", "-i", f"sine=frequency={tone}:sample_rate={RATE}:duration={seconds}", "-ac", "2", str(part))
        parts.append(part)
    listing = w / "parts.txt"
    listing.write_text("".join(f"file '{part.as_posix()}'\n" for part in parts), encoding="utf-8")
    meta = w / "meta.txt"
    starts = [0.0]
    for seconds in SECONDS[:-1]:
        starts.append(starts[-1] + seconds)
    lines = [";FFMETADATA1", "title=Integrity", "artist=Fixture Author"]
    for index, start in enumerate(starts):
        end = start + SECONDS[index]
        lines += ["[CHAPTER]", "TIMEBASE=1/1000", f"START={round(start * 1000)}", f"END={round(end * 1000)}",
                  f"title=Chapter {index + 1}"]
    meta.write_text("\n".join(lines) + "\n", encoding="utf-8")
    sound = w / "Sound.m4b"
    _ff("-f", "concat", "-safe", "0", "-i", str(listing), "-i", str(meta), "-map", "0:a", "-map_metadata", "1",
        "-map_chapters", "1", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(sound))

    # One packet in the middle of chapter 2 overwritten with zeros: the container still reads, the decoder rejects the
    # frame, and FFmpeg's default is to drop it and exit 0.
    damaged = w / "Damaged.m4b"
    data = bytearray(sound.read_bytes())
    packets = _packets(sound)
    middle = next(index for index, (pos, size) in enumerate(packets) if index * 1024 / RATE > SECONDS[0] + 0.5)
    pos, size = packets[middle]
    data[pos:pos + size] = bytes(size)
    damaged.write_bytes(bytes(data))
    return {"dir": w, "sound": sound, "damaged": damaged, "starts": tuple(starts)}


def facts(path: Path) -> dict:
    out = subprocess.run([ffmpeg_utils.ffprobe_cmd(), "-v", "error", "-select_streams", "a:0", "-show_entries",
                          "stream=duration_ts,time_base,start_pts,sample_rate:format=duration", "-of", "json", str(path)],
                         stdout=subprocess.PIPE, check=True).stdout
    return json.loads(out)


def declared(path: Path) -> tuple[tuple[float, float], int]:
    """What the production plan freezes for *path*: the declared audio extent and the sample rate."""
    stream = facts(path)["streams"][0]
    extent = m4b_plan.declared_audio(AudioStreamFacts(
        audio_streams=1, sample_rate=int(stream["sample_rate"]), time_base=stream["time_base"],
        start_pts=int(stream.get("start_pts", 0)), duration_ts=int(stream["duration_ts"])))
    assert extent is not None
    return extent, int(stream["sample_rate"])


def work_for(source: Path, destination: Path, *, span=None, expected=None, **kwargs) -> SegmentWork:
    extent, rate = declared(source)
    if expected is None:
        expected = (extent[1] - extent[0]) if span is None else min(span[1], extent[1]) - span[0]
    return SegmentWork(source=source, destination=destination, expected_duration=expected, quality=6,
                       metadata_mode=MetadataMode.PRESERVE, tags={"album": "Integrity"}, span=span,
                       sample_rate=rate, **kwargs)


def run(work: SegmentWork, **kwargs):
    kwargs.setdefault("measure", m4b_worker.measured_duration)
    return convert_segment(work, ffmpeg=ffmpeg_utils.ffmpeg_cmd(), cancelled=lambda: False,
                           sources=(work.source,), poll_seconds=0.01, **kwargs)


def decoded_samples(path: Path) -> int:
    """Independent count: every sample FFmpeg decodes, read off a raw PCM pipe."""
    out = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-i", str(path), "-map", "0:a:0", "-ac", "1",
                          "-f", "s16le", "-acodec", "pcm_s16le", "-"], stdout=subprocess.PIPE, check=True).stdout
    return len(out) // 2


def leftovers(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.rglob("*") if p.name.startswith(output_paths.TEMP_SIBLING_PREFIX))


# --------------------------------------------------------------------------- #
# Strict decoding: one damaged frame fails the output, whole and split
# --------------------------------------------------------------------------- #


def test_the_damaged_fixture_is_what_it_claims(books):
    """The control for everything below: FFmpeg's default really does drop the frame and exit 0."""
    plain = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-i", str(books["damaged"]), "-f", "null", "-"],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    strict = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", *m4b_commands.STRICT_DECODE,
                             "-i", str(books["damaged"]), "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    sound = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", *m4b_commands.STRICT_DECODE,
                            "-i", str(books["sound"]), "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    assert plain.returncode == 0 and plain.stderr, "the default drops the frame and still succeeds"
    assert strict.returncode == m4b_commands.DECODE_ERRORS_EXIT
    assert sound.returncode == 0 and not sound.stderr
    assert decoded_samples(books["damaged"]) < decoded_samples(books["sound"]), "audio really is lost"


def test_a_sound_whole_book_publishes_exactly_its_audio(books, tmp_path):
    work = work_for(books["sound"], tmp_path / "run" / "Sound.mp3")
    outcome = run(work)
    assert outcome.finalised, outcome.message
    extent, rate = declared(books["sound"])
    assert decoded_samples(work.destination) == round((extent[1] - extent[0]) * rate)
    assert abs(outcome.measured - work.expected_duration) < 1 / rate
    assert leftovers(tmp_path) == []


def test_a_damaged_whole_book_is_refused_and_publishes_nothing(books, tmp_path):
    before = _digest(books["damaged"])
    work = work_for(books["damaged"], tmp_path / "run" / "Damaged.mp3")
    outcome = run(work)
    assert outcome.failed
    assert "could not be decoded" in outcome.message and "damaged" in outcome.message, outcome.message
    assert f"exited {m4b_commands.DECODE_ERRORS_EXIT}" in outcome.detail
    assert not work.destination.exists() and list(work.destination.parent.iterdir()) == []
    assert _digest(books["damaged"]) == before, "the source is never modified"


@pytest.mark.parametrize("chapter, publishes", [(0, True), (1, False)], ids=["before-the-damage", "the-damaged-chapter"])
def test_on_the_seeking_route_only_the_chapter_holding_the_damage_is_refused(books, tmp_path, chapter, publishes):
    starts = books["starts"]
    span = (starts[chapter], starts[chapter] + SECONDS[chapter])
    work = work_for(books["damaged"], tmp_path / "run" / f"0{chapter + 1}.mp3", span=span)
    outcome = run(work)
    assert outcome.finalised is publishes, outcome.message
    if publishes:
        assert decoded_samples(work.destination) == round(SECONDS[chapter] * RATE)
    else:
        assert "could not be decoded" in outcome.message and not work.destination.exists()
    assert leftovers(tmp_path) == []


def test_strict_decoding_is_on_every_command_ffmpeg_decodes_itself_and_nowhere_else():
    common = dict(ffmpeg="ff", source="in.m4b", destination="out.mp3", quality=2)
    for argv in (m4b_commands.whole_book_argv(**common), m4b_commands.segment_argv(start=0.0, end=1.0, **common)):
        assert list(m4b_commands.STRICT_DECODE) == argv[argv.index("-max_error_rate"):argv.index("-max_error_rate") + 2]
        assert argv.index("-max_error_rate") < argv.index("-i")
    for argv in (m4b_commands.whole_book_argv(decoder_args=("-c:a", "aac_at"), **common),
                 m4b_commands.segment_argv(start=0.0, end=1.0, decoder_args=("-c:a", "aac_at"), **common),
                 m4b_commands.pcm_argv(ffmpeg="ff", pcm_args=("-f", "s16le"), destination="o.mp3", quality=2),
                 m4b_commands.attach_artwork_argv(ffmpeg="ff", audio="a.mp3", artwork_source="in.m4b",
                                                  artwork_stream=1, destination="o.mp3")):
        assert "-max_error_rate" not in argv, argv


# --------------------------------------------------------------------------- #
# The length check: decoded, against the frozen expectation, at any length
# --------------------------------------------------------------------------- #


def test_audio_missing_without_a_decoder_error_is_refused_and_a_framing_difference_is_not(books, tmp_path):
    """A source whose index promises more than it holds: the encode is clean, the output is short of what was planned.

    The plan's expectation is raised past the real audio by just more than the allowance, and by just less (one AAC
    frame, the largest legitimate difference found): the first is refused, the second publishes.
    """
    extent, rate = declared(books["sound"])
    length = extent[1] - extent[0]
    allowance = m4b_processing.allowed_difference(length + 1.0, rate)
    over = run(work_for(books["sound"], tmp_path / "over" / "Book.mp3", expected=length + allowance + 2 / rate))
    assert over.failed and "part of the audio is missing" in over.message, over.message
    assert not (tmp_path / "over" / "Book.mp3").exists()
    within = run(work_for(books["sound"], tmp_path / "within" / "Book.mp3", expected=length + 1024 / rate))
    assert within.finalised, within.message


def test_a_short_span_is_judged_like_a_long_one(books, tmp_path):
    """No floor: before P06-D nothing at or under one second was judged at all."""
    span = (0.25, 0.65)
    sound = run(work_for(books["sound"], tmp_path / "a" / "Short.mp3", span=span))
    assert sound.finalised and decoded_samples(tmp_path / "a" / "Short.mp3") == round(0.4 * RATE)
    short = run(work_for(books["sound"], tmp_path / "b" / "Short.mp3", span=span, expected=0.6))
    assert short.failed and not (tmp_path / "b" / "Short.mp3").exists()


#: 600 s at 44.1 kHz: one HE-AAC frame and ten more, 22,528 samples (0.5108 s), either way; 0.5 s more on the long side.
ALLOWED_600 = 11 * 2048 / 44100


@pytest.mark.parametrize("measured, refused", [
    pytest.param(None, True, id="unmeasurable"),
    pytest.param(600.0, False, id="exact"),
    pytest.param(600.0 - ALLOWED_600 + 1 / 44100, False, id="just-inside-short"),
    pytest.param(600.0 - ALLOWED_600 - 1 / 44100, True, id="just-outside-short"),
    pytest.param(600.155, False, id="decoder-end-padding"),
    pytest.param(600.0 + ALLOWED_600 + m4b_processing.EXCESS_SECONDS + 0.01, True, id="too-long"),
])
def test_the_bounds(measured, refused):
    work = SegmentWork(source=Path("a.m4b"), destination=Path("b.mp3"), expected_duration=600.0, quality=2,
                       metadata_mode=MetadataMode.PRESERVE, sample_rate=44100)
    assert (m4b_processing.length_problem(measured, work) is not None) is refused


def test_the_allowance_is_counted_in_the_sources_own_samples():
    low = SegmentWork(source=Path("a.m4b"), destination=Path("b.mp3"), expected_duration=10.0, quality=2,
                      metadata_mode=MetadataMode.PRESERVE, sample_rate=16000)
    high = SegmentWork(source=Path("a.m4b"), destination=Path("b.mp3"), expected_duration=10.0, quality=2,
                       metadata_mode=MetadataMode.PRESERVE, sample_rate=48000)
    short = 10.0 - 0.1  # 1,600 samples at 16 kHz, 4,800 at 48 kHz; allowed: 2,389 samples at either rate
    assert m4b_processing.length_problem(short, low) is None
    assert m4b_processing.length_problem(short, high) is not None
    unknown = SegmentWork(source=Path("a.m4b"), destination=Path("b.mp3"), expected_duration=10.0, quality=2,
                          metadata_mode=MetadataMode.PRESERVE)
    allowed = m4b_processing.allowed_difference(10.0, None)
    assert allowed == m4b_processing.allowed_difference(10.0, m4b_processing.FALLBACK_SAMPLE_RATE)
    assert m4b_processing.length_problem(10.0 - allowed + 0.001, unknown) is None
    assert m4b_processing.length_problem(10.0 - allowed - 0.001, unknown) is not None


def test_one_frame_a_minute_is_the_legitimate_timing_of_a_joined_book_and_no_more():
    """The gate's long book, stream-copied from one 60 s piece 60 times, decodes without an error 1.35 s short of the
    3601.37 s its timeline declares (measured, v0.9.0 P06-D): 60,496 samples, 1,008 a join. Whole and per 900 s chapter,
    that is inside the allowance; the same shortfall in a book a tenth as long is not."""
    def work(expected):
        return SegmentWork(source=Path("a.m4b"), destination=Path("b.mp3"), expected_duration=expected, quality=2,
                           metadata_mode=MetadataMode.PRESERVE, sample_rate=44100)

    assert m4b_processing.length_problem(3600.021406, work(3601.369977)) is None
    assert m4b_processing.length_problem(900.0 - 15 * 1008 / 44100, work(900.0)) is None
    assert m4b_processing.length_problem(360.0 - 1.35, work(360.0)) is not None


def test_an_output_whose_length_cannot_be_established_is_never_published(books, tmp_path):
    work = work_for(books["sound"], tmp_path / "run" / "Book.mp3")
    outcome = run(work, measure=lambda path: None)
    assert outcome.failed and "could not be confirmed" in outcome.message
    assert not work.destination.exists() and leftovers(tmp_path) == []


# --------------------------------------------------------------------------- #
# A file cut short: refused at preflight
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def cut(books) -> Path:
    """The sound book cut at a packet boundary inside its last chapter: the index, at the front, still promises it all."""
    packets = _packets(books["sound"])
    at = next(pos for index, (pos, _size) in enumerate(packets) if index * 1024 / RATE > SECONDS[0] + SECONDS[1] + 0.5)
    target = books["dir"] / "Cut.m4b"
    target.write_bytes(books["sound"].read_bytes()[:at])
    return target


def test_a_file_cut_at_a_packet_boundary_is_silent_to_ffmpeg(books, cut):
    """The control for the preflight read: FFmpeg decodes the cut file to the cut, exits 0 and says nothing, however
    strict -- so neither the decoder nor any exit status can see it."""
    for options in ((), m4b_commands.STRICT_DECODE, ("-xerror",)):
        done = subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", *options, "-i", str(cut), "-f", "null", "-"],
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        assert done.returncode == 0 and not done.stderr, options
    assert decoded_samples(cut) < decoded_samples(books["sound"]) - RATE // 2
    assert facts(cut)["format"]["duration"] == facts(books["sound"])["format"]["duration"], "it still declares it all"


def test_the_worker_measures_the_audio_that_decodes_not_what_the_header_claims(books, cut):
    """The cut file's header still claims the whole book. What the worker measures is the audio that is there, by the
    independent sample count -- a header read would report the claim."""
    claimed = float(facts(cut)["format"]["duration"])
    measured = m4b_worker.measured_duration(cut)
    assert measured is not None
    assert abs(measured - decoded_samples(cut) / RATE) < 0.05
    assert measured < claimed - 0.5


def test_the_probe_reads_where_the_audio_really_ends(books, cut):
    from act.media.m4b import probe as m4b_probe

    sound, short = m4b_probe.probe_source(books["sound"]), m4b_probe.probe_source(cut)
    assert m4b_plan.missing_tail(sound) is None
    assert abs(sound.audio_tail - sound.probe.duration) < 1 / RATE
    assert short.probe.ok and short.probe.duration == sound.probe.duration
    reason = m4b_plan.missing_tail(short)
    assert reason is not None and "missing" in reason, reason
    assert short.audio_tail < sum(SECONDS) - 0.5


#: What FFprobe was measured answering for the tail of a whole file, with exit 0 and nothing on stderr: no packets
#: (2 of 12,744 identical reads, v0.9.0 P08-E), and one answer like it refused a complete book as cut short.
NOTHING = '{"packets": []}'
STOPS_EARLY = '{"packets": [{"pts_time": "3.000000", "duration_time": "0.023220"}]}'
REAL = None


def _tail_runner(*replies):
    """A runner that reads for real, except that each tail read takes the next of *replies* while they last."""
    from act.runtime.process import subprocess_utils as sp

    asked, waiting = [], list(replies)

    def runner(argv):
        if "-read_intervals" in argv:
            asked.append(argv)
            reply = waiting.pop(0) if waiting else REAL
            if reply is not REAL:
                return reply
        return sp.check_output(argv)

    return runner, asked


@pytest.mark.parametrize("answer", [NOTHING, STOPS_EARLY], ids=["empty", "early"])
def test_one_short_tail_read_does_not_refuse_a_complete_book(books, answer):
    from act.media.m4b import probe as m4b_probe

    runner, asked = _tail_runner(answer)
    report = m4b_probe.probe_source(books["sound"], runner=runner)
    assert m4b_plan.missing_tail(report) is None
    assert len(asked) == 2, "an answer that stops short is read once more"
    assert abs(report.audio_tail - report.probe.duration) < 1 / RATE


def test_a_complete_book_is_read_for_its_end_only_once(books):
    from act.media.m4b import probe as m4b_probe

    runner, asked = _tail_runner()
    assert m4b_plan.missing_tail(m4b_probe.probe_source(books["sound"], runner=runner)) is None
    assert len(asked) == 1


@pytest.mark.parametrize("second", [REAL, NOTHING, "not json"], ids=["agrees", "empty", "unreadable"])
def test_a_cut_file_is_still_refused_after_the_second_read(books, cut, second):
    """The second read can only move the end further: neither agreement nor an answer that does not read lifts the
    refusal."""
    from act.media.m4b import probe as m4b_probe

    runner, asked = _tail_runner(REAL, second)
    report = m4b_probe.probe_source(cut, runner=runner)
    assert len(asked) == 2
    reason = m4b_plan.missing_tail(report)
    assert reason is not None and "missing" in reason, reason


def test_two_short_tail_reads_in_a_row_still_refuse_a_complete_book(books):
    """The known limit of the second read (v0.9.0 P08-E), kept safe on purpose: with nothing that shows the end of the book, it
    is refused, never converted on trust. No third read and no tolerance."""
    from act.media.m4b import probe as m4b_probe

    for second in (NOTHING, "not json"):
        runner, asked = _tail_runner(NOTHING, second)
        reason = m4b_plan.missing_tail(m4b_probe.probe_source(books["sound"], runner=runner))
        assert len(asked) == 2 and reason is not None and "missing" in reason, (second, reason)


def test_cancel_during_the_second_tail_read_is_the_runs_cancel_and_not_an_answer(books):
    """The second read goes through the run's own runner like the first, so Cancel stops it, and its Cancel is raised: taken
    for a read that did not read, it would leave the short first answer and report a complete book as cut short."""
    from act.media.m4b import probe as m4b_probe
    from act.media.m4b.probe import ConversionCancelled

    runner, asked = _tail_runner(NOTHING)

    def cancelling(argv):
        if "-read_intervals" in argv and asked:
            raise ConversionCancelled("cancelled during the second read")
        return runner(argv)

    with pytest.raises(ConversionCancelled):
        m4b_probe.probe_source(books["sound"], runner=cancelling)
    assert len(asked) == 1


def test_a_cut_file_is_refused_before_anything_is_reserved(books, cut, make_panel, monkeypatch, tmp_path):
    source, = _book_copies(books, tmp_path / "src", Cut="sound")
    source.write_bytes(cut.read_bytes())
    before = _digest(source)
    StubThread.started = []
    monkeypatch.setattr(m4b_converter, "threading", _ThreadShim())
    panel = make_panel()
    add_files(panel, source)
    params = _start(panel)
    with mock.patch.object(output_paths, "reserve_run_directory",
                           side_effect=AssertionError("an incomplete book reserved a run folder")):
        panel.convert_worker(params)
    panel._pump.tick()
    assert panel.run_result.state is not jc.JobState.SUCCEEDED
    assert panel.run_result.succeeded_count == 0 and panel.run_result.failed_count == 1
    assert panel.run_plan.items == () and panel.run_plan.run_directory is None
    unusable, = panel.run_plan.unusable
    assert unusable.reason == m4b_plan.INCOMPLETE_SOURCE and not unusable.retryable
    assert "incomplete" in unusable.message and "missing" in unusable.detail
    assert _digest(source) == before


# --------------------------------------------------------------------------- #
# A book stream-copied from joined pieces: legitimate timing, published
# --------------------------------------------------------------------------- #


@pytest.fixture(scope="module")
def joined(books) -> Path:
    """Three copies of a 20 s piece joined by stream copy, as the gate's long book is built: two joins whose priming
    the decoder skips without an error, so it decodes a little short of the timeline it declares."""
    w = books["dir"]
    piece = w / "piece.m4a"
    _ff("-f", "lavfi", "-i", f"sine=frequency=500:sample_rate={RATE}:duration=20", "-ac", "2", "-c:a", "aac",
        "-b:a", "96k", str(piece))
    meta = w / "joined.txt"
    lines = [";FFMETADATA1", "title=Joined", "[CHAPTER]", "TIMEBASE=1/1000", "START=0", "END=30000", "title=One",
             "[CHAPTER]", "TIMEBASE=1/1000", "START=30000", "END=60000", "title=Two"]
    meta.write_text("\n".join(lines) + "\n", encoding="utf-8")
    target = w / "Joined.m4b"
    _ff("-stream_loop", "2", "-i", str(piece), "-i", str(meta), "-map", "0:a", "-map_metadata", "1", "-map_chapters", "1",
        "-c", "copy", "-bitexact", "-f", "ipod", str(target))
    return target


def test_a_joined_book_publishes_whole_and_split(joined, make_panel, monkeypatch, tmp_path):
    extent, rate = declared(joined)
    shortfall = (extent[1] - extent[0]) - decoded_samples(joined) / rate
    assert shortfall * rate >= 300, "the control: it really decodes short of what it declares (672 samples measured)"
    assert subprocess.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", *m4b_commands.STRICT_DECODE, "-i", str(joined),
                           "-f", "null", "-"], stdout=subprocess.PIPE, stderr=subprocess.PIPE).stderr == b"", "and silently"
    for split in (False, True):
        panel = _real_run(make_panel, monkeypatch, tmp_path / ("split" if split else "whole"), [joined], split=split)
        assert panel.run_result.state is jc.JobState.SUCCEEDED, [r.display_message for r in panel.run_result.failures.records]
        assert len(_outputs(panel)) == (2 if split else 1)
    assert leftovers(tmp_path) == []


def test_the_expectation_comes_from_the_source_and_not_the_output():
    """Whole: the audio the stream declares. Fragment: its span, ending early only where that audio ends."""
    facts_ = AudioStreamFacts(audio_streams=1, sample_rate=44100, time_base="1/44100", start_pts=0, duration_ts=441000)
    assert m4b_plan.declared_audio(facts_) == (0.0, 10.0)
    for missing in (None, AudioStreamFacts(audio_streams=1), AudioStreamFacts(audio_streams=1, time_base="1/44100"),
                    AudioStreamFacts(audio_streams=1, duration_ts=10, time_base="0/1")):
        assert m4b_plan.declared_audio(missing) is None
    segments = [m4b_plan.SegmentPlan(order=1, start=0.0, end=6.0, title="a", destination=Path("1.mp3")),
                m4b_plan.SegmentPlan(order=2, start=6.0, end=10.5, title="b", destination=Path("2.mp3"))]

    def item(fragment, extent):
        return m4b_plan.ItemPlan(occurrence_id="x", source=Path("a.m4b"), source_root=None, relative_path=None,
                                 duration=10.5, chaptered=True, fragment=fragment, tags=None, picture=None,
                                 decoder_args=(), undecodable_xhe=False, codec_hint="aac", segments=tuple(segments),
                                 audio_extent=extent, sample_rate=44100)

    assert item(False, (0.0, 10.0)).expected_audio(segments[0]) == 10.0
    assert item(True, (0.0, 10.0)).expected_audio(segments[0]) == 6.0
    assert item(True, (0.0, 10.0)).expected_audio(segments[1]) == 4.0
    assert item(True, None).expected_audio(segments[1]) == 4.5


# --------------------------------------------------------------------------- #
# The measurement: decoded, owned, stoppable
# --------------------------------------------------------------------------- #


def test_the_measurement_decodes_the_file_and_leaves_nothing_behind(books, tmp_path):
    work = work_for(books["sound"], tmp_path / "run" / "Book.mp3")
    assert run(work).finalised
    seconds = m4b_processing.decoded_seconds(work.destination)
    assert seconds is not None and round(seconds * RATE) == decoded_samples(work.destination)
    assert leftovers(tmp_path) == [], "its progress record and diagnostics are removed"


def test_a_file_that_does_not_decode_cleanly_has_no_length(tmp_path):
    require_ffmpeg()
    broken = tmp_path / "Broken.mp3"
    broken.write_bytes(b"ID3" + bytes(64) + b"not audio at all" * 200)
    assert m4b_processing.decoded_seconds(broken) is None
    assert leftovers(tmp_path) == []


def test_cancel_stops_the_measurement_and_nothing_is_published(books, tmp_path):
    work = work_for(books["sound"], tmp_path / "run" / "Book.mp3")
    assert run(work).finalised
    seen = []

    def spawn(argv, **kwargs):
        seen.append(list(argv))
        return m4b_execution.sp.popen(argv, **kwargs)

    with pytest.raises(ConversionCancelled):
        m4b_processing.decoded_seconds(work.destination, cancelled=lambda: True, popen=spawn)
    assert seen and "-xerror" in seen[0], "the measurement really started a decode"
    assert leftovers(tmp_path) == []

    second = work_for(books["sound"], tmp_path / "again" / "Book.mp3")
    outcome = run(second, measure=lambda path: m4b_processing.decoded_seconds(path, cancelled=lambda: True))
    assert outcome.cancelled and not second.destination.exists() and leftovers(tmp_path) == []


def test_the_worker_measures_through_the_decoder_bound_to_the_runs_latch():
    """**Structural.** The worker hands the executor its decoded measurement, bound to the same latch every child of
    the run is stopped by -- not the header read it used before P06-D."""
    source = Path(m4b_worker.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    measured = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "measured_duration")
    # The call itself, not the name: the docstring names ``decoded_seconds`` too, so a substring check passes vacuously.
    body = ast.Module(body=[node for node in measured.body if not (isinstance(node, ast.Expr)
                                                                    and isinstance(node.value, ast.Constant))],
                      type_ignores=[])
    calls = [ast.unparse(node.func) for node in ast.walk(body) if isinstance(node, ast.Call)]
    assert calls == ["m4b_processing.decoded_seconds"], calls
    assert "probe_audio_stream" not in source
    call = next(node for node in ast.walk(tree) if isinstance(node, ast.Call)
                and ast.unparse(node.func) == "m4b_processing.convert_segment")
    measure = next(keyword.value for keyword in call.keywords if keyword.arg == "measure")
    assert ast.unparse(measure) == "lambda path: measured_duration(path, cancelled=interrupted)"
    work = next(node for node in ast.walk(tree) if isinstance(node, ast.Call)
                and ast.unparse(node.func) == "m4b_processing.SegmentWork")
    expected = next(keyword.value for keyword in work.keywords if keyword.arg == "expected_duration")
    assert ast.unparse(expected) == "item.expected_audio(segment)"


# --------------------------------------------------------------------------- #
# Through the real panel and worker: numbering, rollback, Retry Failed
# --------------------------------------------------------------------------- #


def _book_copies(books, folder: Path, **names: str) -> list[Path]:
    """Copies of the generated books under the names a run should show (``A="sound"`` -> ``A.m4b``)."""
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    for name, which in names.items():
        target = folder / f"{name}.m4b"
        target.write_bytes(books[which].read_bytes())
        made.append(target)
    return made


def _track(path: Path) -> str | None:
    from mutagen.id3 import ID3
    frame = ID3(str(path)).get("TRCK")
    return None if frame is None else str(frame.text[0])


def _start(panel):
    panel.start_convert()
    assert StubThread.started, "the worker was never handed a run"
    return StubThread.started[-1].args[0]


def _real_run(make_panel, monkeypatch, tmp_path, sources, *, split=False):
    StubThread.started = []
    monkeypatch.setattr(m4b_converter, "threading", _ThreadShim())
    monkeypatch.setattr(m4b_converter.sp, "reveal_in_file_manager", lambda target: None)
    panel = make_panel()
    add_files(panel, *sources)
    panel.var_auto_num.set(True)
    panel.var_start_num.set(1)
    panel.var_mode.set((ConversionMode.SPLIT if split else ConversionMode.WHOLE).value)
    params = _start(panel)
    with mock.patch.object(output_paths, "reserve_run_directory", side_effect=_reservation(tmp_path / "out")):
        panel.convert_worker(params)
    panel._pump.tick()
    return panel


def _outputs(panel) -> list[Path]:
    return sorted(p for p in panel.run_plan.run_directory.rglob("*") if p.is_file())


def test_a_damaged_book_fails_alone_consumes_no_number_and_a_retry_repeats_the_same_plan(
        books, make_panel, monkeypatch, tmp_path):
    sources = _book_copies(books, tmp_path / "src", A="sound", B="damaged", C="sound")
    before = {path.name: _digest(path) for path in sources}
    probed = []
    real_probe = m4b_worker.m4b_probe.probe_source
    monkeypatch.setattr(m4b_worker.m4b_probe, "probe_source",
                        lambda path, **kwargs: probed.append(Path(path).name) or real_probe(path, **kwargs))
    panel = _real_run(make_panel, monkeypatch, tmp_path, sources)

    result, plan = panel.run_result, panel.run_plan
    assert result.state is jc.JobState.COMPLETED_WITH_FAILURES
    assert [p.name for p in _outputs(panel)] == ["A.mp3", "C.mp3"]
    assert [_track(p) for p in _outputs(panel)] == ["1", "2"], "the damaged book consumed no number"
    failure, = result.failures.records
    assert failure.retryable and "could not be decoded" in failure.display_message, failure.display_message
    assert sorted(probed) == ["A.m4b", "B.m4b", "C.m4b"]

    # Retry Failed repeats the frozen plan: no probe, no new folder, the same refusal, the same numbers.
    assert panel.jobs.controls.invoke(jc.JobAction.RETRY_FAILED) is True
    with mock.patch.object(output_paths, "reserve_run_directory",
                           side_effect=AssertionError("a retry reserved a run directory")):
        panel.convert_worker(StubThread.started[-1].args[0])
    panel._pump.tick()
    assert panel.run_plan is plan and sorted(probed) == ["A.m4b", "B.m4b", "C.m4b"]
    assert [p.name for p in _outputs(panel)] == ["A.mp3", "C.mp3"]
    assert [_track(p) for p in _outputs(panel)] == ["1", "2"]
    assert panel.run_result.failures.records[0].retryable
    assert leftovers(tmp_path) == []
    assert {path.name: _digest(path) for path in sources} == before


def test_a_damaged_split_book_never_looks_complete_and_a_sound_one_is_exact(books, make_panel, monkeypatch, tmp_path):
    sound, damaged = _book_copies(books, tmp_path / "src", Sound="sound", Damaged="damaged")
    panel = _real_run(make_panel, monkeypatch, tmp_path, [sound, damaged], split=True)
    assert panel.run_result.state is jc.JobState.COMPLETED_WITH_FAILURES
    published = _outputs(panel)
    assert [p.relative_to(panel.run_plan.run_directory).as_posix() for p in published] == [
        "Sound/01 - Chapter 1.mp3", "Sound/02 - Chapter 2.mp3", "Sound/03 - Chapter 3.mp3"]
    for path, seconds in zip(published, SECONDS):
        assert decoded_samples(path) == round(seconds * RATE), path.name
    assert not (panel.run_plan.run_directory / "Damaged").exists(), "its finished chapter went back, and its folder"
    assert leftovers(tmp_path) == []
