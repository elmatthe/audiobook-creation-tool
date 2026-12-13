"""v0.8.x P1B -- the app window as a containment owner (plan section 11.2.2): FFmpeg and ffprobe as class B, the
optional-setup worker as class A, the POSIX ``stop_media_children``, and the closing latch.

Unit level, in this process, with a real :class:`act.runtime.process.ownership.Owner` and real child processes. The programs
are stand-ins named ``ffmpeg`` and ``ffprobe`` (only the name decides how a child is *started*; nothing is ever found
or ended by name). The process-level tests -- the real launcher killed, crashed, quit and force-closed -- are
``test_macos_p1b_gui_containment.py`` (KX-1, KX-2, KX-3, KX-6, KX-7).

KX-8 here: a registry entry whose pid is still running but whose recorded start time is not that process's (a reused
pid) is never signalled by the orderly stop. Windows controls: with ``sys.platform`` reported as win32 nothing is
contained and every spawn is the plain ``subprocess`` call it always was.
"""

from __future__ import annotations

import ast
import os
import signal
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

from act.runtime.process import ownership as child_ownership, subprocess_utils as sp

NATIVE_P1B = "native macOS only (P1B): Aqua Tk 9 shell, POSIX containment and macOS filesystem checks"
native = pytest.mark.skipif(sys.platform != "darwin", reason=NATIVE_P1B)


def _program(folder: Path, name: str, body: str) -> Path:
    """A shell script called *name*: a stand-in for a third-party executable."""
    path = folder / name
    path.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return path


def _alive(pid: int, start) -> bool:
    return start is not None and child_ownership.process_start_time(pid) == start


@pytest.fixture
def owner(monkeypatch):
    """A real owner installed as this module's, as the app window installs it; shut down afterwards."""
    instance = child_ownership.Owner()
    monkeypatch.setattr(sp, "_owner", instance)
    yield instance
    instance.shutdown()


@pytest.fixture
def bin_dir(tmp_path):
    folder = tmp_path / "bin"
    folder.mkdir()
    return folder


# --------------------------------------------------------------------------- #
#  Every platform: the opt-in, and Windows unchanged
# --------------------------------------------------------------------------- #
def test_without_an_owner_nothing_is_routed(monkeypatch):
    monkeypatch.setattr(sp, "_owner", None)
    assert sp._media_owner(["/x/ffmpeg", "-version"], {}) is None


def test_windows_never_enables_and_never_routes(monkeypatch):
    monkeypatch.setattr(sp.sys, "platform", "win32")
    assert sp.enable_containment() is None
    monkeypatch.setattr(sp, "_owner", object())
    assert sp._media_owner(["C:/ffmpeg/bin/ffmpeg.exe"], {}) is None
    assert sp._media_owner(["/x/ffmpeg"], {}) is None


def test_only_the_media_programs_started_as_lists_without_a_session_are_routed(monkeypatch):
    marker = object()
    monkeypatch.setattr(sp, "_owner", marker)
    monkeypatch.setattr(sp.sys, "platform", "darwin")
    assert sp._media_owner(["/app/files/bin/ffmpeg/9.0.1/bin/ffmpeg", "-i", "x"], {}) is marker
    assert sp._media_owner([Path("/app/bin/ffprobe")], {}) is marker
    assert sp._media_owner(["/usr/bin/open", "/tmp"], {}) is None, "the Finder opener is class D"
    assert sp._media_owner("ffmpeg -version", {}) is None, "a shell string is never routed"
    assert sp._media_owner(["/x/ffmpeg"], {"start_new_session": True}) is None
    assert sp._media_owner(["/x/ffmpeg"], {"process_group": 0}) is None
    assert sp.MEDIA_PROGRAMS == frozenset({"ffmpeg", "ffprobe"})


