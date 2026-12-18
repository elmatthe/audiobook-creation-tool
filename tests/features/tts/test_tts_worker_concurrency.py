"""TTS file-worker concurrency through the real panel (v0.6.5 Phase 6 P14; v0.7.1 Edge multi-file workers).

``Workers = X`` is a requested *whole-file* concurrency level, never permission to parallelize the chunks inside one
source file. The run resolves an effective count through ``act.features.tts.worker_limits`` (its own pure tests:
``test_worker_limits.py``) and logs ``Requested workers: X | Effective workers: Y`` plus the limit that applied.

* **v0.7.1:** directly added Edge files are no longer serialized. ``runner.run_conversion_job`` used to ``os.chdir``
  into a private folder behind a process-wide lock, so an all-direct queue resolved to one worker; the engine now
  takes an explicit working folder (``test_edge_direct_concurrency.py`` proves the runner itself). Section E here
  proves it end to end through the real panel, with the **real runner, engine and folder worker** and only the
  network request replaced: a ``threading.Barrier`` that every file must reach from inside synthesis.
* Kokoro and OmniVoice never run more than one file, however many workers are requested (section C).
  (Until v0.9.0 P01-C the third local engine here was Qwen3-TTS; its cases now run with OmniVoice. Until v0.9.0 P01-D
  Chatterbox Turbo was a local engine here too; its one-file-at-a-time case now runs with OmniVoice.)
* Pause/Cancel/Retry Failed and "no partial/corrupt publication" stay correct with several files in flight.

Determinism follows ``test_tts_jobs.py``: bounded waits, every fixture under ``tmp_path``, and the machine injected
(``worker_limits.logical_cpus`` / ``memory_info``) so no expectation depends on the computer running the suite.
Tests that must prove an *absence* of concurrency bound their wait with a short, explicit settle window.
"""

from __future__ import annotations

import asyncio
import errno
import io
import os
import queue
import re
import subprocess
import sys
import threading
import time
import types
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")

from act.features.tts import panel as panel_module  # noqa: E402
from act.features.tts import dispatch as tts_dispatch  # noqa: E402
from act.features.tts import worker as tts_worker  # noqa: E402
from act.features.tts import worker_limits  # noqa: E402

from test_tts_importing import (  # noqa: E402,F401
    WAIT,
    adopt_preparation,
    make_panel,
    output_base,
    sources,
    stubs,
    tk_root,
)
from test_tts_jobs import (  # noqa: E402,F401
    GatedStubs,
    accept,
    direct_panel,
    finish,
    folder_panel,
    gated_stubs,
    mixed_panel,
    run_attempt,
    wait_for,
)

#: How long to let a (correctly) non-concurrent engine "settle" before concluding a second file never started.
@pytest.fixture(autouse=True)
def _in_memory_route_as_on_every_platform_but_macos(monkeypatch):
    """v0.8.x P5: these tests are about the gate's in-memory route and its fall back to disk, which every platform but macOS
    keeps (``worker_limits.IN_MEMORY_ASSEMBLY``). A Mac never assembles a narration that reaches the gate in memory
    (``test_macos_p5_assembly_on_disk.py``). Pinned on here, these tests check the same thing on every machine."""
    monkeypatch.setattr(worker_limits, "IN_MEMORY_ASSEMBLY", True)


SETTLE = 0.3
GB = 1024 ** 3


def machine(monkeypatch, cpus: int = 8, available_gb: float = 64, total_gb: float = 128) -> None:
    monkeypatch.setattr(worker_limits, "logical_cpus", lambda: cpus)
    monkeypatch.setattr(worker_limits, "memory_info",
                        lambda: worker_limits.MemoryInfo(int(available_gb * GB), int(total_gb * GB)))


@pytest.fixture(autouse=True)
def _known_machine(monkeypatch):
    """A known, portable machine for every test here: 8 processors and plenty of free memory."""
    machine(monkeypatch)


def log_text(panel) -> str:
    return "\n".join(panel.log.details)


# --------------------------------------------------------------------------- #
# A. The run resolves and states its workers truthfully
# --------------------------------------------------------------------------- #


def test_the_run_log_states_requested_and_effective_workers_truthfully(make_panel, output_base, tmp_path, stubs):
    panel, _folders = folder_panel(make_panel, tmp_path)
    panel.workers_var.set("2")
    run_attempt(panel)
    assert "Requested workers: 2 | Effective workers: 2" in log_text(panel)
    assert "Worker limit:" not in log_text(panel), "nothing was limited, so no limit is reported"


def test_an_oversized_workers_request_degrades_to_the_queue_and_says_so(make_panel, output_base, tmp_path, stubs):
    panel, _folders = folder_panel(make_panel, tmp_path, roots=2)
    panel.workers_var.set("100")
    run_attempt(panel)
    assert "Requested workers: 100 | Effective workers: 4" in log_text(panel)
    assert "Worker limit: only 4 files are queued." in log_text(panel)


def test_an_all_direct_edge_queue_is_no_longer_capped_to_one(make_panel, output_base, tmp_path, stubs):
    panel, _chosen = direct_panel(make_panel, tmp_path, "a.txt", "b.txt", "c.txt")
    panel.workers_var.set("2")
    run_attempt(panel)
    assert "Requested workers: 2 | Effective workers: 2" in log_text(panel)


def test_a_mixed_edge_queue_uses_every_queued_file(make_panel, output_base, tmp_path, stubs):
    panel, _direct, _folders = mixed_panel(make_panel, tmp_path)
    panel.workers_var.set("8")
    run_attempt(panel)
    assert "Requested workers: 8 | Effective workers: 4" in log_text(panel)


def test_a_request_for_100_is_held_to_the_machines_processors(make_panel, output_base, tmp_path, stubs, monkeypatch):
    machine(monkeypatch, cpus=16)
    names = [f"{index:02d}.txt" for index in range(20)]
    panel, _chosen = direct_panel(make_panel, tmp_path, *names)
    panel.workers_var.set("100")
    params = run_attempt(panel)
    assert "Requested workers: 100 | Effective workers: 16" in log_text(panel)
    assert "Worker limit: this computer has 16 logical processors (one file per processor)." in log_text(panel)
    assert params["workers"] == 100, "the request itself is frozen unchanged"


def test_a_low_memory_machine_holds_large_files_back_and_says_why(make_panel, output_base, tmp_path, stubs,
                                                                   monkeypatch):
    # 3.5 GB free of 8 GB: 2 GB stays in reserve. Each file is one ~38 KB paragraph, in memory until it is whole, and is
    # budgeted about 0.7 GB for that and the same again to assemble: two at once would not fit in the 1.5 GB left.
    machine(monkeypatch, cpus=8, available_gb=3.5, total_gb=8)
    chosen = sources(tmp_path / "Big", "a.txt", "b.txt", "c.txt", "d.txt")
    for path in chosen:
        path.write_text("Long chapter text. " * 2000, encoding="utf-8")
    panel = make_panel(choose_files=lambda: chosen)
    panel.importer.add_files()
    panel.workers_var.set("4")
    run_attempt(panel)
    text = log_text(panel)
    assert "Requested workers: 4 | Effective workers: 1" in text
    assert "Worker limit: memory" in text


def test_the_workers_box_accepts_up_to_100(make_panel, output_base):
    panel = make_panel()
    assert int(float(str(panel.spin_workers.cget("from")))) == 1
    assert int(float(str(panel.spin_workers.cget("to")))) == panel_module.MAX_REQUESTED_WORKERS == 100


# --------------------------------------------------------------------------- #
# B. Direct and folder items share one pool and one resolved count
# --------------------------------------------------------------------------- #


def test_a_mixed_queue_still_converts_every_item_through_its_own_engine(make_panel, output_base, tmp_path, stubs):
    """Merging direct+folder dispatch must not change *which* engine call a file takes."""
    panel, _direct, _folders = mixed_panel(make_panel, tmp_path)
    panel.workers_var.set("2")
    params = run_attempt(panel)

    assert len(stubs.conversion_jobs) == 2, "the two directly added files"
    assert len(stubs.batch_items) == 2, "the two folder-derived files"
    for item in params["items"]:
        assert item["destination"].exists()


# --------------------------------------------------------------------------- #
# C. Dispatch overlap for Edge; Kokoro and OmniVoice never overlap
# --------------------------------------------------------------------------- #


def test_two_folder_edge_files_actually_overlap_under_workers_2(make_panel, output_base, tmp_path, gated_stubs):
    gated_stubs.gate_on = ""  # every filename gates, so both must overlap
    panel, _folders = folder_panel(make_panel, tmp_path, roots=2)
    panel.workers_var.set("2")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    try:
        wait_for(lambda: len(gated_stubs.order) >= 2,
                 "a second folder Edge file never started concurrently with the first")
    finally:
        gated_stubs.release.set()
        worker.join(WAIT)


def test_two_direct_edge_files_are_dispatched_together_under_workers_2(make_panel, output_base, tmp_path,
                                                                        gated_stubs):
    gated_stubs.gate_on = ""
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", "two.txt")
    panel.workers_var.set("2")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    try:
        wait_for(lambda: len(gated_stubs.order) >= 2, "the second direct file waited for the first")
    finally:
        gated_stubs.release.set()
        worker.join(WAIT)


def test_a_gated_direct_edge_file_does_not_block_a_concurrent_folder_edge_file(make_panel, output_base, tmp_path,
                                                                                gated_stubs):
    gated_stubs.gate_on = "gate"
    direct = sources(tmp_path / "Loose", "gate.txt")
    root = tmp_path / "Library"
    sources(root, "b.txt")
    panel = make_panel(choose_files=lambda: direct, choose_folder=lambda: (root,))
    panel.importer.add_files()
    panel.importer.add_folder()
    panel._pump.tick()
    panel.workers_var.set("2")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    try:
        assert gated_stubs.entered.wait(WAIT)
        wait_for(lambda: "b.txt" in gated_stubs.order, "the folder file never ran while the direct file was gated")
    finally:
        gated_stubs.release.set()
        worker.join(WAIT)


