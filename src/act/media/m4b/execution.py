"""Running one ffmpeg child whose diagnostics never block it, and being able to stop it.

What the child writes, where it goes and what becomes of it are the caller's (the M4B Converter's segments are
:mod:`act.features.m4b_converter.processing`; they were one module until v0.9.0 P05-E). This module is handed a finished
command line and reports what happened to the process.

**Why the child process is not simply ``run``.** ``act.runtime.process.subprocess_utils.popen``
is a thin pass-through, so polling a process whose ``stdout=PIPE`` is never
drained blocks the moment ffmpeg fills the OS pipe buffer — and ffmpeg is
talkative. Draining it from this thread would mean not polling for cancellation;
draining it from another thread would mean a second thread per segment. So the
child writes its diagnostics to a temporary file instead: there is no buffer to
fill, no reader to schedule, and cancellation is checked on a short interval
between polls. Only a bounded tail of that file is ever read into memory, and
the file is removed as soon as the tail is taken.

**Why the cancellation ladder is a ladder.** ``terminate()`` asks; a process
mid-encode usually goes. If it has not gone within the grace period it is
killed. Either way it is **always** waited on, because an unreaped child is a
zombie on POSIX and a live handle on Windows, and "the user cancelled" is not a
reason to leave one behind. Cancellation is not settled until the child is gone
*and* the partial file is gone — which is what makes ``CANCELLED`` mean "it
stopped" rather than "someone clicked Cancel".

Tk-free, widget-free and queue-free. It owns one process and one diagnostics file at a time.
"""

from __future__ import annotations

import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from act.core import output_paths
from act.core.cancellation import ConversionCancelled
from act.runtime.process import subprocess_utils as sp

#: How often the poll loop looks at the child and at the cancellation latch.
#: Short enough that Cancel feels immediate, long enough not to spin a core.
DEFAULT_POLL_SECONDS = 0.05

#: How long a terminated child is given to exit before it is killed, and how
#: long a killed child is given before its refusal to die is reported rather
#: than waited on forever.
DEFAULT_GRACE_SECONDS = 5.0

#: The bounded diagnostic tail kept for a failure's Details pane (§18.2). An
#: ffmpeg log can run to megabytes; a summary never sees this at all, and even
#: Details does not need the whole thing.
DETAIL_TAIL = 2000


class ProcessLaunchError(RuntimeError):
    """The child could not be started at all — ffmpeg missing, or not executable."""


@dataclass(frozen=True, slots=True)
class ProcessResult:
    """What became of one child process."""

    returncode: int | None
    cancelled: bool = False
    detail: str = ""
    #: True when the process had to be killed after refusing to terminate.
    killed: bool = False
    #: True when even ``wait()`` did not return in time. Always reported, never
    #: swallowed: it is the one outcome that could leave something behind.
    unreaped: bool = False
    #: True when the thing feeding stdin raised. Separate from ``returncode``
    #: because ffmpeg can exit 0 on the audio it *did* receive: a decoder that
    #: stopped early would otherwise look like success, which is precisely the
    #: failure mode v0.6.2 Plan 5 Phase 15 exists to remove.
    producer_failed: bool = False

    @property
    def ok(self) -> bool:
        return (self.returncode == 0 and not self.cancelled
                and not self.producer_failed)


def tail_of(path: Path, *, limit: int = DETAIL_TAIL) -> str:
    """The last *limit* characters of a diagnostic file. Never the whole file.

    Reads at most ``limit`` bytes from the end by seeking, so a multi-megabyte
    ffmpeg log costs one small read rather than a large allocation.
    """
    try:
        size = path.stat().st_size
    except OSError:
        return ""
    try:
        with open(path, "rb") as handle:
            if size > limit:
                handle.seek(size - limit)
            raw = handle.read(limit)
    except OSError:
        return ""
    return raw.decode("utf-8", "replace").strip()


#: v0.8.x P5-I-R3 (macOS, contained children): one FFmpeg step's stop (plan section 11.2.1, C2: terminate -> 2 s ->
#: kill -> 2 s, at most 4 s from the Cancel): the SIGTERM grace, and after the stop the wait to collect it.
CONTAINED_TERM_GRACE_S = 2.0
CONTAINED_COLLECT_S = 1.0
#: C2 (plan 11.2.1): one FFmpeg step is stopped within 4 s of the Cancel click. A contained step's waits after its stop
#: -- the decoder's stop, the reap, the feed -- share this one deadline (v0.8.x P5-I-R3 remediation 6), less a margin.
C2_STEP_S = 4.0
C2_MARGIN_S = 0.3


def _contained(proc) -> bool:
    owner = sp.containment_owner()
    return owner is not None and owner.child(proc) is not None


def _collect_bound(proc, grace_seconds: float) -> float:
    """How long the run waits to collect *proc* (or its feed) after it ended or was stopped: the released grace, or for
    a contained child the C2 schedule's remainder (remediation 2, finding 7)."""
    return min(grace_seconds, CONTAINED_COLLECT_S) if _contained(proc) else grace_seconds


