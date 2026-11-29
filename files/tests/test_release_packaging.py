"""The release-archive contract: what ships, what must never ship.

``shared/release.py`` is a developer-only build helper. It packages by *explicit
scope* — it names the handful of root files it wants and walks exactly one tree —
rather than copying the repository and deleting the parts that must not ship. That
distinction is the whole safety argument: a file the packager never names cannot
leak because someone forgot to add it to an exclusion list.

``config-template.toml`` is the file that argument was built around. It used to
sit untracked directly beside the real ``config.toml``; the maintainer removed it
on 2026-08-08 and the v0.6.0 Drop 3 contract keeps the repository root free of it.
The proof therefore moved rather than weakened: the *synthetic* fixture below
deliberately creates one, so the packager is still exercised against a template it
must refuse, and the real-repository test asserts the root stays clean.

Every archive here is built into a pytest temporary directory. Nothing in this
suite writes to ``dist/``, and nothing extracts outside ``tmp_path``.
"""

from __future__ import annotations

import ast
import hashlib
import os
import subprocess
import tomllib
import zipfile
from pathlib import Path

import pytest

from shared import release
from source_probe import application_python_files  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
UNIVERSAL = REPO_ROOT / "scripts"

OS_NAMES = ("Windows", "MacOS")
LAUNCHERS = {
    "Windows": "Setup_and_Run-audiobook-creation-tool.bat",
    "MacOS": "Setup_and_Run-audiobook-creation-tool.command",
}
#: v0.8.2 Phase 4: the base environment's project and lock ship too (setup installs them through uv).
ROOT_MEMBERS = {"README.md", "config.toml", "LICENSE", "pyproject.toml", "uv.lock"}
#: The pip-era package lists v0.8.2 Phase 6 retired: none may ship again.
RETIRED_PACKAGE_LISTS = ("scripts/requirements.txt", "scripts/requirements-lock-windows-py312.txt",
                         "scripts/requirements-lock-macos-arm64-py312.txt", "scripts/qwen3-requirements.txt",
                         "scripts/qwen3-artifacts.json", "scripts/tts/omnivoice_packages.json")
#: The canonical GNU GPL v3 text (https://www.gnu.org/licenses/gpl-3.0.txt, 674 lines), byte for byte. The upstream
#: project (aedocw/epub2tts-edge) carries the identical file. Pinned so a paraphrase, an edit or a line-ending change fails.
GPL3_SHA256 = "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986"
#: v0.8.0 (owner decision 2026-11-13): each cloned engine's own six recordings, in its own folder -- 18, one copy each.
REFERENCE_MEMBERS = {
    f"files/Cloned-Voice-Uploads/{engine}/{engine} - {voice}.wav"
    for engine in ("Chatterbox", "OmniVoice", "Qwen3")
    for voice in ("Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4")
}
LEGACY_REFERENCE_DIR = "files/Chatterbox-Voice-Uploads"


# --------------------------------------------------------------------------- #
# Building
# --------------------------------------------------------------------------- #


def build(repo_root: Path, dist: Path, os_name: str) -> Path:
    """Build one archive with the packager pointed at *repo_root*.

    The module resolves its own location at import time, so redirecting it is a
    matter of swapping the three module globals and putting them back. The real
    ``main()`` path is not used because it would write into the repository's own
    ``dist/``.
    """
    saved = (release.REPO_ROOT, release.SCRIPTS_DIR, release.DIST_DIR)
    release.REPO_ROOT = repo_root
    release.SCRIPTS_DIR = repo_root / "scripts"
    release.DIST_DIR = dist
    try:
        return release._package_os(os_name)
    finally:
        release.REPO_ROOT, release.SCRIPTS_DIR, release.DIST_DIR = saved


@pytest.fixture(scope="module")
def archives(tmp_path_factory):
    """Both archives, built from the real repository into a temporary dist."""
    dist = tmp_path_factory.mktemp("dist")
    return {name: build(REPO_ROOT, dist, name) for name in OS_NAMES}


def names(archive: Path) -> list[str]:
    with zipfile.ZipFile(archive) as zf:
        return zf.namelist()


def top_level(archive: Path) -> set[str]:
    return {name.split("/", 1)[0] for name in names(archive)}


#: What a shippable root config.toml must state (v0.7.0 P03D); the fixture repository carries it.
SHIPPABLE_CONFIG = '[project]\nname = "x"\n\n[development]\ndeveloper_mode = false\n'