def test_kokoro_never_exceeds_one_concurrent_file_even_when_more_are_requested(make_panel, output_base, tmp_path,
                                                                                monkeypatch):
    """Kokoro's cached per-lang-code pipeline shares a non-reentrant espeak-ng G2P fallback (v0.6.5 Phase 9)."""
    entered = threading.Event()
    release = threading.Event()
    order: list[str] = []

    def kokoro_file_to_mp3(source_path, output_mp3_path, voice_id, **kwargs):
        order.append(Path(source_path).name)
        entered.set()
        assert release.wait(WAIT), "the gate was never released"
        Path(output_mp3_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_mp3_path).write_bytes(b"audio")

    module = types.ModuleType("act.features.tts.engines.kokoro")
    module.kokoro_file_to_mp3 = kokoro_file_to_mp3
    monkeypatch.setitem(sys.modules, "act.features.tts.engines.kokoro", module)

    from act.features.tts import voices as vr
    from act.features.tts.edge import epub2tts_edge as engine
    monkeypatch.setattr(engine, "ensure_punkt", lambda: None)
    monkeypatch.setattr(tts_worker, "ensure_punkt", lambda: None)
    machine(monkeypatch, cpus=64, available_gb=500, total_gb=512)

    kokoro = next(voice for voice in vr.VOICES if voice.backend == "kokoro")
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", "two.txt")
    panel.selected_voice_label.set(kokoro.display_label)
    panel._on_voice_selected()
    panel.workers_var.set("100")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    try:
        assert entered.wait(WAIT), "the first Kokoro file never started"
        time.sleep(SETTLE)
        assert order == ["one.txt"], "a second Kokoro file started concurrently"
    finally:
        release.set()
        worker.join(WAIT)
    wait_for(lambda: "Worker limit: Kokoro converts one file at a time." in log_text(panel),
             "the run log never said why Kokoro ran one file", panel=panel)


class _GatedOmniVoiceStub:
    """Stands in for ``act.features.tts.engines.omnivoice.synth`` at ``sys.modules``; every call gates. (The gated cloned-engine stub was
    Chatterbox Turbo's until v0.9.0 P01-D removed that engine.)"""

    def __init__(self):
        self.order: list[str] = []
        self.voice_ids: list[str] = []
        self.entered = threading.Event()
        self.release = threading.Event()

    def omnivoice_file_to_mp3(self, source_path, output_mp3_path, voice_id, **kwargs):
        self.order.append(Path(source_path).name)
        self.voice_ids.append(voice_id)
        self.entered.set()
        assert self.release.wait(WAIT), "the gate was never released"
        Path(output_mp3_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_mp3_path).write_bytes(b"audio")

    def install(self, monkeypatch):
        module = types.ModuleType("act.features.tts.engines.omnivoice.synth")
        module.omnivoice_file_to_mp3 = self.omnivoice_file_to_mp3
        monkeypatch.setitem(sys.modules, "act.features.tts.engines.omnivoice.synth", module)
        return self


def test_omnivoice_never_exceeds_one_concurrent_file_even_when_more_are_requested(make_panel, output_base,
                                                                                   tmp_path, monkeypatch):
    from act.features.tts import voices as vr

    stub = _GatedOmniVoiceStub().install(monkeypatch)
    from act.features.tts.edge import epub2tts_edge as engine
    monkeypatch.setattr(engine, "ensure_punkt", lambda: None)
    monkeypatch.setattr(tts_worker, "ensure_punkt", lambda: None)
    machine(monkeypatch, cpus=64, available_gb=500, total_gb=512)

    omnivoice_voices = [v for v in vr.VOICES if v.backend == "omnivoice"]
    voice_a = omnivoice_voices[0]
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt", "two.txt",
                                  omnivoice_status=lambda voice_id: (True, "ok"))
    panel.selected_voice_label.set(voice_a.display_label)
    panel._on_voice_selected()
    panel.workers_var.set("8")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    try:
        assert stub.entered.wait(WAIT), "the engine never started"
        time.sleep(SETTLE)
        assert stub.order == ["one.txt"], f"a second OmniVoice file started concurrently: {stub.order!r}"
    finally:
        stub.release.set()
        worker.join(WAIT)
    assert sorted(stub.order) == ["one.txt", "two.txt"], "both files should still complete once serialized"
    assert set(stub.voice_ids) == {voice_a.voice_id}
    wait_for(lambda: "Worker limit: OmniVoice converts one file at a time." in log_text(panel),
             "the run log never said why OmniVoice ran one file", panel=panel)


# --------------------------------------------------------------------------- #
# D. No partial/corrupt publication under concurrent cancellation (dispatch level)
# --------------------------------------------------------------------------- #


def test_work_finishing_after_cancel_is_not_published(make_panel, output_base, tmp_path, gated_stubs):
    """v0.7.2: an engine that finishes *after* Cancel was requested has lost the race at the commit boundary. Nothing of it
    is published, the item is cancelled rather than a success or a failure, and the run is cancelled. (A file whose
    publication won before the Cancel stays: ``test_a_cancelled_run_keeps_the_outputs_that_already_finished``.)"""
    gated_stubs.gate_on = ".txt"  # every file holds inside its conversion until released
    panel, _chosen = direct_panel(make_panel, tmp_path, "first.txt", "second.txt")
    panel.workers_var.set("2")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    controller = panel._controller
    try:
        assert gated_stubs.entered.wait(WAIT)
        wait_for(lambda: len(gated_stubs.order) == 2, "both files never entered their conversions", panel=panel)
        panel.cancel_job()
        gated_stubs.release.set()
        wait_for(lambda: controller.is_terminal, "the run never settled", panel=panel)
    finally:
        gated_stubs.release.set()
        worker.join(WAIT)
    wait_for(lambda: panel._result is not None, "the settled result never reached the panel", panel=panel)
    result = panel._result
    assert result.cancelled is True
    assert result.succeeded_count == 0 and result.failed_count == 0, "cancelled is neither a success nor a failure"
    for name in ("first.txt", "second.txt"):
        destination = next(entry.destination for entry in panel.destinations().values() if entry.source.name == name)
        assert not destination.exists(), f"{name}: nothing unfinished is published after Cancel"


def test_the_file_that_won_the_commit_is_a_success_and_the_one_that_lost_is_stopped(make_panel, output_base, tmp_path, gated_stubs,
                                                                                    monkeypatch):
    """Both sides of the commit boundary in one real run, through the real panel, the real controller and the real publication.
    "first" has been authorized and is inside its rename when Cancel is pressed; "second" is still converting. Cancel returns
    with the rename still parked (the GUI thread is never held up) and names the one commit it cannot stop. The winner is whole
    and a success; the loser is denied and leaves nothing; the run is cancelled; Retry Failed offers neither.

    The per-item status of a stopped file is ``NOT_ATTEMPTED``, not a status of its own (Decisions 2026-11-05): the result object
    cannot tell it from a file that never started, and the log line can. Pinned here so that limitation stays deliberate."""
    publication = tts_dispatch.publication  # the instance the panel publishes through, whatever an earlier test re-imported

    reached, release = threading.Event(), threading.Event()
    real = publication._publish_no_clobber

    def parked_rename(staged, final):
        if "first" in Path(final).name:
            reached.set()
            assert release.wait(WAIT), "the rename was never released"
        return real(staged, final)

    monkeypatch.setattr(publication, "_publish_no_clobber", parked_rename)
    gated_stubs.gate_on = "second"  # still converting when Cancel is pressed
    panel, _chosen = direct_panel(make_panel, tmp_path, "first.txt", "second.txt")
    panel.workers_var.set("2")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    controller = panel._controller
    destinations = {entry.source.name: entry.destination for entry in panel.destinations().values()}
    try:
        assert reached.wait(WAIT), "the first file never reached its rename"
        assert gated_stubs.entered.wait(WAIT), "the second file never started"
        panel.cancel_job()  # on this thread, the GUI thread: were it held up behind the rename, this line would never return
        assert controller.cancel_check() is True
        assert controller.commits_in_flight == 1, "the commit that can still land is named"
        assert not destinations["first.txt"].exists(), "the rename is still parked: this is the window under test"
        assert not controller.is_terminal, "the run settled with a result still becoming final"
    finally:
        release.set()
        gated_stubs.release.set()
    wait_for(lambda: controller.is_terminal, "the run never settled", panel=panel)
    worker.join(WAIT)
    wait_for(lambda: panel._result is not None, "the settled result never reached the panel", panel=panel)
    result = panel._result
    assert controller.commits_in_flight == 0
    assert result.cancelled is True
    assert destinations["first.txt"].read_bytes() == b"audio", "the winner is whole"
    assert not destinations["second.txt"].exists(), "the loser left nothing"
    assert result.succeeded_count == 1 and result.failed_count == 0 and result.not_attempted_count == 1
    assert result.retryable_ids == (), "Retry Failed offers neither"
    text = log_text(panel)
    assert "first.txt — completed" in text
    assert "second.txt — stopped (cancelled); nothing unfinished was saved" in text
    assert "first.txt — stopped" not in text and "second.txt — completed" not in text
    # v0.7.2 Phase 6, ACT72-004: the closing line counts what became of each file, not only that the run was cancelled.
    closing = "Cancelled: 1 finished, 1 stopped (nothing unfinished was saved), 0 not started."
    wait_for(lambda: closing in panel.log.details, "the closing line never came", panel=panel)


def test_a_cancel_that_loses_to_the_last_files_commit_still_ends_as_a_cancelled_run(make_panel, output_base, tmp_path, gated_stubs,
                                                                                    monkeypatch):
    """The run-level answer when every file finished anyway: the person pressed Cancel, so the run says Cancelled, and the item
    says what really became of the file. Behaviour since v0.6.5 (the loop's ``if self.cancel_check()``), not changed here: pinned
    so that the report of it stays true. The file is whole and a success, and nothing is offered for retry."""
    publication = tts_dispatch.publication
    reached, release = threading.Event(), threading.Event()
    real = publication._publish_no_clobber

    def parked_rename(staged, final):
        reached.set()
        assert release.wait(WAIT), "the rename was never released"
        return real(staged, final)

    monkeypatch.setattr(publication, "_publish_no_clobber", parked_rename)
    panel, _chosen = direct_panel(make_panel, tmp_path, "only.txt")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    controller = panel._controller
    destination = next(entry.destination for entry in panel.destinations().values())
    try:
        assert reached.wait(WAIT), "the file never reached its rename"
        panel.cancel_job()
    finally:
        release.set()
    wait_for(lambda: controller.is_terminal, "the run never settled", panel=panel)
    worker.join(WAIT)
    wait_for(lambda: panel._result is not None, "the settled result never reached the panel", panel=panel)
    result = panel._result
    assert result.cancelled is True
    assert result.succeeded_count == 1 and result.failed_count == 0 and result.retryable_ids == ()
    assert destination.read_bytes() == b"audio"
    assert "only.txt — completed" in log_text(panel)


