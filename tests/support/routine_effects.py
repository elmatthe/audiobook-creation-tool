"""The routine verification guard for pytest processes (v0.8.2; simplified 2026-11-27, GATE.md).

``conftest.py`` calls :func:`install` before any test module is imported, and the gate starts every pytest stage with the
same environment already applied. The guard is deliberately small:

* **Marker.** ``ACT_VERIFY_CONTEXT=routine`` (``helpers/routine_context.py``) is set in this process's environment, so every
  ordinary child inherits it; the real heavyweight entrypoints check it themselves and refuse.
* **Scrub.** Ambient real-engine opt-ins (``ACT_*_REAL``) and destination overrides never reach a test or a child.
* **In-process refusals** through one audit hook: a non-loopback network connection or lookup, a model library reading a
  weight file outside the session's disposable roots, resolving a native input function outside the gate's input adapter,
  and ``os.startfile``.
* **Declared boundaries.** :func:`require` is called by a test immediately before real heavyweight work. Only a pytest
  session the gate starts grants it: a gate ``full`` run's pytest stage, for the effects its plan declares, and a
  qualification scenario whose policy names ``pytest_nodes``, for that scenario's effects (v0.9.0 D-90-1-R1)
  (:data:`GRANTED_ENV`, set by ``verify.py`` on those stages alone, an agent's deliberate run, GATE.md "Heavyweight
  runs"). The owner-operated admission that granted it before v0.9.0 P01-A is retired. :func:`install` takes the
  grant out of the environment, so it holds for that process alone: no child -- a nested pytest session, a tool, a worker
  -- inherits it (v0.9.0 P01-B). It is captured once, there: a grant variable set later expands nothing in this process,
  and a child this process starts on its own environment while one is set is refused (v0.9.0 P04-B/C-R5-A2).
* **Registered drivers** (v0.9.0 P04-B/C-R5-A, corrected in R5-A2). A granted process declares itself the holder of the
  admissible effects it holds (``routine_context.HOLDER_ENV``); :func:`admit_child` issues one admission for one direct
  child, which the driver's own check claims exclusively, once per token.

A refusal raises :class:`EffectRefused` and is recorded in this process; ``conftest.py`` fails the test that caused one even
if the test caught it, unless the test declared it with :func:`expected_refusals`. Child processes are not intercepted or
accounted: a test asserts its own child's behaviour, and the gate supervises each stage's process tree, deadline and cleanup.
It is accident prevention for cooperating tests, not a sandbox.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import re
import sys
import threading
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
_PY = ".py"
CONTEXT_PATH = REPO_ROOT / "files" / "dev-work" / "verification-gate" / "helpers" / ("routine_context" + _PY)


def _load_context():
    name = "act_gate_routine_context"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, CONTEXT_PATH)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


context = _load_context()
EFFECTS = context.EFFECTS
CONTEXT_ENV, ROOT_ENV, DISPOSABLE_ENV = context.CONTEXT_ENV, context.ROOT_ENV, context.DISPOSABLE_ENV
ROUTINE, REFUSED_EXIT = context.ROUTINE, context.REFUSED_EXIT
#: Set only by the gate on the pytest stage of a ``full`` run: the comma-separated effects its plan's declared nodes need.
GRANTED_ENV = "ACT_VERIFY_GRANTED_EFFECTS"
#: The grant this process was started with. :func:`install` moves it here out of the environment, so nothing this process
#: starts inherits it (v0.9.0 P01-B: an inherited grant reached the declared nodes of a nested or direct pytest session).
#: It is the only grant :func:`admitted` reads (v0.9.0 P04-B/C-R5-A2: the live variable used to be read again each time).
_granted_here: frozenset = frozenset()
#: v0.9.0 P04-B/C-R5-A2: the grant-holder declaration this process published at installation (None: it holds no
#: admissible effect, so it declares nothing and keeps no inherited declaration).
_published_holder: str | None = None
OPT_IN = re.compile(r"^ACT_[A-Z0-9_]*_REAL(_[A-Z0-9_]+)?$")
#: Ambient destination and executable overrides a test must never inherit (v0.8.x P2 and P1A tools).
OVERRIDES = frozenset({"ACT_P2_EVIDENCE", "ACT_XHE_PROOF_APPLE_CAF", "ACT_MAC_FFMPEG"})
#: The files a copied runner in another tree (a synthetic gate fixture) needs beside it to install this same guard.
RUNNER_SUPPORT = ("tests/support/routine_effects" + _PY, "files/dev-work/verification-gate/helpers/routine_context" + _PY)
WEIGHTS = (".pt", ".pth", ".safetensors", ".onnx", ".ckpt", ".gguf")
#: Libraries whose reading of a weight file is model initialization.
MODEL_LIBRARIES = ("torch", "transformers", "huggingface_hub", "safetensors", "onnxruntime", "kokoro",
                   "diffusers", "accelerate", "omnivoice", "spacy", "thinc", "librosa")  # "chatterbox" left in v0.9.0 P01-D
NATIVE_INPUT = frozenset({"SendInput", "keybd_event", "mouse_event", "SetCursorPos", "CGEventPost", "CGEventPostToPid",
                          "CGWarpMouseCursorPosition"})
NATIVE_INPUT_OWNER = "files/dev-work/verification-gate/adapters/windows/native_input" + _PY
LOOPBACK = frozenset({"127.0.0.1", "::1", "localhost", None, ""})


class EffectRefused(PermissionError):
    """A heavyweight effect asked for in routine verification. Refused before the operation; recorded either way."""


_lock = threading.RLock()
_local = threading.local()
_refusals: list[dict] = []
_disposable_roots: list[str] = []
_installed = False


def scrub(environ=None) -> list[str]:
    """Remove ambient real-engine opt-ins and destination/executable overrides. Returns the names removed."""
    environ = os.environ if environ is None else environ
    removed = sorted(name for name in list(environ) if OPT_IN.match(name.upper()) or name.upper() in OVERRIDES)
    for name in removed:
        environ.pop(name, None)
    return removed


def _check(effect: str) -> None:
    if effect not in EFFECTS:
        raise ValueError(f"unknown effect {effect!r}; the vocabulary is {sorted(EFFECTS)}")


def _declared_here(effect: str, node: str) -> bool:
    """Whether the running test's own module declares ``effect`` for this very node in its ``ACT_EFFECTS`` literal (keys
    ``"*"``, the test function's name or its class's name; ``helpers/effects.py``)."""
    path, _, rest = node.partition("::")
    if not path or not rest:
        return False
    names = {"*", *(part.split("[", 1)[0] for part in rest.split("::"))}
    suffix = os.path.normcase("/" + path.replace("\\", "/").lstrip("./")).replace("\\", "/")
    for module in list(sys.modules.values()):
        file = getattr(module, "__file__", None)
        if not file or not _norm(file).replace("\\", "/").endswith(suffix):
            continue
        declared = getattr(module, "ACT_EFFECTS", None)
        if isinstance(declared, dict):
            return any(effect in ((value,) if isinstance(value, str) else tuple(value))
                       for key, value in declared.items() if key in names)
    return False


def admitted(effect: str) -> bool:
    """Whether the current test may perform ``effect`` for real: only inside a pytest session the gate granted it to (a
    ``full`` run's pytest stage whose plan declared it, or a qualification scenario that names its ``pytest_nodes``;
    :data:`GRANTED_ENV`), and only for a test whose own module declares that effect for it in ``ACT_EFFECTS``, node by
    node. Everywhere else False: a routine run never sets the grant, and collection and imports run outside any test."""
    _check(effect)
    node = os.environ.get("PYTEST_CURRENT_TEST", "").rsplit(" (", 1)[0]
    if not node:
        return False
    return effect in _granted_here and _declared_here(effect, node)


def _effects_named(value: str) -> frozenset:
    return frozenset(item.strip() for item in value.split(",") if item.strip())


def require(effect: str, detail: str) -> None:
    """Call immediately before a real heavyweight operation. Refuses (and records the refusal) unless admitted."""
    _check(effect)
    if admitted(effect):
        return
    refuse(effect, detail, origin="declared boundary")


def admit_child(effect: str, program, folder) -> str:
    """v0.9.0 P04-B/C-R5-A (D-R4-7): for a test the gate granted ``effect`` (:func:`require`), a one-time admission for the
    one registered test driver it starts next as its own direct child (``routine_context.ADMISSIBLE_DRIVERS``: the marked
    checkout's own copy only). The grant is never passed on and the routine marker stays: the driver's own check consumes
    the admission once, and everything the driver starts is routine as before. ``folder`` must be one of this session's
    disposable folders (the test's ``tmp_path``). Returns the admission's path, for that driver's own configuration."""
    require(effect, f"a registered driver started as this test's own child ({os.path.basename(os.fspath(program))})")
    role = context.launch_role(os.fspath(program))
    marked = os.environ.get(ROOT_ENV)
    if role is None or role[0] != role[2] or context.ADMISSIBLE_DRIVERS.get(role[0]) != effect or not marked \
            or _norm(program) != _norm(Path(marked) / role[0]):
        refuse(effect, f"{os.fspath(program)} is not a registered driver of this checkout for {effect}", origin="admission")
    if not disposable(folder):
        refuse(effect, "an admission is written only into this session's disposable folders", origin="admission")
    token = os.urandom(16).hex()
    path = Path(folder) / f"{context.ADMISSION_PREFIX}{token}.json"
    record = {"format": context.ADMISSION_FORMAT, "token": token, "entry": role[0], "effect": effect,
              "program": _norm(program), "parent": os.getpid(), "issued": time.time(),
              "node": os.environ.get("PYTEST_CURRENT_TEST", "").rsplit(" (", 1)[0]}
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as out:
        json.dump(record, out)
    return str(path)


def _scopes() -> list:
    if not hasattr(_local, "scopes"):
        _local.scopes = []
    return _local.scopes


def refuse(effect: str, detail: str, *, origin: str):
    scopes = _scopes()
    row = {"effect": effect, "detail": str(detail)[:500], "origin": origin, "pid": os.getpid(),
           "test": os.environ.get("PYTEST_CURRENT_TEST", "collection/session"),
           "expected": bool(scopes) and (not scopes[-1] or effect in scopes[-1])}
    with _lock:
        _refusals.append(row)
    raise EffectRefused(f"refused in routine verification: {effect}: {detail} (runs only in a gate full run or the "
                        f"qualification scenario that names it; GATE.md)")


def refusals() -> list[dict]:
    with _lock:
        return [dict(row) for row in _refusals]


def unexpected() -> list[dict]:
    return [row for row in refusals() if not row.get("expected")]


@contextlib.contextmanager
def expected_refusals(*effects: str):
    """For synthetic negative controls only: refusals of ``effects`` (any effect when none is named) made on this thread
    inside the block are recorded as expected. It grants nothing; the operation is still refused."""
    for effect in effects:
        _check(effect)
    scope = frozenset(effects)
    _scopes().append(scope)
    try:
        yield scope
    finally:
        _scopes().pop()


def _norm(path) -> str:
    return os.path.normcase(os.path.realpath(os.fspath(path)))


def own_disposable(path) -> None:
    """A disposable root of this session (its basetemp): model files there are fixtures, and a synthetic gate fixture tree
    must lie inside one. Exported to children through the environment."""
    folded = _norm(path)
    with _lock:
        if folded not in _disposable_roots:
            _disposable_roots.append(folded)
        value = os.pathsep.join(_disposable_roots)
    os.environ[DISPOSABLE_ENV] = value


def disposable(path) -> bool:
    try:
        folded = _norm(path)
    except (OSError, ValueError, TypeError):
        return False
    with _lock:
        roots = list(_disposable_roots)
    return any(folded == root or folded.startswith(root.rstrip(os.sep) + os.sep) for root in roots)


def _external(event: str, args) -> str | None:
    """The non-loopback network target of a socket audit event, or None."""
    if event == "socket.getaddrinfo":
        host = args[0]
    elif event in ("socket.connect", "socket.sendto", "socket.bind"):
        address = args[1]
        if not isinstance(address, tuple):
            return None  # an AF_UNIX path or an address family the hook cannot judge
        host = address[0] if address else None
    else:
        return None
    if isinstance(host, (bytes, bytearray)):
        host = host.decode("ascii", "replace")
    return None if host in LOOPBACK else str(host)


def _frames_match(predicate) -> bool:
    frame = sys._getframe(2)  # 0 this function, 1 the hook, 2 the frame whose operation raised the audit event
    while frame is not None:
        if predicate(frame.f_code.co_filename):
            return True
        frame = frame.f_back
    return False


def _model_loader(filename: str) -> bool:
    folded = filename.replace("\\", "/").lower()
    return any(f"/site-packages/{library}/" in folded for library in MODEL_LIBRARIES)


#: v0.9.0 P04-B/C-R5-A2: the audit events that start a child, with the position of their environment argument (None: the
#: child always inherits this process's own environment). ``os.posix_spawn`` always names its environment.
_STARTS = {"subprocess.Popen": 3, "os.exec": 2, "os.spawn": 3, "os.system": None, "os.fork": None, "os.forkpty": None}
_AUDITED = frozenset({"open", "ctypes.dlsym", "socket.connect", "socket.getaddrinfo", "socket.sendto", "socket.bind",
                      "os.startfile", *_STARTS})


def _first_effect(value: str, fallback: str) -> str:
    named = sorted(item for item in _effects_named(value) if item in EFFECTS)
    return named[0] if named else fallback


def _inherited_authority(event: str) -> None:
    """Before a child inherits this process's environment: a grant variable present after installation, or a holder
    declaration this process did not publish, never reaches it. Each is taken out (the published declaration put back)
    and the start is refused, so the test that set it fails (fail closed). A child given an environment of its own is the
    test's deliberate choice (GATE.md "Not covered, by design")."""
    stray = os.environ.get(GRANTED_ENV)
    if stray is not None:
        os.environ.pop(GRANTED_ENV, None)
        refuse(_first_effect(stray, "real-app-launch"), f"a grant set after installation ({stray[:80]}) would reach a "
               f"child ({event}); a grant is captured once, at installation, and never inherited", origin=event)
    holder = os.environ.get(context.HOLDER_ENV)
    if holder is not None and holder != _published_holder:
        if _published_holder is None:
            os.environ.pop(context.HOLDER_ENV, None)
        else:
            os.environ[context.HOLDER_ENV] = _published_holder
        refuse(_first_effect(holder.partition(":")[2], "real-app-launch"), f"a grant-holder declaration this process did "
               f"not publish ({holder[:80]}) would reach a child ({event})", origin=event)


def _hook(event: str, args) -> None:
    if event not in _AUDITED:
        return
    if event == "open":
        path = args[0]
        if isinstance(path, str) and path.lower().endswith(WEIGHTS):
            mode = args[1] if len(args) > 1 and isinstance(args[1], str) else "r"
            if not any(flag in mode for flag in "wax+") and not disposable(path) and _frames_match(_model_loader):
                refuse("real-engine", f"a model library reading real weights ({os.path.basename(path)})", origin=event)
    elif event.startswith("socket."):
        target = _external(event, args)
        if target is not None:
            refuse("external-network", f"{event} to {target[:120]}", origin=event)
    elif event == "ctypes.dlsym":
        name = args[1] if len(args) > 1 else None
        owner = os.path.normcase(str(REPO_ROOT / NATIVE_INPUT_OWNER))
        if isinstance(name, str) and name in NATIVE_INPUT and \
                not _frames_match(lambda filename: os.path.normcase(filename) == owner):
            refuse("native-desktop", f"resolving the native input function {name}", origin=event)
    elif event == "os.startfile":
        refuse("native-desktop", f"os.startfile({str(args[0])[:200]!r}) hands a file to the desktop", origin=event)
    else:  # a child is starting (_STARTS)
        at = _STARTS[event]
        if at is None or len(args) <= at or args[at] is None:
            _inherited_authority(event)


def install() -> None:
    """Make this process a routine verification process. Idempotent; called before test modules are imported."""
    global _installed, _granted_here, _published_holder
    scrub()
    if not (os.environ.get(CONTEXT_ENV) == ROUTINE and os.environ.get(ROOT_ENV)):
        os.environ[ROOT_ENV] = os.path.realpath(REPO_ROOT)  # a nested session keeps the outermost marked checkout
    os.environ[CONTEXT_ENV] = ROUTINE
    with _lock:
        if _installed:
            return
        _installed = True
        # This process's own grant, if the gate gave it one; captured once, never passed on to a child.
        _granted_here = _effects_named(os.environ.pop(GRANTED_ENV, ""))
        # v0.9.0 P04-B/C-R5-A2: an inherited holder declaration is never kept; a process granted an admissible effect
        # declares itself its holder, for its own direct children's admissions, and nothing more.
        os.environ.pop(context.HOLDER_ENV, None)
        holdable = sorted(_granted_here & frozenset(context.ADMISSIBLE_DRIVERS.values()))
        if holdable:
            _published_holder = f"{os.getpid()}:{','.join(holdable)}"
            os.environ[context.HOLDER_ENV] = _published_holder
    sys.modules.setdefault("routine_effects", sys.modules.get(__name__))
    sys.addaudithook(_hook)


def in_routine_context(environ=None) -> bool:
    return context.in_routine(environ)


def refuse_under_routine(entry: str, argv=None, *, data_only=frozenset(), origin=None, admission=None) -> None:
    """For a real test driver's ``__main__``: refuse to start inside routine verification, wherever it lies. Data-only
    shapes stay usable; a registered driver may start once on its granted parent's *admission* (:func:`admit_child`).
    Exits ``REFUSED_EXIT``."""
    origin = sys.argv[0] if origin is None else origin
    role = context.launch_role(origin) if origin else None
    context.refuse_under_routine(entry, role[1] if role else "real-app-launch", argv, data_only=data_only, origin=origin,
                                 root=REPO_ROOT, admission=admission)
