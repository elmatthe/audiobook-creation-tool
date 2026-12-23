"""Shared pytest setup: make scripts (the import root) importable.

These are behaviour-preservation smoke tests: fast, deterministic, no network
(Edge TTS / Kokoro downloads are never touched). Fixtures that need real media
live in files/test-files/ (gitignored, local-only) and tests that use them skip
when the folder is absent.

They must also leave the machine exactly as they found it — see the autouse
guard at the bottom of this file.
"""

from __future__ import annotations

import hashlib
import os
import re
import stat
import sys
import uuid
from pathlib import Path

import pytest

import routine_effects

# v0.8.2 (simplified 2026-11-27): every pytest process of this repository is a routine verification process. The guard
# sets the routine marker that ordinary children inherit, scrubs real-engine opt-ins and refuses network, real model loads
# and desktop hand-offs in this process (routine_effects.py, GATE.md). Nothing grants a heavyweight effect.
routine_effects.install()

import cache_sandbox  # noqa: E402
import gate_session_probe  # noqa: E402

# Collection can import librosa/Numba before any fixture is entered.
NUMBA_TEST_CACHE = cache_sandbox.install()

# v0.9.0 P04-D: this file is tests/conftest.py (files/tests/conftest.py before), one level below the repository root. The
# helpers it imports above come from tests/support/, which tests/pytest.ini's `pythonpath` puts on sys.path first.
REPO_ROOT = Path(__file__).resolve().parent.parent
SOURCE_ROOT = REPO_ROOT / "src"
for import_root in (REPO_ROOT, SOURCE_ROOT):
    if str(import_root) not in sys.path:
        sys.path.insert(0, str(import_root))
#: v0.9.0 P04-E: the developer tools a test imports by name (``import release``, ``import generate_voice_samples``),
#: which lived in ``scripts/`` (``scripts.shared.release``, ``scripts.tts.generate_voice_samples``) until then. Appended,
#: so a tool's name never shadows the application, a helper or a test module.
DEV_TOOLS = REPO_ROOT / "files" / "dev-tools"
if str(DEV_TOOLS) not in sys.path:
    sys.path.append(str(DEV_TOOLS))


def _unexpected_effects() -> list[str]:
    return [f"{row.get('effect')}: {row.get('detail')}" for row in routine_effects.unexpected()]


#: Phase 1A-1 R2 (M1), for a direct run as for a gate stage: every collected item, what was deselected, what the session kept.
_INVENTORY: dict = {"initial": [], "deselected": [], "problem": None}


def pytest_itemcollected(item):
    _INVENTORY["initial"].append(item.nodeid)


def pytest_deselected(items):
    _INVENTORY["deselected"].extend(item.nodeid for item in items)


@pytest.hookimpl(trylast=True)
def pytest_collection_finish(session):
    """A test that vanished between collection and the run (dropped by a hook, never deselected) leaves a smaller session that
    could pass; it is a failure of the session instead."""
    initial, deselected = _INVENTORY["initial"], _INVENTORY["deselected"]
    kept = [item.nodeid for item in session.items]
    dropped = set(initial) - set(kept) - set(deselected)
    added = (set(kept) | set(deselected)) - set(initial)
    if dropped or added or len(set(initial)) != len(initial):
        _INVENTORY["problem"] = (f"the collection does not reconcile: {len(dropped)} item(s) vanished without being "
                                 f"deselected {sorted(dropped)[:5]}, {len(added)} appeared after collection {sorted(added)[:5]}")


def pytest_sessionfinish(session, exitstatus):
    """A refused heavyweight effect is never a pass -- even when the test that caused it caught the refusal, and even when it
    happened during collection or outside any test. Neither is a collection that does not reconcile."""
    if _INVENTORY["problem"]:
        sys.stderr.write(f"conftest: {_INVENTORY['problem']}\n")
        if session.exitstatus == 0:
            session.exitstatus = pytest.ExitCode.TESTS_FAILED
    if _unexpected_effects() and session.exitstatus == 0:
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


@pytest.fixture(autouse=True)
def _no_refused_heavyweight_effect():
    """Fail the test that caused a refused heavyweight effect, whether or not it caught the refusal (routine_effects.py)."""
    before = len(_unexpected_effects())
    yield
    new = _unexpected_effects()[before:]
    if new:
        pytest.fail("refused heavyweight effect(s) in routine verification: " + "; ".join(new[:3]), pytrace=False)


@pytest.hookimpl(tryfirst=True)
def pytest_sessionstart(session):
    """Before collection: this session's basetemp is its disposable root (fixture model files, synthetic gate trees)."""
    factory = getattr(session.config, "_tmp_path_factory", None)
    if factory is not None:
        routine_effects.own_disposable(factory.getbasetemp())


def pytest_configure(config):
    """Inside a verification-gate stage, keep the session's own record for the gate to reconcile. Inert otherwise.

    The session's guard measures from here: a test module that writes while it is imported has done so before any fixture
    exists, and the redirect of ``act.core.paths`` has not happened yet either. A collect-only run never reaches that guard, so
    it does not pay for the walk.
    """
    gate_session_probe.register(config)
    if not config.getoption("collectonly", False):
        _SESSION_BASELINE.update(_session_snapshot())


# --------------------------------------------------------------------------- #
#  Production-state isolation guard  (PRE-PLAN-6 Phase 1, finding L1)
#
#  A full suite run used to rewrite the developer's REAL
#  ``.venv/.requirements-state.json``: three tests drove ``run_setup`` with every
#  install step stubbed but left ``VENV_DIR`` pointing at the real checkout, so
#  the stamp at the end of setup landed in the real environment. It was harmless
#  only because the fingerprint happened to match — a suite that can write the
#  real stamp can write a FALSE one, which is precisely the invariant the
#  requirements work exists to protect. Importing ``bootstrap`` also created and
#  appended to the real dated setup log, because the shared ``SetupLog`` opened
#  its file at construction.
#
#  Both are fixed at the source. This guard is what stops either from coming
#  back silently.
#
#  It is split by cost, deliberately. The requirements stamp is a single file, so
#  it is checked around every test and a violation names the exact test. The log
#  directory is checked once per session instead: enumerating ~80 entries either
#  side of ~5100 tests is over ten thousand directory scans, and paying that per
#  test measurably slowed the run — enough to push a already-marginal
#  five-second thread-start wait in ``test_job_ui.py`` over its bound. The
#  trade-off is that a log leak is reported for the session rather than
#  attributed to one test; the redirect above makes that the unlikely case.
# --------------------------------------------------------------------------- #
#  PRE-PLAN-6 Phase 6 (row 17) completed the set. Phases 3 to 5 gave the suite
#  three more ways to write production state — an FFmpeg pin, an installed
#  build, and a staging tree — and the guard did not cover any of them. That was
#  not hypothetical: an intermediate Phase-5 run created
#  ``files/runtime-data/ffmpeg-staging/9.0.1`` and nothing in the suite noticed.
#  It was found by hand, afterwards. All three are now guarded, and the absence
#  of the last two is itself the thing being protected, because Phase 7's real
#  acceptance depends on this machine still having no FFmpeg.
# --------------------------------------------------------------------------- #
#  v0.7.0 P04C: the canonical Qwen3 engine, ``.venv/engines/qwen3``. v0.9.0 P01-C
#  removed that engine, but a copy updated from an earlier version (HOME-PC's
#  among them) may still hold it, and an OmniVoice engine an earlier version
#  nested in ``.venv/engines`` too: the owner's data, so every guard below stays.
#
#  Until a real engine is installed there, ``.venv/engines`` does not exist and
#  a full recursive walk of it cost one failed scandir per test. An installed
#  engine is ~44,000 files and ~5.5 GB, and two full walks around each of
#  ~11,000 tests would add hours to a gate. So it is split by cost, like the
#  logs above:
#
#  * Per test (attributed to the test): the ``engines`` folder and the engine's
#    top level as one-level listings (creation, removal, a link, a new or
#    removed top-level folder); ``pyvenv.cfg`` by content hash (the identity
#    ``venv_layout.assess_child`` trusts); ``Scripts`` recursively (the
#    interpreter and the launchers, ~40 flat entries); and ``Lib/site-packages``
#    as a one-level listing -- installing or removing a package adds or removes
#    its folders and ``.dist-info`` there and changes that folder's own mtime.
#  * Once per session: every file under ``.venv/engines`` (path, size, mtime),
#    never following a link or junction. This is what catches an edit to an
#    existing file deep inside a package, or a file added or removed below the
#    top level of ``site-packages``, reported for the run rather than for one
#    test.
#
#  Measured on a synthetic 43,000-file engine: the per-test entries cost a few
#  scandir calls (well under a millisecond); the old recursive walk of
#  ``.venv/engines`` around every test would have cost ~0.3 s per test (about an
#  hour over a gate); the session walk runs twice per run.
#
#  The trade-off, stated so it is not mistaken for more: no package file
#  content is hashed (5.5 GB), so a same-size rewrite deep in a package with
#  its timestamp restored is not seen; and a deep edit is attributed to the
#  session, not to a test. Nothing inside the engine is exempted. The Qwen3
#  lock files are not engine files: they live in ``files/runtime-data/qwen3``,
#  are opened without being written (taking a lock changes no fingerprint),
#  and keep their own guard (``engine.lock``) below.
# --------------------------------------------------------------------------- #
#: The engine's guarded paths fingerprinted as one-level listings, not trees.
_SHALLOW_GUARDED = frozenset({"the real nested Qwen3 engines folder", "the real canonical Qwen3 engine layout",
                              "the real canonical Qwen3 engine packages", "the real independent engine environments",
                              # v0.9.0 P03-C: the env/ folder itself (its projects, tools, environments and the base
                              # repair's transaction folders appear or vanish there) and the engines' folder inside it.
                              "the real env folder", "the real env engine environments"})