@pytest.mark.parametrize("ending", ["finished", "fatal"])
def test_a_run_does_not_settle_while_a_commit_it_authorized_is_still_landing(make_panel, output_base, tmp_path, gated_stubs,
                                                                             monkeypatch, ending):
    """No Cancel in sight, and the other file is done. The run still waits for the file inside its rename, on the way to a normal
    ending and when the run loop itself breaks: no terminal state is reported until that attempt is over."""
    publication = tts_dispatch.publication
    reached, release = threading.Event(), threading.Event()
    real = publication._publish_no_clobber

    def parked_rename(staged, final):
        if "first" in Path(final).name:
            reached.set()
            assert release.wait(WAIT), "the rename was never released"
        return real(staged, final)

    monkeypatch.setattr(publication, "_publish_no_clobber", parked_rename)
    record_success = tts_worker.RunContext.record_success
    recorded = threading.Event()

    def recording(self, *arguments, **options):
        recorded.set()
        if ending == "fatal":
            raise RuntimeError("the run loop broke")
        return record_success(self, *arguments, **options)

    monkeypatch.setattr(tts_worker.RunContext, "record_success", recording)
    panel, _chosen = direct_panel(make_panel, tmp_path, "first.txt", "second.txt")
    panel.workers_var.set("2")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    controller = panel._controller
    destinations = {entry.source.name: entry.destination for entry in panel.destinations().values()}
    try:
        assert reached.wait(WAIT), "the first file never reached its rename"
        assert recorded.wait(WAIT), "the second file never finished"
        time.sleep(SETTLE)
        assert controller.commits_in_flight == 1
        assert not controller.is_terminal, "the run settled with a result still becoming final"
    finally:
        release.set()
    wait_for(lambda: controller.is_terminal, "the run never settled", panel=panel)
    worker.join(WAIT)
    assert controller.commits_in_flight == 0
    assert destinations["first.txt"].read_bytes() == b"audio", "the file that was landing is whole"
    assert controller.state is (panel_module.JobState.FAILED if ending == "fatal" else panel_module.JobState.SUCCEEDED)


# --------------------------------------------------------------------------- #
# E. Real engines through the real panel: only the network request is replaced
# --------------------------------------------------------------------------- #


_CLIP: dict[str, bytes] = {}


def _clip() -> bytes:
    if "mp3" not in _CLIP:
        from pydub.generators import Sine
        from act.media.ffmpeg import utils as ffmpeg_utils

        ffmpeg_utils.configure_pydub()
        buf = io.BytesIO()
        Sine(440, sample_rate=24000).to_audio_segment(duration=90, volume=-20).export(buf, format="mp3")
        _CLIP["mp3"] = buf.getvalue()
    return _CLIP["mp3"]


class FakeService:
    """The Edge network request, both routes. Everything else -- runner, engine, folder worker -- is real.

    ``barrier`` must be reached by every file from inside its first request: a file that could not start until
    another finished would break it. ``fail_word`` makes requests containing it fail; ``after_barrier`` runs once
    every file is inside synthesis.
    """

    def __init__(self, barrier=None, fail_word=None, after_barrier=None, delay=0.0):
        self.barrier = barrier
        self.fail_word = fail_word
        self.after_barrier = after_barrier
        #: v0.9.0 D-90-1: how long each request takes, as a real one does, so that requests are really in flight.
        self.delay = delay
        self.lock = threading.Lock()
        self.seen: set[str] = set()
        self.requests: list[tuple[str, str]] = []
        self.in_flight = 0

    def _request(self, key: str, text: str, path) -> None:
        with self.lock:
            self.requests.append((key, text))
            first = key not in self.seen
            self.seen.add(key)
            self.in_flight += 1
        try:
            if first and self.barrier is not None:
                self.barrier.wait(WAIT)
                if self.after_barrier is not None:
                    self.after_barrier()
            if self.delay:
                time.sleep(self.delay)
            if self.fail_word and self.fail_word in text:
                raise ValueError("simulated request failure")  # a local error: never retried, never slept on
            Path(path).write_bytes(_clip())
        finally:
            with self.lock:
                self.in_flight -= 1

    def edgespeak(self, sentence, speaker, filename):
        self._request(os.path.dirname(os.path.abspath(filename)), sentence, filename)

    def chunk(self, text, path, voice, rate):
        self._request(str(Path(path).parent), text, path)

    def install(self, monkeypatch):
        from act.features.tts.edge import batch_convert
        from act.features.tts.edge import epub2tts_edge as engine

        monkeypatch.setattr(engine, "run_edgespeak", self.edgespeak)
        monkeypatch.setattr(engine, "_SENTENCE_TOKENIZER", None, raising=False)
        monkeypatch.setattr(batch_convert, "synthesize_chunk_mp3", self.chunk)
        monkeypatch.setattr(batch_convert, "INTER_CHUNK_DELAY_SEC", 0)
        return self

    def texts_by_source(self) -> dict[str, list[str]]:
        grouped: dict[str, list[str]] = {}
        for key, text in self.requests:
            grouped.setdefault(key, []).append(text)
        return {texts[0].split()[0]: texts for texts in grouped.values()}


def _once(action):
    """*action* the first time only, for a hook every worker passes through."""
    asked = threading.Lock()

    def run():
        if asked.acquire(blocking=False):
            action()

    return run


def book(folder: Path, name: str, word: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(f"{word} speaks first. {word} speaks again.\n\n{word} closes the file.\n", encoding="utf-8")
    return path


def real_panel(make_panel, direct=(), folders=()):
    pending = list(folders)
    panel = make_panel(choose_files=lambda: tuple(direct),
                       choose_folder=lambda: (pending.pop(0),) if pending else ())
    if direct:
        panel.importer.add_files()
    for _ in folders:
        panel.importer.add_folder()
        panel._pump.tick()
    return panel


needs_ffmpeg = pytest.mark.skipif(
    not __import__("act.media.ffmpeg.utils", fromlist=["have_ffmpeg"]).have_ffmpeg(),
    reason="requires a real ffmpeg/ffprobe pair")


@needs_ffmpeg
def test_eight_direct_edge_files_convert_at_once_through_the_real_panel(make_panel, output_base, tmp_path,
                                                                        monkeypatch):
    machine(monkeypatch, cpus=16)
    service = FakeService(barrier=threading.Barrier(8)).install(monkeypatch)
    words = [f"Voice{chr(65 + i)}" for i in range(8)]
    chosen = tuple(book(tmp_path / "Loose", f"{w}.txt", w) for w in words)
    panel = real_panel(make_panel, direct=chosen)
    panel.workers_var.set("8")
    progress: list[tuple[int, int]] = []
    real_progress = tts_worker.RunPublisher.progress

    def spy(self, completed, total=None, **kwargs):
        progress.append((completed, total))
        return real_progress(self, completed, total, **kwargs)

    monkeypatch.setattr(tts_worker.RunPublisher, "progress", spy)

    params = run_attempt(panel)

    assert "Requested workers: 8 | Effective workers: 8" in log_text(panel)
    result = panel._result
    assert result is not None and result.succeeded_count == 8 and not result.cancelled
    for item in params["items"]:
        assert item["destination"].is_file() and item["destination"].stat().st_size > 0
    grouped = service.texts_by_source()
    assert sorted(grouped) == sorted(words)
    for word, texts in grouped.items():
        assert texts == [f"{word} speaks first.", f"{word} speaks again.", f"{word} closes the file."]
    assert progress[0] == (0, 8) and [c for c, _t in progress[1:]] == list(range(1, 9)), progress


@needs_ffmpeg
def test_the_detailed_log_stays_readable_while_eight_files_convert_at_once(make_panel, output_base, tmp_path,
                                                                           monkeypatch):
    """Found on HOME-PC's real 8-file run: tqdm stacks simultaneous bars with newlines and cursor-up codes, which the
    log pane showed as empty "[file] " lines and raw escape characters. Every line must say something, and no
    terminal control codes reach the pane; each file still gets its own progress line, as with one worker."""
    machine(monkeypatch, cpus=16)
    FakeService(barrier=threading.Barrier(8)).install(monkeypatch)  # every file's bar is live at the same time
    words = [f"Voice{chr(65 + i)}" for i in range(8)]
    chosen = tuple(book(tmp_path / "Loose", f"{w}.txt", w) for w in words)
    panel = real_panel(make_panel, direct=chosen)
    panel.workers_var.set("8")

    run_attempt(panel)

    assert panel._result.succeeded_count == 8
    details = list(panel.log.details)
    assert not [line for line in details if "\x1b" in line]
    assert not [line for line in details if re.fullmatch(r"\[[^\]]+\]\s*", line)]
    for word in words:
        bars = [line for line in details if line.startswith(f"[{word}.txt] ") and "Generating audio files" in line]
        assert len(bars) == 1 and "100%" in bars[0], bars


def _commit_owners(monkeypatch) -> list:
    """What each attempt to make a result final was ordered against, as the real publication saw it. A wrapped check has no owner
    and falls back to a last look, and a run with no Cancel in it would otherwise look exactly the same."""
    publication = tts_dispatch.publication
    real = publication.authorized_commit
    owners: list = []

    def spy(cancel_check, message="Cancelled."):
        owners.append(getattr(cancel_check, "__self__", None))
        return real(cancel_check, message)

    monkeypatch.setattr(publication, "authorized_commit", spy)
    return owners


@needs_ffmpeg
def test_both_edge_routes_order_every_commit_against_the_runs_own_controller(make_panel, output_base, tmp_path, monkeypatch):
    owners = _commit_owners(monkeypatch)
    FakeService(barrier=threading.Barrier(2)).install(monkeypatch)
    root = tmp_path / "Library"
    book(root, "b.txt", "FolderB")
    panel = real_panel(make_panel, direct=(book(tmp_path / "Loose", "a.txt", "DirectA"),), folders=(root,))
    panel.workers_var.set("2")

    params = run_attempt(panel)

    assert panel._result.succeeded_count == 2
    # Direct: the engine's private scratch file, then the destination. Folder: the destination.
    assert owners == [params["controller"]] * 3


@pytest.mark.parametrize("backend", ["kokoro", "omnivoice"])  # (and "chatterbox" until v0.9.0 P01-D)
def test_each_local_engine_orders_its_commit_against_the_runs_own_controller(make_panel, output_base, tmp_path, monkeypatch, backend):
    from act.features.tts import voices as vr
    from act.features.tts.edge import epub2tts_edge as engine

    _LocalEngineStubs(monkeypatch)
    owners = _commit_owners(monkeypatch)
    monkeypatch.setattr(engine, "ensure_punkt", lambda: None)
    monkeypatch.setattr(tts_worker, "ensure_punkt", lambda: None)
    voice = next(voice for voice in vr.VOICES if voice.backend == backend)
    panel, _chosen = direct_panel(make_panel, tmp_path, "one.txt")
    panel.selected_voice_label.set(voice.display_label)
    panel._on_voice_selected()
    # Whether this machine has the voice's models is not the question here, and a refusal is a modal dialog nobody would answer.
    monkeypatch.setattr(panel, "_refresh_voice_status", lambda _entry: (True, ""))
    # v0.8.2 Checkpoint 4: the preparation worker asks the same question once more before it hands the plan over.
    monkeypatch.setattr(panel, "_readiness_question", lambda _entry: (lambda: (True, "")))
    monkeypatch.setattr(panel_module.messagebox, "showwarning", lambda *arguments, **options: pytest.fail(f"refused: {arguments}"))

    params = run_attempt(panel)

    assert panel._result.succeeded_count == 1
    assert owners == [params["controller"]]


@needs_ffmpeg
def test_direct_and_folder_files_overlap_with_the_real_engines(make_panel, output_base, tmp_path, monkeypatch):
    service = FakeService(barrier=threading.Barrier(4)).install(monkeypatch)
    direct = (book(tmp_path / "Loose", "a.txt", "DirectA"), book(tmp_path / "Loose", "b.txt", "DirectB"))
    root = tmp_path / "Library"
    book(root, "c.txt", "FolderC")
    book(root / "Sub", "d.txt", "FolderD")
    panel = real_panel(make_panel, direct=direct, folders=(root,))
    panel.workers_var.set("4")

    params = run_attempt(panel)

    assert "Requested workers: 4 | Effective workers: 4" in log_text(panel)
    assert panel._result.succeeded_count == 4
    assert all(item["destination"].is_file() for item in params["items"])
    grouped = service.texts_by_source()
    assert sorted(grouped) == ["DirectA", "DirectB", "FolderC", "FolderD"]
    # The folder route sends whole chunks; the direct route sends sentences. Both carry only their own file's text.
    assert grouped["FolderC"] == ["FolderC speaks first. FolderC speaks again.\n\nFolderC closes the file."]


def test_a_folder_run_leaves_no_empty_working_folder_in_its_output(make_panel, output_base, tmp_path, monkeypatch):
    FakeService().install(monkeypatch)
    root = tmp_path / "Library"
    book(root, "c.txt", "FolderC")
    book(root, "d.txt", "FolderD")
    panel = real_panel(make_panel, folders=(root,))
    panel.workers_var.set("2")
    params = run_attempt(panel)
    assert panel._result.succeeded_count == 2
    assert not (Path(params["run_directory"]) / ".tmp_chunks").exists()


def test_a_run_clears_only_what_an_interrupted_run_of_its_own_left(make_panel, output_base, tmp_path, monkeypatch):
    """An unfinished assembly's working WAV can be as large as the narration, in the owner's output folder, for good."""
    from act.features.tts.edge import batch_convert
    from act.features.tts import publication

    FakeService().install(monkeypatch)
    monkeypatch.setattr(publication, "process_is_alive", lambda pid: False)
    old = time.time() - batch_convert.STALE_CHUNK_FOLDER_SECONDS - 60

    def left_behind(run, name, age):
        folder = output_base / "TTS-Audiobook-Outputs" / run / ".tmp_chunks" / name
        folder.mkdir(parents=True)
        (folder / "assembly.wav").write_bytes(b"x")
        os.utime(folder, (age, age))
        return folder

    stale = left_behind("TTS-Audiobook-1", "00000bad-deadbeef", old)
    recent = left_behind("TTS-Audiobook-2", "00000bad-deadbee0", time.time())
    theirs = left_behind("TTS-Audiobook-3", "not-one-of-ours", old)
    root = tmp_path / "Library"
    book(root, "c.txt", "FolderC")
    panel = real_panel(make_panel, folders=(root,))
    run_attempt(panel)
    assert panel._result.succeeded_count == 1
    assert not stale.exists() and recent.exists() and theirs.exists()
    assert f"Removed working files left by an interrupted run: {stale.name}" in log_text(panel)


@pytest.mark.skipif(os.name != "nt", reason="recovering another process's files is proved on Windows only")
def test_a_run_removes_what_a_killed_run_left_in_the_temp_folder_and_nothing_else(make_panel, output_base, tmp_path,
                                                                                 monkeypatch):
    """ACT72-009 through the real panel: the run's start clears a workspace whose owner is provably gone, leaves a running
    owner's and anything foreign, says what it did, and then converts (v0.7.2)."""
    import json
    import tempfile

    from act.core import work_area

    FakeService().install(monkeypatch)
    temp = tmp_path / "temp"
    temp.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temp))

    def workspace(owner, token):
        folder = temp / work_area.ROOT_NAME / token
        (folder / "1").mkdir(parents=True)
        (folder / "1" / "assembly.wav").write_bytes(b"W" * 64)
        (folder / work_area.MANIFEST_NAME).write_text(json.dumps({
            "schema": work_area.SCHEMA, "version": work_area.VERSION, "token": token, "workspace": str(folder),
            "owner": owner, "entries": {"1": {"kind": "edge", "retention": "disposable", "state": "active"}}}),
            encoding="utf-8")
        return folder

    killed = workspace({"pid": os.getpid(), "created": 1}, "00000000deadbeef")  # its id since reused by this process
    running = workspace({"pid": os.getpid(), "created": work_area._own_creation_time()}, "00000000feedface")
    foreign = temp / work_area.ROOT_NAME / "someone-elses"
    foreign.mkdir()
    legacy = temp / "epub2tts_k3x9q1ab"
    legacy.mkdir()
    root = tmp_path / "Library"
    book(root, "c.txt", "FolderC")
    panel = real_panel(make_panel, folders=(root,))
    run_attempt(panel)
    assert panel._result.succeeded_count == 1
    assert not killed.exists()
    assert (running / "1" / "assembly.wav").read_bytes() == b"W" * 64 and foreign.is_dir() and legacy.is_dir()
    log = log_text(panel)
    assert "Removed 1 temporary folder left by an interrupted run." in log
    assert f"Left in the temporary folder, not a name this tool makes: {foreign}" in log
    assert str(running) not in log and legacy.name not in log, "a running owner and anything outside are not reported"