def test_the_windows_stop_is_still_the_toolhelp_walk():
    source = (Path(sp.__file__)).read_text(encoding="utf-8")
    tree = ast.parse(source)
    stop = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "stop_media_children")
    text = ast.unparse(stop)
    assert "CreateToolhelp32Snapshot" in text and "TerminateProcess" in text
    assert "_MEDIA_CHILDREN" in text and sp._MEDIA_CHILDREN == frozenset({"ffmpeg.exe", "ffprobe.exe"})


# --------------------------------------------------------------------------- #
#  macOS: class B for the media programs
# --------------------------------------------------------------------------- #
@native
def test_ffmpeg_joins_the_guardians_group_and_other_programs_do_not(owner, bin_dir):
    ffmpeg = _program(bin_dir, "ffmpeg", "sleep 30")
    child = sp.popen([str(ffmpeg)], stdin=subprocess.DEVNULL)
    plain = sp.popen(["/bin/sleep", "30"])
    try:
        guardian = owner.guardian_pid()
        assert guardian is not None and os.getpgid(guardian) == guardian
        assert os.getpgid(child.pid) == guardian, "ffmpeg is in the guardian's group"
        assert owner.child(child).kind == child_ownership.CLASS_B and owner.child(child).label == "ffmpeg"
        assert os.getpgid(plain.pid) == os.getpgrp(), "a program that is not a media tool starts as before"
        assert owner.child(plain) is None
    finally:
        for proc in (child, plain):
            proc.kill()
            proc.wait()


@native
def test_run_and_check_output_keep_subprocess_semantics_when_contained(owner, bin_dir):
    ffprobe = _program(bin_dir, "ffprobe", 'echo "duration=4.5"; echo "warn" >&2; exit 0')
    failing = _program(bin_dir, "ffmpeg", 'echo "bad input" >&2; exit 3')
    done = sp.run([str(ffprobe)], capture_output=True, text=True)
    assert (done.returncode, done.stdout, done.stderr) == (0, "duration=4.5\n", "warn\n")
    assert sp.check_output([str(ffprobe)], text=True) == "duration=4.5\n"
    with pytest.raises(subprocess.CalledProcessError) as caught:
        sp.check_output([str(failing)], stderr=subprocess.PIPE)
    assert caught.value.returncode == 3 and b"bad input" in caught.value.stderr
    assert sp.run([str(failing)]).returncode == 3
    assert owner.children() == [], "every contained run is forgotten once reaped"


@native
def test_a_contained_run_that_times_out_is_killed_by_identity(owner, bin_dir):
    slow = _program(bin_dir, "ffmpeg", "echo started; exec sleep 30")
    began = time.monotonic()
    with pytest.raises(subprocess.TimeoutExpired):
        sp.run([str(slow)], capture_output=True, timeout=0.5)
    assert time.monotonic() - began < 5
    assert owner.children() == []


@native
def test_a_supervised_step_cancelled_is_stopped_reaped_and_forgotten(owner, bin_dir):
    """Cancel pressed while the step's program runs. v0.9.0 P04-B/C-R5-A (D-R4-3): Cancel is latched on the owner's own
    acknowledgement that the program is running (``LIVE``: registered only once the kernel reported its execution).
    Latched at the first sight of the step in the ledger, it landed inside the launch gate's counted start instead, and
    whether the program ran before the caller left was a race (``test_..._cancelled_during_its_start_...`` covers it)."""
    from act.core.cancellation import ConversionCancelled

    slow = _program(bin_dir, "ffmpeg", "exec sleep 30")
    asked = {"cancel": False}
    started = []

    def cancel_check():
        children = owner.children()
        if children and not started and children[0].state == child_ownership.LIVE:
            started.append((children[0].pid, children[0].start_time))
            asked["cancel"] = True
        return asked["cancel"]

    began = time.monotonic()
    with sp.cancellable(cancel_check), pytest.raises(ConversionCancelled):
        sp.run_supervised([str(slow)])
    assert time.monotonic() - began < 4, "CX-5's bound for one FFmpeg step"
    pid, start = started[0]
    assert not _alive(pid, start)
    assert owner.children() == []


