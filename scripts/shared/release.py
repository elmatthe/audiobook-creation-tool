"""Developer release-packaging helper — NOT part of the running application.

Run this by hand from a dev checkout (it needs Git; the application never does):

    python scripts/shared/release.py build              # a candidate pair from HEAD, under dist/candidates/
    python scripts/shared/release.py promote <folder>    # publish one qualified candidate pair, all or nothing

``build`` (also what the script does with no arguments) packages **one exact commit**: HEAD, resolved once. Every
member is read from that commit's Git tree -- the blob bytes, never the working tree's -- so a checkout with CRLF
conversion and one with LF package the same bytes, and nothing of the working tree (its files, their timestamps or
modes) reaches an archive (v0.8.2 Phase 7). The one transformation is the repository's own declared checkout form for
Windows batch files: ``.gitattributes`` says ``*.bat`` and ``*.cmd`` are ``text eol=crlf``, so their lone LFs become
CRLF exactly as a checkout writes them (cmd.exe misparses an LF-only batch file); the build refuses if the committed
``.gitattributes`` stops saying so. The build still refuses while a packaged path has uncommitted changes, so a
candidate is never mistaken for the state of a dirty working tree.

Two archives per candidate:

    AudiobookTool-Windows-vX.Y.Z.zip
    AudiobookTool-MacOS-vX.Y.Z.zip

(``vX.Y.Z`` is :func:`release_tag` of the **committed** ``scripts/shared/version.py``: a version with build metadata,
``0.8.0+macos.1``, is named after its tag, ``v0.8.0-macos.1``, because GitHub rewrites ``+`` in release asset names.)
Both carry the same ``scripts/`` tree; they differ only in which double-click launcher sits at the archive root
(``.bat`` vs ``.command``). Exactly 18 named clone reference WAVs ship from ``files/Cloned-Voice-Uploads/<Engine>/``;
no other ``files/`` content ships.

**Deterministic archives.** Members are written in a fixed order (the root files as named, the launcher, the
reference WAVs as named, then ``scripts/`` in Git's own path order), every member with the same timestamp
(:data:`ZIP_DATE_TIME`), Unix as the originating system and an explicit mode (``0755`` for the launchers and for a
file Git records as executable, ``0644`` otherwise), DEFLATE at level :data:`COMPRESS_LEVEL`, UTF-8 names, no
directory entries, no extra fields and no comment. The same commit built again with the same Python and zlib gives
byte-identical archives; other zlib versions may compress differently (the names, order, sizes, CRCs and contents
stay the same), and the manifest records the toolchain.

**Packaging by explicit scope.** The root files are a named list, the clone references are a named list, and exactly
one tree (``scripts/``) is walked -- in the commit, not on disk. Nothing is copied wholesale and then pruned, so a file
this module does not name cannot leak because somebody forgot an exclusion. Inside ``scripts/`` the two developer
entry points (:data:`DEVELOPER_ONLY_SCRIPTS`) stay behind by name; anything committed there that must never ship (an
environment, bytecode, a binary, a nested archive, folder metadata) **stops the build** rather than being dropped
silently, as does a link, a submodule, an unsafe member name, two members that would collide once extracted (the same
file, or a file where another needs a folder, or one folder spelled two ways, on a case-insensitive or
Unicode-normalising file system), a missing required file or engine project, or a ``config.toml`` that does not say
``developer_mode = false``.

**Candidates and promotion.** A build writes into a fresh ``dist/candidates/.building-*`` folder, checks every member
of each archive against the committed bytes, writes ``manifest.json`` (commit, version, archive names, sizes, SHA-256,
member counts, ZIP settings, toolchain) and only then renames that folder to ``dist/candidates/<tag>-<commit[:12]>``.
A folder rename is atomic, so a candidate folder is always complete; an interrupted build leaves only a
``.building-*`` folder, which is never a candidate (an ordinary failure removes its own). Every publishing rename is
one that refuses an existing destination in the same system call (:func:`rename_no_replace`): a plain POSIX rename
would silently replace an *empty* folder that appeared after the existence check. ``promote`` checks a
candidate's manifest against its archives and renames the whole folder to ``dist/AudiobookTool-<tag>/``: one atomic
rename publishes both archives or neither, and the published pair is exactly the bytes that were qualified, never a
rebuild. Nothing in ``dist/`` is ever overwritten or deleted: an existing candidate, release folder or same-version
archive refuses the step and is left as it was. Historical archives at the root of ``dist/`` are never touched.

This module must never be imported by the launcher or any tool — it is a build-time developer utility only and
depends on nothing inside the app (the engine registry aside, standard library only).
"""

from __future__ import annotations

import argparse
import ast
import ctypes
import errno
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import tempfile
import tomllib
import unicodedata
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

# release.py lives at <repo>/scripts/shared/release.py
_THIS = Path(__file__).resolve()
SHARED_DIR = _THIS.parent
SCRIPTS_DIR = SHARED_DIR.parent             # <repo>/scripts
REPO_ROOT = SCRIPTS_DIR.parent
DIST_DIR = REPO_ROOT / "dist"

