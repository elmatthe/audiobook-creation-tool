"""v0.8.x P1A -- the macOS foundation: the base lock (one uv.lock for both platforms since v0.8.2 Phase 4; Phase 6
retired the per-platform pip hash locks, their store and cache folders and their generator), Mach-O reading, the
app-owned FFmpeg rules and acquisition, the per-volume case probe, the coordinator's interpreter, the launcher, and the
Git index invariants.

Most of these run on every platform (the platform is injected), so the Windows answers are held here too: the one lock
installs Windows the same versions as a Mac, and the receipt stamp is the same on both. The few that need a real Mac
(Mach-O of real binaries, codesign, APFS) carry the one native-macOS reason.
"""

from __future__ import annotations

import hashlib
import io
import os
import re
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = REPO_ROOT / "scripts"
PYPROJECT = REPO_ROOT / "pyproject.toml"
BASE_LOCK = REPO_ROOT / "uv.lock"
LAUNCHER = REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.command"
STAGE0 = SCRIPTS / "shared" / "bootstrap_host_macos.sh"
NATIVE_MACOS = "native macOS only (P1A): bash 3.2 stage 0, POSIX process groups, Mach-O and codesign checks"
native = pytest.mark.skipif(sys.platform != "darwin", reason=NATIVE_MACOS)

from shared import bootstrap, engine_env, ffmpeg_health, ffmpeg_portable, macho  # noqa: E402
from ownership_support import make_interpreter, record_environment  # noqa: E402

#: The real macOS own-build route, before conftest's _no_real_provisioning refuses it for every test.
REAL_MAC_ROUTE = bootstrap._download_portable_ffmpeg_macos


# --------------------------------------------------------------------------- #
#  Locks (MAC-005): one uv.lock for both platforms (v0.8.2 Phase 4)
# --------------------------------------------------------------------------- #
# Retired in v0.8.2 Phase 6 with shared/base_packages.py and the pip hash locks:
# test_each_platform_has_its_own_lock_and_windows_keeps_its_released_one (one lock serves both platforms since Phase 4,
# held by the fingerprint and hash tests below) and test_store_cache_and_quarantine_are_platform_scoped_on_a_mac_only
# (the pip wheel store, cache and quarantine folders it named are no longer used).
def _base_lock() -> dict:
    import tomllib

    return tomllib.loads(BASE_LOCK.read_text(encoding="utf-8"))


def _base_artifacts(monkeypatch, platform: str) -> dict:
    """What ``uv sync`` of the base lock installs on *platform*, by the engines' own lock reader (the base project has no
    engine key: it is read at the repository root)."""
    monkeypatch.setattr(engine_env, "project_dir", lambda root, key: Path(root))
    return engine_env.locked_artifacts(REPO_ROOT, "base", platform)


@pytest.mark.parametrize("platform, machine, version, applies", [
    ("win32", "AMD64", (3, 12), True), ("win32", "AMD64", (3, 11), False),
    ("win32", "ARM64", (3, 12), False), ("darwin", "arm64", (3, 12), True), ("darwin", "arm64", (3, 13), False),
    ("darwin", "x86_64", (3, 12), False), ("linux", "x86_64", (3, 12), False), ("darwin", "arm64", None, False),
])
def test_lock_applies_per_platform(platform, machine, version, applies):
    """The lock is resolved for Windows x64 and Apple Silicon on CPython 3.12 alone: Windows on Arm, an Intel Mac or
    Rosetta, Linux and any other Python have nothing locked. (The released pip-era ``win32``/``x86_64`` alias is gone:
    CPython on Windows x64 reports ``AMD64``, the machine uv's marker names.)"""
    lock = _base_lock()
    assert lock["requires-python"] == "==3.12.*"
    values = {"sys_platform": platform, "platform_machine": machine}
    marked = any(engine_env._marker_holds(marker, values) for marker in lock["supported-markers"])
    assert (marked and version is not None and tuple(version[:2]) == (3, 12)) is applies


def _artifact_kind(name: str) -> str:
    if name.endswith((".tar.gz", ".zip")):
        return "sdist"
    if name.endswith("-none-any.whl"):
        return "pure"
    if "universal2" in name:
        return "universal2"
    if re.search(r"macosx_\d+_\d+_arm64\.whl$", name):
        return "arm64"
    return "foreign"