def _stop(proc, *, grace_seconds: float, poll_seconds: float, monotonic, wait) -> bool:
    """Terminate, then kill if it will not go. Returns whether it had to be killed."""
    if _contained(proc):
        # v0.8.x P5-I-R3 (macOS): a contained child is stopped by its owner -- identity-checked, its end confirmed by
        # the owner's deadline and kept being ended if not -- never by a bare handle signal; on the C2 schedule, not
        # the released 5 s grace (remediation 2, finding 7).
        sp.stop_child(proc, min(grace_seconds, CONTAINED_TERM_GRACE_S))
        return proc.returncode == -9 or proc.returncode is None
    try:
        proc.terminate()
    except OSError:  # pragma: no cover - already gone
        return False
    deadline = monotonic() + grace_seconds
    while monotonic() < deadline:
        if proc.poll() is not None:
            return False
        wait(poll_seconds)
    try:
        proc.kill()
    except OSError:  # pragma: no cover - it went during the last poll
        return False
    return True


def _concurrently(fn):
    """Start *fn* on its own thread; return ``finish(timeout) -> bool`` that waits for it at most *timeout*, re-raises
    what it raised, and says whether it finished (v0.8.x P5-I-R3 remediation 3)."""
    import threading

    box: list = []

    def run() -> None:
        try:
            fn()
        except BaseException as exc:  # noqa: BLE001 - handed back to the caller
            box.append(exc)

    thread = threading.Thread(target=run, name="act-decoder-stop", daemon=True)
    thread.start()

    def finish(timeout: float) -> bool:
        thread.join(timeout)
        if box:
            raise box[0]
        return not thread.is_alive()

    return finish


def _reap(proc, *, timeout: float) -> bool:
    """Always wait. Returns whether the child was actually collected."""
    try:
        proc.wait(timeout=timeout)
        return True
    except subprocess.TimeoutExpired:  # pragma: no cover - a child that will not die
        return False
    except Exception:  # pragma: no cover - already reaped
        return True


def run_argv(
    argv: Sequence[str],
    *,
    cancelled: Callable[[], bool],
    workspace: Path,
    poll_seconds: float = DEFAULT_POLL_SECONDS,
    grace_seconds: float = DEFAULT_GRACE_SECONDS,
    popen=None,
    monotonic=time.monotonic,
    wait=time.sleep,
) -> ProcessResult:
    """Run one child to completion, or stop it, and always reap it.

    *cancelled* is polled between process polls; it is the low-level latch, not
    the job state. *workspace* is the directory the diagnostic file is created
    in — the destination's own folder, so nothing is written outside the
    reserved run.

    Diagnostics go to a file rather than a pipe. That is the whole of §18.2: an
    undrained ``PIPE`` deadlocks a polling loop the moment ffmpeg outruns the OS
    buffer, and this tool's ffmpeg output is not small.
    """
    spawn = sp.popen if popen is None else popen
    diagnostics = output_paths.temporary_sibling(
        Path(workspace) / "ffmpeg", suffix=".log")
    try:
        try:
            with open(diagnostics, "wb") as sink:
                proc = spawn(argv, stdout=sink, stderr=subprocess.STDOUT)
        except OSError as exc:
            raise ProcessLaunchError(f"{type(exc).__name__}: {exc}") from exc
        except ConversionCancelled:  # v0.8.x P5-I-R3: the run's Cancel revoked the start; nothing ran
            return ProcessResult(returncode=None, cancelled=True, detail="", killed=False, unreaped=False)

        killed = False
        stopped = False
        stop_by = None  # contained and cancelled: the reap shares C2's deadline (P5-I-R3 remediation 7)
        try:
            while True:
                code = proc.poll()
                if code is not None:
                    break
                if cancelled():
                    if _contained(proc):
                        stop_by = time.monotonic() + max(0.0, sp.settle_bound(cancelled, C2_STEP_S) - C2_MARGIN_S)
                    killed = _stop(proc, grace_seconds=grace_seconds,
                                   poll_seconds=poll_seconds,
                                   monotonic=monotonic, wait=wait)
                    stopped = True
                    break
                wait(poll_seconds)
        finally:
            # Unconditional, on every route out of the loop including an
            # exception: a child this function started is a child it collects.
            collect = _collect_bound(proc, grace_seconds)
            if stop_by is not None:
                collect = max(0.0, min(collect, stop_by - time.monotonic()))
            reaped = _reap(proc, timeout=collect)

        return ProcessResult(
            returncode=proc.returncode,
            cancelled=stopped,
            detail=tail_of(diagnostics),
            killed=killed,
            unreaped=not reaped,
        )
    finally:
        output_paths.discard_temporary(diagnostics)


