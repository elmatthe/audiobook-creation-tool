"""v0.9.0 P04-B/C-R5-A3 -- ``mp3.write-id3-then-combine`` judges the Combine run only after that run has ended.

The full run ``2026-12-12_110012_full_fdab`` failed the journey with an IndexError: 0.21 s after Combine was pressed it read
run folder 2, which held only ``.work/``. Since v0.8.2 an accepted press is prepared off the Tk thread: the preparation
reserves the run folder at once, while ``jobs.state`` still shows the Write ID3 run's SUCCEEDED (the picture taken then
shows "Preparing job..." beside "Status: Completed"). The journey's wait -- state no longer SUCCEEDED *or* folder 2
exists -- and the ``wait_for_job`` after it both passed on that stale state.

The journey now waits for the run that owns folder 2 by its identity: the panel's ``last_plan`` names folder 2 (set on
the Tk thread in the same call that marks the panel busy, when the prepared plan is adopted) and the panel is no longer
preparing or running. These controls drive the real MP3 panel and its real engines on real tones, read through the
observation channel's own key-path walk, so the journey's reads are exactly what is asserted here. The inline workers
make the preparation window deterministic: the press reserves folder 2 and queues the finished plan, and nothing is
adopted until the pump ticks.
"""

from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

from act.core.jobs import JobState  # noqa: E402
from act.media.ffmpeg import utils as ffmpeg_utils  # noqa: E402

from gate_locator import GATE_DIR  # noqa: E402
from test_mp3_orchestration import settle, three_books  # noqa: E402
from test_mp3_tool_ui import (  # noqa: E402,F401  (fixtures are collected by name)
    make_panel,
    tk_root,
    windows_theme,
)

pytestmark = pytest.mark.skipif(
    not ffmpeg_utils.have_ffmpeg(), reason="ffmpeg/ffprobe not available in this environment")


def _gate_module(name: str, relative: str):
    spec = importlib.util.spec_from_file_location(name, GATE_DIR / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


#: The observation channel's own walk (``follow``) and plain value (``_plain``); the macOS channel loads this same file.
channel = _gate_module("act_test_windows_channel", "adapters/windows/channel.py")


def _journey():
    sys.path.insert(0, str(GATE_DIR))
    try:
        from journeys import mp3
    finally:
        sys.path.remove(str(GATE_DIR))
    return mp3


mp3 = _journey()


class ChannelReads:
    """The one verb the journey's wait uses, answered as the application's channel answers it."""

    def __init__(self, panel) -> None:
        self.panel = panel

    def read(self, tool, key: str):
        assert tool == mp3.TOOL
        return channel._plain(channel.follow(self.panel, key))


def _former_wait_passes(session, run: Path) -> bool:
    """The R5-A2 journey's wait for the second run, verbatim."""
    return session.read(mp3.TOOL, "jobs.state") not in ("SUCCEEDED",) or run.exists()


def _published(run: Path) -> list[Path]:
    return sorted(item for item in run.rglob("*.mp3") if ".work" not in item.parts)


@pytest.fixture
def after_write_id3(make_panel, tmp_path, monkeypatch):
    """The real panel after a Write ID3 run that SUCCEEDED, as the journey has it before pressing Combine."""
    panel = make_panel()
    made, _root = three_books(panel, tmp_path, monkeypatch, broken=None)
    assert panel.write_id3_tags() is True
    settle(panel)
    assert panel.last_result.state is JobState.SUCCEEDED and len(made) == 1
    return panel, made


def test_the_combine_run_is_waited_for_by_its_own_folder_until_it_ends(after_write_id3):
    panel, made = after_write_id3
    session = ChannelReads(panel)
    assert session.read(mp3.TOOL, "last_plan.run_directory") == made[0].run_directory.name

    assert panel.combine_mp3s() is True
    run = made[1].run_directory  # reserved by the preparation at the press, before any run started
    # The fdab state, held: folder 2 exists and is empty of outputs, the panel is preparing, the job area shows run 1.
    assert run.is_dir() and _published(run) == []
    assert panel.is_preparing and session.read(mp3.TOOL, "is_running") is True
    assert session.read(mp3.TOOL, "jobs.state") == "SUCCEEDED"
    assert session.read(mp3.TOOL, "last_plan.run_directory") == made[0].run_directory.name
    # The former wait passed here, and wait_for_job's terminal state would have been run 1's: the race, reproduced.
    assert _former_wait_passes(session, run)
    assert not mp3.run_ended(session, run), "the new wait must not pass while run 2 is only being prepared"

    panel._pump.tick()  # adoption: the plan becomes run 2 and the panel is busy with it
    assert session.read(mp3.TOOL, "last_plan.run_directory") == run.name
    if panel.is_running:
        assert not mp3.run_ended(session, run), "the new wait must not pass while run 2 runs"
    settle(panel)

    assert mp3.run_ended(session, run)
    assert session.read(mp3.TOOL, "jobs.state") == "SUCCEEDED"
    assert len(_published(run)) == len(panel.last_plan.books) == 3, "each Book's combined MP3 is published when the wait passes"
    assert not (run / ".work").exists()


def test_a_combine_whose_preparation_is_cancelled_never_satisfies_the_wait(after_write_id3):
    """Real failure stays visible: no run 2 ever starts, the job area goes back to run 1's SUCCEEDED, and the wait
    never passes (the journey then times out, or stops at once on an unexpected dialog)."""
    panel, made = after_write_id3
    session = ChannelReads(panel)
    assert panel.combine_mp3s() is True
    run = made[1].run_directory
    panel.cancel()  # during preparation: nothing starts and the empty run is released
    settle(panel)

    assert not panel.is_running and not run.exists()
    assert session.read(mp3.TOOL, "jobs.state") == "SUCCEEDED", "the job area shows run 1 again"
    assert not mp3.run_ended(session, run)


def test_a_cancelled_combine_run_ends_the_wait_with_its_own_state(after_write_id3, monkeypatch):
    """A run 2 that starts and is cancelled ends the wait, and ``wait_for_job`` then reads CANCELLED -- run 2's own
    state, not run 1's -- so the journey's "Combine: the run ended" check fails as it should."""
    panel, made = after_write_id3
    session = ChannelReads(panel)

    from act.features.mp3 import processing as mp3_processing
    from act.features.mp3 import panel as mp3_tool

    def held_combine(plan, *, checkpoint, **kwargs):
        while True:
            checkpoint()  # raises ConversionCancelled once Cancel was requested
            time.sleep(0.005)

    monkeypatch.setattr(mp3_processing, "combine_run", held_combine)
    from test_import_coordination import RealThreads

    panel._thread_factory = RealThreads()
    from test_mp3_orchestration import wait_for

    assert panel.combine_mp3s() is True
    wait_for(panel, lambda: len(made) == 2)  # the preparation worker reserves run 2
    run = made[1].run_directory
    wait_for(panel, lambda: session.read(mp3.TOOL, "last_plan.run_directory") == run.name)
    assert not mp3.run_ended(session, run)
    panel.cancel()
    wait_for(panel, lambda: not panel.is_running)
    for thread in panel._thread_factory.made:
        thread.join(20.0)

    assert mp3.run_ended(session, run)
    assert session.read(mp3.TOOL, "jobs.state") == "CANCELLED"
    assert _published(run) == []