# The checkout's own version, used only as the default of ``release_tag``; a build names its archives after the
# committed ``version.py`` of the commit it packages.
sys.path.insert(0, str(SHARED_DIR))
from version import VERSION  # noqa: E402

# v0.8.2 Phase 5A: the engine registry (standard library only) names every engine environment folder and every engine's
# own dependency project, so neither list is kept here as a copy.
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(1, str(SCRIPTS_DIR))
from tts.engines import registry as _engines  # noqa: E402

# v0.8.1: one shared source again, so the ordinary build makes both archives.
RELEASE_OS_NAMES = ("Windows", "MacOS")

# Per OS: the launcher that belongs at the archive root.
ENTRY_FILES = {
    "Windows": "Setup_and_Run-audiobook-creation-tool.bat",
    "MacOS": "Setup_and_Run-audiobook-creation-tool.command",
}

# Root files shipped in both archives, in the order they are written, each the committed blob byte for byte.
# ``config.toml`` is never generated or edited; ``LICENSE`` is the complete GNU GPL v3 text (the project inherits
# GPL-3.0 from epub2tts-edge, and a distributed copy carries the licence itself); ``pyproject.toml`` and ``uv.lock``
# (v0.8.2 Phase 4) are the base environment's project and lock, without which a copy cannot build its environment.
ROOT_FILES = ("README.md", "config.toml", "LICENSE", "pyproject.toml", "uv.lock")
# v0.8.2 Phase 5A (transitional rule 8): each engine that installs into its own ``.venv-engines/<engine>`` through uv
# ships its project and lock with the ``scripts/`` tree; a commit without any of them is refused.
ENGINE_PROJECT_FILES = tuple(f"{project}/{name}" for project in _engines.TABLES.engine_projects.values()
                             for name in ("pyproject.toml", "uv.lock"))

# CLOSED ALLOWLIST: never walk files/ or the reference directory. v0.8.0 (owner decision 2026-11-13): each cloned
# engine's own six recordings, by exact name, in its own folder.
REFERENCE_ASSETS = (
    "files/Cloned-Voice-Uploads/Chatterbox/Chatterbox - Female 1.wav",
    "files/Cloned-Voice-Uploads/Chatterbox/Chatterbox - Female 2.wav",
    "files/Cloned-Voice-Uploads/Chatterbox/Chatterbox - Male 1.wav",
    "files/Cloned-Voice-Uploads/Chatterbox/Chatterbox - Male 2.wav",
    "files/Cloned-Voice-Uploads/Chatterbox/Chatterbox - Male 3.wav",
    "files/Cloned-Voice-Uploads/Chatterbox/Chatterbox - Male 4.wav",
    "files/Cloned-Voice-Uploads/OmniVoice/OmniVoice - Female 1.wav",
    "files/Cloned-Voice-Uploads/OmniVoice/OmniVoice - Female 2.wav",
    "files/Cloned-Voice-Uploads/OmniVoice/OmniVoice - Male 1.wav",
    "files/Cloned-Voice-Uploads/OmniVoice/OmniVoice - Male 2.wav",
    "files/Cloned-Voice-Uploads/OmniVoice/OmniVoice - Male 3.wav",
    "files/Cloned-Voice-Uploads/OmniVoice/OmniVoice - Male 4.wav",
    "files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Female 1.wav",
    "files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Female 2.wav",
    "files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Male 1.wav",
    "files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Male 2.wav",
    "files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Male 3.wav",
    "files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Male 4.wav",
)

# The only tree walked, and the only one Git is asked about besides the named files.
PACKAGED_TREE = "scripts"
VERSION_FILE = "scripts/shared/version.py"
# The committed attributes whose checkout form the packager reproduces (see the module docstring).
ATTRIBUTES_FILE = ".gitattributes"
CRLF_SUFFIXES = (".bat", ".cmd")
CRLF_ATTRIBUTE_LINES = ("*.bat text eol=crlf", "*.cmd text eol=crlf")

# What must never be committed under ``scripts/`` for a release: a committed one stops the build. Every Python
# environment lives at the repository root -- the app's ``.venv``, the engines' ``.venv-engines``, the earlier versions'
# ``.venv-qwen3``/``.venv-omnivoice`` (all from the engine registry) and the bootstrap's set-aside ``.venv.*`` -- so none
# is reached by the walk in the first place; they are named here so that a copy force-committed under ``scripts/`` can
# never package a multi-gigabyte environment by accident.
EXCLUDED_DIR_NAMES = {*_engines.TABLES.environment_folders, "__pycache__", ".pytest_cache"}
EXCLUDED_DIR_PREFIXES = (".venv.", ".venv-")
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".pyd", ".exe", ".dll", ".so", ".dylib",
                     ".zip", ".whl", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar"}