def _eventually(predicate, within: float) -> bool:
    """Whether *predicate* holds within *within* seconds, looked at as often as the owner looks at a retirement."""
    until = time.monotonic() + within
    while True:
        if predicate():
            return True
        if time.monotonic() >= until:
            return False
        time.sleep(child_ownership.RETIRE_POLL_S)


@native
def test_a_supervised_step_cancelled_during_its_start_is_retired_and_forgotten(owner, bin_dir):
    """Cancel pressed at the first sight of the step in the ledger: inside its launch gate's counted start, before the
    program is known to run. Either the program executed first (then the step stops, reaps and forgets it, as above) or
    the caller leaves at once and the owner keeps the start until its end is confirmed (``popen_external``): SIGKILL
    now, reaped by its reaper within :data:`KILL_CONFIRM_S`. Both answer the Cancel once, within CX-5's bound; the
    start then leaves the ledger without becoming unconfirmed, and an unrelated contained child is left running."""
    from act.core.cancellation import ConversionCancelled

    unrelated = sp.popen([str(_program(bin_dir, "ffprobe", "exec sleep 30"))], stdin=subprocess.DEVNULL)
    try:
        unrelated_identity = (unrelated.pid, child_ownership.process_start_time(unrelated.pid))
        slow = _program(bin_dir, "ffmpeg", "exec sleep 30")
        asked = {"cancel": False}
        seen = []
        acknowledged = []

        def cancel_check():
            step = [c for c in owner.children() if c.pid != unrelated.pid]
            if step and not seen:
                seen.append((step[0].pid, step[0].start_time, step[0].state))
                asked["cancel"] = True
            return asked["cancel"]

        began = time.monotonic()
        with sp.cancellable(cancel_check, lambda: acknowledged.append(True)), pytest.raises(ConversionCancelled):
            sp.run_supervised([str(slow)])
        assert time.monotonic() - began < 4, "CX-5's bound for one FFmpeg step"
        assert acknowledged == [True], "the Cancel was acknowledged once"
        pid, start, state = seen[0]
        assert state != child_ownership.LIVE, f"Cancel latched before the program was known to run ({state})"
        bound = child_ownership.KILL_CONFIRM_S + 1.0

        def retired():
            return [c.pid for c in owner.children()] == [unrelated.pid] and not _alive(pid, start)

        assert _eventually(retired, bound), (
            f"within {bound:g} s the start was not retired and forgotten: {owner.children()!r}")
        assert owner.unconfirmed() == [], "its end was confirmed within the retirement's own deadline"
        assert _alive(*unrelated_identity), "the unrelated contained child is still running"
        assert owner.child(unrelated).state == child_ownership.LIVE
    finally:
        unrelated.kill()
        unrelated.wait()
        owner.forget(unrelated)


@native
def test_the_posix_stop_ends_the_media_children_together_by_identity(owner, bin_dir):
    stubborn = _program(bin_dir, "ffmpeg", "trap '' TERM; while :; do sleep 1; done")
    children = [sp.popen([str(stubborn)], stdin=subprocess.DEVNULL) for _ in range(3)]
    identities = [(c.pid, child_ownership.process_start_time(c.pid)) for c in children]
    time.sleep(0.2)
    began = time.monotonic()
    stopped = sp.stop_media_children()
    took = time.monotonic() - began
    assert sorted(stopped) == sorted(c.pid for c in children)
    assert all(not _alive(pid, start) for pid, start in identities)
    assert took < 3.5, f"three children that ignore SIGTERM, ended together in {took:.2f} s"


@native
def test_kx8_the_orderly_stop_never_signals_a_pid_whose_start_time_is_not_the_recorded_one(owner, bin_dir):
    ffmpeg = _program(bin_dir, "ffmpeg", "exec sleep 30")
    child = sp.popen([str(ffmpeg)], stdin=subprocess.DEVNULL)
    try:
        entry = owner.child(child)
        real = entry.start_time
        entry.start_time = (real[0] - 1000, real[1])  # as if the pid now belonged to another process
        sp.stop_media_children()
        time.sleep(0.2)
        assert child.poll() is None, "the process with that pid is untouched"
        assert child_ownership.process_start_time(child.pid) == real
    finally:
        child.kill()
        child.wait()


