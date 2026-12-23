"""Stand-ins for an engine environment and real lock holders, shared by the engine, setup, lease and repair tests.

v0.9.0 P01-C: moved out of ``test_qwen3_runtime.py`` and ``test_qwen3_lifecycle_locks.py`` before those Qwen3-only test
modules were deleted with the engine. The builders were engine-neutral already (only their default folder named
Qwen3); each now takes the engine key. Nothing here installs, downloads or runs a real engine: the files are a few
bytes that make a folder look like what ``uv venv`` / ``python -m venv`` leave behind, and every root is a test's own
disposable folder.
"""

from __future__ import annotations

import contextlib
import json
import subprocess
import sys
import textwrap
from pathlib import Path

from act.runtime.env import leases as el
from act.runtime.env import venv_layout

#: The app's ``src/`` folder, which a real holder process imports the app from.
SOURCE_ROOT = Path(__file__).resolve().parents[2] / "src"


# --------------------------------------------------------------------------- #
# Environment stand-ins
# --------------------------------------------------------------------------- #
def make_managed_python(root: Path, monkeypatch, platform: str = "win32") -> Path:
    """A stand-in for this copy's uv-managed CPython (``env/python/<key>`` since v0.9.0 P03-B, with uv's BUILD stamp)
    and its pinned uv (``env/uv``; whose real program is never run here: its identity check is answered for it).

    Laid out as on *platform*. The default is Windows, which the suites that answer Windows rely on; a test that lets
    the production checks judge the stand-in by the real host passes ``sys.platform`` (v0.9.0 P03-D-R1)."""
    from act.runtime.env import uv as uv_runner
    home = uv_runner.managed_python_home(root, platform)
    python = uv_runner.managed_python(root, platform)  # python.exe, or bin/python3.12 off Windows
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_bytes(b"managed interpreter")
    (home / "BUILD").write_text(uv_runner.PYTHON_BUILD, encoding="ascii")
    exe = uv_runner.uv_exe(root, platform)
    exe.parent.mkdir(parents=True, exist_ok=True)  # no longer beside the interpreter's folder
    exe.write_bytes(b"stand-in uv")
    monkeypatch.setattr(uv_runner, "uv_problem", lambda root, platform=None: "")
    return home


def engine_pyproject(key: str) -> bytes:
    """A tiny ``pyproject.toml`` for the engine *key*'s uv project (bytes: LF on every platform)."""
    return (f'[project]\nname = "act-{key}-engine"\nversion = "0.0.0"\nrequires-python = "==3.12.*"\n').encode()


ENGINE_LOCK = b'version = 1\nrevision = 5\nrequires-python = "==3.12.*"\n'


def make_engine_project(root: Path, key: str) -> Path:
    """``env/projects/<key>`` with a tiny ``pyproject.toml`` and ``uv.lock`` (bytes: LF on every platform)."""
    project = root / "env" / "projects" / key
    project.mkdir(parents=True, exist_ok=True)
    (project / "pyproject.toml").write_bytes(engine_pyproject(key))
    (project / "uv.lock").write_bytes(ENGINE_LOCK)
    return project


def make_uv_engine(env: Path, root: Path, platform: str = "win32") -> Path:
    """Files that make *env* look like the environment ``uv venv`` builds on this copy's managed CPython: an
    interpreter and uv's ``pyvenv.cfg`` (no ``executable``/``command``; ``uv`` and ``version_info`` lines).

    *platform* as for :func:`make_managed_python`: Windows has a launcher file for an interpreter; elsewhere uv's is a
    link to the managed Python, which must be there first."""
    from act.runtime.env import uv as uv_runner
    python = venv_layout.interpreter(env)
    python.parent.mkdir(parents=True, exist_ok=True)
    if platform == "win32":
        python.write_bytes(b"")
    else:
        python.symlink_to(uv_runner.managed_python(root, platform))
    (env / "pyvenv.cfg").write_text(f"home = {uv_runner.managed_venv_home(root, platform)}\nimplementation = CPython\n"
                                    f"uv = {uv_runner.UV_VERSION}\nversion_info = {uv_runner.PYTHON_VERSION}\n"
                                    "include-system-site-packages = false\n", encoding="utf-8")
    return env


def record_engine(root: Path, key: str) -> None:
    """Record the folder at *key*'s place as the one this copy made -- what ``engine_env.new_environment`` records
    (v0.9.0 P02-C: nothing about a folder makes it this copy's own except that record)."""
    from act.runtime.env import engine_env, env_ownership
    folder = engine_env.env_dir(root, key)
    identity = env_ownership.directory_identity(folder, root)
    assert identity is not None, f"{folder} cannot be identified"
    env_ownership.write_record(engine_env.ownership_record_path(root, key), {
        "schema": engine_env.OWNERSHIP_SCHEMA, "role": engine_env.OWNERSHIP_ROLE, "engine": key, "root": str(root),
        "name": engine_env.definition(key).environment, "environment": identity,
        "written_at": "2026-12-05T00:00:00"}, 3)


def make_own_engine(root: Path, key: str) -> Path:
    """:func:`make_uv_engine` at *key*'s own place, recorded as the one this copy made."""
    from act.runtime.env import engine_env
    env = make_uv_engine(engine_env.env_dir(root, key), root)
    record_engine(root, key)
    return env


def make_parent(root: Path) -> Path:
    """A stand-in for the app's ``env/.venv`` (v0.9.0 P03-C): a folder with a ``pyvenv.cfg``, nothing held in it."""
    parent = root / "env" / ".venv"
    parent.mkdir(parents=True, exist_ok=True)
    (parent / "pyvenv.cfg").write_text("home = C:/base\ninclude-system-site-packages = false\n", encoding="utf-8")
    return parent


def make_engine(env: Path, base: Path) -> Path:
    """Files that make *env* look like an environment ``python -m venv`` built from *base*'s ``python.exe``: an
    interpreter, and a ``pyvenv.cfg`` naming that base and the folder it was created at (``venv_layout.assess_child``
    checks both). *base* gets a ``python.exe`` so the base identity can be measured."""
    base.mkdir(parents=True, exist_ok=True)
    executable = base / "python.exe"
    if not executable.exists():
        executable.write_bytes(b"base interpreter")
    python = venv_layout.interpreter(env)
    python.parent.mkdir(parents=True, exist_ok=True)
    python.write_bytes(b"")
    (env / "pyvenv.cfg").write_text(f"home = {base}\ninclude-system-site-packages = false\nversion = 3.12.10\n"
                                    f"executable = {executable}\ncommand = {executable} -m venv {env}\n",
                                    encoding="utf-8")
    return env


# --------------------------------------------------------------------------- #
# The locks a repair or a cleanup must respect, held by a real separate process
# --------------------------------------------------------------------------- #
def setup_lock_dir(root: Path) -> Path:
    """The folder of the common ``setup.lock`` of the copy at *root* (``engine_lease.setup_lock_dir``)."""
    return el.setup_lock_dir(root)


def omnivoice_lock_dir(root: Path) -> Path:
    """OmniVoice's own runtime folder of the copy at *root* (its ``inference.lock`` and ``engine.lock``)."""
    return el.omnivoice_runtime_dir(root)


def lease_locks(root: Path) -> dict[tuple[str, str], Path]:
    """Every lock :class:`engine_lease.EnvironmentLease` takes for the copy at *root*, as ``(set, lock) -> path``."""
    locks = {(el.SETUP, name): setup_lock_dir(root) / name for name in el.SETUP_ORDER}
    locks.update({(el.OMNIVOICE, name): omnivoice_lock_dir(root) / name for name in el.OMNIVOICE_ORDER})
    return locks


_FREE_PROBE = textwrap.dedent("""
    import json, sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    from act.runtime.env import leases as el
    out = {}
    for key, path in json.loads(sys.argv[2]):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        lock = el.FileLock(path)
        out["/".join(key)] = lock.acquire()
        lock.release()
    print(json.dumps(out))
""")


def lease_free(root: Path) -> dict[str, bool]:
    """Which of the lease's locks another process could take right now, as ``{"setup/setup.lock": True, ...}``."""
    pairs = [[list(key), str(path)] for key, path in lease_locks(root).items()]
    proc = subprocess.run([sys.executable, "-c", _FREE_PROBE, str(SOURCE_ROOT), json.dumps(pairs)], capture_output=True,
                          text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def all_lease_locks_free(root: Path) -> dict[str, bool]:
    """What :func:`lease_free` answers when nothing holds any of them."""
    return {"/".join(key): True for key in lease_locks(root)}


_HOLDER = textwrap.dedent("""
    import sys
    from pathlib import Path
    sys.path.insert(0, sys.argv[1])
    mode, root = sys.argv[2], Path(sys.argv[3])
    from act.runtime.env import leases as el
    from act.runtime import support as runtime_support
    runtime_support.repo_root = lambda: root
    if mode == "install":            # an optional install or repair of this copy: the common setup lock
        from act.runtime.setup import downloads as setup_support
        setup_support.InstallLock().acquire()
    elif mode == "lease":            # a repair or cleanup of this copy: the whole environment lease
        el.EnvironmentLease(root).take()
    elif mode in ("omnivoice-conversion", "omnivoice-worker"):  # a running OmniVoice conversion / worker
        name = el.INFERENCE_LOCK if mode == "omnivoice-conversion" else el.ENGINE_LOCK
        folder = el.omnivoice_runtime_dir(root)
        folder.mkdir(parents=True, exist_ok=True)
        lock = el.FileLock(folder / name)
        assert lock.acquire(), name
    else:
        raise SystemExit("unknown mode " + mode)
    print("READY", flush=True)
    sys.stdin.read()
""")

#: The modes :func:`held_by_another_process` knows.
HOLDER_MODES = ("install", "lease", "omnivoice-conversion", "omnivoice-worker")


@contextlib.contextmanager
def held_by_another_process(mode: str, root: Path, *, kill: bool = False):
    """A separate Python process holding a real lock of the copy at *root* (see :data:`HOLDER_MODES`) until the block
    ends: its stdin is closed (a normal end), or with ``kill=True`` the process is killed (the OS drops its locks)."""
    assert mode in HOLDER_MODES, mode
    proc = subprocess.Popen([sys.executable, "-c", _HOLDER, str(SOURCE_ROOT), mode, str(root)],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        line = proc.stdout.readline().strip()
        assert line == "READY", (line, proc.stderr.read() if proc.poll() is not None else "")
        yield proc
    finally:
        if kill:
            proc.kill()
        else:
            with contextlib.suppress(OSError):
                proc.stdin.close()
        proc.wait(timeout=30)
        with contextlib.suppress(OSError):
            proc.stdout.close()
            proc.stderr.close()