def _committed_lock_bytes() -> bytes:
    """The base lock as committed: git's blob of ``uv.lock`` (its index entry, which is what a commit or a release
    archive takes), or -- outside a git checkout, as in an extracted archive -- the file itself, which the release writes
    from that blob byte for byte. v0.9.0 P01-E: until then this test read only the checkout's file, so a CRLF checkout of
    an LF lock (``core.autocrlf=true``) failed it though nothing in the lock differed."""
    try:
        done = subprocess.run(["git", "-C", str(REPO_ROOT), "cat-file", "blob", ":uv.lock"], capture_output=True,
                              timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return BASE_LOCK.read_bytes()
    return done.stdout if done.returncode == 0 else BASE_LOCK.read_bytes()


def test_the_macos_lock_is_complete_hashed_native_and_freezes_the_windows_versions(monkeypatch):
    """What the one lock installs on a Mac: every package a native arm64, universal2 or pure-Python wheel (no source
    build, nothing foreign), each hash-pinned, at exactly the versions Windows gets; only the Windows-only colorama drops
    out. (Since v0.8.2 Phase 5C/5D the two source-only packages and torch left the base for the engines' own locks.)"""
    canonical, checkout = _committed_lock_bytes(), BASE_LOCK.read_bytes()
    assert b"\r" not in canonical, "the lock is committed (and shipped) with LF line endings"
    # v0.9.0 P01-E: a checkout may show it with CRLF (``* text=auto`` with ``core.autocrlf=true``, as on HOME-PC); uv
    # and the receipt fingerprint read either alike (below). Anything but line endings is a different lock.
    assert checkout.replace(b"\r\n", b"\n") == canonical, "the working copy is the committed lock, line endings aside"
    mac, win = _base_artifacts(monkeypatch, "darwin"), _base_artifacts(monkeypatch, "win32")
    from urllib.parse import unquote

    hashes = {}
    for package in _base_lock()["package"]:
        for artifact in [*package.get("wheels", []), *([package["sdist"]] if "sdist" in package else [])]:
            hashes[unquote(artifact["url"].rsplit("/", 1)[-1])] = artifact.get("hash", "")
    kinds = {}
    for item in mac.values():
        assert hashes[item.filename].startswith("sha256:"), item.name
        kinds.setdefault(_artifact_kind(item.filename), []).append(item.filename)
    assert "foreign" not in kinds, kinds.get("foreign")
    assert "sdist" not in kinds, kinds.get("sdist")
    # The same versions as Windows: nothing upgraded, nothing added; only the Windows-only colorama drops out.
    assert {n: a.version for n, a in mac.items()} == {n: a.version for n, a in win.items() if n != "colorama"}
    assert set(win) - set(mac) == {"colorama"} and len(mac) == 28
    assert mac["numpy"].version == "1.26.4" and mac["numpy"].filename.endswith("macosx_11_0_arm64.whl")
    assert "torch" not in mac, "torch belongs to the engines' locks, never the base"


def test_the_requirements_digest_names_the_file_not_the_checkouts_line_endings(monkeypatch, tmp_path):
    """A CRLF checkout (Windows, this Mac's inherited tree), a clean LF worktree and an extracted archive hold the same
    project and lock; the receipt fingerprint is the same for all of them (v0.8.2 Phase 4, the stamp that replaced the
    ``requirements.txt`` digest), and anything but line endings is a different one."""
    project, lock = tmp_path / "pyproject.toml", tmp_path / "uv.lock"
    monkeypatch.setattr(bootstrap, "PYPROJECT_FILE", project)
    monkeypatch.setattr(bootstrap, "UV_LOCK_FILE", lock)
    lf_project = PYPROJECT.read_bytes().replace(b"\r\n", b"\n")
    lf_lock = BASE_LOCK.read_bytes().replace(b"\r\n", b"\n")

    def fingerprint(project_bytes: bytes, lock_bytes: bytes) -> str:
        project.write_bytes(project_bytes)
        lock.write_bytes(lock_bytes)
        return bootstrap.requirements_fingerprint()

    released = fingerprint(lf_project, lf_lock)
    assert fingerprint(lf_project.replace(b"\n", b"\r\n"), lf_lock.replace(b"\n", b"\r\n")) == released
    for changed in ((lf_project + b"\n", lf_lock), (lf_project, lf_lock + b"\n"),
                    (lf_project.replace(b"==", b"===", 1), lf_lock), (lf_project, lf_lock[:-1]),
                    (lf_project.replace(b"\n", b"\r"), lf_lock)):
        assert fingerprint(*changed) != released


def test_a_lock_from_another_requirements_file_is_still_refused(tmp_path):
    """Every base sync, on either platform and in either profile, is ``uv sync --locked``: uv refuses a lock that was not
    made from the project as it stands (the pip-era header digest check retired with it in v0.8.2 Phase 6)."""
    for platform in ("win32", "darwin"):
        for profile in ("user", "dev"):
            command = bootstrap.uv_runner.sync_command(REPO_ROOT, REPO_ROOT / ".venv", profile=profile, offline=True,
                                                       platform=platform)
            assert "--locked" in command and "--frozen" not in command, (platform, profile)


# Retired in v0.8.2 Phase 6: test_the_generator_renders_each_committed_lock_byte_for_byte (the pip hash locks and their
# dev-tools generator are gone; uv writes uv.lock itself).


def test_the_receipt_fingerprint_is_the_same_project_and_lock_on_both_platforms(monkeypatch):
    """v0.8.2 Phase 4: one base project and one lock for Windows and macOS; the receipt hashes both (line endings
    normalised), never a per-platform lock file."""
    expected = hashlib.sha256((REPO_ROOT / "pyproject.toml").read_bytes().replace(b"\r\n", b"\n"))
    expected.update(b"\0uv.lock\0" + (REPO_ROOT / "uv.lock").read_bytes().replace(b"\r\n", b"\n"))
    for mac in (False, True):
        monkeypatch.setattr(bootstrap, "IS_MAC", mac)
        assert bootstrap.requirements_fingerprint() == expected.hexdigest()


def test_a_mac_installs_only_hash_checked_files_from_the_one_lock():
    """v0.8.2 Phase 4: every artifact the base lock names for either platform carries its SHA-256 (uv refuses a file
    whose hash differs), builds of the two source-only packages are hash-pinned too, and the Mac sync is --locked."""
    import tomllib

    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert project["tool"]["uv"]["require-build-hashes"] is True
    lock = tomllib.loads((REPO_ROOT / "uv.lock").read_text(encoding="utf-8"))
    for package in lock["package"]:
        for artifact in [*package.get("wheels", []), *([package["sdist"]] if "sdist" in package else [])]:
            assert str(artifact.get("hash", "")).startswith("sha256:"), package["name"]
    command = bootstrap.uv_runner.sync_command(REPO_ROOT, REPO_ROOT / ".venv", profile="user", offline=True,
                                               platform="darwin")
    assert "--locked" in command and command[command.index("--link-mode") + 1] == "clone"


# --------------------------------------------------------------------------- #
#  Mach-O (no lipo/otool: they are developer-tool shims on macOS)
# --------------------------------------------------------------------------- #
def _thin(cputype: int, dylibs: list[str]) -> bytes:
    commands = b""
    for name in dylibs:
        raw = name.encode() + b"\0"
        size = (24 + len(raw) + 7) // 8 * 8
        commands += struct.pack("<IIIIII", 0xC, size, 24, 0, 0, 0) + raw.ljust(size - 24, b"\0")
    header = struct.pack("<IiiIIIII", 0xFEEDFACF, cputype, 0, 2, len(dylibs), len(commands), 0, 0)
    return header + commands


def test_macho_reads_architectures_and_linked_libraries(tmp_path):
    arm = tmp_path / "arm"
    arm.write_bytes(_thin(0x0100000C, ["/usr/lib/libSystem.B.dylib", "@rpath/libx.dylib",
                                       "/System/Library/Frameworks/AudioToolbox.framework/AudioToolbox"]))
    assert macho.architectures(arm) == ("arm64",)
    assert macho.foreign_dependencies(arm) == []
    brew = tmp_path / "brew"
    brew.write_bytes(_thin(0x0100000C, ["/usr/lib/libSystem.B.dylib", "/opt/homebrew/opt/lame/lib/libmp3lame.dylib"]))
    assert macho.foreign_dependencies(brew) == ["/opt/homebrew/opt/lame/lib/libmp3lame.dylib"]
    intel = _thin(0x01000007, [])
    fat = tmp_path / "fat"
    fat.write_bytes(struct.pack(">II", 0xCAFEBABE, 2) + struct.pack(">iiIII", 0x01000007, 3, 64, len(intel), 0)
                    + struct.pack(">iiIII", 0x0100000C, 0, 64 + len(intel), len(arm.read_bytes()), 0)
                    + b"\0" * (64 - 48) + intel + arm.read_bytes())
    assert macho.architectures(fat) == ("x86_64", "arm64")
    text = tmp_path / "script"
    text.write_text("#!/bin/sh\n")
    assert macho.architectures(text) is None and macho.foreign_dependencies(text) is None


@native
def test_macho_agrees_with_the_system_on_real_binaries():
    assert "arm64" in macho.architectures("/usr/bin/file")
    assert macho.architectures(sys.executable) == ("arm64",)
    assert macho.foreign_dependencies(os.path.realpath(sys.executable)) == []


# --------------------------------------------------------------------------- #
#  FFmpeg on macOS (D3): only the app's own build, arm64, with aac_at
# --------------------------------------------------------------------------- #
@pytest.fixture
def ffmpeg_sandbox(monkeypatch, tmp_path):
    resources = tmp_path / "runtime-data"
    resources.mkdir()
    monkeypatch.setattr(ffmpeg_health, "RESOURCES_DIR", resources)
    monkeypatch.setattr(ffmpeg_health, "BIN_DIR", tmp_path / "bin")
    monkeypatch.setattr(ffmpeg_portable, "RESOURCES_DIR", resources)
    monkeypatch.setattr(ffmpeg_health, "_winget_package_dirs", lambda: [])
    return tmp_path


def test_a_mac_looks_for_ffmpeg_only_in_the_apps_own_folders(monkeypatch, ffmpeg_sandbox, tmp_path):
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", True)
    elsewhere = tmp_path / "homebrew-bin"
    elsewhere.mkdir()
    monkeypatch.setenv("PATH", str(elsewhere))
    monkeypatch.setattr(ffmpeg_health, "_brew_dirs", lambda: [elsewhere])
    dirs = ffmpeg_health.candidate_directories()
    assert elsewhere not in dirs and dirs[0] == ffmpeg_health.BIN_DIR


def test_an_earlier_homebrew_pin_is_never_a_macs_pin(monkeypatch, ffmpeg_sandbox, tmp_path):
    brew = tmp_path / "opt-homebrew-bin"
    brew.mkdir()
    for name in ("ffmpeg", "ffprobe"):
        (brew / f"{name}{ffmpeg_health.EXE}").write_text("x")
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", False)
    pinned = ffmpeg_health.establish(runner=lambda exe: (True, "ffmpeg version 9.0.1"),
                                     candidates=[ffmpeg_health.pair_in(brew)])
    assert pinned is not None and ffmpeg_health.pinned_pair() is not None
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", True)
    assert ffmpeg_health.pinned_pair() is None, "a pin outside files/bin is ignored on a Mac"


def test_a_non_native_ffmpeg_is_refused_before_it_is_run(monkeypatch, ffmpeg_sandbox, tmp_path):
    folder = tmp_path / "bin"
    folder.mkdir()
    for name in ("ffmpeg", "ffprobe"):
        (folder / f"{name}{ffmpeg_health.EXE}").write_bytes(_thin(0x01000007, []))  # x86_64
    monkeypatch.setattr(ffmpeg_health, "IS_MAC", True)
    monkeypatch.setattr(ffmpeg_health._sp, "run", lambda *a, **k: pytest.fail("a non-native binary was executed"))
    proof = ffmpeg_health.prove_pair(ffmpeg_health.pair_in(folder))
    assert not proof.ok and "not a native Apple Silicon program" in proof.detail


def test_the_adopted_macos_ffmpeg_is_exactly_the_reviewed_riedl_build():
    """Owner D3 (revised, 2026-11-15): the Riedl 9.0.1 bytes reviewed in P1A and nothing else -- the timestamped build
    path, ACT's own measured sizes and digests, and the signing identity. Adopted for local qualification; the owner's
    listening check is still pending and it is not release-accepted."""
    build = ffmpeg_portable.MACOS_FFMPEG_PIN
    assert build is ffmpeg_portable.MACOS_RIEDL_9_0_1 and build.adopted is True
    assert (build.version, build.build_path) == ("9.0.1", "1787073674_9.0.1")
    assert build.url("ffmpeg.zip") == \
        "https://ffmpeg.martin-riedl.de/download/macos/arm64/1787073674_9.0.1/ffmpeg.zip"
    assert build.ffmpeg == ffmpeg_portable.MacFile(
        "ffmpeg.zip", 28447413, "8287a1b2229e05eb41859f073e18e6c52c60a778f2f5e6881070fe51b79407fe",
        "ffmpeg", 66334032, "393e4c395020a1cb7cbd77fbe00599ce69d1c6466fee0dbd59d13f86a81a1611")
    assert build.ffprobe == ffmpeg_portable.MacFile(
        "ffprobe.zip", 28370930, "102a26b8940a053298d9929bfaae71e4b6ef65ba5f19a99a88c433108560741a",
        "ffprobe", 66159232, "7abc49fb2bdf2204f018e76dc6e0a8ae7643313bae09a9fa43e7eb12442271bc")
    assert (build.signing_authority, build.team_id) == \
        ("Developer ID Application: Martin Riedl (KU3N25YGLU)", "KU3N25YGLU")
    assert "owner listening PENDING" in build.status and "not release-accepted" in build.status


def test_without_an_adopted_build_nothing_unqualified_is_downloaded(monkeypatch, ffmpeg_sandbox):
    monkeypatch.setattr(ffmpeg_portable, "MACOS_FFMPEG_PIN", None)
    lines = []
    log = type("L", (), {"line": lambda self, text: lines.append(text)})()
    opened = []
    assert ffmpeg_portable.acquire_macos(log, opener=lambda url: opened.append(url)) is None
    assert opened == [] and any("No FFmpeg build for macOS has been approved" in line for line in lines)


def _fixture_build(member_bytes: dict, **changes) -> ffmpeg_portable.MacBuild:
    files = {}
    for name, body in member_bytes.items():
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as zf:
            info = zipfile.ZipInfo(name)
            info.external_attr = (0o100755 << 16)
            zf.writestr(info, body)
        data = buffer.getvalue()
        files[name] = (data, ffmpeg_portable.MacFile(f"{name}.zip", len(data), hashlib.sha256(data).hexdigest(), name,
                                                     len(body), hashlib.sha256(body).hexdigest()))
    build = ffmpeg_portable.MacBuild("9.0.1", "fixture", "https://example.invalid/macos", files["ffmpeg"][1],
                                     files["ffprobe"][1], "Developer ID Application: Fixture (TEAMID)", "TEAMID",
                                     False, "fixture")
    for key, value in changes.items():
        object.__setattr__(build, key, value)
    return build, {f"{n}.zip": d for n, (d, _f) in files.items()}


class _Log:
    def __init__(self):
        self.lines = []

    def line(self, text):
        self.lines.append(text)


def test_a_zip_with_other_bytes_is_refused_and_its_part_file_removed(ffmpeg_sandbox):
    build, served = _fixture_build({"ffmpeg": b"A" * 100, "ffprobe": b"B" * 100})
    log = _Log()
    tampered = served["ffmpeg.zip"][:-1] + b"X"
    result = ffmpeg_portable._mac_download(build, build.ffmpeg, log, lambda url: io.BytesIO(tampered))
    assert result is None and any("is not the recorded build" in line for line in log.lines)
    assert list(ffmpeg_portable.macos_staging_root(build).iterdir()) == []
    oversize = served["ffmpeg.zip"] + b"extra"
    assert ffmpeg_portable._mac_download(build, build.ffmpeg, log, lambda url: io.BytesIO(oversize)) is None


@pytest.mark.parametrize("problem", ["two members", "wrong name", "symlink", "setuid", "other program bytes"])
def test_an_unsafe_ffmpeg_zip_is_refused(ffmpeg_sandbox, tmp_path, problem):
    build, served = _fixture_build({"ffmpeg": b"A" * 100, "ffprobe": b"B" * 100})
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        if problem == "two members":
            zf.writestr("ffmpeg", b"A" * 100)
            zf.writestr("extra", b"x")
        elif problem == "wrong name":
            zf.writestr("../ffmpeg", b"A" * 100)
        else:
            info = zipfile.ZipInfo("ffmpeg")
            info.external_attr = {"symlink": 0o120777, "setuid": 0o104755}.get(problem, 0o100755) << 16
            zf.writestr(info, b"A" * 100 if problem != "other program bytes" else b"Z" * 100)
    archive = tmp_path / "ffmpeg.zip"
    archive.write_bytes(buffer.getvalue())
    log = _Log()
    assert ffmpeg_portable._mac_extract(archive, build.ffmpeg, tmp_path / "stage", log) is False
    assert log.lines, problem


@pytest.mark.skipif(os.name == "nt", reason="POSIX process-id probe: on Windows os.kill(pid, 0) ends the process")
def test_interrupted_macos_acquisitions_leave_only_what_the_next_run_removes(ffmpeg_sandbox):
    build, _served = _fixture_build({"ffmpeg": b"A", "ffprobe": b"B"})
    root = ffmpeg_portable.macos_staging_root(build)
    root.mkdir(parents=True)
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    (root / f".act-stage-ffmpeg-{dead.pid}").mkdir()
    (root / "ffmpeg.zip.part").write_bytes(b"partial")
    live = root / f".act-stage-ffmpeg-{os.getppid()}"
    live.mkdir()
    removed = {p.name for p in ffmpeg_portable.recover_macos_staging(build)}
    assert removed == {f".act-stage-ffmpeg-{dead.pid}", "ffmpeg.zip.part"}
    assert live.exists()


def test_a_mac_ffmpeg_repair_never_runs_homebrew_and_says_what_it_tried(monkeypatch, ffmpeg_sandbox):
    monkeypatch.setattr(bootstrap, "IS_MAC", True)
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", False)
    monkeypatch.setattr(bootstrap, "_run", lambda cmd, **kw: pytest.fail(f"ran {cmd}"))
    monkeypatch.setattr(ffmpeg_health, "establish", lambda log=None, **kw: None)
    monkeypatch.setattr(ffmpeg_portable, "acquire_macos", lambda log=None, **kw: None)
    monkeypatch.setattr(bootstrap, "_download_portable_ffmpeg_macos", REAL_MAC_ROUTE)   # the real wrapper, sandboxed
    result = bootstrap.repair_ffmpeg(_Log())
    assert not result.ready
    assert result.routes == (bootstrap.FFMPEG_ROUTE_EXISTING, bootstrap.FFMPEG_ROUTE_PORTABLE)
    assert "Homebrew" not in result.notice() and "brew" not in result.notice()
    assert bootstrap._package_manager_route() is None


RIEDL_ZIPS = REPO_ROOT / "files" / "temp" / "bootstrap" / "riedl-9.0.1"


@native
@pytest.mark.skipif(not (RIEDL_ZIPS / "ffmpeg.zip").is_file(), reason="the Riedl 9.0.1 ZIPs are not downloaded here")
def test_the_adopted_build_passes_proofs_1_to_7_through_the_production_acquisition(monkeypatch, ffmpeg_sandbox):
    """Real bytes, real codesign (in the guardian's group), real execution; served from the local verified copies.
    No build is passed: production's own default, the adopted pin, is what is acquired."""
    from shared import child_ownership

    candidate = ffmpeg_portable.MACOS_FFMPEG_PIN
    owner = child_ownership.Owner()
    log = _Log()
    try:
        pair = ffmpeg_portable.acquire_macos(log, owner=owner,
                                             opener=lambda url: open(RIEDL_ZIPS / url.rsplit("/", 1)[1], "rb"))
    finally:
        owner.shutdown()
    assert pair is not None, "\n".join(log.lines)
    assert pair.directory == ffmpeg_health.BIN_DIR / "ffmpeg" / "9.0.1" / "bin"
    assert ffmpeg_health.pinned_pair() is not None
    assert any("aac_at and libmp3lame present" in line for line in log.lines)
    assert not any(ffmpeg_portable.macos_staging_root(candidate).iterdir())
    # A build signed by anyone else is refused (proof 5): the recorded identity is the authority.
    other = ffmpeg_portable.MacBuild(**{**candidate.__dict__, "team_id": "OTHERTEAM1"})
    problem = ffmpeg_portable.verify_macos_build(other, pair.directory, owner=child_ownership.Owner())
    assert problem is not None and "proof 5" in problem


# --------------------------------------------------------------------------- #
#  Interpreter: the app's own only (D1/D2, MAC-004, MAC-028)
# --------------------------------------------------------------------------- #
def test_a_mac_builds_its_environment_only_on_the_apps_own_python(monkeypatch, tmp_path):
    """(v0.8.2 Phase 6: the candidate walk around this one interpreter is gone; the rule is unchanged.)"""
    monkeypatch.setattr(bootstrap, "IS_MAC", True)
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", False)
    monkeypatch.setattr(bootstrap, "_is_app_python", lambda exe: False)
    monkeypatch.setattr(bootstrap, "_tcl_tk_ok", lambda argv: True)
    monkeypatch.setattr(bootstrap, "APP_PYTHON", tmp_path / "files" / "runtime-data" / "uv" / "python" / "bin" / "python3.12")
    started = []
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: started.append(argv) or (3, 12))
    assert bootstrap.find_suitable_python(_Log()) is None, "the running Python is not the app's own: never used"
    assert started == [], "nothing but the app's own Python is ever started, and it is not in this folder"
    assert bootstrap.install_python(_Log()) is None


