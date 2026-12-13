"""Split MP3 headers must not determine Time edits or authorize publication.

The 2026-09-20 macOS failure was a CBR Info header still claiming 17,612
frames after a split left only 16,306; its companion held the other 1,306.
Both ffprobe duration and Mutagen believed the stale total. +0.1 preserved
all 425.940658 seconds, but validation expected 460.168571 and refused it.

Generate that shape at ten seconds, cutting only at a packet boundary. Use
raw decoded PCM length as the independent oracle, never the production
duration helper or a duration field. No private audiobook fixture is needed.
"""

from __future__ import annotations

import json
from pathlib import Path, PurePath

import pytest
from mutagen.id3 import ID3

from act.media.ffmpeg import utils as ffmpeg_utils
from act.runtime.process import subprocess_utils as sp
from act.core.importing.importing import ImportedFile, ImportRoot
from act.features.mp3 import processing as proc

from test_mp3_write_id3 import (  # noqa: F401 - shared fixtures
    _IDS, book, imported, junk_tag, observe, plan, png, reserve, sha, sources, workspace,
)
from test_mp3_combine import plan as combine_plan


needs_ffmpeg = pytest.mark.skipif(
    not ffmpeg_utils.have_ffmpeg(), reason="the pinned FFmpeg pair is unavailable")


def probe(path: Path, *options) -> dict:
    result = sp.run([ffmpeg_utils.ffprobe_cmd(), "-v", "error", *options,
                     "-of", "json", str(path)], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def header_duration(path: Path) -> float:
    return float(probe(path, "-show_entries", "format=duration")["format"]["duration"])


def pcm_duration(path: Path) -> float:
    rate = int(probe(path, "-select_streams", "a:0", "-show_entries",
                     "stream=sample_rate")["streams"][0]["sample_rate"])
    result = sp.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-xerror",
                     "-i", str(path), "-map", "0:a:0", "-ac", "1",
                     "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"],
                    capture_output=True, check=True)
    assert not result.stderr
    return len(result.stdout) / (2 * rate)


def cut_at_packet(path: Path, seconds: float) -> None:
    packets = probe(path, "-select_streams", "a:0", "-show_packets")["packets"]
    boundary = next(int(p["pos"]) for p in packets if float(p["pts_time"]) >= seconds)
    path.write_bytes(path.read_bytes()[:boundary])


@pytest.fixture(params=[(44100, 1, "cbr"), (24000, 2, "vbr")],
                ids=["mpeg1-mono-Info", "mpeg2-stereo-Xing"])
def split_source(sources, request):
    rate, channels, mode = request.param
    entry = imported(sources, "Book", "Author's Note.mp3", junk=False)
    path = entry.path
    encoding = ["-b:a", "64k"] if mode == "cbr" else ["-q:a", "2"]
    sp.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=10",
            "-ar", str(rate), "-ac", str(channels), "-c:a", "libmp3lame",
            *encoding, str(path)],
           check=True)
    assert (b"Info" if mode == "cbr" else b"Xing") in path.read_bytes()[:512]
    cut_at_packet(path, 8.0)
    actual = pcm_duration(path)
    assert 7.8 < actual < 8.1
    assert header_duration(path) > actual + 1.8, "fixture must retain a stale total"
    return entry, actual


@needs_ffmpeg
def test_duration_reads_headerless_audio_despite_a_discarded_bad_cover(tmp_path):
    path = tmp_path / "headerless.mp3"
    sp.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-y", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=2", "-c:a", "libmp3lame",
            "-write_xing", "0", str(path)], check=True)
    actual = pcm_duration(path)
    # Source covers are always discarded. The duration reader must decode
    # audio strictly without treating a junk APIC as broken audio.
    junk_tag(path, with_art=True)
    assert proc.ffprobe_duration_seconds(path) == pytest.approx(actual, abs=0.00005)


