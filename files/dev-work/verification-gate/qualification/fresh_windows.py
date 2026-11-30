"""The ``fresh-windows`` qualification: the committed application packaged, extracted and set up as a new user would (v0.7.2 Phase 8;
adapted to the uv-era installer and the deterministic packager in v0.8.2 Phase 9B-1, independent finding 9A-01).

    verify.py --mode qualification --scenario fresh-windows --network online-setup

What it does, all of it in disposable folders in the gate's own scratch:

  package    the real packager (``release.select``, ``write_archive``, ``validate_archive``) builds the Windows archive of the clean
             commit the gate qualifies (HEAD) into this run's evidence -- never into ``dist/``; not a release. Its members are then
             audited against an expectation derived independently from the commit itself (``git ls-tree``): every member is the
             commit's own file in its checkout form, nothing that is not the application (an environment, a model, a cache, a
             test, a plan, evidence, a private file) is inside, nothing that ships is missing, the root project and every engine's
             project and lock ship, the version is one version, developer mode is off, the six reference recordings of each
             cloned engine are byte-identical and the Windows launcher is executable. Its SHA-256 is recorded with the commit, so
             the release qualification can bind its archive to this one; when this commit's candidate pair is already built
             (``dist/candidates/<tag>-<commit>``, read only), the archive must be byte-identical to its Windows archive.
  extract A  stage 0 as the launcher runs it (the app's own uv and Python, downloaded and proved), its answer resolved against the
             extracted copy and held to the copy's own managed interpreter; then the REAL first-run base setup
             (``bootstrap.run_setup``): environment, the locked packages through uv, portable FFmpeg, sentence data. Then: the
             environment check, the environment's receipt, every optional voice reported absent by the panel's own readiness
             path with no connection attempted, no optional engine installed (from the engine registry, OmniVoice included), all
             six tools built by the real launcher, and the real window started and closed (the one desktop step).
  repair     a package is deleted from A's environment; the real repair restores it from the copy's own uv cache, offline.
  extract B  seeded only with what A verified and downloaded -- its pinned uv, the Python archive and the managed Python (stage
             0's outputs), the uv package cache, its FFmpeg and sentence data; no environment, receipt or link -- and offline:
             setup is stopped while ITS OWN base ``uv sync`` runs, through the production stop scoped to that observed operation
             and proved by its own identity and exit status (everything it started must be gone by the job's accounting, and
             no readiness may be published), then run again to completion offline.
  extract C  seeded with stage 0's outputs only (no package cache, no FFmpeg, no sentence data), offline: setup must fail AT ITS
             PACKAGE STEP for want of the cache (the intended failure; a safe refusal earlier is named as such and is not this
             experiment) and publish no readiness. The state it left is classified (absent, nonrunnable, missing packages,
             unproved files, ready) and the next start follows the launcher's own route for it (first run, repair, or the launch
             path; headless constituents, not the desktop launch): still offline it must refuse honestly and record nothing as
             installed, and on the launch path the launcher must still build every tool. Then the next start with the network
             back and the download agreed to must finish the installation by itself, and the result is proved ready by every
             proof -- interpreter, lock, receipt, import proof, profile and the launcher's own check -- not by its files.

**Offline arms** (v0.8.2 Phase 9B-1F). A's repair, B and C's offline steps, and the offline probes, run only inside a per-run
egress denial that binds native processes and their descendants (``common.offline_boundary``), proved before anything runs;
no such mechanism is approved on this computer yet, so the scenario is BLOCKED before it packages or downloads anything. Inside
each offline child the audit hook also refuses every connection but loopback IPC to its own listeners, download questions are
refused and setup's standing consent is never taken, uv must run offline, the direct acquisition routes (portable FFmpeg, the
sentence data) are refused and recorded, and the proxy settings name an unresolvable host -- cooperating-code controls only.
Every step is a job-owned child: what it started is proved ended from the job's own accounting. Stage 0 never runs offline.

**What this is and is not.** It is a fresh *extraction* on this Windows 11 computer under this user account, with PATH reduced to
Windows' own folders and an empty LOCALAPPDATA, so no Python, FFmpeg or uv cache already on the machine can be found. It is not a
new Windows installation, not Windows 10, and not another computer; this account's Windows settings still apply. No optional voice
is downloaded: their absent state is what is checked. Only A's window is a desktop launch; the next-start arms are headless
constituent checks, and the first-run window itself is covered by the native journeys. It needs the network for A and for C's
recovery, so it runs only with ``--network online-setup``; without it, it is BLOCKED.
"""

from __future__ import annotations

import ctypes
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import tomllib
import zipfile
from pathlib import Path, PureWindowsPath

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402
import fresh_copy  # noqa: E402

REPO = common.REPO_ROOT
BAT = "Setup_and_Run-audiobook-creation-tool.bat"
MAC_LAUNCHER = "Setup_and_Run-audiobook-creation-tool.command"
#: The root files a distribution carries besides its launcher (the archive contract, ``scripts/shared/release.py``).
ROOT_FILES = ("README.md", "config.toml", "LICENSE", "pyproject.toml", "uv.lock")
#: Tracked under ``scripts/`` but never shipped: the packager itself and a developer evaluation helper.
DEVELOPER_ONLY = ("scripts/shared/release.py", "scripts/tts/generate_voice_samples.py")
#: Where each cloned engine's reference recordings live; each ships exactly six (owner decision 2026-11-13).
REFERENCE_ROOT = "files/Cloned-Voice-Uploads/"
RECORDINGS_PER_ENGINE = 6
REFERENCE_MEMBERS = frozenset(
    f"{REFERENCE_ROOT}{engine}/{engine} - {voice}.wav"
    for engine in ("Chatterbox", "OmniVoice", "Qwen3")
    for voice in ("Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4")
)
#: What must never ship, by a folder anywhere in its path. ``scripts/tts/engines/`` -- the engines' own projects and locks -- is
#: application source and ships; an engine *environment* (``.venv-engines``, ``.venv/engines``) is matched by ``.venv*``.
FORBIDDEN = re.compile(r"(^|/)(\.venv[^/]*|supply|runtime-data|uvc|dev-work|dev-tools|tests|test-files|voice-previews|run-temp|temp|"
                       r"Archives|release-history|plans|md-instructions|__pycache__|\.pytest_cache|\.git|\.ai|\.claude|\.codex|"
                       r"test-logs|test-for-manual-listen[^/]*|UI-Tool-Screenshots|Chatterbox-Voice-Uploads|dist|node_modules)(/|$)",
                       re.IGNORECASE)
FORBIDDEN_SUFFIXES = (".command", ".pyc", ".pyo", ".pyd", ".exe", ".dll", ".so", ".dylib", ".whl", ".zip", ".tar", ".gz", ".7z",
                      ".env", ".log", ".m4b", ".mp3", ".epub", ".pdf", ".npy", ".pt", ".safetensors", ".bin")
#: An offline arm's proxy settings (v0.8.2 Phase 9B-1F): a name under the reserved ``.invalid`` domain (RFC 2606), which never
#: resolves, instead of a loopback port another process could be listening on and forwarding from. A proxy-aware caller
#: therefore fails at a name lookup the child's own hook refuses and records. Configuration only, never the proof: a native
#: program may ignore it, which is what the per-run boundary (``common.offline_boundary``) is for.
UNREACHABLE_PROXY = "http://act-offline-arm.invalid:9"
OFFLINE = {"HTTP_PROXY": UNREACHABLE_PROXY, "HTTPS_PROXY": UNREACHABLE_PROXY, "ALL_PROXY": UNREACHABLE_PROXY, "NO_PROXY": ""}
WINDOWS = "win32"


def _app_modules() -> None:
    if str(common.SCRIPTS) not in sys.path:
        sys.path.insert(0, str(common.SCRIPTS))


def clean_environment(local: Path, temp: Path, **more) -> dict:
    """What a computer with nothing installed offers a first run: Windows' own folders on PATH, an empty LOCALAPPDATA and its own TEMP."""
    system = os.environ.get("SystemRoot", r"C:\Windows")
    env = {key: value for key, value in os.environ.items()
           if key.upper() not in ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "VIRTUAL_ENV", "PIP_CACHE_DIR", "PSMODULEPATH", "HF_HOME")
           and not key.upper().startswith("UV_")}
    for folder in (local, temp):
        folder.mkdir(parents=True, exist_ok=True)
    env.update(PATH=f"{system}\\System32;{system};{system}\\System32\\Wbem;{system}\\System32\\WindowsPowerShell\\v1.0",
               LOCALAPPDATA=str(local), APPDATA=str(local / "roaming"), TEMP=str(temp), TMP=str(temp), **more)
    return env


def long_paths_enabled() -> bool | None:
    """Whether this Windows lets a program use paths past 260 characters: it decides how deep a folder the app can be set up in."""
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\FileSystem") as key:
            return bool(winreg.QueryValueEx(key, "LongPathsEnabled")[0])
    except OSError:
        return None


