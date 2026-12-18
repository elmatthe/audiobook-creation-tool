"""Developer release-packaging helper — NOT part of the running application.

Run this by hand from a dev checkout (it needs Git; the application never does):

    python files/dev-tools/release.py build              # a candidate pair from HEAD, under files/releases/candidates/
    python files/dev-tools/release.py promote <folder>    # publish one qualified candidate pair, all or nothing

(v0.9.0 P04-E moved this tool from ``scripts/shared/release.py`` and its output from ``dist/`` to ``files/releases/``;
the historical archives already in ``dist/`` are never touched by it.)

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

(``vX.Y.Z`` is :func:`release_tag` of the **committed** ``src/act/core/version.py``: a version with build metadata,
``0.8.0+macos.1``, is named after its tag, ``v0.8.0-macos.1``, because GitHub rewrites ``+`` in release asset names.)
Both carry the same ``src/act/`` tree; they differ only in which double-click launcher sits at the archive root
(``.bat`` vs ``.command``).

**The closed allowlist (v0.9.0 P04-E).** ``README.md`` and ``LICENSE``; ``files/config/config.toml``; the base
environment's project and lock (``env/pyproject.toml``, ``env/uv.lock``) and each engine's (``env/projects/<engine>/``);
the platform's launcher; and the ``src/act/`` tree, which holds the application, its workers, its stage-0 files, its
data and the six OmniVoice clone references (``src/act/resources/voices/omnivoice/``; until P04-C they were a separate
named list under ``files/Cloned-Voice-Uploads/``). Nothing else of ``files/`` or ``env/`` ships, and no test, developer
tool, environment, cache, scratch folder, setting or owner file.

**Deterministic archives.** Members are written in a fixed order (the root files as named, the configuration, the
projects, the launcher, then ``src/act/`` in Git's own path order), every member with the same timestamp
(:data:`ZIP_DATE_TIME`), Unix as the originating system and an explicit mode (``0755`` for the launchers and for a
file Git records as executable, ``0644`` otherwise), DEFLATE at level :data:`COMPRESS_LEVEL`, UTF-8 names, no
directory entries, no extra fields and no comment. The same commit built again with the same Python and zlib gives
byte-identical archives; other zlib versions may compress differently (the names, order, sizes, CRCs and contents
stay the same), and the manifest records the toolchain.

**Packaging by explicit scope.** The named files are a closed list, and exactly one tree (``src/act/``) is walked --
in the commit, not on disk. Nothing is copied wholesale and then pruned, so a file this module does not name cannot
leak because somebody forgot an exclusion. Anything committed under ``src/act/`` that must never ship (an
environment, bytecode, a binary, a nested archive, folder metadata) **stops the build** rather than being dropped
silently, as does a link, a submodule, an unsafe member name, two members that would collide once extracted (the same
file, or a file where another needs a folder, or one folder spelled two ways, on a case-insensitive or
Unicode-normalising file system), or a missing required file or engine project. ``config.toml`` ships as committed,
whatever it says: the release check of ``[development] developer_mode`` went with that setting in v0.9.0 P01-C.

**Candidates and promotion.** A build writes into a fresh ``files/releases/candidates/.building-*`` folder, checks
every member of each archive against the committed bytes, writes ``manifest.json`` (commit, tree, version, archive
names, sizes, SHA-256, member counts, ZIP settings, toolchain) and only then renames that folder to
``files/releases/candidates/<tag>-<commit[:12]>``. A folder rename is atomic, so a candidate folder is always complete;
an interrupted build leaves only a ``.building-*`` folder, which is never a candidate (an ordinary failure removes its
own). Every publishing rename is one that refuses an existing destination in the same system call
(:func:`rename_no_replace`): a plain POSIX rename would silently replace an *empty* folder that appeared after the
existence check. ``promote`` checks a candidate's manifest against its archives and renames the whole folder to
``files/releases/AudiobookTool-<tag>/``: one atomic rename publishes both archives or neither, and the published pair
is exactly the bytes that were qualified, never a rebuild. Nothing in the releases folder is ever overwritten or
deleted: an existing candidate, release folder or same-version archive refuses the step and is left as it was.
Historical archives are never touched, but they still count (v0.9.0 P04-E3): promoting into a checkout's
``files/releases`` also refuses a version that checkout already published in its earlier releases folder ``dist/``
(the release folder or either loose archive), as the promotion did while it published there.

This module must never be imported by the launcher or any tool — it is a build-time developer utility only and
depends on nothing inside the app (the version, the environment paths and the engine registry aside, and -- only while a
commit's clone references are judged -- the application's own reference authority; standard library only otherwise).

**Clone references (v0.9.0 P04-E3).** A commit's ``clone_references.json`` is judged by the application's own rules
(:data:`REFERENCE_AUTHORITY`: every registered cloned voice exactly once, at its registry path, bound to the engine's
pinned recording and transcript), and each recording it binds must be committed with exactly that SHA-256. A list that
dropped, duplicated, swapped or re-bound an entry is refused before anything is written, as the application would refuse
it at run time. The packager runs those rules from its own checkout, so it refuses a commit whose copies of them differ.

**Inside routine verification (v0.9.0 P04-E3).** The gate classifies this tool ``release-build``, refused in routine
processes (``verification.json`` ``entrypoints``). Run as a program it refuses itself first (exit 2; ``--help`` stays
usable), and imported, its build and promotion refuse any destination outside the routine session's own disposable
roots, the real ``files/releases`` above all (``tests/support/routine_context.py``).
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
import unicodedata
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import Path

# release.py lives at <repo>/files/dev-tools/release.py (v0.9.0 P04-E; scripts/shared/release.py before)
_THIS = Path(__file__).resolve()
DEV_TOOLS_DIR = _THIS.parent                 # <repo>/files/dev-tools
REPO_ROOT = DEV_TOOLS_DIR.parent.parent
#: Where candidates and published pairs are written (ignored by Git). ``dist/`` until v0.9.0 P04-E; the archives an
#: earlier version left there stay where they are.
DIST_DIR = REPO_ROOT / "files" / "releases"
#: The releases folder before v0.9.0 P04-E, beside ``files/`` in the same checkout: read (a promotion never publishes a
#: version already published there), never written (:func:`historical_release_roots`).
HISTORICAL_DIST_NAME = "dist"

SOURCE_ROOT = REPO_ROOT / "src"
if str(SOURCE_ROOT) not in sys.path:
    sys.path.insert(0, str(SOURCE_ROOT))

from act.core.version import VERSION  # noqa: E402
from act.runtime.env import env_paths  # noqa: E402
from act.runtime import engines as _engines  # noqa: E402

# v0.8.1: one shared source again, so the ordinary build makes both archives.
RELEASE_OS_NAMES = ("Windows", "MacOS")

# Per OS: the launcher that belongs at the archive root.
ENTRY_FILES = {
    "Windows": "Setup_and_Run-audiobook-creation-tool.bat",
    "MacOS": "Setup_and_Run-audiobook-creation-tool.command",
}

# Root files shipped in both archives, in the order they are written, each the committed blob byte for byte.
# ``LICENSE`` is the complete GNU GPL v3 text (the project inherits GPL-3.0 from epub2tts-edge, and a distributed copy
# carries the licence itself).
ROOT_FILES = ("README.md", "LICENSE")
# The shipped defaults, at the path the application reads (``act.core.config.CONFIG_RELATIVE``; the root until v0.9.0
# P04-E). Never generated or edited: the committed blob, whatever it says.
CONFIG_FILE = "files/config/config.toml"
# The dependency projects, by exact name (``env/`` is never walked; v0.9.0 P03-A): the base environment's project and
# lock, and (v0.8.2 Phase 5A, transitional rule 8) those of each engine that installs into its own
# ``env/.venv-engines/<engine>``. Without them a copy cannot build its environments, so a commit missing any is refused.
BASE_PROJECT_FILES = env_paths.BASE_PROJECT_FILES
ENGINE_PROJECT_FILES = tuple(name for project in _engines.TABLES.engine_projects.values()
                             for name in env_paths.project_files_relative(project))
PROJECT_FILES = (*BASE_PROJECT_FILES, *ENGINE_PROJECT_FILES)

# CLOSED ALLOWLIST: files/ is never walked. Since v0.9.0 P04-C the six OmniVoice clone references live in
# src/act/resources/voices/omnivoice/ and ship with the tree below, so the separate list of recordings (six named WAVs
# under files/Cloned-Voice-Uploads/ until then) is gone. What it guaranteed stays: the application's own committed list
# of its clone references names each recording and its SHA-256, and a commit missing one, or holding other bytes under
# its name, is refused; since P04-E3 the list itself is judged by the application's rules (see :func:`approved_references`).
CLONE_REFERENCE_LIST = "src/act/features/tts/engines/clone_references.json"
#: The folder each entry's ``file`` is relative to (``act.features.tts.voices.REFERENCE_DIRECTORY``).
CLONE_REFERENCE_ROOT = "src/act/resources/voices"
#: v0.9.0 P04-E3: the application's own authority over that list, judged by the code the application runs -- the voice
#: registry (which voices are cloned, from which recording, at which path), the list's rules (exactly one entry per
#: registered clone, the whole list or none) and the OmniVoice engine's pins (each voice's own recording and transcript
#: SHA-256). The packager imports them from its own checkout and refuses a commit whose copies of these files differ, so
#: the rules that judge a commit's list are always that commit's own, and no historical code is ever run.
REFERENCE_AUTHORITY = (
    "src/act/features/tts/voices.py",
    "src/act/features/tts/engines/clone_references.py",
    "src/act/features/tts/engines/omnivoice/runtime.py",
)

# The only tree walked, and the only one Git is asked about besides the named files.
PACKAGED_TREE = "src/act"
# Required inside it: the version the archives are named after, and the GUI entry ``config.toml`` names.
VERSION_FILE = "src/act/core/version.py"
APP_ENTRY = "src/act/__main__.py"
# The committed attributes whose checkout form the packager reproduces (see the module docstring).
ATTRIBUTES_FILE = ".gitattributes"
CRLF_SUFFIXES = (".bat", ".cmd")
CRLF_ATTRIBUTE_LINES = ("*.bat text eol=crlf", "*.cmd text eol=crlf")

# What must never be committed under ``src/act/`` for a release: a committed one stops the build. Every Python
# environment lives outside ``src/act/`` -- the app's ``env/.venv`` and the engines' ``env/.venv-engines`` (v0.9.0
# P03-C; at the repository root before), any earlier version's ``.venv-*`` (by the prefix rule below) and the
# bootstrap's set-aside ``.venv.*`` -- so none is reached by the walk in the first place (``env/`` is never walked: only
# its six named project files are packaged); they are named here so that a copy force-committed under ``src/act/`` can
# never package a multi-gigabyte environment by accident.
EXCLUDED_DIR_NAMES = {*_engines.TABLES.environment_folders, "__pycache__", ".pytest_cache"}
EXCLUDED_DIR_PREFIXES = (".venv.", ".venv-")
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".pyd", ".exe", ".dll", ".so", ".dylib",
                     ".zip", ".whl", ".tar", ".gz", ".tgz", ".bz2", ".xz", ".7z", ".rar"}
EXCLUDED_FILE_NAMES = {".DS_Store", "Thumbs.db", "desktop.ini"}
# The tracked developer entry points the application never imports or runs (v0.6.7, audit ACT67-AUD-012): this
# packager (needs Git) and the voice-sample evaluation helper. Until v0.9.0 P04-E they sat inside the packaged tree
# (scripts/) and were left behind by name; since then they live in files/dev-tools/, which is never walked, so nothing
# is dropped from the walk at all. Named for the checks that prove they never ship; each is repo-relative POSIX.
DEVELOPER_TOOLS = frozenset({
    "files/dev-tools/release.py",
    "files/dev-tools/generate_voice_samples.py",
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


# --------------------------------------------------------------------------------------------------------------------
#  Routine verification (v0.9.0 P04-E3)
# --------------------------------------------------------------------------------------------------------------------
#: How the gate's entrypoint table (``verification.json`` ``entrypoints``) names this tool, and the effect it classifies.
ROUTINE_ENTRY = "files/dev-tools/release.py"
ROUTINE_EFFECT = "release-build"
_ROUTINE_CONTEXT = DEV_TOOLS_DIR.parent.parent / "tests" / "support" / "routine_context.py"


def _routine_context():
    """The routine guard's marker helper (tests/support/routine_context.py), loaded by path as the gate's other refusing roots
    load it (sharing their module name, so one process holds one copy); None in a copy of this tool with no tests beside it."""
    import importlib.util

    name = "act_gate_routine_context"
    if name in sys.modules:
        return sys.modules[name]
    if not _ROUTINE_CONTEXT.is_file():
        return None
    spec = importlib.util.spec_from_file_location(name, _ROUTINE_CONTEXT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _in_routine_marker() -> bool:
    return os.environ.get("ACT_VERIFY_CONTEXT") == "routine"


def _refuse_under_routine() -> None:
    """First thing as a program: inside routine verification this tool refuses (exit 2), whatever it was asked to do,
    before reading Git or writing anything; ``--help``/``-h`` alone or after a command stays usable (data only)."""
    context = _routine_context()
    if context is not None:
        context.refuse_under_routine(ROUTINE_ENTRY, ROUTINE_EFFECT, anywhere=frozenset({"--help", "-h"}))
    elif _in_routine_marker():
        sys.stderr.write(f"{ROUTINE_ENTRY}: refused ({ROUTINE_EFFECT}) inside routine verification (GATE.md)\n")
        raise SystemExit(2)


def _check_routine_destination(action: str, *paths) -> None:
    """Imported and called inside routine verification, a build or promotion may write only into the routine session's
    own disposable roots (a test's fixture output); anywhere else -- the real ``files/releases`` above all -- it is
    refused (PermissionError) before anything is read or written. Outside routine verification: nothing."""
    context = _routine_context()
    if context is not None:
        context.check_disposable_operation(ROUTINE_EFFECT, f"{ROUTINE_ENTRY}: {action}", paths)
    elif _in_routine_marker():
        raise PermissionError(f"refused in routine verification: {ROUTINE_EFFECT}: {ROUTINE_ENTRY}: {action}")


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
    scope = [PACKAGED_TREE, ATTRIBUTES_FILE, *ROOT_FILES, CONFIG_FILE, *PROJECT_FILES, *ENTRY_FILES.values()]
    status = _git(repo_root, "status", "--porcelain=v1", "-z", "--untracked-files=no", "--", *scope)
    return [entry[3:].decode("utf-8", "replace") for entry in status.split(b"\0") if len(entry) > 3]


def untracked_in_packaged_tree(repo_root: Path) -> list[str]:
    status = _git(repo_root, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--", PACKAGED_TREE)
    return [entry[3:].decode("utf-8", "replace") for entry in status.split(b"\0") if entry.startswith(b"?? ")]


# --------------------------------------------------------------------------------------------------------------------
#  What a commit packages
# --------------------------------------------------------------------------------------------------------------------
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


def _reference_authority():
    """The application's clone-reference authority (:data:`REFERENCE_AUTHORITY`), imported from this packager's own
    checkout only when a commit is judged: the voice registry, the list's rules and the OmniVoice pins."""
    from act.features.tts import voices
    from act.features.tts.engines import clone_references
    from act.features.tts.engines.omnivoice import runtime

    return voices, clone_references, runtime


def _text_form(data: bytes) -> bytes:
    return data.replace(b"\r\n", b"\n")


def approved_references(committed: dict, commit: str) -> list[tuple[str, str]]:
    """``(repository path, SHA-256)`` of each approved clone reference of *commit*, judged by the application's own
    rules (v0.9.0 P04-E3): ``omnivoice.runtime.load_references`` of the committed list -- every registered cloned voice
    exactly once, at the registry's own file, bound to that voice's pinned recording and transcript -- or ReleaseError.

    *committed*: the committed bytes of :data:`CLONE_REFERENCE_LIST` and of each :data:`REFERENCE_AUTHORITY` file. The
    authority this process imported must be that commit's own (line endings aside): otherwise one commit's list would
    be judged by another's rules, so the commit is refused. Nothing of the commit is executed; the list is read as data
    from a private temporary copy, because the application's reader takes a path."""
    modules = _reference_authority()
    for name, module in zip(REFERENCE_AUTHORITY, modules):
        own = Path(module.__file__)
        try:
            same = _text_form(own.read_bytes()) == _text_form(committed[name])
        except OSError:
            same = False
        if not same:
            raise ReleaseError(f"{name} in commit {commit[:12]} is not the reference authority this packager runs "
                               f"({own}); package a commit with the release tool of that same commit")
    voices, clone_references, runtime = modules
    with tempfile.TemporaryDirectory(prefix="act-release-references-") as folder:
        listed = Path(folder) / Path(CLONE_REFERENCE_LIST).name
        listed.write_bytes(committed[CLONE_REFERENCE_LIST])
        try:
            specs = runtime.load_references(listed)
        except (runtime.ReferenceAssetError, clone_references.ReferenceManifestError) as exc:
            raise ReleaseError(f"{CLONE_REFERENCE_LIST} in commit {commit[:12]} is not the approved reference list: "
                               f"{exc}") from exc
    return [("/".join(voices.reference_recording_parts(runtime.BACKEND, voice_id)), spec.wav_sha256)
            for voice_id, spec in specs.items()]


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
    """Why a committed path under ``src/act/`` must not ship, or ``""``."""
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
    named = [*ROOT_FILES, CONFIG_FILE, *BASE_PROJECT_FILES, *(ENTRY_FILES[n] for n in os_names), ATTRIBUTES_FILE]
    entries = _tree_entries(repo_root, commit, [*named, *ENGINE_PROJECT_FILES, PACKAGED_TREE])
    by_name = {}
    for mode, kind, oid, name in entries:
        if kind != "blob":
            raise ReleaseError(f"{name} is {'a submodule' if kind == 'commit' else kind} in the commit; "
                               "only regular files are packaged")
        by_name[name] = (mode, oid)
    for name in (*named, VERSION_FILE, APP_ENTRY, CLONE_REFERENCE_LIST, *REFERENCE_AUTHORITY):
        if name not in by_name:
            raise ReleaseError(f"Required file missing from commit {commit[:12]}: {name}")
    tree = [name for _, _, _, name in entries if name.startswith(PACKAGED_TREE + "/")]
    for name in tree:
        why = _never_packaged(name)
        if why:
            raise ReleaseError(f"{name} is committed under {PACKAGED_TREE}/ but is {why}, which a release never "
                               "ships; remove it from the commit")
    for name in ENGINE_PROJECT_FILES:
        if name not in by_name:
            raise ReleaseError(f"Required engine project file missing from commit {commit[:12]}: {name}")

    blobs = _read_blobs(repo_root, [by_name[n][1] for n in [*named, *ENGINE_PROJECT_FILES, *tree]])
    attributes = blobs[by_name[ATTRIBUTES_FILE][1]].decode("utf-8", "replace").splitlines()
    for line in CRLF_ATTRIBUTE_LINES:
        if line not in (a.strip() for a in attributes):
            raise ReleaseError(f"the committed {ATTRIBUTES_FILE} no longer says {line!r}; the packager writes batch "
                               "files with CRLF as that rule's checkout does, so the two must change together")
    version = committed_version(blobs[by_name[VERSION_FILE][1]])
    authority = {name: blobs[by_name[name][1]] for name in (CLONE_REFERENCE_LIST, *REFERENCE_AUTHORITY)}
    for name, digest in approved_references(authority, commit):
        if name not in by_name:
            raise ReleaseError(f"Required clone reference missing from commit {commit[:12]}: {name}")
        if hashlib.sha256(blobs[by_name[name][1]]).hexdigest() != digest:
            raise ReleaseError(f"{name} in commit {commit[:12]} is not the recording {CLONE_REFERENCE_LIST} binds "
                               f"(SHA-256 {digest})")

    members: dict[str, list[Member]] = {}
    for os_name in os_names:
        launcher = ENTRY_FILES[os_name]
        order = [*ROOT_FILES, CONFIG_FILE, *PROJECT_FILES, launcher, *tree]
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
    except zipfile.BadZipFile as exc:
        raise ReleaseError(f"{zip_path.name} is not a readable zip: {exc}") from exc


def build_archives(repo_root: Path, commit: str, out_dir: Path, os_names=None,
                   selection: Selection | None = None) -> dict:
    """Write and check one archive per OS from *commit* into the existing folder *out_dir*; return their facts."""
    _check_routine_destination("build archives", out_dir)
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
    candidates = dist_dir / CANDIDATES_DIRNAME
    # Both, before anything is made: the staging folder may itself be a link that leads elsewhere (v0.9.0 P04-E5).
    _check_routine_destination("build a candidate", dist_dir, candidates)
    os_names = tuple(os_names or RELEASE_OS_NAMES)
    commit = resolve_commit(repo_root)
    dirty = uncommitted_changes(repo_root)
    if dirty:
        raise ReleaseError("these packaged paths have uncommitted changes; commit or discard them first, so the "
                           "candidate is a commit: " + ", ".join(dirty))
    selection = select(repo_root, commit, os_names)  # every check on the commit, before anything is written
    version = selection.version
    final = candidates / candidate_dir_name(version, commit)
    if os.path.lexists(final):
        raise ReleaseError(f"a candidate of this commit already exists: {final}. Candidates are never replaced; "
                           "build into another releases folder (--dist) or move it aside by hand.")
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


def historical_release_roots(dist_dir: Path) -> list[Path]:
    """The releases folder the same checkout used before this one (v0.9.0 P04-E3): when *dist_dir* is a checkout's
    ``files/releases`` (the default), that checkout's ``dist/``, where every release up to v0.8.2 was published and stays
    (this tool never writes there). Any other ``--dist`` is a releases folder of its own and has none, so an isolated
    destination never depends on the maintainer's history.

    Judged on the folder *dist_dir* leads to, not on its spelling (v0.9.0 P04-E5): through links, relative paths and,
    where the volume ignores case, other capitals."""
    actual, named = os.path.realpath(dist_dir), os.path.abspath(dist_dir)
    # The spelling given counts only while it still leads there (".." after a link can read as somewhere else).
    spellings = [named, actual] if os.path.realpath(named) == actual else [actual]
    checkouts = [Path(s).parent.parent for s in spellings if _is_releases_folder(Path(s))]
    # This tool's own releases folder, also when it is a link and the storage it leads to is named directly.
    if os.path.exists(actual) and os.path.exists(DIST_DIR) and os.path.samefile(actual, DIST_DIR):
        checkouts.append(DIST_DIR.parent.parent)
    roots = {}
    for checkout in checkouts:
        root = checkout / HISTORICAL_DIST_NAME
        roots.setdefault(os.path.normcase(os.path.realpath(root)), root)
    return list(roots.values())


def _is_releases_folder(folder: Path) -> bool:
    """Whether *folder* is ``files/releases`` of the checkout two levels up. An existing folder is compared as a folder,
    so a case-sensitive volume keeps ``Files/Releases`` apart; one not made yet is judged by name, ignoring case."""
    layout = (DIST_DIR.parent.name, DIST_DIR.name)
    if (folder.parent.name.casefold(), folder.name.casefold()) != tuple(name.casefold() for name in layout):
        return False
    if not os.path.exists(folder):
        return True
    usual = folder.parent.parent.joinpath(*layout)
    return os.path.exists(usual) and os.path.samefile(folder, usual)


def same_version_releases(dist_dir: Path, version: str) -> list[Path]:
    """Every existing published artifact of *version* a promotion would collide with: its release folder or either
    loose archive, in *dist_dir* and in that checkout's historical releases folder (:func:`historical_release_roots`;
    the same three names the promotion recognized when it published into ``dist/``). Only reads."""
    names = (release_dir_name(version), *(archive_name(n, version) for n in RELEASE_OS_NAMES))
    return [root / name for root in (Path(dist_dir), *historical_release_roots(dist_dir)) for name in names
            if os.path.lexists(root / name)]


def promote(candidate: Path, dist_dir: Path = None, expect_commit: str | None = None) -> Path:
    """Publish one verified candidate pair as ``<dist>/AudiobookTool-<tag>/`` in one atomic rename; return it."""
    dist_dir = Path(dist_dir or DIST_DIR)
    candidate = Path(candidate)
    _check_routine_destination("promote a candidate", dist_dir, candidate)
    candidates = dist_dir / CANDIDATES_DIRNAME
    if candidate.parent.resolve() != candidates.resolve() or candidate.name.startswith(".") \
            or candidate.is_symlink() or not candidate.is_dir():
        raise ReleaseError(f"{candidate} is not a candidate folder in {candidates}")
    manifest = verify_pair(candidate, expect_commit)
    version, commit = manifest["version"], manifest["commit"]
    if candidate.name != candidate_dir_name(version, commit):
        raise ReleaseError(f"{candidate.name} is not named after its manifest ({candidate_dir_name(version, commit)})")
    destination = dist_dir / release_dir_name(version)
    occupied = same_version_releases(dist_dir, version)
    if occupied:
        raise ReleaseError(f"{', '.join(str(p) for p in occupied)} already exist(s). A published or existing "
                           "same-version artifact is never replaced or duplicated; nothing was moved.")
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
    build.add_argument("--dist", type=Path, default=None,
                       help="the releases folder (default: <repo>/files/releases)")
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
    for rel in untracked_in_packaged_tree(REPO_ROOT):
        print(f"      not packaged (untracked): {rel}")
    _print_checklist(manifest["version"])
    return 0


if __name__ == "__main__":
    _refuse_under_routine()  # v0.9.0 P04-E3: classified release-build, refused in routine processes (GATE.md)
    raise SystemExit(main())