def test_running_out_of_memory_on_both_routes_falls_back_and_succeeds_through_the_panel(make_panel, output_base, tmp_path, monkeypatch):
    from pydub import AudioSegment

    service = FakeService().install(monkeypatch)
    _clip()  # it is made by the export refused below, and kept
    real_export = AudioSegment.export
    refused = []

    def export(self, out_f=None, *args, **kwargs):
        if kwargs.get("format") == "mp3":
            refused.append(out_f)
            raise MemoryError()
        return real_export(self, out_f, *args, **kwargs)

    monkeypatch.setattr(AudioSegment, "export", export)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE_MIN_PCM_BYTES", 0)
    direct = (book(tmp_path / "Loose", "a.txt", "DirectA"),)
    root = tmp_path / "Library"
    book(root, "c.txt", "FolderC")
    panel = real_panel(make_panel, direct=direct, folders=(root,))
    panel.workers_var.set("2")
    params = run_attempt(panel)
    assert panel._result.succeeded_count == 2 and len(refused) == 2
    assert all(item["destination"].is_file() for item in params["items"])
    assert log_text(panel).count("Memory ran out while assembling") == 2
    grouped = service.texts_by_source()
    assert len(grouped["DirectA"]) == len(set(grouped["DirectA"])), "nothing asked for twice"
    assert len(grouped["FolderC"]) == 1


def test_running_out_of_memory_with_nothing_left_to_try_tells_the_person_why(make_panel, output_base, tmp_path, monkeypatch):
    from act.features.tts.edge import batch_convert
    from act.features.tts.audio import disk_assembly
    from act.features.tts.edge import runner

    FakeService().install(monkeypatch)
    out_of_memory = lambda *a, **k: (_ for _ in ()).throw(MemoryError())  # noqa: E731

    monkeypatch.setattr(runner, "make_mp3", out_of_memory)
    monkeypatch.setattr(batch_convert, "merge_mp3s", out_of_memory)
    monkeypatch.setattr(disk_assembly, "encode_mp3", out_of_memory)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE_MIN_PCM_BYTES", 0)
    monkeypatch.setattr(worker_limits, "DISK_RETRY_PAUSE_SECONDS", 0)
    direct = (book(tmp_path / "Loose", "a.txt", "DirectA"),)
    root = tmp_path / "Library"
    book(root, "c.txt", "FolderC")
    panel = real_panel(make_panel, direct=direct, folders=(root,))
    panel.workers_var.set("2")
    params = run_attempt(panel)
    assert panel._result.succeeded_count == 0
    records = panel._result.failures.records
    assert len(records) == 2
    for record in records:
        assert "ran out of memory" in record.display_message and "Close other programs" in record.display_message, record
    assert not any(item["destination"].exists() for item in params["items"])
    assert worker_limits.ASSEMBLY_GATE._in_use == 0


@needs_ffmpeg
def test_a_direct_pdf_and_a_direct_txt_convert_together(make_panel, output_base, tmp_path, monkeypatch):
    from act.features.tts import pdf_extractor

    service = FakeService(barrier=threading.Barrier(2)).install(monkeypatch)
    doc = pdf_extractor.fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Chapter 1")  # the PDF's first line becomes its spoken heading
    page.insert_text((72, 144), "Paper speaks from a page.")
    pdf = tmp_path / "Loose" / "paper.pdf"
    pdf.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(pdf))
    doc.close()
    txt = book(tmp_path / "Loose", "plain.txt", "Plain")
    panel = real_panel(make_panel, direct=(pdf, txt))
    panel.workers_var.set("2")

    run_attempt(panel)

    assert panel._result.succeeded_count == 2
    grouped = service.texts_by_source()
    # Speech preparation (the panel's default) reads the heading's number as a word.
    assert grouped["Chapter"] == ["Chapter one", "Paper speaks from a page."]
    assert grouped["Plain"][0] == "Plain speaks first."


@needs_ffmpeg
def test_retry_failed_reruns_only_the_file_that_failed_beside_others(make_panel, output_base, tmp_path,
                                                                     monkeypatch):
    service = FakeService(barrier=threading.Barrier(4), fail_word="Fragile").install(monkeypatch)
    words = ["Sturdy", "Fragile", "Solid", "Stable"]
    chosen = tuple(book(tmp_path / "Loose", f"{w}.txt", w) for w in words)
    panel = real_panel(make_panel, direct=chosen)
    panel.workers_var.set("4")

    params = run_attempt(panel)

    first = panel._result
    assert first.succeeded_count == 3 and first.has_retryable
    by_name = {item["source"].name: item["destination"] for item in params["items"]}
    assert not by_name["Fragile.txt"].exists(), "the failed file published nothing"
    kept = {name: path.read_bytes() for name, path in by_name.items() if name != "Fragile.txt"}

    service.fail_word = None
    service.barrier = None
    before = len(service.requests)
    retry = run_attempt(panel, panel.retry_failed)

    assert [item["source"].name for item in retry["items"]] == ["Fragile.txt"]
    assert {text.split()[0] for _key, text in service.requests[before:]} == {"Fragile"}
    assert by_name["Fragile.txt"].is_file(), "the retry lands on the occurrence's own planned destination"
    for name, data in kept.items():
        assert by_name[name].read_bytes() == data, f"{name} was rewritten by the retry"


def _stage_files(folder: Path) -> list[Path]:
    from act.core import output_paths

    return [p for p in folder.rglob("*") if p.name.startswith(output_paths.TEMP_SIBLING_PREFIX)]


def _fail_publication_of(monkeypatch, word: str, failure: OSError) -> None:
    """A full disk at the moment *word*'s file gets its final name in the run folder."""
    from act.features.tts import publication

    for name in ("_publish_no_clobber", "_publish_replacing"):
        real = getattr(publication, name)

        def publish(staged, destination, _real=real):
            # Not the runner's publication into the panel's own private folder (since v0.7.2 inside the TTS work area).
            if word in Path(destination).name and "act-tts" not in Path(destination).parts:
                raise failure
            _real(staged, destination)

        monkeypatch.setattr(publication, name, publish)