@native
def test_app_python_layout_matches_the_coordinators_and_no_path_python_is_a_candidate(monkeypatch):
    from shared import cleanup_state

    assert bootstrap.APP_PYTHON.relative_to(bootstrap.REPO_ROOT).parts == cleanup_state.APP_BASE_PYTHON_PARTS
    assert bootstrap.APP_PYTHON.parts[-2:] == ("bin", "python3.12")
    monkeypatch.setattr(cleanup_state.shutil, "which", lambda name: pytest.fail(f"PATH was searched for {name}"))
    assert all("/usr/bin/" not in str(c) for c in cleanup_state.interpreter_candidates())


# --------------------------------------------------------------------------- #
#  Case-insensitivity is a volume's answer (MAC-015)
# --------------------------------------------------------------------------- #
def test_windows_stays_case_blind(monkeypatch):
    from shared import venv_layout

    monkeypatch.setattr(venv_layout, "_CASE_INSENSITIVE", True)
    assert venv_layout.case_insensitive("anything") is True


@native
def test_a_case_insensitive_apfs_volume_folds_case_and_the_answer_comes_from_the_volume(tmp_path):
    from shared import importing, maintenance, venv_integrity, venv_layout

    blind = importing.filesystem_is_case_insensitive(tmp_path)
    # venv_layout asks the volume itself (it may not import the importer); the two answers never differ.
    assert venv_layout.case_insensitive(tmp_path) is blind
    assert venv_layout.case_insensitive(REPO_ROOT) is importing.filesystem_is_case_insensitive(REPO_ROOT)
    (tmp_path / "App").mkdir()
    upper, lower = tmp_path / "App" / ".Venv", tmp_path / "app" / ".venv"
    assert venv_layout.same_path(upper, lower) is blind
    assert maintenance.same_path(upper, lower) is blind
    assert (venv_integrity._key(upper) == venv_integrity._key(lower)) is blind


# --------------------------------------------------------------------------- #
#  The launcher (D2, MAC-001, MAC-041) and the Git index (MAC-046)
# --------------------------------------------------------------------------- #
def test_the_launcher_uses_stage_0_and_never_homebrew_or_a_path_python():
    text = LAUNCHER.read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))
    # v0.8.2 Phase 4: stage 0 names the interpreter it proved (uv's managed CPython) in a file; nothing is assumed.
    assert "bootstrap_host_macos.sh" in code and 'APP_PY_FILE="files/temp/bootstrap/selected-python.txt"' in code
    assert '--out-file "$APP_PY_FILE"' in code and 'APP_PY="$(cat "$APP_PY_FILE")"' in code
    for forbidden in (r"\bbrew\b", r"install\.sh", r"command -v", r"python3\.11", r"\bpython3\b(?!\.12)",
                      r"--headless", r"right-click"):
        assert not re.search(forbidden, code), forbidden
    assert "sudo" not in code


def _index(path: Path) -> tuple[str, bytes]:
    rel = path.relative_to(REPO_ROOT).as_posix()
    entry = subprocess.run(["git", "ls-files", "-s", "--", rel], cwd=REPO_ROOT, capture_output=True, text=True).stdout
    if not entry:
        pytest.fail(f"{rel} is not in the Git index")
    mode, blob = entry.split()[:2]
    data = subprocess.run(["git", "cat-file", "blob", blob], cwd=REPO_ROOT, capture_output=True).stdout
    return mode, data


@pytest.mark.parametrize("path", [LAUNCHER, STAGE0], ids=["launcher", "stage0"])
def test_launcher_scripts_are_executable_lf_in_the_index(path):
    mode, data = _index(path)
    assert mode == "100755"
    assert b"\r" not in data and data.startswith(b"#!/bin/bash\n")


# --------------------------------------------------------------------------- #
#  An environment uv did not build is never run or replaced (v0.9.0 P02-A; it retired the P1A "incomplete" rule)
# --------------------------------------------------------------------------- #
def _fake_venv(monkeypatch, tmp_path, *, site: bool, pip: bool):
    venv = tmp_path / ".venv"
    # v0.9.0 P02-B-R2: a disposable copy with its own managed Python (a stand-in, never the real one), which uv's
    # environment links to on macOS.
    monkeypatch.setattr(bootstrap, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(bootstrap, "APP_PYTHON", bootstrap.uv_runner.managed_python(tmp_path))
    monkeypatch.setattr(bootstrap, "APP_PYTHON_ROOT", tmp_path)
    (venv / "bin").mkdir(parents=True)
    make_interpreter(venv / "bin" / "python", b"")
    if site:
        packages = venv / "lib" / "python3.12" / "site-packages"
        packages.mkdir(parents=True)
        if pip:
            (packages / "pip-25.0.1.dist-info").mkdir()
            (packages / "pip-25.0.1.dist-info" / "RECORD").write_text("pip/__init__.py,,\n")
    monkeypatch.setattr(bootstrap, "VENV_DIR", venv)
    monkeypatch.setattr(bootstrap, "venv_python", lambda windowed=False: venv / "bin" / "python")
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: {"version": (3, 12), "ssl": True, "tk": True})
    monkeypatch.setattr(bootstrap.venv_integrity, "foreign_base_python", lambda venv_dir, root: None)
    monkeypatch.setattr(bootstrap.venv_integrity, "repair_requested", lambda venv_dir: False)
    monkeypatch.setattr(bootstrap.venv_integrity, "package_damage", lambda venv_dir, required=(): [])
    return venv