@native
def test_once_the_app_is_closing_no_media_program_starts(owner, bin_dir):
    ffmpeg = _program(bin_dir, "ffmpeg", "exit 0")
    sp.begin_closing()
    with pytest.raises(child_ownership.ContainmentUnavailable):
        sp.popen([str(ffmpeg)])
    with pytest.raises(child_ownership.ContainmentUnavailable):
        owner.popen_python([sys.executable, "-c", "pass"])
    assert owner.children() == []


@native
def test_the_registry_holds_what_is_running_not_every_step_ever_run(owner, bin_dir):
    quick = _program(bin_dir, "ffprobe", "exit 0")
    for _ in range(25):
        child = sp.popen([str(quick)])
        child.wait()
    last = sp.popen([str(quick)])
    last.wait()
    assert len(owner.children()) <= 1


@native
def test_the_shutdown_ends_children_together_within_its_bound(owner, bin_dir):
    stubborn = _program(bin_dir, "ffmpeg", "trap '' TERM; while :; do sleep 1; done")
    media = [sp.popen([str(stubborn)], stdin=subprocess.DEVNULL) for _ in range(3)]
    workers = [owner.popen_python([sys.executable, "-c",
                                   "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(60)"])
               for _ in range(2)]
    guardian = owner.guardian_pid()
    identities = [(p.pid, child_ownership.process_start_time(p.pid)) for p in media + workers]
    time.sleep(0.3)
    began = time.monotonic()
    owner.shutdown()
    took = time.monotonic() - began
    assert took <= child_ownership.SHUTDOWN_BOUND_S
    assert all(not _alive(pid, start) for pid, start in identities)
    with pytest.raises(ProcessLookupError):
        os.killpg(guardian, 0)


# --------------------------------------------------------------------------- #
#  macOS: class A for the optional-setup worker, and the TTS encode's FFmpeg
# --------------------------------------------------------------------------- #
@native
def test_the_setup_worker_route_is_class_a_with_the_lifeline_when_the_app_owns_it(owner, tmp_path):
    from act.runtime.process import job as process_containment

    script = tmp_path / "worker.py"
    script.write_text("import os, sys; print(os.getpid(), os.getpgrp(), os.environ.get('ACT_LIFELINE_FD'), "
                      "any(a.endswith('runtime/process/entry.py') for a in sys.orig_argv), flush=True)", encoding="utf-8")
    proc = process_containment.spawn([sys.executable, "-I", str(script)], require_job=True, stdout=subprocess.PIPE, text=True)
    out, _ = proc.communicate(timeout=30)
    pid, group, lifeline, through_entry = out.split()
    assert int(pid) == int(group) == proc.pid, "it leads its own group"
    assert lifeline == "None", "the entry took the descriptor before the program ran"
    assert through_entry == "True"
    assert proc.act_job is None


@native
def test_without_an_owner_the_setup_worker_route_is_unchanged(monkeypatch, tmp_path):
    from act.runtime.process import job as process_containment

    monkeypatch.setattr(sp, "_owner", None)
    proc = process_containment.spawn([sys.executable, "-c", "import os, sys; print(os.getpgrp(), "
                                "any(a.endswith('runtime/process/entry.py') for a in sys.orig_argv))"], stdout=subprocess.PIPE, text=True)
    out, _ = proc.communicate(timeout=30)
    group, through_entry = out.split()
    assert int(group) == proc.pid and through_entry == "False"


@native
def test_a_setup_worker_refused_while_the_window_closes_is_the_setup_protocols_containment_failure(owner):
    """WorkerRun maps process_containment.ContainmentUnavailable to CONTAINMENT_UNAVAILABLE; the owner's refusal is that."""
    from act.runtime.process import job as process_containment

    owner.begin_closing()
    with pytest.raises(process_containment.ContainmentUnavailable, match="closing"):
        process_containment.spawn([sys.executable, "-c", "pass"], require_job=True)
    assert owner.children() == []