@needs_ffmpeg
def test_retry_failed_recovers_an_interrupted_publication_and_keeps_its_siblings(make_panel, output_base, tmp_path,
                                                                                 monkeypatch):
    """Direct route: the disk filled just as one finished file was to get its name. It is an ordinary failed item:
    nothing under its name, no staging left, the others intact, and Retry Failed finishes the job."""
    service = FakeService().install(monkeypatch)
    words = ["Sturdy", "Fragile", "Solid"]
    chosen = tuple(book(tmp_path / "Loose", f"{w}.txt", w) for w in words)
    panel = real_panel(make_panel, direct=chosen)
    panel.workers_var.set("3")
    with monkeypatch.context() as during_the_fault:
        _fail_publication_of(during_the_fault, "Fragile", OSError(errno.ENOSPC, "simulated: disk full"))
        params = run_attempt(panel)

    first = panel._result
    assert first.succeeded_count == 2 and first.has_retryable
    by_name = {item["source"].name: item["destination"] for item in params["items"]}
    assert not by_name["Fragile.txt"].exists()
    assert _stage_files(params["run_directory"]) == []
    kept = {name: by_name[name].read_bytes() for name in ("Sturdy.txt", "Solid.txt")}

    before = len(service.requests)
    retry = run_attempt(panel, panel.retry_failed)

    assert [item["source"].name for item in retry["items"]] == ["Fragile.txt"]
    assert {text.split()[0] for _key, text in service.requests[before:]} == {"Fragile"}
    assert by_name["Fragile.txt"].stat().st_size > 0
    assert panel._result.has_retryable is False
    for name, data in kept.items():
        assert by_name[name].read_bytes() == data, name


@needs_ffmpeg
def test_retry_failed_recovers_an_interrupted_folder_publication_in_its_mirrored_folder(make_panel, output_base, tmp_path,
                                                                                        monkeypatch):
    """Folder route, a nested source: the same recovery, at the same mirrored destination."""
    service = FakeService().install(monkeypatch)
    root = tmp_path / "Library"
    book(root, "Sturdy.txt", "Sturdy")
    book(root / "Volume One", "Fragile.txt", "Fragile")
    panel = real_panel(make_panel, folders=(root,))
    panel.workers_var.set("2")
    with monkeypatch.context() as during_the_fault:
        _fail_publication_of(during_the_fault, "Fragile", OSError(errno.ENOSPC, "simulated: disk full"))
        params = run_attempt(panel)

    by_name = {item["source"].name: item["destination"] for item in params["items"]}
    assert "Volume One" in by_name["Fragile.txt"].parts, "mirrored"
    assert not by_name["Fragile.txt"].exists()
    assert by_name["Sturdy.txt"].stat().st_size > 0
    assert _stage_files(params["run_directory"]) == []
    kept = by_name["Sturdy.txt"].read_bytes()

    retry = run_attempt(panel, panel.retry_failed)

    assert [item["source"].name for item in retry["items"]] == ["Fragile.txt"]
    assert retry["items"][0]["destination"] == by_name["Fragile.txt"], "the frozen destination"
    assert by_name["Fragile.txt"].stat().st_size > 0
    assert by_name["Sturdy.txt"].read_bytes() == kept
    assert service.requests


@needs_ffmpeg
def test_overwrite_off_keeps_a_file_that_appears_during_synthesis_and_fails_only_that_item(make_panel, output_base,
                                                                                           tmp_path, monkeypatch):
    """Codex HIGH-001, through the real panel: a planned name is taken while the run is converting."""
    holder: dict = {}

    def claim_the_name():
        destinations = holder["panel"].destinations()
        for entry in destinations.values():
            if entry.source.name == "Contested.txt":
                entry.destination.parent.mkdir(parents=True, exist_ok=True)
                entry.destination.write_bytes(b"someone else's file")

    FakeService(barrier=threading.Barrier(2), after_barrier=_once(claim_the_name)).install(monkeypatch)
    chosen = (book(tmp_path / "Loose", "Contested.txt", "Contested"), book(tmp_path / "Loose", "Free.txt", "Free"))
    panel = real_panel(make_panel, direct=chosen)
    holder["panel"] = panel
    panel.workers_var.set("2")
    assert panel.overwrite_var.get() is False, "a default run"

    params = run_attempt(panel)

    by_name = {item["source"].name: item["destination"] for item in params["items"]}
    assert by_name["Contested.txt"].read_bytes() == b"someone else's file"
    assert by_name["Free.txt"].stat().st_size > 0
    result = panel._result
    assert result.succeeded_count == 1 and result.has_retryable
    assert _stage_files(params["run_directory"]) == []


@needs_ffmpeg
@pytest.mark.parametrize("route", ["direct", "folder"])
def test_a_default_retry_never_replaces_a_file_at_its_destination(make_panel, output_base, tmp_path, monkeypatch, route):
    """The real engines. The first attempt fails; something is then saved at that path; Retry Failed must leave it."""
    service = FakeService(fail_word="Fragile").install(monkeypatch)
    root = tmp_path / "Library"
    chosen = (book(root, "Fragile.txt", "Fragile"), book(root, "Sturdy.txt", "Sturdy"))
    panel = (real_panel(make_panel, direct=chosen) if route == "direct" else real_panel(make_panel, folders=(root,)))
    panel.workers_var.set("2")
    params = run_attempt(panel)
    by_name = {item["source"].name: item["destination"] for item in params["items"]}
    foreign = by_name["Fragile.txt"]
    assert not foreign.exists()
    foreign.write_bytes(b"not from any attempt")
    kept = by_name["Sturdy.txt"].read_bytes()

    service.fail_word = None
    before = len(service.requests)
    run_attempt(panel, panel.retry_failed)

    assert foreign.read_bytes() == b"not from any attempt"
    assert panel._result.has_retryable, "it failed, and says so"
    assert "already exists" in log_text(panel)
    assert len(service.requests) == before, "and did not synthesise a file it could never publish"
    assert by_name["Sturdy.txt"].read_bytes() == kept
    assert _stage_files(params["run_directory"]) == []


@needs_ffmpeg
@pytest.mark.parametrize("route", ["direct", "folder"])
def test_a_ticked_box_replaces_on_retry_whole_and_only_for_that_run(make_panel, output_base, tmp_path, monkeypatch, route):
    service = FakeService(fail_word="Fragile").install(monkeypatch)
    root = tmp_path / "Library"
    chosen = (book(root, "Fragile.txt", "Fragile"), book(root, "Sturdy.txt", "Sturdy"))
    panel = (real_panel(make_panel, direct=chosen) if route == "direct" else real_panel(make_panel, folders=(root,)))
    panel.workers_var.set("2")
    panel.overwrite_var.set(True)
    params = run_attempt(panel)
    by_name = {item["source"].name: item["destination"] for item in params["items"]}
    target = by_name["Fragile.txt"]
    target.write_bytes(b"replace me")
    panel.overwrite_var.set(False)  # the run froze its own choice

    service.fail_word = None
    run_attempt(panel, panel.retry_failed)

    assert panel._result.has_retryable is False
    assert target.read_bytes() != b"replace me" and target.stat().st_size > 0
    assert _stage_files(params["run_directory"]) == []


class _LocalEngineStubs:
    """Both local engines at ``sys.modules`` (three until v0.9.0 P01-D removed Chatterbox Turbo's). Each writes to the
    path it is given, as the real ones do."""

    def __init__(self, monkeypatch, *, during=None, failing=None):
        self.calls: list[str] = []
        self.during = during
        self.failing = failing
        for module_name, entry in (("act.features.tts.engines.kokoro", "kokoro_file_to_mp3"),
                                   ("act.features.tts.engines.omnivoice.synth", "omnivoice_file_to_mp3")):
            module = types.ModuleType(module_name)
            setattr(module, entry, self.engine)
            monkeypatch.setitem(sys.modules, module_name, module)

    def engine(self, source_path, output_mp3_path, voice_id, **kwargs):
        self.calls.append(str(output_mp3_path))
        if self.during is not None:
            self.during()
        Path(output_mp3_path).write_bytes(b"half an encode")
        if self.failing is not None:
            raise self.failing
        Path(output_mp3_path).write_bytes(b"new audio")


LOCAL_ENGINES = [tts_dispatch.convert_with_kokoro, tts_dispatch.convert_with_omnivoice]


def _local_params(overwrite=None):
    params = {"voice_id": "v", "kokoro_speed": 1.0, "end_pause": 0, "paragraph_pause": 1, "bitrate": "192k"}
    if overwrite is not None:
        params["overwrite"] = overwrite
    return params


def _local_item(tmp_path):
    source = tmp_path / "book.txt"
    source.write_text("Words.", encoding="utf-8")
    destination = tmp_path / "run" / "book-Voice.mp3"
    destination.parent.mkdir(parents=True, exist_ok=True)
    return {"item_id": "occ-1", "source": source, "destination": destination}


@pytest.mark.parametrize("convert", LOCAL_ENGINES)
def test_a_local_engine_publishes_whole_and_never_writes_at_the_destination_itself(tmp_path, monkeypatch, convert):
    item = _local_item(tmp_path)
    stubs = _LocalEngineStubs(monkeypatch)
    convert(item, _local_params(False), None, lambda _m: None, lambda: False)
    assert item["destination"].read_bytes() == b"new audio"
    assert Path(stubs.calls[0]) != item["destination"]
    assert _stage_files(item["destination"].parent) == []


@pytest.mark.parametrize("convert", LOCAL_ENGINES)
@pytest.mark.parametrize("overwrite", [False, None], ids=["off", "absent"])
def test_a_local_engine_does_not_even_start_when_it_could_not_publish(tmp_path, monkeypatch, convert, overwrite):
    item = _local_item(tmp_path)
    item["destination"].write_bytes(b"theirs")
    stubs = _LocalEngineStubs(monkeypatch)
    with pytest.raises(FileExistsError):
        convert(item, _local_params(overwrite), None, lambda _m: None, lambda: False)
    assert stubs.calls == [], "no model loaded for a file it could never publish"
    assert item["destination"].read_bytes() == b"theirs"


@pytest.mark.parametrize("convert", LOCAL_ENGINES)
def test_a_local_engine_never_replaces_a_file_that_appears_while_it_runs(tmp_path, monkeypatch, convert):
    item = _local_item(tmp_path)
    _LocalEngineStubs(monkeypatch, during=lambda: item["destination"].write_bytes(b"appeared meanwhile"))
    with pytest.raises(FileExistsError):
        convert(item, _local_params(False), None, lambda _m: None, lambda: False)
    assert item["destination"].read_bytes() == b"appeared meanwhile"
    assert _stage_files(item["destination"].parent) == []


