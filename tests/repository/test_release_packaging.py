"""The release-archive contract: what ships, what must never ship, and how a pair is staged and promoted.

``files/dev-tools/release.py`` (``scripts/shared/release.py`` until v0.9.0 P04-E) is a developer-only build helper. It
packages by *explicit scope* -- it names the handful of files it wants and walks exactly one tree, ``src/act/`` --
rather than copying the repository and deleting the parts that must not ship. Since v0.8.2 Phase 7 it reads **one exact
commit**: every member is that commit's Git blob (batch files in the checkout form ``.gitattributes`` declares), never a
working-tree file, so a CRLF checkout and an LF one give the same archives, and the same commit built again gives
byte-identical archives. A build writes a complete candidate folder under ``files/releases/candidates/`` (``dist/``
until P04-E) in one rename; ``promote`` publishes one verified candidate pair in one rename.

The real repository's archives are built from its HEAD. Until P04-E they were built from the pre-move commit
:data:`LEGACY_COMMIT`, because the legacy packager refused the relocated tree; that commit is kept as the one this
packager must refuse (it has no ``src/act`` and no ``files/config/config.toml``).

``config-template.toml`` is the file the explicit-scope argument was built around; the synthetic fixture still creates
one, so the packager is exercised against a template it must not ship.

Every archive here is built into a pytest temporary directory. Nothing in this suite writes to the repository's own
``files/releases/`` or ``dist/``, and nothing extracts outside ``tmp_path``.
"""

from __future__ import annotations

import ast
import functools
import hashlib
import json
import os
import re
import subprocess
import sys
import time
import tomllib
import unicodedata
import zipfile
from pathlib import Path

import pytest

import release  # files/dev-tools/release.py: conftest.py puts files/dev-tools on sys.path (v0.9.0 P04-E)
from source_probe import application_python_files  # noqa: E402
import source_probe  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
#: The packager's own source (``scripts/shared/release.py`` until v0.9.0 P04-E).
RELEASE_SOURCE = REPO_ROOT / "files" / "dev-tools" / "release.py"

OS_NAMES = ("Windows", "MacOS")
LAUNCHERS = {
    "Windows": "Setup_and_Run-audiobook-creation-tool.bat",
    "MacOS": "Setup_and_Run-audiobook-creation-tool.command",
}
#: The files at the archive root besides the launcher. ``config.toml`` was one of them until v0.9.0 P04-E moved it.
ROOT_MEMBERS = {"README.md", "LICENSE"}
#: The shipped defaults, at the path the application reads (v0.9.0 P04-E).
CONFIG_MEMBER = "files/config/config.toml"
#: v0.9.0 P03-A: the base environment's project and lock, by exact name.
BASE_PROJECT_MEMBERS = ("env/pyproject.toml", "env/uv.lock")
ENV_STRAYS = ("env/.venv/pyvenv.cfg", "env/cache/archive.bin", "env/notes.txt", "env/projects/kokoro/notes.txt",
              "env/projects/kokoro/.venv/pyvenv.cfg", "env/projects/qwen3/pyproject.toml", "pyproject.toml", "uv.lock")
#: The pip-era package lists v0.8.2 Phase 6 retired: none may ship again.
RETIRED_PACKAGE_LISTS = ("scripts/requirements.txt", "scripts/requirements-lock-windows-py312.txt",
                         "scripts/requirements-lock-macos-arm64-py312.txt", "scripts/qwen3-requirements.txt",
                         "scripts/qwen3-artifacts.json", "scripts/tts/omnivoice_packages.json")
#: The canonical GNU GPL v3 text (https://www.gnu.org/licenses/gpl-3.0.txt, 674 lines), byte for byte. The upstream
#: project (aedocw/epub2tts-edge) carries the identical file. Pinned so a paraphrase, an edit or a line-ending change fails.
GPL3_SHA256 = "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986"
#: v0.8.0 (owner decision 2026-11-13): each cloned engine's own six recordings, one copy each -- 6 (OmniVoice's) since
#: v0.9.0 P01-D. Since P04-C they are application resources inside ``src/act`` and ship with that tree.
VOICES = ("Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4")
REFERENCE_MEMBERS = {f"src/act/resources/voices/omnivoice/OmniVoice - {voice}.wav" for voice in VOICES}
#: Where the packager took them from until P04-C, by a named list: a copy committed there never ships again.
PRE_MOVE_REFERENCE_MEMBERS = {f"files/Cloned-Voice-Uploads/OmniVoice/OmniVoice - {voice}.wav" for voice in VOICES}
LEGACY_REFERENCE_DIR = "files/Chatterbox-Voice-Uploads"
#: The version the synthetic repository commits in its own ``version.py``: a build names its archives after it.
FAKE_VERSION = "9.9.9"
#: The synthetic repository's application entry (``config.toml`` names it) and one ordinary module of its tree.
FAKE_ENTRY = "src/act/__main__.py"
FAKE_MODULE = "src/act/app/launcher.py"


# --------------------------------------------------------------------------- #
# Git and building
# --------------------------------------------------------------------------- #


def git(root: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=packager-test",
         "-c", "user.email=packager-test@example.invalid", "-c", "core.autocrlf=false",
         # A throwaway fixture repository, never the project's: a global signing
         # setting must not make the fixture commit fail on some machines.
         "-c", "commit.gpgsign=false",
         *args],
        capture_output=True, text=True, check=True)
    return result.stdout


#: The official 0.9.0 ref before the relocation (``scripts/`` layout, root ``config.toml``). The legacy packager built the
#: real archives from it until v0.9.0 P04-E; this packager must refuse it before writing anything.
LEGACY_COMMIT = "45785a38661a8aa65850e0bee8791a8693667c7e"


@functools.lru_cache(maxsize=1)
def packaged_commit() -> str:
    """The real repository's HEAD, resolved once: the commit every real archive here is built from (v0.9.0 P04-E)."""
    return release.resolve_commit(REPO_ROOT)


@functools.lru_cache(maxsize=1)
def _repository_blobs() -> dict:
    """Every committed file of the real repository's HEAD, read once (one ``ls-tree``, one ``cat-file --batch``)."""
    commit = packaged_commit()
    entries = release._tree_entries(REPO_ROOT, commit, [])
    data = release._read_blobs(REPO_ROOT, [oid for _, kind, oid, _ in entries if kind == "blob"])
    return {name: data[oid] for _, kind, oid, name in entries if kind == "blob"}


@functools.lru_cache(maxsize=1)
def legacy_repository_blobs() -> dict:
    """Every committed file of :data:`LEGACY_COMMIT`, read once: the historical pre-move tree that checks of the legacy
    ``scripts/`` module maps read on purpose."""
    entries = release._tree_entries(REPO_ROOT, LEGACY_COMMIT, [])
    data = release._read_blobs(REPO_ROOT, [oid for _, kind, oid, _ in entries if kind == "blob"])
    return {name: data[oid] for _, kind, oid, name in entries if kind == "blob"}


def blob(root: Path, name: str, rev: str = "HEAD") -> bytes:
    """The committed bytes of *name* (what the packager reads)."""
    if Path(root) == REPO_ROOT and rev == "HEAD":
        return _repository_blobs()[name]
    return subprocess.run(["git", "-C", str(root), "cat-file", "blob", f"{rev}:{name}"],
                          capture_output=True, check=True).stdout


def stand_in_wav(name: str) -> bytes:
    """A small stand-in for a recording the synthetic repository holds outside what ships (pre-move and legacy copies,
    removed engines' recordings): only their names matter there."""
    return b"RIFF stand-in " + Path(name).name.encode("utf-8")


def reference_wav(name: str) -> bytes:
    """The real committed recording at *name* (v0.9.0 P04-E3: the packager judges the fixture's list by the application's
    own pins, so the six references in a synthetic repository are the approved recordings themselves)."""
    return _repository_blobs()[name]


def shipped_form(root: Path, name: str) -> bytes:
    """What an archive must hold for *name*: the blob, a batch file in its declared CRLF checkout form."""
    return release.checkout_bytes(name, blob(root, name))


def build(repo_root: Path, out: Path, os_name: str) -> Path:
    """One archive of *repo_root*'s HEAD, written into *out* (no candidate folder, no dirty check)."""
    out.mkdir(parents=True, exist_ok=True)
    commit = packaged_commit() if Path(repo_root) == REPO_ROOT else release.resolve_commit(repo_root)
    facts = release.build_archives(repo_root, commit, out, [os_name])
    return out / facts["archives"][0]["name"]


@pytest.fixture(scope="module")
def archives(tmp_path_factory):
    """Both archives of the real repository's HEAD, built into a temporary folder."""
    out = tmp_path_factory.mktemp("dist")
    facts = release.build_archives(REPO_ROOT, packaged_commit(), out)
    return {a["platform"]: out / a["name"] for a in facts["archives"]}


def names(archive: Path) -> list[str]:
    with zipfile.ZipFile(archive) as zf:
        return zf.namelist()


def top_level(archive: Path) -> set[str]:
    return {name.split("/", 1)[0] for name in names(archive)}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


#: The fixture repository's files/config/config.toml. (Until v0.9.0 P01-C it had to state ``developer_mode = false``; that
#: setting and the packager's refusal went with the Qwen3 voices.)
SHIPPABLE_CONFIG = '[project]\nname = "x"\n'
#: What the fixture plants at the places the pre-move packager shipped from (v0.9.0 P04-E): committed, never shipped.
PRE_MOVE_LEFTOVERS = ("config.toml", "scripts/launcher.py", "scripts/shared/version.py", "scripts/shared/release.py",
                      "scripts/tts/generate_voice_samples.py", *sorted(PRE_MOVE_REFERENCE_MEMBERS))
#: The developer tools, committed where they live now: never shipped.
FAKE_DEVELOPER_TOOLS = ("files/dev-tools/release.py", "files/dev-tools/generate_voice_samples.py",
                        "files/dev-tools/voice_previews.py")