def tree_size(root: Path) -> tuple[int, int]:
    count = total = 0
    for folder, _folders, files in os.walk(root):
        for name in files:
            count += 1
            try:
                total += (Path(folder) / name).stat().st_size
            except OSError:
                pass
    return count, total


# --------------------------------------------------------------------------- the window under test: whose is it?
#: The creation flag ``bootstrap.launch_gui`` starts the window with (CREATE_NO_WINDOW; never DETACHED_PROCESS, which makes the
#: venv launcher's real-interpreter child open a visible console).
WINDOW_FLAGS = 0x08000000


class _Entry(ctypes.Structure):
    _fields_ = [("dwSize", ctypes.c_uint32), ("cntUsage", ctypes.c_uint32), ("th32ProcessID", ctypes.c_uint32),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", ctypes.c_uint32), ("cntThreads", ctypes.c_uint32),
                ("th32ParentProcessID", ctypes.c_uint32), ("pcPriClassBase", ctypes.c_long), ("dwFlags", ctypes.c_uint32),
                ("szExeFile", ctypes.c_wchar * 260)]


def process_table() -> dict[int, tuple[int, str]]:
    """Every running process as ``{pid: (parent pid, image file name)}``, from one Toolhelp snapshot."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = ctypes.c_void_p
    kernel.CreateToolhelp32Snapshot.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
    kernel.Process32FirstW.argtypes = kernel.Process32NextW.argtypes = [ctypes.c_void_p, ctypes.POINTER(_Entry)]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
    table: dict[int, tuple[int, str]] = {}
    entry = _Entry()
    entry.dwSize = ctypes.sizeof(_Entry)
    more = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
    while more:
        table[int(entry.th32ProcessID)] = (int(entry.th32ParentProcessID), entry.szExeFile)
        more = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    kernel.CloseHandle(snapshot)
    return table


def descendants_of(root: int, table: dict[int, tuple[int, str]]) -> set[int]:
    """``root`` and every process below it. The venv ``python.exe`` is a launcher that starts the real interpreter as a child, so the
    window belongs to a descendant of the process that was started, not to that process itself."""
    owned = {root}
    grew = True
    while grew:
        grew = False
        for pid, (parent, _image) in table.items():
            if parent in owned and pid not in owned:
                owned.add(pid)
                grew = True
    return owned


def inside(image: str, folder: Path) -> bool:
    """Whether a process image lies inside ``folder`` (the extracted copy). An image that cannot be read is never inside."""
    if not image or image == "?":
        return False
    try:
        base = os.path.normcase(os.path.realpath(folder))
        return os.path.normcase(os.path.realpath(image)).startswith(base + os.sep)
    except (OSError, ValueError):
        return False


def owned_window(root: int, copy: Path, table: dict[int, tuple[int, str]], windows_of, image_of) -> dict | None:
    """The top-level Tk window that provably belongs to THIS launch, else ``None``.

    Two things must both hold: its process descends from ``root`` (the process this run started), and that process's image is
    inside the extracted copy. A visible Tk window of any other process -- the production application's, say -- is never returned,
    so nothing but this launch's own window can be sent WM_CLOSE."""
    for pid in sorted(descendants_of(root, table)):
        image = image_of(pid)
        if not inside(image, copy):
            continue
        for item in windows_of(pid):
            if item["class"] == "TkTopLevel" and not item["owner"]:
                return {**item, "pid": pid, "image": image}
    return None


def stop_owned(root: int, copy: Path, table: dict[int, tuple[int, str]], image_of, kill) -> list[int]:
    """End what this launch started and nothing else: descendants of ``root`` whose image is inside the copy, deepest first, then
    ``root`` itself if it is too. Returns the pids it asked to end. (Ending only the launcher would leave the interpreter behind.)"""
    def depth(pid: int) -> int:
        steps = 0
        while pid != root and pid in table and steps < 64:
            pid, steps = table[pid][0], steps + 1
        return steps

    ended: list[int] = []
    for pid in sorted(descendants_of(root, table), key=lambda item: (-depth(item), item)):
        if inside(image_of(pid), copy):
            try:
                kill(pid)
                ended.append(pid)
            except OSError:
                pass
    return ended


# --------------------------------------------------------------------------- stage 0's answer
def resolve_stage_zero(copy: Path, answer: str) -> tuple[Path | None, str]:
    """The interpreter stage 0 named, as an absolute path inside *copy*, or ``(None, why not)``.

    ``bootstrap_host.ps1 -OutFile`` writes the interpreter relative to the app's folder (``files\\runtime-data\\uv\\python\\<pinned
    build>\\python.exe``: plain ASCII, read by cmd.exe from that folder). It is resolved against the EXTRACTED COPY -- never this
    runner's working directory -- and accepted only when it is exactly the copy's own managed interpreter
    (``app_python.managed``), reached through no link, and present. An absolute answer is judged the same way; a path that
    climbs out (``..``), another interpreter (an earlier version's ``files\\runtime-data\\python``, a system Python) or an empty
    answer is refused."""
    _app_modules()
    from shared import app_python, venv_layout

    text = (answer or "").strip()
    if text.startswith('"') and text.endswith('"'):
        text = text[1:-1]
    if not text:
        return None, "stage 0 named no interpreter"
    if '"' in text or any(ord(character) < 32 for character in text):
        return None, f"stage 0's answer is not one path: {text!r}"
    if any(part in ("..", ".") for part in text.replace("\\", "/").split("/")):
        return None, f"stage 0's answer climbs out of the app's folder: {text}"
    named = PureWindowsPath(text)
    if named.drive or named.root:
        candidate = Path(text)
        if not candidate.is_absolute():
            return None, f"stage 0's answer is not a fully qualified path: {text!r}"
    else:
        candidate = Path(copy).joinpath(*named.parts)
    expected = app_python.managed(copy, platform=WINDOWS)
    if os.path.normcase(os.path.abspath(candidate)) != os.path.normcase(os.path.abspath(expected)):
        return None, f"{text} is not the copy's own managed interpreter ({expected})"
    if venv_layout.unsafe_component(copy, candidate) is not None:
        return None, f"{candidate} is reached through a link or lies outside the copy"
    try:
        # Judged inside the copy: the copy's own folder may sit below a link (a temporary root), a link INSIDE it may not.
        relative = Path(os.path.abspath(candidate)).relative_to(Path(os.path.abspath(copy)))
        real, base = Path(os.path.realpath(candidate)), Path(os.path.realpath(copy))
    except (OSError, ValueError) as exc:
        return None, f"{candidate} cannot be resolved inside the copy ({exc})"
    if os.path.normcase(str(real)) != os.path.normcase(str(base.joinpath(relative))):
        return None, f"{candidate} is reached through a link or lies outside the copy"
    if not candidate.is_file():
        return None, f"{candidate} is missing"
    return Path(os.path.abspath(candidate)), ""


# --------------------------------------------------------------------------- the commit's own expectation of the archive
def _git_bytes(repo: Path, *args: str, stdin: bytes | None = None) -> bytes:
    done = subprocess.run(["git", "-C", str(repo), "--literal-pathspecs", *args], input=stdin, capture_output=True,
                          creationflags=common._NO_WINDOW)
    if done.returncode != 0:
        raise common.Blocked(f"git {' '.join(args[:2])} failed: {done.stderr.decode('utf-8', 'replace').strip()[:300]}")
    return done.stdout


def committed_tree(commit: str, repo: Path = REPO) -> dict[str, tuple[str, bytes]]:
    """``{path: (git mode, blob bytes)}`` for every file of *commit*, read from Git -- independently of the packager."""
    listing = _git_bytes(repo, "ls-tree", "-r", "-z", "--full-tree", commit)
    entries = []
    for record in listing.split(b"\0"):
        if not record:
            continue
        meta, _tab, path = record.partition(b"\t")
        mode, kind, oid = meta.decode("ascii").split(" ")
        if kind == "blob":
            entries.append((path.decode("utf-8"), mode, oid))
    if not entries:
        return {}
    out = _git_bytes(repo, "cat-file", "--batch", stdin=("\n".join(oid for _p, _m, oid in entries) + "\n").encode("ascii"))
    blobs, position = {}, 0
    for path, mode, _oid in entries:
        end = out.index(b"\n", position)
        size = int(out[position:end].split(b" ")[2])
        blobs[path] = (mode, out[end + 1:end + 1 + size])
        position = end + 1 + size + 1
    return blobs


def checkout_form(name: str, data: bytes) -> bytes:
    """A Windows batch file as a checkout writes it (``.gitattributes``: ``*.bat text eol=crlf``); every other file as committed."""
    if name.lower().endswith((".bat", ".cmd")):
        return re.sub(rb"(?<!\r)\n", b"\r\n", data)
    return data


def expected_members(tree: dict[str, tuple[str, bytes]]) -> dict[str, tuple[int, bytes]]:
    """What the Windows archive of a commit must hold, from the commit alone: the root files, the Windows launcher, the committed
    reference recordings and every committed file under ``scripts/`` but the developer-only ones -- each ``(mode, bytes)`` in its
    checkout form (``0755`` for the launcher and for a file Git records as executable, ``0644`` otherwise)."""
    wanted = [*ROOT_FILES, BAT]
    wanted += sorted(REFERENCE_MEMBERS)
    wanted += sorted(name for name in tree if name.startswith("scripts/") and name not in DEVELOPER_ONLY)
    expected = {}
    for name in wanted:
        if name in tree:
            mode, data = tree[name]
            expected[name] = (0o755 if name == BAT or mode == "100755" else 0o644, checkout_form(name, data))
    return expected