def _pip_built(venv: Path) -> None:
    """What ``python -m venv`` writes (v0.8.1 and earlier on a Mac): no ``uv`` line."""
    (venv / "pyvenv.cfg").write_text(
        f"home = {bootstrap.uv_runner.managed_venv_home(bootstrap.REPO_ROOT)}\nversion = 3.12.15\n"
        "include-system-site-packages = false\n", encoding="utf-8")


def _uv_built(venv: Path) -> None:
    """v0.8.2 Phase 4: what uv writes for an environment on this copy's managed interpreter (uv installs no pip)."""
    (venv / "pyvenv.cfg").write_text(
        f"home = {bootstrap.uv_runner.managed_venv_home(bootstrap.REPO_ROOT)}\nuv = {bootstrap.uv_runner.UV_VERSION}\n"
        "version_info = 3.12.15\ninclude-system-site-packages = false\n", encoding="utf-8")


@pytest.mark.parametrize("is_mac", [True, False], ids=["mac", "windows"])
@pytest.mark.parametrize("pip", [True, False], ids=["pip-installed", "creation-cut-short"])
def test_an_environment_venv_built_is_unowned_never_incomplete_or_rebuilt(monkeypatch, tmp_path, is_mac, pip):
    """v0.9.0 P02-A: a ``python -m venv`` environment -- finished, or cut short before pip was installed (the P1A
    "incomplete" rule, retired with it) -- is not this app's: unowned on both platforms, so it is never run, and its
    repair refuses to replace it."""
    venv = _fake_venv(monkeypatch, tmp_path, site=True, pip=pip)
    monkeypatch.setattr(bootstrap, "IS_MAC", is_mac)
    _pip_built(venv)
    health = bootstrap.assess_venv_health()
    assert (health.state, health.reason) == (bootstrap.VENV_REPAIRABLE, bootstrap.UNOWNED_ENVIRONMENT)
    assert not health.can_launch and bootstrap.replacement_refusal() == bootstrap.UNRECORDED_ENVIRONMENT_DETAIL
    assert not hasattr(bootstrap, "venv_creation_cut_short")


