"""Windows long paths and the app's folder -- v0.8.0 (owner requirement of 2026-11-13).

What is proved here, without ever raising Windows' elevation prompt or writing the registry (``conftest`` shuts that
door for every test; these tests inject the elevated runner and the registry reader):

* the setting is read with a read-only handle, and "on", "off", "absent" and "unreadable" are told apart;
* the app's real folder length is compared with the tested limits for both Windows configurations, at their exact
  boundaries, for the app and for the OmniVoice engine;
* a change is offered only where the setting is off AND switching it on would be enough; a folder too long even then is
  told to move, and is still refused by the depth rule afterwards;
* the elevated helper is Windows' own ``reg.exe`` from the system directory with one constant command line, and every
  refusal -- the person declining, the prompt cancelled, a standard account with no administrator, a managed computer,
  a failing or reverted registry write -- comes back as a sentence with nothing retried and nothing else changed;
* a registry value of 1 is not proof: setup goes on only after a fresh process shows that long paths work, says
  "restart Windows" when they do not yet, and starts again in a new process after a successful change;
* the README's path-length section says what the code enforces;
* (v0.8.0 independent review R2) every length is counted as Windows counts it, in UTF-16 units: a folder holding a
  character beyond the Basic Multilingual Plane (U+1F4DA) is refused where Python's ``len()`` would have let it pass,
  at all four limits, in the offers, the messages and the fresh-process proof's depths.

Containment (v0.8.0 independent review R3). The decision tests use **synthetic** Windows paths
(:func:`synthetic_folder`, e.g. ``C:\\aaa...``): strings only, never created. Every write-capable filesystem operation
on any of them is refused before it happens for the whole module (``write_tripwire``), and the probe stand-in given a
synthetic root touches no filesystem at all. Only the tests that need real files use one, the test's own ``tmp_path``
(pytest's fixture-owned scratch), and their stand-in checks that it writes nowhere else.

The first-run window is the real one (``run_with_gui``), run as a Toplevel of the suite's interpreter as
``test_first_run_setup_close.py`` does. The probe itself runs for real, in the test's own folder.
"""

from __future__ import annotations

import inspect
import ntpath
import os
import queue
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

tk = pytest.importorskip("tkinter")
from tkinter import ttk  # noqa: E402

from act.runtime.bootstrap import bootstrap  # noqa: E402
from act.runtime import long_paths as lp  # noqa: E402
from act.features.tts.engines.omnivoice import runtime as ov  # noqa: E402

from test_setup_log_follow import (  # noqa: E402,F401  (fixtures are collected by name)
    descendants,
    native_theme,
    pump_until,
    run_as_toplevel,
    settle,
    setup_log,
    tk_root,
)

REPO = Path(__file__).resolve().parents[2]
README = (REPO / "README.md").read_text(encoding="utf-8")
APP = lp.limits_from(bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS, bootstrap.DEEPEST_FILE_CHARS)
OMNI = lp.OMNIVOICE_LIMITS
windows_only = pytest.mark.skipif(sys.platform != "win32", reason="Windows long paths exist on Windows only")
#: A character beyond the Basic Multilingual Plane: one Python code point, two UTF-16 units (two Windows "characters").
BOOK = "\U0001f4da"
WIDE_COUNTS = (0, 1, 2, 4, 8)


def utf16(text: str) -> int:
    """The test's own, independent count of Windows units (never the code under test's)."""
    return len(text.encode("utf-16-le")) // 2


def synthetic_folder(length: int, wide: int = 0) -> str:
    """A SYNTHETIC Windows folder path *length* UTF-16 units long, ending in *wide* copies of :data:`BOOK`.

    A string for the decision logic only: it is never created, and every write under it is refused (see
    :func:`synthetic_roots_are_never_written`). Tests that need real files use their own ``tmp_path``."""
    path = "C:\\" + "a" * (length - 3 - 2 * wide) + BOOK * wide
    assert utf16(path) == length and len(path) == length - wide, (length, wide)
    return path


#: Every synthetic root this module can build. Armed for every test: a write under any of them is refused BEFORE it
#: happens (and fails the test), so no test here can create or remove anything at the root of a drive.
SYNTHETIC_ROOTS = tuple(Path(synthetic_folder(n, k)) for k in WIDE_COUNTS for n in range(4 + 2 * k, 301))


class SyntheticWriteGuard:
    """What :func:`synthetic_roots_are_never_written` yields. Only the negative control sets ``expect_refusal``."""

    expect_refusal = False


@pytest.fixture(autouse=True)
def synthetic_roots_are_never_written():
    """R3: refuse, at the write itself, any filesystem write under a synthetic root, and fail the test if one was even
    attempted. (The original ``proof`` stand-in made real folders below ``C:\\aaa...`` and left their parents behind.)
    A test that deliberately attempts one (the negative control) says so, and must then have been refused."""
    import write_tripwire

    guard = SyntheticWriteGuard()
    with write_tripwire.armed(SYNTHETIC_ROOTS) as attempts:
        yield guard
    if guard.expect_refusal:
        assert attempts, "the negative control's write below a synthetic root was not refused"
    elif attempts:
        pytest.fail("this test attempted to write below a synthetic root (refused before anything changed): "
                    + "; ".join(f"{event} {path}" for event, path in attempts[:5]))


# --------------------------------------------------------------------------- the limits themselves
def test_the_tested_limits_are_the_ones_the_installer_enforces_and_one_set_of_numbers():
    """82/107 for the app and 79/106 with OmniVoice: derived from the depth rules, never typed a second time. (v0.9.0
    P03-C: 87/123 and 83/119 until the environments moved 4 characters deeper, into env/, provisional; v0.9.0 P03-D
    measured two real installs at the new places: the app's deepest native library 139 and file 170 (Kokoro), so
    143/177 and 82/116; OmniVoice's 140/173, so 144/180 and 79/115 stood. v0.9.0 P05-A measured Windows' loader:
    a native library loads by its full path up to 250 characters, not 259, so the long-path limits are 250 - 143 and
    250 - 144: 107 and 106. The limits without long paths, set by the deepest file, are unchanged.)"""
    assert (APP.default, APP.long_paths) == (82, 107)
    assert (OMNI.default, OMNI.long_paths) == (79, 106)
    assert (bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS, bootstrap.DEEPEST_FILE_CHARS) == (143, 177)
    assert (ov.DEEPEST_NATIVE_LIBRARY_CHARS, ov.DEEPEST_FILE_CHARS) == (144, 180)
    assert bootstrap.app_path_limits() == APP
    # one authority for Windows' own limits (v0.9.0 P05-A): bootstrap reads it; the OmniVoice runtime no longer keeps a copy
    assert lp.WINDOWS_MAX_PATH == bootstrap.WINDOWS_MAX_PATH == 259
    assert lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH == bootstrap.WINDOWS_MAX_NATIVE_LIBRARY_PATH == 250
    assert not hasattr(ov, "WINDOWS_MAX_PATH")
    # this module may not import tts, so the OmniVoice depths are held equal here
    assert lp.OMNIVOICE_DEEPEST_NATIVE_LIBRARY_CHARS == ov.DEEPEST_NATIVE_LIBRARY_CHARS
    assert lp.OMNIVOICE_DEEPEST_FILE_CHARS == ov.DEEPEST_FILE_CHARS
    # (Chatterbox Turbo's own depths and 81/116 limits, held here since v0.8.2 Phase 6, left with the engine in v0.9.0
    # P01-D: OmniVoice is the one engine deeper than the app now)
    assert lp.DEEPER_ENGINES == (("OmniVoice", "omnivoice"),)
    for gone in ("CHATTERBOX_DEEPEST_NATIVE_LIBRARY_CHARS", "CHATTERBOX_DEEPEST_FILE_CHARS", "CHATTERBOX_LIMITS"):
        assert not hasattr(lp, gone), gone
    # measured 2026-11-13 on HOME-PC and on a cold install: the deepest native library the app-wide rule must cover
    # is Qwen3's (132 below the app's folder), OmniVoice's own is 136, and the deepest files are 165 and 169
    assert bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS >= 132 and bootstrap.DEEPEST_FILE_CHARS >= 165
    assert ov.DEEPEST_NATIVE_LIBRARY_CHARS >= 136 and ov.DEEPEST_FILE_CHARS >= 169
    # v0.9.0 P03-D, measured at the env/ places on two real installs (HOME-PC 2026-12-06): Kokoro 139/170 (the app-wide
    # rule covers it), OmniVoice 140/173; each limit stays above its measurement
    assert bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS > 139 and bootstrap.DEEPEST_FILE_CHARS > 170
    assert ov.DEEPEST_NATIVE_LIBRARY_CHARS > 140 and ov.DEEPEST_FILE_CHARS > 173


