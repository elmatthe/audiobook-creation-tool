"""The routine verification marker and the heavyweight entrypoint checks (v0.8.2; simplified 2026-11-27).

This file is the one authority of the marker contract. It lives beside the pytest-side guard that installs it
(``tests/support/routine_effects.py``) so the routine guard needs nothing from the gate folder; the gate, its adapters,
the scaling and qualification programs and the developer tools consult it by path (v0.9.0 P07-A: ``helpers/routine_context.py``
in the gate folder before). Its module name, ``act_gate_routine_context``, is the key every loader shares, so one process holds
one copy; the name is kept.

A routine pytest session (``tests/conftest.py`` through ``tests/support/routine_effects.py``, and the gate's own stage
environment) sets ``ACT_VERIFY_CONTEXT=routine``. Environment variables are inherited, so every ordinary child of that
session carries the marker without any launch interception. The maintained heavyweight roots -- the gate, the acceptance
runner, the qualification scenarios, the scaling programs, the gate's native adapters, the real test drivers -- check the
marker first and refuse (:func:`refuse_under_routine` in their ``__main__``, :func:`check_operation` inside their
callables). The check is in their own bytes, so a copy of a root anywhere refuses exactly as the original does.

The one exception is a **synthetic gate fixture** (:func:`synthetic_fixture`): a disposable tree a test built inside its
session's basetemp and declared in ``act-synthetic-fixture.json``. Its copied ``verify.py`` may orchestrate, and its
acceptance and qualification operations may start the tree's stand-ins; a real runner copied into such a tree still refuses
itself, because its own ``__main__`` check is not exempt.

**Outside routine verification** a heavyweight root or operation runs: an agent started it deliberately (the gate's
``full`` and ``qualification`` modes, or the program itself). The owner-operated heavyweight admission of v0.8.2 Phase 9B-2
was retired in v0.9.0 P01-A (Application-First: agents run verification; the owner does not operate the gate).

This is accident prevention for cooperating tests and agents, not an operating-system sandbox: a test that replaces the
environment of its child, or a program that never checks the marker, is outside it. Standard library only; programs that
must not change their own import path load it by file path.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

CONTEXT_ENV = "ACT_VERIFY_CONTEXT"
#: The checkout the routine session marks (the outermost session's own).
ROOT_ENV = "ACT_VERIFY_ROOT"
#: The routine session's owned disposable roots (its basetemp): a synthetic fixture must lie inside one.
DISPOSABLE_ENV = "ACT_VERIFY_DISPOSABLE"
ROUTINE = "routine"
REFUSED_EXIT = 2
DATA_ONLY = frozenset({"--help", "-h"})
EFFECTS = frozenset({"native-desktop", "real-app-launch", "real-engine", "external-network", "install", "scaling",
                     "release-build"})
SYNTHETIC_DECLARATION = "act-synthetic-fixture.json"
SYNTHETIC_FORMAT = "act-synthetic-fixture/2"
GATE = "files/dev-work/verification-gate/"
#: A Python file name is spelled as a stem plus ``_PY``: the evidence ledger's static closure reads a literal ``"....py"``
#: string as a dependency edge.
_PY = ".py"
ORCHESTRATOR = GATE + "verify" + _PY
#: The stand-in programs a synthetic gate fixture may carry (test fixtures, ``tests/support/routine_recipes/``).
SYNTHETIC_RECIPES = {
    "scripted-acceptance-runner": {"source": "tests/support/routine_recipes/scripted_acceptance_runner" + _PY,
                                   "targets": (GATE + "acceptance_runner" + _PY,), "data": "scripted.json"},
    "scenario-runner": {"source": "tests/support/routine_recipes/scenario_runner" + _PY,
                        "targets": (GATE + "scaling/qualify" + _PY, GATE + "qualification/edge_low_memory" + _PY),
                        "data": "scenario.json"},
    "fake-pytest": {"source": "tests/support/routine_recipes/fake_pytest" + _PY, "targets": None, "data": None},
}
#: Where a classified heavyweight entrypoint lives, relative to any checkout (a key ending in ``/`` covers its folder). Used
#: to name the effect a refusing test driver reports; the static classification is ``verification.json`` ``entrypoints``.
LAUNCH_ROOTS = {
    GATE + "acceptance_runner" + _PY: "native-desktop",
    ORCHESTRATOR: "native-desktop",
    GATE + "qualification/": "real-app-launch",
    GATE + "scaling/": "scaling",
    GATE + "adapters/": "native-desktop",
    # v0.9.0 P04-E: the packager moved here from scripts/shared/; listed before its folder, as the first match wins.
    "files/dev-tools/release" + _PY: "release-build",
    "files/dev-tools/": "real-engine",
    "tests/support/macos_gui_driver" + _PY: "real-app-launch",
    "tests/support/manual_plan3_harness" + _PY: "native-desktop",
    "tests/support/manual_plan6_harness" + _PY: "native-desktop",
    "tests/support/manual_windows_ui_prototype" + _PY: "native-desktop",
    "src/act/__main__.py": "real-app-launch",
    "src/act/app/launcher.py": "real-app-launch",
    "src/act/runtime/bootstrap/": "install",
    "src/act/runtime/stage0/bootstrap_host.ps1": "install",
    "src/act/runtime/stage0/bootstrap_host_macos.sh": "install",
    "src/act/runtime/stage0/bootstrap_host_fallback.cmd": "install",
    "Setup_and_Run-audiobook-creation-tool.bat": "install",
    "Setup_and_Run-audiobook-creation-tool.command": "install",
}
#: v0.9.0 P04-B/C-R5-A (D-R4-7): the registered test drivers a granted pytest node may start as its own direct child, each
#: with the one effect it needs. A gate full run grants a node's declared effects to that pytest process alone (never
#: inherited), while the routine marker reaches every child, so the driver's own check refused it in every route. The
#: granted node now hands that one child a one-time admission (``routine_effects.admit_child``); the marker stays on the
#: driver and on everything it starts.
ADMISSIBLE_DRIVERS = {"tests/support/macos_gui_driver" + _PY: "real-app-launch"}
ADMISSION_FORMAT = "act-child-admission/1"
ADMISSION_PREFIX = "act-admission-"
#: How long an admission waits for its driver to consume it.
ADMISSION_TTL_S = 120.0
#: v0.9.0 P04-B/C-R5-A2: the grant holder's declaration, ``"<pid>:<effect>[,<effect>]"``. A pytest process the gate granted
#: an admissible effect publishes it at installation (``routine_effects.install``), naming itself and only the admissible
#: effects it holds; every other routine process drops an inherited one. A driver is admitted only when its own parent
#: declares itself the holder of the driver's effect. It grants nothing by itself, and it is accident prevention, not
#: authentication: a process that writes this variable for its own child on purpose is outside the guard (GATE.md).
HOLDER_ENV = "ACT_VERIFY_GRANT_HOLDER"
#: v0.9.0 P04-B/C-R5-A2: one admission, one start. The claim is the token's own folder in one canonical place (the
#: session's first disposable root), created exclusively (``mkdir``), so a copy of the record elsewhere is the same
#: admission, and of contenders racing for one token exactly one creates it.
ADMISSION_CLAIMS = "act-admission-claims"
_TOKEN = re.compile(r"[0-9a-f]{32}")


def in_routine(environ=None) -> bool:
    return (os.environ if environ is None else environ).get(CONTEXT_ENV) == ROUTINE


def _norm(path) -> str:
    return os.path.normcase(os.path.realpath(os.fspath(path)))


def _within(path, base) -> bool:
    real, root = _norm(path), _norm(base)
    return real == root or real.startswith(root.rstrip(os.sep) + os.sep)


def launch_role(relative_or_path: str) -> tuple[str, str, str] | None:
    """``(launch root, its effect, the path relative to that checkout)`` when a path names a heavyweight entrypoint of any
    checkout, matched by its trailing path components. None otherwise."""
    text = os.fspath(relative_or_path).replace("\\", "/")
    lowered = "/" + text.lower().lstrip("/")
    for root, effect in LAUNCH_ROOTS.items():
        key = "/" + root.lower()
        if root.endswith("/"):
            at = lowered.rfind(key)
            if at >= 0:
                return root, effect, (root + lowered[at + len(key):]) if lowered[at + len(key):] else root
        elif lowered.endswith(key):
            return root, effect, root
    return None


def data_only_shape(args, data_only=(), anywhere=()) -> bool:
    """Whether the arguments after an entrypoint's script are a data-only invocation: ``--help``/``-h`` as the sole argument,
    a reviewed data-only flag of that entrypoint as the first argument, or an ``anywhere`` flag as a standalone token
    before any standalone ``--`` (v0.9.0 P04-E5: after it argparse reads every token as an ordinary argument)."""
    args = [str(arg) for arg in args]
    if len(args) == 1 and args[0] in DATA_ONLY:
        return True
    if args and args[0] in set(data_only):
        return True
    options = args[:args.index("--")] if "--" in args else args
    return bool(set(anywhere) & set(options))


def synthetic_fixture(root, environ=None) -> dict | None:
    """The declaration of a synthetic gate fixture tree, or None. Valid only inside routine verification, for a tree inside
    the session's disposable roots that neither is nor contains the marked checkout, whose declaration names this tree."""
    environ = os.environ if environ is None else environ
    disposable, marked = environ.get(DISPOSABLE_ENV), environ.get(ROOT_ENV)
    if not in_routine(environ) or not disposable or not marked or not root:
        return None
    try:
        tree = Path(root)
        if not any(_within(tree, part) for part in disposable.split(os.pathsep) if part) or _within(marked, tree):
            return None
        declaration = tree / SYNTHETIC_DECLARATION
        if declaration.is_symlink() or not declaration.is_file():
            return None
        data = json.loads(declaration.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None
    if not isinstance(data, dict) or data.get("format") != SYNTHETIC_FORMAT or _norm(data.get("root", "")) != _norm(tree):
        return None
    return data


def synthetic_host_scenarios(root, known, environ=None) -> frozenset[str]:
    """v0.8.2 Revision 47: the scenarios a valid synthetic gate fixture declares applicable to this host
    (``host_scenarios``), restricted to ``known`` (the frozen Windows set). Its scenario runners are inert reviewed
    recipes, so the declaration lets the tree's inner gate route them on a Mac as its tests intend; it starts nothing
    by itself (the recipe check in :func:`check_operation` still decides what may run). Anything malformed, any name
    outside ``known``, and every tree that is not a valid synthetic fixture inside routine verification: empty."""
    declaration = synthetic_fixture(root, environ)
    names = (declaration or {}).get("host_scenarios")
    if not isinstance(names, list) or not all(isinstance(name, str) for name in names) or not set(names) <= set(known):
        return frozenset()
    return frozenset(names)


def _own_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _guard():
    """The routine guard of this process (tests/support/routine_effects.py) when installed: a refusal inside a pytest process
    is then recorded there and raised as its EffectRefused, so the test that caused it fails even if it caught it."""
    guard = sys.modules.get("routine_effects")
    return guard if guard is not None and getattr(guard, "_installed", False) else None


def _refuse(entry: str, effect: str, detail: str) -> None:
    guard = _guard()
    if guard is not None:
        guard.refuse(effect, f"{entry}: {detail}", origin="entrypoint")
    sys.stderr.write(f"{entry}: refused ({effect}): {detail} inside routine verification (GATE.md)\n")
    sys.stderr.flush()
    raise SystemExit(REFUSED_EXIT)


def parse_holder(value) -> tuple[int, frozenset] | None:
    """``(pid, effects)`` of a well-formed :data:`HOLDER_ENV` value, or None."""
    if not isinstance(value, str):
        return None
    pid, colon, named = value.partition(":")
    if not colon or not (pid.isascii() and pid.isdigit()) or int(pid) <= 0 or ":" in named:
        return None
    effects = named.split(",")
    if not all(item in EFFECTS for item in effects):
        return None
    return int(pid), frozenset(effects)


def _claims_root(disposable: str) -> Path | None:
    first = next((part for part in disposable.split(os.pathsep) if part), None)
    return Path(first) / ADMISSION_CLAIMS if first else None


def admission_problem(origin, effect: str, admission, *, parent: int, environ=None, now: float | None = None) -> str | None:
    """Why *admission* does not admit the driver at *origin* to start (None when it does; ``ADMISSIBLE_DRIVERS``). Only
    inside routine verification, only the marked checkout's own copy of a registered driver of exactly *effect*, only
    when *parent* -- the driver's own parent -- declares itself the holder of *effect* (:data:`HOLDER_ENV`, R5-A2), and
    only with an unexpired, unclaimed admission inside the session's disposable roots that names that driver, that
    effect and that parent as its issuer."""
    environ = os.environ if environ is None else environ
    if not in_routine(environ):
        return "not inside routine verification"
    marked, disposable = environ.get(ROOT_ENV), environ.get(DISPOSABLE_ENV)
    if not marked or not disposable or not admission or not origin:
        return "no marked checkout, disposable root, admission or driver"
    role = launch_role(os.fspath(origin))
    if role is None or role[0] != role[2] or ADMISSIBLE_DRIVERS.get(role[0]) != effect or LAUNCH_ROOTS.get(role[0]) != effect:
        return f"not a registered driver of {effect}"
    program = _norm(origin)
    if program != _norm(Path(marked) / role[0]):
        return "not the marked checkout's own driver"
    if HOLDER_ENV not in environ:
        return "no grant holder declared"
    holder = parse_holder(environ.get(HOLDER_ENV))
    if holder is None:
        return "a malformed grant holder"
    if holder[0] != parent:
        return "the grant holder is not this driver's parent"
    if effect not in holder[1]:
        return f"the grant holder does not hold {effect}"
    path = Path(admission)
    if not (path.name.startswith(ADMISSION_PREFIX) and path.name.endswith(".json")) \
            or not _TOKEN.fullmatch(path.name[len(ADMISSION_PREFIX):-len(".json")]):
        return "not an admission"
    if not any(_within(path, part) for part in disposable.split(os.pathsep) if part):
        return "outside the session's disposable roots"
    try:
        if path.is_symlink() or not path.is_file():
            return "not a regular file (or already used)"
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "unreadable"
    token = path.name[len(ADMISSION_PREFIX):-len(".json")]
    if not isinstance(data, dict) or data.get("format") != ADMISSION_FORMAT or data.get("token") != token \
            or data.get("entry") != role[0] or data.get("effect") != effect or data.get("parent") != parent \
            or not isinstance(data.get("program"), str) or _norm(data["program"]) != program:
        return "issued for another driver, effect or process"
    issued, now = data.get("issued"), time.time() if now is None else now
    if not isinstance(issued, (int, float)) or not issued <= now <= issued + ADMISSION_TTL_S:
        return "expired"
    claims = _claims_root(disposable)
    if claims is None or os.path.lexists(claims / token):
        return "already used"
    return None


def claim_admission(admission, environ=None) -> str | None:
    """Take *admission*'s one use (None when this call took it): create its token's claim folder exclusively in the
    session's canonical claims folder. ``mkdir`` fails with EEXIST for every caller but one (POSIX; NTFS likewise), where
    two simultaneous ``unlink`` calls of one file both report success on APFS (R5-A1). Claims are never removed while
    the session's disposable root lives; past ``ADMISSION_TTL_S`` an admission is expired anyway."""
    environ = os.environ if environ is None else environ
    claims = _claims_root(environ.get(DISPOSABLE_ENV) or "")
    if claims is None:
        return "no disposable root to claim it in"
    token = Path(admission).name[len(ADMISSION_PREFIX):-len(".json")]
    try:
        claims.mkdir(exist_ok=True)
        if claims.is_symlink() or not claims.is_dir():
            return "its claims folder is not a plain folder"
        os.mkdir(claims / token)
    except FileExistsError:
        return "already used"
    except OSError as exc:
        return f"it could not be claimed ({exc.strerror or exc})"
    return None


def refuse_under_routine(entry: str, effect: str, argv=None, *, data_only=frozenset(), anywhere=frozenset(), origin=None,
                         root=None, admission=None) -> None:
    """For a maintained heavyweight root, first thing: refuse to start inside routine verification, wherever the root lies.
    A data-only invocation stays usable; a synthetic fixture's own ``verify.py`` may orchestrate; a registered driver may
    start once on the *admission* its granted parent issued (:func:`admission_problem`), which it consumes here. Exits
    ``REFUSED_EXIT``."""
    if effect not in EFFECTS:
        raise ValueError(f"unknown effect {effect!r}")
    argv = list(sys.argv[1:] if argv is None else argv)
    if not in_routine():
        return
    if data_only_shape(argv, data_only, anywhere):
        return
    origin = os.fspath(origin if origin is not None else (sys.argv[0] if sys.argv else ""))
    if admission is not None:
        problem = admission_problem(origin, effect, admission, parent=os.getppid())
        if problem is None:
            problem = claim_admission(admission)  # one use: the claim, exclusive and the token's own (R5-A2)
        if problem is None:
            try:
                os.unlink(admission)  # tidiness only: the claim, not the file's absence, refuses a second start
            except OSError:
                pass
            os.environ.pop(HOLDER_ENV, None)  # nothing this driver starts is anyone's admitted child
            return
        _refuse(entry, effect, f"its admission does not admit it: {problem}")
    tree = Path(root) if root is not None else _own_root()
    if origin and origin not in ("-c", "-m", "-"):
        try:
            relative = Path(os.path.realpath(origin)).relative_to(Path(os.path.realpath(tree))).as_posix()
        except ValueError:
            relative = None
        if relative == ORCHESTRATOR and synthetic_fixture(tree) is not None:
            return
    _refuse(entry, effect, "a heavyweight verification entrypoint does not start")


def _matches_recipe(tree: Path, declaration: dict, target: str, name: str) -> bool:
    """Verify the fixture program against the marked routine checkout before it can be run."""
    recipe = SYNTHETIC_RECIPES.get(name)
    declared = declaration.get("recipes")
    if not recipe or target not in (recipe["targets"] or ()) or not isinstance(declared, dict) or declared.get(target) != name:
        return False
    candidate = tree / target
    marked = os.environ.get(ROOT_ENV)
    if not marked or not _within(candidate, tree):
        return False
    try:
        if os.path.normcase(os.path.abspath(candidate)) != _norm(candidate):
            return False
        return candidate.read_bytes() == (Path(marked) / recipe["source"]).read_bytes()
    except OSError:
        return False


def check_operation(effect: str, detail: str, *, root=None, stand_in: str | None = None, argv=None,
                    recipe: str | None = None) -> None:
    """At a heavyweight operation inside an imported callable: refuse inside routine verification (PermissionError). In a
    synthetic fixture tree, an operation that starts the tree's stand-in for ``stand_in`` may proceed: whatever it starts
    is that tree's file, and a real runner copied there refuses itself. A call naming a recipe also requires its declared
    target and exact reviewed bytes before launch."""
    if effect not in EFFECTS:
        raise ValueError(f"unknown effect {effect!r}")
    if not in_routine():
        return
    tree = Path(root) if root is not None else _own_root()
    declaration = synthetic_fixture(tree) if stand_in and argv is not None else None
    if declaration is not None:
        started = [os.path.normcase(os.path.abspath(os.fspath(arg))) for arg in argv]
        if os.path.normcase(os.path.abspath(tree / stand_in)) in started:
            if recipe is None or _matches_recipe(tree, declaration, stand_in, recipe):
                return
            detail += ": the runner is not a reviewed synthetic recipe"
    guard = _guard()
    if guard is not None:
        guard.refuse(effect, detail, origin="operation")
    raise PermissionError(f"refused in routine verification: {effect}: {detail}")


def within_disposable(path, environ=None) -> bool:
    """Whether *path* lies inside one of the routine session's own disposable roots (:data:`DISPOSABLE_ENV`, its
    basetemp). False outside routine verification and for a session that declared none."""
    environ = os.environ if environ is None else environ
    roots = [part for part in (environ.get(DISPOSABLE_ENV) or "").split(os.pathsep) if part]
    try:
        return in_routine(environ) and any(_within(path, root) for root in roots)
    except (OSError, ValueError, TypeError):
        return False


def check_disposable_operation(effect: str, detail: str, paths) -> None:
    """v0.9.0 P04-E3: at an imported callable whose heavyweight effect is writing into *paths* (the release packager's
    build and promotion): inside routine verification it may proceed only when every one of *paths* lies inside the
    session's disposable roots -- a test's own fixture output -- and is refused otherwise exactly as
    :func:`check_operation` refuses (recorded by the session's guard, PermissionError). Outside routine verification it
    does nothing."""
    if effect not in EFFECTS:
        raise ValueError(f"unknown effect {effect!r}")
    if not in_routine():
        return
    paths = [os.fspath(path) for path in paths]
    outside = [path for path in paths if not within_disposable(path)]
    if paths and not outside:
        return
    check_operation(effect, f"{detail} (outside the routine session's disposable roots: {', '.join(outside) or 'nothing named'})")