@needs_ffmpeg
@pytest.mark.parametrize("delta", [0.1, 0.0, -0.1])
def test_write_id3_uses_decoded_duration_for_all_time_modes(
        split_source, delta, reserve, tmp_path):
    source, actual = split_source
    before = sha(source.path)
    cover = png(tmp_path / "cover.png")
    entry = book([source], time_delta=str(delta), artwork=str(cover), album="Book")
    made = plan(workspace(entry), observe(entry), reserve)
    report = proc.write_id3_run(made)
    track = made.books[0].tracks[0]
    assert report.books[0].succeeded
    assert track.published.is_file()
    # Much tighter than the validation tolerance: -0.1 must really remove
    # samples, not silently leave the full file because the endpoint is stale.
    assert pcm_duration(track.published) == pytest.approx(actual + delta, abs=0.002)
    assert ID3(track.published).getall("APIC")[0].data == cover.read_bytes()
    assert sha(source.path) == before


@needs_ffmpeg
@pytest.mark.parametrize("safe", [False, True], ids=["FAST", "Safe"])
def test_combine_trims_every_constituent_on_the_decoded_timeline(
        split_source, reserve, monkeypatch, safe):
    source, actual = split_source
    before = sha(source.path)
    second = imported(source.path.parent, "Other", "second.mp3", seconds=3.0, with_art=False)
    second_duration = pcm_duration(second.path)
    entry = book([source, second], time_delta="-0.1", album="Book")
    made = combine_plan(workspace(entry), observe(entry), reserve)
    if safe:
        monkeypatch.setattr(proc, "fast_eligibility", lambda _: (False, "exercise Safe"))
    original_combine = proc._combine_constituents
    measured = []

    def inspect_constituents(book_plan, constituents, **kwargs):
        measured.extend(pcm_duration(p) for p in constituents)
        assert measured == pytest.approx([actual - 0.1, second_duration - 0.1], abs=0.002)
        return original_combine(book_plan, constituents, **kwargs)

    monkeypatch.setattr(proc, "_combine_constituents", inspect_constituents)
    report = proc.combine_run(made)
    assert report.books[0].succeeded
    assert len(measured) == 2
    out = made.books[0]
    # FAST may retain a small amount of encoder padding at the join.
    assert pcm_duration(out.combined_published) == pytest.approx(sum(measured), abs=0.08)
    lines = out.timestamps_published.read_text(encoding="utf-8").splitlines()
    assert f"@ {proc.seconds_to_hms(measured[0])} " in lines[1]
    assert sha(source.path) == before


@needs_ffmpeg
def test_excessive_trim_uses_actual_length_before_staging(split_source, reserve):
    source, actual = split_source
    entry = book([source], time_delta=str(-(actual + 0.1)))
    made = plan(workspace(entry), observe(entry), reserve)
    report = proc.write_id3_run(made)
    assert not report.books[0].succeeded
    assert report.books[0].result.failures.records[0].stage == "trim"
    assert not made.books[0].published_dir.exists()


@needs_ffmpeg
@pytest.mark.parametrize("damage", ["truncate-with-stale-header", "corrupt"])
def test_bad_staged_output_still_prevents_publication(
        split_source, reserve, monkeypatch, damage):
    source, actual = split_source
    before = sha(source.path)
    entry = book([source], time_delta="0.1")
    made = plan(workspace(entry), observe(entry), reserve)
    original_writer = proc._write_whitelist

    def damage_after_tags(book_plan, track, artwork):
        original_writer(book_plan, track, artwork)
        if damage == "corrupt":
            track.staged.write_bytes(b"not an MP3")
        else:
            cut_at_packet(track.staged, 4.0)
            # A header-only validator would falsely approve this damaged output.
            assert header_duration(track.staged) == pytest.approx(actual + 0.1, abs=0.002)
            assert pcm_duration(track.staged) < actual - 3

    monkeypatch.setattr(proc, "_write_whitelist", damage_after_tags)
    report = proc.write_id3_run(made)
    assert not report.books[0].succeeded
    assert report.books[0].result.failures.records[0].stage == "validate"
    assert not made.books[0].published_dir.exists()
    assert sha(source.path) == before