@native
def test_a_program_that_is_not_python_keeps_its_own_group_and_is_never_given_the_entry(owner, bin_dir):
    from act.runtime.process import job as process_containment

    tool = _program(bin_dir, "helper", 'echo "$0 $1"')
    proc = process_containment.spawn([str(tool), "arg"], stdout=subprocess.PIPE, text=True)
    out, _ = proc.communicate(timeout=30)
    assert out.split() == [str(tool), "arg"] and owner.children() == []


@native
def test_a_class_a_child_owns_the_python_children_it_starts(tmp_path):
    """The nested link KX-1(e) relies on: in a process watching a lifeline, process_containment.spawn makes that process an
    owner, so its child is class A of it (its own group, through the entry) rather than a new session nobody watches."""
    owner = child_ownership.Owner()
    try:
        script = tmp_path / "inner.py"
        script.write_text(
            "import os, subprocess, sys, threading\n"
            f"sys.path.insert(0, {str(Path(sp.__file__).resolve().parents[3])!r})\n"
            "from act.runtime.process import subprocess_utils\n"
            "from act.runtime.process import job as process_containment\n"
            "child = process_containment.spawn([sys.executable, '-c', 'import os, sys; "
            "print(os.getpgrp(), any(a.endswith(\"runtime/process/entry.py\") for a in sys.orig_argv))'], "
            "stdout=subprocess.PIPE, text=True)\n"
            "out, _ = child.communicate(timeout=30)\n"
            "print(child.pid, out.strip(), subprocess_utils.containment_owner() is not None)\n",
            encoding="utf-8")
        proc = owner.popen_python([sys.executable, "-I", str(script)], stdout=subprocess.PIPE, text=True)
        out, _ = proc.communicate(timeout=60)
        pid, group, through_entry, owns = out.split()
        assert int(group) == int(pid) != proc.pid and through_entry == "True" and owns == "True"
    finally:
        owner.shutdown()


