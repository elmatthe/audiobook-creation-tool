"""What the Phase 8 qualification scenarios share: where a run may write, how a verdict is written, how one contained case is run.

Each scenario is a script the gate supervises (``verify.py --mode qualification --scenario <name>``) under its own job and budgets.
The contract is the one ``scaling/qualify.py`` set: the runner is given ``--out <run>/qualification``, appends to ``progress.log``
so a stall can be told from work, and leaves ``verdict.json`` with a status its own exit code agrees with (0 PASS, 1 FAIL,
2 BLOCKED). PASS means every check passed; a prerequisite that is not here is BLOCKED, never a pass and never a product failure.

A scenario that needs the network says so in ``verification.json`` and is run with ``--network <policy>``; the gate hands the
grant on and the runner refuses (BLOCKED) without it. A scenario that needs none makes its children prove it: ``no_network()`` is
an audit hook that refuses every non-loopback connection for the life of the process.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
GATE_DIR = HERE.parent
REPO_ROOT = GATE_DIR.parents[2]
SCRIPTS = REPO_ROOT / "scripts"
OUTPUTS = GATE_DIR / "outputs"
# CREATE_NO_WINDOW on Windows; creationflags is refused on any other platform (v0.8.x P1B closeout: the darwin scenarios share this).
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


class Blocked(Exception):
    """A prerequisite of the scenario is not available here. Never a pass, and never a failure of the application."""


def parse(argv=None, *, network: tuple[str, ...] = ()) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--network", default="", choices=("", *network))
    parser.add_argument("--smoke", action="store_true",
                        help="development only: a reduced set of cases; the verdict is SMOKE, never PASS")
    return parser.parse_args(argv)


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO_ROOT), *args], capture_output=True, text=True, encoding="utf-8",
                          creationflags=_NO_WINDOW).stdout.strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 22), b""):
            digest.update(chunk)
    return digest.hexdigest()


def code_digest(*extra: str) -> str:
    """The tracked and untracked bytes of the application and of this folder, as Git would store them, so a result names its code."""
    digest = hashlib.sha256()
    roots = ("scripts", "files/dev-work/verification-gate/qualification", *extra)
    listed = git("ls-files", *roots).splitlines() + git("ls-files", "--others", "--exclude-standard", *roots).splitlines()
    for relative in sorted(set(listed)):
        path = REPO_ROOT / relative
        if path.is_file():
            digest.update(relative.encode() + b"\0" + path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return digest.hexdigest()


def downloads_outputs() -> dict:
    """The owner's default output tree, by name and size: a run must leave it exactly as it found it."""
    root = Path.home() / "Downloads" / "Audiobook-Creation-Tool-Outputs"
    found: dict = {}
    if root.is_dir():
        for folder, _folders, files in os.walk(root):
            for name in files:
                path = Path(folder) / name
                try:
                    found[str(path.relative_to(root))] = path.stat().st_size
                except OSError:
                    found[str(path.relative_to(root))] = -1
    return found


def runtime_data_digest() -> str:
    """This checkout's own settings and logs by name, size and time: what a contained run must never write."""
    digest = hashlib.sha256()
    root = REPO_ROOT / "files" / "runtime-data"
    for name in ("settings.json", "ffmpeg-state.json"):
        path = root / name
        digest.update(name.encode() + (path.read_bytes() if path.is_file() else b"<absent>"))
    logs = root / "logs"
    for path in sorted(logs.iterdir()) if logs.is_dir() else []:
        stat = path.stat()
        digest.update(f"{path.name}\0{stat.st_size}\0{stat.st_mtime_ns}\n".encode())
    return digest.hexdigest()


def shell_windows() -> int:
    """How many file-manager windows are open (top-level CabinetWClass). A run must open none."""
    if sys.platform != "win32":
        return 0
    import ctypes
    import ctypes.wintypes as w

    user32 = ctypes.WinDLL("user32")
    count = 0

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(hwnd, _lparam):
        nonlocal count
        name = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, name, 64)
        if name.value == "CabinetWClass" and user32.IsWindowVisible(hwnd):
            count += 1
        return True

    user32.EnumWindows(each, 0)
    return count