@pytest.mark.parametrize("code,out,err", [
    (1, "out_time_us=8000000\nprogress=end\n", ""),
    (0, "out_time_us=8000000\nprogress=end\n", "Error decoding frame"),
    (0, "out_time_us=8000000\nprogress=continue\n", ""),
    (0, "progress=end\n", ""),
    (0, "out_time_us=N/A\nprogress=end\n", ""),
    (0, "out_time_us=0\nprogress=end\n", ""),
    (0, "out_time_us=-1\nprogress=end\n", ""),
])
def test_duration_refuses_incomplete_or_failed_decode(monkeypatch, tmp_path, code, out, err):
    monkeypatch.setattr(ffmpeg_utils, "ffmpeg_cmd", lambda: "/proved/ffmpeg")
    monkeypatch.setattr(proc, "run_ff", lambda _: (code, out, err))
    source = tmp_path / "unused.mp3"
    source.write_bytes(b"not audio")
    assert proc.ffprobe_duration_seconds(source) is None


def test_trim_from_end_fails_safely_when_duration_is_unreadable(monkeypatch, tmp_path):
    """An unreadable duration must never be treated as zero-length: that would
    silently trim to ``-t 0.000000`` and hand back a near-empty file while
    still reporting success."""
    monkeypatch.setattr(proc, "ffprobe_duration_seconds", lambda _: None)
    ran: list = []

    def fake_run_ff(args):
        ran.append(args)
        return 0, "", ""

    monkeypatch.setattr(proc, "run_ff", fake_run_ff)
    log_dir = tmp_path / "logs"
    ok = proc.trim_from_end_mp3(Path("in.mp3"), 5.0, tmp_path / "out.mp3", log_dir)
    assert ok is False
    assert ran == [], "ffmpeg must never run against a fabricated zero-length duration"
    assert (log_dir / "ffmpeg_log.txt").exists()


@pytest.fixture
def joined_source(sources, tmp_path, monkeypatch):
    """Actual failing shape: raw concatenation of tagged 24 kHz mono segments.

    The independent oracle retains the first segment verbatim and starts each
    later segment at its first *audio packet*, omitting ID3 and the Info frame.
    No production parser or duration helper builds/measures that oracle.
    """
    from act.core import paths
    monkeypatch.setattr(paths, "RESOURCES_DIR", tmp_path / "runtime")
    entry = imported(sources, "Book", "Joined.mp3", junk=False)
    segments, playable = [], []
    for index in range(3):
        segment = tmp_path / f"segment-{index}.mp3"
        sp.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-y", "-f", "lavfi",
                "-i", f"sine=frequency={440 + index * 220}:duration=1",
                "-ar", "24000", "-ac", "1", "-c:a", "libmp3lame", "-b:a", "64k",
                str(segment)], check=True)
        data = segment.read_bytes()
        first_packet = int(probe(segment, "-select_streams", "a:0", "-show_packets")
                           ["packets"][0]["pos"])
        assert data.startswith(b"ID3") and b"Info" in data[:first_packet]
        segments.append(data)
        playable.append(data if index == 0 else data[first_packet:])
    entry.path.write_bytes(b"".join(segments))
    oracle = tmp_path / "oracle.mp3"
    oracle.write_bytes(b"".join(playable))
    return entry, pcm_duration(oracle), segments


@needs_ffmpeg
def test_join_metadata_is_not_an_audio_decode_failure(joined_source, tmp_path):
    source, actual, _ = joined_source
    before = sha(source.path)
    # Prove that the fixture exercises the real command's Header missing error.
    assert proc._decode_duration_seconds(source.path) is None
    assert proc.ffprobe_duration_seconds(source.path) == pytest.approx(actual, abs=0.00005)
    with proc._prepared_mp3(source.path, tmp_path) as prepared:
        assert prepared != source.path
        assert proc._decode_duration_seconds(prepared) == pytest.approx(actual, abs=0.00005)
    assert not prepared.exists()
    assert sha(source.path) == before


@needs_ffmpeg
@pytest.mark.parametrize("delta", [0.0, 0.1, -0.1])
def test_joined_source_write_id3_preserves_audio_and_signed_time(joined_source, reserve, delta):
    source, actual, _ = joined_source
    before = sha(source.path)
    entry = book([source], time_delta=str(delta), album="Joined Book", auto_number=True)
    made = plan(workspace(entry), observe(entry), reserve)
    report = proc.write_id3_run(made)
    track = made.books[0].tracks[0]
    assert report.books[0].succeeded
    assert pcm_duration(track.published) == pytest.approx(actual + delta, abs=0.002)
    assert ID3(track.published)["TIT2"].text == [track.title]
    assert sha(source.path) == before
    assert not list(made.reservation.run_directory.rglob("mp3-input-*"))


@needs_ffmpeg
@pytest.mark.parametrize("safe", [False, True], ids=["FAST", "Safe"])
def test_joined_source_combine_uses_the_same_audio_timeline(joined_source, reserve, monkeypatch, safe):
    source, actual, _ = joined_source
    before = sha(source.path)
    # A second occurrence must carry its own identity.
    from dataclasses import replace
    second = replace(source, occurrence_id=source.occurrence_id + "-second")
    entry = book([source, second], time_delta="-0.1", album="Joined Book")
    made = combine_plan(workspace(entry), observe(entry), reserve)
    if safe:
        monkeypatch.setattr(proc, "fast_eligibility", lambda _: (False, "exercise Safe"))
    report = proc.combine_run(made)
    assert report.books[0].succeeded
    result = made.books[0]
    assert pcm_duration(result.combined_published) == pytest.approx(2 * (actual - 0.1), abs=0.08)
    assert f"@ {proc.seconds_to_hms(actual - 0.1)} " in result.timestamps_published.read_text()
    assert sha(source.path) == before


@needs_ffmpeg
@pytest.mark.parametrize("damage", ["bad-tag-size", "oversized-tag", "audio-header", "audio-payload"])
def test_joined_source_damage_still_blocks_whole_book(joined_source, reserve, damage):
    source, _, segments = joined_source
    data = bytearray(source.path.read_bytes())
    boundary = len(segments[0])
    if damage == "bad-tag-size":
        data[boundary + 9] |= 128  # invalid synchsafe length, never remove it
    elif damage == "oversized-tag":
        # A plausible but corrupt tag size must not swallow an entire segment.
        claimed = len(segments[1]) + proc._id3_size(data[boundary:boundary + 10]) - 10
        data[boundary + 6:boundary + 10] = bytes((claimed >> n) & 127 for n in (21, 14, 7, 0))
    else:
        first_audio = boundary + int(probe(source.path.parents[2] / "segment-1.mp3",
                                          "-select_streams", "a:0", "-show_packets")
                                     ["packets"][0]["pos"])
        if damage == "audio-header":
            data[first_audio:first_audio + 4] = b"BAD!"
        else:
            # Invalid Layer III side information while retaining a valid header.
            data[first_audio + 4:first_audio + 13] = b"\xff" * 9
    source.path.write_bytes(data)
    before = sha(source.path)
    good = imported(source.path.parent.parent, "Other", "Good.mp3", junk=False)
    entry = book([good, source], album="Joined Book")
    made = plan(workspace(entry), observe(entry), reserve)
    report = proc.write_id3_run(made)
    assert not report.books[0].succeeded
    assert len(report.books[0].staged_ok) == 1
    assert report.books[0].result.failures.records[0].stage == "probe"
    assert not made.books[0].published_dir.exists()
    assert sha(source.path) == before


@needs_ffmpeg
@pytest.mark.parametrize("delta", [0.1, -0.1])
def test_joined_source_standalone_time_helpers(joined_source, tmp_path, delta):
    source, actual, _ = joined_source
    before = sha(source.path)
    target = tmp_path / "adjusted.mp3"
    if delta > 0:
        assert proc.add_silence_to_mp3(source.path, delta, target, tmp_path)
    else:
        assert proc.trim_from_end_mp3(source.path, -delta, target, tmp_path)
    assert pcm_duration(target) == pytest.approx(actual + delta, abs=0.002)
    assert sha(source.path) == before
    assert not list(tmp_path.glob("mp3-input-*"))


@needs_ffmpeg
def test_id3_signature_inside_audio_payload_is_never_removed(joined_source):
    source, _, _ = joined_source
    before = proc._embedded_metadata_ranges(source.path)
    packet = probe(source.path, "-select_streams", "a:0", "-show_packets")["packets"][2]
    data = bytearray(source.path.read_bytes())
    offset = int(packet["pos"]) + 40
    data[offset:offset + 10] = b"ID3\x04\x00\x00\x00\x00\x00#"
    source.path.write_bytes(data)
    assert proc._embedded_metadata_ranges(source.path) == before


# --------------------------------------------------------------------------- #
# FIX-MP3-01: timeline integrity. Allowances are codec quanta, not proportions;
# combined boundaries are found in the decoded audio, never recomputed.
# --------------------------------------------------------------------------- #
#
# The oracles here are independent of the production helpers: raw PCM through
# its own FFmpeg call, a normalised cross-correlation to find each constituent's
# seeded-noise marker in the published audio, and a byte-level Info/Xing patch.


def mono_pcm(path: Path):
    """Decoded mono PCM at the file's own rate, sequentially (never an input seek)."""
    import numpy as np
    rate = int(probe(path, "-select_streams", "a:0", "-show_entries",
                     "stream=sample_rate")["streams"][0]["sample_rate"])
    result = sp.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-xerror", "-i", str(path),
                     "-map", "0:a:0", "-ac", "1", "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1"],
                    capture_output=True, check=True)
    assert not result.stderr
    return np.frombuffer(result.stdout, dtype=np.int16).astype(np.float64), rate


def locate(template, signal) -> tuple[int, float]:
    """Best normalised cross-correlation lag of *template* in *signal*, and its score."""
    import numpy as np
    t = template - template.mean()
    size = 1 << (len(signal) + len(t)).bit_length()
    corr = np.fft.irfft(np.fft.rfft(signal, size) * np.conj(np.fft.rfft(t, size)), size)
    lags = len(signal) - len(t) + 1
    sums = np.concatenate(([0.0], np.cumsum(signal)))
    squares = np.concatenate(([0.0], np.cumsum(signal * signal)))
    n = len(t)
    window = sums[n:n + lags] - sums[:lags]
    energy = np.maximum(squares[n:n + lags] - squares[:lags] - window * window / n, 1e-9)
    score = corr[:lags] / (np.sqrt(energy) * np.sqrt((t * t).sum()))
    best = int(np.argmax(score))
    return best, float(score[best])


def marked(sources: Path, folder: str, name: str, seed: int, seconds: float, *,
           rate=44100, channels=2, encoding=("-q:a", "2")):
    """A source whose first and last 0.6 s are unique seeded noise around a tone."""
    path = sources / folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    graph = (f"anoisesrc=seed={seed}:d=0.6:a=0.5[a];sine=f={300 + 70 * seed}:d={seconds - 1.2}[b];"
             f"anoisesrc=seed={seed + 1000}:d=0.6:a=0.5[c];[a][b][c]concat=n=3:v=0:a=1[o]")
    sp.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-y", "-filter_complex", graph,
            "-map", "[o]", "-ar", str(rate), "-ac", str(channels), "-c:a", "libmp3lame",
            *encoding, str(path)], check=True)
    occurrence = _IDS.next_id("occurrence")
    return ImportedFile(occurrence, path, ImportRoot("r", sources, 0),
                        PurePath(folder) / name, "mp3", f"id-{occurrence}")


def sheet_seconds(path: Path) -> list[tuple[float, float]]:
    """``(start, length)`` per line of a published timestamp sheet, in seconds."""
    import re
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        found = re.fullmatch(r"\d+\. .* @ ([\d:.]+) \(\+([\d:.]+)\)", line)
        assert found, line
        rows.append(tuple(sum(float(part) * 60 ** index for index, part in
                              enumerate(reversed(value.split(":")))) for value in found.groups()))
    return rows


def assert_every_start_is_its_audio(result, sources: list, delta: float) -> None:
    """Each constituent's start and end markers sit where the published sheet says."""
    combined, rate = mono_pcm(result.combined_published)
    rows = sheet_seconds(result.timestamps_published)
    assert len(rows) == len(sources)
    for (start, length), source in zip(rows, sources):
        reference, source_rate = mono_pcm(source.path)
        assert source_rate == rate
        assert length == pytest.approx(len(reference) / rate + delta, abs=0.0015)
        marker = int(0.3 * rate)
        for offset in (0, len(reference) - int(0.6 * rate)):
            expected = round(start * rate) + offset
            low = max(0, expected - rate)
            lag, score = locate(reference[offset:offset + marker], combined[low:expected + rate + marker])
            assert score > 0.9, f"{source.path.name}: marker not found (score {score:.3f})"
            # The sheet is written to the millisecond: at most half of one plus a sample.
            assert abs(low + lag - expected) <= rate * 0.0005 + 1, (
                f"{source.path.name}: audio at {(low + lag) / rate:.6f} s, sheet says "
                f"{expected / rate:.6f} s")
    final_start, final_length = rows[-1]
    assert final_start + final_length == pytest.approx(len(combined) / rate, abs=0.0015)


@pytest.mark.parametrize("value,text", [
    (959.02, "15:59.020"),
    (959.9996, "16:00.000"),
    (59.9995, "00:59.999"),
    (59.99951, "01:00.000"),
    (3599.9996, "01:00:00.000"),
    (42181.410499, "11:43:01.410"),
    (86399.9999, "24:00:00.000"),
    (0.0005, "00:00.001"),
])
def test_a_rounded_timestamp_carries_into_the_next_minute_and_hour(value, text):
    assert proc.seconds_to_hms(value) == text


@needs_ffmpeg
@pytest.mark.parametrize("delta", [0.0, 0.25, -0.2])
@pytest.mark.parametrize("safe", [False, True], ids=["FAST", "Safe"])
def test_every_listed_start_is_where_that_track_really_begins(sources, reserve, monkeypatch,
                                                              safe, delta):
    files = [marked(sources, "Book", f"{index:02d}.mp3", index + 1, 3.0 + 0.37 * index)
             for index in range(3)]
    before = [sha(entry.path) for entry in files]
    entry = book(files, time_delta=str(delta), album="Marked Book")
    made = combine_plan(workspace(entry), observe(entry), reserve)
    if safe:
        monkeypatch.setattr(proc, "fast_eligibility", lambda _: (False, "exercise Safe"))
    report = proc.combine_run(made)
    assert report.books[0].succeeded
    assert_every_start_is_its_audio(made.books[0], files, delta)
    assert [sha(entry.path) for entry in files] == before


@needs_ffmpeg
def test_a_book_longer_than_an_hour_keeps_every_start_on_its_audio(sources, reserve):
    """Starts past the hour mark use the hour form and still name the real audio."""
    files = [marked(sources, "Long", f"{index:02d}.mp3", index + 1, seconds,
                    rate=8000, channels=1, encoding=("-b:a", "16k"))
             for index, seconds in enumerate((1855.4, 1830.25, 20.0))]
    entry = book(files, album="Long Book")
    made = combine_plan(workspace(entry), observe(entry), reserve)
    report = proc.combine_run(made)
    assert report.books[0].succeeded
    sheet = made.books[0].timestamps_published.read_text(encoding="utf-8").splitlines()
    assert " @ 01:" in sheet[2] and ":60." not in "".join(sheet)
    assert_every_start_is_its_audio(made.books[0], files, 0.0)