#: Trees walked without following links or junctions (an engine must not be able to send the walk elsewhere).
_LINK_SAFE_TREES = frozenset({"the real canonical Qwen3 engine launchers", "the real canonical Qwen3 engine tree",
                              # v0.9.0 P03-C: uv's minor-version link is recorded as a link; the folder it leads to
                              # is walked under its own name.
                              "the real managed interpreter"})


def _canonical_engine_guard(root: Path) -> dict:
    """The guarded paths of a canonical engine under *root* (the real checkout, or a test's synthetic one)."""
    engines = root / ".venv" / "engines"
    engine = engines / "qwen3"
    return {
        "the real nested Qwen3 engines folder": engines,
        "the real canonical Qwen3 engine layout": engine,
        "the real canonical Qwen3 engine marker": engine / "pyvenv.cfg",
        "the real canonical Qwen3 engine launchers": engine / "Scripts",
        "the real canonical Qwen3 engine packages": engine / "Lib" / "site-packages",
        # session-scoped (not in _PER_TEST_GUARDED): the whole tree, once before and once after the run
        "the real canonical Qwen3 engine tree": engines,
    }


_GUARDED_PATHS = {
    "the real requirements stamp": REPO_ROOT / ".venv" / ".requirements-state.json",
    # v0.8.2 Phase 4: the uv environment's receipt (shared/bootstrap.py REQUIREMENTS_STATE_NAME) and the explicit
    # installation-profile choice; a test that wrote either would fake a synced or a developer environment.
    "the real environment receipt": REPO_ROOT / ".venv" / ".act-environment.json",
    "the real installation profile": REPO_ROOT / "files" / "runtime-data" / "environment-profile.json",
    # v0.9.0 P02-B-R2: the base environment's ownership record. A test that wrote it would make this copy claim (or
    # disown) the real .venv; every test reads a scratch one instead (_scratch_ownership_record below).
    "the real base-environment ownership record": REPO_ROOT / "files" / "runtime-data" / "base-environment.json",
    "the real import proof": REPO_ROOT / ".venv" / ".import-proof.json",
    # v0.6.7 audit remediation: the Kokoro dependency proof record (shared/bootstrap.py KOKORO_PROOF_NAME).
    "the real Kokoro proof": REPO_ROOT / ".venv" / ".kokoro-proof.json",
    "the real FFmpeg pin": (REPO_ROOT / "files" / "runtime-data"
                            / "ffmpeg-state.json"),
    "the real installed FFmpeg build": REPO_ROOT / "files" / "bin",
    "the real FFmpeg staging tree": (REPO_ROOT / "files" / "runtime-data"
                                     / "ffmpeg-staging"),
    "the real setup log directory": REPO_ROOT / "files" / "runtime-data" / "logs",
    # v0.7.2 Phase 2 closeout: the session redirects act.core.paths for its own process only, and only once conftest has run. A
    # literal path, a child interpreter or an import-time write goes straight past that, and none of these guards was looking:
    # measured on a disposable checkout, a test that overwrote settings.json either way passed with nothing said.
    "the real settings file": REPO_ROOT / "files" / "runtime-data" / "settings.json",
    # Session-scoped (not in _PER_TEST_GUARDED): the whole tree, measured from pytest_configure.
    "the real runtime data": REPO_ROOT / "files" / "runtime-data",
    # v0.9.0 P03-B: the app's managed tools left runtime-data for env/, and with it the tree above. Session-scoped,
    # whole trees: the pinned uv with its scratch and confined home, and uv's package cache with ACT's archive mirror.
    "the real managed uv": REPO_ROOT / "env" / "uv",
    "the real package cache and archive mirror": REPO_ROOT / "env" / "cache",
    # v0.9.0 P03-C: the managed interpreter, whole tree, session-scoped, with the same narrow excusal of its own
    # standard library's first-import bytecode (_env_python_ignore); anything else in it -- the interpreter, a DLL, a
    # link, site-packages, a foreign-tag or source-less .pyc -- counts.
    "the real managed interpreter": REPO_ROOT / "env" / "python",
    # v0.9.0 P03-C: the generated environments moved into env/ (shared/env_paths.py). Per test: env/ itself as a
    # one-level listing (an environment, an engines folder, a reservation, an aside or a discard made or removed in the
    # real checkout changes it), the base environment's marker and the files the bootstrap writes into it, and the
    # engines' folder and markers. The places earlier versions used (.venv, .venv-engines at the top) keep their
    # guards above and below: they are the owner's, and nothing of this version may touch them either.
    "the real env folder": REPO_ROOT / "env",
    "the real base environment marker": REPO_ROOT / "env" / ".venv" / "pyvenv.cfg",
    "the real base environment requirements stamp": REPO_ROOT / "env" / ".venv" / ".requirements-state.json",
    "the real base environment receipt": REPO_ROOT / "env" / ".venv" / ".act-environment.json",
    "the real base environment import proof": REPO_ROOT / "env" / ".venv" / ".import-proof.json",
    "the real base environment Kokoro proof": REPO_ROOT / "env" / ".venv" / ".kokoro-proof.json",
    "the real env engine environments": REPO_ROOT / "env" / ".venv-engines",
    "the real env Kokoro environment marker": REPO_ROOT / "env" / ".venv-engines" / "kokoro" / "pyvenv.cfg",
    "the real env Kokoro environment receipt": (REPO_ROOT / "env" / ".venv-engines" / "kokoro"
                                                / ".act-environment.json"),
    "the real env OmniVoice environment marker": REPO_ROOT / "env" / ".venv-engines" / "omnivoice" / "pyvenv.cfg",
    "the real env OmniVoice environment receipt": (REPO_ROOT / "env" / ".venv-engines" / "omnivoice"
                                                   / ".act-environment.json"),
    # v0.6.7 CP6: the Qwen3 voices kept an isolated environment, verified model snapshots, an install record and
    # per-run job folders. v0.9.0 P01-C removed the engine, but what an earlier version left on this machine is the
    # owner's data and stays guarded: a test that writes any of it would change that data, so each is fingerprinted. The environment is guarded through its one small marker file,
    # not its ~25,000-file tree, and the model folder holds only a couple of dozen files.
    "the real Qwen3 environment marker": REPO_ROOT / ".venv-qwen3" / "pyvenv.cfg",
    # pip writes a launcher into Scripts for most packages it installs, so this ~40-entry folder notices a package
    # change that the marker file alone cannot.
    "the real Qwen3 environment launchers": REPO_ROOT / ".venv-qwen3" / "Scripts",
    # v0.7.0 P04C: the canonical engine at .venv/engines/qwen3 -- see _canonical_engine_guard below.
    **_canonical_engine_guard(REPO_ROOT),
    # v0.8.2 Phase 5A: the independent engine environments beside .venv (approved A1), where every new Qwen3 install
    # goes. A test that created, synced, receipted or retired the real one would fake an installation (or lose one).
    "the real independent engine environments": REPO_ROOT / ".venv-engines",
    "the real Qwen3 engine environment marker": REPO_ROOT / ".venv-engines" / "qwen3" / "pyvenv.cfg",
    "the real Qwen3 engine environment receipt": REPO_ROOT / ".venv-engines" / "qwen3" / ".act-environment.json",
    # v0.8.2 Phase 5B: the OmniVoice engine moves beside .venv the same way; its install receipt is in runtime data.
    "the real OmniVoice engine environment marker": REPO_ROOT / ".venv-engines" / "omnivoice" / "pyvenv.cfg",
    "the real OmniVoice engine environment receipt": (REPO_ROOT / ".venv-engines" / "omnivoice"
                                                      / ".act-environment.json"),
    "the real OmniVoice install receipt": REPO_ROOT / "files" / "runtime-data" / "omnivoice" / "uv-engine-receipt.json",
    "the real Qwen3 install record": (REPO_ROOT / "files" / "runtime-data" / "qwen3"
                                      / "state.json"),
    # v0.7.0 P04C Stage 2: a repair or setup now always takes the engine lease. Locking an existing lock file changes
    # nothing a fingerprint sees, but on a machine whose engine has never run this file does not exist, so a test that
    # leases the real runtime folder (instead of its own) is caught here. (Since v0.9.0 P01-C nothing takes this Qwen3
    # lock; the common setup.lock in the same folder is guarded with the whole runtime data.)
    "the real Qwen3 engine lock": REPO_ROOT / "files" / "runtime-data" / "qwen3" / "engine.lock",
    "the real Qwen3 local transcripts": (REPO_ROOT / "files" / "runtime-data" / "qwen3"
                                         / "transcripts.json"),
    # v0.7.0 P03D: a developer's choice to narrate a clone with a local transcript.
    "the real Qwen3 transcript selection": (REPO_ROOT / "files" / "runtime-data" / "qwen3"
                                            / "transcript-selection.json"),
    "the real Qwen3 model folder": (REPO_ROOT / "files" / "runtime-data" / "models"
                                    / "qwen3-tts"),
    "the real Qwen3 job folder": (REPO_ROOT / "files" / "runtime-data" / "qwen3"
                                  / "jobs"),
    "the real Qwen3 failure record": (REPO_ROOT / "files" / "runtime-data" / "qwen3"
                                      / "last-failure.txt"),
}
#  Everything except the log directory and the canonical Qwen3 engine's full
#  tree (see the note above ``_canonical_engine_guard``) is checked around every
#  test, so a violation names the test that caused it. That is affordable because
#  each is either one small file, a short one-level listing, or — for the two
#  FFmpeg trees — a path that does not
#  exist on a machine in the preserved condition, which costs a single failed
#  stat. The log directory keeps its session-scoped check: ~80 entries either
#  side of ~5500 tests is over ten thousand scans, and paying that per test is
#  what previously perturbed the suite's timing enough to trip a bounded thread
#  wait in test_job_ui.py.
_PER_TEST_GUARDED = ("the real requirements stamp", "the real environment receipt", "the real installation profile",
                     "the real base-environment ownership record",
                     "the real import proof", "the real Kokoro proof",
                     "the real FFmpeg pin", "the real installed FFmpeg build",
                     "the real FFmpeg staging tree", "the real settings file",
                     "the real Qwen3 environment marker", "the real Qwen3 environment launchers",
                     "the real nested Qwen3 engines folder", "the real canonical Qwen3 engine layout",
                     "the real canonical Qwen3 engine marker", "the real canonical Qwen3 engine launchers",
                     "the real canonical Qwen3 engine packages",
                     "the real independent engine environments", "the real Qwen3 engine environment marker",
                     "the real Qwen3 engine environment receipt", "the real OmniVoice engine environment marker",
                     "the real OmniVoice engine environment receipt", "the real OmniVoice install receipt",
                     "the real Qwen3 install record", "the real Qwen3 engine lock",
                     "the real Qwen3 local transcripts", "the real Qwen3 transcript selection",
                     "the real Qwen3 model folder",
                     "the real Qwen3 job folder", "the real Qwen3 failure record",
                     # v0.9.0 P03-C (the managed interpreter's whole tree is session-scoped)
                     "the real env folder", "the real base environment marker",
                     "the real base environment requirements stamp", "the real base environment receipt",
                     "the real base environment import proof", "the real base environment Kokoro proof",
                     "the real env engine environments", "the real env Kokoro environment marker",
                     "the real env Kokoro environment receipt", "the real env OmniVoice environment marker",
                     "the real env OmniVoice environment receipt")