#: How long a job may take to empty by itself once its child has exited. Windows gives a windowless console child a console
#: host that is a member of the job and ends it shortly after the child's last process: measured on HOME-PC (Phase 9B-1F),
#: a trivial child's job still counted one active member the moment the child had exited. The bound is recorded.
TREE_SETTLE_S = 5.0
#: How long ending what a child left behind may take before its end is reported unconfirmed.
TREE_END_BOUND_S = 15.0
_TREE_POLL_S = 0.02


def owned_tree(job, *, settle_s: float = TREE_SETTLE_S, bound_s: float = TREE_END_BOUND_S) -> dict:
    """Whether anything a job-owned child started outlived it, from the Job Object's own accounting (v0.8.2 Phase 9B-1F).

    The job counts every process that ever joined it (``ever``) and those still active, whatever became of a parent between
    them, so a descendant that outlived an intervening parent is counted, never lost from a reading by parent links. The job
    may empty by itself within *settle_s* (the console host above); ``confirmed`` only when the accounting was read and
    showed nothing active then -- nothing the child started can reach a later step. Anything still active is a process
    that outlived it (``left_running``): the runner then ends the whole job (``TerminateJobObject``) and proves it empty
    from the same accounting within *bound_s* (``ended_by_runner``). A failed reading or an unproved end is reported, never
    taken for an empty tree. (``ProcessJob.end_and_confirm``, the 9A-02 proof that holds every member, cannot serve here:
    once members have exited, the job's lifetime count can never equal the members still held.)"""
    if job is None:
        return {"confirmed": False, "problem": "the child had no Job Object"}
    began = time.monotonic()
    try:
        active, total = job.accounting()
        at_exit = active
        while active and time.monotonic() - began < settle_s:
            time.sleep(_TREE_POLL_S)
            active, total = job.accounting()
    except OSError as exc:
        return {"confirmed": False, "problem": f"the job's accounting could not be read ({exc})"}
    tree = {"active_at_exit": int(at_exit), "left_running": int(active), "ever": int(total),
            "settled_s": round(time.monotonic() - began, 3), "confirmed": active == 0}
    if active:
        tree.update(_end_job(job, bound_s))
    return tree


def _end_job(job, bound_s: float) -> dict:
    """End every process still in *job* and prove, from its own accounting, that none is active any more."""
    if not job.terminate():
        return {"ended_by_runner": False, "problem": f"TerminateJobObject failed (error {getattr(job, 'terminate_error', None)})"}
    began = time.monotonic()
    try:
        active, _total = job.accounting()
        while active and time.monotonic() - began < bound_s:
            time.sleep(_TREE_POLL_S)
            active, _total = job.accounting()
    except OSError as exc:
        return {"ended_by_runner": False, "problem": f"the job's accounting could not be read after ending it ({exc})"}
    if active:
        return {"ended_by_runner": False, "problem": f"{active} process(es) still active {bound_s:.0f} s after the job was ended"}
    return {"ended_by_runner": True, "problem": ""}


def run_owned(argv: list, output, environment: dict, folder: Path, timeout: float) -> tuple[int | None, str, dict]:
    """Run *argv* as a job-owned child (``tts.qwen3_process.spawn(require_job=True)``: started suspended, assigned, resumed),
    wait for it within *timeout*, then judge and close its job (:func:`owned_tree`; closing kills any straggler). A job that
    cannot be made is BLOCKED: the child is never started without one."""
    if str(SCRIPTS) not in sys.path:
        sys.path.insert(0, str(SCRIPTS))
    from tts import qwen3_process

    try:
        proc = qwen3_process.spawn(argv, require_job=True, stdout=output, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                   env=environment, cwd=str(folder))
    except qwen3_process.ContainmentUnavailable as exc:
        raise Blocked(f"no owned process tree could be made for a qualification child: {exc}") from exc
    try:
        try:
            code, ended = proc.wait(timeout), "exited"
        except subprocess.TimeoutExpired:
            code, ended = None, "timeout"
        tree = owned_tree(getattr(proc, "act_job", None))
    finally:
        qwen3_process.release(proc)
    return code, ended, tree


