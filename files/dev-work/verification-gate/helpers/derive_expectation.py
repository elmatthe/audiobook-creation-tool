"""The candidate's own expectation, derived in isolation from its exact committed source (v0.8.2 Phase 9B-1U, Codex's 9B-1T
finding A1/C1).

The gate runs this file -- one of the files :mod:`helpers.candidate_source` extracted, byte for byte, from the candidate's Git
tree into the gate's own scratch -- and nothing else::

    python -I -S -B -X pycache_prefix=<an empty folder> <extracted>/files/dev-work/verification-gate/helpers/derive_expectation.py
        <runner, relative to the gate's folder>

and reads one JSON line back: ``{"answer": <the runner's derive_expectation()>, "provenance": {...}}``. Before any of the
candidate's code runs, this driver

* refuses every read of bytecode (``.pyc``), so each module is compiled from the source bytes its loader reads here, and
  records each candidate source file read that way with the Git blob id of exactly those bytes (``executed``);
* records, through an audit hook, every file opened and every folder listed (``read`` inside the candidate, with the blob id
  of its bytes; ``outside`` everything else), every top-level import attempted that is neither the standard library's nor
  the candidate's (``third_party``), and every effect a metadata reading never has (``effects``: a process started, a network
  connection, a file written, created, removed or renamed) and every library ``ctypes`` loads (``libraries``);
* reports its isolation flags, its bytecode prefix, its root, its import path and the origin of every module loaded.

It judges none of this itself: the gate holds the report to the manifest it extracted (``candidate_source.report_problems``).
Standard library only. It starts nothing and writes nothing.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import sys
from importlib import _bootstrap_external

#: This file's place in the candidate, and so the candidate's root (the extracted folder).
DRIVER = ("files", "dev-work", "verification-gate", "helpers", "derive_expectation.py")
ROOT = os.path.realpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[os.pardir] * (len(DRIVER) - 1)))
GATE = os.path.join(ROOT, *DRIVER[:3])
_ROOT_KEY = os.path.normcase(ROOT)
#: Audit events a derivation from metadata never raises: a process, the network, a change to a file or folder. (A library
#: loaded through ``ctypes`` is recorded apart, under ``libraries``: the gate accepts a system library named bare.)
EFFECTS = frozenset({
    "subprocess.Popen", "os.system", "os.startfile", "os.spawn", "os.exec", "os.posix_spawn", "os.fork", "os.forkpty",
    "_winapi.CreateProcess", "socket.connect", "socket.bind", "socket.getaddrinfo", "socket.gethostbyname",
    "urllib.Request", "os.mkdir", "os.rmdir", "os.remove", "os.rename", "os.link", "os.symlink", "os.truncate",
    "os.chmod", "os.chown", "os.utime", "shutil.copyfile", "shutil.move", "shutil.rmtree",
    "winreg.CreateKey", "winreg.SetValue", "winreg.DeleteKey"})
_WRITING = set("wax+")
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC

_executed: dict[str, str] = {}
_touched: list[str] = []
_imports: set[str] = set()
_effects: list[str] = []
_libraries: list[str] = []


def _blob(data: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324 - Git's own object id


def _inside(real: str) -> bool:
    key = os.path.normcase(real)
    return key == _ROOT_KEY or key.startswith(_ROOT_KEY.rstrip("\\/") + os.sep)


def _relative(real: str) -> str:
    return os.path.relpath(real, ROOT).replace(os.sep, "/")


_recording = [True]


def _audit(event: str, args: tuple) -> None:
    if not _recording[0]:
        return
    if event == "open":
        path = args[0] if args else None
        if isinstance(path, (str, bytes, os.PathLike)):
            _touched.append(os.path.abspath(os.fsdecode(path)))
            mode, flags = (args[1] if len(args) > 1 else None), (args[2] if len(args) > 2 else None)
            writing = flags & _WRITE_FLAGS if isinstance(flags, int) else isinstance(mode, str) and bool(_WRITING & set(mode))
            if writing:
                _effects.append(f"open for writing: {os.fsdecode(path)}")
    elif event in ("os.listdir", "os.scandir"):
        path = args[0] if args else None
        _touched.append(os.path.abspath(os.fsdecode(path)) if isinstance(path, (str, bytes, os.PathLike)) else os.getcwd())
    elif event == "import":
        if args and isinstance(args[0], str):
            _imports.add(args[0].partition(".")[0])
    elif event == "ctypes.dlopen":
        _libraries.append(os.fsdecode(args[0]) if args and isinstance(args[0], (str, bytes, os.PathLike)) else repr(args)[:200])
    elif event in EFFECTS:
        _effects.append(f"{event}: {repr(args)[:200]}")


_original_get_data = _bootstrap_external.FileLoader.get_data


def _verified_get_data(self, path):
    """Every module loader's one read: no bytecode anywhere; a candidate source is recorded with its blob id."""
    text = os.fsdecode(path)
    if text.endswith((".pyc", ".pyo")):
        raise OSError(f"{text}: bytecode is never read here; every module is compiled from its source")
    data = _original_get_data(self, path)
    real = os.path.realpath(text)
    if _inside(real):
        _executed[_relative(real)] = _blob(data)
    return data


def _origin(module):
    spec = getattr(module, "__spec__", None)
    origin = getattr(spec, "origin", None) if spec is not None else getattr(module, "__file__", None)
    if not isinstance(origin, str) or origin in ("built-in", "frozen"):
        return None
    return os.path.realpath(origin)


def _provenance() -> dict:
    _recording[0] = False  # what is read below to report is this driver's own reading, after the derivation
    read, outside = {}, set()
    for path in list(_touched):
        real = os.path.realpath(path)
        if not _inside(real):
            outside.add(real)
        elif not os.path.isdir(real):
            try:
                with open(real, "rb") as handle:  # noqa: PTH123 - read after the audit hook saw it: inside the candidate only
                    read[_relative(real)] = _blob(handle.read())
            except OSError:
                read[_relative(real)] = None
    modules = {name: _origin(module) for name, module in list(sys.modules.items()) if module is not None}
    stdlib = set(getattr(sys, "stdlib_module_names", ())) | set(sys.builtin_module_names)
    third_party = {}
    for name in sorted(_imports - stdlib):
        origin = modules.get(name)
        if origin is not None and _inside(origin):
            continue  # the candidate's own
        if name not in sys.modules:
            third_party[name] = {"origin": "absent", "version": None}
        else:
            version = getattr(sys.modules[name], "__version__", None)
            third_party[name] = {"origin": origin, "version": version if isinstance(version, str) else None}
    return {
        "flags": {key: getattr(sys.flags, key) for key in ("isolated", "no_site", "dont_write_bytecode",
                                                          "ignore_environment", "safe_path", "no_user_site")},
        "pycache_prefix": sys.pycache_prefix,
        "root": ROOT,
        "base_prefix": os.path.realpath(sys.base_prefix),
        "executed": dict(sorted(_executed.items())),
        "read": dict(sorted(read.items())),
        "outside": sorted(outside),
        "modules": dict(sorted(modules.items())),
        "path": list(sys.path),
        "third_party": third_party,
        "effects": list(_effects),
        "libraries": list(_libraries),
    }


def main(argv: list[str]) -> int:
    """``<runner> [--site <folder>]...``: *runner* relative to the gate's folder; each named site-packages folder (the gate's
    own, named explicitly because ``-S`` processes none) is appended to the import path after the standard library."""
    with open(os.path.abspath(__file__), "rb") as handle:  # noqa: PTH123 - this driver's own bytes, before anything runs
        _executed["/".join(DRIVER)] = _blob(handle.read())
    runner, sites = (argv[0] if argv else ""), argv[1:]
    if not runner.endswith(".py") or "\\" in runner or runner.startswith("/") \
            or any(part in ("", ".", "..") for part in runner.split("/")):
        answer = {"unavailable": f"the runner {runner!r} is not one relative path of the gate's folder"}
    elif len(sites) % 2 or any(flag != "--site" for flag in sites[::2]) \
            or any(not os.path.isabs(site) or not os.path.isdir(site) for site in sites[1::2]):
        answer = {"unavailable": f"the site-packages named {sites!r} are not existing folders given as --site <folder>"}
    else:
        sys.path.extend(sites[1::2])
        runner = os.path.join(GATE, *runner.split("/"))
        sys.addaudithook(_audit)
        _bootstrap_external.FileLoader.get_data = _verified_get_data
        sys.path_importer_cache.clear()
        name = os.path.splitext(os.path.basename(runner))[0]
        try:
            spec = importlib.util.spec_from_file_location(name, runner)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
            answer = module.derive_expectation()
        except BaseException as exc:  # noqa: BLE001 - whatever stops the derivation is its answer: nothing qualifies
            answer = {"unavailable": f"{type(exc).__name__}: {exc}"[:2000]}
    record = {"answer": answer, "provenance": _provenance()}
    sys.stdout.write(json.dumps(record, sort_keys=True, ensure_ascii=True) + "\n")
    sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