def fake_repo(root: Path, config_text: str = SHIPPABLE_CONFIG) -> Path:
    """A miniature repository carrying every kind of file that must not ship."""
    (root / "scripts" / "shared").mkdir(parents=True)
    (root / "scripts" / "launcher.py").write_text("x = 1\n", encoding="utf-8")
    (root / "scripts" / "shared" / "version.py").write_text(
        'VERSION = "9.9.9"\n', encoding="utf-8")
    (root / "README.md").write_text("readme\n", encoding="utf-8")
    (root / "config.toml").write_text(config_text, encoding="utf-8")
    (root / "LICENSE").write_bytes((REPO_ROOT / "LICENSE").read_bytes())
    (root / "pyproject.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    (root / "uv.lock").write_text("version = 1\n", encoding="utf-8")
    # v0.8.2 Phase 5A (transitional rule 8): every engine with its own uv project ships its project and lock.
    for name in release.ENGINE_PROJECT_FILES:
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_text(f"# {name}\n", encoding="utf-8")
    (root / "config-template.toml").write_text("# unrelated maintainer file\n", encoding="utf-8")
    for launcher in LAUNCHERS.values():
        (root / launcher).write_text("launcher\n", encoding="utf-8")

    for name in REFERENCE_MEMBERS:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((REPO_ROOT / name).read_bytes())
    # Even accidentally tracked extra audio/state must not broaden the allowlist -- in the canonical folder, and
    # in the pre-v0.7.0 folder, where a byte-identical old copy of every reference is planted too (v0.7.0 P03A).
    legacy = root / LEGACY_REFERENCE_DIR
    legacy.mkdir(parents=True)
    for name in REFERENCE_MEMBERS:
        (legacy / Path(name).name).write_bytes((REPO_ROOT / name).read_bytes())
    references = root / "files/Cloned-Voice-Uploads"
    engine_folders = [references / engine for engine in ("Chatterbox", "OmniVoice", "Qwen3")]
    for folder in (references, legacy, *engine_folders):
        for name in ["Female-1.mp3", "Male-4.mp3", "Extra.wav", "Another.WAV",
                     "derivative.wav", "conditional.pt", "manifest.json"]:
            (folder / name).write_bytes(b"excluded")
    # v0.8.0: byte-identical copies loose at the reference folder's root (where the v0.7 shared WAVs were), another
    # engine's file in an engine folder, the owner's upload archive and transcript document: none of them ships.
    for name in REFERENCE_MEMBERS:
        (references / Path(name).name).write_bytes((REPO_ROOT / name).read_bytes())
    (references / "OmniVoice" / "Qwen3 - Female 1.wav").write_bytes(b"another engine's recording")
    (references / "Cloned-Voice-Uploads.zip").write_bytes(b"PK")
    (references / "Cloned-Voice-Transcripts-Personally-written-and-owner-approved.md").write_text("t", encoding="utf-8")
    (root / "files/arbitrary.txt").write_text("excluded", encoding="utf-8")

    # Everything below is developer or runtime state and must stay behind.
    (root / "scripts" / "__pycache__").mkdir()
    (root / "scripts" / "__pycache__" / "launcher.cpython-312.pyc").write_bytes(b"\x00")
    (root / "scripts" / "stale.pyc").write_bytes(b"\x00")
    (root / ".venv" / "Scripts").mkdir(parents=True)
    (root / ".venv" / "Scripts" / "python.exe").write_bytes(b"\x00")
    # (.git/ itself is created for real by commit_everything below.)
    (root / ".claude").mkdir()
    (root / ".claude" / "CLAUDE.md").write_text("agent\n", encoding="utf-8")
    (root / "dist").mkdir()
    (root / "dist" / "old.zip").write_bytes(b"PK")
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
    # Prove explicit scope excludes archives even if mistakenly tracked.
    archive = root / "files" / "Archives" / "archived-code"
    archive.mkdir(parents=True)
    (archive / "retired.py").write_text("raise RuntimeError('archive')\n", encoding="utf-8")
    (root / "files" / "UI-Prototype-Screenshots").mkdir()
    (root / "files" / "UI-Prototype-Screenshots" / "shot.png").write_bytes(b"\x89PNG")
    # Folder-metadata artifacts a real OS drops just from browsing a folder in
    # Finder/Explorer -- gitignored, so a real dev checkout is never
    # guaranteed to be free of them at packaging time (v0.6.5 Phase 8: a real
    # Mac checkout that had simply been opened in Finder shipped
    # scripts/.DS_Store before this was caught).
    (root / "scripts" / ".DS_Store").write_bytes(b"\x00")
    (root / "scripts" / "Thumbs.db").write_bytes(b"\x00")
    # Everything above is committed -- forced past any ignore rule -- so the
    # name/suffix exclusions are proved on tracked junk too, not only on files
    # the tracked-only rule would already have dropped.
    commit_everything(root)
    return root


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


def commit_everything(root: Path) -> None:
    git(root, "init", "-q")
    git(root, "add", "-A", "-f")
    git(root, "commit", "-q", "-m", "fixture")


# --------------------------------------------------------------------------- #
# config.toml — the Phase 8 packaging requirement
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_each_archive_carries_config_toml_at_its_root_exactly_once(archives, os_name):
    assert names(archives[os_name]).count("config.toml") == 1


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_packaged_config_is_byte_identical_to_the_committed_file(archives, os_name):
    """Packaged, never regenerated — comments and all."""
    committed = (REPO_ROOT / "config.toml").read_bytes()
    with zipfile.ZipFile(archives[os_name]) as zf:
        assert zf.read("config.toml") == committed
    assert hashlib.sha256(committed).hexdigest() == hashlib.sha256(
        (REPO_ROOT / "config.toml").read_bytes()).hexdigest()


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_untracked_template_beside_it_is_still_absent(archives, os_name):
    """The real root carries ``config.toml`` and no template, and neither ships.

    The precondition changed with the repository, not with the requirement. Until
    2026-08-08 the maintainer's untracked ``config-template.toml`` sat beside
    ``config.toml`` and this test asserted that coexistence; the file has since
    been removed by instruction and must stay absent, so the precondition now
    asserts the current contract. The substantive assertion underneath is
    untouched: whatever the root holds, no archive may contain a template.

    ``os.listdir`` is used rather than ``Path.exists`` on purpose — a path lookup
    on NTFS and APFS is case-insensitive and would happily confirm a name that is
    not actually there.
    """
    entries = os.listdir(REPO_ROOT)
    assert "config.toml" in entries, (
        "the committed root config.toml must exist for this suite to mean anything")
    assert "config-template.toml" not in entries, (
        "the root config-template.toml must remain absent (v0.6.0 Drop 3 contract); "
        "it must never be recreated, staged, packaged or loaded")
    assert "config-template.toml" not in names(archives[os_name])


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_a_template_in_a_synthetic_root_is_excluded_by_scope(tmp_path, os_name):
    """Proved again where the fixture, not the repository, guarantees the file."""
    root = fake_repo(tmp_path / "repo")
    archive = build(root, tmp_path / "dist", os_name)
    members = names(archive)
    assert "config.toml" in members
    assert not any("config-template" in name for name in members)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_local_archives_are_excluded_even_if_tracked(tmp_path, os_name):
    root = fake_repo(tmp_path / "repo")
    archive = build(root, tmp_path / "dist", os_name)
    assert {name for name in names(archive) if name.startswith("files/")} == REFERENCE_MEMBERS
    assert not any("Archives" in Path(name).parts for name in names(archive))


def test_the_packager_never_names_the_template_at_all():
    """Excluded by explicit scope — not copied and then deleted.

    ``test_repository_contract`` already forbids the string anywhere under
    ``scripts/`` except the protected-path list; this states the packaging half
    of that contract in the place a future reader of ``release.py`` will look.
    """
    source = (UNIVERSAL / "shared" / "release.py").read_text(encoding="utf-8")
    assert "config-template" not in source
    assert "shutil" not in source and "copytree" not in source


def test_the_packaged_root_files_are_a_closed_named_set():
    """Root packaging is an enumerated list, not a directory walk.

    ``_write_archive`` is the one function that chooses members (v0.6.7 split it out of ``_package_os``, which now
    only stages, validates and publishes).
    """
    tree = ast.parse((UNIVERSAL / "shared" / "release.py").read_text(encoding="utf-8"))
    function = next(n for n in ast.walk(tree)
                    if isinstance(n, ast.FunctionDef) and n.name == "_write_archive")
    attributes = [n.attr for n in ast.walk(function) if isinstance(n, ast.Attribute)]
    assert "iterdir" not in attributes, "the repository root must never be walked"
    assert "walk" not in attributes
    assert attributes.count("rglob") == 1, "exactly one tree is walked: scripts/"


# --------------------------------------------------------------------------- #
# Archive shape
# --------------------------------------------------------------------------- #


def test_reference_assets_are_a_closed_allowlist_matching_production():
    from tts import chatterbox_synth as cbx
    from tts import clone_references as cr
    from tts import omnivoice_runtime as ov
    from tts import qwen3_runtime as rt
    from tts import voice_registry as vr

    assert len(release.REFERENCE_ASSETS) == len(set(release.REFERENCE_ASSETS)) == 18
    assert set(release.REFERENCE_ASSETS) == REFERENCE_MEMBERS
    # One authority: the packaged paths are exactly where the three engines look, six each, none shared.
    assert "/".join(vr.REFERENCE_DIRECTORY) == "files/Cloned-Voice-Uploads"
    chatterbox = {cbx.reference_source_path(v).relative_to(REPO_ROOT).as_posix() for v in cbx.REFERENCE_VOICES}
    qwen3 = {rt.reference_path(v).relative_to(REPO_ROOT).as_posix()
             for v in rt.QWEN3_VOICES if v.kind == rt.KIND_CLONE}
    omnivoice = {ov.reference_path(v).relative_to(REPO_ROOT).as_posix() for v in ov.OMNIVOICE_VOICES}
    assert len(chatterbox) == len(qwen3) == len(omnivoice) == 6 and chatterbox | qwen3 | omnivoice == REFERENCE_MEMBERS
    assert {"/".join(a.parts) for a in cr.load().values()} == REFERENCE_MEMBERS
    assert not any(LEGACY_REFERENCE_DIR in name for name in release.REFERENCE_ASSETS)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_bundled_wav_bytes_and_hashes_match_production(archives, os_name):
    from tts import chatterbox_synth as cbx
    from tts import clone_references as cr

    with zipfile.ZipFile(archives[os_name]) as zf:
        assert zf.testzip() is None
        assert {m for m in zf.namelist() if m.startswith("files/")} == REFERENCE_MEMBERS
        for asset in cr.load().values():  # all 18, each against the hash its engine is bound to
            member = "/".join(asset.parts)
            data = zf.read(member)
            assert data == (REPO_ROOT / member).read_bytes()
            assert hashlib.sha256(data).hexdigest() == asset.wav_sha256
        for voice in cbx.REFERENCE_VOICES.values():
            data = zf.read(cbx.reference_source_path(voice.voice_id).relative_to(REPO_ROOT).as_posix())
            assert hashlib.sha256(data).hexdigest() == voice.source_sha256


@pytest.mark.parametrize("action", ["delete", "untrack"])
def test_a_missing_or_untracked_engine_project_stops_the_build(tmp_path, action):
    root = fake_repo(tmp_path / "repo")
    name = release.ENGINE_PROJECT_FILES[-1]
    if action == "delete":
        (root / name).unlink()
    else:
        git(root, "rm", "--cached", "-q", "--", name)
        git(root, "commit", "-qm", "untrack the engine lock")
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
    assert not dist.exists() or not any(dist.iterdir())


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_archive_root_holds_only_the_approved_entries(archives, os_name):
    assert top_level(archives[os_name]) == ROOT_MEMBERS | {LAUNCHERS[os_name], "scripts", "files"}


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


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_scripts_tree_is_complete(archives, os_name):
    """Every source file the application needs, and no compiled leftovers.

    Mirrors ``release._is_excluded`` by importing its own exclusion sets
    rather than hand-copying them -- a hand-copied literal here is exactly
    how this test went stale of a real exclusion (v0.6.5 Phase 8: a real Mac
    checkout's stray ``.DS_Store`` was excluded from packaging by
    ``release.py`` before this test's own copy of the exclusion rule knew
    about it).
    """
    tracked = set(git(REPO_ROOT, "ls-files", "--", "scripts").splitlines())
    expected = {
        path.relative_to(REPO_ROOT).as_posix()
        for path in (REPO_ROOT / "scripts").rglob("*")
        if path.is_file()
        and path.relative_to(REPO_ROOT).as_posix() in tracked
        and not release.EXCLUDED_DIR_NAMES & set(path.relative_to(REPO_ROOT).parts)
        and path.suffix not in release.EXCLUDED_SUFFIXES
        and path.name not in release.EXCLUDED_FILE_NAMES
        and path.relative_to(REPO_ROOT).as_posix() not in release.DEVELOPER_ONLY_SCRIPTS
    }
    packaged = {name for name in names(archives[os_name]) if name.startswith("scripts/")}
    assert packaged == expected
    # v0.8.2 Phase 6 retired the pip-era package lists; every uv project ships instead (transitional rule 8).
    for retired in RETIRED_PACKAGE_LISTS:
        assert retired not in packaged and not (REPO_ROOT / retired).exists(), retired
    assert set(release.ENGINE_PROJECT_FILES) <= packaged
    assert "scripts/launcher.py" in packaged
    assert "scripts/verify.py" not in packaged  # a development gate since v0.6.7 (ACT67-AUD-012); gone from scripts/ since v0.7.2


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_version_in_the_archive_name_comes_from_version_py(archives, os_name):
    from shared.version import VERSION

    assert archives[os_name].name == f"AudiobookTool-{os_name}-{release.release_tag(VERSION)}.zip"


@pytest.mark.parametrize("version,tag", [("0.8.0", "v0.8.0"), ("0.8.1", "v0.8.1"), ("0.8.0+macos.1", "v0.8.0-macos.1")])
def test_an_archive_and_its_tag_never_carry_a_plus_sign(version, tag):
    """D16 (2026-11-20): GitHub rewrites ``+`` in asset names, so a version with build metadata is named after its tag."""
    assert release.release_tag(version) == tag


# --------------------------------------------------------------------------- #
# Nothing developer-side or runtime-side leaks
# --------------------------------------------------------------------------- #


LEAKY_PREFIXES = (
    ".venv/", ".git/", ".github/", ".claude/", ".codex/", "md-instructions/",
    "dist/", "test-logs/", "scripts/__pycache__/",
)
LEAKY_FRAGMENTS = (
    "__pycache__", ".pytest_cache", "settings.json", "cleanup-request", "cleanup-result",
    "cleanup-coordinator", "maintenance/", "UI-Prototype-Screenshots", "session.log",
    ".pyc", ".pyo", ".pyd", ".DS_Store", "Thumbs.db",
)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_no_developer_or_runtime_state_leaks(archives, os_name):
    assert {m for m in names(archives[os_name]) if m.startswith("files/")} == REFERENCE_MEMBERS
    for member in names(archives[os_name]):
        assert not member.startswith(LEAKY_PREFIXES), member
        for fragment in LEAKY_FRAGMENTS:
            assert fragment not in member, member


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_a_repository_full_of_state_still_ships_nothing_extra(tmp_path, os_name):
    """The synthetic root plants every forbidden artifact; none may appear."""
    root = fake_repo(tmp_path / "repo")
    members = names(build(root, tmp_path / "dist", os_name))
    # Each canonical reference exactly once; the planted, committed pre-v0.7.0 duplicates and MP3s never.
    assert sorted(m for m in members if m.startswith("files/")) == sorted(REFERENCE_MEMBERS)
    assert not any(m.startswith(LEGACY_REFERENCE_DIR) for m in members)
    for member in members:
        assert not member.startswith(LEAKY_PREFIXES), member
        for fragment in LEAKY_FRAGMENTS:
            assert fragment not in member, member
    assert members  # and it did package something


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_an_untracked_file_under_scripts_never_ships(tmp_path, os_name):
    """Only committed content ships (v0.6.6 Phase 11).

    Walking ``scripts/`` on disk used to package whatever happened to be there:
    the maintainer's local-only, never-committed ``scripts/project-status.py``
    landed in both archives. Uncommitted work -- notes, helpers, a stray ``.env``
    -- is not part of the product, whatever its name.
    """
    root = fake_repo(tmp_path / "repo")
    (root / "scripts" / "local-helper.py").write_text("x = 2\n", encoding="utf-8")
    (root / "scripts" / ".env").write_text("TOKEN=not-real\n", encoding="utf-8")
    members = names(build(root, tmp_path / "dist", os_name))
    assert "scripts/local-helper.py" not in members
    assert "scripts/.env" not in members
    assert "scripts/launcher.py" in members


def test_the_real_archives_carry_no_untracked_file(archives):
    tracked = set(git(REPO_ROOT, "ls-files", "--", "scripts").splitlines())
    for archive in archives.values():
        untracked = [m for m in names(archive) if m.startswith("scripts/") and m not in tracked]
        assert untracked == []


# --------------------------------------------------------------------------- #
# The GPL-3.0 text ships with every archive (v0.8.0 macOS Revision 1)
# --------------------------------------------------------------------------- #


def test_the_committed_license_is_the_canonical_gpl3_text_byte_for_byte():
    data = (REPO_ROOT / "LICENSE").read_bytes()
    assert hashlib.sha256(data).hexdigest() == GPL3_SHA256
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
    assert release.ROOT_FILES == ("README.md", "config.toml", "LICENSE", "pyproject.toml", "uv.lock")


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_each_archive_carries_the_uv_provisioning_inputs_byte_for_byte(archives, os_name):
    """v0.8.2 Phase 4: without the project, its lock, the Python download pin and the uv runner a copy cannot build
    its environment. They ship as committed; no environment, cache, uv or interpreter ever does. v0.8.2 Phase 5A: the
    same for every engine's own uv project (Qwen3: ``scripts/tts/engines/qwen3``), which Install / repair syncs."""
    shipped = names(archives[os_name])
    with zipfile.ZipFile(archives[os_name]) as zf:
        for name in ("pyproject.toml", "uv.lock", "scripts/shared/python-downloads.json",
                     "scripts/shared/uv_runner.py", "scripts/shared/app_python.py", *release.ENGINE_PROJECT_FILES):
            assert shipped.count(name) == 1, name
            assert zf.read(name).replace(b"\r\n", b"\n") == (REPO_ROOT / name).read_bytes().replace(b"\r\n", b"\n"), name
    stage0 = {"Windows": ("scripts/shared/bootstrap_host.ps1", "scripts/shared/bootstrap_host_fallback.cmd"),
              "MacOS": ("scripts/shared/bootstrap_host_macos.sh",)}[os_name]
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
        assert data == (REPO_ROOT / "LICENSE").read_bytes(), "the member is the committed file, byte for byte"
        assert hashlib.sha256(data).hexdigest() == GPL3_SHA256
        assert zf.getinfo("LICENSE").file_size == len(data) and zf.testzip() is None


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_license_is_not_executable_and_is_not_a_link(archives, os_name):
    with zipfile.ZipFile(archives[os_name]) as zf:
        mode = zf.getinfo("LICENSE").external_attr >> 16
    assert mode in (0, 0o100644, 0o100666, 0o100664) or not (mode & 0o111), oct(mode)
    assert (mode & 0o170000) != 0o120000


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_license_does_not_displace_the_other_root_members(archives, os_name):
    assert {n for n in names(archives[os_name]) if "/" not in n} == ROOT_MEMBERS | {LAUNCHERS[os_name]}


@pytest.mark.parametrize("action", ["delete", "untrack"])
def test_the_license_cannot_be_missing_or_untracked(tmp_path, action):
    root = fake_repo(tmp_path / "repo")
    if action == "delete":
        (root / "LICENSE").unlink()
    else:
        git(root, "rm", "--cached", "--", "LICENSE")
        git(root, "commit", "-qm", "untrack the licence in the fixture")
    dist = tmp_path / "dist"
    assert run_main(root, dist) != 0
    assert not dist.exists() or not any(dist.iterdir())


def test_the_readme_points_at_the_bundled_license_and_that_link_resolves():
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "](LICENSE)" in readme
    assert (REPO_ROOT / "LICENSE").is_file()


def test_packaging_outside_a_git_checkout_is_refused(tmp_path):
    """Fail closed: without git there is no way to tell committed from local."""
    root = tmp_path / "plain"
    (root / "scripts").mkdir(parents=True)
    (root / "scripts" / "launcher.py").write_text("x = 1\n", encoding="utf-8")
    for name in (*ROOT_MEMBERS, *LAUNCHERS.values()):
        (root / name).write_text("x\n", encoding="utf-8")
    with pytest.raises(release.ReleaseError):
        build(root, tmp_path / "dist", "Windows")
    assert not (tmp_path / "dist").exists() or not any((tmp_path / "dist").iterdir())


def run_main(root: Path, dist: Path, os_names=OS_NAMES) -> int:
    """``release.main()`` on a fake repository. By default both platforms, so the two-archive all-or-nothing
    transaction stays covered; the shipped default (v0.8.1: Windows and macOS) is pinned separately."""
    saved = (release.REPO_ROOT, release.SCRIPTS_DIR, release.DIST_DIR, release.RELEASE_OS_NAMES)
    release.REPO_ROOT, release.SCRIPTS_DIR, release.DIST_DIR = root, root / "scripts", dist
    release.RELEASE_OS_NAMES = tuple(os_names)
    try:
        return release.main()
    finally:
        release.REPO_ROOT, release.SCRIPTS_DIR, release.DIST_DIR, release.RELEASE_OS_NAMES = saved


@pytest.mark.parametrize("edited", [
    "scripts/launcher.py", "README.md", "config.toml", "LICENSE", "pyproject.toml", "uv.lock",
    "Setup_and_Run-audiobook-creation-tool.bat",
    "Setup_and_Run-audiobook-creation-tool.command",
] + sorted(REFERENCE_MEMBERS))
def test_the_release_build_refuses_uncommitted_changes(tmp_path, edited):
    """A release archive is the committed state, never a dirty working tree."""
    root = fake_repo(tmp_path / "repo")
    (root / edited).write_text("edited, not committed\n", encoding="utf-8")
    assert run_main(root, tmp_path / "dist") != 0
    assert not (tmp_path / "dist").exists() or not any((tmp_path / "dist").iterdir())


def test_a_staged_but_uncommitted_change_is_refused_too(tmp_path):
    root = fake_repo(tmp_path / "repo")
    (root / "scripts" / "launcher.py").write_text("x = 3\n", encoding="utf-8")
    git(root, "add", "scripts/launcher.py")
    assert run_main(root, tmp_path / "dist") != 0


# --------------------------------------------------------------------------- #
# Developer mode never ships (v0.7.0 P03D)
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("config_text", [
    '[project]\nname = "x"\n',                                              # no [development] section
    '[project]\nname = "x"\n\n[development]\n',                              # the key is missing
    '[project]\nname = "x"\n\n[development]\ndeveloper_mode = true\n',       # a developer's local switch
    '[project]\nname = "x"\n\n[development]\ndeveloper_mode = "false"\n',    # a string is not the boolean
    '[project]\nname = "x"\n\n[development]\ndeveloper_mode = 0\n',
    '[project]\nname = "x"\ndevelopment = "developer_mode = false"\n',      # not a section
    'this is [[ not toml\n',
], ids=["no-section", "no-key", "true", "string", "integer", "not-a-table", "malformed"])
def test_a_checkout_that_does_not_ship_developer_mode_false_is_refused(tmp_path, config_text):
    root = fake_repo(tmp_path / "repo", config_text=config_text)
    for os_name in OS_NAMES:
        with pytest.raises(release.ReleaseError, match="config.toml"):
            build(root, tmp_path / "dist", os_name)
    assert run_main(root, tmp_path / "dist") != 0
    assert not list((tmp_path / "dist").glob("*.zip"))
    assert_no_staging_left(tmp_path / "dist")


def test_the_finished_archive_is_checked_for_developer_mode_false_too(tmp_path, monkeypatch):
    """Not only the source: the config.toml member each archive actually carries is re-read before publication."""
    root = fake_repo(tmp_path / "repo")
    seen = []
    real = release._refuse_developer_mode
    monkeypatch.setattr(release, "_refuse_developer_mode", lambda data, where: (seen.append((where, data)), real(data, where)))
    build(root, tmp_path / "dist", "Windows")
    assert [where for where, _ in seen] == ["the checkout", f"AudiobookTool-Windows-{release.release_tag()}.zip"]
    assert seen[1][1] == (root / "config.toml").read_bytes()
    with pytest.raises(release.ReleaseError, match="found True"):
        real(SHIPPABLE_CONFIG.replace("false", "true").encode("utf-8"), "an archive")


def test_the_committed_config_toml_ships_developer_mode_false():
    """O: the real root file, byte for byte what both archives carry, says exactly ``developer_mode = false``."""
    release._refuse_developer_mode((REPO_ROOT / "config.toml").read_bytes(), "the repository")
    data = tomllib.loads((REPO_ROOT / "config.toml").read_text(encoding="utf-8"))
    assert data["development"] == {"developer_mode": False}


def test_a_clean_checkout_builds_both_archives(tmp_path):
    root = fake_repo(tmp_path / "repo")
    (root / "scripts" / "local-helper.py").write_text("x = 2\n", encoding="utf-8")
    assert run_main(root, tmp_path / "dist") == 0
    built = sorted(p.name for p in (tmp_path / "dist").iterdir())
    # The name carries the packager's own VERSION, read once at import.
    assert built == [f"AudiobookTool-MacOS-{release.release_tag()}.zip",
                     f"AudiobookTool-Windows-{release.release_tag()}.zip"]
    assert "scripts/local-helper.py" not in names(tmp_path / "dist" / built[0])


# --------------------------------------------------------------------------- #
# The launchers, byte for byte
# --------------------------------------------------------------------------- #


def test_the_windows_launcher_ships_with_crlf_line_endings(archives):
    """cmd.exe misparses labels and blocks in an LF-only batch file."""
    with zipfile.ZipFile(archives["Windows"]) as zf:
        data = zf.read(LAUNCHERS["Windows"])
    assert data.count(b"\n") > 0
    assert data.count(b"\n") == data.count(b"\r\n")


def test_the_macos_launcher_ships_lf_only_with_its_shebang(archives):
    """A stray CR breaks bash with 'bad interpreter' / 'command not found'."""
    with zipfile.ZipFile(archives["MacOS"]) as zf:
        data = zf.read(LAUNCHERS["MacOS"])
    assert data.startswith(b"#!/bin/bash\n")
    assert b"\r" not in data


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
    managed = "files/runtime-data/uv/python/cpython-3.12.15-macos-aarch64-none/bin/python3.12"
    for relative in (".venv/bin/python", managed, "shim-bin/python3.12"):
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(shim, encoding="utf-8", newline="\n")
        path.chmod(0o755)
    stage0 = root / "scripts" / "shared" / "bootstrap_host_macos.sh"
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


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_maintenance_state_can_never_be_packaged(archives, os_name):
    """Cleanup state lives under ``files/runtime-data/``, which is out of scope."""
    from shared import cleanup_state

    assert cleanup_state.STATE_DIR_PARTS[0] == "files"
    members = names(archives[os_name])
    assert {member for member in members if member.startswith("files/")} == REFERENCE_MEMBERS
    for filename in cleanup_state.STATE_FILENAMES:
        assert not any(member.endswith(filename) for member in members), filename


# --------------------------------------------------------------------------- #
# Extraction safety
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_no_member_is_absolute_traversing_or_duplicated(archives, os_name):
    members = names(archives[os_name])
    assert len(members) == len(set(members)), "duplicate member"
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
    assert (target / "config.toml").read_bytes() == (REPO_ROOT / "config.toml").read_bytes()
    assert (target / "scripts" / "launcher.py").is_file()


# --------------------------------------------------------------------------- #
# Determinism and the dev-only boundary
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_two_builds_produce_the_same_manifest(tmp_path, os_name):
    """Names, order, sizes and CRCs are stable; only zip metadata may differ."""
    def manifest(dist_name):
        archive = build(REPO_ROOT, tmp_path / dist_name, os_name)
        with zipfile.ZipFile(archive) as zf:
            return [(i.filename, i.file_size, i.CRC) for i in zf.infolist()]

    assert manifest("one") == manifest("two")


def test_the_packager_is_never_imported_by_the_application():
    """Nothing the launcher can reach may pull in the build helper."""
    offenders = []
    for path in application_python_files(UNIVERSAL):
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
    """It depends only on the stdlib plus the version constant."""
    tree = ast.parse((UNIVERSAL / "shared" / "release.py").read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            imported.add((node.module or "").split(".")[0])
    # subprocess is for git alone: v0.6.6 Phase 11 packages only committed files. os/tempfile/zlib are the
    # v0.6.7 no-replace staging, link-based publication and per-member CRC validation; tomllib reads config.toml's
    # developer_mode (v0.7.0 P03D). v0.8.2 Phase 5A: the engine registry (standard library only) names the environment
    # folders and the engine projects -- that one module of the application, and nothing else of it.
    assert imported <= {"__future__", "subprocess", "sys", "zipfile", "pathlib", "version",
                        "os", "tempfile", "zlib", "tomllib", "tts"}
    application = {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                   and (node.module or "").split(".")[0] == "tts"}
    assert application == {"tts.engines"} and "from tts.engines import registry" in \
        (UNIVERSAL / "shared" / "release.py").read_text(encoding="utf-8")


def test_building_is_not_part_of_application_startup():
    """The launcher never builds, and the packager only runs as ``__main__``."""
    launcher = (UNIVERSAL / "launcher.py").read_text(encoding="utf-8")
    assert "release" not in launcher and "zipfile" not in launcher
    source = (UNIVERSAL / "shared" / "release.py").read_text(encoding="utf-8")
    assert source.rstrip().endswith("raise SystemExit(main())")
    assert '__name__ == "__main__"' in source


# --------------------------------------------------------------------------- #
# Existing archives are never replaced (v0.6.7, audit ACT67-AUD-001)
# --------------------------------------------------------------------------- #


def archive_name(os_name: str) -> str:
    return f"AudiobookTool-{os_name}-{release.release_tag()}.zip"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def occupy(dist: Path, os_name: str, payload: bytes = b"published release bytes") -> Path:
    dist.mkdir(parents=True, exist_ok=True)
    path = dist / archive_name(os_name)
    path.write_bytes(payload + os_name.encode())
    return path


def assert_no_staging_left(dist: Path) -> None:
    assert [p.name for p in dist.iterdir() if p.name.startswith(".staging-")] == []


@pytest.mark.parametrize("occupied", [("Windows",), ("MacOS",), ("Windows", "MacOS")])
def test_an_occupied_destination_refuses_the_whole_build_and_keeps_its_bytes(tmp_path, occupied):
    """One occupied platform blocks both: nothing is deleted, nothing new appears."""
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    before = {name: sha(occupy(dist, name)) for name in occupied}
    (dist / "AudiobookTool-Windows-v0.0.1.zip").write_bytes(b"an older release")
    assert run_main(root, dist) != 0
    assert {name: sha(dist / archive_name(name)) for name in occupied} == before
    for name in set(OS_NAMES) - set(occupied):
        assert not (dist / archive_name(name)).exists()
    assert (dist / "AudiobookTool-Windows-v0.0.1.zip").read_bytes() == b"an older release"
    assert_no_staging_left(dist)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_a_single_platform_build_refuses_an_occupied_destination(tmp_path, os_name):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    before = sha(occupy(dist, os_name))
    with pytest.raises(release.ReleaseError, match="never replaced"):
        build(root, dist, os_name)
    assert sha(dist / archive_name(os_name)) == before


def test_a_folder_at_the_destination_counts_as_occupied(tmp_path):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    (dist / archive_name("MacOS")).mkdir(parents=True)
    (dist / archive_name("MacOS") / "keep.txt").write_text("keep", encoding="utf-8")
    assert run_main(root, dist) != 0
    assert (dist / archive_name("MacOS") / "keep.txt").read_text(encoding="utf-8") == "keep"
    assert not (dist / archive_name("Windows")).exists()


def wrap(monkeypatch, name, after):
    """Run release.<name> for real, then ``after(os_name_or_args, result)``."""
    real = getattr(release, name)

    def wrapper(*args, **kwargs):
        result = real(*args, **kwargs)
        after(args, result)
        return result

    monkeypatch.setattr(release, name, wrapper)


def test_an_interrupted_write_publishes_nothing(tmp_path, monkeypatch):
    """The second platform dies mid-archive: the first, already staged, must not be published either."""
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    real = release._write_executable

    def dying(zf, src, arcname):
        if arcname.endswith(".command"):
            raise OSError("simulated: disk full while writing")
        return real(zf, src, arcname)

    monkeypatch.setattr(release, "_write_executable", dying)
    with pytest.raises(OSError, match="disk full"):
        run_main(root, dist)
    assert sorted(p.name for p in dist.iterdir()) == []


def test_a_keyboard_interrupt_mid_build_leaves_existing_archives_alone(tmp_path, monkeypatch):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    unrelated = dist / "AudiobookTool-Windows-v0.0.1.zip"
    dist.mkdir()
    unrelated.write_bytes(b"older")

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(release, "_validate_archive", interrupted)
    with pytest.raises(KeyboardInterrupt):
        run_main(root, dist)
    assert sorted(p.name for p in dist.iterdir()) == [unrelated.name]
    assert unrelated.read_bytes() == b"older"


def test_a_truncated_archive_fails_validation_and_is_not_published(tmp_path, monkeypatch):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"

    def truncate(args, result):
        path = args[1]
        path.write_bytes(path.read_bytes()[:-200])

    wrap(monkeypatch, "_write_archive", truncate)
    assert run_main(root, dist) != 0
    assert sorted(p.name for p in dist.iterdir()) == []


def test_a_source_changed_during_the_build_fails_validation(tmp_path, monkeypatch):
    """A member that no longer equals its source is caught by the per-member check, not just the CRC scan."""
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"

    def edit_source(args, result):
        (root / "scripts" / "launcher.py").write_text("x = 'changed after writing'\n", encoding="utf-8")

    wrap(monkeypatch, "_write_archive", edit_source)
    assert run_main(root, dist) != 0
    assert sorted(p.name for p in dist.iterdir()) == []


@pytest.mark.parametrize("racer", OS_NAMES)
def test_a_destination_created_during_the_build_is_never_overwritten(tmp_path, monkeypatch, racer):
    """The preflight passed, then someone else wrote the archive. Their bytes win; this build publishes nothing."""
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    foreign = b"written by a concurrent build"

    def race(args, result):
        if args[2] == release.ENTRY_FILES["MacOS"]:  # after the last validation, just before publication
            (dist / archive_name(racer)).write_bytes(foreign)

    wrap(monkeypatch, "_validate_archive", race)
    assert run_main(root, dist) != 0
    assert (dist / archive_name(racer)).read_bytes() == foreign
    other = next(name for name in OS_NAMES if name != racer)
    # Windows is published first; when MacOS loses the race its link is withdrawn again.
    assert not (dist / archive_name(other)).exists()
    assert_no_staging_left(dist)


def test_a_drive_without_hard_links_publishes_nothing(tmp_path, monkeypatch):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"

    def no_links(src, dst):
        raise OSError(1, "simulated: hard links not supported")

    monkeypatch.setattr(release.os, "link", no_links)
    assert run_main(root, dist) != 0
    assert sorted(p.name for p in dist.iterdir()) == []


def test_a_successful_build_validates_publishes_and_cleans_up(tmp_path):
    root = fake_repo(tmp_path / "repo")
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "AudiobookTool-MacOS-v0.0.1.zip").write_bytes(b"older")
    assert run_main(root, dist) == 0
    assert sorted(p.name for p in dist.iterdir()) == sorted(
        ["AudiobookTool-MacOS-v0.0.1.zip", *(archive_name(n) for n in OS_NAMES)])
    assert (dist / "AudiobookTool-MacOS-v0.0.1.zip").read_bytes() == b"older"
    for os_name in OS_NAMES:
        with zipfile.ZipFile(dist / archive_name(os_name)) as zf:
            assert zf.testzip() is None
            assert zf.getinfo(LAUNCHERS[os_name]).external_attr >> 16 == 0o100755
    # A second run of the same version refuses rather than replacing what the first published.
    first = {n: sha(dist / archive_name(n)) for n in OS_NAMES}
    assert run_main(root, dist) != 0
    assert {n: sha(dist / archive_name(n)) for n in OS_NAMES} == first


# --------------------------------------------------------------------------- #
# Developer entry points stay behind; everything the app runs ships (v0.6.7, audit ACT67-AUD-012)
# --------------------------------------------------------------------------- #
def test_the_developer_only_exclusion_is_exactly_two_tracked_files():
    tracked = set(git(REPO_ROOT, "ls-files", "--", "scripts").splitlines())
    assert release.DEVELOPER_ONLY_SCRIPTS == {"scripts/shared/release.py", "scripts/tts/generate_voice_samples.py"}
    assert release.DEVELOPER_ONLY_SCRIPTS <= tracked, "a stale name here would hide a rename"


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_the_verification_gate_and_every_development_tree_stay_out_of_the_archive(archives, os_name):
    """v0.7.2 moved the gate under files/dev-work, which ships by construction: only a closed list is taken from files/."""
    packaged = names(archives[os_name])
    assert not [name for name in packaged if "verification-gate" in name or "dev-work" in name or "feature-map" in name]
    assert not [name for name in packaged if name.startswith(("files/tests/", "files/dev-tools/", "files/plans/", "md-instructions/"))]
    assert not [name for name in packaged if name.rsplit("/", 1)[-1] in ("verify.py", "gate_session_probe.py", "gate_locator.py")]
    reference = [name for name in packaged if name.startswith("files/")]
    assert reference and all(name.startswith("files/Cloned-Voice-Uploads/") for name in reference)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_developer_entry_points_never_ship(archives, os_name):
    assert not release.DEVELOPER_ONLY_SCRIPTS & set(names(archives[os_name]))


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_every_tool_and_the_qwen3_worker_still_ship(archives, os_name):
    import launcher

    members = set(names(archives[os_name]))
    assert len(launcher.TOOLS) == 6
    for spec in launcher.TOOLS:
        assert "scripts/" + spec.module.replace(".", "/") + ".py" in members, spec.module
    for required in ("scripts/launcher.py", *release.ENGINE_PROJECT_FILES,
                     "scripts/tts/qwen3_worker.py", "scripts/tts/qwen3_runtime.py", "scripts/tts/qwen3_models.json",
                     "scripts/tts/voice_registry.py", "scripts/shared/bootstrap.py", "scripts/shared/bootstrap_host.ps1"):
        assert required in members, required
    assert any(m.startswith("scripts/tts/speech/data/") for m in members)


@pytest.mark.parametrize("os_name", OS_NAMES)
def test_no_packaged_module_imports_a_developer_entry_point(archives, os_name):
    dev_modules = {Path(p).stem for p in release.DEVELOPER_ONLY_SCRIPTS}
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
    import re

    with zipfile.ZipFile(archives[os_name]) as zf:
        members = set(zf.namelist())
        readme = zf.read("README.md").decode("utf-8")
    targets = re.findall(r"\]\(([^)\s]+)\)", readme)
    assert targets
    relative = [t for t in targets if not re.match(r"^(https?:|mailto:|#)", t)]
    missing = [t for t in relative if t.split("#")[0] not in members]
    assert missing == [], f"links that are dead once extracted: {missing}"


def test_the_readme_gallery_link_points_at_the_same_ref_as_the_preview_downloads():
    """Both move together at the owner's merge decision; until then they must not disagree."""
    import importlib.util
    import re

    spec = importlib.util.spec_from_file_location("voice_previews_ref", REPO_ROOT / "files/dev-tools/voice_previews.py")
    text = (REPO_ROOT / "files" / "dev-tools" / "voice_previews.py").read_text(encoding="utf-8")
    raw_base = re.search(r'^RAW_BASE = "([^"]+)"', text, re.M).group(1)
    raw_ref = re.match(r"https://github\.com/elmatthe/audiobook-creation-tool/raw/(.+)/files/voice-previews/$", raw_base)
    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    gallery = re.search(r"\[voice previews\]\((https://github\.com/elmatthe/audiobook-creation-tool/blob/(.+?)"
                        r"/files/voice-previews/README\.md)\)", readme)
    assert spec is not None and raw_ref and gallery
    assert gallery.group(2) == raw_ref.group(1)


def test_the_ordinary_shared_build_produces_the_windows_and_macos_archives(tmp_path):
    """v0.8.1 is one shared source for both platforms again (0.8.0+macos.1, D16, was the macOS-only revision)."""
    source = Path(release.__file__).read_text(encoding="utf-8")
    assert 'RELEASE_OS_NAMES = ("Windows", "MacOS")' in source and "_package(RELEASE_OS_NAMES)" in source
    root = fake_repo(tmp_path / "repo")
    assert run_main(root, tmp_path / "dist", os_names=release.RELEASE_OS_NAMES) == 0
    assert sorted(p.name for p in (tmp_path / "dist").glob("*.zip")) == sorted(
        f"AudiobookTool-{os_name}-{release.release_tag()}.zip" for os_name in ("Windows", "MacOS"))