class Scenario:
    """One qualification run: its folder, its progress line, its checks and its verdict."""

    def __init__(self, name: str, args: argparse.Namespace) -> None:
        self.name = name
        self.args = args
        self.root = args.out.resolve()
        self.checks: list[dict] = []
        self.runs: list[dict] = []
        self.started = time.time()
        self.root.relative_to(OUTPUTS.resolve())  # ValueError: refused, nothing is written anywhere else
        self.root.mkdir(parents=True, exist_ok=False)

    def log(self, text: str) -> None:
        line = f"[{time.strftime('%H:%M:%S')}] {text}"
        with open(self.root / "progress.log", "a", encoding="utf-8") as sink:
            sink.write(line + "\n")
        print(line, flush=True)

    def check(self, name: str, ok: bool, detail: str = "", **facts) -> bool:
        self.checks.append({"name": name, "status": "PASS" if ok else "FAIL", "detail": str(detail)[:1200], **facts})
        self.log(f"{'PASS' if ok else 'FAIL'} {name}: {str(detail)[:300]}")
        return bool(ok)

    def identity(self, **more) -> dict:
        """``identity.json``: what this scenario measured. The gate accepts a PASS only when it names this scenario, the
        platform, and the HEAD, Git tree and policy file the gate itself measured (v0.8.2 Phase 9B-1F, exact contracts)."""
        record = {"scenario": self.name, "head": git("rev-parse", "HEAD"), "tree": git("rev-parse", "HEAD^{tree}"),
                  "policy_sha256": sha256(GATE_DIR / "verification.json"),
                  "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
                  "dirty": git("status", "--porcelain=v1", "--", "scripts", "files/dev-work/verification-gate", "config.toml"),
                  "code_digest": code_digest(), "python": sys.version.split()[0], "platform": sys.platform,
                  "windows": " ".join(os.popen("ver").read().split()) if sys.platform == "win32" else "", "network": self.args.network, **more}
        (self.root / "identity.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
        return record

    def child(self, label: str, script: Path, arguments: list[str], *, timeout: float, env: dict | None = None,
              python: str | None = None, exact_env: bool = False, job: bool = False, wrap=None) -> dict:
        """One contained case in a process of its own. Its ``result.json`` is the answer; its output is kept beside it.

        ``env`` is laid over this process's environment, or with ``exact_env`` is the child's whole environment, so a variable the
        caller left out on purpose is really absent. ``wrap(argv, env)`` (an :class:`OfflineBoundary`'s) starts it inside a
        per-run boundary. With ``job`` (v0.8.2 Phase 9B-1F) the child starts suspended in a Job Object of its own and runs only
        once it is a member, so everything it and its descendants start is a member whatever happens to a parent between them;
        after it ends, the job's own accounting says whether anything is still running (``tree``, :func:`owned_tree`), and
        whatever is left is ended and its end proved."""
        folder = self.root / "runs" / label
        folder.mkdir(parents=True, exist_ok=False)
        environment = {key: value for key, value in os.environ.items() if key.upper() not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP")}
        if exact_env:
            environment = dict(env or {})
        else:
            environment.update(env or {})
        argv = [python or sys.executable, "-I", "-B", "-u", str(script), "--out", str(folder), *arguments]
        if wrap is not None:
            argv, environment = wrap(argv, environment)
        self.log(f"run {label}: start")
        began = time.monotonic()
        tree = None
        with open(folder / "output.log", "wb") as output:
            if job:
                code, ended, tree = run_owned(argv, output, environment, folder, timeout)
            else:
                try:
                    done = subprocess.run(argv, stdout=output, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, timeout=timeout,
                                          env=environment, cwd=str(folder), creationflags=_NO_WINDOW)
                    code, ended = done.returncode, "exited"
                except subprocess.TimeoutExpired:
                    code, ended = None, "timeout"
        record = {"label": label, "exit": code, "ended": ended, "seconds": round(time.monotonic() - began, 1), "folder": label}
        if tree is not None:
            record["tree"] = tree
        try:
            record["result"] = json.loads((folder / "result.json").read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            record["result"] = None
            record["no_result"] = f"{type(exc).__name__}: {exc}"
        self.runs.append({key: value for key, value in record.items() if key != "result"})
        self.log(f"run {label}: {ended}, exit {code}, {record['seconds']} s")
        return record

    def finish(self, body) -> int:
        """Run ``body(self)`` and always leave a verdict the exit code agrees with."""
        status, reason = "FAIL", ""
        before = downloads_outputs(), runtime_data_digest(), shell_windows()
        try:
            body(self)
            after = downloads_outputs(), runtime_data_digest(), shell_windows()
            self.check("containment: the owner's default output tree is unchanged", before[0] == after[0],
                       f"{len(before[0])} files before, {len(after[0])} after")
            self.check("containment: this checkout's settings and logs are unchanged", before[1] == after[1], "")
            self.check("containment: no file-manager window was opened", after[2] <= before[2], f"{before[2]} before, {after[2]} after")
            failing = [item["name"] for item in self.checks if item["status"] != "PASS"]
            if self.args.smoke:
                status, reason = "SMOKE", f"smoke only, never a qualification; {len(failing)} failing check(s): {failing[:8]}"
                return 3
            status = "FAIL" if failing or not self.checks else "PASS"
            reason = f"{len(failing)} failing check(s): {failing[:8]}" if failing else "every case passed"
            return 0 if status == "PASS" else 1
        except Blocked as exc:
            status, reason = "BLOCKED", str(exc)
            return 2
        except Exception:  # noqa: BLE001 - recorded as the result, never swallowed
            status, reason = "FAIL", traceback.format_exc()[-3000:]
            return 1
        finally:
            verdict = {"scenario": self.name, "status": status, "reason": reason,
                       "elapsed_seconds": round(time.time() - self.started, 1), "checks": self.checks, "runs": len(self.runs)}
            (self.root / "runs.json").write_text(json.dumps(self.runs, indent=1), encoding="utf-8")
            (self.root / "verdict.json").write_text(json.dumps(verdict, indent=1), encoding="utf-8")
            print(json.dumps({"status": status, "reason": reason[:500]}), flush=True)


def _refuse_under_routine(name: str, argv, *, effect: str = "real-app-launch") -> None:
    """v0.8.2 Phase 1A-1: a qualification scenario never starts inside routine verification (helpers/routine_context.py,
    loaded by path so this folder's imports stay as they are)."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("act_gate_routine_context",
                                                  Path(__file__).resolve().parents[1] / "helpers" / "routine_context.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.refuse_under_routine(f"qualification scenario {name}", effect, argv)


def start(name: str, argv=None, *, network: tuple[str, ...] = ()) -> Scenario | int:
    """The scenario, or the exit code of a refusal: an ``--out`` outside the gate's outputs is refused with nothing written."""
    _refuse_under_routine(name, argv)
    args = parse(argv, network=network)
    try:
        return Scenario(name, args)
    except ValueError:
        print(f"refused: {args.out} is not inside {OUTPUTS}", file=sys.stderr)
        return 3


# --------------------------------------------------------------------------- #
# For the children: containment before any application import
# --------------------------------------------------------------------------- #
_LOOPBACK = ("127.0.0.1", "::1", "localhost")
_UNSPECIFIED = ("", "0.0.0.0", "::", "None")
#: The legacy resolver events the hook also answers (``socket.gethostbyname`` and its kin take a name too).
_NAME_EVENTS = ("socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyname_ex", "socket.gethostbyaddr")


def offline_refusal(event: str, arguments, *, loopback: str = "any", own_ports=frozenset()) -> str | None:
    """Why an audited socket event must be refused in an offline process, or ``None`` (v0.8.2 Phase 9B-1F; pure, so it is tested
    without installing a hook nobody can remove).

    Every connection or datagram to a non-loopback address and every lookup of a name that is not loopback is refused.
    ``loopback="own"`` (an offline setup arm) refuses a loopback connection too, unless its port is one this process itself
    listens on (*own_ports*: a socket pair, IPC within the process): a loopback SERVICE of another process -- a forwarding proxy
    above all -- is a route out, not IPC. Binding is never refused (a listener reaches nothing)."""
    if event in ("socket.connect", "socket.sendto"):
        address = arguments[1] if len(arguments) > 1 else None
        host = address[0] if isinstance(address, tuple) and address else address
        if isinstance(host, (bytes, bytearray)):
            host = host.decode("ascii", "replace")
        host = str(host)
        if host in _UNSPECIFIED:
            host = "127.0.0.1"  # the unspecified address reaches this computer: judged as loopback
        if host in _LOOPBACK:
            port = address[1] if isinstance(address, tuple) and len(address) > 1 else None
            if loopback == "any" or port in own_ports:
                return None
            return f"{event} to {address!r} refused: a loopback service of another process could forward this offline run's traffic"
        return f"{event} to {address!r} refused"
    if event in _NAME_EVENTS:
        host = arguments[0] if arguments else None
        if isinstance(host, (bytes, bytearray)):
            host = host.decode("ascii", "replace")
        if host in (None, "", *_LOOPBACK):
            return None
        return f"name lookup of {host!r} refused"
    return None


def no_network(log: list | None = None, *, loopback: str = "any") -> None:
    """Refuse, for the life of this process, every connection and name lookup :func:`offline_refusal` refuses, and record each
    attempt. An audit hook cannot be removed. It binds this Python process only: a native program it starts, an interpreter
    and their descendants are outside it (that is :func:`offline_boundary`'s per-run egress denial)."""
    import weakref

    listening: "weakref.WeakSet" = weakref.WeakSet()

    def own_ports() -> frozenset:
        ports = set()
        for sock in list(listening):
            try:
                ports.add(sock.getsockname()[1])
            except (OSError, IndexError, TypeError):
                continue
        return frozenset(ports)

    def hook(event: str, arguments) -> None:
        if event == "socket.bind" and arguments:
            try:
                listening.add(arguments[0])
            except TypeError:
                pass
            return
        if event not in ("socket.connect", "socket.sendto", *_NAME_EVENTS):
            return
        why = offline_refusal(event, arguments, loopback=loopback, own_ports=own_ports() if loopback == "own" else frozenset())
        if why is None:
            return
        if log is not None:
            target = arguments[1] if event in ("socket.connect", "socket.sendto") and len(arguments) > 1 else arguments[0]
            log.append({"event": event, "address": str(target)[:120]})
        raise PermissionError(f"this qualification run is offline: {why}")

    sys.addaudithook(hook)


# --------------------------------------------------------------------------- #
# The per-run offline boundary (v0.8.2 Phase 9B-1F, the independent Phase 9B-1 re-verification)
# --------------------------------------------------------------------------- #
#: What an offline arm must be proved unable to reach before it runs: from the parent's own process, from a native child
#: started under the boundary, and through a loopback listener of the parent standing in for a forwarding proxy. Each control
#: aims only at a non-routable documentation address (TEST-NET-1, RFC 5737) or the parent's own loopback listener: proving
#: the boundary never sends anything to a real host.
BOUNDARY_CONTROLS = ("parent", "native-child", "loopback-forwarder")
#: Why no offline arm can run here yet. No mechanism is approved: the candidates (a per-run Windows AppContainer with no
#: network capability, a Windows Filtering Platform filter, a firewall rule) each change this account's or this computer's
#: security configuration or need elevation, which the owner has not authorized; the request is recorded in the Phase 9A
#: review (Phase 9B-1F dispositions). The Python audit hook, refused consent, uv's offline flag and proxy settings bind only
#: this Python process or a cooperating program, never a native descendant.
NO_BOUNDARY = ("no per-run network-egress denial is approved on this computer: the audit hook, refused download consent, uv's "
               "--offline and proxy settings bind cooperating code only, never a native process or its descendants, and the "
               "mechanism that would (a per-run AppContainer without network capabilities, or a firewall or filtering-platform "
               "rule) needs the owner's authorization first")


class OfflineBoundary:
    """The contract a per-run egress denial meets before an offline arm runs under it. ``name`` says what it is; ``prove(folder)``
    runs the :data:`BOUNDARY_CONTROLS` and returns ``{"name", "proved", "controls": {control: "denied" | why not}}`` (judged by
    :func:`boundary_proof_problems`); ``wrap(argv, env)`` returns the command and environment that start *argv* inside the
    boundary, so the child and every descendant are in it from their first instruction. Nothing here grants a network: the
    online arms are started without it, and the gate's admission (Phase 9B-2) decides whether a run happens at all."""

    name = ""

    def prove(self, folder: Path) -> dict:  # pragma: no cover - the contract; no mechanism is approved yet
        raise NotImplementedError

    def wrap(self, argv: list, env: dict) -> tuple[list, dict]:  # pragma: no cover - likewise
        raise NotImplementedError


def offline_boundary() -> tuple[OfflineBoundary | None, str]:
    """The approved per-run offline boundary, or ``(None, why not)``. The one place a mechanism is registered once the owner
    approves it; until then every scenario with an offline arm is BLOCKED before it starts anything."""
    return None, NO_BOUNDARY


def boundary_proof_problems(proof) -> list[str]:
    """Why a boundary's proof does not establish an egress denial: it must name itself, say proved, and show every control
    of :data:`BOUNDARY_CONTROLS` denied -- the parent, a native child and the loopback forwarder."""
    if not isinstance(proof, dict):
        return ["no proof of the offline boundary"]
    controls = proof.get("controls") if isinstance(proof.get("controls"), dict) else {}
    problems = [f"control {name!r} was not denied: {controls.get(name, 'not run')}" for name in BOUNDARY_CONTROLS
                if controls.get(name) != "denied"]
    if not isinstance(proof.get("name"), str) or not proof.get("name"):
        problems.append("the boundary does not say what it is")
    if proof.get("proved") is not True:
        problems.append("the boundary does not say it was proved")
    return problems


def contain_application(out: Path) -> dict:
    """Point the application at this run's own folders before it is imported, and prove the output base. Returns the proof.

    Also takes away both ways of opening the file manager, and refuses unless that held (Phase 7B: an unneutralized reveal opened
    hundreds of Explorer windows on the owner's desktop)."""
    import shutil
    import tempfile

    temp = out / "tmp"
    temp.mkdir(exist_ok=True)
    for key in ("TEMP", "TMP", "TMPDIR"):
        os.environ[key] = str(temp)
    tempfile.tempdir = str(temp)
    sys.path.insert(0, str(SCRIPTS))
    from shared import ffmpeg_health, paths

    runtime = out / "runtime-data"
    (runtime / "logs").mkdir(parents=True, exist_ok=True)
    real_runtime = Path(paths.RESOURCES_DIR)
    paths.RESOURCES_DIR, paths.LOGS_DIR, paths.SETTINGS_FILE = runtime, runtime / "logs", runtime / "settings.json"
    ffmpeg_health.RESOURCES_DIR = runtime
    shutil.copyfile(real_runtime / ffmpeg_health.HEALTH_STATE_NAME, runtime / ffmpeg_health.HEALTH_STATE_NAME)
    from shared import config as shared_config
    from shared import output_paths
    from shared import subprocess_utils as sp

    base = out / "output-base"
    base.mkdir(exist_ok=True)
    shared_config.set_output_base(str(base))
    resolved = Path(output_paths.resolve_output_base(shared_config.get_effective())).resolve()
    if resolved != base.resolve() or Path(paths.SETTINGS_FILE).resolve() != (runtime / "settings.json").resolve():
        raise SystemExit(f"refused: the application would write to {resolved}, not this run's {base}")
    reveals: list = []
    sp.reveal_in_file_manager = lambda path, *a, **k: reveals.append(str(path))
    os.startfile = lambda *a, **k: reveals.append(str(a[:1]))
    if getattr(os, "startfile").__name__ != "<lambda>":
        raise SystemExit("refused: the file manager could still be opened from this run")
    return {"settings_file": str(paths.SETTINGS_FILE), "output_base": str(resolved), "temp": str(temp), "real_runtime": str(real_runtime),
            "shell_reveal_neutralized": True, "reveals": reveals}