def audit_members(archive: Path, expected: dict[str, tuple[int, bytes]]) -> tuple[list[str], list[str]]:
    """``(problems, members)``: the archive held to *expected* member by member -- nothing more, nothing missing, the same bytes
    and modes -- and, independently of any expectation, to what may never ship (:data:`FORBIDDEN`, :data:`FORBIDDEN_SUFFIXES`,
    anything outside ``scripts/``, the root files and the reference recordings)."""
    problems: list[str] = []
    members: list[str] = []
    seen: set[str] = set()
    with zipfile.ZipFile(archive) as bundle:
        for info in bundle.infolist():
            name = info.filename
            if info.is_dir() or name.endswith("/"):
                problems.append(f"a folder entry: {name}")
                continue
            members.append(name)
            key = name.casefold()
            if key in seen:
                problems.append(f"duplicate or case-colliding member: {name}")
            seen.add(key)
            if "\\" in name or any(part in ("", ".", "..") for part in name.split("/")):
                problems.append(f"unsafe member path: {name!r}")
            if FORBIDDEN.search(name):
                problems.append(f"must never ship: {name}")
            if name.lower().endswith(FORBIDDEN_SUFFIXES):
                problems.append(f"a kind of file that must not ship: {name}")
            top = name.split("/")[0]
            if "/" not in name and name not in (*ROOT_FILES, BAT):
                problems.append(f"unexpected at the top: {name}")
            elif top not in ("scripts", "files") and "/" in name:
                problems.append(f"unexpected folder: {name}")
            elif top == "files" and not (name.startswith(REFERENCE_ROOT) and name.lower().endswith(".wav")):
                problems.append(f"unexpected under files/: {name}")
            if name not in expected:
                problems.append(f"not in the commit's expected set: {name}")
                continue
            mode, data = expected[name]
            if bundle.read(info) != data:
                problems.append(f"differs from the commit: {name}")
            if info.external_attr >> 16 != 0o100000 | mode:
                problems.append(f"mode {oct((info.external_attr >> 16) & 0o777)} instead of {oct(mode)}: {name}")
    problems += [f"missing: {name}" for name in sorted(set(expected) - set(members))]
    return problems, members


def engine_projects(tree: dict[str, tuple[str, bytes]]) -> dict[str, list[str]]:
    """Each committed engine project folder under ``scripts/tts/engines/`` and which of its project and lock files it holds."""
    found: dict[str, list[str]] = {}
    for name in tree:
        parts = name.split("/")
        if len(parts) == 5 and parts[:3] == ["scripts", "tts", "engines"] and parts[4] in ("pyproject.toml", "uv.lock"):
            found.setdefault("/".join(parts[:4]), []).append(parts[4])
    return {folder: sorted(names) for folder, names in sorted(found.items())}


def version_problems(bundle_files: dict[str, bytes], committed: str) -> list[str]:
    """One version, the commit's: ``version.py``'s ``VERSION`` (read without running it), ``config.toml``'s ``[project] version``
    and the root ``pyproject.toml``'s ``[project] version`` all equal the committed version."""
    _app_modules()
    from shared import release

    problems = []
    try:
        found = {"version.py": release.committed_version(bundle_files["scripts/shared/version.py"])}
        found["config.toml"] = tomllib.loads(bundle_files["config.toml"].decode("utf-8")).get("project", {}).get("version")
        found["pyproject.toml"] = tomllib.loads(bundle_files["pyproject.toml"].decode("utf-8")).get("project", {}).get("version")
    except (KeyError, ValueError, release.ReleaseError) as exc:
        return [f"the version cannot be read ({type(exc).__name__}: {exc})"]
    for where, value in found.items():
        if value != committed:
            problems.append(f"{where} says {value!r}, the commit's version.py says {committed!r}")
    return problems


def recording_problems(members: list[str], tree: dict[str, tuple[str, bytes]], bundle_files: dict[str, bytes]) -> list[str]:
    """The sanctioned reference recordings and no others: six per cloned engine, each the commit's
    bytes."""
    problems = []
    shipped = sorted(name for name in members if name.startswith("files/"))
    if shipped != sorted(REFERENCE_MEMBERS):
        problems.append(f"the archive's recordings are not exactly the sanctioned ones ({len(shipped)} shipped, "
                        f"{len(REFERENCE_MEMBERS)} sanctioned)")
    per_engine: dict[str, int] = {}
    for name in shipped:
        if name in REFERENCE_MEMBERS:
            engine = name.split("/")[2]
            per_engine[engine] = per_engine.get(engine, 0) + 1
        if name not in tree or bundle_files.get(name) != tree[name][1]:
            problems.append(f"not the commit's recording: {name}")
    if not per_engine or any(count != RECORDINGS_PER_ENGINE for count in per_engine.values()):
        problems.append(f"each cloned engine ships {RECORDINGS_PER_ENGINE} recordings; found {per_engine}")
    return problems


def launcher_problems(mode: int | None, data: bytes | None, tree: dict[str, tuple[str, bytes]], members: list[str]) -> list[str]:
    """Why the archive's Windows launcher is not the commit's: present, a regular executable file (``0100755``), the committed
    batch file in its CRLF checkout form; and the macOS launcher absent."""
    problems = []
    if mode is None or data is None:
        problems.append("the Windows launcher is not in the archive")
    else:
        if mode != 0o100755:
            problems.append(f"the Windows launcher's mode is {oct(mode)}, not an executable regular file")
        if BAT not in tree:
            problems.append("the commit holds no Windows launcher to compare with")
        elif data != checkout_form(BAT, tree[BAT][1]) or re.search(rb"(?<!\r)\n", data):
            problems.append("the Windows launcher is not the commit's in its CRLF checkout form")
    if MAC_LAUNCHER in members:
        problems.append("the macOS launcher is in the Windows archive")
    return problems


def project_problems(tree: dict[str, tuple[str, bytes]], members: list[str]) -> list[str]:
    """Why the dependency projects do not all ship: the root ``pyproject.toml`` and ``uv.lock``, and the project and lock of
    every engine the engine registry names -- each committed and in the archive -- and of any other committed engine project."""
    _app_modules()
    from tts.engines import registry

    wanted = {definition.project for definition in registry.DEFINITIONS if definition.project}
    folders = sorted(wanted | set(engine_projects(tree)))
    needed = ["pyproject.toml", "uv.lock", *(f"{folder}/{name}" for folder in folders for name in ("pyproject.toml", "uv.lock"))]
    problems = [f"not committed: {name}" for name in needed if name not in tree]
    problems += [f"not shipped: {name}" for name in needed if name in tree and name not in members]
    return problems


def candidate_binding(commit: str, version: str, sha256: str, tree: str) -> tuple[bool | None, str]:
    """Whether this commit's release candidate pair, if it is already built, holds byte-for-byte this archive.

    ``(None, why)`` when there is no candidate of this commit yet: the recorded SHA-256 is then what the release qualification
    compares. Read only (``release.verify_pair``); nothing in ``dist/`` is written."""
    _app_modules()
    from shared import release, venv_layout

    folder = REPO / "dist" / release.CANDIDATES_DIRNAME / release.candidate_dir_name(version, commit)
    if venv_layout.unsafe_component(REPO, folder) is not None:
        return False, f"the candidate {folder.name} is reached through a link"
    if not os.path.lexists(folder):
        return None, f"no release candidate of {commit[:12]} yet; the release qualification binds its Windows archive to {sha256}"
    if not folder.is_dir():
        return False, f"the candidate {folder.name} is not a directory"
    try:
        manifest = release.verify_pair(folder, commit)
    except (OSError, ValueError, TypeError, AttributeError, release.ReleaseError) as exc:
        return False, f"the candidate {folder.name} does not check out: {exc}"
    if manifest.get("version") != version or manifest.get("tree") != tree:
        return False, f"the candidate {folder.name} does not identify version {version} and tree {tree}"
    windows = [item for item in manifest.get("archives", []) if item.get("platform") == "Windows"]
    if len(windows) != 1:
        return False, f"the candidate {folder.name} has no single Windows archive"
    if windows[0].get("sha256") != sha256:
        return False, f"the candidate's Windows archive is {windows[0].get('sha256')}, this run's is {sha256}"
    return True, f"byte-identical to {folder.name}/{windows[0].get('name')}"