@pytest.mark.parametrize("convert", LOCAL_ENGINES)
def test_a_ticked_box_lets_a_local_engine_replace_whole(tmp_path, monkeypatch, convert):
    item = _local_item(tmp_path)
    item["destination"].write_bytes(b"replace me")
    _LocalEngineStubs(monkeypatch)
    convert(item, _local_params(True), None, lambda _m: None, lambda: False)
    assert item["destination"].read_bytes() == b"new audio"


@pytest.mark.parametrize("convert", LOCAL_ENGINES)
@pytest.mark.parametrize("failure", [RuntimeError("the engine failed"), tts_worker.ConversionCancelled("cancelled")],
                         ids=["failed", "cancelled"])
def test_a_failed_or_cancelled_local_engine_leaves_a_ticked_destination_untouched(tmp_path, monkeypatch, convert, failure):
    """The engine's half-written file is in scratch; the old output stays whole, even with permission to replace it."""
    item = _local_item(tmp_path)
    item["destination"].write_bytes(b"the old valid output")
    _LocalEngineStubs(monkeypatch, failing=failure)
    with pytest.raises(type(failure)):
        convert(item, _local_params(True), None, lambda _m: None, lambda: False)
    assert item["destination"].read_bytes() == b"the old valid output"
    assert _stage_files(item["destination"].parent) == []


@pytest.mark.parametrize("convert", LOCAL_ENGINES)
def test_a_cancel_after_a_local_engine_finished_publishes_nothing(tmp_path, monkeypatch, convert):
    """The model and the encoder are done, only publication is left, and Cancel lands. All three local routes answer to it: the
    review candidate left Qwen3's call to the shared publication step without the check, so Qwen3 published regardless
    (that engine was removed in v0.9.0 P01-C; OmniVoice takes the same shared step)."""
    item = _local_item(tmp_path)
    item["destination"].write_bytes(b"the old valid output")
    cancelled = threading.Event()
    _LocalEngineStubs(monkeypatch, during=cancelled.set)
    with pytest.raises(tts_worker.ConversionCancelled):
        convert(item, _local_params(True), None, lambda _m: None, cancelled.is_set)
    assert item["destination"].read_bytes() == b"the old valid output"
    assert _stage_files(item["destination"].parent) == []


@needs_ffmpeg
def test_a_run_whose_assemblies_cannot_overlap_still_synthesises_side_by_side(make_panel, output_base, tmp_path,
                                                                              monkeypatch):
    """The second memory layer: when memory allows one assembly at a time, only assembly waits. The barrier proves all
    four files were inside synthesis together; the counter proves no two were assembling at once."""
    from act.features.tts.edge import runner

    machine(monkeypatch)
    # The plan admits all four; the gate then sees real sizes and only 1 GiB usable, so each takes the whole of it.
    tight = worker_limits.MemoryInfo(5 * GB, 16 * GB)
    gate = worker_limits.AssemblyGate(lambda: tight, poll_seconds=0.01)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE", gate)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE_MIN_PCM_BYTES", 0)
    monkeypatch.setattr(worker_limits, "FILE_BASE_BYTES", int(0.8 * GB))  # each join budgeted at more than half of it
    lock = threading.Lock()
    inside = [0]
    peak = [0]
    real_make = runner.make_mp3

    def make_mp3(*args, **kwargs):
        with lock:
            inside[0] += 1
            peak[0] = max(peak[0], inside[0])
        try:
            time.sleep(0.05)
            return real_make(*args, **kwargs)
        finally:
            with lock:
                inside[0] -= 1

    monkeypatch.setattr(runner, "make_mp3", make_mp3)
    FakeService(barrier=threading.Barrier(4)).install(monkeypatch)
    chosen = tuple(book(tmp_path / "Loose", f"{w}.txt", w) for w in ("One", "Two", "Three", "Four"))
    panel = real_panel(make_panel, direct=chosen)
    panel.workers_var.set("4")

    params = run_attempt(panel)

    assert panel._result.succeeded_count == 4
    assert peak[0] == 1
    assert all(item["destination"].stat().st_size > 0 for item in params["items"])


@needs_ffmpeg
def test_a_run_with_no_room_to_assemble_in_memory_finishes_every_file_on_disk_side_by_side(make_panel, output_base, tmp_path,
                                                                                         monkeypatch):
    """Codex HIGH-002B through the real panel: the plan admitted four, the gate sees nothing fits in memory. All four still
    synthesise together (the barrier) and all four finish, with the bytes a roomy machine gives, no memory route touched."""
    from act.features.tts.edge import runner

    words = ("One", "Two", "Three", "Four")
    FakeService().install(monkeypatch)
    roomy = real_panel(make_panel, direct=tuple(book(tmp_path / "Roomy", f"{w}.txt", w) for w in words))
    roomy.workers_var.set("4")
    expected = {item["source"].name: item["destination"].read_bytes() for item in run_attempt(roomy)["items"]}

    tight = worker_limits.MemoryInfo(3 * GB, 16 * GB)  # below the 4 GiB kept for Windows; room for the disk route
    gate = worker_limits.AssemblyGate(lambda: tight, poll_seconds=0.01)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE", gate)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE_MIN_PCM_BYTES", 0)

    def forbidden(*_args, **_kwargs):
        raise AssertionError("assembled in memory after being told not to")

    monkeypatch.setattr(runner, "make_mp3", forbidden)
    FakeService(barrier=threading.Barrier(4)).install(monkeypatch)
    panel = real_panel(make_panel, direct=tuple(book(tmp_path / "Tight", f"{w}.txt", w) for w in words))
    panel.workers_var.set("4")

    params = run_attempt(panel)

    assert panel._result.succeeded_count == 4
    assert "Requested workers: 4 | Effective workers: 4" in log_text(panel)
    assert "assembled on disk" in log_text(panel)
    assert {item["source"].name: item["destination"].read_bytes() for item in params["items"]} == expected
    assert gate._in_use == 0


@needs_ffmpeg
def test_with_too_little_memory_even_for_the_disk_only_that_file_fails_and_retry_failed_finishes_it(make_panel, output_base,
                                                                                                  tmp_path, monkeypatch):
    """The recovery the failure message promises: nothing published, its siblings untouched, and Retry Failed finishes it
    at the planned destination once there is memory again."""
    service = FakeService().install(monkeypatch)
    machine_state = {"free": 0}
    gate = worker_limits.AssemblyGate(lambda: worker_limits.MemoryInfo(machine_state["free"], 16 * GB), poll_seconds=0.01,
                                      wait_seconds=0.05)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE", gate)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE_MIN_PCM_BYTES", 0)
    panel = real_panel(make_panel, direct=(book(tmp_path / "Loose", "Starved.txt", "Starved"),))

    params = run_attempt(panel)

    destination = params["items"][0]["destination"]
    assert panel._result.succeeded_count == 0 and panel._result.has_retryable
    assert "Too little memory" in log_text(panel) and "Retry Failed" in log_text(panel)
    assert not destination.exists()
    before = len(service.requests)

    machine_state["free"] = 16 * GB
    retry = run_attempt(panel, panel.retry_failed)

    assert retry["items"][0]["destination"] == destination
    assert destination.is_file() and panel._result.has_retryable is False
    assert len(service.requests) > before


@needs_ffmpeg
def test_cancelling_a_real_concurrent_run_leaves_no_output(make_panel, output_base, tmp_path, monkeypatch):
    panel_holder: dict = {}
    asked = threading.Lock()

    def cancel_once():
        # Exactly what the Cancel button asks of the controller, once, while all four files are mid-synthesis.
        if asked.acquire(blocking=False):
            panel_holder["panel"]._controller.request_cancel()

    service = FakeService(barrier=threading.Barrier(4), after_barrier=cancel_once)
    service.install(monkeypatch)
    chosen = tuple(book(tmp_path / "Loose", f"{w}.txt", w) for w in ("One", "Two", "Three", "Four"))
    panel = real_panel(make_panel, direct=chosen)
    panel_holder["panel"] = panel
    panel.workers_var.set("4")

    params = run_attempt(panel)

    result = panel._result
    assert result is not None and result.cancelled
    assert result.succeeded_count == 0
    assert not any(item["destination"].exists() for item in params["items"])


# --------------------------------------------------------------------------- #
# v0.9.0 D-90-1: Cancel and Pause pressed on the run's own controls while the run works on a real thread (E2, E3)
# --------------------------------------------------------------------------- #

#: The journeys' own bounds: a Cancel settles within 5 s; afterwards nothing is asked of the service for 1.5 s.
CANCEL_BOUND_S = 5.0
QUIET_AFTER_CANCEL_S = 1.5
QUIET_WHILE_PAUSED_S = 1.0


def long_book(folder: Path, name: str, word: str, sentences: int) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_text(" ".join(f"{word} reads line {index}." for index in range(1, sentences + 1)) + "\n", encoding="utf-8")
    return path


def start_on_a_real_thread(panel) -> tuple[dict, threading.Thread]:
    """Start exactly as Start does (preparation adopted by the pump), then run the run's own body on a real thread, so the
    main thread is free to press the run's controls while it works."""
    captured = accept(panel)
    assert "target" in captured, "the panel declined to start the run"
    worker = threading.Thread(target=captured["target"], args=(captured["params"],), name="d901-tts-run", daemon=True)
    worker.start()
    return captured["params"], worker


def pump_until(panel, predicate, seconds: float, message: str) -> float:
    """Tick the panel's pump until *predicate* holds; returns the monotonic time it first held."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        panel._pump.tick()
        if predicate():
            return time.monotonic()
        time.sleep(0.01)
    panel._pump.tick()
    assert predicate(), message
    return time.monotonic()


def press(panel, action) -> None:
    """The run's own control, as a click invokes it: it must be enabled, and its command is the panel's."""
    from act.core.jobs import JobAction

    button = panel.jobs.controls.buttons[getattr(JobAction, action)]
    assert not button.instate(["disabled"]), f"{action} is not offered at this moment"
    button.invoke()


def settle_worker(panel, worker: threading.Thread) -> None:
    """Whatever an assertion did, the run's thread does not outlive the test."""
    if worker.is_alive():
        controller = panel._controller
        if controller is not None and not controller.is_terminal:
            controller.request_cancel()
        deadline = time.monotonic() + WAIT
        while worker.is_alive() and time.monotonic() < deadline:
            panel._pump.tick()
            worker.join(0.05)
    panel._pump.tick()
    assert not worker.is_alive(), "the run's thread did not end"


def mp3_facts(path: Path) -> tuple[str, float]:
    from act.media.ffmpeg import utils as ffmpeg_utils

    done = subprocess.run([ffmpeg_utils.ffprobe_cmd(), "-v", "error", "-select_streams", "a:0", "-show_entries",
                           "stream=codec_name:format=duration", "-of", "default=noprint_wrappers=1", str(path)],
                          capture_output=True, text=True, timeout=60)
    facts = dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)
    return facts.get("codec_name", ""), float(facts.get("duration") or 0.0)