# Captured at import, before any test can monkeypatch them. The guard has to
# observe the real filesystem: a test that fakes ``os.scandir`` to prove some
# walk tolerates a vanishing file must not also fake what the guard sees.
_REAL_SCANDIR = os.scandir
_REAL_STAT = os.stat


_BYTECODE_NAME = re.compile(r"(?P<module>[^./]+)\.(?P<tag>[a-z]+-\d+)(?:\.opt-[12])?\.pyc")
_PYTHON_DLL = re.compile(r"python3(\d+)\.dll")
#: v0.8.2 Phase 4: uv's managed interpreter, below runtime-data (``shared/uv_runner.py`` ``WINDOWS.python_key``; a test
#: in test_suite_isolation.py holds the two together). Its standard library is excused exactly like the legacy one.
#: (v0.9.0 P03-B moved the app's managed interpreter to env/python; a developer environment built before then still
#: runs the tests on this one, so its first-import bytecode stays excused here. The app never uses it.)
_MANAGED_PYTHON_PARTS = ("uv", "python", "cpython-3.12.15-windows-x86_64-none")
#: uv's minor-version junction beside it (``WINDOWS.python_minor_key``), which points at that same folder. The walk follows
#: links, so the same first-import bytecode is also seen through it (found by the Phase 4 focused run).
_MANAGED_MINOR_LINK_PARTS = ("uv", "python", "cpython-3.12-windows-x86_64-none")
#: v0.8.2 Phase 4 macOS acceptance: the same two names on Apple Silicon (``MACOS.python_key`` / ``python_minor_key``).
#: The Windows-only names left a Mac checkout whose dev ``.venv`` is uv's failing the session guard on the managed
#: interpreter's own first-import stdlib bytecode (found natively from a new uv dev environment on HOME-MacOS).
_MANAGED_PYTHON_PARTS_MACOS = ("uv", "python", "cpython-3.12.15-macos-aarch64-none")
_MANAGED_MINOR_LINK_PARTS_MACOS = ("uv", "python", "cpython-3.12-macos-aarch64-none")
#: The standard-library folders whose first-import bytecode is excused: the legacy ``python/Lib`` (v0.7.0 to v0.8.1,
#: still the base of engines built on it) and the managed interpreter's ``Lib``, by its own name and through uv's link;
#: on macOS the managed interpreter's ``lib/python3.12``, likewise.
_STDLIB_PREFIXES = (("python", "Lib"), (*_MANAGED_PYTHON_PARTS, "Lib"), (*_MANAGED_MINOR_LINK_PARTS, "Lib"),
                    (*_MANAGED_PYTHON_PARTS_MACOS, "lib", "python3.12"),
                    (*_MANAGED_MINOR_LINK_PARTS_MACOS, "lib", "python3.12"))
#: v0.9.0 P03-C: the same managed interpreter where the app keeps it since P03-B, ``env/python/<key>`` (uv's Python
#: install folder: the versioned folder and uv's minor-version link, on each platform). Below ``env/python`` only these
#: standard-library folders are excused, by exactly the rules above; nothing else there is.
_ENV_PYTHON_FOLDERS = (_MANAGED_PYTHON_PARTS[-1:], _MANAGED_PYTHON_PARTS_MACOS[-1:])
_ENV_PYTHON_STDLIB_PREFIXES = ((*_MANAGED_PYTHON_PARTS[-1:], "Lib"), (*_MANAGED_MINOR_LINK_PARTS[-1:], "Lib"),
                               (*_MANAGED_PYTHON_PARTS_MACOS[-1:], "lib", "python3.12"),
                               (*_MANAGED_MINOR_LINK_PARTS_MACOS[-1:], "lib", "python3.12"))
#: The macOS interpreter names its cache tag in its shared library (``lib/libpython3.12.dylib``), Windows in its DLL.
_PYTHON_DYLIB = re.compile(r"libpython3\.(\d+)\.dylib")


def _bundled_cache_tag(root: Path, folders=None):
    """The interpreter cache tag of the bundled Python under *root* (``cpython-312`` for ``python312.dll``), or ``None``.

    Read from the bundled interpreter's own DLL name, not from the interpreter running the tests, so a test Python of
    another version cannot make the wrong cache look right. No DLL means no tag, and then nothing is excused. v0.8.2
    Phase 4: both of the copy's own interpreter folders (legacy and managed) are read; each one present must hold
    exactly one DLL, and they must agree, or nothing is excused. macOS (Phase 4 macOS acceptance): an interpreter folder
    names its tag by ``lib/libpython3.N.dylib`` instead; the macOS managed folder is read too, under the same rules.
    """
    tags: set = set()
    if folders is None:  # runtime-data's: the legacy interpreter and the managed one of v0.8.2 Phase 4 to v0.9.0 P03-B
        folders = (("python",), _MANAGED_PYTHON_PARTS, _MANAGED_PYTHON_PARTS_MACOS)
    for folder in (Path(root).joinpath(*parts) for parts in folders):
        found: list = []
        present = False
        for place, pattern in ((folder, _PYTHON_DLL), (folder / "lib", _PYTHON_DYLIB)):
            try:
                with _REAL_SCANDIR(place) as entries:
                    present = present or place == folder
                    found += [match.group(1) for entry in entries if entry.is_file()
                              for match in [pattern.fullmatch(entry.name)] if match]
            except OSError:
                continue
        if not present:
            continue
        if len(found) != 1:
            return None
        tags.add(found[0])
    return f"cpython-3{tags.pop()}" if len(tags) == 1 else None


def _bundled_python_bytecode(relative: str, entry=None, *, root=None, tag=None, prefixes=_STDLIB_PREFIXES) -> bool:
    """True only for what the bundled Python's own first import of its standard library adds, inside runtime-data.

    ``relative`` is a path below the runtime-data folder, ``/``-separated; ``entry`` is its ``os.DirEntry``; ``tag`` is
    the bundled interpreter's cache tag (:func:`_bundled_cache_tag`) and ``root`` the runtime-data folder. Two things
    qualify, both below ``python/Lib/`` or (v0.8.2 Phase 4) the managed interpreter's ``uv/python/<key>/Lib/``
    (:data:`_STDLIB_PREFIXES`), never below a ``site-packages`` folder (compared by path component, case-insensitively)
    and never through a link:

    * a ``__pycache__`` folder that is not itself inside another ``__pycache__`` (it is not recorded, but the walk still
      descends, so whatever else is in it registers; a nested ``__pycache__`` is recorded);
    * a regular file in it named ``<module>.<tag>[.opt-1|.opt-2].pyc`` with exactly the bundled interpreter's *tag*,
      whose source ``<module>.py`` sits beside the cache folder (a cache without its source is unexplained).

    v0.8.1 Checkpoint F1 excused the first real ``spawn``'s ``multiprocessing.heap`` and ``popen_spawn_win32``;
    reviews M3 and R2 narrowed it from the whole folder to these entries. Everything else (any other file, a foreign-tag
    or source-less ``.pyc``, a link, the interpreter, ``Scripts``, a ``__pycache__`` elsewhere) still counts.
    """
    parts = relative.rstrip("/").split("/")
    prefix = next((p for p in prefixes if tuple(parts[:len(p)]) == p), None)
    if prefix is None or len(parts) < len(prefix) + 1 or entry is None or _is_link(entry):
        return False
    if any(part.casefold() == "site-packages" for part in parts[len(prefix):]):
        return False  # third-party code (pip and friends) is not the standard library, whatever its case or depth
    if entry.is_dir(follow_symlinks=False):
        return parts[-1] == "__pycache__" and "__pycache__" not in parts[:-1]
    match = _BYTECODE_NAME.fullmatch(parts[-1])
    if (not entry.is_file(follow_symlinks=False) or match is None or tag is None or root is None
            or match.group("tag") != tag or len(parts) < len(prefix) + 2 or parts[-2] != "__pycache__"
            or "__pycache__" in parts[:-2]):
        return False
    source = Path(root).joinpath(*parts[:-2], match.group("module") + ".py")
    try:
        return stat.S_ISREG(_REAL_STAT(source, follow_symlinks=False).st_mode)
    except OSError:
        return False


def _fingerprint(path: Path, *, follow_links: bool = True, ignore=None):
    """(size, mtime_ns, sha256) for a file, or the metadata equivalent for a directory.

    A missing path fingerprints as ``None``, so a machine with no ``.venv`` and a
    machine with one are both handled without special-casing.

    **The single-file case hashes the content.** Size and timestamp alone would
    miss a same-size edit whose mtime was restored — a stamp rewritten with a
    different ``requirements_sha256`` is exactly that shape, and it is the
    falsification this guard exists to catch. The file is a few hundred bytes and
    the guard reads it twice per test, so the hash is free in practice.

    **The directory case deliberately does not hash.** It covers the real logs
    directory, whose ~80 entries are checked once per session; hashing a growing
    log tree around every test would be expensive for no gain, since a log that
    is written at all has changed size or timestamp.

    **It does recurse, and that matters.** ``files/bin`` holds a versioned
    layout — ``ffmpeg/<version>/bin/ffmpeg.exe`` — so a single-level listing
    would let a whole installed build appear three directories down behind an
    unchanged top level. The same is true of the staging tree. Recursion is what
    makes "this path is absent" a claim about the tree rather than about its
    root, and absence is precisely what Phase 7 needs preserved.

    ``os.scandir`` rather than ``Path.iterdir`` + ``Path.stat``: on Windows
    scandir carries size and timestamps back from the directory enumeration
    itself instead of paying a separate stat syscall per entry.

    ``follow_links=False`` (the engine trees) records a link or junction inside
    the tree as an entry of its own and does not descend into it.
    """
    try:
        return tuple(sorted(_walk(path, "", follow_links=follow_links, ignore=ignore)))
    except NotADirectoryError:
        pass
    except OSError:
        return None
    try:
        stat = _REAL_STAT(path)
        with open(path, "rb") as handle:
            digest = hashlib.sha256(handle.read()).hexdigest()
        return (stat.st_size, stat.st_mtime_ns, digest)
    except OSError:
        return None


def _walk(directory: Path, prefix: str, *, follow_links: bool = True, ignore=None):
    """Every file under ``directory``, recursively, as (relpath, size, mtime).

    Raises ``NotADirectoryError`` for a file so :func:`_fingerprint` can fall
    through to its content-hashing branch, and ``OSError`` for a missing path so
    absence fingerprints as ``None``.
    """
    with _REAL_SCANDIR(directory) as entries:
        for entry in entries:
            name = f"{prefix}{entry.name}"
            ignored = ignore is not None and ignore(name, entry)
            if ignored and not entry.is_dir(follow_symlinks=False):
                continue
            if not follow_links and _is_link(entry):
                yield (name + "@", -2, -2)
            elif entry.is_dir():
                # A directory that exists but is empty still has to register,
                # or an emptied tree would look identical to an absent one.
                # An *ignored* directory is not recorded but is still walked: only
                # its excused files are skipped, anything else in it registers.
                if not ignored:
                    yield (name + "/", -1, -1)
                yield from _walk(Path(entry.path), name + "/", follow_links=follow_links, ignore=ignore)
            elif entry.is_file():
                info = entry.stat()
                yield (name, info.st_size, info.st_mtime_ns)


def _is_link(entry) -> bool:
    return entry.is_symlink() or bool(getattr(entry, "is_junction", lambda: False)())


def _listing(path: Path):
    """A one-level fingerprint of a directory: its own mtime and each entry's name and kind, without descending.

    The directory's own mtime is read with a real ``stat`` of the directory, which changes whenever an entry is created,
    removed or renamed in it. Entry timestamps are deliberately not used: on NTFS the copy a directory listing carries
    for a child folder lags behind the folder itself, so it can differ between two snapshots with nothing changed (a
    false alarm measured while writing this guard). A file where a folder is expected falls through to
    :func:`_fingerprint`; a missing path is ``None``.
    """
    try:
        with _REAL_SCANDIR(path) as entries:
            rows = tuple(sorted((entry.name, "link" if _is_link(entry) else "dir" if entry.is_dir() else "file")
                                for entry in entries))
        return (_REAL_STAT(path).st_mtime_ns, rows)
    except NotADirectoryError:
        return ("not a directory", _fingerprint(path))
    except OSError:
        return None


def _runtime_data_ignore(root: Path):
    tag = _bundled_cache_tag(root)
    return lambda relative, entry: _bundled_python_bytecode(relative, entry, root=root, tag=tag)


def _env_python_ignore(root: Path):
    """v0.9.0 P03-C: :func:`_runtime_data_ignore` for ``env/python`` -- the managed interpreter's own first-import
    standard-library bytecode, by its own cache tag, and nothing else."""
    tag = _bundled_cache_tag(root, _ENV_PYTHON_FOLDERS)
    return lambda relative, entry: _bundled_python_bytecode(relative, entry, root=root, tag=tag,
                                                            prefixes=_ENV_PYTHON_STDLIB_PREFIXES)


#: The guarded trees whose interpreter's own standard-library bytecode is excused, and how.
_BYTECODE_EXCUSED = {"the real runtime data": _runtime_data_ignore, "the real managed interpreter": _env_python_ignore}


def _fingerprint_named(name: str, path: Path):
    """The fingerprint the guard uses for the guarded path called *name*."""
    if name in _SHALLOW_GUARDED:
        return _listing(path)
    excused = _BYTECODE_EXCUSED.get(name)
    return _fingerprint(path, follow_links=name not in _LINK_SAFE_TREES,
                        ignore=excused(path) if excused is not None else None)