@native
def test_the_tts_encodes_ffmpeg_is_class_b_too(owner, bin_dir):
    from act.features.tts.audio import ffmpeg_watch

    ffmpeg = _program(bin_dir, "ffmpeg", "exec sleep 30")
    child = ffmpeg_watch.Supervised([str(ffmpeg)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.PIPE)
    try:
        assert os.getpgid(child.pid) == owner.guardian_pid()
        assert owner.child(child.process).kind == child_ownership.CLASS_B
    finally:
        child.abandon()


def test_the_tts_encode_still_makes_the_same_popen_call_on_windows(monkeypatch):
    from act.features.tts.audio import ffmpeg_watch

    calls = []

    class Fake:
        def __init__(self, args, **kwargs):
            calls.append((args, kwargs))
            self.stdin = self.stdout = None
            self.pid = 1

    monkeypatch.setattr(sp.sys, "platform", "win32")
    monkeypatch.setattr(sp, "_hidden_kwargs", lambda: {"creationflags": 0x08000000})
    monkeypatch.setattr(sp.subprocess, "Popen", Fake)
    monkeypatch.setattr(ffmpeg_watch, "_ensure_watchdog", lambda: None)
    watched = ffmpeg_watch.Supervised(["ffmpeg.exe", "-i", "x", "out.mp3"], stdin=None, stdout=None, stderr=None)
    watched._stop_watching()
    assert calls == [(["ffmpeg.exe", "-i", "x", "out.mp3"],
                      {"creationflags": 0x08000000, "stdin": None, "stdout": None, "stderr": None})]


# --------------------------------------------------------------------------- #
#  KX-9: the spawn-site guard over the app window, the five tools and the shared layer
# --------------------------------------------------------------------------- #
_SPAWNS = {"Popen", "run", "call", "check_call", "check_output", "getoutput", "getstatusoutput"}
_OS_SPAWNS = {"system", "popen", "posix_spawn", "posix_spawnp", "spawnv", "spawnve", "spawnl", "spawnle", "execv",
              "execve", "execvp", "execvpe", "execl", "execle", "execlp", "startfile", "fork", "forkpty"}

#: Every direct ``subprocess``/``os`` spawn in the application, with why it is not (or not yet) a P1B-owned child.
#: The guard fails on a site that is not here and on an entry whose site is gone, so the list stays exact.
KX9_ALLOWED = {
    # v0.8.2 Phase 4/5A: uv's own small runner, for the developer CLI (lock, check-lock, passthrough) and probes; setup
    # and the engine installers run every uv command through their own owned runners (bootstrap._pip, run_command).
    ("act/runtime/env/uv.py", "run"): "developer CLI and probes only; setup and installers use their own runners",
    # v0.8.x P5-I: class A, class B and the guardian all spawn through the one admitted spawn of the ownership helper.
    ("act/runtime/process/ownership.py", "_spawn"): "the ownership helper itself (class A, class B and the guardian)",
    ("act/runtime/process/ownership.py", "_launch_steps"): "v0.8.x P5-I-R3: the ownership helper's permit-gated launch of a "
                                                    "class-B gate (in the guardian's group)",
    ("act/runtime/process/launch_gate.py", "main"): "v0.8.x P5-I-R3: the launch gate; it executes only the one-time permit its "
                                        "owner created inside the run's counted start",
    ("act/runtime/process/subprocess_utils.py", "run"): "the wrapper: FFmpeg/ffprobe routed to class B when the window owns them",
    ("act/runtime/process/subprocess_utils.py", "popen"): "the wrapper: FFmpeg/ffprobe routed to class B when the window owns them",
    ("act/runtime/process/subprocess_utils.py", "check_output"): "the wrapper: FFmpeg/ffprobe routed to class B when owned",
    ("act/runtime/process/subprocess_utils.py", "_ask_file_manager"): "Windows branch only (os.startfile); macOS `open` is class D",
    ("act/runtime/bootstrap/bootstrap.py", "relaunch_setup"): "setup side (P1A; test_child_ownership's KX-9 guard)",
    ("act/runtime/bootstrap/bootstrap.py", "_child_run"): "setup side (P1A; Windows branch, contained on macOS)",
    ("act/runtime/bootstrap/bootstrap.py", "_run"): "setup side (P1A; Windows branch, contained on macOS)",
    ("act/runtime/bootstrap/bootstrap.py", "_pip"): "setup side (P1A; Windows branch, contained on macOS)",
    ("act/runtime/bootstrap/bootstrap.py", "launch_gui"): "class D: the app window started by setup",
    ("act/runtime/bootstrap/bootstrap.py", "hand_off_launch_only"): "Windows only: --launch-only restarted with a hidden console",
    ("act/runtime/bootstrap/bootstrap.py", "_open_folder"): "class D: the setup log's folder opened in Finder/Explorer",
    ("act/runtime/maintenance/cleanup_state.py", "spawn_coordinator"): "class D: the cleanup coordinator must outlive the window",
    ("act/runtime/maintenance/cleanup_state.py", "_probe_is_non_venv"): "a bounded 30 s probe of a candidate Python (cleanup)",
    ("act/runtime/macos/close_terminal.py", "main"): "class D: closes the launch Terminal window (P1A)",
    ("act/runtime/long_paths.py", "_spawn_probe"): "Windows only: the long-path probe",
    ("act/runtime/long_paths.py", "_probe"): "Windows only: the long-path probe",
}

#: Keyword arguments that would make a wrapper start FFmpeg outside the guardian's group.
_BYPASS = {"start_new_session", "process_group", "preexec_fn", "shell"}


def _built_through_new(node, name, parents) -> bool:
    """True when the function holding *node* calls ``<name>.__new__`` (a handle made before ``__init__`` runs)."""
    cursor = node
    while cursor in parents and not isinstance(cursor, (ast.FunctionDef, ast.AsyncFunctionDef)):
        cursor = parents[cursor]
    return any(isinstance(n, ast.Attribute) and n.attr == "__new__" and isinstance(n.value, ast.Name)
               and n.value.id == name for n in ast.walk(cursor))


def _direct_spawn_sites():
    from source_probe import UNIVERSAL, application_python_files

    sites: dict = {}
    for path in application_python_files():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        parents = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
        for node in ast.walk(tree):
            # v0.8.x P5-I-R3 remediation 3: a spawn function taken as a value (``factory = subprocess.Popen``, then
            # ``factory.__new__`` / ``__init__`` so the handle exists before ``__init__`` returns) counts as a spawn.
            if (isinstance(node, ast.Assign) and isinstance(node.value, ast.Attribute)
                    and isinstance(node.value.value, ast.Name) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and _built_through_new(node, node.targets[0].id, parents)):
                target = node.value
            elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)):
                target = node.func
            else:
                continue
            module, name = target.value.id, target.attr
            if (module == "subprocess" and name in _SPAWNS) or (module == "os" and name in _OS_SPAWNS):
                cursor, function = node, "<module>"
                while cursor in parents:
                    cursor = parents[cursor]
                    if isinstance(cursor, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        function = cursor.name
                        break
                key = (path.relative_to(UNIVERSAL).as_posix(), function)
                sites.setdefault(key, []).append(node.lineno)
    return sites


def test_kx9_every_direct_spawn_is_the_ownership_helper_a_routed_wrapper_or_named():
    sites = _direct_spawn_sites()
    unknown = {key: lines for key, lines in sites.items() if key not in KX9_ALLOWED}
    assert unknown == {}, f"a direct spawn that neither the window owns nor this list names: {unknown}"
    gone = sorted(set(KX9_ALLOWED) - set(sites))
    assert gone == [], f"allow-list entries whose spawn is gone (remove them): {gone}"


def test_kx9_no_media_spawn_in_the_window_or_the_five_tools_bypasses_the_guardian():
    """A wrapper call that names its own session, group or shell is started exactly as asked -- outside class B -- so
    none of the GUI's or the five tools' calls may pass one."""
    from source_probe import UNIVERSAL, application_python_files

    wrappers = {"run", "popen", "check_output", "run_supervised"}
    roots = ("act/app/launcher.py", "act/features/", "act/media/m4b/", "act/media/mp3/",
             "act/media/metadata.py", "act/media/ffmpeg/utils.py", "act/media/ffmpeg/health.py")
    offenders = []
    for path in application_python_files():
        relative = path.relative_to(UNIVERSAL).as_posix()
        if not relative.startswith(roots):
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in wrappers \
                    and isinstance(node.func.value, ast.Name) and node.func.value.id in ("sp", "_sp", "subprocess_utils"):
                passed = {k.arg for k in node.keywords} & _BYPASS
                if passed:
                    offenders.append(f"{relative}:{node.lineno} {sorted(passed)}")
    assert offenders == []


@pytest.mark.parametrize("module", ["test_macos_p1b_gui_containment", "test_macos_p2_kokoro_real"])
def test_the_native_only_modules_are_importable_where_they_are_skipped(module):
    """v0.8.1 Checkpoint F: both native modules are skipped off macOS, but pytest still imports them to collect, and a
    ``parametrize`` decorator is evaluated at import. ``signal.SIGKILL`` does not exist on Windows, so naming it there
    made the Windows gate's collection stage fail with two errors. Importing the module is what collection does."""
    import importlib.util

    path = next(Path(__file__).resolve().parents[1].rglob(f"{module}.py"))  # its area folder below tests/ (P04-D)
    spec = importlib.util.spec_from_file_location(f"_collect_probe_{module}", path)
    imported = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(imported)  # raised AttributeError on Windows before the decorators resolved SIGKILL by name
    skips = [mark for mark in imported.pytestmark if mark.name == "skipif"] if isinstance(imported.pytestmark, list) \
        else [imported.pytestmark]
    # Off macOS the whole module must still be skipped: the guard that makes importing it safe to ignore.
    assert skips and all(mark.name == "skipif" for mark in skips)