# --------------------------------------------------------------------------- what the copy's offline arms and stop must show
def offline_problems(result: dict) -> list[str]:
    """Why an offline arm's record does not show that nothing could reach the network from the copy's own code: no audited
    attempt, no uv command that could go online, every download question and every direct acquisition refused and recorded,
    setup's standing consent never taken, and no proxy setting that names a reachable host (v0.8.2 Phase 9B-1F)."""
    problems = []
    if result.get("offline") is not True:
        problems.append("the step was not run as an offline arm")
    authority = result.get("authority")
    if not isinstance(authority, dict):
        problems.append("no record of the proxy settings the step ran with")
    else:
        reachable = {key: value for key, value in authority.items()
                     if value and key.upper() in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY") and value != UNREACHABLE_PROXY}
        if reachable:
            problems.append(f"a proxy that could be reached was set: {reachable}")
    if not isinstance(result.get("acquisitions_refused"), list):
        problems.append("no record of the direct acquisition routes refused")
    standing = result.get("standing_consent_refused")
    if not isinstance(standing, list):
        problems.append("no record that setup's own download consent was withheld")
    attempts, refused = result.get("network_attempts"), result.get("uv_refused")
    if not isinstance(attempts, list):
        problems.append("no audit-hook record")
    elif attempts:
        problems.append(f"connections were attempted: {attempts[:3]}")
    if not isinstance(refused, list):
        problems.append("no record of refused uv commands")
    elif refused:
        problems.append(f"a uv command that could go online was asked for: {refused[:2]}")
    commands = result.get("uv_commands")
    if not isinstance(commands, list):
        problems.append("no record of the uv commands")
    elif any(not isinstance(entry, dict) or entry.get("offline") is not True for entry in commands):
        problems.append("a uv command ran without --offline")
    if not isinstance(result.get("consent_asked"), list):
        problems.append("no record of the download questions")
    return problems


def readiness_problems(readiness, *, expect_ready: bool, copy: Path | None = None) -> list[str]:
    """Why what the copy published about its environment is not what it must be: nothing at all after a stopped or failed setup
    (no receipt, nothing current, no import proof); a current receipt and an import proof after a completed one, for the user
    profile, on the copy's own interpreter."""
    if not isinstance(readiness, dict):
        return ["no record of the environment's readiness"]
    if not expect_ready:
        keys = ("receipt", "current", "import_proof")
        found = [key for key in keys if readiness.get(key) is True]
        missing = [key for key in keys if not isinstance(readiness.get(key), bool)]
        problems = [f"readiness was published although setup did not finish: {found}"] if found else []
        if missing:
            problems.append(f"no readiness observation for {missing}")
        return problems
    problems = [f"{key} is missing" for key in ("receipt", "current", "import_proof") if readiness.get(key) is not True]
    if readiness.get("receipt_profile") != "user":
        problems.append(f"the receipt's profile is {readiness.get('receipt_profile')!r}, not the user profile")
    home = readiness.get("receipt_home")
    if copy is not None and (not home or not inside(str(Path(home) / "python.exe"), copy)):
        problems.append(f"the receipt names an interpreter outside the copy: {home}")
    return problems


#: Outcomes of the stop (``fresh_copy.stop_outcome``) that say the operation ended was not shown to be the one observed.
_IDENTITY_OUTCOMES = ("unobserved", "ownership-unknown", "changed-registration", "not-delivered")


def tree_problems(tree) -> list[str]:
    """Why a job-owned child's record does not prove that nothing it started outlived it (``common.owned_tree``)."""
    if not isinstance(tree, dict):
        return ["no record of the child's owned process tree"]
    if tree.get("confirmed") is True and tree.get("left_running") == 0:
        return []
    if "left_running" not in tree:
        return [f"what the child left running is unknown: {tree.get('problem') or 'not read'}"]
    unresolved = "" if tree.get("ended_by_runner") else f"; their end is unresolved: {tree.get('problem') or 'not proved'}"
    return [f"{tree.get('left_running')} process(es) it started were still running when it ended{unresolved}"]


def stop_problems(result: dict, copy: Path, uv_exe: Path, tree=None) -> dict[str, list[str]]:
    """What the B-stop record must show, check by check (an empty list passes). v0.8.2 Phase 9B-1F: the stop's own outcome
    (``fresh_copy.stop_outcome``, from the production stop's record and the exit status read through the observed handle)
    must be ``terminated`` -- the copy's base sync, seen running under its own identity, ended by a stop scoped to it, setup's
    runner reporting it stopped -- and a stop latch or a ``PIP_STOPPED`` answer is never enough on its own; setup must end
    as stopped and say so promptly; nothing it started may outlive it, which the parent's Job Object proves (*tree*,
    ``common.owned_tree``) -- no process list is read; and no readiness may be published."""
    stop = result.get("stop")
    identity, interrupted = [], []
    if not isinstance(stop, dict) or not stop:
        identity.append("no record of the stop")
        stop = {}
    _app_modules()
    from shared import venv_layout

    intended = stop.get("intended")
    if not isinstance(intended, dict):
        intended = {}
    outcome = stop.get("outcome")
    if not stop.get("observed"):
        identity.append("the copy's base uv sync was never seen running" + (" before the bound ran out" if stop.get("timed_out") else ""))
    if (intended.get("subcommand") != "sync" or intended.get("offline") is not True or intended.get("base_sync") is not True
            or not all(isinstance(intended.get(key), str) and venv_layout.same_path(intended[key], expected)
                       for key, expected in (("program_path", uv_exe), ("project", copy), ("environment", copy / ".venv")))):
        identity.append(f"the command stopped is not the copy's base sync: {intended}")
    if outcome in _IDENTITY_OUTCOMES:
        identity.append(f"the stop is not proved to be of the sync that was seen: {outcome} "
                        f"(seen {stop.get('identity')}, production found {stop.get('production')})")
    elif outcome != "terminated":
        interrupted.append(f"the stop did not end the sync it was asked for: {outcome or 'no outcome recorded'} "
                           f"(production {stop.get('production')}, exit {stop.get('exit_code')!r})")
    if stop.get("watcher_finished") is not True:
        interrupted.append("the stop's own watcher did not finish")
    if result.get("ok") is not False or result.get("final") != result.get("stopped_message"):
        interrupted.append(f"setup did not end as stopped: {str(result.get('final'))[:120]}")
    elif "asked_at" in stop and isinstance(result.get("seconds"), (int, float)) and result["seconds"] - stop["asked_at"] > 20:
        interrupted.append(f"setup ended {result['seconds'] - stop['asked_at']:.1f} s after the stop")
    return {"identity": identity, "interrupted": interrupted, "retired": tree_problems(tree),
            "readiness": readiness_problems(result.get("readiness"), expect_ready=False)}


def cache_miss_problems(result: dict) -> list[str]:
    """Why Scenario C's offline setup did not show the intended failure (v0.8.2 Phase 9B-1F): setup reached the copy's own base
    sync, which ran offline and failed; production then asked to download the missing packages and the offline arm refused;
    no online base sync started; setup ended failed and left no finished installation. A safe refusal earlier than the base
    sync is not a product defect, but it is not this experiment either: it is named as such."""
    events = result.get("events")
    if not isinstance(events, list):
        return ["no record of what setup ran"]
    uv = [index for index, event in enumerate(events) if isinstance(event, dict) and isinstance(event.get("uv"), dict)
          and event["uv"].get("base_sync") is True and event["uv"].get("offline") is True]
    if not uv:
        steps = result.get("steps") or []
        return [f"setup never reached its base package sync (a safe early refusal, not the intended package-cache miss): "
                f"stopped after {steps[-1][:2] if steps else 'no step'}: {str(result.get('final'))[:160]}"]
    first = uv[0]
    problems = []
    answer = events[first]["uv"].get("answer")
    if type(answer) is not int or answer == 0:
        problems.append(f"the offline base sync did not fail (it answered {answer!r})")
    later = [event for event in events[first + 1:] if isinstance(event, dict)]
    if not any("consent" in event and event.get("answer") is False for event in later):
        problems.append("production did not ask to download the missing packages, or the question was not refused")
    if any(isinstance(event.get("uv"), dict) and event["uv"].get("base_sync") and not event["uv"].get("offline")
           and not event["uv"].get("refused") for event in later):
        problems.append("an online base sync was started in the offline arm")
    if result.get("ok") is not False:
        problems.append("setup did not end failed")
    state = (result.get("environment") or {}).get("state")
    if state not in ("missing-packages", "unproved-files", "absent", "nonrunnable"):
        problems.append(f"the environment setup left is {state!r}, not an unfinished one")
    return problems


def route_problems(result: dict, python_exists: bool, venv_check) -> list[str]:
    """Why the next start's route is not the launcher's for the state setup left: the child's own derivation (from the
    production checks it ran) must be the one this runner derives from the launcher's inputs it observed itself."""
    _environment = result.get("environment") if isinstance(result.get("environment"), dict) else {}
    expected = fresh_copy.launcher_route(python_exists, venv_check)
    if _environment.get("route") != expected:
        return [f"the copy's record routes the next start to {_environment.get('route')!r}; the launcher's own inputs "
                f"(interpreter present {python_exists}, --venv-check {venv_check!r}) route it to {expected!r}"]
    return []


def seed_python_identity(copy: Path, env: dict, wrap=None) -> dict:
    """Prove the copied interpreter's path, pinned BUILD stamp and full runtime version before setup may use it. The probe is
    an offline arm's process, so it runs inside the per-run boundary when one is given (*wrap*)."""
    _app_modules()
    from shared import app_python, uv_runner

    python, why = resolve_stage_zero(copy, str(app_python.managed(copy, platform=WINDOWS)))
    if python is None:
        raise common.Blocked(why)
    build = uv_runner.interpreter_build(copy, WINDOWS)
    if build != uv_runner.PYTHON_BUILD:
        raise common.Blocked(f"the copied managed Python's BUILD is {build!r}, expected {uv_runner.PYTHON_BUILD}")
    command = ("import os, sys, ssl, venv, ensurepip, tkinter; "
               "assert os.path.samefile(sys.executable, sys.argv[1]); print(sys.version)")
    try:
        argv = [str(python), "-I", "-B", "-c", command, str(python)]
        if wrap is not None:
            argv, env = wrap(argv, env)
        done = subprocess.run(argv, cwd=copy, env=env, capture_output=True, text=True, timeout=30, creationflags=common._NO_WINDOW)
    except (OSError, subprocess.SubprocessError) as exc:
        raise common.Blocked(f"the copied managed Python could not be checked: {exc}") from exc
    version = done.stdout.strip()
    if done.returncode != 0 or version != uv_runner.pins(WINDOWS).python_sys_version:
        raise common.Blocked(f"the copied managed Python did not prove the pinned runtime: exit {done.returncode}, {version!r}")
    return {"path": str(python), "build": build, "sys_version": version}


class Fresh:
    def __init__(self, run: common.Scenario, scratch: Path, boundary: common.OfflineBoundary | None = None) -> None:
        self.run = run
        self.scratch = scratch
        self.archive_facts: dict = {}
        #: The per-run egress denial every offline arm runs inside (v0.8.2 Phase 9B-1F); the online arms run without it.
        self.boundary = boundary

    # ------------------------------------------------------------------ the package
    def package(self) -> Path:
        run = self.run
        _app_modules()
        from shared import release

        try:
            dirty = release.uncommitted_changes(REPO)
            commit = release.resolve_commit(REPO)
        except release.ReleaseError as exc:
            raise common.Blocked(f"the commit cannot be read: {exc}") from exc
        if dirty and not run.args.smoke:
            raise common.Blocked(f"packaged paths have uncommitted changes, so no archive can stand for a commit: {dirty[:6]}")
        if commit != common.git("rev-parse", "HEAD"):
            raise common.Blocked(f"the packager resolved {commit}, the gate qualifies {common.git('rev-parse', 'HEAD')}")
        folder = run.root / "package"
        folder.mkdir()
        try:
            selection = release.select(REPO, commit, ["Windows"])
            members = selection.members["Windows"]
            archive = folder / release.archive_name("Windows", selection.version)
            release.write_archive(archive, members)
            release.validate_archive(archive, members, release.ENTRY_FILES["Windows"])
            built = True, f"{len(members)} members, version {selection.version}"
        except release.ReleaseError as exc:
            built = False, str(exc)
        run.check("package: the release packager built and validated the Windows archive of this commit", built[0], built[1])
        if not built[0]:
            return None
        tree = committed_tree(commit)
        expected = expected_members(tree)
        problems, shipped = audit_members(archive, expected)
        sha256 = common.sha256(archive)
        with zipfile.ZipFile(archive) as bundle:
            files = {name: bundle.read(name) for name in shipped}
            launcher = bundle.getinfo(BAT) if BAT in shipped else None
        committed = release.committed_version(tree["scripts/shared/version.py"][1]) if "scripts/shared/version.py" in tree else "?"
        facts = {"archive": archive.name, "sha256": sha256, "bytes": archive.stat().st_size, "members": len(shipped), "commit": commit,
                 "tree": common.git("rev-parse", f"{commit}^{{tree}}"), "version": committed, "toolchain": release.toolchain()}
        self.archive_facts = facts
        (folder / "package.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
        if not run.check("package: every member is the commit's own file, nothing else is inside and nothing that ships is missing",
                         not problems, problems[:8] or f"{len(shipped)} members, {facts['bytes']} bytes, sha256 {sha256[:16]}", **facts):
            return None
        versions = version_problems(files, committed)
        run.check("package: the version is one version, and it is the commit's", not versions, versions or committed)
        try:
            release._refuse_developer_mode(files.get("config.toml", b""), archive.name)
            developer = ""
        except release.ReleaseError as exc:
            developer = str(exc)
        run.check("package: developer mode ships off", not developer, developer or "developer_mode = false")
        recordings = recording_problems(shipped, tree, files)
        run.check(f"package: exactly the sanctioned reference recordings, {RECORDINGS_PER_ENGINE} per cloned engine, byte for byte",
                  not recordings, recordings or sorted(Path(name).name for name in shipped if name.startswith("files/")))
        mode = launcher.external_attr >> 16 if launcher is not None else None
        wrong = launcher_problems(mode, files.get(BAT), tree, shipped)
        run.check("package: the Windows launcher is the commit's, in its CRLF checkout form, executable, and the macOS one is absent",
                  not wrong, wrong or {"mode": oct(mode & 0o777)})
        unshipped = project_problems(tree, shipped)
        run.check("package: the root project and every engine's own project and lock ship", not unshipped,
                  unshipped or {"engines": sorted(engine_projects(tree))})
        bound, detail = candidate_binding(commit, committed, sha256, facts["tree"])
        facts["candidate_binding"] = {"matched": bound, "detail": detail}
        (folder / "package.json").write_text(json.dumps(facts, indent=1), encoding="utf-8")
        if bound is not None:
            run.check("package: the archive is byte-identical to this commit's release candidate", bound, detail)
        else:
            run.log(f"package: {detail}")
        return None if (wrong or unshipped or developer or bound is False or versions or recordings) else archive

    def extract(self, archive: Path, name: str) -> Path:
        copy = self.scratch / name / "Audiobook Creation Tool"
        copy.mkdir(parents=True)
        with zipfile.ZipFile(archive) as bundle:
            bundle.extractall(copy)
        self.run.log(f"extract {name}: {copy} ({len(str(copy))} characters)")
        return copy

    # ------------------------------------------------------------------ steps inside a copy
    def env(self, name: str, *, offline: bool) -> dict:
        return clean_environment(self.scratch / name / "localappdata", self.scratch / name / "t", **(OFFLINE if offline else {}))

    def stage_zero(self, copy: Path, name: str) -> str | None:
        target = copy / "files" / "temp" / "bootstrap" / "selected-python.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        began = time.monotonic()
        done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(copy / "scripts" / "shared" / "bootstrap_host.ps1"),
                               "-OutFile", str(target), "-AssumeYes"], cwd=copy, env=self.env(name, offline=False), capture_output=True,
                              text=True, timeout=1200, creationflags=0x08000000)
        (self.run.root / f"{name}-stage0.log").write_text(done.stdout + "\n--- stderr\n" + done.stderr, encoding="utf-8")
        answer = target.read_text(encoding="utf-8", errors="replace") if target.is_file() else ""
        python, why = resolve_stage_zero(copy, answer) if done.returncode == 0 else (None, f"stage 0 exited {done.returncode}")
        self.run.check(f"{name}: stage 0 gave the app its own Python, inside its folder", python is not None,
                       f"exit {done.returncode} in {time.monotonic() - began:.0f} s; {python or why}; {done.stdout[-200:] if python is None else ''}")
        return str(python) if python is not None else None

    def act(self, label: str, copy: Path, python: str, mode: str, *, offline: bool, name: str, timeout: float, extra=()) -> dict | None:
        """One step in its own job-owned child. An offline arm runs inside the per-run boundary and is never given consent; an
        online arm (A's install, C's consented recovery) runs without the boundary and only with its own declared grant. The
        step stands only when the child exited 0 with its own finished record of this copy, step and interpreter, and the
        job proves nothing it started outlived it (v0.8.2 Phase 9B-1F). The record is returned with the parent's own
        observation of the tree as ``result["tree"]``."""
        flags = ["--offline"] if offline else []
        if offline and "--consent-yes" in extra:
            raise ValueError("an offline arm is never given download consent")
        if offline and self.boundary is None:
            raise common.Blocked(f"{label} is an offline arm and no per-run offline boundary was given: {common.NO_BOUNDARY}")
        record = self.run.child(label, HERE / "fresh_copy.py", ["--copy", str(copy), "--mode", mode, *flags, *extra], timeout=timeout,
                                env=self.env(name, offline=offline), python=python, exact_env=True, job=True,
                                wrap=self.boundary.wrap if offline else None)
        _app_modules()
        from shared import venv_layout

        result = record.get("result")
        if not isinstance(result, dict):
            result = {}
        correct_identity = (result.get("mode") == mode and result.get("offline") is offline
                            and all(isinstance(result.get(key), str) and venv_layout.same_path(result[key], expected)
                                    for key, expected in (("python", python), ("copy", copy), ("app_root", copy))))
        exited_cleanly = record.get("ended") == "exited" and type(record.get("exit")) is int and record["exit"] == 0
        left = tree_problems(record.get("tree"))
        if not (exited_cleanly and result.get("finished") is True and correct_identity
                and "error" not in result and "refused" not in result) or (left and "--stop-at-base-sync" not in extra):
            self.run.check(f"{label}: the step ran and left a record", False,
                           result.get("error") or result.get("refused") or record.get("no_result") or "; ".join(left)
                           or f"{record.get('ended')}, exit {record.get('exit')}, copy/step identity matched: {correct_identity}")
            return None
        return {**result, "tree": record.get("tree")}

    def venv_check(self, copy: Path, name: str) -> int | str | None:
        """What the launcher asks first (``.venv\\Scripts\\python.exe bootstrap.py --venv-check``): ``None`` when that interpreter
        is not there (the launcher's first run), its exit code, or why it did not answer -- an interpreter that cannot start is
        a repair to the launcher, never a pass."""
        python = copy / ".venv" / "Scripts" / "python.exe"
        if not python.is_file():
            return None
        argv, env = [str(python), str(copy / "scripts" / "shared" / "bootstrap.py"), "--venv-check"], self.env(name, offline=True)
        if self.boundary is not None:  # an offline probe: inside the per-run boundary like every offline arm
            argv, env = self.boundary.wrap(argv, env)
        try:
            return subprocess.run(argv, cwd=copy, env=env, capture_output=True, timeout=300, creationflags=0x08000000).returncode
        except (OSError, subprocess.SubprocessError) as exc:
            return f"did not start: {type(exc).__name__}"

    def seed(self, source: Path, target: Path, name: str, *, cache: bool) -> dict:
        """Give a new extraction what A verified, never more: stage 0's outputs (the pinned uv, the Python archive in the app's
        mirror, the managed Python's own versioned folder -- never the minor-version link uv puts beside it) and, with
        *cache*, the uv package cache, the app's FFmpeg and its sentence data. Nothing that is a link is copied; no environment,
        receipt or recorded state goes across. Each stage 0 output is proved again where it lands."""
        _app_modules()
        from shared import nltk_store, uv_runner, venv_layout

        def relative(path: Path) -> Path:
            return Path(path).relative_to(source)

        items = [relative(uv_runner.uv_exe(source, WINDOWS)), relative(uv_runner.mirror_archive(source, WINDOWS)),
                 relative(uv_runner.managed_python_home(source, WINDOWS))]
        if cache:
            items += [relative(uv_runner.cache_dir(source)), Path("files") / "bin", relative(nltk_store.data_dir(source))]
        copied = {}
        for item in items:
            origin, destination = source / item, target / item
            if venv_layout.unsafe_component(source, origin) or venv_layout.unsafe_component(target, destination):
                raise common.Blocked(f"the seed source or destination is reached through a link: {item}")
            for folder, folders, files in os.walk(origin):
                for entry in [*folders, *files]:
                    path = Path(folder) / entry
                    if venv_layout.is_link(path):
                        raise common.Blocked(f"what A left to reuse holds a link, which is never copied: {path}")
            if origin.is_dir():
                shutil.copytree(origin, destination, symlinks=False)
            elif origin.is_file():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(origin, destination)
            else:
                raise common.Blocked(f"A left nothing to reuse at {item}")
            copied[str(item)] = tree_size(destination)[0] if destination.is_dir() else 1
        pins = uv_runner.pins(WINDOWS)
        uv_problem = uv_runner.uv_problem(target, WINDOWS)
        if uv_problem:
            raise common.Blocked(uv_problem)
        if uv_runner.file_sha256(uv_runner.mirror_archive(target, WINDOWS)) != pins.python_sha256:
            raise common.Blocked("the copied Python archive does not match the pinned SHA-256")
        proved = {"uv": "the pinned uv", "python archive": "the pinned archive",
                  "managed python": seed_python_identity(target, self.env(name, offline=True),
                                                         self.boundary.wrap if self.boundary is not None else None)}
        transplanted = [name for name in (".venv", ".venv-engines", "files/runtime-data/environment-profile.json",
                                          "files/runtime-data/ffmpeg-state.json") if os.path.lexists(target / name)]
        return {"copied": copied, "proved": proved, "transplanted": transplanted}

    def launch_and_close(self, copy: Path, name: str) -> None:
        """The real window, started as the launcher starts it, seen on the desktop, closed, and gone with exit status 0.

        Started as ``bootstrap.launch_gui`` starts it: the copy's venv ``python.exe`` (``pythonw.exe`` is blocked by Smart App
        Control) with CREATE_NO_WINDOW. That ``python.exe`` is a launcher that starts the real interpreter as its child, so the
        window is found among the DESCENDANTS of the process started here, and only one whose image is inside this extracted
        copy: no other visible Tk window (the production application's, for one) is ever a candidate for WM_CLOSE. The launcher
        returns the interpreter's own exit status, so waiting for it reports that status."""
        sys.path.insert(0, str(common.GATE_DIR))
        from adapters.windows import native_input as native
        from helpers import winproc

        env = self.env(name, offline=True)
        env["PATH"] = f"{copy / 'files' / 'bin'}{os.pathsep}{env['PATH']}"  # as bootstrap.launch_gui hands the app its own FFmpeg
        output = self.run.root / f"{name}-window.log"
        with output.open("wb") as sink:  # what the window says is kept: a start that fails is reported with it
            child = subprocess.Popen([str(copy / ".venv" / "Scripts" / "python.exe"), str(copy / "scripts" / "launcher.py")],
                                     cwd=copy / "scripts", env=env, stdin=subprocess.DEVNULL, stdout=sink, stderr=subprocess.STDOUT,
                                     creationflags=WINDOW_FLAGS)
        window = None
        seen: set[int] = set()
        deadline = time.monotonic() + 120
        while time.monotonic() < deadline and child.poll() is None and window is None:
            table = process_table()
            seen |= {pid for pid in descendants_of(child.pid, table) if inside(winproc._image_name(pid), copy)}
            window = owned_window(child.pid, copy, table, native.windows_of, winproc._image_name)
            time.sleep(0.25)
        said = output.read_text(encoding="utf-8", errors="replace")[-400:] if output.is_file() else ""
        self.run.check(f"{name}: the application's window opened", window is not None,
                       {key: window[key] for key in ("hwnd", "title", "pid", "image")} if window else f"exit {child.poll()}; {said}")
        if window is not None:
            time.sleep(2.0)
            ctypes.windll.user32.PostMessageW(window["hwnd"], 0x0010, 0, 0)  # WM_CLOSE, as the window's own close button sends
        try:
            code = child.wait(60)
        except subprocess.TimeoutExpired:
            stop_owned(child.pid, copy, process_table(), winproc._image_name, lambda pid: os.kill(pid, signal.SIGTERM))
            code = "stopped after 60 s"
        self.run.check(f"{name}: it closed and exited cleanly", code == 0, f"exit {code}; window {window and window['title']!r}")
        table = process_table()
        left = sorted(pid for pid in seen if pid in table and inside(winproc._image_name(pid), copy))
        for pid in left:  # never leave a process of this run behind, whatever the verdict (each is proved inside the copy)
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        self.run.check(f"{name}: nothing the window started is left running", not left, left or "none")

    # ------------------------------------------------------------------ the three extractions
    def first(self, archive: Path) -> tuple[Path, str] | None:
        run, name = self.run, "A"
        copy = self.extract(archive, name)
        before = {item.name for item in copy.iterdir()}
        run.check("A: a fresh extraction holds the application and nothing set up",
                  before == {"scripts", "files", *ROOT_FILES, BAT} and not any(os.path.lexists(copy / folder) for folder in (".venv", ".venv-engines")),
                  sorted(before))
        python = self.stage_zero(copy, name)
        if python is None:
            return None
        result = self.act("A-install", copy, python, "install", offline=False, name=name, timeout=5400)
        if result is None:
            return None
        run.check("A: the real first-run base setup completed", result["ok"] and result["final"].startswith("Setup"),
                  f"{result['final']} in {result['seconds']} s; steps {[step[1] for step in result['steps']]}")
        run.check("A: it went through its five steps in order", [step[0] for step in result["steps"]] == [0, 1, 2, 3, 4, 5],
                  [step[:2] for step in result["steps"]])
        run.check("A: the environment check now says it can launch", self.venv_check(copy, name) == 0, self.venv_check(copy, name))
        run.check("A: the environment's receipt is current for this copy's lock, interpreter and user profile, and its imports are proved",
                  not readiness_problems(result.get("readiness"), expect_ready=True, copy=copy),
                  readiness_problems(result.get("readiness"), expect_ready=True, copy=copy) or result.get("readiness"))
        programs = sorted(str(item.relative_to(copy)) for item in (copy / "files" / "bin").rglob("ff*.exe"))
        run.check("A: FFmpeg is the app's own, inside its folder", any(Path(item).name == "ffmpeg.exe" for item in programs)
                  and any(Path(item).name == "ffprobe.exe" for item in programs), programs)
        venv = str(copy / ".venv" / "Scripts" / "python.exe")
        status = self.act("A-status", copy, venv, "status", offline=True, name=name, timeout=600)
        if status is not None:
            run.check("A: the installed environment imports what the app needs", all(value is True for value in status["imports"].values())
                      and status["venv_python"], status["imports"])
            run.check("A: FFmpeg is proved and the sentence data is in place", status["ffmpeg_verified"] and not status["sentence_data_problem"]
                      and Path(status["ffmpeg"]).resolve().is_relative_to(copy), [status["ffmpeg"], status["sentence_data_problem"]])
            cache = status.get("repair_cache") or {}
            run.check("A: the uv package cache is the app's own, inside its folder (its sufficiency is what the offline repair proves)",
                      bool(cache.get("exists")) and not cache.get("link") and inside(str(Path(cache.get("path", "")) / "x"), copy), cache)
            voices, counts = status["voices"], status["voice_counts"]
            _app_modules()
            from tts.engines import registry

            backends = [definition.key for definition in registry.DEFINITIONS if WINDOWS in definition.platforms]
            optional = {key: value for key, value in voices.items() if not key.startswith("edge:")}
            run.check("A: every engine's voices are listed, and the Edge voices need nothing installed", all(counts.get(backend, 0) > 0
                      for backend in backends) and all(value["usable"] is True for key, value in voices.items() if key.startswith("edge:")),
                      {"expected": backends, "counts": counts})
            wrong = {key: value for key, value in optional.items() if value["usable"] is not False or not value["reason"].strip()}
            run.check("A: every optional voice says it is not installed, with a reason, and asking made no connection",
                      bool(optional) and not wrong and not status["network_attempts"],
                      wrong or {"voices": len(optional), "attempts": status["network_attempts"],
                                "reasons": sorted({value["reason"] for value in optional.values()})})
            engines = status.get("engines") or {}
            installed = {key: value for key, value in engines.items() if value.get("environment") or any(value.get("earlier", {}).values())
                         or not value.get("receipt_problem")}
            wanted = [definition.key for definition in registry.DEFINITIONS
                      if definition.placement == registry.PLACEMENT_ENGINE and WINDOWS in definition.platforms]
            run.check("A: no optional engine is installed by the base setup: no engine environment, earlier engine or model",
                      sorted(engines) == sorted(wanted) and not installed and not status.get("model_files"),
                      installed or {"engines": sorted(engines), "model files": status.get("model_files")})
            unoffered = sorted(key for key, value in optional.items() if not value["offered"])
            run.check("A: the app would offer Install & Continue for each of them, and installs none by itself", not unoffered,
                      unoffered or sorted({str(value["offered"]) for value in optional.values()}))
        tools = self.act("A-tools", copy, venv, "tools", offline=True, name=name, timeout=600)
        contained = False
        if tools is not None:
            contained = (Path(tools["output_base"]).is_relative_to(run.root) and Path(tools["settings_file"]).is_relative_to(copy)
                         and not tools["reveals"])
            run.check("A: the copy's settings are its own, its output base is inside this run, and no folder window was asked for",
                      contained, {key: tools[key] for key in ("settings_file", "output_base", "reveals")})
            run.check("A: the real launcher builds all six tools with no error and writes no output", len(tools["offered"]) == 6
                      and all(shown for _key, shown in tools["visited"]) and not tools["errors"] and not tools["output_created"],
                      {"offered": tools["offered"], "errors": tools["errors"][:2], "boxes": tools["message_boxes"][:3]})
        if contained:
            self.launch_and_close(copy, name)
        else:
            run.check("A: the application's window opened", False, "not started: the copy's output base and settings were not proved to be its own")
        run.check("A: nothing was installed outside the app's folder", tree_size(self.scratch / name / "localappdata")[0] == 0
                  or not any((self.scratch / name / "localappdata").rglob("python*.exe")),
                  f"{tree_size(self.scratch / name / 'localappdata')[0]} files under the stand-in LOCALAPPDATA")
        return copy, python

    def repair(self, copy: Path, python: str) -> None:
        run, name = self.run, "A"
        victim = copy / ".venv" / "Lib" / "site-packages" / "mutagen"
        if not run.check("repair: the package to damage is installed", victim.is_dir(), victim):
            return
        shutil.rmtree(victim)
        damaged = self.venv_check(copy, name)
        result = self.act("A-repair", copy, python, "repair", offline=True, name=name, timeout=3600)
        if result is None:
            return
        run.check("repair: the real repair restored the environment from the copy's own uv cache", result["ok"] and victim.is_dir(),
                  f"{result['final']} in {result['seconds']} s (the check before it answered {damaged})")
        run.check("repair: the copy-side offline controls held", not offline_problems(result), offline_problems(result) or
                  {"uv commands": len(result.get("uv_commands") or []), "download questions refused": result.get("consent_asked")})
        run.check("repair: the receipt is current again and the imports are proved",
                  not readiness_problems(result.get("readiness"), expect_ready=True, copy=copy),
                  readiness_problems(result.get("readiness"), expect_ready=True, copy=copy) or "current")
        run.check("repair: the environment check says it can launch again", self.venv_check(copy, name) == 0, self.venv_check(copy, name))

    def second(self, archive: Path, first: Path) -> None:
        run, name = self.run, "B"
        copy = self.extract(archive, name)
        seeded = self.seed(first, copy, name, cache=True)
        run.check("B: seeded only with what A verified -- stage 0's outputs, the uv cache, FFmpeg, sentence data -- and nothing set up",
                  not seeded["transplanted"] and seeded["proved"]["uv"] == "the pinned uv"
                  and seeded["proved"]["python archive"] == "the pinned archive", seeded)
        _app_modules()
        from shared import app_python, uv_runner

        python = str(app_python.managed(copy, platform=WINDOWS))
        stopped = self.act("B-stop", copy, python, "install", offline=True, name=name, timeout=1800, extra=["--stop-at-base-sync", "600"])
        if stopped is not None:
            judged = stop_problems(stopped, copy, uv_runner.uv_exe(copy, WINDOWS), tree=stopped.get("tree"))
            run.check("B: setup was stopped while its own base uv sync was running, through the production stop", not judged["identity"],
                      judged["identity"] or stopped.get("stop"))
            run.check("B: the stop ended that sync, and setup ended as stopped and said so, promptly", not judged["interrupted"],
                      judged["interrupted"] or f"{stopped['final'][:80]}")
            run.check("B: nothing the stopped setup started was left running", not judged["retired"],
                      judged["retired"] or {"job": stopped.get("tree")})
            run.check("B: the stopped setup published no readiness (no receipt, no import proof)", not judged["readiness"],
                      judged["readiness"] or stopped.get("readiness"))
            run.check("B: the copy-side offline controls held while setup was stopped", not offline_problems(stopped), offline_problems(stopped) or "offline")
        again = self.act("B-install", copy, python, "install", offline=True, name=name, timeout=3600)
        if again is not None:
            run.check("B: run again, setup completed offline from the reused files", again["ok"], f"{again['final']} in {again['seconds']} s")
            run.check("B: its receipt is current and its imports are proved", not readiness_problems(again.get("readiness"), expect_ready=True,
                      copy=copy), readiness_problems(again.get("readiness"), expect_ready=True, copy=copy) or "current")
            run.check("B: the copy-side offline controls held on retry", not offline_problems(again), offline_problems(again) or "offline")
            run.check("B: the environment check says it can launch", self.venv_check(copy, name) == 0, self.venv_check(copy, name))

    def third(self, archive: Path, first: Path) -> None:
        """Scenario C (v0.8.2 Phase 9B-1F): offline with nothing to reuse, setup must fail at its package step -- the intended
        failure, told apart from a safe refusal earlier -- and publish nothing; the state it left is classified and the next
        start follows the launcher's own route for that state (first run, repair, or the launch path), headless. Offline that
        start refuses honestly; with the network back and the download agreed to it must finish, and the result is proved
        ready by every proof, not by its files. A PASS needs both the intended failure and the actual recovery."""
        run, name = self.run, "C"
        copy = self.extract(archive, name)
        seeded = self.seed(first, copy, name, cache=False)
        _app_modules()
        from shared import app_python

        run.check("C: seeded with stage 0's outputs only: no package cache, FFmpeg or sentence data",
                  not seeded["transplanted"] and len(seeded["copied"]) == 3 and seeded["proved"]["uv"] == "the pinned uv"
                  and seeded["proved"]["python archive"] == "the pinned archive", seeded)
        managed = str(app_python.managed(copy, platform=WINDOWS))
        venv = str(copy / ".venv" / "Scripts" / "python.exe")
        failed = self.act("C-offline", copy, managed, "install", offline=True, name=name, timeout=1800)
        if failed is None:
            return
        run.check("C: offline and with no package cache, setup fails and says so", failed["ok"] is False and bool(failed["final"].strip()),
                  f"{failed['final'][:160]} after {failed['seconds']} s")
        run.check("C: the failed setup published no readiness", not readiness_problems(failed.get("readiness"), expect_ready=False),
                  readiness_problems(failed.get("readiness"), expect_ready=False) or failed.get("readiness"))
        run.check("C: the copy-side offline controls held (download consent was refused)", not offline_problems(failed),
                  offline_problems(failed) or {"refused": failed.get("consent_asked")})
        run.check("C: the setup log is there to read", any((copy / "files" / "runtime-data" / "logs").glob("setup_*.log")), "")
        missed = cache_miss_problems(failed)
        run.check("C: setup reached its base package sync and failed there for want of the package cache (the intended failure)",
                  not missed, missed or {"events": failed.get("events", [])[:6]})
        environment = failed.get("environment") if isinstance(failed.get("environment"), dict) else {}
        run.check("C: the state the failed setup left is recorded, and it is not a finished installation",
                  environment.get("state") in fresh_copy.ENVIRONMENT_STATES and environment.get("state") != "ready",
                  {key: environment.get(key) for key in ("state", "venv", "python", "runs", "health", "venv_check", "modules_present")})
        exists, answer = Path(venv).is_file(), self.venv_check(copy, name)
        route = fresh_copy.launcher_route(exists, answer)
        wrong = route_problems(failed, exists, answer)
        run.check("C: the next start takes the launcher's own route for that state", not wrong,
                  wrong or {"state": environment.get("state"), "route": route, "venv-check": answer})
        # The launcher runs its launch path on the environment's own Python, and a first run or a repair on the app's own.
        offline = self.act("C-next-start-offline", copy, venv if route == "launch-only" else managed, "next-start", offline=True,
                           name=name, timeout=1800)
        if offline is not None:
            before, after = offline["before"], offline["after"]
            run.check("C: (headless) the next start does not take the failed setup for a finished installation",
                      offline.get("route") == route and before["requirements_current"] is False and before["modules_present"] is False,
                      {"route": offline.get("route"), "before": before})
            run.check("C: (headless) still offline it cannot finish, says so, and records nothing as installed", offline["reconciled"] is False
                      and bool(offline["message"].strip()) and after["requirements_current"] is False and after["modules_present"] is False
                      and not readiness_problems(after.get("readiness"), expect_ready=False), {"message": offline["message"], "after": after})
            run.check("C: (headless) FFmpeg is said to be unavailable, with the reason", offline["ffmpeg_ready"] is False
                      and bool(offline["ffmpeg_notice"].strip()), offline["ffmpeg_notice"][:200])
            run.check("C: (headless) the copy-side offline controls held on the next start", not offline_problems(offline), offline_problems(offline) or "offline")
        if route == "launch-only":
            # Only the launch path opens the application on an unfinished installation: a first run or a repair does not.
            tools = self.act("C-tools", copy, venv, "tools", offline=True, name=name, timeout=600)
            if tools is not None:
                run.check("C: as its message says, the application still opens: the launcher builds all six tools with no error",
                          Path(tools["output_base"]).is_relative_to(run.root) and len(tools["offered"]) == 6 and all(shown for _key, shown in tools["visited"])
                          and not tools["errors"] and not tools["output_created"], {"offered": tools["offered"], "errors": tools["errors"][:2]})
        # The network is back: the launcher decides again from what is there now.
        exists, answer = Path(venv).is_file(), self.venv_check(copy, name)
        recovery = fresh_copy.launcher_route(exists, answer)
        online = self.act("C-next-start-online", copy, venv if recovery == "launch-only" else managed, "next-start", offline=False,
                          name=name, timeout=5400, extra=["--consent-yes"])
        if online is None:
            return
        after = online["after"]
        run.check("C: (headless) with the network back and the download agreed to, the next start finishes the installation by itself",
                  online.get("route") == recovery and online["reconciled"] is True and after["requirements_current"] is True
                  and after["modules_present"] is True and online["imports_proved"][0] is True and bool(online.get("consent_asked")),
                  {"route": online.get("route"), "message": online["message"], "after": after, "imports": online["imports_proved"],
                   "asked": online.get("consent_asked"), "seconds": online["seconds"]})
        run.check("C: and FFmpeg is the app's own again, proved", online["ffmpeg_ready"] is True, online["ffmpeg_notice"] or "ready")
        status = self.act("C-status", copy, venv, "status", offline=True, name=name, timeout=600)
        if status is not None:
            run.check("C: the recovered environment imports what the app needs and its FFmpeg is inside its folder",
                      all(value is True for value in status["imports"].values()) and status["ffmpeg_verified"]
                      and Path(status["ffmpeg"]).resolve().is_relative_to(copy), {"imports": status["imports"], "ffmpeg": status["ffmpeg"]})
            ready = readiness_problems(status.get("readiness"), expect_ready=True, copy=copy)
            state = (status.get("environment") or {}).get("state")
            check = self.venv_check(copy, name)
            if state != "ready":
                ready.append(f"the environment is {state!r}, not ready")
            if check != 0:
                ready.append(f"the launcher's own check answers {check!r}, not 0")
            run.check("C: after recovery the environment is ready by every proof: the copy's managed interpreter, the current lock, "
                      "its receipt and import proof, the user profile, and the launcher's own check", not ready,
                      ready or {"state": state, "venv-check": check, "readiness": status.get("readiness")})
            deferred = status.get("sentence_data_problem")
            run.check("C: the sentence data is in place or its deferral is said", isinstance(deferred, str),
                      {"sentence data": (f"deferred: {deferred}" if deferred else "in place") if isinstance(deferred, str) else deferred})