def test_a_uv_environment_has_no_pip_and_is_healthy(monkeypatch, tmp_path):
    venv = _fake_venv(monkeypatch, tmp_path, site=True, pip=False)
    monkeypatch.setattr(bootstrap, "IS_MAC", True)
    _uv_built(venv)
    bootstrap.APP_PYTHON.parent.mkdir(parents=True, exist_ok=True)
    bootstrap.APP_PYTHON.write_bytes(b"this copy's own managed Python")
    record_environment()  # v0.9.0 P02-B-R2: only the record makes it this copy's own
    assert bootstrap.assess_venv_health().state == bootstrap.VENV_HEALTHY


@pytest.mark.parametrize("is_mac", [True, False], ids=["mac", "windows"])
def test_an_environment_without_pyvenv_cfg_is_unproven_never_run_or_replaced(monkeypatch, tmp_path, is_mac):
    """v0.9.0 P02-B (correcting P02-A, which called a missing ``pyvenv.cfg`` "no evidence either way" and sent the
    folder to the ordinary rebuild, which set it aside and deleted it): nothing shows that this app built the folder, so
    its interpreter is never run to find out, and it is never replaced (since v0.9.0 P02-B-R2 only the ownership record
    could show it)."""
    _fake_venv(monkeypatch, tmp_path, site=True, pip=False)
    monkeypatch.setattr(bootstrap, "IS_MAC", is_mac)
    monkeypatch.setattr(bootstrap, "probe_venv", lambda py: pytest.fail("an interpreter nobody vouches for was run"))
    health = bootstrap.assess_venv_health()
    assert (health.state, health.reason) == (bootstrap.VENV_REPAIRABLE, bootstrap.UNOWNED_ENVIRONMENT)
    assert health.detail == bootstrap.UNRECORDED_ENVIRONMENT_DETAIL
    assert bootstrap.replacement_refusal() == bootstrap.UNRECORDED_ENVIRONMENT_DETAIL


def test_the_macos_download_names_the_app_not_python_and_never_waits_forever(monkeypatch):
    """The build server answers Python's default user agent with HTTP 403 (found by the P1A SIMULATED run)."""
    seen = {}

    def fake_urlopen(request, timeout=None):
        seen["agent"], seen["timeout"] = request.get_header("User-agent"), timeout
        return io.BytesIO(b"")

    monkeypatch.setattr(ffmpeg_portable.urllib.request, "urlopen", fake_urlopen)
    ffmpeg_portable._mac_open("https://example.invalid/ffmpeg.zip")
    assert seen == {"agent": "AudiobookCreationTool", "timeout": ffmpeg_portable.MAC_DOWNLOAD_SOCKET_TIMEOUT_S}
    assert "Python-urllib" not in seen["agent"]