def _snapshot(paths: dict, names) -> dict:
    """``{name: fingerprint}`` for the named entries of *paths*."""
    return {name: _fingerprint_named(name, paths[name]) for name in names}


@pytest.fixture
def pinned_ffmpeg(monkeypatch, tmp_path):
    """A sandbox ffmpeg + ffprobe pair, proved and pinned. Returns its directory.

    PRE-PLAN-6 Phase 4 closed the runtime trust boundary: ``ffmpeg_cmd()`` and
    ``ffprobe_cmd()`` now resolve **only** the pinned pair and raise otherwise,
    instead of falling back to the bare names. That is the point of the change —
    a command line can no longer escape the health authority — but it means a
    test that merely *builds* a command now needs a pinned pair to build it from.

    So this models the real contract rather than weakening production for old
    fixtures: real files, a real ``establish`` call, a stub runner standing in
    for execution, and every state path inside ``tmp_path``.
    """
    from act.media.ffmpeg import health as ffmpeg_health, utils as ffmpeg_utils

    resources = tmp_path / "ffmpeg-state"
    resources.mkdir(parents=True, exist_ok=True)
    directory = tmp_path / "ffmpeg-bin"
    directory.mkdir(parents=True, exist_ok=True)
    for name in ("ffmpeg", "ffprobe"):
        (directory / f"{name}{ffmpeg_health.EXE}").write_text(
            "sandbox binary", encoding="utf-8")

    monkeypatch.setattr(ffmpeg_health, "RESOURCES_DIR", resources)
    # The app's own folder (v0.8.x P1A): a Mac pins FFmpeg only from there (D3), and the pair pinned is the same one
    # PATH discovery found before, on every platform.
    monkeypatch.setattr(ffmpeg_health, "BIN_DIR", directory)
    monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs", lambda: [])
    monkeypatch.setattr(ffmpeg_health, "_brew_dirs", lambda: [])
    monkeypatch.setenv("PATH", str(directory))

    proven = ffmpeg_health.establish(runner=lambda exe: (True, "ffmpeg version 9.0.1"))
    assert proven is not None, "the sandbox pair should have pinned"
    ffmpeg_utils.refresh()
    yield directory
    ffmpeg_utils.refresh()


# --------------------------------------------------------------------------- #
#  pydub's configuration is process-wide  (PRE-PLAN-6 Phase 7)
# --------------------------------------------------------------------------- #

#: The three ``AudioSegment`` class attributes ``configure_pydub()`` writes.
_PYDUB_ATTRIBUTES = ("converter", "ffmpeg", "ffprobe")

#: Sentinel for "this attribute did not exist", which is different from "it was
#: None" and must round-trip as its own answer.
_ABSENT = object()

#: pydub's import-time configuration, captured the first time it is seen. Used
#: only for a test that is itself the first thing to import pydub: there is no
#: per-test "before" to go back to in that case, and leaving the test's own
#: answer installed is the thing this guard exists to prevent.
_PYDUB_BASELINE: dict | None = None


def _pydub_modules():
    """``(audio_segment, utils)`` for the real pydub, or ``None``.

    ``None`` covers both "not imported yet" and "some fixture injected a
    stand-in", the same way ``tk_gate._live_types`` tolerates a fake ``tkinter``.
    A stand-in has nothing process-wide to restore.
    """
    segment = sys.modules.get("pydub.audio_segment")
    utils = sys.modules.get("pydub.utils")
    if segment is None or utils is None:
        return None
    if not hasattr(segment, "AudioSegment") or not hasattr(utils, "get_prober_name"):
        return None
    return segment, utils


def _pydub_snapshot() -> dict | None:
    """The four process-wide settings, plus the modules they were read from.

    The module objects travel with the values so a restore always writes back to
    the same objects it read: a test that swaps a stand-in into ``sys.modules``
    must not redirect the restore onto the stand-in it is about to discard.
    """
    modules = _pydub_modules()
    if modules is None:
        return None
    segment, utils = modules
    state = {"segment": segment, "utils": utils,
             "get_prober_name": utils.get_prober_name}
    for name in _PYDUB_ATTRIBUTES:
        state[name] = getattr(segment.AudioSegment, name, _ABSENT)
    return state


def _pydub_restore(state: dict) -> None:
    segment, utils = state["segment"], state["utils"]
    for name in _PYDUB_ATTRIBUTES:
        value = state[name]
        if value is _ABSENT:
            # Absence is a value here, not a gap: ``ffprobe`` does not exist on
            # a freshly imported AudioSegment -- configure_pydub() creates it --
            # so restoring by assignment alone would leave the attribute behind
            # and quietly change what a later test sees.
            if hasattr(segment.AudioSegment, name):
                delattr(segment.AudioSegment, name)
        else:
            setattr(segment.AudioSegment, name, value)
    utils.get_prober_name = state["get_prober_name"]


@pytest.fixture(scope="session", autouse=True)
def _pydub_baseline():
    """Record pydub's own import-time configuration once, before any test runs.

    Without this there is a hole exactly one test wide: the first test to import
    pydub is also the first that can configure it, so the per-test guard below
    would have no "before" to return to and would have to leave that test's
    answer installed -- which, if it is a sandbox path, is the whole defect.
    Importing pydub here is not a cost the suite avoids anyway; it is a declared
    dependency that most of these tests reach eventually.
    """
    global _PYDUB_BASELINE
    try:
        import pydub.audio_segment  # noqa: F401
        import pydub.utils  # noqa: F401
    except Exception:  # pragma: no cover - pydub absent is not this file's problem
        return
    if _PYDUB_BASELINE is None:
        _PYDUB_BASELINE = _pydub_snapshot()


@pytest.fixture(autouse=True)
def _restore_pydub_configuration():
    """No test may leave its own ffmpeg paths installed in pydub.

    ``ffmpeg_utils.configure_pydub()`` writes absolute paths into
    ``pydub.AudioSegment`` and rebinds ``pydub.utils.get_prober_name``. Those are
    **module globals of a third-party package** — nothing pytest knows how to
    undo, and nothing ``monkeypatch`` ever patched. So a test that pins a sandbox
    pair and then configures pydub leaves those globals pointing inside its own
    ``tmp_path``, which pytest deletes moments later.

    ``refresh()`` does not close this. It clears ``ffmpeg_utils``' own caches and
    lowers ``_pydub_configured``, and rewriting pydub is deliberately the *next*
    ``configure_pydub()`` call's job — but a consumer like ``kokoro_synth`` never
    makes one. It calls ``AudioSegment.export`` and inherits whatever is there.

    That is precisely how Phase 7 found two ``test_kokoro_timing_wiring`` tests
    trying to spawn a deleted temporary directory. It was invisible for as long
    as this machine had no FFmpeg, because those tests were failing earlier for a
    different reason; consuming the missing-FFmpeg condition is what exposed it.

    Restoring rather than clearing is the point: the next test observes exactly
    the configuration that existed before this one ran, whatever that was.
    """
    global _PYDUB_BASELINE
    before = _pydub_snapshot()
    if before is not None and _PYDUB_BASELINE is None:
        _PYDUB_BASELINE = before
    yield
    after = _pydub_snapshot()
    if after is None:
        return
    # ``before`` when this test inherited a configuration; the session baseline
    # when this test is the one that first imported pydub.
    target = before if before is not None else _PYDUB_BASELINE
    if target is None or after == target:
        return
    _pydub_restore(target)
    # The paths pydub holds and the pair ffmpeg_utils would hand out next must
    # agree; refresh() is the supported way to say "resolve again from scratch".
    from act.media.ffmpeg import utils as ffmpeg_utils

    ffmpeg_utils.refresh()