@pytest.mark.parametrize("length, enabled, app_fits, omnivoice_fits, app_offer, omnivoice_offer", [
    (79, False, True, True, False, False),     # everything fits as Windows comes
    (80, False, True, False, False, True),     # only OmniVoice is too deep; long paths would be enough for it
    (82, False, True, False, False, True),
    (83, False, False, False, True, False),    # the app itself is too deep; long paths would be enough
    (106, False, False, False, True, False),
    (107, False, False, False, True, False),   # ...for the app, though not for OmniVoice
    (108, False, False, False, False, False),  # too long even with long paths: nothing to offer (116 until P05-A)
    (200, False, False, False, False, False),
    (83, True, True, True, False, False),      # long paths on: nothing is offered, the limits are the long ones
    (106, True, True, True, False, False),
    (107, True, True, False, False, False),
    (108, True, False, False, False, False),
    (83, None, False, False, False, False),    # a setting that cannot be read counts as off and is never changed
])
def test_the_folder_is_compared_with_both_configurations_at_their_exact_boundaries(
        as_windows, length, enabled, app_fits, omnivoice_fits, app_offer, omnivoice_offer):
    found = lp.assess(synthetic_folder(length), APP, enabled=enabled)
    assert found.length == length and found.folder == synthetic_folder(length)
    assert (found.app_fits, found.omnivoice_fits) == (app_fits, omnivoice_fits)
    assert (found.app_offer, found.omnivoice_offer) == (app_offer, omnivoice_offer)
    assert found.needs_long_paths is (length > APP.default)
    # the offer never contradicts the depth rules: it exists only where the rule refuses now and accepts with long paths
    if app_offer:
        assert bootstrap.install_path_problem(synthetic_folder(length), long_paths=False)
        assert bootstrap.install_path_problem(synthetic_folder(length), long_paths=True) == ""
    if omnivoice_offer:
        assert ov.install_depth_problem(synthetic_folder(length), long_paths=False)
        assert ov.install_depth_problem(synthetic_folder(length), long_paths=True) == ""


def test_a_folder_too_long_even_with_long_paths_is_told_to_move_and_never_offered_the_change(monkeypatch):
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    too_long = synthetic_folder(APP.long_paths + 1)
    message = bootstrap.install_path_problem(too_long, long_paths=False)
    assert "would not be enough" in message and lp.SHORT_FOLDER_EXAMPLE in message
    assert "Or switch on Windows long paths" not in message
    assert not lp.assess(too_long, APP, enabled=False).app_offer
    # ...and it is still refused once long paths ARE on: enabling them is never a way round the rule
    assert bootstrap.install_path_problem(too_long, long_paths=True)
    within = bootstrap.install_path_problem(synthetic_folder(APP.long_paths), long_paths=False)
    assert "Or switch on Windows long paths" in within and lp.README_SECTION in within
    assert "would not be enough" not in within
    assert "long paths" not in bootstrap.install_path_problem(too_long, long_paths=True).lower().replace(
        "too long for windows", "")


def test_the_omnivoice_refusal_names_the_manual_way_only_where_it_would_help(as_windows):
    helped = ov.install_depth_problem(synthetic_folder(OMNI.default + 1), long_paths=False)
    assert "Or switch on Windows long paths" in helped and lp.README_SECTION in helped and str(OMNI.long_paths) in helped
    assert "Or switch on" not in ov.install_depth_problem(synthetic_folder(OMNI.long_paths + 1), long_paths=False)
    assert "Or switch on" not in ov.install_depth_problem(synthetic_folder(OMNI.long_paths + 1), long_paths=True)


def test_the_depth_rule_and_the_live_probe_agree_at_the_native_library_boundary(as_windows):
    """v0.9.0 P05-A: the rule admitted folders up to 116 characters with long paths on, while setup's live probe loads a
    library at the folder + 143 and Windows refuses one at 251 or more, so 108 to 116 passed the rule, were offered the
    long-path change, and were then refused by the probe (recorded in P02-B-R2 at the old depth: 114 passed, 115 did
    not). The two now answer the same at the boundary, with a probe stand-in that loads exactly what Windows loads."""
    asked = []

    def spawn(python, base, file_chars, native_chars, timeout_s):
        asked.append(native_chars)
        return {"process_long_paths": True, "file": {"ok": True}, "pip": {"ok": True},
                "native": {"ok": native_chars <= lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH}}

    for length, works in ((APP.long_paths, True), (APP.long_paths + 1, False)):
        folder = synthetic_folder(length)
        proof = lp.verify_runtime(folder, deepest_file=max(bootstrap.DEEPEST_FILE_CHARS, lp.OMNIVOICE_DEEPEST_FILE_CHARS),
                                  deepest_native=bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS, spawn=spawn, read=lambda: True)
        assert proof.ok is works, (length, proof.message)
        assert (bootstrap.install_path_problem(folder, long_paths=True) == "") is works, length
        assert lp.assess(folder, APP, enabled=True).app_fits is works
    assert asked == [lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH, lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH + 1]
    # the setup probe's depth is the rule's own, so neither can drift from the other
    assert APP.long_paths + bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS == lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH
    assert OMNI.long_paths + ov.DEEPEST_NATIVE_LIBRARY_CHARS == lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH


NATIVE_LOAD = r'''
import ctypes, os, shutil, sys
sys.path.insert(0, sys.argv[3])
from act.runtime import long_paths as lp
target = lp.path_of_length(sys.argv[1], int(sys.argv[2]), "_ctypes.pyd")
os.makedirs(os.path.dirname(target), exist_ok=True)
shutil.copyfile(lp._native_source(), target)
try:
    ctypes.WinDLL(target)
    print("loaded", lp.windows_length(target))
except OSError as exc:
    print("refused", lp.windows_length(target), getattr(exc, "winerror", None))
'''


