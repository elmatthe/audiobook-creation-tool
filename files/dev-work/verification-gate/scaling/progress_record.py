"""The two pure rules of m4b-scaling T5 that the counting of FFmpeg's progress records apart rests on (v0.9.0 P08-C):
whether a file's bytes are FFmpeg's ``-progress`` record and nothing else (``problem``), and whether a run's complete raw
staging totals are all there and can be true (``totals_problems``).

Pure: no Windows, no files, no clock, so it is tested on every platform. ``staging.StagingCensus`` asks it about a file a
child was handed as its ``-progress`` target, before counting that file apart from the staged media. What it does not
recognise it refuses, and a refused file is counted as media.

A record is a block of ``key=value`` lines for each stats period and a last one, each block ended by ``progress=continue``
or ``progress=end``. Each key has its own form of value; a block names a key once. A record still being written is one: its
last block may be unfinished, and its last line may be the beginning of a valid line.
"""
from __future__ import annotations

import re

#: What a census record states of its peaks: the figures a run's raw totals are complete only with all of.
_PEAKS = ("peak_media_bytes", "peak_diagnostics_bytes", "peak_compared_bytes", "peak_progress_bytes",
          "peak_progress_files", "peak_total_bytes")


def totals_problems(staging: dict, outputs: int) -> list[str]:
    """Why a record's complete raw staging totals cannot be trusted. Empty when they can.

    Each peak is the largest of every reading, independently of the others, and in every reading ``compared`` is media and
    diagnostics and ``total`` is compared and progress records. So each peak is bounded by the others, exactly. *outputs* is
    how many outputs the run published: each was read staged, before its rename, so a run that published some staged media.
    Nothing here asks the sampled figure, which may be zero.
    """
    missing = [name for name in _PEAKS if type(staging.get(name)) is not int or staging[name] < 0]
    if missing:
        return [f"the record does not say {name}" for name in missing]
    media, logs, compared = (staging[name] for name in _PEAKS[:3])
    records, total = staging["peak_progress_bytes"], staging["peak_total_bytes"]
    found = []
    if not max(media, logs) <= compared <= media + logs:
        found.append(f"the raw staging totals contradict each other: compared figure {compared} bytes for media {media} "
                     f"and diagnostics {logs}")
    if not max(compared, records) <= total <= compared + records:
        found.append(f"the raw staging totals contradict each other: raw total {total} bytes for compared {compared} and "
                     f"progress records {records}")
    if records and not staging["peak_progress_files"]:
        found.append(f"the raw staging totals contradict each other: {records} bytes of progress records in no file")
    if outputs > 0 and media == 0:
        found.append(f"no staged media was read, though {outputs} outputs were published from it")
    return found


#: No block is longer: the blocks of the Converter's measurement are 150 to 160 bytes.
BLOCK_BYTES = 256
#: FFmpeg's default stats period: how often it appends a block.
PERIOD_S = 0.5


def _field(whole: str, beginning: str) -> tuple[re.Pattern, re.Pattern]:
    return re.compile(whole), re.compile(beginning)


_COUNT = _field(r"[0-9]+", r"[0-9]*")
_NUMBER = _field(r" *-?[0-9]+(\.[0-9]+)?", r" *-?[0-9]*(\.[0-9]*)?")
_SIZE = _field(r"[0-9]+|N/A", r"[0-9]*|N(/A?)?")
_TIME = _field(r"-?[0-9]+|N/A", r"-?[0-9]*|N(/A?)?")
#: Every key FFmpeg writes, with the form of its value: (the whole value, a beginning of one).
_FIELDS = {
    "frame": _COUNT,
    "fps": _NUMBER,
    "bitrate": _field(r"N/A| *[0-9]+(\.[0-9]+)?kbits/s",
                      r"N(/A?)?| *[0-9]*(\.[0-9]*)?(k(b(i(t(s(/s?)?)?)?)?)?)?"),
    "total_size": _SIZE,
    "out_time_us": _TIME,
    "out_time_ms": _TIME,
    "out_time": _field(r"-?[0-9]{2,}:[0-9]{2}:[0-9]{2}\.[0-9]{6}|N/A",
                       r"-?([0-9]*(:([0-9]{0,2}(:([0-9]{0,2}(\.[0-9]{0,6})?)?)?)?)?)?|N(/A?)?"),
    "dup_frames": _COUNT,
    "drop_frames": _COUNT,
    "speed": _field(r"N/A| *[0-9]+(\.[0-9]+)?(e[+-]?[0-9]+)?x",
                    r"N(/A?)?| *[0-9]*(\.[0-9]*)?(e([+-]?[0-9]*)?)?x?"),
    "progress": _field(r"continue|end", r"c(o(n(t(i(n(ue?)?)?)?)?)?)?|e(nd?)?|"),
}
#: A video stream's quality, which FFmpeg names by stream.
_STREAM_KEY = re.compile(r"stream_[0-9]+_[0-9]+_q")
_STREAM_KEY_BEGINNING = re.compile(r"stream_[0-9]*(_[0-9]*(_q?)?)?")


def _value_of(key: str):
    return _FIELDS.get(key) or (_NUMBER if _STREAM_KEY.fullmatch(key) else None)


def _begins_a_line(text: str) -> bool:
    key, equals, value = text.partition("=")
    if not equals:
        return any(known.startswith(key) for known in _FIELDS) or "stream_".startswith(key) \
            or _STREAM_KEY_BEGINNING.fullmatch(key) is not None
    form = _value_of(key)
    return form is not None and form[1].fullmatch(value) is not None


def blocks_allowed(lifetime_s: float, period_s: float = PERIOD_S) -> int:
    """The most blocks a child that has lived *lifetime_s* can have written: one a period, the last one, and one for a
    period just begun."""
    return int(max(0.0, lifetime_s) / period_s) + 2


def problem(content: bytes, lifetime_s: float, period_s: float = PERIOD_S) -> str:
    """Why *content* is not a progress record a child that lived *lifetime_s* can have written; empty when it is one."""
    most = blocks_allowed(lifetime_s, period_s)
    if len(content) > most * BLOCK_BYTES:
        return f"{len(content)} bytes is more than the {most} blocks a child of {lifetime_s:.1f} s can have written"
    try:
        lines = content.decode("ascii").split("\n")
    except UnicodeDecodeError:
        return "it holds bytes that are not text"
    unfinished = lines.pop()  # "" after a whole line
    blocks, keys, size = 0, set(), 0
    for line in lines:
        key, equals, value = line.partition("=")
        form = _value_of(key) if equals else None
        if form is None or form[0].fullmatch(value) is None:
            return f"a line that is not one of a progress record: {line[:60]!r}"
        if key in keys:
            return f"{key!r} twice in one block"
        keys.add(key)
        size += len(line) + 1
        if size > BLOCK_BYTES:
            return f"a block longer than {BLOCK_BYTES} bytes"
        if key == "progress":
            blocks, keys, size = blocks + 1, set(), 0
    if unfinished and (not _begins_a_line(unfinished) or size + len(unfinished) > BLOCK_BYTES):
        return f"an unfinished line that is not one of a progress record: {unfinished[:60]!r}"
    begun = blocks + (1 if keys or unfinished else 0)
    if begun > most:
        return f"{begun} blocks, more than a child of {lifetime_s:.1f} s can have written ({most})"
    return ""