def run_argv_streaming(
    argv: Sequence[str],
    *,
    feed: Callable[[Callable[[bytes], None]], None],
    cancelled: Callable[[], bool],
    workspace: Path,
    poll_seconds: float = DEFAULT_POLL_SECONDS,
    grace_seconds: float = DEFAULT_GRACE_SECONDS,
    popen=None,
    monotonic=time.monotonic,
    wait=time.sleep,
    spawn_thread=None,
    on_stop: Callable[[], None] | None = None,
) -> ProcessResult:
    """Run one child that is *fed* on stdin, and always reap it.

    The same contract as :func:`run_argv` -- diagnostics to a file rather than a
    pipe, cancellation polled between polls, the child collected on every route
    out -- with one addition: a producer thread pushes bytes into stdin while
    the main thread watches the process.

    *on_stop* is called once when Cancel stops the child, before the producer
    is joined (v0.7.2 Phase 7B). A producer that is itself fed by a process --
    the continuous decoder -- can be blocked reading *that* process rather than
    writing this one, and stopping this child alone would not unblock it; the
    hook stops the feeding process too, so Cancel settles within its bound.

    A producer still running after its join is a failure of the feed, never a
    success: a write cannot have finished, so the encoded file cannot be whole.

    **Backpressure is the pipe itself.** *feed* is handed a ``write`` callable
    and blocks inside it whenever the encoder is behind, so a ten-hour decode
    never runs ahead of the encoder and nothing accumulates in memory. That is
    the whole reason this streams rather than staging PCM: the one real source
    this was built for is 6.2 GB decoded.

    **Cancellation unblocks a blocked producer.** Stopping the child closes the
    read end, so a ``write`` waiting on a full pipe raises and the producer
    unwinds instead of hanging. Both are joined before this returns; a producer
    that outlives its child would be exactly the leak §18.2 exists to prevent.
    """
    launch = sp.popen if popen is None else popen
    start_thread = spawn_thread
    if start_thread is None:  # imported lazily: the module stays Tk- and thread-free
        import threading      # noqa: PLC0415 - see docstring

        def start_thread(target):  # type: ignore[misc]
            thread = threading.Thread(target=target, name="m4b-pcm-producer",
                                      daemon=True)
            thread.start()
            return thread

    diagnostics = output_paths.temporary_sibling(
        Path(workspace) / "ffmpeg", suffix=".log")
    failure: list[str] = []
    try:
        try:
            with open(diagnostics, "wb") as sink:
                proc = launch(argv, stdin=subprocess.PIPE, stdout=sink,
                              stderr=subprocess.STDOUT)
        except OSError as exc:
            raise ProcessLaunchError(f"{type(exc).__name__}: {exc}") from exc
        except ConversionCancelled:  # v0.8.x P5-I-R3: the run's Cancel revoked the start; nothing ran
            if on_stop is not None:
                on_stop()
            return ProcessResult(returncode=None, cancelled=True, detail="", killed=False, unreaped=False,
                                 producer_failed=False)

        def pump() -> None:
            try:
                feed(proc.stdin.write)
            except (BrokenPipeError, OSError, ValueError):
                # The consumer went away -- its returncode is the real story.
                pass
            except Exception as exc:  # noqa: BLE001 - reported, never swallowed
                failure.append(f"{type(exc).__name__}: {exc}")
            finally:
                try:
                    proc.stdin.close()
                except (OSError, ValueError):
                    pass

        producer = start_thread(pump)

        killed = False
        stopped = False
        stop_by = None  # contained and cancelled: the one deadline every later wait shares

        def left(bound: float) -> float:
            return bound if stop_by is None else max(0.0, min(bound, stop_by - time.monotonic()))

        try:
            while True:
                code = proc.poll()
                if code is not None:
                    break
                if cancelled():
                    if _contained(proc):
                        stop_by = time.monotonic() + max(0.0, sp.settle_bound(cancelled, C2_STEP_S) - C2_MARGIN_S)
                    stopping = None
                    if on_stop is not None and _contained(proc):
                        # v0.8.x P5-I-R3 remediation 3 (finding 11): a contained encoder and its decoder are stopped
                        # together, so one stop window covers both; uncontained (Windows) keeps the released order.
                        stopping = _concurrently(on_stop)
                    killed = _stop(proc, grace_seconds=grace_seconds,
                                   poll_seconds=poll_seconds,
                                   monotonic=monotonic, wait=wait)
                    stopped = True
                    if stopping is not None:
                        if not stopping(left(CONTAINED_TERM_GRACE_S + CONTAINED_COLLECT_S)):
                            failure.append("the audio decoder did not stop in time after Cancel")
                    elif on_stop is not None:
                        on_stop()
                    break
                wait(poll_seconds)
        finally:
            collect = _collect_bound(proc, grace_seconds)
            reaped = _reap(proc, timeout=left(collect))
            if producer is not None and hasattr(producer, "join"):
                producer.join(timeout=left(collect))
                if getattr(producer, "is_alive", lambda: False)():
                    failure.append("the audio feed did not finish after the encoder ended")

        detail = tail_of(diagnostics)
        if failure:
            detail = (detail + "\n" if detail else "") + failure[0]
        return ProcessResult(
            returncode=proc.returncode,
            cancelled=stopped,
            detail=detail,
            killed=killed,
            unreaped=not reaped,
            producer_failed=bool(failure),
        )
    finally:
        output_paths.discard_temporary(diagnostics)