class HeldClient:
    """The Edge client itself, ``edge_tts.Communicate``: the journey's own seam (v0.9.0 D-90-1-R1). Production's
    ``run_edgespeak`` stays real, with its Cancel check before every attempt and its abandoning of a request in flight.

    A request *starts* when production creates the client for it. Each start is recorded with its monotonic time.
    Once :attr:`hold` is set, every request stays in flight instead of answering, so that Cancel can be pressed at a moment
    when every file's thread is inside a request: no thread is then between its Cancel check and its next request, and a
    request that starts after the press is new, not one that was already on its way. The first request held answers
    successfully once :attr:`answer` is set (so its thread goes on to look for its next request); the other is never
    answered and ends only when production abandons it.
    """

    def __init__(self, delay: float) -> None:
        self.delay = delay
        self.lock = threading.Lock()
        self.hold, self.answer, self.give_up = threading.Event(), threading.Event(), threading.Event()
        self.starts: list[tuple[float, str]] = []
        self.held = self.in_flight = self.answered_late = self.abandoned = 0

    def install(self, monkeypatch):
        from act.features.tts.edge import epub2tts_edge as engine

        service = self

        class Communicate:
            def __init__(self, text=None, voice=None, rate=None, **_other) -> None:
                with service.lock:
                    service.starts.append((time.monotonic(), text))

            async def save(self, path, *_other) -> None:
                await service._serve(path)

        monkeypatch.setattr(engine.edge_tts, "Communicate", Communicate)
        monkeypatch.setattr(engine, "_SENTENCE_TOKENIZER", None, raising=False)
        return self

    async def _serve(self, path) -> None:
        with self.lock:
            self.in_flight += 1
        try:
            await asyncio.sleep(self.delay)
            if self.hold.is_set():
                with self.lock:
                    self.held += 1
                    first = self.held == 1
                if first:
                    # Blocks this request's own event loop: production's Cancel poll cannot interrupt it, so it answers.
                    assert self.answer.wait(WAIT), "the held request was never told to answer"
                    Path(path).write_bytes(_clip())
                    with self.lock:
                        self.answered_late += 1
                    return
                try:
                    while not self.give_up.is_set():  # the test's own cleanup: it then answers, so a deaf run can end
                        await asyncio.sleep(0.01)
                except asyncio.CancelledError:
                    with self.lock:
                        self.abandoned += 1
                    raise
            Path(path).write_bytes(_clip())
        finally:
            with self.lock:
                self.in_flight -= 1


def cancel_with_requests_in_flight(make_panel, output_base, tmp_path, monkeypatch) -> dict:
    """Two direct Edge files, two workers; Cancel pressed on the run's own control with both files inside a request. Returns
    what was seen; the assertions are the caller's."""
    from act.core.jobs import JobState

    machine(monkeypatch, cpus=8)
    service = HeldClient(delay=0.05).install(monkeypatch)
    chosen = tuple(long_book(tmp_path / "Loose", f"{word}.txt", word, 40) for word in ("Alpha", "Bravo"))
    panel = real_panel(make_panel, direct=chosen)
    panel.workers_var.set("2")
    params, worker = start_on_a_real_thread(panel)
    seen: dict = {}
    try:
        pump_until(panel, lambda: len(service.starts) >= 4, WAIT, "the two files never got going")
        service.hold.set()
        pump_until(panel, lambda: service.held == 2, WAIT, "both files were never held inside a request together")
        assert service.in_flight == 2 and panel.jobs.state is JobState.RUNNING
        seen["asked_at_press"] = len(service.starts)

        pressed = time.monotonic()
        press(panel, "CANCEL")
        service.answer.set()
        settled = pump_until(panel, lambda: panel.jobs.state is JobState.CANCELLED, CANCEL_BOUND_S + 5.0,
                             "the run never reached CANCELLED")
        seen["seconds_to_cancelled"] = settled - pressed
        seen["result"] = panel._result
        seen["asked_when_cancelled"] = len(service.starts)
        quiet_until = time.monotonic() + QUIET_AFTER_CANCEL_S
        while time.monotonic() < quiet_until:
            panel._pump.tick()
            time.sleep(0.02)
        seen["asked_after_quiet"] = len(service.starts)
        # The registered contract is "no further request after the click", so it is judged from the press, not from the
        # acknowledgement.
        seen["new_after_press"] = [text for at, text in service.starts if at >= pressed]
        seen["answered_late"], seen["abandoned"] = service.answered_late, service.abandoned
        seen["in_flight_at_end"] = service.in_flight
    finally:
        service.hold.clear()
        service.answer.set()
        service.give_up.set()
        settle_worker(panel, worker)
    seen["published"] = [str(item["destination"]) for item in params["items"] if item["destination"].exists()]
    seen["published"] += [str(path) for path in output_base.rglob("*.mp3") if ".work" not in path.parts]
    return seen


def assert_cancelled_in_time_and_quiet_afterwards(seen: dict) -> None:
    """What a Cancel must show whatever else happened: acknowledged within the bound, nothing more asked once it is, and
    nothing published."""
    assert seen["seconds_to_cancelled"] <= CANCEL_BOUND_S, f"CANCELLED {seen['seconds_to_cancelled']:.2f} s after the press"
    assert seen["result"] is not None and seen["result"].cancelled and seen["result"].succeeded_count == 0
    assert seen["asked_after_quiet"] == seen["asked_when_cancelled"], "a request was made after CANCELLED"
    assert seen["published"] == [], "nothing was published"


@needs_ffmpeg
def test_cancel_pressed_with_requests_in_flight_settles_in_time_asks_nothing_more_and_publishes_nothing(
        make_panel, output_base, tmp_path, monkeypatch):
    """ACT.TTS.CANCEL.NATIVE (v0.9.0 D-90-1 E2, closed in D-90-1-R1; the journey ``tts.cancel-during-narration``): two
    direct Edge files, two workers. Cancel is pressed on the run's own control while each file has a request in flight. No
    request starts after the press, including after one of the two in flight answers successfully; the run is acknowledged
    CANCELLED within 5 s of the press, stays silent for 1.5 s afterwards and publishes nothing. Only the network client is
    replaced; runner, engine, request loop, assembly and publication are real."""
    seen = cancel_with_requests_in_flight(make_panel, output_base, tmp_path, monkeypatch)
    assert_cancelled_in_time_and_quiet_afterwards(seen)
    assert seen["new_after_press"] == [], "a request started after Cancel was pressed"
    assert seen["asked_when_cancelled"] == seen["asked_at_press"] < 80, seen
    assert (seen["answered_late"], seen["abandoned"], seen["in_flight_at_end"]) == (1, 1, 0), \
        "one request in flight answered after the press and the other was abandoned by production"


@needs_ffmpeg
def test_a_request_opened_while_cancelling_is_seen_even_though_the_run_ends_cancelled(make_panel, output_base, tmp_path,
                                                                                     monkeypatch):
    """The control of E2 (D-90-1-R1): an application that opens one more request while it is cancelling still reaches
    CANCELLED in time, stays silent afterwards and publishes nothing, so only the judgement from the press can see it."""
    from act.core.cancellation import ConversionCancelled
    from act.features.tts.edge import epub2tts_edge as engine

    real = engine.run_edgespeak
    opened: list[int] = []

    def one_more_while_cancelling(sentence, speaker, filename, cancel_check=None):
        try:
            real(sentence, speaker, filename, cancel_check)
        except ConversionCancelled:
            if not opened:
                opened.append(1)
                engine.edge_tts.Communicate("one more while cancelling", speaker)
            raise

    monkeypatch.setattr(engine, "run_edgespeak", one_more_while_cancelling)
    seen = cancel_with_requests_in_flight(make_panel, output_base, tmp_path, monkeypatch)
    assert_cancelled_in_time_and_quiet_afterwards(seen)
    assert seen["new_after_press"] == ["one more while cancelling"]


@needs_ffmpeg
def test_pause_pressed_mid_file_stops_at_the_file_boundary_and_resume_publishes_both(make_panel, output_base, tmp_path,
                                                                                    monkeypatch):
    """ACT.TTS.PAUSE.NATIVE (v0.9.0 D-90-1 E3; the journey ``tts.pause-at-file-boundary``): one worker, two direct files.
    Pause is pressed on the run's own control while the first file is being narrated. That file finishes and is published,
    the run reaches PAUSED, and the queued file asks nothing of the service while paused. Resume completes the queue and both
    outputs are real MP3s."""
    from act.core.jobs import JobState

    service = FakeService(delay=0.05).install(monkeypatch)
    first = long_book(tmp_path / "Loose", "First.txt", "Alpha", 12)
    second = long_book(tmp_path / "Loose", "Second.txt", "Bravo", 6)
    panel = real_panel(make_panel, direct=(first, second))
    panel.workers_var.set("1")
    params, worker = start_on_a_real_thread(panel)
    try:
        pump_until(panel, lambda: len(service.requests) >= 1, WAIT, "the first file never started")
        assert all(text.startswith("Alpha") for _key, text in service.requests), "the queued file started first"
        press(panel, "PAUSE")
        pump_until(panel, lambda: panel.jobs.state is JobState.PAUSED, WAIT, "the run never reached PAUSED")

        by_source = {item["source"].name: item["destination"] for item in params["items"]}
        assert by_source["First.txt"].is_file(), "the active file finished and was published"
        assert not by_source["Second.txt"].exists(), "the queued file was not started"
        texts = [text for _key, text in service.requests]
        assert len([text for text in texts if text.startswith("Alpha")]) == 12, "the active file was narrated whole"
        assert not [text for text in texts if text.startswith("Bravo")], "the queued file asked nothing"
        asked = len(service.requests)
        quiet_until = time.monotonic() + QUIET_WHILE_PAUSED_S
        while time.monotonic() < quiet_until:
            panel._pump.tick()
            time.sleep(0.02)
        assert len(service.requests) == asked and panel.jobs.state is JobState.PAUSED, "nothing was asked while paused"

        press(panel, "RESUME")
        pump_until(panel, lambda: panel.jobs.state is JobState.SUCCEEDED, WAIT, "the resumed run never succeeded")
    finally:
        settle_worker(panel, worker)
    assert panel._result is not None and panel._result.succeeded_count == 2 and not panel._result.cancelled
    bravo = [text for _key, text in service.requests if text.startswith("Bravo")]
    assert len(bravo) == 6 and len(set(bravo)) == 6, bravo  # each sentence once (speech preparation spells the numbers)
    for destination in by_source.values():
        codec, seconds = mp3_facts(destination)
        assert codec == "mp3" and seconds > 0.5, (destination.name, codec, seconds)


@needs_ffmpeg
def test_same_named_direct_files_from_two_folders_get_their_own_outputs(make_panel, output_base, tmp_path,
                                                                        monkeypatch):
    service = FakeService(barrier=threading.Barrier(2)).install(monkeypatch)
    first = book(tmp_path / "Book A", "chapter.txt", "Ashen")
    second = book(tmp_path / "Book B", "chapter.txt", "Birch")
    panel = real_panel(make_panel, direct=(first, second))
    panel.workers_var.set("2")

    params = run_attempt(panel)

    destinations = [item["destination"] for item in params["items"]]
    assert len(set(destinations)) == 2 and all(path.is_file() for path in destinations)
    assert sorted(service.texts_by_source()) == ["Ashen", "Birch"]