@needs_ffmpeg
@pytest.mark.parametrize("shape", [(22050, 2, ("-b:a", "64k", "-write_xing", "0")),
                                   (8000, 1, ("-q:a", "6"))],
                         ids=["22k-cbr-no-header", "8k-mpeg25-vbr"])
@pytest.mark.parametrize("delta", [0.0, 1.234567, -0.1])
def test_codec_quanta_are_not_mistaken_for_lost_audio(sources, reserve, shape, delta):
    """A stream copy of a headerless source loses only the 529-sample decoder delay and a
    trim may end inside a frame: both are less than one frame and must still publish."""
    rate, channels, encoding = shape
    source = marked(sources, "Book", "Quanta.mp3", 7, 3.0, rate=rate, channels=channels,
                    encoding=encoding)
    entry = book([source], time_delta=str(delta), album="Quanta")
    made = plan(workspace(entry), observe(entry), reserve)
    report = proc.write_id3_run(made)
    assert report.books[0].succeeded, report.books[0].result.failures.records


@needs_ffmpeg
def test_a_staged_track_one_and_a_half_percent_short_is_refused(sources, reserve, monkeypatch):
    """The 2 % allowance let 11 s vanish from a 16-minute chapter; any loss above one
    MPEG frame now fails the track before publication."""
    source = imported(sources, "Book", "Chapter.mp3", seconds=60.0)
    entry = book([source], album="Book")
    made = plan(workspace(entry), observe(entry), reserve)
    real = proc._stage_clean_copy
    monkeypatch.setattr(proc, "_stage_clean_copy", lambda b, t: real(b, t) + 0.9)
    report = proc.write_id3_run(made)
    assert not report.books[0].succeeded
    record = report.books[0].result.failures.records[0]
    assert record.stage == "validate" and "lasts" in record.display_message
    assert not made.books[0].published_dir.exists()


@needs_ffmpeg
@pytest.mark.parametrize("error,published", [(0.010, True), (-0.010, True),
                                             (0.040, False), (-0.040, False)])
def test_the_allowance_is_one_mpeg_frame(sources, reserve, monkeypatch, error, published):
    """One MPEG-1 frame at 44.1 kHz is 26.1 ms: 10 ms of difference publishes, 40 ms does not."""
    source = imported(sources, "Book", "Chapter.mp3", seconds=3.0)
    entry = book([source], album="Book")
    made = plan(workspace(entry), observe(entry), reserve)
    real = proc._stage_clean_copy
    monkeypatch.setattr(proc, "_stage_clean_copy", lambda b, t: real(b, t) + error)
    report = proc.write_id3_run(made)
    assert report.books[0].succeeded is published
    assert made.books[0].published_dir.exists() is published


@needs_ffmpeg
def test_combine_refuses_a_prepared_track_that_lost_audio(sources, reserve, monkeypatch):
    """The sheet was consistent with a shortened constituent, so nothing caught it."""
    files = [imported(sources, "Book", f"{index}.mp3", seconds=3.0, junk=False) for index in range(3)]
    entry = book(files, album="Book")
    made = combine_plan(workspace(entry), observe(entry), reserve)
    real = proc._stage_clean_copy

    def stage_then_lose_audio(book_plan, track):
        expected = real(book_plan, track)
        if track.position == 2:
            cut_at_packet(track.staged, 2.5)
        return expected

    monkeypatch.setattr(proc, "_stage_clean_copy", stage_then_lose_audio)
    report = proc.combine_run(made)
    assert not report.books[0].succeeded
    record = report.books[0].result.failures.records[0]
    assert record.stage == "validate" and record.retryable
    assert record.item_id == made.books[0].tracks[1].occurrence_id
    assert not made.books[0].published_dir.exists()