def prerequisites(repo: Path) -> list[str]:
    """What must be in this checkout for there to be anything to package and set up: the application, its stage 0, the root
    project and lock, and every engine's own project and lock (from the engine registry, read only once the application is
    there). The retired ``scripts/requirements.txt`` is not one of them."""
    needed = ["scripts/shared/release.py", "scripts/launcher.py", "scripts/tts/epub2tts_gui.py", "scripts/shared/bootstrap.py",
              "scripts/shared/bootstrap_host.ps1", "scripts/tts/engines/registry.py", *ROOT_FILES, BAT]
    missing = [name for name in needed if not (Path(repo) / name).is_file()]
    if missing:
        return missing
    _app_modules()
    from tts.engines import registry

    projects = [f"{definition.project}/{name}" for definition in registry.DEFINITIONS if definition.project
                for name in ("pyproject.toml", "uv.lock")]
    return [name for name in projects if not (Path(repo) / name).is_file()]


def body(run: common.Scenario) -> None:
    if run.args.network != "online-setup":
        raise common.Blocked("a first-run setup downloads the app's Python, packages and FFmpeg and this run was not given "
                             "--network online-setup; nothing was downloaded")
    if sys.platform != "win32":
        raise common.Blocked("this scenario is Windows'")
    missing = prerequisites(REPO)
    if missing:
        raise common.Blocked(f"the application is not complete here, so there is nothing to package: missing {missing}")
    temp = Path(os.environ["TEMP"]).resolve()
    if "act-gate" not in temp.parts:
        raise common.Blocked(f"TEMP is {temp}, not the gate's own scratch: run this through verify.py so its folders are owned and removed by the gate")
    # v0.8.2 Phase 9B-1F: A's repair, B and C's offline steps need a per-run egress denial that binds native processes and their
    # descendants, proved before anything runs; without one the scenario is BLOCKED here, before anything is packaged or
    # downloaded. The online arms (stage 0 and A's install, C's consented recovery) run outside it with --network online-setup.
    boundary, why = common.offline_boundary()
    if boundary is None:
        raise common.Blocked(f"the offline arms (A's repair, B and C) cannot run: {why}; nothing was packaged or downloaded")
    proof = boundary.prove(run.root / "boundary")
    unproved = common.boundary_proof_problems(proof)
    if unproved:
        raise common.Blocked(f"the per-run offline boundary {getattr(boundary, 'name', '?')!r} was not proved: {unproved}")
    scratch = temp.parent / "fw"
    scratch.mkdir()
    facts = {"elevated": bool(ctypes.windll.shell32.IsUserAnAdmin()), "scratch": str(scratch), "long_paths": long_paths_enabled(),
             "offline_boundary": proof}
    identity = run.identity(**facts)
    run.log(f"identity: HEAD {identity['head']}, elevated {identity['elevated']}, scratch {scratch}")
    run.check("this run is not elevated: setup needs no administrator rights", not identity["elevated"], identity["elevated"])
    fresh = Fresh(run, scratch, boundary)
    archive = fresh.package()
    run.identity(**facts, archive=fresh.archive_facts)  # the qualified archive is named beside the HEAD the gate checks
    if archive is None or run.args.smoke:
        return
    first = fresh.first(archive)
    if first is None:
        return
    copy, python = first
    fresh.repair(copy, python)
    fresh.second(archive, copy)
    fresh.third(archive, copy)
    sizes = {name: tree_size(scratch / name)[1] // 2**20 for name in ("A", "B", "C") if (scratch / name).is_dir()}
    run.log(f"scratch used (MB): {sizes}; the gate removes it when this run passes and keeps it when it does not")


def main(argv=None) -> int:
    run = common.start("fresh-windows", argv, network=("online-setup",))
    return run if isinstance(run, int) else run.finish(body)


if __name__ == "__main__":
    raise SystemExit(main())
