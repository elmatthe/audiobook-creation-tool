"""v0.9.0 P05-E: a media read that a Cancel stopped is a Cancel, never an answer about the file.

On macOS every ffprobe and ffmpeg is a contained child of its run, so a Cancel stops the short reads as well as the long
encodes and they raise ``ConversionCancelled`` (v0.8.x P5-I-R3). Three of the shared readers caught every exception and
answered instead: the probe said "this file could not be read", the stream reader said "nothing there", and the decoder
question said "no such decoder" -- and that "no" was remembered, so every xHE-AAC book was refused until the app was
restarted. Windows runs these reads to their end, so there they could not be stopped.

Here each reader's child is run under the same supervision on every platform (``run_supervised``), with a real slow child
and a real controller, so the contract is held on both.
"""

from __future__ import annotations

import functools
import subprocess
import sys
import threading
import time

import pytest

from act.core.cancellation import ConversionCancelled
from act.core.jobs import JobController
from act.media.ffmpeg import health as ffmpeg_health, utils as ffmpeg_utils
from act.media.m4b import chapter_titles, probe as m4b_probe
from act.media.m4b.chapters import ProbeStatus
from act.runtime.process import subprocess_utils as sp

XHE = ('{"streams": [{"index": 0, "codec_type": "audio", "codec_name": "aac", "profile": "xHE-AAC"}],'
       ' "format": {"duration": "60.0"}, "chapters": []}')
AAC_AT = " A....D aac_at               aac (AudioToolbox) (codec aac)"
DECODERS = " Decoders:\n V..... = Video\n ------\n A....D aac                  AAC (Advanced Audio Coding)\n" + AAC_AT


@pytest.fixture()
def tools(monkeypatch):
    """The pinned pair as two names, and what each answers. ``None`` is a child that would take a minute."""
    answers = {"ffprobe": None, "ffmpeg": None, "asked": []}

    def supervised(cmd, **kwargs):
        name = str(cmd[0])
        answers["asked"].append(name)
        say = answers[name]
        code = "import time; time.sleep(60)" if say is None else f"import sys; sys.stdout.write({say!r})"
        done = sp.run_supervised([sys.executable, "-c", code])
        out = done.stdout.decode("utf-8") if kwargs.get("text") else done.stdout
        return subprocess.CompletedProcess(cmd, done.returncode, out, "")

    monkeypatch.setattr(sp, "run", supervised)
    monkeypatch.setattr(sp, "check_output", lambda cmd, **kwargs: supervised(cmd, **kwargs).stdout)
    # Remembered like the real pair, so ``refresh()`` forgets them the same way.
    monkeypatch.setattr(ffmpeg_utils, "ffprobe_path", functools.lru_cache(maxsize=1)(lambda: "ffprobe"))
    monkeypatch.setattr(ffmpeg_utils, "ffmpeg_path", functools.lru_cache(maxsize=1)(lambda: "ffmpeg"))
    ffmpeg_utils._decoders.clear()
    yield answers
    ffmpeg_utils._decoders.clear()


def cancelled_during(call):
    """Run *call* as a run's worker does, with Cancel pressed while its child is running."""
    controller = JobController("p05e-read")
    controller.start()
    threading.Timer(0.3, controller.request_cancel).start()
    began = time.monotonic()
    try:
        with sp.cancellable(controller.cancel_check, controller.checkpoint):
            return call()
    finally:
        assert time.monotonic() - began < 20, "the read was not stopped"


READERS = {
    "the source probe": lambda: m4b_probe.probe_source("book.m4b"),
    "the stream reader": lambda: ffmpeg_utils.probe_audio_stream("book.m4b"),
    "the chapter titles": lambda: chapter_titles.read_chapter_titles("book.m4b"),
    "the chapter structure": lambda: chapter_titles.read_chapter_structure("book.m4b"),
    "the codec listing": lambda: ffmpeg_health.codec_names("ffmpeg", "decoders"),
    "the decoder question": lambda: ffmpeg_utils._decoder_available("aac_at"),
}


@pytest.mark.parametrize("reader", READERS)
def test_a_read_the_cancel_stopped_raises_the_cancel(tools, reader):
    with pytest.raises(ConversionCancelled):
        cancelled_during(READERS[reader])


def test_a_decoder_question_the_cancel_stopped_is_asked_again_by_the_next_run(tools):
    """The xHE-AAC book whose run was cancelled converts on the next press, without restarting the app."""
    tools["ffprobe"] = XHE
    with pytest.raises(ConversionCancelled):
        cancelled_during(lambda: m4b_probe.probe_source("book.m4b"))

    tools["ffmpeg"] = DECODERS
    report = m4b_probe.probe_source("book.m4b")
    assert report.ok and not report.undecodable_xhe
    assert report.decoder_args == ("-c:a", "aac_at")


def test_an_answer_is_remembered_and_a_failure_is_not(tools, monkeypatch):
    tools["ffmpeg"] = DECODERS
    failing = monkeypatch.context()
    with failing as patch:
        patch.setattr(sp, "run", lambda cmd, **kwargs: subprocess.CompletedProcess(cmd, 1, "", "no"))
        assert ffmpeg_utils._decoder_available("aac_at") is False
    assert ffmpeg_utils._decoder_available("aac_at") is True, "a failed question is not an answer"
    asked = len(tools["asked"])
    assert ffmpeg_utils._decoder_available("aac_at") is True
    assert ffmpeg_utils._decoder_available("libfdk_aac") is False
    assert len(tools["asked"]) == asked, "one listing answers every later question"
    ffmpeg_utils.refresh()
    ffmpeg_utils._decoder_available("aac_at")
    assert len(tools["asked"]) == asked + 1, "a newly pinned pair is asked again"


def test_without_a_cancel_a_failed_read_is_still_an_answer(tools, monkeypatch):
    """The other half of the contract, unchanged: a read that fails by itself never raises."""
    def refused(cmd, **kwargs):
        raise OSError("not executable")

    monkeypatch.setattr(sp, "run", refused)
    monkeypatch.setattr(sp, "check_output", refused)
    report = m4b_probe.probe_source("book.m4b")
    assert report.probe.status is ProbeStatus.PROBE_FAILED and "OSError" in report.probe.detail
    assert ffmpeg_utils.probe_audio_stream("book.m4b") is None
    assert ffmpeg_health.codec_names("ffmpeg", "decoders") is None
    assert ffmpeg_health.has_codec("ffmpeg", "decoders", "aac_at") is False
    assert ffmpeg_utils._decoder_available("aac_at") is False