EXCLUDED_FILE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
# Tracked developer entry points under scripts/ that the application never imports or runs (v0.6.7, audit
# ACT67-AUD-012): this packager (needs Git) and the voice-sample evaluation helper (needs files/dev-tools). Named
# exactly, so nothing else can be dropped by accident; each is repo-relative POSIX.
DEVELOPER_ONLY_SCRIPTS = frozenset({
    "scripts/shared/release.py",
    "scripts/tts/generate_voice_samples.py",
})

# Git tree modes: a regular file and an executable one are packaged; a link (120000) or a submodule (160000) is not.
MODE_FILE = "100644"
MODE_EXECUTABLE = "100755"
#: Every member's timestamp. A fixed value, not the commit's date, so the same packaged content always gives the same
#: bytes (a documentation-only commit changes nothing in an archive). 1980-02-01, not the ZIP epoch itself, so no
#: extractor's time-zone handling can push it before 1980.
ZIP_DATE_TIME = (1980, 2, 1, 0, 0, 0)
COMPRESS_LEVEL = 9
ZIP_UNIX = 3
#: The manifest written into every candidate folder (and kept, unchanged, by promotion).
MANIFEST_NAME = "manifest.json"
MANIFEST_SCHEMA = 1
CANDIDATES_DIRNAME = "candidates"
BUILDING_PREFIX = ".building-"
#: ``renamex_np`` flag (macOS ``<sys/stdio.h>``): fail with EEXIST when the destination exists in any form.
_RENAME_EXCL = 0x00000004
_WINDOWS_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)),
                     *(f"LPT{i}" for i in range(1, 10))}
_SHA1 = re.compile(r"[0-9a-f]{40}")


class ReleaseError(RuntimeError):
    """The commit cannot be packaged, or a candidate cannot be promoted, as it stands."""


@dataclass(frozen=True)
class Member:
    name: str  # archive member name (repo-relative POSIX)
    mode: int  # Unix permission bits stored for it
    data: bytes  # exactly what the archive holds


def release_tag(version: str = VERSION) -> str:
    """The tag (and archive-name) form of *version*: ``v`` + the version, with SemVer build metadata joined by ``-``
    instead of ``+`` (``0.8.0+macos.1`` -> ``v0.8.0-macos.1``). GitHub rewrites ``+`` in asset names, which would make
    the published name differ from the audited one."""
    return "v" + version.replace("+", "-")


def archive_name(os_name: str, version: str = VERSION) -> str:
    return f"AudiobookTool-{os_name}-{release_tag(version)}.zip"


def candidate_dir_name(version: str, commit: str) -> str:
    return f"{release_tag(version)}-{commit[:12]}"


def release_dir_name(version: str) -> str:
    return f"AudiobookTool-{release_tag(version)}"


# --------------------------------------------------------------------------------------------------------------------
#  Git: one resolved commit, its tree and its blobs
# --------------------------------------------------------------------------------------------------------------------
def _git(repo_root: Path, *args: str, stdin: bytes | None = None) -> bytes:
    """Run git in *repo_root* (pathspecs literal) and return its stdout bytes; raise ReleaseError."""
    try:
        result = subprocess.run(["git", "-C", str(repo_root), "--literal-pathspecs", *args],
                                input=stdin, capture_output=True)
    except OSError as exc:  # git not installed
        raise ReleaseError(f"git is required to package a release: {exc}") from exc
    if result.returncode != 0:
        raise ReleaseError(f"git {' '.join(args)} failed in {repo_root}: "
                           f"{result.stderr.decode('utf-8', 'replace').strip()}")
    return result.stdout