@windows_only
def test_windows_loads_a_native_library_by_its_full_path_up_to_the_measured_limit_and_no_further(tmp_path):
    """The measurement behind :data:`long_paths.WINDOWS_MAX_NATIVE_LIBRARY_PATH` (v0.9.0 P05-A, HOME-PC), repeated for
    real: a fresh process loads a copy of its own ``_ctypes`` extension at exactly 250 characters and is refused at 251
    ("The filename or extension is too long", 206), the way setup's probe and Python's extension import load one. Both
    lengths are below 260, so the answer does not depend on the long-path setting. Only the test's own folder is used."""
    base = str(tmp_path / "n")
    if lp.windows_length(base) > lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH - 40:
        pytest.skip(f"this run's temporary folder is too deep to build a {lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH}-character path")
    seen = {}
    for total in (lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH, lp.WINDOWS_MAX_NATIVE_LIBRARY_PATH + 1):
        done = subprocess.run([sys.executable, "-I", "-B", "-c", NATIVE_LOAD, os.path.join(base, str(total)), str(total),
                               str(REPO / "src")], capture_output=True, text=True, timeout=60,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        assert done.returncode == 0, done.stderr
        seen[total] = done.stdout.split()
    assert seen == {250: ["loaded", "250"], 251: ["refused", "251", "206"]}, seen


# --------------------------------------------------------------------------- R2: lengths as Windows counts them
@pytest.fixture
def as_windows(monkeypatch):
    """The depth rules answer only on Windows; these pure checks are given the setting, so nothing is read."""
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    monkeypatch.setattr(ov.sys, "platform", "win32")


def test_a_path_is_measured_in_utf16_units_the_unit_of_every_windows_limit():
    assert lp.windows_length("C:\\AudiobookTool") == len("C:\\AudiobookTool") == 16
    assert lp.windows_length("C:\\Users\\Zoë\\中文") == len("C:\\Users\\Zoë\\中文"), "the BMP: one unit each"
    assert (len("C:\\" + BOOK), lp.windows_length("C:\\" + BOOK)) == (4, 5), "beyond it: two units"
    assert lp.windows_length("C:\\" + BOOK * 8 + "\\x") == 3 + 16 + 2
    assert lp.windows_length(Path("C:/books") / BOOK) == utf16(str(Path("C:/books") / BOOK))
    assert lp.windows_length("C:\\a\udc80") == 5, "an unpaired surrogate (an undecodable name) is one unit, no error"
    assert bootstrap._windows_length is lp.windows_length, "setup counts with the same one helper"


LIMITS = [("app", False, 82), ("app", True, 107), ("omnivoice", False, 79), ("omnivoice", True, 106)]


def depth_rule(engine: str):
    return bootstrap.install_path_problem if engine == "app" else ov.install_depth_problem


@pytest.mark.parametrize("engine, enabled, limit", LIMITS, ids=["app-82", "app-107", "omnivoice-79", "omnivoice-106"])
def test_at_each_of_the_four_limits_a_wide_character_never_buys_extra_length(as_windows, engine, enabled, limit):
    """R2: the four documented limits are unchanged, and are limits in Windows units. ASCII at the boundary passes and
    one past it is refused, as before; a folder whose code points would sit AT the limit while its UTF-16 units are
    past it -- one, two, four or eight U+1F4DA -- is refused with its real Windows length; the same characters exactly
    at the limit in Windows units still pass (no over-refusal)."""
    assert limit == getattr(APP if engine == "app" else OMNI, "long_paths" if enabled else "default")
    rule = depth_rule(engine)
    assert rule(synthetic_folder(limit), long_paths=enabled) == ""
    assert rule(synthetic_folder(limit + 1), long_paths=enabled)
    for wide in (1, 2, 4, 8):
        at = synthetic_folder(limit, wide)
        assert rule(at, long_paths=enabled) == "", f"{wide} x U+1F4DA exactly at {limit} units"
        over = synthetic_folder(limit + wide, wide)
        assert len(over) == limit and utf16(over) == limit + wide, "Python's count would have accepted it"
        message = rule(over, long_paths=enabled)
        assert message, f"{wide} x U+1F4DA passed at {limit + wide} Windows units"
        said = f"({limit + wide} characters;" if engine == "app" else f"path is {limit + wide} characters long"
        assert said in message and f"{limit} or fewer" in message, message
        for path, fits in ((at, True), (over, False)):
            found = lp.assess(path, APP, enabled=enabled)
            assert found.length == utf16(path)
            assert (found.app_fits if engine == "app" else found.omnivoice_fits) is fits


@pytest.mark.parametrize("length, wide, app_offer, omnivoice_offer", [
    (APP.default, 1, False, True),            # 82 units: the app fits; only OmniVoice would need long paths
    (APP.default + 1, 1, True, False),        # len() 82 would have fitted; 83 units needs long paths, and they help
    (APP.long_paths, 4, True, False),         # 107 units: long paths would still be enough
    (APP.long_paths + 1, 1, False, False),    # len() 107 would have been offered; 108 units: no change can help
    (OMNI.default + 1, 1, False, True),       # 80 units (len() 79): only OmniVoice, and long paths would help it
    (OMNI.long_paths + 1, 1, True, False),    # 107 units (len() 106): the app is offered; OmniVoice not even then
], ids=["82-omnivoice-only", "83-app", "107-app", "108-nothing", "80-omnivoice-only", "107-app-only"])
def test_the_long_path_offer_is_made_only_where_it_could_help_counted_as_windows_counts(
        as_windows, length, wide, app_offer, omnivoice_offer):
    path = synthetic_folder(length, wide)
    found = lp.assess(path, APP, enabled=False)
    assert found.length == length and (found.app_offer, found.omnivoice_offer) == (app_offer, omnivoice_offer)
    assert found.needs_long_paths is (length > APP.default)
    if app_offer:   # the offer never contradicts the depth rule, in the same unit
        assert bootstrap.install_path_problem(path, long_paths=False)
        assert bootstrap.install_path_problem(path, long_paths=True) == ""
    if omnivoice_offer:
        assert ov.install_depth_problem(path, long_paths=False)
        assert ov.install_depth_problem(path, long_paths=True) == ""
    if length > APP.long_paths:
        message = bootstrap.install_path_problem(path, long_paths=False)
        assert "would not be enough" in message and "Or switch on" not in message
    page = lp.offer_text(found, omnivoice_only=omnivoice_offer)
    assert f"whose path is {length} characters long" in page["body"], "the page states the Windows length"


def test_the_fresh_process_proof_is_asked_at_depths_counted_in_the_same_unit(as_windows, monkeypatch):
    """R2: where code points say "no long paths needed" but Windows units say otherwise, the fresh-process proof is
    asked, at depths measured in Windows units; ASCII exactly at the ordinary limit is never probed."""
    asked = []

    def spawn(python, base, file_chars, native_chars, timeout_s):
        asked.append((base, file_chars, native_chars))  # a stand-in: it touches no filesystem
        return dict(WORKS)

    monkeypatch.setattr(lp, "_spawn_probe", spawn)
    assert bootstrap.long_path_runtime_problem(Lines(), synthetic_folder(APP.default)) == "" and asked == []
    wide = synthetic_folder(APP.default + 2, 2)
    assert len(wide) == APP.default, "within the ordinary limit by Python's count: the proof used to be skipped"
    assert bootstrap.long_path_runtime_problem(Lines(), wide) == ""
    (base, file_chars, native_chars), = asked
    deepest = max(bootstrap.DEEPEST_FILE_CHARS, ov.DEEPEST_FILE_CHARS)  # (and Chatterbox Turbo's until v0.9.0 P01-D)
    units = APP.default + 2
    assert (file_chars, native_chars) == (units + deepest, units + bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS)
    assert base.startswith(wide) and not os.path.lexists(base)


def test_a_wide_folder_is_not_waved_through_the_proof_by_a_code_point_count():
    """R2: 79 code points but 83 Windows units: with the installation's deepest file (180, OmniVoice's since v0.9.0
    P03-C) that is past 259, so long paths are needed -- and a new process without them is a refusal, not a pass."""
    root = synthetic_folder(83, 4)
    assert len(root) + 180 <= lp.WINDOWS_MAX_PATH < utf16(root) + 180
    result, seen = proof(root, dict(WORKS, process_long_paths=False), setting=False,
                         deepest_file=max(bootstrap.DEEPEST_FILE_CHARS, ov.DEEPEST_FILE_CHARS),
                         deepest_native=bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS)
    assert not result.ok and not result.restart_needed and "not switched on" in result.message
    (_python, _base, file_chars, native_chars), = seen
    assert (file_chars, native_chars) == (83 + 180, 83 + 143)  # 140 before v0.9.0 P03-D measured the base's 139
    assert (result.facts["file_chars"], result.facts["native_chars"]) == (file_chars, native_chars)


# --------------------------------------------------------------------------- reading the setting
class FakeRegistry:
    """Stands in for ``winreg``. It has no function that writes, so a write attempt is an AttributeError."""

    HKEY_LOCAL_MACHINE, KEY_READ, REG_DWORD, REG_SZ = "HKLM", 0x20019, 4, 1

    def __init__(self, value=None, kind=4, *, key_error=None):
        self.value, self.kind, self.key_error, self.opened = value, kind, key_error, []

    def OpenKey(self, hive, path, reserved=0, access=None):  # noqa: N802 - winreg's own name
        self.opened.append((hive, path, access))
        if self.key_error:
            raise self.key_error
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def QueryValueEx(self, key, name):  # noqa: N802
        assert name == "LongPathsEnabled"
        if self.value is None:
            raise FileNotFoundError(2, "value not found")
        return self.value, self.kind


@pytest.mark.parametrize("registry, expected", [
    (FakeRegistry(1), True),
    (FakeRegistry(0), False),
    (FakeRegistry(None), False),                       # the value is not there: Windows' default, off
    (FakeRegistry(2), False),                          # only 1 means on
    (FakeRegistry("1", kind=1), False),                # only a DWORD counts
    (FakeRegistry(key_error=PermissionError(5, "denied")), None),   # unreadable: not "off", and never changed
])
def test_the_setting_is_read_with_a_read_only_handle_and_on_off_absent_unreadable_are_told_apart(
        monkeypatch, registry, expected):
    monkeypatch.setattr(lp.sys, "platform", "win32")
    monkeypatch.setattr(lp, "_winreg", lambda: registry)
    assert lp.read_setting() is expected
    assert registry.opened == [("HKLM", r"SYSTEM\CurrentControlSet\Control\FileSystem", FakeRegistry.KEY_READ)]


def test_off_windows_there_is_no_setting_and_nothing_to_enable(monkeypatch):
    monkeypatch.setattr(lp.sys, "platform", "linux")
    assert lp.read_setting() is None
    assert lp.enable(run_elevated=lambda *a, **k: pytest.fail("ran")).state == lp.UNSUPPORTED


@windows_only
def test_this_computer_s_setting_can_be_read_and_reading_it_changes_nothing():
    before = lp.read_setting()
    assert before in (True, False)
    assert lp.read_setting() is before


# --------------------------------------------------------------------------- the elevated helper
def test_the_elevated_command_is_one_constant_and_nothing_can_be_passed_into_it():
    assert lp.ELEVATED_ARGUMENTS == ("add", r"HKLM\SYSTEM\CurrentControlSet\Control\FileSystem", "/v",
                                     "LongPathsEnabled", "/t", "REG_DWORD", "/d", "1", "/f")
    assert lp.elevated_parameters() == (r"add HKLM\SYSTEM\CurrentControlSet\Control\FileSystem /v LongPathsEnabled "
                                        "/t REG_DWORD /d 1 /f")
    assert list(inspect.signature(lp.elevated_parameters).parameters) == []
    # the public entry takes a window handle and test seams only: no command, no path, no value
    assert set(inspect.signature(lp.enable).parameters) == {"window", "read", "run_elevated", "reg_exe"}
    assert all(p.kind is inspect.Parameter.KEYWORD_ONLY for p in inspect.signature(lp.enable).parameters.values())


@windows_only
def test_reg_exe_comes_from_the_system_directory_windows_reports_never_from_path_or_the_environment(
        monkeypatch, tmp_path):
    (tmp_path / "reg.exe").write_bytes(b"not the real one")
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("SystemRoot", str(tmp_path))
    monkeypatch.setenv("windir", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    found = lp.system_reg_exe()
    assert found is not None and found.name.lower() == "reg.exe" and found.is_file()
    assert tmp_path not in found.parents and found.parent.name.lower() == "system32"


class Elevation:
    """A stand-in for Windows' consent prompt and the elevated ``reg.exe``: records every start it is asked for."""

    def __init__(self, outcome, *, sets=None, registry=None):
        self.outcome, self.sets, self.registry, self.calls = outcome, sets, registry, []

    def __call__(self, executable, parameters, *, window=0):
        self.calls.append((executable, parameters, window))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        if self.sets is not None:
            self.registry["value"] = self.sets
        return self.outcome


def change(outcome, *, before=False, sets=None, reg=Path(r"C:\Windows\System32\reg.exe")):
    registry = {"value": before}
    elevation = Elevation(outcome, sets=sets, registry=registry)
    result = lp.enable(window=77, read=lambda: registry["value"], run_elevated=elevation, reg_exe=lambda: reg)
    return result, elevation, registry


@pytest.fixture
def on_windows(monkeypatch):
    monkeypatch.setattr(lp.sys, "platform", "win32")


def test_a_setting_that_is_already_on_is_reported_and_nothing_is_run(on_windows):
    result, elevation, registry = change(("ran", 0), before=True)
    assert result.state == lp.ALREADY_ENABLED and elevation.calls == [] and registry == {"value": True}


def test_an_approved_change_runs_exactly_the_constant_command_once_and_is_read_back(on_windows):
    result, elevation, registry = change(("ran", 0), sets=True)
    assert result.state == lp.ENABLED and registry == {"value": True}
    assert elevation.calls == [(r"C:\Windows\System32\reg.exe", lp.elevated_parameters(), 77)]


@pytest.mark.parametrize("outcome, state, words", [
    (("cancelled", 1223), lp.CANCELLED, "declined or closed"),          # the person said No, or closed the prompt
    (("refused", 5), lp.DENIED, "administrator"),                       # a standard account with no administrator
    (("refused", 1260), lp.DENIED, "organisation"),                     # elevation blocked by an organisation's policy
    (("refused", 740), lp.DENIED, "administrator"),
    (("ran", 1), lp.FAILED, "reported an error"),                       # the registry refused the write
    (("ran", 0), lp.NOT_CHANGED, "put it back"),                        # written, and reverted (a managed computer)
    (("timeout", 0), lp.FAILED, "did not finish"),
    (OSError(87, "the parameter is incorrect"), lp.FAILED, "could not start"),
])
def test_every_refusal_is_a_sentence_with_nothing_retried_and_the_setting_left_as_it_was(
        on_windows, outcome, state, words):
    result, elevation, registry = change(outcome)
    assert result.state == state and words in result.message
    assert registry == {"value": False}, "nothing was changed"
    assert len(elevation.calls) == 1, "asked once: never retried, never another route"
    assert elevation.calls[0][:2] == (r"C:\Windows\System32\reg.exe", lp.elevated_parameters())
    assert "changed" in result.message or "touched" in result.message or "still off" in result.message


def test_a_setting_that_cannot_be_read_or_a_missing_reg_exe_is_never_changed(on_windows):
    result, elevation, _registry = change(("ran", 0), before=None)
    assert result.state == lp.FAILED and "could not be read" in result.message and elevation.calls == []
    result, elevation, registry = change(("ran", 0), reg=None)
    assert result.state == lp.FAILED and "reg.exe" in result.message and elevation.calls == []
    assert registry == {"value": False}


def test_a_registry_tool_that_fails_but_whose_value_reads_on_is_judged_by_the_value(on_windows):
    result, _elevation, registry = change(("ran", 1), sets=True)
    assert result.state == lp.ENABLED and registry == {"value": True}


def test_the_real_elevated_runner_is_shut_for_the_whole_suite(on_windows):
    """The guard in conftest: reaching the real ShellExecuteExW from a test fails loudly instead of prompting."""
    with pytest.raises(AssertionError, match="real Windows elevation prompt"):
        lp.enable(read=lambda: False, reg_exe=lambda: Path(r"C:\Windows\System32\reg.exe"))


# --------------------------------------------------------------------------- proving it in a fresh process
WORKS = {"process_long_paths": True, "file": {"ok": True}, "pip": {"ok": True}, "native": {"ok": True}}


def proof(root, facts, *, scratch=None, setting=True, deepest_file=176, deepest_native=136):
    """``verify_runtime`` on *root* with a stand-in for the fresh-process probe; the result and what it was asked.

    R3: *root* is SYNTHETIC unless *scratch* -- the test's own ``tmp_path`` -- is given. A synthetic root gets a
    stand-in that touches no filesystem at all (and the module's tripwire refuses any write under it). Only inside
    *scratch* does the stand-in leave what an interrupted real probe leaves (its folder and a file), and it first
    checks that this folder really is inside that scratch."""
    seen = []

    def spawn(python, base, file_chars, native_chars, timeout_s):
        seen.append((python, base, file_chars, native_chars))
        if scratch is not None:
            assert Path(base).resolve().is_relative_to(Path(scratch).resolve()), f"{base} is outside {scratch}"
            Path(base).mkdir(parents=True)            # what a real probe leaves when it is interrupted
            (Path(base) / "left-behind.txt").write_text("x", encoding="utf-8")
        return facts

    result = lp.verify_runtime(root, deepest_file=deepest_file, deepest_native=deepest_native, python="base-python",
                               spawn=spawn, read=lambda: setting)
    return result, seen


def test_the_proof_asks_a_new_process_at_the_installation_s_real_depth_and_removes_what_it_made(tmp_path):
    result, seen = proof(tmp_path, dict(WORKS), scratch=tmp_path)
    assert result.ok and not result.restart_needed
    (python, base, file_chars, native_chars), = seen
    assert python == "base-python"
    assert Path(base).parent == tmp_path / "files" / "runtime-data" and Path(base).name.startswith(lp.PROBE_PREFIX)
    assert (file_chars, native_chars) == (utf16(str(tmp_path)) + 176, utf16(str(tmp_path)) + 136)
    assert list((tmp_path / "files" / "runtime-data").iterdir()) == [], "its own folder is removed again"


def test_the_proof_removes_only_the_one_folder_it_made(tmp_path):
    """An earlier check's leftover, and everything else in runtime-data, is none of its business."""
    data = tmp_path / "files" / "runtime-data"
    earlier = data / (lp.PROBE_PREFIX + "earlier0")
    earlier.mkdir(parents=True)
    (earlier / "somebody-elses.txt").write_text("keep", encoding="utf-8")
    (data / "settings.json").write_text("{}", encoding="utf-8")
    result, _seen = proof(tmp_path, dict(WORKS), scratch=tmp_path)
    assert result.ok and (earlier / "somebody-elses.txt").read_text(encoding="utf-8") == "keep"
    assert sorted(entry.name for entry in data.iterdir()) == [lp.PROBE_PREFIX + "earlier0", "settings.json"]


class Interrupted(BaseException):
    """The person closing setup while the check runs (not an ``Exception``: nothing on the way may swallow it)."""


def test_an_interrupted_or_failed_probe_has_its_one_folder_removed_and_nothing_else(tmp_path):
    """The failure and interruption paths: whatever ends the probe early, ``verify_runtime`` removes the folder it
    made, keeps everything else, and lets the interruption through."""
    data = tmp_path / "files" / "runtime-data"
    data.mkdir(parents=True)
    (data / "settings.json").write_text("{}", encoding="utf-8")
    for ending in (Interrupted(), RuntimeError("the check crashed")):
        made = []

        def spawn(python, base, file_chars, native_chars, timeout_s):
            assert Path(base).resolve().is_relative_to(tmp_path.resolve())
            Path(base).mkdir(parents=True)
            (Path(base) / "half-written.txt").write_text("x", encoding="utf-8")
            made.append(base)
            raise ending

        with pytest.raises(type(ending)):
            lp.verify_runtime(tmp_path, deepest_file=176, deepest_native=136, python="p", spawn=spawn,
                              read=lambda: True)
        assert len(made) == 1 and not os.path.lexists(made[0])
        assert sorted(entry.name for entry in data.iterdir()) == ["settings.json"]


def old_stand_in(asked: list):
    """The probe stand-in as it was before R3: it made the probe's folder wherever ``verify_runtime`` put it."""
    def spawn(python, base, file_chars, native_chars, timeout_s):
        asked.append(base)
        Path(base).mkdir(parents=True)
        (Path(base) / "left-behind.txt").write_text("x", encoding="utf-8")
        return dict(WORKS)
    return spawn


@pytest.mark.parametrize("length, wide", [(100, 0), (60, 0), (150, 1)])
def test_negative_control_the_old_stand_in_is_refused_before_it_writes_below_a_synthetic_root(
        synthetic_roots_are_never_written, tmp_path, length, wide):
    """R3's negative control. The stand-in as it was, pointed at the synthetic roots the old tests used (100 and 60
    characters) and at one no earlier run can have made, is refused by this module's guard BEFORE anything is
    created; the guard records the attempt (checked when the test ends). The same stand-in in the test's own scratch
    -- the no-change control -- writes, and ``verify_runtime`` removes exactly the folder it made."""
    root = synthetic_folder(length, wide)
    existed = os.path.lexists(root)  # read only: leftovers of earlier runs are never touched, let alone removed
    synthetic_roots_are_never_written.expect_refusal = True
    asked: list = []
    with pytest.raises(PermissionError, match="write tripwire"):
        lp.verify_runtime(root, deepest_file=176, deepest_native=136, python="p", spawn=old_stand_in(asked),
                          read=lambda: True)
    assert len(asked) == 1 and Path(asked[0]).is_relative_to(Path(root))
    assert not os.path.lexists(asked[0]) and os.path.lexists(root) is existed, "nothing was created or removed"

    asked.clear()
    result = lp.verify_runtime(tmp_path, deepest_file=176, deepest_native=136, python="p", spawn=old_stand_in(asked),
                               read=lambda: True)
    assert result.ok and Path(asked[0]).parent == tmp_path / "files" / "runtime-data"
    assert list((tmp_path / "files" / "runtime-data").iterdir()) == []


def test_a_probe_that_made_nothing_leaves_nothing_to_remove_and_nothing_is_attempted(tmp_path, monkeypatch):
    """With no folder made (the suite's stand-in probe, or a probe that never started), no deletion is even tried."""
    monkeypatch.setattr(lp, "_remove_tree", lambda path: pytest.fail(f"tried to remove {path}"))
    result = lp.verify_runtime(tmp_path, deepest_file=176, deepest_native=136, python="p",
                               spawn=lambda *a: dict(WORKS), read=lambda: True)
    assert result.ok and not (tmp_path / "files").exists()


def test_a_value_of_1_that_new_processes_do_not_have_yet_means_restart_windows():
    facts = dict(WORKS, process_long_paths=False, file={"ok": False, "error": "FileNotFoundError"})
    result, _seen = proof(synthetic_folder(100), facts, setting=True)
    assert not result.ok and result.restart_needed
    assert result.message == lp.RESTART_MESSAGE and "Restart Windows" in result.message
    assert "Nothing was installed" in result.message


def test_a_setting_that_reads_off_again_is_not_a_restart_question():
    """A managed computer put it back: the new process has no long paths and the value reads off."""
    facts = dict(WORKS, process_long_paths=False, file={"ok": False})
    result, _seen = proof(synthetic_folder(100), facts, setting=False)
    assert not result.ok and not result.restart_needed
    assert "not switched on" in result.message and lp.SHORT_FOLDER_EXAMPLE in result.message


@pytest.mark.parametrize("broken, words", [
    ("file", "a file could not be written"),
    ("pip", "a package could not be installed"),
    ("native", "a program library could not be loaded"),
])
def test_long_paths_that_are_on_but_do_not_work_for_files_packages_or_libraries_stop_setup(broken, words):
    facts = dict(WORKS)
    facts[broken] = {"ok": False, "error": "WinError 206"}
    result, _seen = proof(synthetic_folder(100), facts)
    assert not result.ok and words in result.message and "WinError 206" in result.message
    assert "Nothing was installed" in result.message


def test_a_probe_that_cannot_run_or_answer_is_a_refusal_not_a_pass():
    result, _seen = proof(synthetic_folder(100), {"error": "the check gave no answer (exit 1)"})
    assert not result.ok and "could not check" in result.message


def test_where_the_depth_stays_within_windows_ordinary_limit_long_paths_are_not_demanded():
    facts = dict(WORKS, process_long_paths=False)
    result, _seen = proof(synthetic_folder(60), facts, setting=False, deepest_file=172)
    assert result.ok, "60 + 172 is within 259: nothing here needs long paths"


@windows_only
def test_the_real_probe_writes_installs_and_loads_at_the_asked_depth_in_its_own_folder(tmp_path):
    """The probe's own code, for real, in the test's folder: a file, a pip-installed package and a native library at an
    exact path length. Past Windows' ordinary limit the file and the package need long paths in THIS process and must
    say so truthfully either way; a native library is only asked for within the limit, where it must load."""
    base = str(tmp_path / "p")
    within = min(lp.WINDOWS_MAX_PATH, utf16(base) + 110)
    facts = lp._probe(base, within, within)
    assert facts["file"] == {"ok": True, "chars": within}
    assert facts["pip"] == {"ok": True, "chars": within}, facts["pip"]
    assert facts["native"]["ok"] is True and facts["native"]["chars"] == within, facts["native"]
    assert not os.path.exists(base), "the probe removes its own folder"

    beyond = lp.WINDOWS_MAX_PATH + 30
    facts = lp._probe(base, beyond, within)
    assert facts["file"]["chars"] == beyond
    assert facts["file"]["ok"] is facts["process_long_paths"], "true to what this process can really do"
    assert facts["pip"]["ok"] is facts["process_long_paths"], facts["pip"]
    assert not os.path.exists(base)


@windows_only
def test_the_real_probe_measures_a_folder_with_wide_characters_in_windows_units(tmp_path):
    """R2, for real: below a folder whose name holds two U+1F4DA, the probe's file, package and native library are made
    at exactly the asked depth in Windows units, and it reports that depth -- in the test's own folder."""
    base = str(tmp_path / ("w" + BOOK * 2))
    within = min(lp.WINDOWS_MAX_PATH, utf16(base) + 110)
    facts = lp._probe(base, within, within)
    assert facts["file"] == {"ok": True, "chars": within}, facts["file"]
    assert facts["pip"] == {"ok": True, "chars": within}, facts["pip"]
    assert facts["native"]["ok"] is True and facts["native"]["chars"] == within, facts["native"]
    assert not os.path.exists(base), "the probe removes its own folder"


@windows_only
def test_the_probe_runs_as_a_program_in_a_new_process_and_prints_its_facts(tmp_path):
    base = str(tmp_path / "q")
    within = min(lp.WINDOWS_MAX_PATH, utf16(base) + 110)
    done = subprocess.run([sys.executable, "-I", "-B", lp.__file__, "--probe", base, str(within), str(within)],
                          capture_output=True, text=True, timeout=240)
    assert done.returncode == 0, done.stderr
    import json
    facts = json.loads(done.stdout.splitlines()[-1])
    assert facts["file"]["ok"] and facts["pip"]["ok"] and facts["native"]["ok"], facts
    assert set(facts) >= {"python", "process_long_paths", "file", "pip", "native"}


def windows_path_of_length(base: str, total: int, leaf: str) -> str:
    """``lp.path_of_length`` as it runs on Windows: the same code, given Windows' path module (``ntpath``) as its ``os``.
    The function joins with the host's ``os.path`` because the probe it builds paths for runs on the host; this test's
    expectations (a ``C:\\`` base, ``\\`` separators) are Windows', so the code is given Windows' path module rather than
    the expectations being bent to the host's. (The test below checks the same function with the host's separator.) On
    Windows ``ntpath`` is ``os.path`` and nothing differs; any other ``os`` attribute the function came to use would
    fail here instead of quietly answering for the host."""
    function = lp.path_of_length
    windows_os = types.SimpleNamespace(path=ntpath, sep=ntpath.sep)
    scope = {**function.__globals__, "os": windows_os}
    return types.FunctionType(function.__code__, scope, function.__name__, function.__defaults__)(base, total, leaf)


@pytest.mark.parametrize("total", [5, 40, 41, 42, 100, 141, 142, 143, 260, 300, 505])
def test_a_probe_path_is_exactly_as_long_as_asked(total):
    base = "C:\\some\\base"
    made = windows_path_of_length(base, total, "leaf.pyd")
    shortest = len(base) + 1 + len("leaf.pyd")
    assert len(made) == max(total, shortest) and made.startswith(base + "\\") and made.endswith("leaf.pyd")
    assert all(0 < len(part) <= 100 for part in made[len(base) + 1:].split("\\")[:-1])


@pytest.mark.parametrize("wide", [1, 3])
@pytest.mark.parametrize("total", [40, 141, 142, 260, 300])
def test_a_probe_path_below_a_wide_folder_is_exactly_as_long_as_asked_in_windows_units(total, wide):
    """R2: the fresh-process probe builds its paths to the asked depth in the same unit the limits use."""
    base = "C:\\some\\b" + BOOK * wide
    made = lp.path_of_length(base, total, "leaf.pyd")
    shortest = utf16(base) + 1 + len("leaf.pyd")
    assert utf16(made) == max(total, shortest) and made.startswith(base + os.sep) and made.endswith("leaf.pyd")


# --------------------------------------------------------------------------- setup and repair: the preflight
class Lines:
    def __init__(self):
        self.lines = []

    def line(self, text):
        self.lines.append(text)


def test_a_folder_that_does_not_need_long_paths_is_never_probed(monkeypatch):
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    monkeypatch.setattr(lp, "_spawn_probe", lambda *a: pytest.fail("probed a folder that needs no long paths"))
    assert bootstrap.long_path_runtime_problem(Lines(), synthetic_folder(APP.default)) == ""
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", False)
    assert bootstrap.long_path_runtime_problem(Lines(), synthetic_folder(120)) == ""


def test_a_folder_that_needs_long_paths_is_proved_at_the_installation_s_depth_before_setup_goes_on(monkeypatch):
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    asked = []

    def spawn(python, base, file_chars, native_chars, timeout_s):
        asked.append((python, file_chars, native_chars))
        return dict(WORKS)

    monkeypatch.setattr(lp, "_spawn_probe", spawn)
    log = Lines()
    deep = synthetic_folder(APP.default + 1)
    assert bootstrap.long_path_runtime_problem(log, deep) == ""
    assert asked == [(sys.executable, utf16(deep) + max(bootstrap.DEEPEST_FILE_CHARS, ov.DEEPEST_FILE_CHARS),
                      utf16(deep) + bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS)]  # (Chatterbox's file too until P01-D)
    assert any("checked in a new process and working" in line for line in log.lines)


def test_setup_and_repair_stop_before_touching_anything_when_long_paths_do_not_really_work(monkeypatch):
    """The registry says "on", the depth rule therefore passes, and a new process cannot use long paths: both setup
    and repair refuse with the restart sentence, before the engine lease, before any environment is touched."""
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    monkeypatch.setattr(bootstrap, "REPO_ROOT", Path(synthetic_folder(100)))
    monkeypatch.setattr(bootstrap, "windows_long_paths_enabled", lambda: True)
    monkeypatch.setattr(lp, "read_setting", lambda: True)
    monkeypatch.setattr(lp, "_spawn_probe", lambda *a: dict(WORKS, process_long_paths=False, file={"ok": False}))
    monkeypatch.setattr(lp, "_remove_tree", lambda path: None)
    monkeypatch.setattr(bootstrap, "_take_engine_lease", lambda *a, **k: pytest.fail("setup went ahead"))
    log = Lines()
    assert bootstrap.install_path_problem() == "", "the depth rule itself accepts this folder with long paths on"
    assert bootstrap.run_setup(lambda *a: None, log) == (False, lp.RESTART_MESSAGE)
    assert bootstrap.repair_venv(log, headless=True) == (False, lp.RESTART_MESSAGE)
    assert any("NOT working" in line for line in log.lines)


def test_the_depth_rule_is_asked_first_and_its_refusal_is_never_softened_by_the_probe(monkeypatch):
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    monkeypatch.setattr(bootstrap, "REPO_ROOT", Path(synthetic_folder(APP.long_paths + 1)))
    monkeypatch.setattr(bootstrap, "windows_long_paths_enabled", lambda: True)
    monkeypatch.setattr(lp, "_spawn_probe", lambda *a: pytest.fail("the probe was asked about a refused folder"))
    monkeypatch.setattr(bootstrap, "_take_engine_lease", lambda *a, **k: pytest.fail("setup went ahead"))
    ok, message = bootstrap.run_setup(lambda *a: None, Lines())
    assert ok is False and "too long for Windows" in message


# --------------------------------------------------------------------------- the first-run window
def labels(window) -> str:
    return "\n".join(str(w.cget("text")) for w in descendants(window) if isinstance(w, ttk.Label) and w.winfo_ismapped())


def button(window, text):
    return next((w for w in descendants(window) if isinstance(w, ttk.Button) and str(w.cget("text")) == text
                 and w.winfo_ismapped()), None)


def checkbox(window, starts):
    return next(w for w in descendants(window) if isinstance(w, ttk.Checkbutton) and str(w.cget("text")).startswith(starts))


@pytest.fixture
def window_at(monkeypatch, tk_root, setup_log, native_theme):
    """Run the real first-run window for an app folder of a given length and long-path setting; *script* drives it."""
    def run(length, enabled, script, *, change=None, proof_result=None):
        real_assess = lp.assess
        seen = {"setup": [], "relaunch": 0, "changes": 0, "proofs": 0, "exit": None}
        monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
        monkeypatch.setattr(lp, "assess", lambda root, app, **k: real_assess(synthetic_folder(length), app, enabled=enabled))

        def fake_enable(*, window=0):
            seen["changes"] += 1
            return change

        def fake_proof(root=None):
            seen["proofs"] += 1
            return proof_result

        def fake_setup(progress, log):
            seen["setup"].append(True)
            return False, "stopped by the test"

        monkeypatch.setattr(lp, "enable", fake_enable)
        monkeypatch.setattr(bootstrap, "prove_long_paths", fake_proof)
        monkeypatch.setattr(bootstrap, "run_setup", fake_setup)
        monkeypatch.setattr(bootstrap, "relaunch_setup", lambda: seen.__setitem__("relaunch", seen["relaunch"] + 1) or 0)
        monkeypatch.setattr(bootstrap, "optional_estimates", lambda: {})
        from tkinter import messagebox
        monkeypatch.setattr(messagebox, "showerror", lambda *a, **k: None)
        run_as_toplevel(monkeypatch, tk_root, script)
        seen["exit"] = bootstrap.run_with_gui()
        return seen

    return run


def test_a_folder_too_deep_for_default_windows_is_shown_the_two_ways_forward_before_anything_else(window_at):
    shown = {}

    def script(window):
        settle(window)
        shown["text"] = labels(window)
        shown["begin"] = button(window, "Begin Setup")
        shown["buttons"] = [button(window, "Close - I will move the app"), button(window, "Switch on Windows long paths...")]
        shown["skip"] = button(window, "Continue without OmniVoice")
        shown["buttons"][0].invoke()        # A: I will move the app

    seen = window_at(100, False, script)
    text = shown["text"]
    assert "too long for Windows as it is set up" in text and "100 characters" in text and synthetic_folder(100) in text
    assert f"{APP.default} characters or fewer" in text and f"limit of {APP.long_paths}" in text
    assert "A. Move the app to a shorter folder (recommended)" in text and lp.SHORT_FOLDER_EXAMPLE in text
    assert "B. Switch on Windows long paths" in text and "for the whole computer" in text
    assert "administrator's approval" in text and "restart" in text
    assert "No packages or voices have been downloaded" in text
    assert shown["begin"] is None, "the welcome page is not shown: nothing can be started from here"
    assert all(shown["buttons"]) and shown["skip"] is None
    assert text.index("A. Move") < text.index("B. Switch on")
    assert seen["changes"] == 0 and seen["setup"] == [] and seen["relaunch"] == 0, "choosing A changes nothing"
    assert seen["exit"] == bootstrap.setup_exit_code(started=False, done=False, ok=False)


def test_between_the_two_limits_the_page_says_omnivoice_still_cannot_be_installed_here(window_at):
    shown = {}

    def script(window):
        settle(window)
        shown["text"] = labels(window)
        button(window, "Close - I will move the app").invoke()

    window_at(OMNI.long_paths + 1, False, script)
    assert "Even with long paths on, the OmniVoice voices cannot be installed in this folder" in shown["text"]
    assert f"{OMNI.long_paths} characters or fewer" in shown["text"]


@pytest.mark.parametrize("length, enabled", [
    (APP.long_paths + 1, False),     # too long even with long paths: no ineffective offer; setup's own rule refuses it
    (APP.default, False),            # fits as Windows comes
    (100, True),                     # long paths already on
    (100, None),                     # the setting cannot be read: never offered a change
])
def test_where_a_change_could_not_help_or_is_not_needed_the_welcome_page_is_shown_and_nothing_is_offered(
        window_at, length, enabled):
    shown = {}

    def script(window):
        settle(window)
        shown["offer"] = button(window, "Switch on Windows long paths...")
        shown["begin"] = button(window, "Begin Setup")
        window.destroy()

    seen = window_at(length, enabled, script)
    assert shown["offer"] is None and shown["begin"] is not None
    assert seen["changes"] == 0 and seen["relaunch"] == 0


@pytest.mark.parametrize("state, message", [
    (lp.CANCELLED, "The Windows permission prompt was declined or closed, so nothing was changed."),
    (lp.DENIED, "Windows did not allow the change (error 5): it needs an administrator's approval."),
    (lp.NOT_CHANGED, "The change was made, but Windows still shows the setting as off"),
    (lp.FAILED, "Windows' registry tool reported an error (1) and the setting is still off."),
])
def test_a_declined_denied_or_failed_change_leaves_setup_where_it_was_and_both_ways_open(window_at, state, message):
    shown = {}

    def script(window):
        settle(window)
        button(window, "Switch on Windows long paths...").invoke()
        pump_until(window, lambda: message in labels(window), "the result is shown")
        shown["text"] = labels(window)
        shown["again"] = button(window, "Switch on Windows long paths...")
        shown["move"] = button(window, "Close - I will move the app")
        shown["states"] = (str(shown["again"].cget("state")), str(shown["move"].cget("state")))
        shown["begin"] = button(window, "Begin Setup")
        shown["move"].invoke()

    seen = window_at(100, False, script, change=lp.EnableResult(state, message, 5))
    assert "You can still move the app to a shorter folder (A)." in shown["text"]
    assert shown["states"] == ("normal", "normal") and shown["begin"] is None
    assert seen["changes"] == 1 and seen["proofs"] == 0, "nothing to prove: nothing changed"
    assert seen["setup"] == [] and seen["relaunch"] == 0, "setup did not go on"
    assert seen["exit"] == bootstrap.setup_exit_code(started=False, done=False, ok=False)


def test_a_change_that_reads_back_and_works_in_a_new_process_restarts_setup_in_a_new_process(window_at):
    def script(window):
        settle(window)
        button(window, "Switch on Windows long paths...").invoke()
        pump_until(window, lambda: not window.winfo_exists() or "Setup starts again" in labels(window), "the result")

    seen = window_at(100, False, script, change=lp.EnableResult(lp.ENABLED, "Windows long paths are now switched on."),
                     proof_result=lp.ProbeResult(True, False, "Long paths work in this folder."))
    assert (seen["changes"], seen["proofs"], seen["relaunch"]) == (1, 1, 1)
    assert seen["setup"] == [], "this process, which cannot see the new setting, installs nothing itself"
    assert seen["exit"] == 0, "the new process's exit code is this one's"


def test_a_change_that_reads_back_but_does_not_work_yet_asks_for_a_restart_and_goes_no_further(window_at):
    shown = {}

    def script(window):
        settle(window)
        button(window, "Switch on Windows long paths...").invoke()
        pump_until(window, lambda: "Restart Windows" in labels(window), "the restart sentence")
        shown["text"] = labels(window)
        shown["again"] = next(w for w in descendants(window) if isinstance(w, ttk.Button)
                              and str(w.cget("text")) == "Switch on Windows long paths...")
        shown["state"] = str(shown["again"].cget("state"))
        shown["begin"] = button(window, "Begin Setup")
        button(window, "Close").invoke()

    seen = window_at(100, False, script, change=lp.EnableResult(lp.ENABLED, "Windows long paths are now switched on."),
                     proof_result=lp.ProbeResult(False, True, lp.RESTART_MESSAGE))
    assert lp.RESTART_MESSAGE in shown["text"]
    assert shown["state"] == "disabled", "the setting is on: offering it again would mean nothing"
    assert shown["begin"] is None
    assert seen["relaunch"] == 0 and seen["setup"] == [], "setup does not continue until long paths really work"
    assert seen["exit"] == bootstrap.setup_exit_code(started=False, done=False, ok=False)


def test_where_only_omnivoice_is_too_deep_the_question_comes_when_omnivoice_is_chosen_and_setup_can_go_on_without_it(
        window_at):
    shown = {}

    def script(window):
        settle(window)
        shown["first"] = button(window, "Switch on Windows long paths...")
        box = checkbox(window, "OmniVoice")
        box.invoke()
        assert "selected" in box.state()
        button(window, "Begin Setup").invoke()
        settle(window)
        shown["text"] = labels(window)
        shown["skip"] = button(window, "Continue without OmniVoice")
        shown["skip"].invoke()
        pump_until(window, lambda: bool(shown.get("done")) or not window.winfo_exists()
                   or button(window, "Close") is not None, "setup started and reported")
        shown["still_chosen"] = "selected" in box.state()

    seen = window_at(OMNI.default + 1, False, script)
    assert shown["first"] is None, "the app fits: nothing is asked until OmniVoice is chosen"
    assert "OmniVoice needs a shorter folder, or Windows long paths" in shown["text"]
    assert f"the OmniVoice voices need a folder path of {OMNI.default} characters or fewer" in shown["text"]
    assert shown["skip"] is not None and shown["still_chosen"] is False
    assert seen["setup"] == [True], "setup went on, without OmniVoice"
    assert seen["changes"] == 0 and seen["relaunch"] == 0


def test_without_omnivoice_chosen_that_folder_is_set_up_with_no_question_at_all(window_at):
    def script(window):
        settle(window)
        button(window, "Begin Setup").invoke()
        pump_until(window, lambda: button(window, "Close") is not None, "setup started and reported")
        assert button(window, "Switch on Windows long paths...") is None

    seen = window_at(OMNI.default + 1, False, script)
    assert seen["setup"] == [True] and seen["changes"] == 0


def test_the_worker_of_the_page_reports_through_a_queue_and_proves_only_a_change_that_reads_back():
    results: "queue.Queue" = queue.Queue()
    proofs = []
    good = lp.ProbeResult(True, False, "ok")
    lp._change_and_prove(lambda window: lp.EnableResult(lp.CANCELLED, "no"), lambda: proofs.append(1) or good, 5, results)
    assert results.get_nowait() == (lp.EnableResult(lp.CANCELLED, "no"), None) and proofs == []
    lp._change_and_prove(lambda window: lp.EnableResult(lp.ENABLED, "yes"), lambda: proofs.append(1) or good, 5, results)
    assert results.get_nowait() == (lp.EnableResult(lp.ENABLED, "yes"), good) and proofs == [1]

    def explode(window):
        raise RuntimeError("boom")

    lp._change_and_prove(explode, None, 5, results)
    result, found = results.get_nowait()
    assert result.state == lp.FAILED and "boom" in result.message and found is None


def test_setup_started_again_runs_this_same_program_with_the_same_arguments_and_returns_its_exit_code(monkeypatch):
    calls = []
    monkeypatch.setattr(bootstrap.subprocess, "call", lambda command, **k: calls.append((command, k)) or 7)
    monkeypatch.setattr(sys, "argv", ["bootstrap.py", "--skip-kokoro-download"])
    assert bootstrap.relaunch_setup() == 7
    (command, options), = calls
    # P04-B/C: the program both launchers start (their BOOTSTRAP) is the bootstrap's entry, not bootstrap.py itself.
    entry = REPO / "src" / "act" / "runtime" / "bootstrap" / "__main__.py"
    assert entry.is_file()
    assert command == [sys.executable, str(entry), "--skip-kokoro-download"]
    assert options == {"cwd": str(bootstrap.REPO_ROOT)}


# --------------------------------------------------------------------------- the README says what the code does
def section() -> str:
    start = README.index("### " + lp.README_SECTION)
    return README[start:README.index("\n## ", start)]


#: v0.8.2 Phase 7: the README became a user guide; the release notes and verification records of v0.7.3 to v0.8.1 it
#: held moved, verbatim, to this file (still pinned below, where their facts now live).
RELEASE_HISTORY = (REPO / "files" / "release-history" / "ACT-README-Release-History-v0.7.3-to-v0.8.1.md").read_text(
    encoding="utf-8")


def test_the_readme_has_the_path_length_section_in_the_windows_instructions_before_the_first_run():
    assert README.count(lp.README_SECTION) == 1
    assert README.index("## Windows: unblock, extract and start") < README.index("### " + lp.README_SECTION) \
        < README.index("## macOS: extract, open and start") < README.index("## First run")


def test_the_readme_states_the_limits_the_installer_enforces_for_both_windows_configurations():
    text = section()
    # (v0.9.0 P01-D: the README's last column, Chatterbox Turbo's 81/116, still describes v0.8.2 until the README is
    # brought up to date at release; the installer no longer has that rule, so only the app's and OmniVoice's are held)
    assert (f"| Default Windows (long paths off) | {APP.default} characters or fewer | {OMNI.default} characters or fewer"
            " |") in text
    assert (f"| \"Enable Win32 long paths\" switched on | {APP.long_paths} characters or fewer | "
            f"{OMNI.long_paths} characters or fewer |") in text
    # v0.8.2 Phase 7: a column for every engine the first-run page names as deeper than the app (Chatterbox Turbo's
    # own rule since 5D; the v0.8.1 README still put Chatterbox under the app's limits)
    header = text[text.index("| Windows setting |"):].splitlines()[0]
    assert all(f"| With {name} |" in header for name, _key in lp.DEEPER_ENGINES)
    assert "this app's own limits, enforced by its setup" in text and "not general Windows limits" in text
    # R2: the limits are in Windows' own units, and the README says so in words a person can use
    assert "Windows counts a few characters, such as emoji, as two" in text
    # the limits are measured and enforced; what was installed and run for real is narrower and is said apart
    assert "tested limits" not in text
    assert "measured depth of the deepest files in real installations" in text
    assert "real installations have run only on one Windows 11 computer with long paths switched on" in text
    assert "checks the folder before it downloads the app's packages or any voice" in text
    assert "Only the app's package tool and its own Python, about 16 MB and 46 MB, may already have been fetched" in text


def test_the_readme_recommends_a_short_folder_first_and_explains_the_optional_setting_plainly():
    text = section()
    assert text.index("`C:\\AudiobookTool`") < text.index("Enable Win32 long paths")
    assert "recommended way to install" in text and "without changing any Windows setting" in text
    assert "does not guarantee that every Python package or program library works at any length" in text
    for step in ("gpedit.msc", "Computer Configuration", "Administrative Templates", "System", "Filesystem",
                 "**Enable Win32 long paths**", "**Enabled**"):
        assert step in text, step
    assert "Windows Home" in text and "managed by an organisation" in text and "administrator permission" in text
    assert "`HKEY_LOCAL_MACHINE\\SYSTEM\\CurrentControlSet\\Control\\FileSystem`" in text
    assert "`LongPathsEnabled` (DWORD) set to `1`" in text and "comfortable administering Windows" in text
    assert "Restart Windows after changing the setting, before relying on it." in text
    assert "Do not move an app folder that is already set up" in text and "extract a fresh copy" in text
    assert "existing `.venv` folder by hand" in text
    assert "never changes the setting silently" in text
    # the real change through Windows' approval prompt is still an open qualification item, and the README says so
    assert "has not yet been tried for real on a computer where the setting is off" in text
    assert "tested only with the Windows setting simulated" in text


def test_the_readme_gives_no_command_or_script_that_changes_the_setting_and_the_release_history_is_kept():
    lowered = README.lower()
    for command in ("reg add", "reg.exe add", "set-itemproperty", "new-itemproperty", ".reg file", "regedit /s"):
        assert command not in lowered, command
    # v0.8.2 Phase 7: the README describes v0.8.2 and links the Releases page, never an asset URL of a release that is
    # not published yet (the v0.8.2 assets exist only after the owner publishes them) and never a dead macOS revision.
    assert "This README describes **v0.8.2**" in README
    assert "https://github.com/elmatthe/audiobook-creation-tool/releases)" in README
    assert "releases/download/" not in README and "in development" not in section()
    assert "## Release verification" not in README and "What's new in v0.8" not in README
    # the moved records keep the v0.8.1 gallery claim, the review verdict and the open long-path items exactly
    assert "the published gallery still has **28 previews**" in RELEASE_HISTORY and "PASS WITH LIMITATIONS" in RELEASE_HISTORY
    assert "Short samples of 28 voices" in README and "The six OmniVoice voices have no samples yet." in README
    open_items = RELEASE_HISTORY[RELEASE_HISTORY.index("## Release verification and what is not yet qualified"):]
    open_items = open_items[:open_items.index("\n## Earlier", 1)]
    assert "on a computer where the setting is off" in open_items and "with long paths off" in open_items
    assert "ACT-README-Release-History-v0.7.3-to-v0.8.1.md" in README


@pytest.mark.parametrize("length, named", [
    (103, []),                                  # every engine fits with long paths on
    (104, []),                                  # (Chatterbox Turbo's limit was 116 until v0.9.0 P01-D)
    (107, ["OmniVoice"]),                       # OmniVoice's limit is 106 (115 until v0.9.0 P05-A, 119 until P03-C)
    (106, []),
])
def test_the_first_run_page_names_every_engine_that_cannot_fit_even_with_long_paths(length, named):
    """v0.8.2 Phase 6: the note said "Every other voice can" while Chatterbox Turbo could not either. (Since v0.9.0
    P01-D OmniVoice is the one engine deeper than the app.)"""
    assessment = lp.assess(Path("C:/" + "x" * (length - 3)), APP, enabled=False)
    assert assessment.length == length
    notes = lp.offer_text(assessment)["notes"]
    shown = [name for name, _key in lp.DEEPER_ENGINES if f"the {name} voices cannot be installed" in " ".join(notes)]
    assert shown == named
    assert all(note.endswith("Every other voice can.") for note in notes) and len(notes) == (1 if named else 0)


def test_the_long_path_proof_goes_as_deep_as_the_deepest_engine_file(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(lp, "verify_runtime", lambda root, **kw: seen.update(kw) or "ok")
    bootstrap.prove_long_paths(tmp_path)
    # (178, Chatterbox Turbo's deepest file, until v0.9.0 P01-D; OmniVoice's is the deepest now: 176 until v0.9.0 P03-C
    # moved its environment into env/, 180 since -- provisional until P03-D measured 173 there, so 180 stands)
    assert seen["deepest_file"] == max(bootstrap.DEEPEST_FILE_CHARS, lp.OMNIVOICE_DEEPEST_FILE_CHARS) == 180
    assert seen["deepest_native"] == bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS

