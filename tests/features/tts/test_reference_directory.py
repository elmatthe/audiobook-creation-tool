"""The clone reference recordings live in ``files/Cloned-Voice-Uploads/<Engine>/`` and nowhere else.

v0.7.0 P03A moved the six shared WAVs here from ``files/Chatterbox-Voice-Uploads/``. v0.8.0 (owner decision 2026-11-13)
gave every cloned engine its own six recordings in its own folder, named for the engine: the six original recordings
became Qwen3's alone (a scoped ``git mv``; bytes and hashes unchanged), and Chatterbox and OmniVoice got the owner's new
recordings. v0.9.0 P01-C removed Qwen3-TTS and its six recordings, and P01-D removed Chatterbox Turbo and its six: one
engine folder (OmniVoice) and 6 recordings remain. Resolution is canonical-only: nothing looks in the pre-v0.7.0 folder,
at a loose file in the reference folder's root, or in a removed engine's leftover folder. A missing canonical file is
"setup required"; a canonical file with the wrong bytes fails closed -- a good copy elsewhere is never used to hide
either.
"""
from __future__ import annotations

import ast
import builtins
import hashlib
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from source_probe import application_python_files  # noqa: E402
from act.features.tts.engines.omnivoice import runtime as ov  # noqa: E402
from act.runtime import support as runtime_support
from act.features.tts import voices as vr  # noqa: E402

CANONICAL = ("src", "act", "resources", "voices")
LEGACY = ("files", "Chatterbox-Voice-Uploads")
VOICES = ("Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4")

#: Written out literally (recomputed from the files, never copied from the code under test): engine folder, voice,
#: content SHA-256.
HASHES = {
    "OmniVoice": ("438329e6c39917b55a6833b0a1244c7375bf17a61580c3dc07b6098743d13249",
                  "909a0ea7935385792075771291fd1aa922c22e3a0756fb6210f0b69830141861",
                  "7753385380675913f0b97c5a03ca6d63702dec13c4905d7f014dc45ef7b1ccf7",
                  "0b2918438b877bbe35ff38d590adca2af00e213219588bbc39ad5505f4c5b678",
                  "5dc34276f15cb42b9a3a04dc67c6bc1fba1f3511c979c0ea81bc6751aa885b89",
                  "31d7305ce0257a56599607e575679763c49ce3ecd5541d81c6e6b877002d1d3d"),
}
BACKEND_OF = {"OmniVoice": "omnivoice"}
#: (engine folder, voice id, basename, sha) for all 6.
ROWS = [(folder, f"{BACKEND_OF[folder]}-{voice.lower().replace(' ', '-')}", f"{folder} - {voice}.wav", HASHES[folder][i])
        for folder in ("OmniVoice",) for i, voice in enumerate(VOICES)]
#: Leftover folders of the removed engines (v0.9.0 P01-C, P01-D): never looked in.
RETIRED_FOLDERS = ("Chatterbox", "Qwen3")
IDS = [row[1] for row in ROWS]


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def resolve(folder: str, voice_id: str) -> Path:
    """Where the engine itself says this voice's recording is."""
    return ov.reference_path(ov.get_voice(voice_id))


def status(folder: str, voice_id: str) -> tuple[bool, str]:
    return ov.reference_status(ov.get_voice(voice_id))


# --------------------------------------------------------------------------- #
# The real checkout
# --------------------------------------------------------------------------- #
def test_the_registry_names_the_canonical_folder_and_one_folder_per_cloned_engine():
    assert vr.REFERENCE_DIRECTORY == CANONICAL
    assert vr.REFERENCE_FOLDERS == {"omnivoice": "OmniVoice"}


@pytest.mark.parametrize("folder, voice_id, name, sha", ROWS, ids=IDS)
def test_each_engine_resolves_its_own_canonical_recording_with_the_approved_hash(folder, voice_id, name, sha):
    expected = REPO_ROOT.joinpath(*CANONICAL, folder.lower(), name)
    assert resolve(folder, voice_id) == expected
    assert vr.reference_recording_parts(BACKEND_OF[folder], voice_id) == (*CANONICAL, folder.lower(), name)
    assert _sha(expected) == sha
    assert status(folder, voice_id) == (True, "ok")


def test_no_two_voices_share_a_recording():
    """The six OmniVoice clones read six different files with six hashes."""
    paths = {resolve(folder, voice_id) for folder, voice_id, _n, _s in ROWS}
    assert len(paths) == 6 and len({_sha(p) for p in paths}) == 6
    assert len({ov.get_voice(voice_id).reference_sha256 for _f, voice_id, _n, _s in ROWS}) == 6


def test_the_canonical_folder_holds_exactly_the_omnivoice_folder_and_its_6_wavs():
    """Tracked content only: a removed engine's folder may survive in an owner's copy (ignored), never in the tree."""
    root = REPO_ROOT.joinpath(*CANONICAL)
    tracked = [p for p in root.iterdir() if p.name not in RETIRED_FOLDERS]
    assert sorted(p.name for p in tracked) == ["omnivoice"], "nothing loose"
    found = sorted(p.relative_to(root).as_posix() for p in (root / "omnivoice").rglob("*.wav"))
    assert found == sorted(f"{folder.lower()}/{name}" for folder, _v, name, _s in ROWS)
    assert len({_sha(root / f) for f in found}) == 6


def test_no_reference_wav_remains_at_the_pre_v070_path_or_the_old_shared_names():
    """The old folder may still hold the owner's ignored MP3 originals; it must hold none of the WAVs."""
    legacy = REPO_ROOT.joinpath(*LEGACY)
    if legacy.is_dir():
        assert not any((legacy / row[2]).exists() for row in ROWS)
    root = REPO_ROOT.joinpath(*CANONICAL)
    assert not any((root / f"Chatterbox - {voice}.wav").exists() for voice in VOICES), "the shared v0.7 names are gone"


# --------------------------------------------------------------------------- #
# Canonical-only resolution, on a fake root (negative controls)
# --------------------------------------------------------------------------- #
@pytest.fixture
def fake_root(tmp_path, monkeypatch):
    """A fake repository root for the cloned engine, with no recordings in it yet."""
    (tmp_path / "scripts").mkdir()
    (tmp_path / "files").mkdir()
    monkeypatch.setattr(runtime_support, "repo_root", lambda: tmp_path)
    monkeypatch.setattr(ov, "repo_root", lambda: tmp_path)
    return tmp_path


def _real(row) -> bytes:
    return REPO_ROOT.joinpath(*CANONICAL, row[0].lower(), row[2]).read_bytes()


def _plant(root: Path, where, data_for) -> None:
    """Write every row's file at ``where(row)`` (a tuple of parts under *root*)."""
    for row in ROWS:
        target = root.joinpath(*where(row))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data_for(row))


def canonical(row):
    return (*CANONICAL, row[0].lower(), row[2])


def legacy(row):
    return (*LEGACY, row[2])


def loose(row):
    """At the reference folder's root, as the v0.7 shared copies were."""
    return (*CANONICAL, row[2])


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_a_good_copy_elsewhere_is_never_used_when_the_canonical_recording_is_missing(fake_root, row):
    _plant(fake_root, legacy, _real)
    _plant(fake_root, loose, _real)
    folder, voice_id, _name, _sha256 = row
    ok, reason = status(folder, voice_id)
    assert not ok and ("not present" in reason or reason.startswith("Setup required"))


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_a_corrupt_canonical_recording_fails_closed_despite_good_copies_elsewhere(fake_root, row):
    _plant(fake_root, legacy, _real)
    _plant(fake_root, loose, _real)
    _plant(fake_root, canonical, lambda r: _real(r)[:-1] + bytes([_real(r)[-1] ^ 0xFF]))
    folder, voice_id, _name, _sha256 = row
    ok, reason = status(folder, voice_id)
    assert not ok and "does not match" in reason


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_another_voices_recording_is_never_accepted_in_place_of_its_own(fake_root, row):
    """Planting another voice's genuine recording under this voice's name fails closed (hash), never clones it. (Until
    v0.9.0 P01-D this planted the same speaker's Chatterbox recording.)"""
    folder, voice_id, name, _sha256 = row
    other = ROWS[(ROWS.index(row) + 1) % len(ROWS)]
    _plant(fake_root, canonical, _real)
    fake_root.joinpath(*CANONICAL, folder.lower(), name).write_bytes(_real(other))
    ok, reason = status(folder, voice_id)
    assert not ok and "does not match" in reason


@pytest.mark.parametrize("row", ROWS, ids=IDS)
def test_the_canonical_copy_resolves_and_no_other_location_is_opened(fake_root, monkeypatch, row):
    _plant(fake_root, legacy, lambda r: b"stale")
    _plant(fake_root, loose, lambda r: b"stale")
    _plant(fake_root, canonical, _real)
    opened: list[str] = []
    real_open = builtins.open
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: (opened.append(str(f)), real_open(f, *a, **k))[1])
    folder, voice_id, name, _sha256 = row
    assert resolve(folder, voice_id) == fake_root.joinpath(*CANONICAL, folder.lower(), name)
    assert status(folder, voice_id) == (True, "ok")
    monkeypatch.setattr(builtins, "open", real_open)
    recordings = [p for p in opened if p.endswith(".wav")]
    assert recordings and all(Path(p) == fake_root.joinpath(*CANONICAL, folder.lower(), name) for p in recordings)


def test_an_arbitrary_extra_upload_is_never_discovered(fake_root):
    _plant(fake_root, canonical, _real)
    root = fake_root.joinpath(*CANONICAL)
    (root / "omnivoice" / "OmniVoice - Female 1 (copy).wav").write_bytes(_real(ROWS[0]))
    (root / "omnivoice" / "Female-1.mp3").write_bytes(b"mp3")
    for retired in RETIRED_FOLDERS:  # leftover folders of the removed engines (v0.9.0 P01-C, P01-D): never looked in
        (root / retired).mkdir()
        (root / retired / f"{retired} - Female 1.wav").write_bytes(_real(ROWS[0]))
    (root / "Extra.wav").write_bytes(b"x")
    assert {resolve(folder, voice_id) for folder, voice_id, _n, _s in ROWS} == {
        root / folder.lower() / name for folder, _v, name, _s in ROWS}


# --------------------------------------------------------------------------- #
# One authority in the application source (AST, not substrings)
# --------------------------------------------------------------------------- #
def _docstring_nodes(tree: ast.AST) -> set[int]:
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                found.add(id(first.value))
    return found


def _code_strings(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docs = _docstring_nodes(tree)
    return [node.value for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docs]


def test_no_application_code_names_the_pre_v070_folder():
    offenders = [p.relative_to(REPO_ROOT).as_posix() for p in application_python_files()
                 if any("Chatterbox-Voice-Uploads" in s for s in _code_strings(p))]
    assert offenders == []


def test_only_the_registry_and_the_packager_name_the_canonical_folder():
    """The production registry owns the current path, and the packager names the same folder only to read the
    application's own list of the recordings in it (v0.9.0 P04-E: its historical named allowlist under
    ``files/Cloned-Voice-Uploads/OmniVoice`` is gone; the recordings ship with ``src/act``)."""
    import release  # files/dev-tools/release.py since v0.9.0 P04-E

    assert vr.REFERENCE_DIRECTORY == CANONICAL
    assert release.CLONE_REFERENCE_ROOT == "/".join(CANONICAL) and not hasattr(release, "REFERENCE_ASSETS")
    import ast

    tree = ast.parse(Path(release.__file__).read_text(encoding="utf-8"))
    documented = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and ast.get_docstring(node) is not None}
    named = [node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)
             and id(node) not in documented and "Cloned-Voice-Uploads" in node.value]
    assert named == [], "the packager's code names no recording folder of its own (its docstring keeps the history)"
    assert not [p for p in application_python_files()
                if any("Cloned-Voice-Uploads" in s for s in _code_strings(p))]