def resolve_commit(repo_root: Path) -> str:
    """HEAD as one full commit id; every later read uses this id, never ``HEAD`` again."""
    if not (Path(repo_root) / ".git").exists():
        raise ReleaseError(f"{repo_root} is not a git checkout; only a commit can be packaged.")
    commit = _git(repo_root, "rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
    if not _SHA1.fullmatch(commit):
        raise ReleaseError(f"HEAD did not resolve to a commit id ({commit!r})")
    return commit


def _tree_entries(repo_root: Path, commit: str, paths) -> list[tuple[str, str, str, str]]:
    """``(mode, type, object, path)`` for every entry at or under *paths* in *commit*, in Git's path order."""
    raw = _git(repo_root, "ls-tree", "-r", "-z", "--full-tree", commit, "--", *paths)
    entries = []
    for record in raw.split(b"\0"):
        if not record:
            continue
        meta, _, path = record.partition(b"\t")
        mode, kind, oid = meta.decode("ascii").split(" ")
        try:
            name = path.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ReleaseError(f"a committed path is not valid UTF-8: {path!r}") from exc
        entries.append((mode, kind, oid, name))
    return entries


def _read_blobs(repo_root: Path, oids) -> dict[str, bytes]:
    """The bytes of each blob, read in one ``git cat-file --batch``."""
    wanted = list(dict.fromkeys(oids))
    if not wanted:
        return {}
    out = _git(repo_root, "cat-file", "--batch", stdin=("\n".join(wanted) + "\n").encode("ascii"))
    blobs: dict[str, bytes] = {}
    pos = 0
    for oid in wanted:
        end = out.index(b"\n", pos)
        header = out[pos:end].decode("ascii").split(" ")
        if len(header) != 3 or header[0] != oid or header[1] != "blob":
            raise ReleaseError(f"git could not read blob {oid}: {' '.join(header)}")
        size = int(header[2])
        blobs[oid] = out[end + 1:end + 1 + size]
        pos = end + 1 + size + 1
    return blobs


def uncommitted_changes(repo_root: Path) -> list[str]:
    """Packaged paths whose working tree or index differs from HEAD (untracked files are never packaged)."""
    scope = [PACKAGED_TREE, ATTRIBUTES_FILE, *ROOT_FILES, *ENTRY_FILES.values(), *REFERENCE_ASSETS]
    status = _git(repo_root, "status", "--porcelain=v1", "-z", "--untracked-files=no", "--", *scope)
    return [entry[3:].decode("utf-8", "replace") for entry in status.split(b"\0") if len(entry) > 3]


def untracked_under_scripts(repo_root: Path) -> list[str]:
    status = _git(repo_root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", PACKAGED_TREE)
    return [entry[3:].decode("utf-8", "replace") for entry in status.split(b"\0") if entry.startswith(b"?? ")]


# --------------------------------------------------------------------------------------------------------------------
#  What a commit packages
# --------------------------------------------------------------------------------------------------------------------
def _refuse_developer_mode(config_bytes: bytes, where: str) -> None:
    """An archive ships ``[development] developer_mode = false`` exactly (v0.7.0 P03D).

    Developer mode exposes the maintainer's transcript tools, so a developer's local ``true`` -- or a file that no
    longer states the value at all -- must never reach a user. Checked on the committed file before anything is written
    and again on the finished archive's own member.
    """
    try:
        data = tomllib.loads(config_bytes.decode("utf-8"))
    except (UnicodeDecodeError, tomllib.TOMLDecodeError) as exc:
        raise ReleaseError(f"{where}: config.toml cannot be read as TOML ({exc})") from exc
    section = data.get("development")
    value = section.get("developer_mode") if isinstance(section, dict) else None
    if value is not False:
        raise ReleaseError(f"{where}: config.toml must say developer_mode = false under [development] "
                           f"(found {value!r}); a release never ships developer mode")


def committed_version(source: bytes) -> str:
    """``VERSION`` from the committed ``version.py``, read without running it."""
    try:
        tree = ast.parse(source.decode("utf-8"))
    except (UnicodeDecodeError, SyntaxError) as exc:
        raise ReleaseError(f"{VERSION_FILE} cannot be read ({exc})") from exc
    for node in tree.body:
        if isinstance(node, ast.Assign) and [getattr(t, "id", None) for t in node.targets] == ["VERSION"] \
                and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            version = node.value.value
            if re.fullmatch(r"\d+\.\d+\.\d+(\+[0-9A-Za-z.-]+)?", version):
                return version
            raise ReleaseError(f"{VERSION_FILE} holds an unusable version {version!r}")
    raise ReleaseError(f"{VERSION_FILE} does not assign VERSION a string")


def check_member_name(name: str) -> None:
    """Refuse a name that is not a plain relative path every supported extractor writes inside its folder."""
    if not name or name.startswith("/") or "\\" in name or ":" in name:
        raise ReleaseError(f"unsafe archive path {name!r}: it must be relative, with '/' and no drive or stream")
    if any(ord(c) < 32 or ord(c) == 127 for c in name):
        raise ReleaseError(f"unsafe archive path {name!r}: it contains a control character")
    for part in name.split("/"):
        if part in ("", ".", ".."):
            raise ReleaseError(f"unsafe archive path {name!r}: empty, '.' or '..' component")
        if part != part.rstrip(" .") or any(c in '<>"|?*' for c in part):
            raise ReleaseError(f"unsupported archive path {name!r}: Windows cannot create {part!r}")
        if part.split(".")[0].upper() in _WINDOWS_RESERVED:
            raise ReleaseError(f"unsupported archive path {name!r}: {part!r} is a reserved Windows name")


def _extraction_key(path: str) -> str:
    """*path* as a case-insensitive, Unicode-normalising file system (APFS, NTFS) compares it (NFC, case-folded)."""
    return unicodedata.normalize("NFC", path).casefold()


def _claim_extraction_path(name: str, files: dict, folders: dict) -> None:
    """Record *name* in *files* (key -> member) and its folders in *folders* (key -> spelling), or refuse it when,
    extracted on APFS or NTFS, it would be an earlier member's file, a file where an earlier member needs a folder (or
    the reverse), or a second spelling of an earlier member's folder (v0.8.2 Phase 7, planning review finding B)."""
    parts = name.split("/")
    for depth in range(1, len(parts)):
        folder = "/".join(parts[:depth])
        key = _extraction_key(folder)
        if key in files:
            raise ReleaseError(f"{files[key]} and {name} would collide once extracted: one is a file, the other "
                               "needs a folder of that name")
        spelled = folders.setdefault(key, folder)
        if spelled != folder:
            raise ReleaseError(f"{spelled}/ and {folder}/ would collide once extracted: one folder spelled two ways")
    key = _extraction_key(name)
    if key in files:
        raise ReleaseError(f"{name} and {files[key]} would be the same file once extracted")
    if key in folders:
        raise ReleaseError(f"{name} and {folders[key]}/ would collide once extracted: one is a file, the other needs "
                           "a folder of that name")
    files[key] = name


def _never_packaged(name: str) -> str:
    """Why a committed path under ``scripts/`` must not ship, or ``""``."""
    parts = name.split("/")
    if set(parts[:-1]) & EXCLUDED_DIR_NAMES or any(p.startswith(EXCLUDED_DIR_PREFIXES) for p in parts[:-1]):
        return "an environment or cache folder"
    lowered = parts[-1].lower()
    if any(lowered.endswith(suffix) for suffix in EXCLUDED_SUFFIXES):
        return "compiled code, a binary or an archive"
    if parts[-1] in EXCLUDED_FILE_NAMES:
        return "folder metadata"
    return ""


def checkout_bytes(name: str, data: bytes) -> bytes:
    """What a checkout writes for *name*: the blob itself, except a batch file's lone LFs become CRLF."""
    if name.lower().endswith(CRLF_SUFFIXES):
        return re.sub(rb"(?<!\r)\n", b"\r\n", data)
    return data


def _mode_of(entry_mode: str, name: str, launcher: bool) -> int:
    if entry_mode not in (MODE_FILE, MODE_EXECUTABLE):
        kind = "a symbolic link" if entry_mode == "120000" else "a submodule" if entry_mode == "160000" else entry_mode
        raise ReleaseError(f"{name} is {kind} in the commit; only regular files are packaged")
    return 0o755 if launcher or entry_mode == MODE_EXECUTABLE else 0o644


@dataclass(frozen=True)
class Selection:
    commit: str
    version: str
    members: dict  # os name -> list[Member], in archive order


def select(repo_root: Path, commit: str, os_names=None) -> Selection:
    """Every member of each archive, read from *commit*, checked before anything is written."""
    os_names = list(os_names or RELEASE_OS_NAMES)
    named = [*ROOT_FILES, *(ENTRY_FILES[n] for n in os_names), *REFERENCE_ASSETS, VERSION_FILE, ATTRIBUTES_FILE]
    entries = _tree_entries(repo_root, commit, [*named, PACKAGED_TREE])
    by_name = {}
    for mode, kind, oid, name in entries:
        if kind != "blob":
            raise ReleaseError(f"{name} is {'a submodule' if kind == 'commit' else kind} in the commit; "
                               "only regular files are packaged")
        by_name[name] = (mode, oid)
    for name in named:
        if name not in by_name:
            raise ReleaseError(f"Required file missing from commit {commit[:12]}: {name}")
    scripts = [name for _, _, _, name in entries if name.startswith(PACKAGED_TREE + "/")
               and name not in DEVELOPER_ONLY_SCRIPTS]
    for name in scripts:
        why = _never_packaged(name)
        if why:
            raise ReleaseError(f"{name} is committed under scripts/ but is {why}, which a release never ships; "
                               "remove it from the commit")
    for name in ENGINE_PROJECT_FILES:
        if name not in by_name:
            raise ReleaseError(f"Required engine project file missing from commit {commit[:12]}: {name}")

    blobs = _read_blobs(repo_root, [by_name[n][1] for n in [*named, *scripts]])
    attributes = blobs[by_name[ATTRIBUTES_FILE][1]].decode("utf-8", "replace").splitlines()
    for line in CRLF_ATTRIBUTE_LINES:
        if line not in (a.strip() for a in attributes):
            raise ReleaseError(f"the committed {ATTRIBUTES_FILE} no longer says {line!r}; the packager writes batch "
                               "files with CRLF as that rule's checkout does, so the two must change together")
    _refuse_developer_mode(blobs[by_name["config.toml"][1]], f"commit {commit[:12]}")
    version = committed_version(blobs[by_name[VERSION_FILE][1]])

    members: dict[str, list[Member]] = {}
    for os_name in os_names:
        launcher = ENTRY_FILES[os_name]
        order = [*ROOT_FILES, launcher, *REFERENCE_ASSETS, *scripts]
        chosen = []
        files: dict[str, str] = {}
        folders: dict[str, str] = {}
        for name in order:
            check_member_name(name)
            _claim_extraction_path(name, files, folders)
            mode, oid = by_name[name]
            chosen.append(Member(name, _mode_of(mode, name, name == launcher), checkout_bytes(name, blobs[oid])))
        members[os_name] = chosen
    return Selection(commit, version, members)


# --------------------------------------------------------------------------------------------------------------------
#  Writing and checking one archive
# --------------------------------------------------------------------------------------------------------------------
def _zip_info(member: Member) -> zipfile.ZipInfo:
    info = zipfile.ZipInfo(member.name, date_time=ZIP_DATE_TIME)
    info.create_system = ZIP_UNIX  # the mode bits below are Unix ones, wherever the archive is built
    info.external_attr = (0o100000 | member.mode) << 16  # regular file + permissions
    info.compress_type = zipfile.ZIP_DEFLATED
    return info


def write_archive(zip_path: Path, members: list[Member]) -> None:
    """Write *members* to the fresh path *zip_path*, deterministically ("x": an existing file is never overwritten)."""
    with zipfile.ZipFile(zip_path, "x", zipfile.ZIP_DEFLATED, compresslevel=COMPRESS_LEVEL) as zf:
        for member in members:
            zf.writestr(_zip_info(member), member.data, compress_type=zipfile.ZIP_DEFLATED,
                        compresslevel=COMPRESS_LEVEL)


def validate_archive(zip_path: Path, members: list[Member], launcher: str) -> None:
    """Re-read the finished archive: every member once, in order, with its mode and timestamp, equal to the commit."""
    try:
        with zipfile.ZipFile(zip_path) as zf:
            infos = zf.infolist()
            if [i.filename for i in infos] != [m.name for m in members]:
                raise ReleaseError(f"{zip_path.name}: the member list does not match the commit")
            bad = zf.testzip()
            if bad is not None:
                raise ReleaseError(f"{zip_path.name}: member {bad} fails its CRC check")
            for info, member in zip(infos, members):
                if info.file_size != len(member.data) or info.CRC != zlib.crc32(member.data) \
                        or zf.read(info) != member.data:
                    raise ReleaseError(f"{zip_path.name}: member {member.name} differs from the commit")
                if info.date_time != ZIP_DATE_TIME or info.create_system != ZIP_UNIX \
                        or info.external_attr >> 16 != 0o100000 | member.mode or info.is_dir():
                    raise ReleaseError(f"{zip_path.name}: member {member.name} has unexpected metadata")
            if zf.getinfo(launcher).external_attr >> 16 != 0o100755:
                raise ReleaseError(f"{zip_path.name}: the launcher lost its executable mode")
            _refuse_developer_mode(zf.read("config.toml"), zip_path.name)
    except zipfile.BadZipFile as exc:
        raise ReleaseError(f"{zip_path.name} is not a readable zip: {exc}") from exc


def build_archives(repo_root: Path, commit: str, out_dir: Path, os_names=None,
                   selection: Selection | None = None) -> dict:
    """Write and check one archive per OS from *commit* into the existing folder *out_dir*; return their facts."""
    selection = selection or select(repo_root, commit, os_names)
    facts = {"commit": commit, "version": selection.version, "archives": []}
    for os_name, members in selection.members.items():
        path = Path(out_dir) / archive_name(os_name, selection.version)
        write_archive(path, members)
        validate_archive(path, members, ENTRY_FILES[os_name])
        data = path.read_bytes()
        facts["archives"].append({"platform": os_name, "name": path.name, "size": len(data),
                                  "sha256": hashlib.sha256(data).hexdigest(), "members": len(members)})
    return facts


def toolchain() -> dict:
    git = subprocess.run(["git", "--version"], capture_output=True, text=True).stdout.strip()
    return {"python": platform.python_version(), "zlib": zlib.ZLIB_RUNTIME_VERSION, "git": git,
            "platform": sys.platform, "machine": platform.machine()}


def manifest_bytes(facts: dict, tree: str) -> bytes:
    manifest = {
        "schema": MANIFEST_SCHEMA, "product": "Audiobook Creation Tool", "version": facts["version"],
        "tag": release_tag(facts["version"]), "commit": facts["commit"], "tree": tree,
        "archives": facts["archives"],
        "zip": {"date_time": list(ZIP_DATE_TIME), "compression": "deflate", "level": COMPRESS_LEVEL,
                "create_system": "unix", "modes": {"launcher_or_executable": "0755", "other": "0644"}},
        "toolchain": toolchain(),
    }
    return (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("utf-8")


# --------------------------------------------------------------------------------------------------------------------
#  Candidates and promotion
# --------------------------------------------------------------------------------------------------------------------
def rename_no_replace(src: Path, dst: Path) -> None:
    """Rename *src* to *dst* in one atomic step that never replaces anything already at *dst*; raise OSError.

    A plain POSIX ``rename`` of a folder replaces an EMPTY destination folder, so checking first leaves a window
    (v0.8.2 Phase 7, planning review finding A, confirmed on macOS). Windows' rename (``MoveFileExW`` without
    ``MOVEFILE_REPLACE_EXISTING``) refuses every existing destination; on macOS ``renamex_np`` with ``RENAME_EXCL``
    does the same in the kernel (APFS and HFS+; a volume without it refuses the step). No other platform is
    supported, so none is trusted: the step is refused there rather than risking a replacement."""
    if sys.platform == "win32":
        os.rename(src, dst)
        return
    if sys.platform == "darwin":
        renamex_np = ctypes.CDLL(None, use_errno=True).renamex_np
        renamex_np.argtypes = (ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint)
        renamex_np.restype = ctypes.c_int
        if renamex_np(os.fsencode(src), os.fsencode(dst), _RENAME_EXCL) != 0:
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code), os.fspath(src), None, os.fspath(dst))
        return
    raise OSError(errno.ENOTSUP, f"no rename that refuses an existing destination is known on {sys.platform}; "
                  "build and promote on Windows or macOS", os.fspath(src))


def build_candidate(repo_root: Path = None, dist_dir: Path = None, os_names=None) -> Path:
    """Package HEAD into a complete candidate folder under ``<dist>/candidates/`` and return it.

    Refuses a dirty packaged scope and an existing candidate of the same commit. Everything is written inside a fresh
    ``.building-*`` folder, which becomes the candidate in one rename once both archives and the manifest are written
    and checked; an ordinary failure removes it, an interrupted run leaves it (never a candidate)."""
    repo_root = Path(repo_root or REPO_ROOT)
    dist_dir = Path(dist_dir or DIST_DIR)
    os_names = tuple(os_names or RELEASE_OS_NAMES)
    commit = resolve_commit(repo_root)
    dirty = uncommitted_changes(repo_root)
    if dirty:
        raise ReleaseError("these packaged paths have uncommitted changes; commit or discard them first, so the "
                           "candidate is a commit: " + ", ".join(dirty))
    selection = select(repo_root, commit, os_names)  # every check on the commit, before anything is written
    version = selection.version
    candidates = dist_dir / CANDIDATES_DIRNAME
    final = candidates / candidate_dir_name(version, commit)
    if os.path.lexists(final):
        raise ReleaseError(f"a candidate of this commit already exists: {final}. Candidates are never replaced; "
                           "build into another dist folder (--dist) or move it aside by hand.")
    candidates.mkdir(parents=True, exist_ok=True)
    building = Path(tempfile.mkdtemp(prefix=BUILDING_PREFIX, dir=candidates))
    created: list[Path] = []
    try:
        names = [building / archive_name(n, version) for n in os_names]
        created += names
        facts = build_archives(repo_root, commit, building, os_names, selection)
        tree = _git(repo_root, "rev-parse", f"{commit}^{{tree}}").decode("ascii").strip()
        manifest = building / MANIFEST_NAME
        created.append(manifest)
        with open(manifest, "xb") as fh:
            fh.write(manifest_bytes(facts, tree))
        try:
            rename_no_replace(building, final)
        except OSError as exc:
            raise ReleaseError(f"{final.name} could not be published without replacing anything; whatever is there "
                               f"was left untouched and no candidate was made ({exc})") from exc
    except BaseException:
        # Only this run's own files and folder; anything else found there is left for a person to look at.
        try:
            for path in created:
                if path.parent == building:
                    path.unlink(missing_ok=True)
            building.rmdir()
        except OSError as exc:
            print(f"  note: could not remove the unfinished build folder {building}: {exc}")
        raise
    return final


def read_manifest(folder: Path) -> dict:
    try:
        manifest = json.loads((folder / MANIFEST_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReleaseError(f"{folder.name} has no readable {MANIFEST_NAME}: {exc}") from exc
    if not isinstance(manifest, dict) or manifest.get("schema") != MANIFEST_SCHEMA:
        raise ReleaseError(f"{folder.name}: {MANIFEST_NAME} is not a schema-{MANIFEST_SCHEMA} manifest")
    return manifest


def verify_pair(folder: Path, expect_commit: str | None = None) -> dict:
    """The folder is exactly one complete pair: its manifest, and archives that are the manifest's bytes."""
    manifest = read_manifest(folder)
    version, commit = manifest.get("version"), manifest.get("commit")
    if not isinstance(version, str) or not isinstance(commit, str) or not _SHA1.fullmatch(commit):
        raise ReleaseError(f"{folder.name}: the manifest names no usable version and commit")
    if manifest.get("tag") != release_tag(version):
        raise ReleaseError(f"{folder.name}: the manifest's tag does not match its version")
    if expect_commit is not None and commit != expect_commit:
        raise ReleaseError(f"{folder.name} was built from {commit}, not the expected {expect_commit}")
    archives = manifest.get("archives")
    if not isinstance(archives, list) or sorted(a.get("platform") for a in archives) != sorted(RELEASE_OS_NAMES):
        raise ReleaseError(f"{folder.name}: the manifest does not describe exactly the {RELEASE_OS_NAMES} pair")
    expected = {MANIFEST_NAME, *(archive_name(a["platform"], version) for a in archives)}
    present = set(os.listdir(folder))
    if present != expected:
        raise ReleaseError(f"{folder.name} holds {sorted(present - expected) or 'no'} unexpected and "
                           f"{sorted(expected - present) or 'no'} missing entries")
    for archive in archives:
        path = folder / archive_name(archive["platform"], version)
        if archive.get("name") != path.name or path.is_symlink() or not path.is_file():
            raise ReleaseError(f"{folder.name}: {path.name} is not the manifest's regular file")
        data = path.read_bytes()
        if len(data) != archive.get("size") or hashlib.sha256(data).hexdigest() != archive.get("sha256"):
            raise ReleaseError(f"{folder.name}: {path.name} is not the archive its manifest records")
    return manifest


def promote(candidate: Path, dist_dir: Path = None, expect_commit: str | None = None) -> Path:
    """Publish one verified candidate pair as ``<dist>/AudiobookTool-<tag>/`` in one atomic rename; return it."""
    dist_dir = Path(dist_dir or DIST_DIR)
    candidate = Path(candidate)
    candidates = dist_dir / CANDIDATES_DIRNAME
    if candidate.parent.resolve() != candidates.resolve() or candidate.name.startswith(".") \
            or candidate.is_symlink() or not candidate.is_dir():
        raise ReleaseError(f"{candidate} is not a candidate folder in {candidates}")
    manifest = verify_pair(candidate, expect_commit)
    version, commit = manifest["version"], manifest["commit"]
    if candidate.name != candidate_dir_name(version, commit):
        raise ReleaseError(f"{candidate.name} is not named after its manifest ({candidate_dir_name(version, commit)})")
    destination = dist_dir / release_dir_name(version)
    occupied = [p for p in (destination, *(dist_dir / archive_name(n, version) for n in RELEASE_OS_NAMES))
                if os.path.lexists(p)]
    if occupied:
        raise ReleaseError(f"{', '.join(p.name for p in occupied)} already exist(s) in {dist_dir}. A published or "
                           "existing same-version artifact is never replaced; nothing was moved.")
    try:
        rename_no_replace(candidate, destination)
    except OSError as exc:
        raise ReleaseError(f"could not promote {candidate.name} to {destination.name} without replacing anything "
                           f"({exc}); the candidate is unchanged") from exc
    try:
        verify_pair(destination, commit)
    except ReleaseError as exc:  # something slipped in between the check and the rename: reported, never deleted
        raise ReleaseError(f"{destination.name} was published but no longer checks out ({exc}); nothing was "
                           "deleted, inspect it by hand") from exc
    return destination


# --------------------------------------------------------------------------------------------------------------------
#  Command line
# --------------------------------------------------------------------------------------------------------------------
def _print_checklist(version: str) -> None:
    print()
    print("=" * 64)
    print(f"  Release checklist  (Audiobook Creation Tool v{version})")
    print("=" * 64)
    steps = [
        "Required automated gates PASS on this commit; manual deferrals recorded (see Handoff).",
        f"Changelog.md records v{version} publication/rebuild state truthfully.",
        "Qualify THIS candidate pair (its manifest names the commit and both SHA-256s).",
        "Promote exactly that candidate: release.py promote <candidate folder> --commit <sha>.",
        "STOP for maintainer integration/release/publication authorization.",
        "Only after publication: date the release notes and update download links.",
    ]
    for i, step in enumerate(steps, 1):
        print(f"  {i}. {step}")
    print("=" * 64)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="release.py", description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command")
    build = sub.add_parser("build", help="package HEAD into a candidate pair (the default)")
    build.add_argument("--dist", type=Path, default=None, help="the dist folder (default: <repo>/dist)")
    prom = sub.add_parser("promote", help="publish one qualified candidate pair")
    prom.add_argument("candidate", type=Path)
    prom.add_argument("--dist", type=Path, default=None)
    prom.add_argument("--commit", default=None, help="refuse unless the candidate was built from this commit")
    args = parser.parse_args(argv)
    try:
        if args.command == "promote":
            published = promote(args.candidate, args.dist, args.commit)
            manifest = read_manifest(published)
            print(f"Promoted {args.candidate.name} -> {published}")
            for archive in manifest["archives"]:
                print(f"  {archive['name']}  {archive['size']} bytes  sha256 {archive['sha256']}")
            return 0
        dist = args.dist if args.command == "build" else None
        print(f"Packaging Audiobook Creation Tool from {REPO_ROOT}")
        folder = build_candidate(REPO_ROOT, dist)
    except ReleaseError as exc:
        print(f"Refusing: {exc}")
        return 1
    manifest = read_manifest(folder)
    print(f"Candidate: {folder}")
    print(f"  commit {manifest['commit']}  version {manifest['version']}")
    for archive in manifest["archives"]:
        print(f"  [{archive['platform']}] {archive['name']}  {archive['members']} members, {archive['size']} bytes, "
              f"sha256 {archive['sha256']}")
    for rel in untracked_under_scripts(REPO_ROOT):
        print(f"      not packaged (untracked): {rel}")
    _print_checklist(manifest["version"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