@needs_ffmpeg
def test_combine_refuses_audio_added_at_a_join(sources, reserve, monkeypatch):
    """0.3 s inserted into a 9 s Book passed 2 % + 50 ms per track; it moves every later start."""
    files = [imported(sources, "Book", f"{index}.mp3", seconds=3.0, junk=False) for index in range(3)]
    entry = book(files, album="Book")
    made = combine_plan(workspace(entry), observe(entry), reserve)
    real = proc._combine_constituents

    def combine_then_insert(book_plan, constituents, **kwargs):
        real(book_plan, constituents, **kwargs)
        widened = book_plan.combined_staged.with_name("widened.mp3")
        sp.run([ffmpeg_utils.ffmpeg_cmd(), "-v", "error", "-y", "-i", str(book_plan.combined_staged),
                "-f", "lavfi", "-t", "0.3", "-i", "anullsrc=r=44100:cl=stereo", "-filter_complex",
                "[0:a]atrim=end=3[x];[0:a]atrim=start=3,asetpts=PTS-STARTPTS[y];"
                "[x][1:a][y]concat=n=3:v=0:a=1[o]", "-map", "[o]", "-c:a", "libmp3lame",
                "-q:a", "2", str(widened)], check=True)
        widened.replace(book_plan.combined_staged)

    monkeypatch.setattr(proc, "_combine_constituents", combine_then_insert)
    report = proc.combine_run(made)
    assert not report.books[0].succeeded
    record = report.books[0].result.failures.records[0]
    assert record.stage == "validate" and "lasts" in record.display_message
    assert not made.books[0].published_dir.exists()


def patch_declared_frames(path: Path, change: int) -> None:
    """Add *change* to the Info/Xing frame count, touching nothing else."""
    data = bytearray(path.read_bytes())
    tag = 10 + sum(b << s for b, s in zip(data[6:10], (21, 14, 7, 0))) if data[:3] == b"ID3" else 0
    header = data.find(b"Xing", tag, tag + 64)
    header = header if header != -1 else data.find(b"Info", tag, tag + 64)
    assert header != -1 and data[header + 7] & 1, "the fixture must carry an Info/Xing frame count"
    frames = int.from_bytes(data[header + 8:header + 12], "big")
    data[header + 8:header + 12] = (frames + change).to_bytes(4, "big")
    path.write_bytes(data)


@needs_ffmpeg
def test_a_published_track_whose_header_misstates_its_length_is_refused(sources, reserve,
                                                                        monkeypatch):
    """Players show the Info/Xing length; one that disagrees with the audio never publishes."""
    source = imported(sources, "Book", "Chapter.mp3", seconds=3.0)
    entry = book([source], album="Book")
    made = plan(workspace(entry), observe(entry), reserve)
    real = proc._write_whitelist

    def tag_then_misstate(book_plan, track, artwork):
        real(book_plan, track, artwork)
        patch_declared_frames(track.staged, 100)  # 2.6 s that is not there

    monkeypatch.setattr(proc, "_write_whitelist", tag_then_misstate)
    report = proc.write_id3_run(made)
    assert not report.books[0].succeeded
    record = report.books[0].result.failures.records[0]
    assert record.stage == "validate" and "header" in record.display_message
    assert not made.books[0].published_dir.exists()


@needs_ffmpeg
def test_a_combined_mp3_whose_header_misstates_its_length_is_refused(sources, reserve,
                                                                     monkeypatch):
    files = [imported(sources, "Book", f"{index}.mp3", seconds=2.0, junk=False) for index in range(2)]
    entry = book(files, album="Book")
    made = combine_plan(workspace(entry), observe(entry), reserve)
    real = proc._write_combined_tag

    def tag_then_misstate(book_plan, artwork):
        real(book_plan, artwork)
        patch_declared_frames(book_plan.combined_staged, 100)

    monkeypatch.setattr(proc, "_write_combined_tag", tag_then_misstate)
    report = proc.combine_run(made)
    assert not report.books[0].succeeded
    record = report.books[0].result.failures.records[0]
    assert record.stage == "validate" and "header" in record.display_message
    assert not made.books[0].published_dir.exists()