def fake_repo(root: Path, config_text: str = SHIPPABLE_CONFIG) -> Path:
    """A miniature repository: everything a release needs, committed beside every kind of file that must not ship.

    Its ``.gitattributes`` is the real repository's, so text files are committed normalised to LF and the batch
    launcher is a ``text eol=crlf`` file, exactly as in the project. Since v0.9.0 P04-E it has the relocated layout:
    the application in ``src/act/`` (with its clone references and stage-0 files) and ``files/config/config.toml``, beside
    leftovers of the pre-move layout that must not ship."""
    (root / "src" / "act" / "core").mkdir(parents=True)
    (root / ".gitattributes").write_bytes(blob(REPO_ROOT, ".gitattributes"))
    (root / FAKE_ENTRY).write_text("x = 1\n", encoding="utf-8")
    (root / "src" / "act" / "__init__.py").write_text("", encoding="utf-8")
    (root / FAKE_MODULE).parent.mkdir(parents=True)
    (root / FAKE_MODULE).write_text("x = 1\n", encoding="utf-8")
    (root / "src" / "act" / "core" / "version.py").write_text(f'VERSION = "{FAKE_VERSION}"\n', encoding="utf-8")
    (root / "src" / "act" / "runtime" / "stage0").mkdir(parents=True)
    (root / "src" / "act" / "runtime" / "stage0" / "host.sh").write_text("#!/bin/bash\necho stage0\n", encoding="utf-8")
    (root / "src" / "act" / "runtime" / "stage0" / "fallback.cmd").write_text("@echo off\nrem stage0\n",
                                                                               encoding="utf-8")
    (root / "README.md").write_text("readme\n", encoding="utf-8")
    (root / CONFIG_MEMBER).parent.mkdir(parents=True)
    (root / CONFIG_MEMBER).write_text(config_text, encoding="utf-8")
    (root / "LICENSE").write_bytes(blob(REPO_ROOT, "LICENSE"))
    (root / "env").mkdir()
    (root / "env" / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    (root / "env" / "uv.lock").write_text("version = 1\n", encoding="utf-8")
    # v0.8.2 Phase 5A (transitional rule 8): every engine with its own uv project ships its project and lock.
    for name in release.ENGINE_PROJECT_FILES:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(f"# {name}\n", encoding="utf-8")
    (root / "config-template.toml").write_text("# unrelated maintainer file\n", encoding="utf-8")
    (root / "files" / "config" / "config-template.toml").write_text("# unrelated maintainer file\n", encoding="utf-8")
    (root / LAUNCHERS["Windows"]).write_text("@echo off\nrem launcher\n", encoding="utf-8")
    (root / LAUNCHERS["MacOS"]).write_text("#!/bin/bash\necho launcher\n", encoding="utf-8")

    for name in REFERENCE_MEMBERS:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(reference_wav(name))
    write_clone_references(root)
    # v0.9.0 P04-E3: the application's reference authority, exactly as the packager runs it (it refuses other copies).
    for name in release.REFERENCE_AUTHORITY:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(blob(REPO_ROOT, name))
    # The pre-move layout, committed: the root config.toml, a scripts/ tree with the developer tools it held, and the
    # recordings where the named list took them from. None of it may ship any more.
    for name in PRE_MOVE_LEFTOVERS:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes(stand_in_wav(name) if name.endswith(".wav") else b"# pre-move leftover\n")
    for name in FAKE_DEVELOPER_TOOLS:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("# developer tool\n", encoding="utf-8")
    # Even accidentally tracked extra audio/state must not broaden the allowlist -- in the old canonical folder, and in
    # the pre-v0.7.0 folder, where an old copy of every reference is planted under its name too (v0.7.0 P03A).
    legacy = root / LEGACY_REFERENCE_DIR
    legacy.mkdir(parents=True)
    for name in REFERENCE_MEMBERS:
        (legacy / Path(name).name).write_bytes(stand_in_wav(name))
    references = root / "files/Cloned-Voice-Uploads"
    # The Qwen3 and Chatterbox folders are leftovers of the engines v0.9.0 P01-C and P01-D removed: nothing in them may
    # ship either.
    engine_folders = [references / engine for engine in ("Chatterbox", "OmniVoice", "Qwen3")]
    (references / "Qwen3").mkdir(parents=True, exist_ok=True)
    (references / "Chatterbox").mkdir(parents=True, exist_ok=True)
    for folder in (references, legacy, *engine_folders):
        for name in ["Female-1.mp3", "Male-4.mp3", "Extra.wav", "Another.WAV",
                     "derivative.wav", "conditional.pt", "manifest.json"]:
            (folder / name).write_bytes(b"excluded")
    for name in REFERENCE_MEMBERS:
        (references / Path(name).name).write_bytes(stand_in_wav(name))
    (references / "OmniVoice" / "Qwen3 - Female 1.wav").write_bytes(b"another engine's recording")
    (references / "Qwen3" / "Qwen3 - Female 1.wav").write_bytes(b"a removed engine's recording")
    for voice in ("Female 1", "Male 4"):  # a removed engine's recordings, at the names its earlier releases shipped
        name = f"files/Cloned-Voice-Uploads/Chatterbox/Chatterbox - {voice}.wav"
        (root / name).write_bytes(stand_in_wav(name))
    (references / "Cloned-Voice-Uploads.zip").write_bytes(b"PK")
    (references / "Cloned-Voice-Transcripts-Personally-written-and-owner-approved.md").write_text("t", encoding="utf-8")
    (root / "files/arbitrary.txt").write_text("excluded", encoding="utf-8")

    # Developer and runtime state outside src/act/, committed (forced past any ignore rule): out of scope, never shipped.
    # v0.9.0 P03-A: env/ is never walked either -- only the six project files by name, whatever else is under it.
    for stray in ENV_STRAYS:
        (root / stray).parent.mkdir(parents=True, exist_ok=True)
        (root / stray).write_bytes(b"never shipped")
    (root / ".venv" / "Scripts").mkdir(parents=True)
    (root / ".venv" / "Scripts" / "python.exe").write_bytes(b"\x00")
    (root / ".claude").mkdir()
    (root / ".claude" / "CLAUDE.md").write_text("agent\n", encoding="utf-8")
    (root / "dist").mkdir()
    (root / "dist" / "old.zip").write_bytes(b"PK")
    (root / "files" / "releases" / "candidates").mkdir(parents=True)
    (root / "files" / "releases" / "AudiobookTool-Windows-v0.8.2.zip").write_bytes(b"PK")
    (root / "md-instructions").mkdir()
    (root / "md-instructions" / "Handoff.md").write_text("notes\n", encoding="utf-8")
    maintenance = root / "files" / "runtime-data" / "maintenance"
    maintenance.mkdir(parents=True)
    (maintenance / "cleanup-request.json").write_text("{}", encoding="utf-8")
    (maintenance / "cleanup-result.json").write_text("{}", encoding="utf-8")
    (root / "files" / "runtime-data" / "settings.json").write_text("{}", encoding="utf-8")
    (root / "files" / "runtime-data" / "logs").mkdir()
    (root / "files" / "runtime-data" / "logs" / "session.log").write_text("log\n", encoding="utf-8")
    (root / "files" / "runtime-data" / "models").mkdir()
    (root / "files" / "runtime-data" / "models" / "weights.bin").write_bytes(b"\x00")
    (root / "files" / "bin").mkdir()
    (root / "files" / "bin" / "ffmpeg.exe").write_bytes(b"\x00")
    (root / "files" / "tests").mkdir()
    (root / "files" / "tests" / "test_thing.py").write_text("def test_x(): pass\n", encoding="utf-8")
    (root / "tests" / "support").mkdir(parents=True)  # v0.9.0 P04-D: the suite's folder since the relocation
    (root / "tests" / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    (root / "tests" / "support" / "helper.py").write_text("X = 1\n", encoding="utf-8")
    (root / "files" / "dev-work" / "verification-gate").mkdir(parents=True)
    (root / "files" / "dev-work" / "verification-gate" / "verify.py").write_text("x = 1\n", encoding="utf-8")
    archive = root / "files" / "Archives" / "archived-code"
    archive.mkdir(parents=True)
    (archive / "retired.py").write_text("raise RuntimeError('archive')\n", encoding="utf-8")
    (root / "files" / "UI-Prototype-Screenshots").mkdir()
    (root / "files" / "UI-Prototype-Screenshots" / "shot.png").write_bytes(b"\x89PNG")
    # Executable in the working tree too, not only in the index: on macOS (core.filemode) a mode the index alone
    # carries reads as an uncommitted change, which the build refuses (v0.8.2 Phase 7, found on macOS).
    for name in (LAUNCHERS["MacOS"], "src/act/runtime/stage0/host.sh"):
        os.chmod(root / name, 0o755)
    git(root, "init", "-q")
    git(root, "add", "-A", "-f")
    git(root, "update-index", "--chmod=+x", "--", LAUNCHERS["MacOS"], "src/act/runtime/stage0/host.sh")
    git(root, "commit", "-q", "-m", "fixture")
    # Untracked state in the working tree, as a real checkout has: bytecode, folder metadata, a local helper.
    (root / "src" / "act" / "__pycache__").mkdir()
    (root / "src" / "act" / "__pycache__" / "__main__.cpython-312.pyc").write_bytes(b"\x00")
    (root / "src" / "act" / "stale.pyc").write_bytes(b"\x00")
    (root / "src" / "act" / ".DS_Store").write_bytes(b"\x00")
    (root / "src" / "act" / "Thumbs.db").write_bytes(b"\x00")
    return root


def real_reference_list() -> dict:
    """The real repository's committed ``clone_references.json``, parsed (a fresh copy each call)."""
    return json.loads(blob(REPO_ROOT, release.CLONE_REFERENCE_LIST).decode("utf-8"))


def write_clone_references(root: Path, data=None) -> None:
    """The fixture's ``clone_references.json``: the real committed list byte for byte, or *data* (a damaged copy)."""
    target = root / release.CLONE_REFERENCE_LIST
    target.parent.mkdir(parents=True, exist_ok=True)
    if data is None:
        target.write_bytes(blob(REPO_ROOT, release.CLONE_REFERENCE_LIST))
    else:
        target.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def commit_entry(root: Path, mode: str, name: str, data: bytes = b"x = 1\n") -> None:
    """Commit an index entry directly (a link, a submodule, a name the working tree cannot hold)."""
    staged = root / "staged-blob.tmp"
    staged.write_bytes(data)
    oid = git(root, "hash-object", "-w", "--", str(staged)).strip()
    staged.unlink()
    if mode == "160000":
        oid = git(root, "rev-parse", "HEAD").strip()
    git(root, "update-index", "--add", "--cacheinfo", f"{mode},{oid},{name}")
    git(root, "commit", "-q", "-m", f"add {name}")


def run_main(root: Path, dist: Path, os_names=OS_NAMES) -> int:
    """``release.main(["build", ...])`` on *root*. By default both platforms, so the pair stays covered; the shipped
    default (v0.8.1: Windows and macOS) is pinned separately."""
    saved = (release.REPO_ROOT, release.RELEASE_OS_NAMES)
    release.REPO_ROOT, release.RELEASE_OS_NAMES = root, tuple(os_names)
    try:
        return release.main(["build", "--dist", str(dist)])
    finally:
        release.REPO_ROOT, release.RELEASE_OS_NAMES = saved


def candidate_of(root: Path, dist: Path) -> Path:
    commit = git(root, "rev-parse", "HEAD").strip()
    return dist / release.CANDIDATES_DIRNAME / release.candidate_dir_name(FAKE_VERSION, commit)


def assert_no_building_left(dist: Path) -> None:
    folder = dist / release.CANDIDATES_DIRNAME
    assert not folder.exists() or [p.name for p in folder.iterdir() if p.name.startswith(".building-")] == []


def fake_archive_name(os_name: str) -> str:
    return release.archive_name(os_name, FAKE_VERSION)


# --------------------------------------------------------------------------- #
# config.toml — the Phase 8 packaging requirement (in files/config/ since v0.9.0 P04-E)
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_each_archive_carries_config_toml_in_files_config_exactly_once(archives, os_name):
    """At the path the application reads (``act.core.config.CONFIG_RELATIVE``), and no longer at the archive root."""
    from act.core import config

    assert release.CONFIG_FILE == config.CONFIG_RELATIVE == CONFIG_MEMBER
    members = names(archives[os_name])
    assert members.count(CONFIG_MEMBER) == 1
    assert [m for m in members if m.rsplit("/", 1)[-1] == "config.toml"] == [CONFIG_MEMBER]


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_packaged_config_is_byte_identical_to_the_committed_file(archives, os_name):
    """Packaged, never regenerated — comments and all: the committed blob itself."""
    with zipfile.ZipFile(archives[os_name]) as zf:
        assert zf.read(CONFIG_MEMBER) == blob(REPO_ROOT, CONFIG_MEMBER)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_untracked_template_beside_it_is_still_absent(archives, os_name):
    """``files/config/`` holds ``config.toml`` and no template; the root holds neither (v0.9.0 P04-E), and neither ships.

    ``os.listdir`` is used rather than ``Path.exists`` on purpose — a path lookup on NTFS and APFS is
    case-insensitive and would happily confirm a name that is not actually there.
    """
    assert os.listdir(REPO_ROOT / "files" / "config") == ["config.toml"], (
        "the committed files/config/config.toml must exist for this suite to mean anything, with nothing beside it")
    entries = os.listdir(REPO_ROOT)
    assert "config.toml" not in entries, "v0.9.0 P04-E moved config.toml into files/config/"
    assert "config-template.toml" not in entries, (
        "the root config-template.toml must remain absent (v0.6.0 Drop 3 contract); "
        "it must never be recreated, staged, packaged or loaded")
    assert not any("config-template" in name for name in names(archives[os_name]))


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_a_template_in_a_synthetic_root_is_excluded_by_scope(tmp_path, os_name):
    """Proved again where the fixture, not the repository, guarantees the files (committed, even): a template at the
    root and one in ``files/config/``, and a pre-move root ``config.toml``."""
    root = fake_repo(tmp_path / "repo")
    members = names(build(root, tmp_path / "dist", os_name))
    assert CONFIG_MEMBER in members and "config.toml" not in members
    assert not any("config-template" in name for name in members)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_local_archives_are_excluded_even_if_tracked(tmp_path, os_name):
    root = fake_repo(tmp_path / "repo")
    archive = build(root, tmp_path / "dist", os_name)
    assert {name for name in names(archive) if name.startswith("files/")} == {CONFIG_MEMBER}
    assert not any("Archives" in Path(name).parts or "releases" in Path(name).parts for name in names(archive))


def test_the_packager_never_names_the_template_at_all():
    """Excluded by explicit scope — not copied and then deleted."""
    source = RELEASE_SOURCE.read_text(encoding="utf-8")
    assert "config-template" not in source
    assert "shutil" not in source and "copytree" not in source


def test_the_packaged_members_are_chosen_from_the_commit_by_name_and_one_tree():
    """Member choice is a named list plus one committed tree, never a walk of the disk.

    ``select`` is the one function that chooses members: it asks Git for the named files and the ``src/act/`` tree of
    the commit, once (v0.9.0 P04-E; ``scripts/`` before, with a second listing that refused the relocated layout), and
    nothing in the module walks a folder on disk (the one listing, in ``verify_pair``, reads a candidate folder to
    refuse an unexpected entry)."""
    source = RELEASE_SOURCE.read_text(encoding="utf-8")
    tree = ast.parse(source)
    attributes = [n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)]
    for walker in ("rglob", "glob", "iterdir", "walk", "scandir"):
        assert walker not in attributes, walker
    assert attributes.count("listdir") == 1
    function = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "select")
    calls = [n.func.id for n in ast.walk(function) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)]
    assert calls.count("_tree_entries") == 1 and calls.count("_read_blobs") == 1
    assert release.PACKAGED_TREE == "src/act"
    assert Path(release.__file__).resolve() == RELEASE_SOURCE.resolve()


# --------------------------------------------------------------------------- #
# Archive shape
# --------------------------------------------------------------------------- #


def test_reference_assets_are_a_closed_allowlist_matching_production():
    """v0.9.0 P04-C/E: the six recordings are application resources inside ``src/act`` and ship with that tree, so the
    packager keeps no list of its own (``REFERENCE_ASSETS`` went with P04-E). The closed set is the application's own:
    the committed ``clone_references.json`` names exactly where the cloned engine looks, its six, and the packager
    requires each of them, by that list, with the SHA-256 it binds. No other recording is committed in the tree."""
    from act.features.tts.engines import clone_references as cr
    from act.features.tts.engines.omnivoice import runtime as ov
    from act.features.tts import voices as vr

    assert not hasattr(release, "REFERENCE_ASSETS")
    assert "/".join(vr.REFERENCE_DIRECTORY) == release.CLONE_REFERENCE_ROOT == "src/act/resources/voices"
    assert cr.manifest_path().relative_to(REPO_ROOT).as_posix() == release.CLONE_REFERENCE_LIST
    omnivoice = {ov.reference_path(v).relative_to(REPO_ROOT).as_posix() for v in ov.OMNIVOICE_VOICES}
    assert omnivoice == REFERENCE_MEMBERS
    assert {"/".join(a.parts) for a in cr.load().values()} == omnivoice
    assert not hasattr(release, "clone_references"), "v0.9.0 P04-E3: the list is judged by the application's rules"
    committed = {name: blob(REPO_ROOT, name) for name in (release.CLONE_REFERENCE_LIST, *release.REFERENCE_AUTHORITY)}
    bound = release.approved_references(committed, packaged_commit())
    assert {name for name, _digest in bound} == REFERENCE_MEMBERS and len(bound) == 6
    assert dict(bound) == {"/".join(vr.reference_recording_parts(ov.BACKEND, v.voice_id)): v.reference_sha256
                           for v in ov.OMNIVOICE_VOICES}, "each voice's own pinned recording"
    assert not any("Qwen3" in name or "Chatterbox" in name for name, _digest in bound), \
        "v0.9.0 P01-C/P01-D: no removed recording ships"
    audio = {name for name in _repository_blobs() if name.startswith(release.PACKAGED_TREE + "/")
             and name.lower().endswith((".wav", ".mp3", ".flac", ".m4a", ".m4b", ".ogg"))}
    assert audio == REFERENCE_MEMBERS


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_bundled_wav_bytes_and_hashes_match_production(archives, os_name):
    from act.features.tts.engines import clone_references as cr

    with zipfile.ZipFile(archives[os_name]) as zf:
        assert zf.testzip() is None
        assert {m for m in zf.namelist() if m.lower().endswith(".wav")} == REFERENCE_MEMBERS
        for asset in cr.load().values():  # all 6, each against the hash its engine is bound to
            member = "/".join(asset.parts)
            data = zf.read(member)
            assert data == REPO_ROOT.joinpath(*asset.parts).read_bytes()
            assert data == blob(REPO_ROOT, member)
            assert hashlib.sha256(data).hexdigest() == asset.wav_sha256
        # (until v0.9.0 P01-D Chatterbox Turbo's six were checked here a second time, against its own source hashes)


@pytest.mark.parametrize("required", [*BASE_PROJECT_MEMBERS, "LICENSE", CONFIG_MEMBER, "README.md",
                                      LAUNCHERS["Windows"], sorted(REFERENCE_MEMBERS)[0],
                                      "src/act/core/version.py", FAKE_ENTRY, release.CLONE_REFERENCE_LIST,
                                      ".gitattributes"])
def test_a_commit_without_a_required_file_is_refused(tmp_path, required):
    """A missing root file, configuration, lock, launcher, clone reference (or the list that names them), version,
    application entry or attributes file in the commit stops the build, before anything is written."""
    root = fake_repo(tmp_path / "repo")
    git(root, "rm", "--cached", "-q", "--", required)
    git(root, "commit", "-qm", f"drop {required}")
    with pytest.raises(release.ReleaseError, match="missing from commit"):
        build(root, tmp_path / "dist", "Windows")
    assert not (tmp_path / "dist").exists() or os.listdir(tmp_path / "dist") == []


def test_the_pre_move_commit_is_refused_before_anything_is_written(tmp_path):
    """The official 0.9.0 ref before the relocation has ``scripts/`` and a root ``config.toml``: this packager names
    neither, so it refuses that commit instead of building a partial archive (v0.9.0 P04-E)."""
    with pytest.raises(release.ReleaseError, match="missing from commit 45785a38661a"):
        release.select(REPO_ROOT, LEGACY_COMMIT)
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(release.ReleaseError, match="missing from commit"):
        release.build_archives(REPO_ROOT, LEGACY_COMMIT, out)
    assert os.listdir(out) == []


LIST_REFUSED = "is not the approved reference list"
#: v0.9.0 P04-E3. The first six are the damaged lists HOME-MacOS's P04-E2 D1 investigation packaged into
#: complete-looking candidates (the application refused each at run time, the packager did not); the rest are the
#: refusals the packager already made, kept.
DAMAGED_REFERENCES = {
    "entry-and-recording-removed": LIST_REFUSED,
    "entry-removed-recording-kept": LIST_REFUSED,
    "entry-duplicated": LIST_REFUSED,
    "duplicate-replaces-a-voice": LIST_REFUSED,
    "identities-swapped": LIST_REFUSED,
    "recording-altered-and-rebound": LIST_REFUSED,
    "recordings-swapped": LIST_REFUSED,
    "malformed-json": LIST_REFUSED,
    "empty-list": LIST_REFUSED,
    "missing-field": LIST_REFUSED,
    "invalid-sha256": LIST_REFUSED,
    "escaping-path": LIST_REFUSED,
    "unapproved-voice": LIST_REFUSED,
    "missing-recording": "Required clone reference missing from commit",
    "changed-recording": "is not the recording",
    "other-authority": "is not the reference authority this packager runs",
}


def damage_references(root: Path, change: str) -> None:
    """Apply one damaged-list case of :data:`DAMAGED_REFERENCES` to the synthetic repository and commit it."""
    data = real_reference_list()
    entries = data["entries"]
    by_voice = {entry["voice_id"]: entry for entry in entries}
    male4, female1 = by_voice["omnivoice-male-4"], by_voice["omnivoice-female-1"]
    male4_wav = f"{release.CLONE_REFERENCE_ROOT}/{male4['file']}"
    if change == "entry-and-recording-removed":
        entries.remove(male4)
        git(root, "rm", "-q", "--", male4_wav)
    elif change == "entry-removed-recording-kept":
        entries.remove(male4)
    elif change == "entry-duplicated":
        entries.append(dict(female1))
    elif change == "duplicate-replaces-a-voice":
        entries[entries.index(male4)] = dict(female1)
        git(root, "rm", "-q", "--", male4_wav)
    elif change == "identities-swapped":
        for key in ("voice_id", "reference_id"):
            male4[key], female1[key] = female1[key], male4[key]
    elif change == "recordings-swapped":
        for key in ("file", "wav_sha256", "frames", "sample_rate"):
            male4[key], female1[key] = female1[key], male4[key]
    elif change == "recording-altered-and-rebound":
        altered = reference_wav(male4_wav) + b"\0\0"
        (root / male4_wav).write_bytes(altered)
        male4["wav_sha256"] = hashlib.sha256(altered).hexdigest()
    elif change == "empty-list":
        entries.clear()
    elif change == "missing-field":
        del male4["wav_sha256"]
    elif change == "invalid-sha256":
        male4["wav_sha256"] = "not-a-sha256"
    elif change == "escaping-path":
        male4["file"] = "../../../../../escaped.wav"
    elif change == "unapproved-voice":
        male4["voice_id"] = "omnivoice-male-9"
    elif change == "missing-recording":
        git(root, "rm", "-q", "--", male4_wav)
    elif change == "changed-recording":
        (root / male4_wav).write_bytes(b"RIFF another recording")
    elif change == "other-authority":
        runtime = root / release.REFERENCE_AUTHORITY[2]
        runtime.write_bytes(runtime.read_bytes().replace(male4["wav_sha256"].encode(), b"0" * 64))
    if change == "malformed-json":
        (root / release.CLONE_REFERENCE_LIST).write_text("{not json", encoding="utf-8")
    elif change not in ("missing-recording", "changed-recording", "other-authority"):
        write_clone_references(root, data)
    git(root, "add", "-u")  # tracked paths only: the fixture's untracked junk under src/act stays untracked
    git(root, "commit", "-qm", f"clone references: {change}")


def test_the_damaged_reference_cases_are_exactly_the_reviewed_matrix():
    assert len(DAMAGED_REFERENCES) == 16 and list(DAMAGED_REFERENCES)[:6] == [
        "entry-and-recording-removed", "entry-removed-recording-kept", "entry-duplicated", "duplicate-replaces-a-voice",
        "identities-swapped", "recording-altered-and-rebound"]


@pytest.mark.parametrize("change", list(DAMAGED_REFERENCES))
def test_a_damaged_reference_list_is_refused_before_anything_is_written(tmp_path, change):
    """v0.9.0 P04-E3 (P04-E2 D1): the packager judges the committed list by the application's own rules -- every
    registered cloned voice exactly once, at its registry path, bound to its pinned recording and transcript -- and
    every recording it binds must be committed with that SHA-256. A damaged list stops the build, through the archive
    writer and through ``release.py build``, before any archive, staging folder or candidate exists."""
    root = fake_repo(tmp_path / "repo")
    damage_references(root, change)
    out = tmp_path / "out"
    out.mkdir()
    with pytest.raises(release.ReleaseError, match=re.escape(DAMAGED_REFERENCES[change])):
        release.build_archives(root, release.resolve_commit(root), out)
    assert os.listdir(out) == []
    dist = tmp_path / "dist"
    assert run_main(root, dist) == 1
    assert not dist.exists(), "refused before the candidates folder was even made"