# --------------------------------------------------------------------------- #
# F. Engine text from several files never interleaves mid-line
# --------------------------------------------------------------------------- #


def drain(q: queue.Queue) -> str:
    out = []
    while True:
        try:
            out.append(q.get_nowait()[1])
        except queue.Empty:
            return "".join(out)


def test_each_file_writes_whole_prefixed_lines(tmp_path):
    q: queue.Queue = queue.Queue()
    writer = tts_worker.QueueWriter(q)
    a_started, b_wrote = threading.Event(), threading.Event()

    def file_a():
        with writer.file_scope("a.txt"):
            writer.write("Chapter name: ")
            a_started.set()
            assert b_wrote.wait(WAIT)
            writer.write("Alpha\n")

    def file_b():
        assert a_started.wait(WAIT)
        with writer.file_scope("b.txt"):
            writer.write("Chapter name: Beta\n")
        b_wrote.set()

    threads = [threading.Thread(target=file_a), threading.Thread(target=file_b)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(WAIT)
    assert drain(q).splitlines() == ["[b.txt] Chapter name: Beta", "[a.txt] Chapter name: Alpha"]


def test_a_partial_line_is_kept_until_its_file_ends():
    q: queue.Queue = queue.Queue()
    writer = tts_worker.QueueWriter(q)
    with writer.file_scope("x.txt"):
        writer.write("no newline yet")
        assert drain(q) == ""
    assert drain(q) == "[x.txt] no newline yet\n"


def test_text_outside_any_file_is_unprefixed_and_flushed_at_the_end():
    q: queue.Queue = queue.Queue()
    writer = tts_worker.QueueWriter(q)
    writer.write("Run line\n")
    writer.write("dangling")
    assert drain(q) == "Run line\n"
    writer.flush_all()
    assert drain(q) == "dangling\n"


def test_a_blank_line_stays_blank_rather_than_a_bare_file_label():
    q: queue.Queue = queue.Queue()
    writer = tts_worker.QueueWriter(q)
    with writer.file_scope("x.txt"):
        writer.write("\n\nChapter name: X\n")
    assert drain(q) == "\n\n[x.txt] Chapter name: X\n"


# --------------------------------------------------------------------------- #
# G. Every registered Edge voice has the same multi-file capability
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("voice", [v for v in __import__("act.features.tts.voices", fromlist=["VOICES"]).VOICES
                                   if v.backend == "edge"], ids=lambda v: v.voice_id)
def test_every_edge_voice_converts_eight_direct_files_at_once(make_panel, output_base, tmp_path, gated_stubs,
                                                              monkeypatch, voice):
    machine(monkeypatch, cpus=16)
    gated_stubs.gate_on = ""  # every file holds inside the engine until released: all eight must be in at once
    names = [f"{index}.txt" for index in range(8)]
    panel, _chosen = direct_panel(make_panel, tmp_path, *names)
    panel.selected_voice_label.set(voice.display_label)
    panel._on_voice_selected()
    panel.workers_var.set("8")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    try:
        wait_for(lambda: len(gated_stubs.order) == 8, f"{voice.voice_id}: eight files were not in flight together")
    finally:
        gated_stubs.release.set()
        worker.join(WAIT)
    wait_for(lambda: "Requested workers: 8 | Effective workers: 8" in log_text(panel), "no worker line", panel=panel)
    assert {job["speaker"] for job in gated_stubs.conversion_jobs} == {voice.voice_id}


@needs_ffmpeg
def test_a_cancelled_run_whose_ffmpeg_will_not_end_fails_and_is_never_reported_cancelled(make_panel, output_base, tmp_path,
                                                                                        monkeypatch):
    """v0.8.x P5-H-R1 (Codex re-review 2, HIGH): with the encoder's kill made ineffective, the folder route turned the
    unconfirmed stop into an ordinary Cancel at its retry back-off, and the run settled CANCELLED (one file stopped, no
    failure) while FFmpeg was still running; the worker also waited 30 s, past the 4 s FFmpeg stop budget. Now the file
    fails within ABANDON_WAIT_SECONDS of the kill and the run fails as a whole, not retryable, naming the process."""
    from act.core.jobs import JobAction, JobState, is_available
    from act.features.tts.audio import disk_assembly, ffmpeg_watch

    monkeypatch.setattr(worker_limits, "IN_MEMORY_ASSEMBLY", False)
    monkeypatch.setattr(worker_limits, "ASSEMBLY_GATE_MIN_PCM_BYTES", 0)
    FakeService().install(monkeypatch)
    root = tmp_path / "Library"
    book(root, "b.txt", "FolderB")
    panel = real_panel(make_panel, folders=(root,))
    panel.workers_var.set("1")
    stuck = {}
    real_communicate = ffmpeg_watch.Supervised.communicate

    def communicate(self, *args, **kwargs):
        if str(self.args[-1]).endswith(".part") and "process" not in stuck:
            stuck["process"], stuck["kill"] = self.process, self.process.kill
            self.process.kill = lambda: None  # as if the kill had not taken
            # The encoder is long-lived for this test: it reads a WAV that never ends (stdin), so it is still at work.
            stuck["controller"].request_cancel()
            ffmpeg_watch.wake()
            stuck["cancelled_at"] = time.monotonic()
        return real_communicate(self, *args, **kwargs)

    real_export = disk_assembly.WavSpool.export

    def export(self, output, **kwargs):
        # A real encoder that keeps running: real-time input that never ends.
        # (POSIX reads /dev/zero; Windows has no such device, so its endless real-time input is a generated silence.)
        source = (["-f", "s16le", "-ar", "24000", "-ac", "1", "-re", "-i", "/dev/zero"] if os.name == "posix"
                  else ["-re", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono"])
        command = [disk_assembly.AudioSegment.converter, "-y", *source, "-f", "mp3", str(output)]
        done = ffmpeg_watch.run(command)
        raise AssertionError(f"the encoder was meant to be cancelled, not to finish ({done.returncode})")

    monkeypatch.setattr(ffmpeg_watch.Supervised, "communicate", communicate)
    monkeypatch.setattr(disk_assembly.WavSpool, "export", export)

    def remember_controller(captured):
        stuck["controller"] = captured["params"]["controller"]

    try:
        run_attempt(panel, before_worker=remember_controller)
        settled_at = time.monotonic()
        result = panel._result
        assert "process" in stuck, "the encoder was reached"
        assert result.state is JobState.FAILED and not result.cancelled, result.state
        assert not is_available(JobAction.RETRY_FAILED, result.state, has_retryable=result.has_retryable), (
            "a run that may still have FFmpeg at work offers no Retry Failed")
        if os.name == "posix":
            # The stop budget is the Mac's: Windows reads its pipes as before (see the "read" stage of the abandon test in
            # test_macos_p5h_r1_assembly), so a Windows run settles later (about 6 s measured on HOME-PC, Checkpoint F1).
            # What is pinned on every platform is the verdict above and below, never a Cancel and never a Retry.
            assert settled_at - stuck["cancelled_at"] < ffmpeg_watch.ABANDON_WAIT_SECONDS + 1.0
            assert ffmpeg_watch.ABANDON_WAIT_SECONDS + ffmpeg_watch.WATCH_SECONDS <= 4.0, "inside the 4 s FFmpeg stop budget"
        assert stuck["process"].poll() is None, "it really was still running when the run settled"
        assert "still running" in log_text(panel)
    finally:
        if "process" in stuck:
            stuck["kill"]()
            stuck["process"].wait(10)
    deadline = time.monotonic() + 10
    while ffmpeg_watch._watched and time.monotonic() < deadline:
        ffmpeg_watch.wake()
        time.sleep(0.05)
    assert not ffmpeg_watch._watched, "reaped and forgotten once it ended"


def test_an_item_that_ignores_cancel_fails_the_run_inside_the_bound_and_is_never_cancelled(make_panel, output_base,
                                                                                         tmp_path, gated_stubs,
                                                                                         monkeypatch):
    """v0.8.x P5-I-R3: the run used to wait in ``as_completed`` for ever on an engine that did not stop. Past
    ``ITEM_STOP_S`` from the Cancel click it now stops waiting: the run FAILS naming the file (never CANCELLED, never a
    success), and the pool is not joined."""
    from act.core.jobs import JobState

    monkeypatch.setattr(tts_worker, "ITEM_STOP_S", 0.5)
    # The bound is the Mac's (the next test pins that Windows keeps waiting); this one pins the bound itself, so it
    # states the platform it is about instead of inheriting the host's.
    monkeypatch.setattr(tts_worker, "_items_wait_bounded", lambda: True)
    gated_stubs.gate_on = ".txt"  # the file holds inside its conversion, Cancel or not, until released
    panel, _chosen = direct_panel(make_panel, tmp_path, "stubborn.txt")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    controller = panel._controller
    try:
        assert gated_stubs.entered.wait(WAIT)
        clicked = time.monotonic()
        panel.cancel_job()
        wait_for(lambda: controller.is_terminal, "the run never settled", panel=panel)
        settled_in = time.monotonic() - clicked
    finally:
        gated_stubs.release.set()
        worker.join(WAIT)
    assert controller.state is JobState.FAILED, controller.state
    assert "stubborn.txt" in controller.snapshot().failure_detail
    assert settled_in < 0.5 + 0.6, f"settled {settled_in:.2f} s after the click"


def test_on_windows_a_cancelled_run_still_waits_for_every_item_as_released(make_panel, output_base, tmp_path,
                                                                           gated_stubs, monkeypatch):
    """v0.8.x P5-I-R3 remediation 10: the item-stop bound is the Mac's. With the Windows branch the run waits for the
    file that has not stopped yet, however long, and then ends CANCELLED exactly as before."""
    from act.core.jobs import JobState

    monkeypatch.setattr(tts_worker, "ITEM_STOP_S", 0.2)
    monkeypatch.setattr(tts_worker, "_items_wait_bounded", lambda: False)
    gated_stubs.gate_on = ".txt"
    panel, _chosen = direct_panel(make_panel, tmp_path, "slow.txt")
    panel.run_job()
    adopt_preparation(panel)  # v0.8.2 CP4: the pump adopts the prepared plan
    worker = panel._worker
    controller = panel._controller
    try:
        assert gated_stubs.entered.wait(WAIT)
        panel.cancel_job()
        time.sleep(0.8)  # four times the bound: the Mac would have failed the run by now
        assert not controller.is_terminal, "Windows never gives up on an item"
        gated_stubs.release.set()
        wait_for(lambda: controller.is_terminal, "the run never settled", panel=panel)
    finally:
        gated_stubs.release.set()
        worker.join(WAIT)
    assert controller.state is JobState.CANCELLED, controller.state