@pytest.fixture(autouse=True)
def _no_real_provisioning(monkeypatch):
    """No test may install a real package or download the real FFmpeg archive.

    PRE-PLAN-6 Phase 5 wires provisioning into the *normal launch*, which means
    the orchestration a test drives can now reach ``winget install`` and the
    ~251 MB Gyan download. Before this phase those calls sat behind a function
    every relevant test happened to monkeypatch; that is not a guarantee, it is
    a coincidence, and the cost of the coincidence failing is a real install on
    the developer's machine — which would also destroy the preserved
    no-FFmpeg condition Phase 7's acceptance depends on.

    So the two seams are closed here instead of hoped about. A test that wants
    a route exercised stubs it itself, and a function-scoped patch wins over
    this one; a test that reaches either seam *without* stubbing gets a clear
    failure naming the call rather than a package manager doing real work.

    ``urllib.request.urlopen`` is the download seam because ``acquire`` takes an
    explicit ``opener``: patching ``acquire`` itself would break the Phase-3
    tests that legitimately drive the whole transaction with a fixture archive.
    """
    import urllib.request

    def _refuse_download(*args, **kwargs):
        raise AssertionError(
            "a test tried to open a real network connection. Pass a stub "
            "`opener=` to ffmpeg_portable.acquire/download_archive, or patch "
            "the route you are exercising.")

    monkeypatch.setattr(urllib.request, "urlopen", _refuse_download)

    bootstrap = _bootstrap()
    if bootstrap is None:
        return

    def _refuse_portable(log=None):
        raise AssertionError(
            "a test reached ffmpeg_repair._download_portable_ffmpeg_windows "
            "without stubbing it. That path acquires the real ~251 MB build "
            "and creates files/runtime-data/ffmpeg-staging, which is part of "
            "the preserved no-FFmpeg reproduction condition. Patch it, or "
            "drive ffmpeg_portable.acquire directly with a fixture archive.")

    monkeypatch.setattr(bootstrap.ffmpeg_repair, "_download_portable_ffmpeg_windows",
                        _refuse_portable)

    def _refuse_portable_macos(log=None):
        # v0.8.x P1A D3: with a macOS build adopted, this route acquires the real Riedl build. Its network refusal
        # above is caught and logged by the download step like any network error, after the staging folder exists,
        # so without this a test that reached it would pass while writing files/runtime-data/ffmpeg-staging.
        raise AssertionError(
            "a test reached ffmpeg_repair._download_portable_ffmpeg_macos without "
            "stubbing it. That path acquires the adopted macOS FFmpeg build "
            "and creates files/runtime-data/ffmpeg-staging. Patch it, or drive "
            "ffmpeg_portable.acquire_macos directly with a fixture build and opener.")

    monkeypatch.setattr(bootstrap.ffmpeg_repair, "_download_portable_ffmpeg_macos",
                        _refuse_portable_macos)
    real_run = bootstrap.processes._run

    def _guarded_run(cmd, **kwargs):
        head = Path(str(cmd[0])).name.lower() if cmd else ""
        if head.split(".")[0] in ("winget", "brew"):
            raise AssertionError(
                f"a test tried to run a real package manager: {list(cmd)!r}. "
                "Patch processes._run (or the route function) in the test.")
        return real_run(cmd, **kwargs)

    monkeypatch.setattr(bootstrap.processes, "_run", _guarded_run)

    def _refuse_uv(command, **kwargs):
        # v0.8.2 Phase 4: uv is the base environment's only installer. A real ``uv sync`` from a test would rebuild a
        # real environment and download or prune the real package cache. A test driving a route stubs ``processes._uv``
        # (or the function above it) itself; a function-scoped patch wins over this one.
        raise AssertionError(
            f"a test tried to run the real uv: {list(command)[:3]!r}. Patch processes._uv, sync_base_packages or "
            "install_requirements in the test.")

    monkeypatch.setattr(bootstrap.processes, "_uv", _refuse_uv)


@pytest.fixture(scope="session")
def _ownership_scratch_root(tmp_path_factory):
    return tmp_path_factory.mktemp("ownership-records")


@pytest.fixture(autouse=True)
def _scratch_ownership_record(monkeypatch, _ownership_scratch_root):
    """v0.9.0 P02-B-R2: every test reads and writes a scratch base-environment ownership record of its own, never the
    real one (which would make this copy claim or disown the real ``.venv``). Nothing is created until a test writes
    it; a test that builds a whole app copy points ``ownership.OWNERSHIP_FILE`` at that copy itself."""
    bootstrap = _bootstrap()
    if bootstrap is None:
        return
    monkeypatch.setattr(bootstrap.ownership, "OWNERSHIP_FILE",
                        _ownership_scratch_root / uuid.uuid4().hex[:12] / "runtime-data" / "base-environment.json")


@pytest.fixture(autouse=True)
def _no_real_environment_lease(monkeypatch):
    """v0.9.0 P03-C: no test takes the real checkout's environment lease (``setup.lock`` and OmniVoice's two locks in
    its ``files/runtime-data``). Until P03-C the bootstrap took the lease beside ``VENV_DIR``, so a test that moved
    ``VENV_DIR`` into its own folder moved the lease with it; since the environment stands in ``env/`` the lease is the
    app folder's (``REPO_ROOT``), and a test that moves only ``VENV_DIR`` would lock the real checkout's files. Those
    files already exist, so no fingerprint above can see it: this refuses it where it happens. (The owner's running app
    of another folder is never affected either way; this keeps the suite off the checkout's own locks.)"""
    engine_lease = _already_imported("act.runtime.env.leases")
    if engine_lease is None:
        return
    real = engine_lease.EnvironmentLease.__init__

    def guarded(self, root) -> None:
        if os.path.normcase(os.path.abspath(str(root))) == os.path.normcase(str(REPO_ROOT)):
            raise AssertionError("a test took the real checkout's environment lease: point common.REPO_ROOT (and "
                                 "VENV_DIR, its env/.venv) at the test's own folder first")
        real(self, root)

    monkeypatch.setattr(engine_lease.EnvironmentLease, "__init__", guarded)


@pytest.fixture(autouse=True)
def _no_real_setup_command(monkeypatch):
    """No test may run a real optional-install command (venv creation, pip, an engine probe).

    Every optional installer (Kokoro, OmniVoice, spaCy, the health probes) resolves
    ``act.runtime.setup.downloads.run_command`` at
    call time, so replacing it here closes the door for every caller that does not inject its own. A test that exercises
    an installer passes a fake ``runner=``; one that reaches the real one gets a clear failure naming the command instead
    of a multi-gigabyte pip install. (v0.9.0 P01-B moved the runner here from the Qwen3 installer, removed in P01-C.)
    """
    # Imported here rather than looked up: a test that first imports the installer inside its own body would otherwise
    # keep the real runner. (Unlike the bootstrap's ``common``, importing it has no side effects.)
    import importlib

    setup = importlib.import_module("act.runtime.setup.downloads")

    def _refuse(cmd, **kwargs):
        raise AssertionError(
            f"a test tried to run a real install command: {list(cmd)[:4]!r}. Pass a fake runner= to the "
            "installer (see test_setup_support.py).")

    monkeypatch.setattr(setup, "run_command", _refuse)


@pytest.fixture(autouse=True)
def _no_real_long_path_change(monkeypatch):
    """No test may raise Windows' elevation prompt, write the long-path setting, or run the real long-path probe.

    ``act.runtime.long_paths`` can ask Windows (through its consent prompt) to switch "Enable Win32 long paths" on for the
    whole computer. Under test that door is shut where it cannot be argued with: the one function that calls
    ``ShellExecuteExW`` fails loudly, so a test that reaches it without injecting ``run_elevated=`` never shows a
    prompt and can never change this computer's setting. The fresh-process probe -- a real subprocess that writes
    under the app's ``files/runtime-data`` -- is answered "works" unless a test injects ``spawn=`` or restores the
    real one for a folder of its own, so the suites that drive setup and repair from this (deep) checkout neither
    spawn it nor write into the working copy.
    """
    import importlib

    long_paths = importlib.import_module("act.runtime.long_paths")

    def _refuse(*args, **kwargs):
        raise AssertionError(
            "a test reached act.runtime.long_paths._run_elevated: that raises a real Windows elevation prompt and can "
            "change this computer's long-path setting. Pass run_elevated= to long_paths.enable (see test_long_paths.py).")

    monkeypatch.setattr(long_paths, "_run_elevated", _refuse)
    monkeypatch.setattr(long_paths, "_spawn_probe", lambda python, base, file_chars, native_chars, timeout_s: {
        "process_long_paths": True, "file": {"ok": True}, "pip": {"ok": True}, "native": {"ok": True}, "stub": True})


# (v0.9.0 P01-E retired the ``windows_engine_policy`` fixture, macOS P4C's seam for running a Windows-behaviour test
# through the per-platform engine policy on a Mac: the policy is the same on every platform now.)


@pytest.fixture(scope="session")
def _sandbox_logs_dir(tmp_path_factory):
    """One throwaway logs directory for the whole session."""
    return tmp_path_factory.mktemp("setup-logs")


def _already_imported(name: str):
    """The module if this session has imported it, else None.

    The redirect below must not be what *causes* a module to be imported.
    Importing the bootstrap (``act.runtime.bootstrap.common``) reconfigures ``sys.stdout``/``sys.stderr`` to
    UTF-8 at module scope, which is correct for a real setup run and disruptive
    when triggered from a fixture in the middle of an unrelated test — it broke
    a threading test in ``test_job_ui.py`` that has nothing to do with setup.
    Collection imports every test module before the first test runs, so any
    module the suite actually uses is already here by the time this is asked.
    """
    return sys.modules.get(name)


#: v0.9.0 P05-B: the modules the former single ``act.runtime.bootstrap.bootstrap`` was split into.
_BOOTSTRAP_MODULES = ("common", "ownership", "processes", "dialogs", "base_env", "optional_engines", "ffmpeg_repair",
                      "repair", "launch", "first_run", "cli")


def _bootstrap():
    """The bootstrap's modules as one namespace (``.common``, ``.processes``, ...) if this session has imported the
    bootstrap, else None.

    Every bootstrap module imports ``common`` first, so it alone says whether the bootstrap is loaded (importing it is
    what reconfigures the console; see :func:`_already_imported`). Once it is, the rest is imported here too, as the
    single module always loaded all of it: a guard below then covers every module that could reach its seam, exactly
    as it covered the one module before."""
    if _already_imported("act.runtime.bootstrap.common") is None:
        return None
    import importlib
    import types

    return types.SimpleNamespace(**{name: importlib.import_module(f"act.runtime.bootstrap.{name}")
                                    for name in _BOOTSTRAP_MODULES})


@pytest.fixture(scope="session")
def _sandbox_setup_log(_sandbox_logs_dir):
    """One sandboxed ``SetupLog`` for the whole session, closed at the end.

    Session-scoped on purpose. A fresh logger per test would open — and leak — a
    file handle for every test that logs, and on Windows those open handles then
    block pytest's temp-directory cleanup at interpreter shutdown.
    """
    bootstrap = _bootstrap()
    if bootstrap is None:
        yield None
        return

    common = bootstrap.common
    original = common.LOGS_DIR
    common.LOGS_DIR = _sandbox_logs_dir
    log = None
    try:
        log = common.SetupLog()
        # Resolve the path now, while LOGS_DIR is definitely the sandbox.
        # SetupLog resolves lazily and then caches, so a test that redirects
        # LOGS_DIR for its own purposes before this logger is first used would
        # otherwise capture it and pin the shared logger to that test's tmp_path
        # for the rest of the session.
        _ = log.path
        yield log
    finally:
        if log is not None:
            log.close()
        common.LOGS_DIR = original


@pytest.fixture(scope="session", autouse=True)
def _isolated_runtime_data(_sandbox_logs_dir, tmp_path_factory):
    """Point the application's log directory and settings file at scratch before anything can use them.

    Closure review ACT67-CLR-004: this used to happen only for modules the session had already imported, so a run that
    reached ``LauncherApp`` first (``pytest tests/app/test_launcher_smoke.py`` on its own) started the application logger
    against the REAL ``files/runtime-data/logs``, whose retention then deleted the developer's real session logs; the
    first smoke test also rewrote the real ``settings.json``. Here the two modules are imported explicitly instead of
    looked up, so the redirect cannot depend on import or collection order. Both are constants-only modules
    (``act.core.settings`` imports nothing but ``act.core.paths``), so importing them disturbs nothing -- unlike
    the bootstrap (``act.runtime.bootstrap.common``), see ``_already_imported``.

    Session-scoped fixtures are set up before the first test body, and a test body is the earliest anything here starts
    the logger, so the redirect always comes first. Teardown restores only the two attributes this fixture replaced; the
    scratch folders belong to pytest's own temp tree. A test that calls ``settings.use_path(None)`` falls back to the
    redirected ``paths.SETTINGS_FILE``, never to the real file.
    """
    from act.core import paths, settings

    restore = [(paths, "LOGS_DIR", paths.LOGS_DIR), (paths, "SETTINGS_FILE", paths.SETTINGS_FILE)]
    paths.LOGS_DIR = _sandbox_logs_dir
    paths.SETTINGS_FILE = tmp_path_factory.mktemp("settings") / "settings.json"
    settings.invalidate()  # nothing read before this point may stay cached from the real file
    try:
        yield
    finally:
        for module, name, original in reversed(restore):
            setattr(module, name, original)
        settings.invalidate()


def _verified_sentence_source():
    """A folder on this computer holding NLTK's four English ``punkt_tab`` files, each matching ``act.runtime.assets.nltk_store``'s
    pins: the installation's own store, else a copy NLTK put in the profile earlier. Read only. None when there is none."""
    import hashlib as _hashlib

    from act.runtime.assets import nltk_store

    candidates = [nltk_store.english_dir(REPO_ROOT)]
    for base in (os.environ.get("APPDATA"), str(Path.home())):
        if base:
            candidates.append(Path(base).joinpath("nltk_data", *nltk_store.ENGLISH_PARTS))
    for folder in candidates:
        try:
            if all((folder / name).is_file() and (folder / name).stat().st_size == size
                   and _hashlib.sha256((folder / name).read_bytes()).hexdigest() == sha256
                   for name, (size, sha256) in nltk_store.FILES.items()):
                return folder
        except OSError:
            continue
    return None


@pytest.fixture(scope="session", autouse=True)
def _sentence_data_for_tests(tmp_path_factory):
    """v0.7.0: the Edge voices' English sentence data for the whole session, from a verified local copy.

    Production reads only ``files/runtime-data/nltk_data`` (``act.runtime.assets.nltk_store``) and never downloads it silently. The
    suite reads a session copy instead, so no test reads or writes the real store and none reaches the network (the
    two modules that used to ``nltk.download`` at import time no longer do). The copy comes from
    :func:`_verified_sentence_source`. Without one, the store stays empty and the app's consent prompt is made to fail
    loudly rather than open a modal window that would hang the run.
    """
    import shutil as _shutil

    import nltk

    from act.runtime.assets import nltk_store

    root = tmp_path_factory.mktemp("sentence-data-root")
    source = _verified_sentence_source()
    if source is not None:
        nltk_store.english_dir(root).mkdir(parents=True)
        for name in nltk_store.FILES:
            _shutil.copyfile(source / name, nltk_store.english_dir(root) / name)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(nltk_store, "_default_root", lambda: root)
        if source is None:
            from tkinter import messagebox

            def _no_modal(*_args, **_kwargs):
                raise AssertionError("no verified English sentence data on this computer, so the app asked for it; "
                                     "install it once with: python src/act/runtime/assets/nltk_store.py --install")

            patch.setattr(messagebox, "askyesno", _no_modal)
        nltk_store.configure(nltk, root)
        yield root


@pytest.fixture(scope="session", autouse=True)
def _isolated_setup_log(_isolated_runtime_data, _sandbox_logs_dir, _sandbox_setup_log):
    """Send the session's setup logging to a sandbox, never to the real log.

    The production half of this fix made ``SetupLog`` open its file on first use
    instead of at construction, so merely importing ``bootstrap`` no longer
    writes anything. This is the other half: a test that legitimately *uses* a
    logger still must not append to ``files/runtime-data/logs/setup_<date>.log``.

    ``LOG`` is replaced as well as ``LOGS_DIR`` being redirected, because the
    shared logger caches its resolved path on first use — a stale cache would
    otherwise outlive the redirect. The replacement is the session-scoped
    sandbox logger, so the whole run costs one directory and one file handle.

    There are two independent writers of that directory and both are redirected:
    ``bootstrap`` (``setup_<date>.log``, here) and ``act.core.logging_setup`` via
    ``act.core.paths.LOGS_DIR`` (``session_<timestamp>.log``, written whenever a
    test builds the launcher; redirected by ``_isolated_runtime_data``, which this
    fixture depends on so the order is never left to chance).

    **Session-scoped, not per-test, and that matters.** The redirect only has to
    hold for the run, so doing it once replaces roughly fifteen thousand
    per-test attribute swaps with three. The per-test version was not merely
    wasteful: the extra allocations shifted when the cyclic collector ran, and a
    collection landing on an import worker thread finalised a leftover
    ``tkinter.Variable`` there — ``Variable.__del__`` calls into Tcl, which stalls
    off the main thread, so an unrelated five-second thread-start wait in
    ``test_job_ui.py`` timed out. That Tk-finalisation hazard is latent in the
    suite and predates this work; the fix here is simply not to poke it.

    Only modules the session has already imported are touched — see
    ``_already_imported``. Individual tests may still redirect these paths
    themselves with ``monkeypatch``; a function-scoped patch wins over this and
    is undone normally.
    """
    bootstrap = _bootstrap()
    restore: list[tuple[object, str, object]] = []

    if bootstrap is not None:
        common = bootstrap.common
        restore.append((common, "LOGS_DIR", common.LOGS_DIR))
        common.LOGS_DIR = _sandbox_logs_dir
        if _sandbox_setup_log is not None:
            restore.append((common, "LOG", common.LOG))
            common.LOG = _sandbox_setup_log

    try:
        yield
    finally:
        for module, name, original in reversed(restore):
            setattr(module, name, original)


def _violations(before: dict, paths: dict | None = None) -> list[str]:
    paths = _GUARDED_PATHS if paths is None else paths
    return [
        f"{name} ({paths[name]})"
        for name, snapshot in before.items()
        if _fingerprint_named(name, paths[name]) != snapshot
    ]


_ADVICE = ("\nRedirect the writer to tmp_path before it runs — "
           "common.VENV_DIR / common.LOGS_DIR (act.runtime.bootstrap) for setup state, "
           "ffmpeg_health.RESOURCES_DIR / ffmpeg_health.BIN_DIR for the FFmpeg "
           "pin, installed build and staging tree, and runtime_support.repo_root for the "
           "engine environments, models, install records and jobs — instead of "
           "writing the developer's real environment.")


@pytest.fixture(autouse=True)
def _no_real_download_question(monkeypatch):
    """v0.9.0 P02-B: every base install or repair asks before it may download (``dialogs._ask_download_consent``), and
    on the main thread that question is a modal window. A test that reaches it unanswered fails here, loudly, instead
    of opening that window on the desktop and hanging the run. Tests of the question itself answer it first
    (``dialogs._DOWNLOAD_ALLOWED``, a ``_CONSENT_ASKER`` or a worker thread) or stand in for it."""
    import threading

    bootstrap = _bootstrap()
    if bootstrap is None:
        yield
        return
    dialogs = bootstrap.dialogs
    real = dialogs._ask_download_consent

    def guarded(log, why):
        if (dialogs._DOWNLOAD_ALLOWED is None and dialogs._CONSENT_ASKER is None
                and threading.current_thread() is threading.main_thread()):
            raise AssertionError("a test reached the real download question (a modal window): answer it first with "
                                 "dialogs._DOWNLOAD_ALLOWED, or stand in for dialogs._ask_download_consent")
        return real(log, why)

    monkeypatch.setattr(dialogs, "_ask_download_consent", guarded)
    yield


@pytest.fixture(autouse=True)
def _tk_objects_finalised_before_a_thread(request):
    """No worker thread starts while an armed Tk object waits to be collected.

    The rule and its reasons live in ``tk_gate.finalise_before_thread``; this
    installs the ``Thread.start`` hook once and tells the gate which test is
    running, so the boundary runs at most once per test and only in a test
    that actually starts a thread inside a live-Tk scope. Everything else
    pays nothing.
    """
    import tk_gate

    tk_gate.install_thread_start_boundary()
    tk_gate.begin_test(request.node.nodeid)
    yield


@pytest.fixture(autouse=True)
def _no_production_state_writes():
    """Fail any test that mutates real production state.

    Tests exercising setup, logging, environment stamping or FFmpeg
    acquisition must redirect the module-level paths first —
    ``common.VENV_DIR``, ``common.LOGS_DIR`` (``act.runtime.bootstrap``),
    ``ffmpeg_health.RESOURCES_DIR``, ``ffmpeg_health.BIN_DIR`` — into
    ``tmp_path``, **before the first write**. If this fires, that redirect is
    missing or came too late.

    Do not relax the guard, and never repair the real environment to make it
    pass: the environment it is protecting is the input to Phase 7's real
    acceptance, and a test that can quietly create ``files/bin`` or pin an
    FFmpeg pair has spent that acceptance rather than merely made a mess.
    """
    before = _snapshot(_GUARDED_PATHS, _PER_TEST_GUARDED)
    yield
    changed = _violations(before)
    if changed:
        pytest.fail("this test mutated real production state: "
                    + "; ".join(changed) + _ADVICE)


#: v0.7.0 P05B Stage 2 (Task A): what a write-capable optional-setup test must never write, refused at the write itself
#: (``write_tripwire``) rather than noticed afterwards. Both environments, all runtime data (models and the Hugging Face
#: cache, Qwen3 state and locks, the optional-setup exchange, settings), the preserved act67 copy, the bundled reference
#: recordings and transcript bundle, previews, the P04B/P04C qualification copies and the tracked config.
PRODUCTION_WRITE_ROOTS = (
    # v0.9.0 P03-C: all of env/ -- the tracked projects, the managed tools and cache (P03-B), the environments and the
    # base repair's transaction folders.
    REPO_ROOT / "env",
    REPO_ROOT / ".venv",
    REPO_ROOT / ".venv-qwen3",
    # v0.8.0: the earlier OmniVoice sibling (the nested engine, .venv/engines/omnivoice, is under .venv above).
    REPO_ROOT / ".venv-omnivoice",
    REPO_ROOT / "files" / "runtime-data",
    *sorted((REPO_ROOT / "files").glob("runtime-data.act67-preserved-*")),
    REPO_ROOT / "files" / "Cloned-Voice-Uploads",
    REPO_ROOT / "files" / "Chatterbox-Voice-Uploads",
    REPO_ROOT / "files" / "voice-previews",
    REPO_ROOT / "files" / "dev-work" / "P04B q",
    REPO_ROOT / "files" / "dev-work" / "P04C q",
    REPO_ROOT / "scripts" / "tts" / "data",
    SOURCE_ROOT / "act" / "resources" / "voices",
    SOURCE_ROOT / "act" / "features" / "tts" / "engines",
    REPO_ROOT / "config.toml",
    REPO_ROOT / "files" / "config",  # v0.9.0 P04-E: the shipped defaults' folder (config.toml at the root before)
)


@pytest.fixture
def production_writes_refused():
    """Refuse (``PermissionError``, before it happens) any write under :data:`PRODUCTION_WRITE_ROOTS` during the test,
    and fail the test if one was even attempted -- however the attempt came about (a sandbox redirect undone by
    ``monkeypatch.undo()``, a mock restored too early, a fault injected mid-test). Opt in with
    ``pytestmark = pytest.mark.usefixtures("production_writes_refused")``."""
    import write_tripwire

    with write_tripwire.armed(PRODUCTION_WRITE_ROOTS) as attempts:
        yield
    if attempts:
        pytest.fail("this test attempted to write production paths (refused before anything changed): "
                    + "; ".join(f"{event} {path}" for event, path in attempts[:5]))


#: What the session's guard compares with, taken in ``pytest_configure``, before collection imports anything.
_SESSION_BASELINE: dict = {}


def _session_snapshot() -> dict:
    return _snapshot(_GUARDED_PATHS, [name for name in _GUARDED_PATHS if name not in _PER_TEST_GUARDED])


@pytest.fixture(scope="session", autouse=True)
def _no_production_log_writes():
    """The same contract for the log directory, all the runtime data and the canonical Qwen3 engine's whole tree, checked once
    for the session and measured from before collection.

    Session-scoped purely for cost — see the notes beside ``_GUARDED_PATHS`` and ``_canonical_engine_guard``.
    """
    watched = dict(_SESSION_BASELINE) or _session_snapshot()
    yield
    changed = _violations(watched)
    if changed:
        pytest.fail("this test run mutated real production state: "
                    + "; ".join(changed) + _ADVICE)


def stand_in_for_setups_python_children(monkeypatch, fake) -> None:
    """Answer every ACT-authored Python child setup runs (``processes._child_run``: its probes, proofs, ``-m venv``
    and offline pip) with *fake*, called as ``subprocess.run`` would be, with the command line that would run.

    Windows runs those children through ``subprocess.run``. A contained POSIX setup runs them through its owner, and
    since v0.8.x P5-C ``Owner.run_python`` no longer goes through ``subprocess.run`` (it never reaps a child before its
    process group has been ended), so *fake* stands in there too -- given ``child_ownership.python_argv`` of the
    command, exactly what it received through ``subprocess.run`` before.
    """
    import subprocess

    from act.runtime.process import ownership as child_ownership

    monkeypatch.setattr(subprocess, "run", fake)
    monkeypatch.setattr(child_ownership.Owner, "run_python",
                        lambda owner, argv, **kwargs: fake(child_ownership.python_argv(argv), **kwargs))


@pytest.fixture
def fresh_containment_owner(monkeypatch):
    """v0.8.x P5-B: this test process starts with no POSIX containment owner and leaves none behind.

    The first-run window makes its setup process an owner (``optional_engines.own_optional_setup``) and, once closed, retires
    it (``optional_engines.settle_optional_setup``: no new start, lifeline closed). Both are process-wide by design; a test
    that drives that window in this process gets a fresh owner here, which is shut down afterwards, and the suite's own
    owner state is put back untouched for the tests that follow.
    """
    from act.runtime.bootstrap import processes
    from act.runtime.process import ownership as child_ownership, subprocess_utils

    monkeypatch.setattr(child_ownership, "_OWNER", None)
    monkeypatch.setattr(subprocess_utils, "_owner", None)
    monkeypatch.setattr(processes, "_OWNER_SHUTDOWN_REGISTERED", True)  # no atexit entry per test
    yield
    made = child_ownership._OWNER
    if made is not None:
        made.shutdown()