def test_the_approved_references_build_one_complete_pair_with_all_six_recordings(tmp_path):
    """The positive control of the matrix above: the synthetic repository with the real list, the real authority and the
    six approved recordings builds, and each archive carries exactly those six, byte for byte."""
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    assert run_main(root, dist) == 0
    candidate = candidate_of(root, dist)
    for os_name in OS_NAMES:
        with zipfile.ZipFile(candidate / fake_archive_name(os_name)) as zf:
            wavs = sorted(m for m in zf.namelist() if m.lower().endswith(".wav"))
            assert wavs == sorted(REFERENCE_MEMBERS)
            for member in wavs:
                assert zf.read(member) == reference_wav(member)


def test_judging_the_references_imports_no_engine_and_writes_nothing_it_keeps(tmp_path):
    """The authority is light application code: judging the real commit's list loads no engine, model or audio library
    (no synthesis, preview or acquisition can follow from it) and leaves no file behind."""
    probe = (
        "import json, sys, tempfile, os\n"
        "sys.path.insert(0, sys.argv[1])\n"
        "tempfile.tempdir = sys.argv[2]\n"
        "import release\n"
        "from pathlib import Path\n"
        "root = Path(sys.argv[3]); commit = release.resolve_commit(root)\n"
        "names = [release.CLONE_REFERENCE_LIST, *release.REFERENCE_AUTHORITY]\n"
        "entries = release._tree_entries(root, commit, names)\n"
        "blobs = release._read_blobs(root, [oid for _, _, oid, _ in entries])\n"
        "bound = release.approved_references({n: blobs[o] for _, _, o, n in entries}, commit)\n"
        "heavy = sorted(m for m in sys.modules if m.split('.')[0] in ('torch', 'numpy', 'omnivoice', 'kokoro', "
        "'edge_tts', 'pydub', 'soundfile', 'transformers'))\n"
        "print(json.dumps({'bound': len(bound), 'heavy': heavy, 'left': os.listdir(sys.argv[2])}))\n")
    scratch = tmp_path / "tmp"
    scratch.mkdir()
    result = subprocess.run([sys.executable, "-c", probe, str(RELEASE_SOURCE.parent), str(scratch), str(REPO_ROOT)],
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr[-2000:]
    facts = json.loads(result.stdout.strip().splitlines()[-1])
    assert facts == {"bound": 6, "heavy": [], "left": []}, facts


@pytest.mark.parametrize("name", list(release.ENGINE_PROJECT_FILES))
def test_a_commit_without_an_engine_project_or_lock_is_refused(tmp_path, name):
    root = fake_repo(tmp_path / "repo")
    git(root, "rm", "--cached", "-q", "--", name)
    git(root, "commit", "-qm", "untrack an engine project file")
    with pytest.raises(release.ReleaseError, match="engine project file"):
        build(root, tmp_path / "dist", OS_NAMES[0])


@pytest.mark.parametrize("action", ["delete", "untrack", "staged_edit"])
def test_reference_assets_cannot_be_missing_untracked_or_dirty(tmp_path, action):
    root = fake_repo(tmp_path / "repo")
    name = sorted(REFERENCE_MEMBERS)[0]
    if action == "delete":
        (root / name).unlink()
    elif action == "untrack":
        git(root, "rm", "--cached", "--", name)
        git(root, "commit", "-qm", "untrack fixture reference")
    else:
        (root / name).write_bytes(b"dirty reference")
        git(root, "add", "--", name)
    dist = tmp_path / "dist"
    assert run_main(root, dist) != 0
    assert not list(dist.rglob("*.zip"))
    assert_no_building_left(dist)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_archive_root_holds_only_the_approved_entries(archives, os_name):
    """The closed allowlist (v0.9.0 P04-E): README, LICENSE, the launcher, ``env/``'s six named project files,
    ``files/config/config.toml`` and ``src/act/``; nothing else of ``files/``, ``env/`` or ``src/``."""
    members = names(archives[os_name])
    assert top_level(archives[os_name]) == ROOT_MEMBERS | {LAUNCHERS[os_name], "env", "src", "files"}
    assert [n for n in members if n.startswith("env/")] == [*BASE_PROJECT_MEMBERS, *release.ENGINE_PROJECT_FILES]
    assert [n for n in members if n.startswith("files/")] == [CONFIG_MEMBER]
    assert all(n.startswith("src/act/") for n in members if n.startswith("src/"))


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_each_archive_carries_only_its_own_launcher(archives, os_name):
    members = names(archives[os_name])
    other = LAUNCHERS["MacOS" if os_name == "Windows" else "Windows"]
    assert LAUNCHERS[os_name] in members
    assert other not in members


def test_the_macos_launcher_keeps_its_executable_mode(archives):
    """A user must never have to ``chmod +x`` a freshly extracted launcher."""
    with zipfile.ZipFile(archives["MacOS"]) as zf:
        info = zf.getinfo(LAUNCHERS["MacOS"])
    mode = info.external_attr >> 16
    assert mode & 0o111 == 0o111, oct(mode)
    assert mode & 0o777 == 0o755, oct(mode)
    # The high bits describe a Unix mode only when the archive declares Unix
    # as the originating system, including archives built on Windows.
    assert info.create_system == 3


def committed_tree(root: Path) -> list[str]:
    """Every file of the commit's ``src/act/`` tree, in Git's order (the real repository's is its HEAD, the commit the
    ``archives`` fixture packages). Nothing is left out by name any more: the developer tools live in
    ``files/dev-tools/`` (v0.9.0 P04-E)."""
    commit = packaged_commit() if Path(root) == REPO_ROOT else "HEAD"
    listing = subprocess.run(["git", "-C", str(root), "ls-tree", "-r", "-z", "--name-only", "--full-tree", commit,
                              "--", release.PACKAGED_TREE], capture_output=True, check=True).stdout.decode("utf-8")
    return [n for n in listing.split("\0") if n]


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_scripts_tree_is_the_committed_tree(archives, os_name):
    """The packaged tree -- ``src/act/`` since v0.9.0 P04-E, ``scripts/`` before -- is every committed file the
    application needs, and nothing else (no untracked or compiled leftover, nothing of the legacy ``scripts/``)."""
    members = names(archives[os_name])
    packaged = [name for name in members if name.startswith("src/")]
    assert packaged == committed_tree(REPO_ROOT)
    assert not [name for name in members if name.startswith("scripts/")]
    # v0.8.2 Phase 6 retired the pip-era package lists; every uv project ships instead (transitional rule 8).
    for retired in RETIRED_PACKAGE_LISTS:
        assert retired not in members and not (REPO_ROOT / retired).exists(), retired
    assert set(release.ENGINE_PROJECT_FILES) <= set(members)
    assert {"src/act/__main__.py", "src/act/app/launcher.py", "src/act/runtime/bootstrap/__main__.py"} <= set(packaged)
    assert not [name for name in members if name.rsplit("/", 1)[-1] == "verify.py"]  # a development gate (ACT67-AUD-012)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_version_in_the_archive_name_is_the_committed_version(archives, os_name):
    committed = release.committed_version(blob(REPO_ROOT, release.VERSION_FILE))
    assert release.VERSION_FILE == "src/act/core/version.py"
    assert archives[os_name].name == f"AudiobookTool-{os_name}-{release.release_tag(committed)}.zip"
    with zipfile.ZipFile(archives[os_name]) as zf:
        assert release.committed_version(zf.read(release.VERSION_FILE)) == committed


def test_the_version_is_one_identity_across_version_config_project_and_lock():
    """v0.9.0 P09-A: ``VERSION`` 0.9.0, stated identically by config.toml, the base project and its lock."""
    from act.core.version import VERSION

    assert VERSION == "0.9.0"
    assert tomllib.loads((REPO_ROOT / CONFIG_MEMBER).read_text(encoding="utf-8"))["project"]["version"] == VERSION
    assert tomllib.loads((REPO_ROOT / "env" / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"] == VERSION
    lock = tomllib.loads((REPO_ROOT / "env" / "uv.lock").read_text(encoding="utf-8"))
    assert [p["version"] for p in lock["package"] if p.get("source") == {"virtual": "."}] == [VERSION]
    assert release.release_tag(VERSION) == "v0.9.0"


@pytest.mark.parametrize("version,tag", [("0.8.0", "v0.8.0"), ("0.8.1", "v0.8.1"), ("0.8.2", "v0.8.2"), ("0.9.0", "v0.9.0"),
                                         ("0.8.0+macos.1", "v0.8.0-macos.1")])
def test_an_archive_and_its_tag_never_carry_a_plus_sign(version, tag):
    """D16 (2026-11-20): GitHub rewrites ``+`` in asset names, so a version with build metadata is named after its tag."""
    assert release.release_tag(version) == tag


@pytest.mark.parametrize("source,ok", [
    (b'VERSION = "1.2.3"\n', "1.2.3"), (b'"""doc"""\nVERSION = "0.8.0+macos.1"\n', "0.8.0+macos.1"),
    (b'VERSION = "latest"\n', None), (b'VERSION = 3\n', None), (b"x = 1\n", None), (b"VERSION = (\n", None),
])
def test_the_committed_version_is_read_without_running_it(source, ok):
    if ok:
        assert release.committed_version(source) == ok
    else:
        with pytest.raises(release.ReleaseError):
            release.committed_version(source)


# --------------------------------------------------------------------------- #
# Nothing developer-side or runtime-side leaks
# --------------------------------------------------------------------------- #


LEAKY_PREFIXES = (
    ".venv/", ".git/", ".github/", ".claude/", ".codex/", ".ai/", "md-instructions/",
    "dist/", "test-logs/", "scripts/", "tests/", "env/.venv", "env/python/", "env/uv/", "env/cache/", "files/dev-tools/",
    "files/dev-work/", "files/releases/", "files/runtime-data/", "files/Cloned-Voice-Uploads/", "files/Archives/",
)
LEAKY_FRAGMENTS = (
    "__pycache__", ".pytest_cache", "settings.json", "cleanup-request", "cleanup-result",
    # the cleanup state's folder, never the application's own act/runtime/maintenance/ package (src/act, v0.9.0 P04-E)
    "cleanup-coordinator", "runtime-data/maintenance/", "UI-Prototype-Screenshots", "UI-Tool-Screenshots", "session.log",
    ".pyc", ".pyo", ".pyd", ".DS_Store", "Thumbs.db", "AGENTS.md", "AI-WORKSPACE.md", "CLAUDE.md",
    "runtime-data", ".venv-engines", "project-status", ".zip", ".whl",
)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_no_developer_or_runtime_state_leaks(archives, os_name):
    assert {m for m in names(archives[os_name]) if m.startswith("files/")} == {CONFIG_MEMBER}
    for member in names(archives[os_name]):
        assert not member.startswith(LEAKY_PREFIXES), member
        for fragment in LEAKY_FRAGMENTS:
            assert fragment not in member, member


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_a_repository_full_of_state_still_ships_nothing_extra(tmp_path, os_name):
    """The synthetic root commits every forbidden artifact outside src/act/ (the pre-move layout among them) and leaves
    more untracked inside it."""
    root = fake_repo(tmp_path / "repo")
    members = names(build(root, tmp_path / "dist", os_name))
    # Each canonical reference exactly once; the planted, committed pre-move and pre-v0.7.0 duplicates and MP3s never.
    assert sorted(m for m in members if m.lower().endswith((".wav", ".mp3"))) == sorted(REFERENCE_MEMBERS)
    assert [m for m in members if m.startswith("files/")] == [CONFIG_MEMBER]
    assert not any(m.startswith(LEGACY_REFERENCE_DIR) for m in members)
    assert not set(PRE_MOVE_LEFTOVERS) & set(members) and not set(FAKE_DEVELOPER_TOOLS) & set(members)
    for member in members:
        assert not member.startswith(LEAKY_PREFIXES), member
        for fragment in LEAKY_FRAGMENTS:
            assert fragment not in member, member
    assert members  # and it did package something


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_an_untracked_file_under_scripts_never_ships(tmp_path, os_name):
    """Only committed content ships (v0.6.6 Phase 11): a local helper or a stray ``.env`` in the packaged tree
    (``src/act/`` since v0.9.0 P04-E) stays behind, whatever its name, and does not stop the build either."""
    root = fake_repo(tmp_path / "repo")
    (root / "src" / "act" / "local-helper.py").write_text("x = 2\n", encoding="utf-8")
    (root / "src" / "act" / ".env").write_text("TOKEN=not-real\n", encoding="utf-8")
    members = names(build(root, tmp_path / "dist", os_name))
    assert "src/act/local-helper.py" not in members
    assert "src/act/.env" not in members
    assert FAKE_ENTRY in members and FAKE_MODULE in members
    assert run_main(root, tmp_path / "dist2") == 0


@pytest.mark.parametrize("junk", [
    "src/act/__pycache__/launcher.cpython-312.pyc", "src/act/stale.pyc", "src/act/native.pyd", "src/act/.DS_Store",
    "src/act/Thumbs.db", "src/act/tools/helper.exe", "src/act/tools/lib.dll", "src/act/vendor/nested.zip",
    "src/act/vendor/pkg-1.0-py3-none-any.whl", "src/act/x/.venv/pyvenv.cfg", "src/act/x/.venv-engines/kokoro/a.py",
    "src/act/x/.venv.replaced/a.py",
])
def test_a_committed_file_that_must_never_ship_stops_the_build(tmp_path, junk):
    """Committed environments, bytecode, binaries, nested archives and folder metadata are a mistake to fix in the
    commit, never something to drop silently."""
    root = fake_repo(tmp_path / "repo")
    commit_entry(root, "100644", junk)
    with pytest.raises(release.ReleaseError, match="never ships"):
        build(root, tmp_path / "dist", "Windows")


def test_the_real_archives_carry_no_untracked_file(archives):
    tracked = set(git(REPO_ROOT, "ls-tree", "-r", "--name-only", packaged_commit()).splitlines())
    for archive in archives.values():
        untracked = [m for m in names(archive) if m not in tracked]
        assert untracked == []


# --------------------------------------------------------------------------- #
# The GPL-3.0 text ships with every archive (v0.8.0 macOS Revision 1)
# --------------------------------------------------------------------------- #


def test_the_committed_license_is_the_canonical_gpl3_text_byte_for_byte():
    data = blob(REPO_ROOT, "LICENSE")
    assert hashlib.sha256(data).hexdigest() == GPL3_SHA256
    assert data == (REPO_ROOT / "LICENSE").read_bytes(), "pinned to LF, so the checkout holds the same bytes"
    assert b"\r" not in data, "the text ships with LF endings on every platform"
    assert data.startswith(b"                    GNU GENERAL PUBLIC LICENSE\n                       Version 3, 29 June 2007\n")
    assert data.rstrip().endswith(b"<https://www.gnu.org/licenses/why-not-lgpl.html>.")
    assert data.count(b"\n") == 674
    attributes = (REPO_ROOT / ".gitattributes").read_text(encoding="utf-8")
    assert "LICENSE text eol=lf" in attributes, "pinned to LF so no checkout can alter the shipped bytes"


def test_the_license_is_tracked_by_git():
    tracked = git(REPO_ROOT, "ls-files", "-z", "--", "LICENSE").split("\0")
    assert "LICENSE" in tracked, "an untracked LICENSE would not be a committed, auditable release input"


def test_the_packager_allowlist_names_the_license_the_base_project_and_no_other_root_file():
    assert release.ROOT_FILES == ("README.md", "LICENSE")
    assert release.CONFIG_FILE == CONFIG_MEMBER
    assert release.BASE_PROJECT_FILES == BASE_PROJECT_MEMBERS
    assert release.PROJECT_FILES == (*BASE_PROJECT_MEMBERS, *release.ENGINE_PROJECT_FILES)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_each_archive_carries_the_uv_provisioning_inputs_byte_for_byte(archives, os_name):
    """v0.8.2 Phase 4: without the project, its lock, the Python download pin and the uv runner a copy cannot build
    its environment. They ship as committed -- now the committed bytes exactly, whatever the checkout's line endings;
    no environment, cache, uv or interpreter ever does. v0.8.2 Phase 5A: the same for every engine's own uv project."""
    shipped = names(archives[os_name])
    with zipfile.ZipFile(archives[os_name]) as zf:
        for name in (*BASE_PROJECT_MEMBERS, "src/act/runtime/stage0/python-downloads.json",
                     "src/act/runtime/env/env_paths.py", "src/act/runtime/env/uv.py", "src/act/runtime/env/python.py",
                     *release.ENGINE_PROJECT_FILES):
            assert shipped.count(name) == 1, name
            assert zf.read(name) == blob(REPO_ROOT, name), name
    stage0 = {"Windows": ("src/act/runtime/stage0/bootstrap_host.ps1", "src/act/runtime/stage0/bootstrap_host_fallback.cmd"),
              "MacOS": ("src/act/runtime/stage0/bootstrap_host_macos.sh",)}[os_name]
    for name in stage0:
        assert name in shipped, name
    for name in shipped:
        parts = name.split("/")
        assert not ({".venv", ".venv-engines", "uvc", "uv"} & set(parts[:-1])), name
        assert not name.endswith((".exe", ".pyd", ".dll", ".dylib", ".so", ".tar.gz", ".whl")), name


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_each_archive_carries_the_complete_unmodified_license_at_its_root_once(archives, os_name):
    assert names(archives[os_name]).count("LICENSE") == 1
    with zipfile.ZipFile(archives[os_name]) as zf:
        data = zf.read("LICENSE")
        assert data == blob(REPO_ROOT, "LICENSE"), "the member is the committed file, byte for byte"
        assert hashlib.sha256(data).hexdigest() == GPL3_SHA256
        assert zf.getinfo("LICENSE").file_size == len(data) and zf.testzip() is None


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_license_is_not_executable_and_is_not_a_link(archives, os_name):
    with zipfile.ZipFile(archives[os_name]) as zf:
        mode = zf.getinfo("LICENSE").external_attr >> 16
    assert mode == 0o100644, oct(mode)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_license_does_not_displace_the_other_root_members(archives, os_name):
    assert {n for n in names(archives[os_name]) if "/" not in n} == ROOT_MEMBERS | {LAUNCHERS[os_name]}
    assert CONFIG_MEMBER in names(archives[os_name])


def test_the_readme_points_at_the_bundled_license_and_that_link_resolves():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "](LICENSE)" in readme
    assert (REPO_ROOT / "LICENSE").is_file()


def test_packaging_outside_a_git_checkout_is_refused(tmp_path):
    """Fail closed: without Git there is no commit to package."""
    root = tmp_path / "plain"
    (root / "src" / "act").mkdir(parents=True)
    (root / FAKE_ENTRY).write_text("x = 1\n", encoding="utf-8")
    for name in (*ROOT_MEMBERS, CONFIG_MEMBER, *LAUNCHERS.values()):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text("x\n", encoding="utf-8")
    with pytest.raises(release.ReleaseError, match="not a git checkout"):
        release.resolve_commit(root)
    dist = tmp_path / "dist"
    assert run_main(root, dist) != 0
    assert not dist.exists()


@pytest.mark.parametrize("edited", [
    "src/act/app/launcher.py", "README.md", CONFIG_MEMBER, "LICENSE", *BASE_PROJECT_MEMBERS,
    "env/projects/kokoro/uv.lock", "env/projects/omnivoice/pyproject.toml", ".gitattributes",
    "Setup_and_Run-audiobook-creation-tool.bat",
    "Setup_and_Run-audiobook-creation-tool.command",
] + sorted(REFERENCE_MEMBERS))
def test_the_release_build_refuses_uncommitted_changes(tmp_path, edited):
    """A candidate is a commit, never a dirty working tree: the build refuses and writes nothing."""
    root = fake_repo(tmp_path / "repo")
    (root / edited).write_text("edited, not committed\n", encoding="utf-8")
    dist = tmp_path / "dist"
    assert run_main(root, dist) != 0
    assert not dist.exists()


def test_a_staged_but_uncommitted_change_is_refused_too(tmp_path):
    root = fake_repo(tmp_path / "repo")
    (root / FAKE_MODULE).write_text("x = 3\n", encoding="utf-8")
    git(root, "add", FAKE_MODULE)
    assert run_main(root, tmp_path / "dist") != 0


def test_the_working_tree_never_reaches_an_archive(tmp_path):
    """Committed-tree identity: the bytes, modes and times of the working tree play no part. An edit the dirty check
    refuses at the candidate level is still never read by the archive writer itself."""
    root = fake_repo(tmp_path / "repo")
    launcher = root / FAKE_MODULE
    launcher.write_text("x = 'edited, not committed'\n", encoding="utf-8")
    os.utime(launcher, (1_000_000_000, 1_000_000_000))
    (root / "README.md").unlink()
    archive = build(root, tmp_path / "out", "Windows")
    with zipfile.ZipFile(archive) as zf:
        assert zf.read(FAKE_MODULE) == blob(root, FAKE_MODULE) == b"x = 1\n"
        assert zf.read("README.md") == blob(root, "README.md")
        assert {i.date_time for i in zf.infolist()} == {release.ZIP_DATE_TIME}
    assert run_main(root, tmp_path / "dist") != 0


# --------------------------------------------------------------------------- #
# config.toml ships byte for byte, whatever it says (v0.9.0 P01-C)
#
# v0.7.0 P03D refused a commit (and an archive) whose config.toml did not say ``[development] developer_mode = false``.
# Developer mode existed only for the Qwen3 transcript tools and went with them in v0.9.0 P01-C, so the three tests of
# that refusal were removed (``_refuse_developer_mode`` no longer exists). What stays: the archive carries the committed
# config.toml exactly, whatever it holds -- an old ``[development]`` section is not rewritten, dropped or refused. Since
# v0.9.0 P04-E that file is files/config/config.toml.
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("config_text", [
    '[project]\nname = "x"\n',
    '[project]\nname = "x"\n\n[development]\ndeveloper_mode = true\n',   # a stale local switch of an older version
    'this is [[ not toml\n',
], ids=["plain", "old-development-section", "not-toml"])
def test_the_committed_config_toml_ships_byte_for_byte(tmp_path, config_text):
    root = fake_repo(tmp_path / "repo", config_text=config_text)
    assert not hasattr(release, "_refuse_developer_mode")
    for os_name in OS_NAMES:
        archive = build(root, tmp_path / "out" / os_name, os_name)
        with zipfile.ZipFile(archive) as zf:
            assert zf.read(CONFIG_MEMBER) == blob(root, CONFIG_MEMBER) == config_text.encode("utf-8")
            assert "config.toml" not in zf.namelist()  # the fixture's pre-move root copy stays behind


def test_a_clean_checkout_builds_one_complete_candidate(tmp_path):
    root = fake_repo(tmp_path / "repo")
    (root / "src" / "act" / "local-helper.py").write_text("x = 2\n", encoding="utf-8")
    dist = tmp_path / "dist"
    assert run_main(root, dist) == 0
    folder = candidate_of(root, dist)
    assert sorted(p.name for p in (dist / release.CANDIDATES_DIRNAME).iterdir()) == [folder.name]
    assert sorted(os.listdir(folder)) == sorted([release.MANIFEST_NAME, *(fake_archive_name(n) for n in OS_NAMES)])
    assert "src/act/local-helper.py" not in names(folder / fake_archive_name("Windows"))
    manifest = release.verify_pair(folder)
    assert manifest["commit"] == git(root, "rev-parse", "HEAD").strip() and manifest["version"] == FAKE_VERSION
    assert manifest["tree"] == git(root, "rev-parse", "HEAD^{tree}").strip()
    for archive in manifest["archives"]:
        data = (folder / archive["name"]).read_bytes()
        assert archive["size"] == len(data) and archive["sha256"] == hashlib.sha256(data).hexdigest()
        assert archive["members"] == len(names(folder / archive["name"]))
    assert set(manifest["toolchain"]) == {"python", "zlib", "git", "platform", "machine"}
    assert manifest["zip"]["date_time"] == list(release.ZIP_DATE_TIME) and manifest["zip"]["level"] == 9


# --------------------------------------------------------------------------- #
# The launchers, byte for byte
# --------------------------------------------------------------------------- #


def test_the_windows_launcher_ships_with_crlf_line_endings(archives):
    """cmd.exe misparses labels and blocks in an LF-only batch file: the declared ``eol=crlf`` checkout form ships."""
    with zipfile.ZipFile(archives["Windows"]) as zf:
        data = zf.read(LAUNCHERS["Windows"])
        fallback = zf.read("src/act/runtime/stage0/bootstrap_host_fallback.cmd")
    for text in (data, fallback):
        assert text.count(b"\n") > 0
        assert text.count(b"\n") == text.count(b"\r\n")
    assert data == shipped_form(REPO_ROOT, LAUNCHERS["Windows"])
    assert data.replace(b"\r\n", b"\n") == blob(REPO_ROOT, LAUNCHERS["Windows"])


def test_the_macos_launcher_ships_lf_only_with_its_shebang(archives):
    """A stray CR breaks bash with 'bad interpreter' / 'command not found'."""
    with zipfile.ZipFile(archives["MacOS"]) as zf:
        data = zf.read(LAUNCHERS["MacOS"])
    assert data.startswith(b"#!/bin/bash\n")
    assert b"\r" not in data
    assert data == blob(REPO_ROOT, LAUNCHERS["MacOS"])


def test_the_macos_launcher_is_committed_executable():
    """A developer clone on a Mac double-clicks the committed file, not the zip."""
    stage = git(REPO_ROOT, "ls-files", "-s", "--", LAUNCHERS["MacOS"]).split()
    assert stage[0] == "100755", stage


def _working_bash():
    """A bash that actually runs. On Windows the first ``bash`` on PATH can be the WSL relay stub, which fails when no
    Linux distribution is installed; Git for Windows' own bash (beside git.exe) is preferred, so the result does not
    depend on which shell started the test run."""
    import shutil

    candidates = []
    git_exe = shutil.which("git")
    if git_exe:
        install = Path(git_exe).resolve().parent.parent
        candidates += [install / "bin" / "bash.exe", install / "usr" / "bin" / "bash.exe"]
    candidates.append(shutil.which("bash"))
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            try:
                if subprocess.run([str(candidate), "-c", "exit 0"], capture_output=True, timeout=30).returncode == 0:
                    return str(candidate)
            except (OSError, subprocess.TimeoutExpired):
                continue
    return None


def test_the_packaged_macos_launcher_parses_as_bash(tmp_path, archives):
    """``bash -n`` over the exact bytes a Mac user extracts (no execution)."""
    bash = _working_bash()
    if bash is None:
        pytest.skip("no working bash on this machine")
    with zipfile.ZipFile(archives["MacOS"]) as zf:
        extracted = Path(zf.extract(LAUNCHERS["MacOS"], tmp_path))
    result = subprocess.run([bash, "-n", extracted.as_posix()], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_the_translocation_help_names_the_folder_the_archive_extracts_to():
    """Finder extracts ``AudiobookTool-MacOS-vX.Y.Z.zip`` into a folder of that name."""
    text = (REPO_ROOT / LAUNCHERS["MacOS"]).read_text(encoding="utf-8")
    assert '"AudiobookTool-MacOS-v..."' in text
    assert '"audiobook-creation-tool" folder' not in text


@pytest.mark.parametrize("launch_rc,expected_rc,repairs", [(3, 0, True), (1, 1, False)])
def test_packaged_macos_launcher_routes_bootstrap_exit_code(
    tmp_path, archives, launch_rc, expected_rc, repairs
):
    """Execute the packaged shell; only bootstrap's rebuild code enters repair.

    Interpreter shims prevent installs or GUI launches. This exercises real Bash
    control flow, including the status of a failed command inside an ``if``.
    """
    bash = _working_bash()
    if bash is None:
        pytest.skip("no working bash on this machine")
    root = tmp_path / "app folder"
    with zipfile.ZipFile(archives["MacOS"]) as zf:
        zf.extractall(root)
    shim = (
        '#!/bin/bash\n'
        'printf "%s %s\\n" "$0" "$*" >> "$RC_CALLS"\n'
        'case "$*" in\n'
        '  *--launch-only*) exit "$RC_LAUNCH_EXIT" ;;\n'
        '  --version) echo "Python 3.12 shim" ;;\n'
        'esac\n'
        'exit 0\n'
    )
    # v0.8.x P1A (D1/D2): a repair runs on the app's own Python, which stage 0 proves first; a Python on PATH is never
    # used. Stage 0 has its own tests (test_bootstrap_host_macos.py); here it is a stand-in that reports it proved.
    # v0.8.2 Phase 4: the app's Python is uv's managed install, and stage 0 reports its path in --out-file.
    managed = "env/python/cpython-3.12.15-macos-aarch64-none/bin/python3.12"  # v0.9.0 P03-B
    # v0.9.0 P03-C: the launcher looks for the base environment at env/.venv (P03-D: this stand-in had stayed at the top).
    for relative in ("env/.venv/bin/python", managed, "shim-bin/python3.12"):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(shim, encoding="utf-8", newline="\n")
        path.chmod(0o755)
    # v0.9.0 P02-B-R2: the launcher runs only the pinned build, read from the BUILD stamp uv writes into its install
    # (native macOS checkpoint: without it the stand-in was, rightly, routed to repair before --launch-only).
    from act.runtime.env import uv as uv_runner

    (root / managed).parent.parent.joinpath("BUILD").write_text(uv_runner.PYTHON_BUILD, encoding="utf-8")
    stage0 = root / "src" / "act" / "runtime" / "stage0" / "bootstrap_host_macos.sh"
    stage0.write_text(
        '#!/bin/bash\nprintf "stage0 %s\\n" "$*" >> "$RC_CALLS"\n'
        'while [ $# -gt 0 ]; do\n'
        '  case "$1" in\n'
        f'    --out-file) mkdir -p "$(dirname "$2")"; printf "%s\\n" "$PWD/{managed}" > "$2"; shift 2 ;;\n'
        '    *) shift ;;\n'
        '  esac\n'
        'done\nexit 0\n', encoding="utf-8", newline="\n")
    calls = root / "calls.txt"
    env = dict(os.environ, RC_CALLS=calls.as_posix(), RC_LAUNCH_EXIT=str(launch_rc))
    # Use MSYS paths on Windows so a drive colon is not a PATH separator.
    def shell_path(path):
        value = Path(path).as_posix()
        if os.name == "nt":
            return "/" + value[0].lower() + value[2:]
        return value

    env["PATH"] = shell_path(root / "shim-bin") + ":" + shell_path(Path(bash).parent) + ":/usr/bin:/bin"
    result = subprocess.run(
        [bash, (root / LAUNCHERS["MacOS"]).as_posix()],
        input="x\n", capture_output=True, text=True, env=env, timeout=30,
    )
    assert result.returncode == expected_rc, result.stdout + result.stderr
    recorded = calls.read_text(encoding="utf-8").splitlines()
    assert recorded[0].endswith("--launch-only")
    assert any("--repair-venv" in call for call in recorded) is repairs
    assert all(managed in call for call in recorded if "--repair-venv" in call)
    assert any(call.startswith("stage0 ") and "--out-file" in call for call in recorded) is repairs
    assert not any("shim-bin" in call for call in recorded), "a Python on PATH is never used"
    assert not any("close_terminal.py" in call for call in recorded)


def test_the_launcher_line_endings_are_pinned_by_gitattributes():
    rules = (REPO_ROOT / ".gitattributes").read_text(encoding="utf-8").splitlines()
    assert "*.command text eol=lf" in rules
    assert "*.bat text eol=crlf" in rules
    assert set(release.CRLF_ATTRIBUTE_LINES) <= set(rules)


def test_the_packager_s_crlf_rule_is_exactly_the_committed_attributes(archives):
    """Every packaged path Git checks out with CRLF is a ``.bat``/``.cmd``, and every one of those is; any other
    member keeps the committed blob's bytes."""
    members = sorted(set(names(archives["Windows"])) | set(names(archives["MacOS"])))
    out = subprocess.run(["git", "-C", str(REPO_ROOT), "check-attr", "-z", "eol", "--stdin"],
                         input="\0".join(members).encode("utf-8") + b"\0",
                         capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    triples = [out[i:i + 3] for i in range(0, len(out) - 1, 3)]
    crlf = {path for path, attr, value in triples if attr == "eol" and value == "crlf"}
    assert crlf == {m for m in members if m.lower().endswith(release.CRLF_SUFFIXES)} and crlf
    with zipfile.ZipFile(archives["Windows"]) as zf:
        for name in zf.namelist():
            if name not in crlf:
                assert zf.read(name) == blob(REPO_ROOT, name), name


@pytest.mark.parametrize("line", release.CRLF_ATTRIBUTE_LINES)
def test_a_commit_whose_attributes_drop_the_crlf_rule_is_refused(tmp_path, line):
    root = fake_repo(tmp_path / "repo")
    attributes = (root / ".gitattributes").read_text(encoding="utf-8").replace(line + "\n", "")
    (root / ".gitattributes").write_text(attributes, encoding="utf-8")
    git(root, "commit", "-qam", "drop a line-ending rule")
    with pytest.raises(release.ReleaseError, match="gitattributes"):
        build(root, tmp_path / "dist", "Windows")


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_maintenance_state_can_never_be_packaged(archives, os_name):
    """Cleanup state lives under ``files/runtime-data/``, which is out of scope."""
    from act.runtime.maintenance import cleanup_state

    assert cleanup_state.STATE_DIR_PARTS[0] == "files"
    members = names(archives[os_name])
    assert {member for member in members if member.startswith("files/")} == {CONFIG_MEMBER}
    for filename in cleanup_state.STATE_FILENAMES:
        assert not any(member.endswith(filename) for member in members), filename


# --------------------------------------------------------------------------- #
# Extraction safety
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_no_member_is_absolute_traversing_or_duplicated(archives, os_name):
    members = names(archives[os_name])
    assert len(members) == len(set(members)), "duplicate member"
    assert len({m.casefold() for m in members}) == len(members), "duplicate once extracted on NTFS/APFS"
    key = lambda path: unicodedata.normalize("NFC", path).casefold()  # noqa: E731
    spellings: dict[str, set] = {}
    for member in members:
        parts = member.split("/")
        for depth in range(1, len(parts)):
            spellings.setdefault(key("/".join(parts[:depth])), set()).add("/".join(parts[:depth]))
    assert all(len(s) == 1 for s in spellings.values()), "one folder spelled two ways"
    assert not {key(m) for m in members} & set(spellings), "a file where another member needs a folder"
    for member in members:
        assert not member.startswith("/"), member
        assert "\\" not in member, member
        assert ":" not in member, member
        assert ".." not in Path(member).parts, member
        assert not Path(member).is_absolute(), member


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_every_member_extracts_inside_the_extraction_root(tmp_path, archives, os_name):
    target = tmp_path / "extract"
    target.mkdir()
    root = target.resolve()
    with zipfile.ZipFile(archives[os_name]) as zf:
        for info in zf.infolist():
            assert not info.is_dir()
            destination = (root / info.filename).resolve()
            assert destination == root or root in destination.parents, info.filename
        zf.extractall(target)
    assert (target / CONFIG_MEMBER).read_bytes() == blob(REPO_ROOT, CONFIG_MEMBER)
    assert (target / "src" / "act" / "__main__.py").is_file()


@pytest.mark.parametrize("name", [
    "", "/abs.py", "scripts/../escape.py", "scripts/./x.py", "scripts//x.py", "scripts\\x.py", "C:/x.py",
    "scripts/a:stream.py", "scripts/con.py", "scripts/NUL", "scripts/lpt1.txt", "scripts/trailing.", "scripts/space ",
    "scripts/q?.py", "scripts/tab\tname.py", "scripts/x\x7f.py",
])
def test_an_unsafe_or_unsupported_member_name_is_refused(name):
    with pytest.raises(release.ReleaseError):
        release.check_member_name(name)


@pytest.mark.parametrize("name", ["src/act/a.py", "src/act/resources/voices/omnivoice/OmniVoice - Male 1.wav",
                                  "src/act/features/tts/speech/data/units.json", "src/act/x.y/äb.py",
                                  "files/config/config.toml", "Setup_and_Run-x.command"])
def test_an_ordinary_member_name_is_accepted(name):
    release.check_member_name(name)


@pytest.mark.parametrize("mode,why", [("120000", "symbolic link"), ("160000", "submodule")])
def test_a_link_or_submodule_in_the_commit_is_refused(tmp_path, mode, why):
    root = fake_repo(tmp_path / "repo")
    commit_entry(root, mode, "src/act/core/linked.py", b"../../../README.md")
    with pytest.raises(release.ReleaseError, match=why):
        build(root, tmp_path / "dist", "MacOS")


def test_two_committed_names_that_collide_once_extracted_are_refused(tmp_path):
    """NTFS and APFS are case-insensitive: ``Notes.py`` and ``notes.py`` would be one file, the second winning."""
    root = fake_repo(tmp_path / "repo")
    commit_entry(root, "100644", "src/act/Notes.py", b"a = 1\n")
    commit_entry(root, "100644", "src/act/notes.py", b"a = 2\n")
    with pytest.raises(release.ReleaseError, match="same file once extracted"):
        build(root, tmp_path / "dist", "Windows")


def commit_entries(root: Path, names) -> None:
    """Commit index entries spelled exactly as given: Git's case folding and its macOS Unicode precomposition are
    off, so names a case-insensitive or normalising working tree cannot hold side by side reach the commit unchanged."""
    oid = subprocess.run(["git", "-C", str(root), "hash-object", "-w", "--stdin"], input=b"x = 1\n",
                         capture_output=True, check=True).stdout.decode("ascii").strip()
    info = "".join(f"100644 {oid}\t{name}\n" for name in names).encode("utf-8")
    subprocess.run(["git", "-C", str(root), "-c", "core.ignorecase=false", "-c", "core.precomposeunicode=false",
                    "update-index", "--add", "--index-info"], input=info, capture_output=True, check=True)
    git(root, "commit", "-q", "-m", "add colliding names")
    committed = {name for _, _, _, name in release._tree_entries(root, release.resolve_commit(root), ["src/act"])}
    assert set(names) <= committed, "the fixture must commit every spelling as given"


#: Planning review finding B (v0.8.2 Phase 7, confirmed on macOS): a file and a folder that APFS and NTFS see as one
#: name. The unfixed packager wrote such an archive; ditto and unzip then failed and the module was never extracted.
FILE_AND_FOLDER = {
    "case-file-first": ("src/act/Example", "src/act/example/module.py"),
    "case-folder-first": ("src/act/example", "src/act/Example/module.py"),
    "nfc-file-nfd-folder": ("src/act/café", "src/act/café/module.py"),
    "nfd-file-nfc-folder": ("src/act/café", "src/act/café/module.py"),
}


@pytest.mark.parametrize("names", FILE_AND_FOLDER.values(), ids=FILE_AND_FOLDER)
def test_a_file_and_a_folder_that_collide_once_extracted_are_refused(tmp_path, names):
    root = fake_repo(tmp_path / "repo")
    commit_entries(root, names)
    with pytest.raises(release.ReleaseError, match="collide once extracted"):
        build(root, tmp_path / "dist", "MacOS")


#: One folder spelled two ways: one folder on APFS and NTFS, two on a case-sensitive disk, so the same archive would
#: extract to different trees there (and an import would depend on the disk).
TWO_SPELLINGS = {
    "case": ("src/act/Tools/a.py", "src/act/tools/b.py"),
    "unicode": ("src/act/café/a.py", "src/act/café/b.py"),
    "nested": ("src/act/features/Data/a.py", "src/act/features/data/b.py"),
}


@pytest.mark.parametrize("names", TWO_SPELLINGS.values(), ids=TWO_SPELLINGS)
def test_two_spellings_of_one_folder_are_refused(tmp_path, names):
    root = fake_repo(tmp_path / "repo")
    commit_entries(root, names)
    with pytest.raises(release.ReleaseError, match="collide once extracted"):
        build(root, tmp_path / "dist", "Windows")


def test_two_unicode_spellings_of_one_file_are_refused(tmp_path):
    root = fake_repo(tmp_path / "repo")
    commit_entries(root, ("src/act/café.py", "src/act/café.py"))
    with pytest.raises(release.ReleaseError, match="same file once extracted"):
        build(root, tmp_path / "dist", "MacOS")


def test_names_that_only_look_alike_are_accepted(tmp_path):
    """Only whole path components are compared: a longer name, a shared spelling and a name that is a text prefix of a
    folder are all ordinary."""
    root = fake_repo(tmp_path / "repo")
    names = ("src/act/Example.py", "src/act/example/module.py", "src/act/example/other.py", "src/act/exam",
             "src/act/exampled/x.py")
    commit_entries(root, names)
    assert set(names) <= set(zipfile.ZipFile(build(root, tmp_path / "dist", "MacOS")).namelist())


def test_a_traversing_or_reserved_committed_name_never_reaches_an_archive(tmp_path):
    """Git itself refuses ``..`` in an index entry; a reserved Windows name it can hold is refused by the packager."""
    root = fake_repo(tmp_path / "repo")
    with pytest.raises(subprocess.CalledProcessError):
        commit_entry(root, "100644", "src/act/../escape.py")
    try:
        commit_entry(root, "100644", "src/act/aux.py")
    except subprocess.CalledProcessError:
        accepted = False  # Git for Windows refuses the name itself (core.protectNTFS): it can never be committed here
    else:
        accepted = True
    if accepted:
        with pytest.raises(release.ReleaseError, match="reserved Windows name"):
            build(root, tmp_path / "dist", "Windows")
    assert git(root, "ls-files", "--", "src/act/aux.py").strip() == ("src/act/aux.py" if accepted else "")


# --------------------------------------------------------------------------- #
# Determinism: one commit, the same bytes
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_two_builds_of_the_same_commit_are_byte_identical(tmp_path, os_name):
    first = build(REPO_ROOT, tmp_path / "one", os_name)
    second = build(REPO_ROOT, tmp_path / "two", os_name)
    assert first.read_bytes() == second.read_bytes()


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_member_order_timestamps_permissions_and_encoding_are_fixed(archives, os_name):
    executable = set(git(REPO_ROOT, "ls-tree", "-r", packaged_commit(), "--", release.PACKAGED_TREE).splitlines())
    executable = {line.split("\t", 1)[1] for line in executable if line.startswith("100755 ")}
    with zipfile.ZipFile(archives[os_name]) as zf:
        infos = zf.infolist()
        assert zf.comment == b""
    assert [i.filename for i in infos] == [*release.ROOT_FILES, release.CONFIG_FILE, *release.PROJECT_FILES,
                                          LAUNCHERS[os_name], *committed_tree(REPO_ROOT)]
    for info in infos:
        assert info.date_time == release.ZIP_DATE_TIME == (1980, 2, 1, 0, 0, 0), info.filename
        assert info.create_system == 3 and info.compress_type == zipfile.ZIP_DEFLATED, info.filename
        assert info.extra == b"" and not info.is_dir() and info.flag_bits & 0x08 == 0, info.filename
        assert info.flag_bits & 0x800 == (0 if info.filename.isascii() else 0x800), info.filename
        expected = 0o100755 if info.filename == LAUNCHERS[os_name] or info.filename in executable else 0o100644
        assert info.external_attr >> 16 == expected, info.filename
    assert "src/act/runtime/stage0/bootstrap_host_macos.sh" in executable


def test_a_crlf_checkout_and_an_lf_checkout_package_the_same_bytes(tmp_path):
    """The working tree's line endings no longer matter: two clones of one commit, one converting to CRLF and one
    keeping LF, build byte-identical archives and identical candidate manifests."""
    origin = fake_repo(tmp_path / "origin")
    crlf, lf = tmp_path / "crlf", tmp_path / "lf"
    subprocess.run(["git", "clone", "-q", "-c", "core.autocrlf=true", str(origin), str(crlf)], check=True)
    subprocess.run(["git", "clone", "-q", "-c", "core.autocrlf=false", "-c", "core.eol=lf", str(origin), str(lf)],
                   check=True)
    assert (crlf / FAKE_MODULE).read_bytes() == b"x = 1\r\n"  # the scenario is real
    assert (lf / FAKE_MODULE).read_bytes() == b"x = 1\n"
    for os_name in OS_NAMES:
        a, b = build(crlf, tmp_path / "a", os_name), build(lf, tmp_path / "b", os_name)
        assert a.read_bytes() == b.read_bytes(), os_name
    with zipfile.ZipFile(tmp_path / "a" / fake_archive_name("Windows")) as zf:
        assert zf.read(FAKE_MODULE) == b"x = 1\n"
        assert zf.read(LAUNCHERS["Windows"]) == b"@echo off\r\nrem launcher\r\n"
        assert zf.read("src/act/runtime/stage0/fallback.cmd") == b"@echo off\r\nrem stage0\r\n"
    assert run_main(crlf, tmp_path / "dist-crlf") == 0 and run_main(lf, tmp_path / "dist-lf") == 0
    ma = release.read_manifest(candidate_of(crlf, tmp_path / "dist-crlf"))
    mb = release.read_manifest(candidate_of(lf, tmp_path / "dist-lf"))
    assert ma["archives"] == mb["archives"] and ma["commit"] == mb["commit"]


def test_a_documentation_only_commit_packages_the_same_bytes(tmp_path):
    """Fixed timestamps, not the commit's: a commit that changes nothing packaged gives the same archives."""
    root = fake_repo(tmp_path / "repo")
    first = build(root, tmp_path / "one", "Windows").read_bytes()
    (root / "md-instructions" / "Handoff.md").write_text("later notes\n", encoding="utf-8")
    git(root, "commit", "-qam", "notes only")
    assert build(root, tmp_path / "two", "Windows").read_bytes() == first


def test_the_packager_is_never_imported_by_the_application():
    """Nothing the launcher can reach may pull in the build helper."""
    offenders = []
    for path in application_python_files(REPO_ROOT / "src"):
        if path.name == "release.py":
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name.split(".")[-1] == "release" for alias in node.names):
                    offenders.append(path)
            elif isinstance(node, ast.ImportFrom):
                if (node.module or "").split(".")[-1] == "release":
                    offenders.append(path)
                elif any(alias.name == "release" for alias in node.names):
                    offenders.append(path)
    assert offenders == []


def test_the_packager_imports_nothing_from_the_application():
    """Legacy selection uses only the active version, environment paths and engine registry at module level; since
    v0.9.0 P04-E3 the application's clone-reference authority is imported too, but only inside ``_reference_authority``
    (when a commit's list is judged), so importing the packager still loads nothing else of the application."""
    import sys
    tree = ast.parse(Path(release.__file__).read_bytes())
    top = {node.module for node in tree.body if isinstance(node, ast.ImportFrom) and node.module}
    top.update(alias.name for node in tree.body if isinstance(node, ast.Import) for alias in node.names)
    assert {name for name in top if name.split(".")[0] not in sys.stdlib_module_names} == {
        "act.core.version", "act.runtime.env", "act.runtime"
    }
    bindings = {alias.name for node in tree.body if isinstance(node, ast.ImportFrom)
                and node.module in {"act.core.version", "act.runtime.env", "act.runtime"} for alias in node.names}
    assert bindings == {"VERSION", "env_paths", "engines"}
    authority = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "_reference_authority")
    lazy = {(node.module, alias.name) for node in ast.walk(authority) if isinstance(node, ast.ImportFrom)
            for alias in node.names}
    assert lazy == {("act.features.tts", "voices"), ("act.features.tts.engines", "clone_references"),
                    ("act.features.tts.engines.omnivoice", "runtime")}
    elsewhere = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module} - top
    assert {name for name in elsewhere if name.startswith("act")} == {module for module, _ in lazy}
    assert sorted(f"{m}.{n}".replace(".", "/") + ".py" for m, n in lazy) == sorted(
        f"{name.removeprefix('src/')}" for name in release.REFERENCE_AUTHORITY), "the authority is exactly what is compared"


def test_building_is_not_part_of_application_startup():
    """The launcher never builds, and the packager only runs as ``__main__``."""
    launcher = (REPO_ROOT / "src/act/app/launcher.py").read_text(encoding="utf-8")
    # v0.8.2 Phase 8: judged by what the launcher imports, not by a word -- its teardown calls the local-engine
    # host's ``release`` (a worker's orderly end), which has nothing to do with the packager.
    imported = set()
    for node in ast.walk(ast.parse(launcher)):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            imported.update(f"{node.module}.{alias.name}" if node.module else alias.name for alias in node.names)
            imported.add(node.module or "")
    assert not [name for name in imported if name.split(".")[-1] in ("release", "zipfile")], imported
    assert "zipfile" not in launcher and "scripts.shared.release" not in launcher and "dev-tools" not in launcher
    source = RELEASE_SOURCE.read_text(encoding="utf-8")
    assert source.rstrip().endswith("raise SystemExit(main())")
    assert '__name__ == "__main__"' in source


# --------------------------------------------------------------------------- #
# Candidates: complete or absent, never replaced (v0.6.7 ACT67-AUD-001; v0.8.2 Phase 7)
# --------------------------------------------------------------------------- #


def historical_dist(dist: Path) -> dict:
    """A dist/ as the maintainer's holds: older published archives and the stale SHA256SUMS.txt."""
    dist.mkdir(parents=True, exist_ok=True)
    files = {"AudiobookTool-Windows-v0.8.1.zip": b"published 0.8.1 windows",
             "AudiobookTool-MacOS-v0.8.1.zip": b"published 0.8.1 macos",
             "SHA256SUMS.txt": b"0000  AudiobookTool-Windows-v0.6.6.zip\n"}
    for name, data in files.items():
        (dist / name).write_bytes(data)
    return files


def assert_historical_intact(dist: Path, files: dict) -> None:
    for name, data in files.items():
        assert (dist / name).read_bytes() == data, name


def test_an_existing_candidate_of_the_same_commit_is_never_replaced(tmp_path):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    occupant = candidate_of(root, dist)
    occupant.mkdir(parents=True)
    (occupant / "keep.txt").write_text("keep", encoding="utf-8")
    assert run_main(root, dist) != 0
    assert os.listdir(occupant) == ["keep.txt"] and (occupant / "keep.txt").read_text(encoding="utf-8") == "keep"
    assert_no_building_left(dist)


@pytest.mark.parametrize("failing", OS_NAMES)
def test_a_failure_while_building_either_archive_leaves_no_candidate(tmp_path, monkeypatch, failing):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    history = historical_dist(dist)
    real = release.write_archive

    def dying(path, members):
        if failing in path.name:
            path.write_bytes(b"PK partial")
            raise OSError("simulated: disk full while writing")
        return real(path, members)

    monkeypatch.setattr(release, "write_archive", dying)
    with pytest.raises(OSError, match="disk full"):
        run_main(root, dist)
    assert os.listdir(dist / release.CANDIDATES_DIRNAME) == []
    assert_historical_intact(dist, history)


def test_a_keyboard_interrupt_mid_build_leaves_no_candidate_and_no_building_folder(tmp_path, monkeypatch):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    history = historical_dist(dist)

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(release, "validate_archive", interrupted)
    with pytest.raises(KeyboardInterrupt):
        run_main(root, dist)
    assert os.listdir(dist / release.CANDIDATES_DIRNAME) == []
    assert_historical_intact(dist, history)


def test_a_truncated_archive_fails_validation_and_leaves_no_candidate(tmp_path, monkeypatch):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    real = release.write_archive

    def truncating(path, members):
        real(path, members)
        path.write_bytes(path.read_bytes()[:-200])

    monkeypatch.setattr(release, "write_archive", truncating)
    assert run_main(root, dist) != 0
    assert os.listdir(dist / release.CANDIDATES_DIRNAME) == []


#: What someone else may put at a publication's destination name between the check and the rename. A POSIX folder
#: rename silently replaces an EMPTY folder (planning review finding A, v0.8.2 Phase 7, confirmed on macOS).
OCCUPANTS = ("folder", "empty-folder", "file", *(("dangling-link",) if os.name != "nt" else ()))


def make_occupant(path: Path, kind: str) -> tuple:
    if kind == "folder":
        path.mkdir()
        (path / "theirs.txt").write_text("written by someone else", encoding="utf-8")
    elif kind == "empty-folder":
        path.mkdir()
    elif kind == "file":
        path.write_bytes(b"someone else's file")
    else:
        os.symlink(path.parent / "nowhere", path)
    return occupant_state(path)


def occupant_state(path: Path) -> tuple:
    """Which object holds the name and what it holds: the same inode and contents mean it was never replaced."""
    st = os.lstat(path)
    if os.path.islink(path):
        return st.st_ino, "link", os.readlink(path)
    if path.is_dir():
        return st.st_ino, "folder", sorted(os.listdir(path))
    return st.st_ino, "file", path.read_bytes()


@pytest.mark.parametrize("occupant", OCCUPANTS)
def test_a_candidate_appearing_during_the_build_is_left_untouched(tmp_path, monkeypatch, capsys, occupant):
    """It appears after the existence check, while the archives are written: it is kept exactly (even an empty
    folder), no candidate is made and no building folder is left."""
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    real = release.build_archives
    racer = candidate_of(root, dist)
    state = {}

    def racing(*args, **kwargs):
        facts = real(*args, **kwargs)
        state["before"] = make_occupant(racer, occupant)
        return facts

    monkeypatch.setattr(release, "build_archives", racing)
    assert run_main(root, dist) != 0
    assert "without replacing anything" in capsys.readouterr().out
    assert occupant_state(racer) == state["before"]
    assert os.listdir(dist / release.CANDIDATES_DIRNAME) == [racer.name]


@pytest.mark.parametrize("occupant", OCCUPANTS)
def test_the_publishing_rename_never_replaces_anything(tmp_path, occupant):
    """The one rename that publishes a candidate or a release refuses every existing destination and changes
    neither side; a plain folder rename would have replaced the empty folder."""
    source = tmp_path / "staged"
    source.mkdir()
    (source / "pair.zip").write_bytes(b"qualified")
    target = tmp_path / "published"
    before = make_occupant(target, occupant)
    with pytest.raises(OSError):
        release.rename_no_replace(source, target)
    assert occupant_state(target) == before
    assert os.listdir(source) == ["pair.zip"] and (source / "pair.zip").read_bytes() == b"qualified"


def test_the_publishing_rename_moves_the_whole_folder_to_a_free_name(tmp_path):
    source = tmp_path / "staged"
    source.mkdir()
    (source / "pair.zip").write_bytes(b"qualified")
    inode = os.stat(source).st_ino
    release.rename_no_replace(source, tmp_path / "published")
    assert not source.exists() and os.stat(tmp_path / "published").st_ino == inode
    assert (tmp_path / "published" / "pair.zip").read_bytes() == b"qualified"


def test_without_a_known_exclusive_rename_publication_is_refused(tmp_path, monkeypatch):
    """Windows and macOS are the supported platforms; elsewhere no rename that refuses an existing folder is relied
    on, so the step is refused rather than risking a replacement, and nothing moves."""
    source = tmp_path / "staged"
    source.mkdir()
    with monkeypatch.context() as patch:
        patch.setattr(release.sys, "platform", "linux")
        with pytest.raises(OSError, match="refuses an existing"):
            release.rename_no_replace(source, tmp_path / "published")
    assert source.is_dir() and not os.path.lexists(tmp_path / "published")


INTERRUPTED_BUILD = r"""
import sys, time
from pathlib import Path
sys.path.insert(0, sys.argv[1])
import release
root, dist, marker = map(Path, sys.argv[2:5])
real = release.write_archive
def slow(path, members):
    real(path, members)
    marker.write_text(path.name, encoding="utf-8")
    time.sleep(120)
release.write_archive = slow
release.build_candidate(root, dist)
"""


def test_an_interrupted_build_leaves_only_a_building_folder_that_is_never_a_candidate(tmp_path):
    """A build killed outright (no exception handler runs) after its first archive leaves a ``.building-*`` folder
    without a manifest: no candidate exists, ``promote`` refuses it, and the next build ignores it and succeeds."""
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    history = historical_dist(dist)
    marker = tmp_path / "first-archive-written"
    child = subprocess.Popen([sys.executable, "-c", INTERRUPTED_BUILD, str(RELEASE_SOURCE.parent), str(root), str(dist),
                              str(marker)], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    try:
        deadline = time.monotonic() + 60
        while not marker.exists() and child.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        assert marker.exists(), child.stderr.read().decode("utf-8", "replace") if child.poll() is not None else "timeout"
    finally:
        child.kill()
        child.wait(timeout=30)
        child.stderr.close()
    leftovers = os.listdir(dist / release.CANDIDATES_DIRNAME)
    assert len(leftovers) == 1 and leftovers[0].startswith(release.BUILDING_PREFIX)
    building = dist / release.CANDIDATES_DIRNAME / leftovers[0]
    assert release.MANIFEST_NAME not in os.listdir(building)
    with pytest.raises(release.ReleaseError, match="not a candidate folder"):
        release.promote(building, dist)
    assert run_main(root, dist) == 0
    assert sorted(os.listdir(dist / release.CANDIDATES_DIRNAME)) == sorted([leftovers[0], candidate_of(root, dist).name])
    assert_historical_intact(dist, history)


# --------------------------------------------------------------------------- #
# Promotion: the exact qualified pair, all or nothing, never replacing anything
# --------------------------------------------------------------------------- #


def built_candidate(tmp_path) -> tuple[Path, Path, Path, dict]:
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    history = historical_dist(dist)
    assert run_main(root, dist) == 0
    return root, dist, candidate_of(root, dist), history


def snapshot(folder: Path) -> dict:
    return {name: sha(folder / name) for name in os.listdir(folder)}


def test_promotion_publishes_exactly_the_qualified_pair(tmp_path):
    root, dist, candidate, history = built_candidate(tmp_path)
    qualified = snapshot(candidate)
    commit = git(root, "rev-parse", "HEAD").strip()
    published = release.promote(candidate, dist, expect_commit=commit)
    assert published == dist / release.release_dir_name(FAKE_VERSION) == dist / "AudiobookTool-v9.9.9"
    assert snapshot(published) == qualified and not candidate.exists()
    assert release.verify_pair(published, commit)["commit"] == commit
    assert_historical_intact(dist, history)
    assert not (dist / fake_archive_name("Windows")).exists(), "published as one folder, never loose files"


def test_promotion_through_the_command_line(tmp_path, capsys):
    root, dist, candidate, history = built_candidate(tmp_path)
    commit = git(root, "rev-parse", "HEAD").strip()
    assert release.main(["promote", str(candidate), "--dist", str(dist), "--commit", commit]) == 0
    assert (dist / release.release_dir_name(FAKE_VERSION)).is_dir()
    assert release.main(["promote", str(candidate), "--dist", str(dist)]) == 1  # gone: nothing to promote twice


@pytest.mark.parametrize("occupant", ["folder", "Windows", "MacOS"])
def test_promotion_never_replaces_an_existing_same_version_artifact(tmp_path, occupant):
    root, dist, candidate, history = built_candidate(tmp_path)
    qualified = snapshot(candidate)
    if occupant == "folder":
        target = dist / release.release_dir_name(FAKE_VERSION)
        target.mkdir()
        (target / "theirs.txt").write_text("published earlier", encoding="utf-8")
    else:
        target = dist / fake_archive_name(occupant)
        target.write_bytes(b"published earlier")
    with pytest.raises(release.ReleaseError, match="never replaced"):
        release.promote(candidate, dist)
    assert snapshot(candidate) == qualified
    if occupant == "folder":
        assert os.listdir(target) == ["theirs.txt"]
    else:
        assert target.read_bytes() == b"published earlier"
    assert_historical_intact(dist, history)


@pytest.mark.parametrize("tamper", ["byte", "extra", "missing", "manifest", "manifest-hash", "renamed"])
def test_the_staged_pair_s_identities_are_checked_before_promotion(tmp_path, tamper):
    root, dist, candidate, history = built_candidate(tmp_path)
    windows = candidate / fake_archive_name("Windows")
    if tamper == "byte":
        windows.write_bytes(windows.read_bytes() + b"\0")
    elif tamper == "extra":
        (candidate / "notes.txt").write_text("not part of the pair", encoding="utf-8")
    elif tamper == "missing":
        windows.unlink()
    elif tamper == "manifest":
        (candidate / release.MANIFEST_NAME).write_text("{not json", encoding="utf-8")
    elif tamper == "manifest-hash":
        manifest = json.loads((candidate / release.MANIFEST_NAME).read_text(encoding="utf-8"))
        manifest["archives"][0]["sha256"] = "0" * 64
        (candidate / release.MANIFEST_NAME).write_text(json.dumps(manifest), encoding="utf-8")
    else:
        renamed = candidate.with_name(candidate.name + "-copy")
        os.rename(candidate, renamed)
        candidate = renamed
    before = snapshot(candidate)
    with pytest.raises(release.ReleaseError):
        release.promote(candidate, dist)
    assert snapshot(candidate) == before, "a refused promotion changes nothing, the stray file included"
    assert not (dist / release.release_dir_name(FAKE_VERSION)).exists()


def test_promotion_refuses_a_candidate_built_from_another_commit(tmp_path):
    root, dist, candidate, history = built_candidate(tmp_path)
    with pytest.raises(release.ReleaseError, match="not the expected"):
        release.promote(candidate, dist, expect_commit="0" * 40)
    assert candidate.is_dir()


def test_promotion_refuses_anything_outside_the_candidates_folder(tmp_path):
    root, dist, candidate, history = built_candidate(tmp_path)
    stray = tmp_path / "elsewhere"
    os.rename(candidate, stray)
    with pytest.raises(release.ReleaseError, match="not a candidate folder"):
        release.promote(stray, dist)
    assert stray.is_dir()


def test_an_interrupted_promotion_is_recoverable(tmp_path, monkeypatch):
    """The rename is the whole publication: interrupted before it, the candidate is still complete and nothing is
    published; promoting again finishes. (After it, the pair is published; there is no state in between.)"""
    root, dist, candidate, history = built_candidate(tmp_path)
    qualified = snapshot(candidate)

    def interrupted(src, dst):
        raise KeyboardInterrupt

    with monkeypatch.context() as patch:
        patch.setattr(release, "rename_no_replace", interrupted)
        with pytest.raises(KeyboardInterrupt):
            release.promote(candidate, dist)
    assert snapshot(candidate) == qualified and release.verify_pair(candidate)
    assert not (dist / release.release_dir_name(FAKE_VERSION)).exists()
    published = release.promote(candidate, dist)
    assert snapshot(published) == qualified
    assert_historical_intact(dist, history)


@pytest.mark.parametrize("occupant", OCCUPANTS)
def test_a_destination_created_during_promotion_is_never_overwritten(tmp_path, monkeypatch, occupant):
    """Every check passed, then someone else's release folder -- even an empty one -- or a file of that name appeared
    just before the rename: it is kept exactly and the candidate is unchanged. (One that appears before the checks is
    refused by the occupancy check instead.)"""
    root, dist, candidate, history = built_candidate(tmp_path)
    qualified = snapshot(candidate)
    real = release.rename_no_replace
    target = dist / release.release_dir_name(FAKE_VERSION)
    state = {}

    def racing(src, dst):
        state["before"] = make_occupant(target, occupant)
        return real(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(release, "rename_no_replace", racing)
        with pytest.raises(release.ReleaseError, match="without replacing anything"):
            release.promote(candidate, dist)
    assert occupant_state(target) == state["before"]
    assert snapshot(candidate) == qualified
    assert_historical_intact(dist, history)


def test_an_unrelated_file_appearing_in_the_pair_during_promotion_is_reported_never_deleted(tmp_path, monkeypatch):
    root, dist, candidate, history = built_candidate(tmp_path)
    real = release.verify_pair
    calls = []

    def intruding(folder, expect_commit=None):
        result = real(folder, expect_commit)
        if not calls:
            (candidate / "intruder.txt").write_text("someone else's", encoding="utf-8")
        calls.append(folder)
        return result

    monkeypatch.setattr(release, "verify_pair", intruding)
    with pytest.raises(release.ReleaseError, match="was published but no longer checks out"):
        release.promote(candidate, dist)
    published = dist / release.release_dir_name(FAKE_VERSION)
    assert (published / "intruder.txt").read_text(encoding="utf-8") == "someone else's"


def test_the_stale_sha256sums_and_every_historical_archive_are_never_touched(tmp_path):
    root, dist, candidate, history = built_candidate(tmp_path)
    release.promote(candidate, dist)
    assert_historical_intact(dist, history)
    assert sorted(os.listdir(dist)) == sorted([*history, release.CANDIDATES_DIRNAME,
                                               release.release_dir_name(FAKE_VERSION)])


# --------------------------------------------------------------------------- #
# Inside routine verification (v0.9.0 P04-E3; HOME-MacOS P04-E2 checkpoint A)
# --------------------------------------------------------------------------- #
def test_imported_builds_and_promotions_refuse_a_destination_outside_the_routine_session(tmp_path, tmp_path_factory):
    """The packager's supported in-process paths -- ``main``, ``build_candidate``, ``build_archives`` and ``promote`` --
    may write only into the routine session's own disposable roots while it is routine (every test above does); the
    real ``files/releases`` (the default) or any other folder is refused before Git is read or anything is written.
    (Run as a program it refuses outright: ``test_routine_guard.py``.)"""
    import routine_effects as effects

    root = fake_repo(tmp_path / "repo")
    outside = tmp_path_factory.getbasetemp().parent / f"act-p04e3-outside-{os.getpid()}-{time.time_ns()}"
    assert not effects.disposable(outside) and effects.disposable(tmp_path)
    real_releases = tree_state(release.DIST_DIR) if release.DIST_DIR.exists() else None
    attempts = {
        "build_candidate": lambda: release.build_candidate(root, outside),
        "build_candidate default": lambda: release.build_candidate(root),
        "build_archives": lambda: release.build_archives(root, release.resolve_commit(root), outside),
        "promote": lambda: release.promote(outside / release.CANDIDATES_DIRNAME / "v9.9.9-000000000000", outside),
        "promote default": lambda: release.promote(release.DIST_DIR / release.CANDIDATES_DIRNAME / "v0.8.2-x"),
        "main build": lambda: run_main(root, outside),
    }
    for name, attempt in attempts.items():
        with effects.expected_refusals("release-build"), pytest.raises(PermissionError, match="release-build") as refused:
            attempt()
        assert "disposable roots" in str(refused.value), name
    assert not os.path.lexists(outside)
    assert (tree_state(release.DIST_DIR) if release.DIST_DIR.exists() else None) == real_releases


def routine_session_in(tmp_path: Path, monkeypatch) -> tuple[Path, Path, list]:
    """Narrow the routine session's disposable roots to ``<tmp>/inside``, so ``<tmp>/foreign`` stands for any place a
    routine run may not write, and record every folder asked for. Returns both and the record."""
    inside, foreign = tmp_path / "inside", tmp_path / "foreign"
    (inside / "releases").mkdir(parents=True)
    (foreign / ".building-someone-elses").mkdir(parents=True)
    (foreign / "kept.txt").write_bytes(b"someone else's")
    monkeypatch.setenv("ACT_VERIFY_DISPOSABLE", str(inside))
    made: list[str] = []
    real_mkdir = os.mkdir

    def recording_mkdir(path, *args, **kwargs):
        made.append(os.path.realpath(os.fspath(path)))
        return real_mkdir(path, *args, **kwargs)

    monkeypatch.setattr(os, "mkdir", recording_mkdir)
    return inside, foreign, made


def foreign_state(foreign: Path) -> tuple:
    entries = [foreign, *sorted(foreign.rglob("*"))]
    return tree_state(foreign), [(str(path), path.stat().st_mtime_ns) for path in entries]


@pytest.mark.parametrize("redirect", ["existing folder", "missing folder", "through ..", "link chain"])
def test_a_redirected_candidates_folder_is_refused_before_anything_is_written(tmp_path, monkeypatch, redirect):
    """v0.9.0 P04-E5 (HOME-MacOS P04-E4: ``candidates`` linked out of the disposable root received a ``.building-*``
    folder before the refusal). The folder the candidate would be staged in is judged before it is made or used."""
    import routine_effects as effects

    root = fake_repo(tmp_path / "repo")
    inside, foreign, made = routine_session_in(tmp_path, monkeypatch)
    dist = inside / "releases"
    candidates = dist / release.CANDIDATES_DIRNAME
    target = foreign
    if redirect == "missing folder":
        target = foreign / "not-there"
        target.mkdir()
    if redirect == "through ..":
        target = inside / ".." / "foreign"
    if redirect == "link chain":
        directory_link(inside / "hop", foreign)
        target = inside / "hop"
    directory_link(candidates, target)
    if redirect == "missing folder":
        target.rmdir()
    before = foreign_state(foreign)
    made.clear()
    with effects.expected_refusals("release-build"), pytest.raises(PermissionError, match="release-build") as refused:
        release.build_candidate(root, dist)
    assert "disposable roots" in str(refused.value)
    outside = os.path.realpath(foreign)
    assert [path for path in made if path == outside or path.startswith(outside + os.sep)] == []
    assert foreign_state(foreign) == before


@pytest.mark.parametrize("candidates_is", ["absent", "a folder", "a link that stays inside"])
def test_a_candidate_still_builds_inside_the_disposable_root(tmp_path, monkeypatch, candidates_is):
    root = fake_repo(tmp_path / "repo")
    inside, foreign, made = routine_session_in(tmp_path, monkeypatch)
    dist = inside / "releases"
    if candidates_is == "a folder":
        (dist / release.CANDIDATES_DIRNAME).mkdir()
    if candidates_is == "a link that stays inside":
        (inside / "store").mkdir()
        directory_link(dist / release.CANDIDATES_DIRNAME, inside / "store")
    before = foreign_state(foreign)
    candidate = release.build_candidate(root, dist)
    assert release.verify_pair(candidate)["version"] == FAKE_VERSION
    assert_no_building_left(dist)
    assert foreign_state(foreign) == before


# --------------------------------------------------------------------------- #
# The releases folder before P04-E still counts (v0.9.0 P04-E3; HOME-MacOS P04-E2 D2)
# --------------------------------------------------------------------------- #
def tree_state(folder: Path) -> dict:
    """Every entry under *folder*: a file's bytes' SHA-256, a folder's marker."""
    return {path.relative_to(folder).as_posix(): (sha(path) if path.is_file() else "dir")
            for path in sorted(folder.rglob("*"))}


def built_candidate_in_checkout(tmp_path) -> tuple[Path, Path, Path, Path]:
    """A candidate of the synthetic repository in a disposable checkout-shaped releases folder,
    ``<tmp>/checkout/files/releases``, beside that checkout's own historical ``<tmp>/checkout/dist`` (never the
    maintainer's). Returns the repository, the releases folder, the candidate and the historical folder."""
    root = fake_repo(tmp_path / "repo")
    checkout = tmp_path / "checkout"
    dist, historical = checkout / "files" / "releases", checkout / "dist"
    historical_dist(historical)  # earlier versions' loose pairs and the stale SHA256SUMS.txt
    assert run_main(root, dist) == 0
    return root, dist, candidate_of(root, dist), historical


def test_the_historical_releases_folder_is_the_same_checkouts_dist_and_only_that():
    assert release.historical_release_roots(release.DIST_DIR) == [release.REPO_ROOT / "dist"]
    assert release.historical_release_roots(Path("C:/x/checkout/files/releases")) == [
        Path(os.path.abspath("C:/x/checkout/dist"))]
    for isolated in ("C:/x/dist", "C:/x/releases", "C:/x/files/other", "C:/x/scratch/rebuild"):
        assert release.historical_release_roots(Path(isolated)) == [], isolated


@pytest.mark.parametrize("occupant", ["folder", "Windows", "MacOS"])
def test_a_version_published_in_the_historical_dist_is_never_promoted_again(tmp_path, occupant):
    """Before P04-E promotion published into ``dist/`` and refused a version already there. The releases folder moved
    to ``files/releases``, so a second, different pair of an already published version could be published beside the
    first. Now the same checkout's ``dist/`` -- its release folder (the macOS layout) or either loose archive (HOME-PC's
    layout) -- refuses the promotion before anything moves, and nothing there is touched."""
    root, dist, candidate, historical = built_candidate_in_checkout(tmp_path)
    if occupant == "folder":
        published = historical / release.release_dir_name(FAKE_VERSION)
        published.mkdir()
        (published / fake_archive_name("Windows")).write_bytes(b"published earlier")
    else:
        (historical / fake_archive_name(occupant)).write_bytes(b"published earlier")
    qualified, before_history, before_dist = snapshot(candidate), tree_state(historical), tree_state(dist)
    with pytest.raises(release.ReleaseError, match="never replaced or duplicated") as refused:
        release.promote(candidate, dist)
    assert str(historical) in str(refused.value)
    assert snapshot(candidate) == qualified
    assert tree_state(historical) == before_history and tree_state(dist) == before_dist
    assert not (dist / release.release_dir_name(FAKE_VERSION)).exists()
    commit = git(root, "rev-parse", "HEAD").strip()
    assert release.main(["promote", str(candidate), "--dist", str(dist), "--commit", commit]) == 1
    assert snapshot(candidate) == qualified and tree_state(historical) == before_history


@pytest.mark.parametrize("occupant", ["folder", "Windows", "MacOS"])
def test_a_same_version_release_in_the_current_folder_still_refuses_in_the_checkout_layout(tmp_path, occupant):
    root, dist, candidate, historical = built_candidate_in_checkout(tmp_path)
    target = dist / (release.release_dir_name(FAKE_VERSION) if occupant == "folder" else fake_archive_name(occupant))
    if occupant == "folder":
        target.mkdir()
    else:
        target.write_bytes(b"published earlier")
    qualified, before = snapshot(candidate), tree_state(historical)
    with pytest.raises(release.ReleaseError, match="never replaced or duplicated"):
        release.promote(candidate, dist)
    assert snapshot(candidate) == qualified and tree_state(historical) == before
    assert target.exists()


def test_other_historical_versions_and_candidates_do_not_block_a_promotion(tmp_path):
    """Earlier versions, the stale checksum file and even a never-published candidate of the same version in the
    historical folder are not a publication of this version: the promotion proceeds, and the history is unchanged."""
    root, dist, candidate, historical = built_candidate_in_checkout(tmp_path)
    old_candidate = historical / release.CANDIDATES_DIRNAME / "v9.9.9-000000000000"
    old_candidate.mkdir(parents=True)
    (old_candidate / fake_archive_name("Windows")).write_bytes(b"an unpromoted candidate")
    (historical / "AudiobookTool-Windows-v9.9.8.zip").write_bytes(b"an earlier version")
    (historical / "AudiobookTool-v9.9.10").mkdir()
    before = tree_state(historical)
    qualified = snapshot(candidate)
    published = release.promote(candidate, dist)
    assert published == dist / release.release_dir_name(FAKE_VERSION) and snapshot(published) == qualified
    assert tree_state(historical) == before


def test_an_isolated_releases_folder_never_consults_anyone_s_history(tmp_path):
    """``--dist`` naming a folder that is not a checkout's ``files/releases`` (a scratch rebuild, a test's folder) has no
    historical folder, so a same-version pair in a ``dist/`` beside it does not refuse its promotion -- the isolation
    custom destinations had before P04-E, kept."""
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "scratch" / "rebuild"
    neighbour = tmp_path / "scratch" / "dist"
    neighbour.mkdir(parents=True)
    (neighbour / fake_archive_name("Windows")).write_bytes(b"someone else's")
    (tmp_path / "dist").mkdir()
    (tmp_path / "dist" / fake_archive_name("MacOS")).write_bytes(b"someone else's")
    assert run_main(root, dist) == 0
    assert release.same_version_releases(dist, FAKE_VERSION) == []
    published = release.promote(candidate_of(root, dist), dist)
    assert published.is_dir() and (neighbour / fake_archive_name("Windows")).read_bytes() == b"someone else's"


def directory_link(link: Path, target: Path) -> None:
    """A real directory link at *link*: a symbolic link, or on a Windows account that may not create one, a junction."""
    try:
        os.symlink(target, link, target_is_directory=True)
    except OSError:
        if sys.platform != "win32":
            raise
        import _winapi

        _winapi.CreateJunction(str(target), str(link))


def case_alias(tmp_path: Path, monkeypatch) -> Path:
    return tmp_path / "checkout" / "Files" / "Releases"


def link_to_releases(tmp_path: Path, monkeypatch) -> Path:
    link = tmp_path / "elsewhere"
    directory_link(link, tmp_path / "checkout" / "files" / "releases")
    return link


def link_to_files(tmp_path: Path, monkeypatch) -> Path:
    link = tmp_path / "other-files"
    directory_link(link, tmp_path / "checkout" / "files")
    return link / "releases"


def relative_case_alias(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.chdir(tmp_path / "checkout")
    return Path("Files") / "Releases"


def relative_link(tmp_path: Path, monkeypatch) -> Path:
    link_to_releases(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)
    return Path("elsewhere")


ALIASES = (case_alias, link_to_releases, link_to_files, relative_case_alias, relative_link)


@pytest.mark.parametrize("occupant", ["folder", "Windows", "MacOS"])
@pytest.mark.parametrize("alias", ALIASES, ids=lambda alias: alias.__name__)
def test_another_spelling_of_a_checkout_s_releases_folder_still_consults_its_dist(tmp_path, monkeypatch, alias, occupant):
    """v0.9.0 P04-E5 (HOME-MacOS P04-E4: ``--dist Files/Releases`` and a link to ``files/releases`` published a version
    the checkout's ``dist/`` already held). The historical folder follows the folder itself, not how it was spelled.
    Where the case spelling names a different folder (a case-sensitive volume) it is a releases folder of its own."""
    root, dist, candidate, historical = built_candidate_in_checkout(tmp_path)
    if occupant == "folder":
        (historical / release.release_dir_name(FAKE_VERSION)).mkdir()
    else:
        (historical / fake_archive_name(occupant)).write_bytes(b"published earlier")
    spelled = alias(tmp_path, monkeypatch)
    if not (os.path.exists(spelled) and os.path.samefile(spelled, dist)):
        spelled.mkdir(parents=True)
        assert release.historical_release_roots(spelled) == []
        return
    qualified, before_history, before_dist = snapshot(candidate), tree_state(historical), tree_state(dist)
    spelled_candidate = spelled / release.CANDIDATES_DIRNAME / candidate.name
    with pytest.raises(release.ReleaseError, match="never replaced or duplicated"):
        release.promote(spelled_candidate, spelled)
    assert release.main(["promote", str(spelled_candidate), "--dist", str(spelled)]) == 1
    assert snapshot(candidate) == qualified
    assert tree_state(historical) == before_history and tree_state(dist) == before_dist


@pytest.mark.parametrize("alias", ALIASES, ids=lambda alias: alias.__name__)
def test_an_alias_of_the_releases_folder_still_promotes_a_version_history_does_not_hold(tmp_path, monkeypatch, alias):
    root, dist, candidate, historical = built_candidate_in_checkout(tmp_path)
    (historical / "AudiobookTool-Windows-v9.9.8.zip").write_bytes(b"an earlier version")
    spelled = alias(tmp_path, monkeypatch)
    if not (os.path.exists(spelled) and os.path.samefile(spelled, dist)):
        return
    before = tree_state(historical)
    published = release.promote(spelled / release.CANDIDATES_DIRNAME / candidate.name, spelled)
    assert os.path.samefile(published, dist / release.release_dir_name(FAKE_VERSION))
    assert tree_state(historical) == before


def test_a_releases_folder_not_yet_made_is_found_through_its_linked_parents(tmp_path):
    checkout = tmp_path / "checkout"
    (checkout / "files").mkdir(parents=True)
    directory_link(tmp_path / "whole", checkout)
    directory_link(tmp_path / "part", checkout / "files")
    expected = [Path(os.path.realpath(checkout)) / "dist"]
    for spelled in (tmp_path / "part" / "releases", tmp_path / "whole" / "files" / "releases"):
        found = release.historical_release_roots(spelled)
        assert expected[0] in [Path(os.path.realpath(path)) for path in found], (spelled, found)


def test_a_releases_folder_linked_out_of_its_checkout_keeps_that_checkout_s_history(tmp_path, monkeypatch):
    """``files/releases`` itself a link to storage elsewhere: its own spelling still consults the checkout's ``dist/``,
    and for this tool's own default folder the storage named directly does too."""
    checkout, storage = tmp_path / "checkout", tmp_path / "storage"
    (checkout / "files").mkdir(parents=True)
    storage.mkdir()
    directory_link(checkout / "files" / "releases", storage)
    assert checkout / "dist" in release.historical_release_roots(checkout / "files" / "releases")
    assert release.historical_release_roots(storage) == []
    monkeypatch.setattr(release, "DIST_DIR", checkout / "files" / "releases")
    assert release.historical_release_roots(storage) == [checkout / "dist"]


def test_a_path_that_only_reads_like_a_checkout_s_releases_folder_stays_isolated(tmp_path):
    """``<checkout>/link/../files/releases`` reads like the checkout's folder, and which folder it names is the
    platform's rule. POSIX follows the link before ``..``, so it names someone else's and the checkout's ``dist/`` is not
    consulted. Windows collapses ``..`` before following links, so there it is the checkout's own folder and only the
    checkout's ``dist/`` is consulted. Both folders exist, so the one reached is proved, not assumed (v0.9.0 P04-E6)."""
    checkout, other = tmp_path / "checkout", tmp_path / "other"
    for owner in (checkout, other):
        (owner / "files" / "releases").mkdir(parents=True)
    (other / "inner").mkdir()
    directory_link(checkout / "link", other / "inner")
    spelled = f"{checkout}{os.sep}link{os.sep}..{os.sep}files{os.sep}releases"
    reached, unrelated = (checkout, other) if sys.platform == "win32" else (other, checkout)
    assert os.path.samefile(spelled, reached / "files" / "releases")
    assert not os.path.samefile(spelled, unrelated / "files" / "releases")
    found = [Path(os.path.realpath(path)) for path in release.historical_release_roots(spelled)]
    assert found == [Path(os.path.realpath(reached)) / "dist"]
    # The link itself leads to a folder that is nobody's releases folder: an isolated destination, with no history.
    assert release.historical_release_roots(checkout / "link") == []


# --------------------------------------------------------------------------- #
# Developer entry points stay behind; everything the app runs ships (v0.6.7, audit ACT67-AUD-012)
# --------------------------------------------------------------------------- #
def test_the_developer_only_exclusion_is_exactly_two_tracked_files():
    """Since v0.9.0 P04-E the two developer entry points live in ``files/dev-tools/``, outside the one packaged tree, so
    no name has to be left out of the walk (``DEVELOPER_ONLY_SCRIPTS`` named them inside ``scripts/`` until then)."""
    tracked = set(git(REPO_ROOT, "ls-tree", "-r", "--name-only", packaged_commit()).splitlines())
    assert not hasattr(release, "DEVELOPER_ONLY_SCRIPTS")
    assert release.DEVELOPER_TOOLS == {"files/dev-tools/release.py", "files/dev-tools/generate_voice_samples.py"}
    assert release.DEVELOPER_TOOLS <= tracked, "a stale name here would hide a rename"
    assert not [name for name in release.DEVELOPER_TOOLS if name.startswith(release.PACKAGED_TREE + "/")]
    assert not {"scripts/shared/release.py", "scripts/tts/generate_voice_samples.py"} & tracked, "moved, not copied"


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_verification_gate_and_every_development_tree_stay_out_of_the_archive(archives, os_name):
    """v0.7.2 moved the gate under files/dev-work, which ships by construction: only one named file is taken from files/
    (its configuration, since v0.9.0 P04-E; the clone references until P04-C)."""
    packaged = names(archives[os_name])
    assert not [name for name in packaged if "verification-gate" in name or "dev-work" in name or "feature-map" in name]
    assert not [name for name in packaged if name.startswith(("tests/", "files/tests/", "files/dev-tools/", "files/plans/",
                                                              "md-instructions/", "scripts/"))]
    assert not [name for name in packaged if name.rsplit("/", 1)[-1] in ("verify.py", "gate_session_probe.py", "gate_locator.py",
                                                                         "conftest.py", "pytest.ini")]
    assert [name for name in packaged if name.startswith("files/")] == [CONFIG_MEMBER]


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_developer_entry_points_never_ship(archives, os_name):
    members = set(names(archives[os_name]))
    assert not release.DEVELOPER_TOOLS & members
    assert not {Path(name).name for name in release.DEVELOPER_TOOLS} & {Path(member).name for member in members}


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_every_tool_and_the_engine_workers_still_ship(archives, os_name):
    import act.app.launcher as launcher

    members = set(names(archives[os_name]))
    assert len(launcher.TOOLS) == 6
    for spec in launcher.TOOLS:
        relative = "src/" + spec.module.replace(".", "/") + ".py"
        assert (REPO_ROOT / relative).is_file(), relative
        assert relative in members, spec.module
    for required in ("src/act/__main__.py", "src/act/app/launcher.py", *release.ENGINE_PROJECT_FILES,
                     # (until v0.9.0 P01-C also the Qwen3 worker, runtime and model list, removed with that engine)
                     "src/act/features/tts/engines/omnivoice/worker.py",
                     "src/act/features/tts/engines/omnivoice/runtime.py",
                     "src/act/features/tts/engines/omnivoice/manifest.json",
                     "src/act/features/tts/engines/local_worker.py", "src/act/features/tts/voices.py",
                     "src/act/features/tts/engines/clone_references.json",
                     *(f"src/{relative}" for relative in source_probe.BOOTSTRAP_MODULES),
                     "src/act/runtime/bootstrap/__main__.py",
                     "src/act/runtime/stage0/bootstrap_host.ps1", "src/act/runtime/stage0/bootstrap_host_fallback.cmd",
                     "src/act/runtime/stage0/bootstrap_host_macos.sh", "src/act/runtime/stage0/python-downloads.json",
                     *REFERENCE_MEMBERS):
        assert required in members, required
        assert (REPO_ROOT / required).is_file(), required
    assert any(m.startswith("src/act/features/tts/speech/data/") for m in members)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_no_packaged_module_imports_a_developer_entry_point(archives, os_name):
    dev_modules = {Path(p).stem for p in release.DEVELOPER_TOOLS}
    with zipfile.ZipFile(archives[os_name]) as zf:
        for member in zf.namelist():
            if not member.endswith(".py"):
                continue
            tree = ast.parse(zf.read(member).decode("utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found = {alias.name.split(".")[-1] for alias in node.names}
                elif isinstance(node, ast.ImportFrom):
                    found = {(node.module or "").split(".")[-1]} | {alias.name for alias in node.names}
                else:
                    continue
                assert not found & dev_modules, f"{member} imports {found & dev_modules}"


# --------------------------------------------------------------------------- #
# The README a ZIP user reads has no dead relative links (v0.6.7, audit ACT67-AUD-011)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("os_name", OS_NAMES)
def test_every_relative_readme_link_resolves_inside_the_archive(archives, os_name):
    with zipfile.ZipFile(archives[os_name]) as zf:
        members = set(zf.namelist())
        readme = zf.read("README.md").decode("utf-8")
    targets = re.findall(r"\]\(([^)\s]+)\)", readme)
    assert targets
    relative = [t for t in targets if not re.match(r"^(https?:|mailto:|#)", t)]
    missing = [t for t in relative if t.split("#")[0] not in members]
    assert missing == [], f"links that are dead once extracted: {missing}"


README_TEXT = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
SCREENSHOT_URL = re.compile(r"!\[[^\]]*\]\((https://github\.com/elmatthe/audiobook-creation-tool/raw/([0-9a-f]{40})/"
                            r"(files/UI-Tool-Screenshots/[^)\s]+))\)")


def test_the_readme_s_images_are_public_urls_of_committed_screenshots():
    """v0.8.2 Phase 7: a release ZIP has no ``files/UI-Tool-Screenshots``, so every README image is a public URL
    pinned to a commit that holds exactly the screenshot tracked here (no fabricated or broken image). The macOS one was
    captured natively in the Phase 7 macOS follow-up, so its placeholder line is gone."""
    images = re.findall(r"!\[[^\]]*\]\(([^)\s]+)\)", README_TEXT)
    pinned = SCREENSHOT_URL.findall(README_TEXT)
    assert images and len(images) == len(pinned)
    for _url, commit, path in pinned:
        assert blob(REPO_ROOT, path, rev=commit) == (REPO_ROOT / path).read_bytes(), path
    linked = {Path(path).name for _url, _commit, path in pinned}
    assert linked == {"windows-unblock-zip-properties.png", "macos-open-anyway.png"}
    assert "Screenshot pending" not in README_TEXT


def test_the_readme_documents_both_downloads_both_launchers_and_the_current_version():
    from act.core.version import VERSION

    for os_name in OS_NAMES:
        assert release.archive_name(os_name, VERSION) in README_TEXT
        assert f"`{LAUNCHERS[os_name]}`" in README_TEXT
    assert "**The release ZIP (recommended).**" in README_TEXT and "**The GitHub source ZIP.**" in README_TEXT
    assert "Code › Download ZIP" in README_TEXT and "audiobook-creation-tool-0.9.0" in README_TEXT
    assert "needs no Python, Git or other developer tool" in README_TEXT
    assert not re.search(r"AudiobookTool-(Windows|MacOS)-v(?!0\.9\.0)\d", README_TEXT), "only the current archive names"


def test_the_readme_security_guidance_is_native_and_narrowly_scoped():
    """Unblock one trusted file, never a folder; never switch a protection off (plan §6, Phase 7)."""
    windows = README_TEXT[README_TEXT.index("## Windows: unblock"):README_TEXT.index("### Important: Windows")]
    assert "**Properties**" in windows and "**General**" in windows and "tick **Unblock**" in windows
    assert ("This file came from another computer and might be blocked to help protect this computer.") in windows
    assert 'Unblock-File -LiteralPath "$HOME\\Downloads\\AudiobookTool-Windows-v0.9.0.zip"' in windows
    assert 'Unblock-File -LiteralPath ".\\Setup_and_Run-audiobook-creation-tool.bat"' in windows
    for distinct in ("Mark of the Web", "SmartScreen", "Smart App Control", "application-control policies"):
        assert distinct in windows, distinct
    assert "never asks you to switch off Smart App Control" in windows
    # Phase 8 (HOME-PC, owner-approved wording): Smart App Control refused a browser-marked launcher outright, no prompt
    assert "refuse the launcher outright, with no prompt to continue" in windows
    assert "Removing the download mark does not override Smart App Control" in windows
    mac = README_TEXT[README_TEXT.index("## macOS: extract"):README_TEXT.index("## First run")]
    assert "**System Settings › Privacy & Security**" in mac and "**Open Anyway**" in mac
    assert "`xattr -d com.apple.quarantine Setup_and_Run-audiobook-creation-tool.command`" in mac
    assert "`chmod +x Setup_and_Run-audiobook-creation-tool.command`" in mac
    # the wording macOS 27 showed natively (Phase 7 macOS follow-up): the block, the Security message, the lost bit
    for seen in ("Not Opened", "Apple could not verify", "**Done** (not Move to Trash)", "scroll down to **Security**",
                 "was blocked to protect your Mac", "could not be executed because you do not have appropriate access "
                 "privileges", "Control-click › Open no longer does this"):
        assert seen in mac, seen
    lowered = README_TEXT.lower()
    for broad in ("xattr -r", "xattr -cr", "xattr -c ", "spctl --master-disable", "spctl --global-disable",
                  "set-mppreference", "get-childitem", "unblock-file -path", "-recurse", "disable smart app control",
                  "turn off smart app control", "sudo "):
        assert broad not in lowered, broad


def test_the_readme_engine_table_follows_the_registry_and_its_platform_policy():
    from act.features.tts import voices as vr
    from act.runtime import engines as registry

    voices = README_TEXT[README_TEXT.index("## Voices"):README_TEXT.index("### Model licences")]
    rows = {line.split("|")[1].strip().strip("*"): line for line in voices.splitlines()
            if line.startswith("| **")}
    names = {"edge": "Edge TTS", "kokoro": "Kokoro", "omnivoice": "OmniVoice"}  # (Chatterbox Turbo until P01-D)
    assert set(names) == {d.key for d in registry.DEFINITIONS}
    for definition in registry.DEFINITIONS:
        row = rows[names[definition.key]]
        platforms = row.split("|")[2]
        # One roster on every platform since v0.9.0 P01-E (registry.PLATFORMS): every engine is a Mac's too.
        assert "Mac" in platforms and "Windows only" not in platforms, definition.key
        count = sum(1 for v in vr.VOICES if v.backend == definition.key)
        assert row.split("|")[3].strip() == str(count), definition.key
    # Three engines on Windows and on a Mac alike (v0.9.0 P01-D), and no row for one the app no longer has.
    assert set(rows) == set(names.values())
    assert len(vr.VOICES) == 20 and registry.PLATFORMS == (registry.WINDOWS, registry.MACOS)
    assert f"same {len(vr.VOICES)} voices from three engines" in README_TEXT
    assert "**Non-commercial model weights**" in rows["OmniVoice"] and "CC-BY-NC" in README_TEXT
    assert "Checked by default" in rows["Kokoro"]


def test_the_readme_names_the_real_controls_for_repair_and_cleanup():
    from act.ui import preferences as prefs

    for label in (prefs.CLEANUP_BUTTON_LABEL, prefs.REPAIR_BUTTON_LABEL):
        assert f"**Preferences & Data › {label}**" in README_TEXT, label
    # v0.9.0 P02-A (D-90-2): the earlier-version control is gone, and the README names it once, to say so.
    assert not hasattr(prefs, "EARLIER_BUTTON_LABEL")
    assert README_TEXT.count("Remove Earlier-Version Files") == 1
    assert "The earlier **Remove Earlier-Version Files…** command is gone" in README_TEXT
    assert "double-click the launcher again" in README_TEXT and "`files/runtime-data/logs`" in README_TEXT
    # offline repair is described as it is: not for an engine whose packages are not kept
    assert re.search(r"OmniVoice engines? do(?:es)? not keep (?:their|its) packages", README_TEXT)


def test_the_readme_describes_a_fresh_installation_and_never_an_update_over_an_earlier_version():
    """v0.9.0 P09-A (Decisions §2 C): installed in a new, empty folder; nothing of an earlier version is used, moved,
    changed or deleted. The v0.8.2 README told people to extract over their copy, which v0.9.0 refuses to use."""
    assert "**v0.9.0 needs a fresh installation.** Extract it into a new, empty folder; never over an earlier version." in README_TEXT
    section = README_TEXT[README_TEXT.index("## Coming from an earlier version"):README_TEXT.index("## Repair and")]
    assert "Do not extract it over the earlier version's folder." in section
    assert "does not use, move, change or delete anything of an earlier version" in section
    for retired in ("extract the new version over", "replacing files with the same names", "moves the earlier version's",
                    "## Updating"):
        assert retired not in README_TEXT, retired


def test_the_readme_names_the_retired_voices_only_to_say_they_are_gone():
    lines = [line for line in README_TEXT.splitlines() if "Qwen3" in line or "Chatterbox" in line]
    assert lines == ["The Qwen3 and Chatterbox Turbo voices of earlier versions are no longer part of the app "
                     "(retired in v0.9.0)."]


def test_the_readme_does_not_say_its_version_is_published():
    """It is frozen inside the ZIPs before publication, so it says when it was written and sends the reader to the
    Releases page, instead of a status that is wrong on one side of the publication or the other."""
    assert "was written before that version was published" in README_TEXT
    assert "a version that is not listed there has not been released" in README_TEXT
    for claim in ("current published release", "releases/tag/v0.9.0", "releases/download/"):
        assert claim not in README_TEXT, claim


def test_the_readme_s_download_figures_are_the_ones_setup_shows():
    """The table's rounded Windows and Mac figures against the planner's own estimates for this platform."""
    from act.runtime.setup import planner

    column = 2 if sys.platform == "win32" else 3
    for component, name in (("kokoro", "Kokoro"), ("omnivoice", "OmniVoice")):
        row = next(line for line in README_TEXT.splitlines() if line.startswith(f"| {name} | about"))
        totals = planner.plan_to_json(planner.estimate([component]))["totals"]
        figures = [totals[key]["bytes"] / 1e9 for key in ("download", "disk")]
        assert row.split("|")[column].strip() == f"about {figures[0]:.1f} GB / {figures[1]:.1f} GB", component
    assert "The sizes are estimates, not limits" in README_TEXT


def test_the_readme_gallery_link_is_a_fixed_commit_and_the_gallery_itself_names_no_ref():
    """The packaged README links the gallery as it was at one full commit, which cannot move or disappear under a reader.
    The gallery's own download links are relative since v0.9.0 P09-E (they named that same commit until then, which predates
    the six OmniVoice previews), so there is no second ref left that could disagree with it."""
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    gallery = re.search(r"\[voice previews\]\((https://github\.com/elmatthe/audiobook-creation-tool/blob/(.+?)"
                        r"/files/voice-previews/README\.md)\)", readme)
    assert gallery and re.fullmatch(r"[0-9a-f]{40}", gallery.group(2))
    for source in ("files/dev-tools/voice_previews.py", "files/voice-previews/README.md"):
        assert "github.com/elmatthe" not in (REPO_ROOT / source).read_text(encoding="utf-8"), source


def test_no_file_of_the_preview_gallery_is_a_member_of_a_release_archive(tmp_path):
    """The real gallery's files, planted in the fixture repository and committed: a build ships none of them."""
    root = fake_repo(tmp_path / "repo")
    gallery = root / "files" / "voice-previews"
    gallery.mkdir(parents=True, exist_ok=True)
    planted = sorted(p.name for p in (REPO_ROOT / "files" / "voice-previews").iterdir() if p.is_file())
    assert len([n for n in planted if n.endswith(".wav")]) == 20
    for name in planted:
        (gallery / name).write_bytes(b"planted " + name.encode("utf-8"))
    git(root, "add", "--", "files/voice-previews")
    git(root, "commit", "-q", "-m", "gallery")
    assert run_main(root, tmp_path / "dist", os_names=release.RELEASE_OS_NAMES) == 0
    archives = sorted(candidate_of(root, tmp_path / "dist").glob("*.zip"))
    assert len(archives) == 2
    for archive in archives:
        members = names(archive)
        assert members and not [m for m in members if "voice-previews" in m or Path(m).name in planted and m.endswith(".wav")]


def test_the_ordinary_shared_build_produces_the_windows_and_macos_archives(tmp_path):
    """v0.8.1 is one shared source for both platforms again (0.8.0+macos.1, D16, was the macOS-only revision)."""
    source = Path(release.__file__).read_text(encoding="utf-8")
    assert 'RELEASE_OS_NAMES = ("Windows", "MacOS")' in source
    root = fake_repo(tmp_path / "repo")
    assert run_main(root, tmp_path / "dist", os_names=release.RELEASE_OS_NAMES) == 0
    assert sorted(p.name for p in candidate_of(root, tmp_path / "dist").glob("*.zip")) == sorted(
        fake_archive_name(os_name) for os_name in ("Windows", "MacOS"))


# --------------------------------------------------------------------------- #
# The GitHub source ZIP path: no .git, no Git needed by the application (v0.8.2 Phase 7)
# --------------------------------------------------------------------------- #
def source_zip(tmp_path: Path) -> Path:
    """A ``git archive`` ZIP of HEAD, made as GitHub's servers make one (Git's own LF output; ``eol=crlf`` honoured).
    Representative evidence only: the browser download and extraction journey itself is a native qualification. (Of
    the pre-move commit until v0.9.0 P04-E; HEAD has the relocated layout since then.)"""
    path = tmp_path / "source.zip"
    subprocess.run(["git", "-C", str(REPO_ROOT), "-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive",
                    "--format=zip", "--prefix=audiobook-creation-tool-0.8.2/", "-o", str(path), packaged_commit()],
                   check=True)
    return path


def test_a_source_zip_carries_what_a_launch_needs_and_no_repository_history(tmp_path):
    prefix = "audiobook-creation-tool-0.8.2/"
    with zipfile.ZipFile(source_zip(tmp_path)) as zf:
        members = {i.filename[len(prefix):]: i for i in zf.infolist()}
        assert not [m for m in members if m == ".git" or m.startswith(".git/")]
        for required in (*LAUNCHERS.values(), *ROOT_MEMBERS, CONFIG_MEMBER, *REFERENCE_MEMBERS, *release.PROJECT_FILES,
                         "src/act/__main__.py", *(f"src/{relative}" for relative in source_probe.BOOTSTRAP_MODULES),
                         "src/act/runtime/stage0/bootstrap_host.ps1", "src/act/runtime/stage0/bootstrap_host_fallback.cmd",
                         "src/act/runtime/stage0/bootstrap_host_macos.sh", "src/act/runtime/stage0/python-downloads.json",
                         "src/act/features/tts/engines/omnivoice/manifest.json"):
            assert required in members, required
        command = members[LAUNCHERS["MacOS"]]
        # Git records the executable bit in its ZIP; whether a Mac's extractor applies it is a native check.
        assert command.create_system == 3 and command.external_attr >> 16 == 0o100755
        assert zf.read(prefix + LAUNCHERS["Windows"]) == shipped_form(REPO_ROOT, LAUNCHERS["Windows"])
        assert zf.read(prefix + LAUNCHERS["MacOS"]) == blob(REPO_ROOT, LAUNCHERS["MacOS"])
        zf.extractall(tmp_path / "x y")
    root = tmp_path / "x y" / prefix.rstrip("/")
    # The application finds its own folder and its configuration from where it was extracted, with no repository
    # around it and from a working directory outside it (v0.9.0 P04-E: files/config/config.toml).
    probe = subprocess.run([sys.executable, "-I", "-c", "import sys; sys.path.insert(0, sys.argv[1]); "
                            "from act.core import config, paths; c = config.load(settings_data={}); "
                            "print(paths.REPO_ROOT); print(paths.CONFIG_FILE); print(c.project.entry_point); "
                            "print(len(c.diagnostics))", str(root / "src")],
                           capture_output=True, text=True, check=True, cwd=tmp_path)
    repo_root, config_file, entry, diagnostics = probe.stdout.split("\n")[:4]
    assert Path(repo_root) == root and Path(config_file) == root / CONFIG_MEMBER
    assert entry == "src/act/__main__.py" and diagnostics == "0"


def test_no_application_module_runs_git():
    """A source ZIP has no ``.git`` and a person may have no Git: only the developer packager may call it."""
    offenders = []
    for path in application_python_files(REPO_ROOT / "src"):
        relative = path.relative_to(REPO_ROOT).as_posix()
        if relative in release.DEVELOPER_TOOLS:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        if any(isinstance(node, ast.Constant) and node.value in ("git", "git.exe") for node in ast.walk(tree)):
            offenders.append(relative)
    assert offenders == []


@pytest.mark.parametrize("layout", ["committed", "staged", "untracked"])
def test_the_legacy_packager_refuses_the_migrated_layout_before_writing(tmp_path, layout):
    """Until v0.9.0 P04-E the legacy packager refused the relocated tree; this one packages it, and a layout change in
    the packaged tree is held to the same rules as any change: committed it ships, staged or untracked it refuses the
    candidate (dirty) or stays behind (untracked), and nothing is written for a refused build."""
    assert not hasattr(release, "RELOCATED_LAUNCHER") and not hasattr(release, "RELOCATED_LAYOUT")
    root = fake_repo(tmp_path / "repo")
    moved = root / "src" / "act" / "features" / "tts" / "panel.py"
    moved.parent.mkdir(parents=True, exist_ok=True)
    moved.write_text("# a relocated module\n", encoding="utf-8")
    if layout in {"committed", "staged"}:
        git(root, "add", "src/act/features/tts/panel.py")
    if layout == "committed":
        git(root, "commit", "-m", "Move a module")
        out = tmp_path / "archives"
        out.mkdir()
        facts = release.build_archives(root, release.resolve_commit(root), out)
        assert all("src/act/features/tts/panel.py" in names(out / a["name"]) for a in facts["archives"])
        assert release.build_candidate(root, tmp_path / "dist").is_dir()
    elif layout == "staged":
        with pytest.raises(release.ReleaseError, match="uncommitted"):
            release.build_candidate(root, tmp_path / "dist")
        assert not (tmp_path / "dist").exists()
    else:
        folder = release.build_candidate(root, tmp_path / "dist")
        assert "src/act/features/tts/panel.py" not in names(folder / fake_archive_name("Windows"))
        assert "src/act/features/tts/panel.py" in release.untracked_in_packaged_tree(root)
