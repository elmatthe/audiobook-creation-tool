"""qwen3_runtime.py — what the Qwen3-TTS voices need on this computer, and whether it is there.

Qwen3-TTS cannot live in the application's own environment: its package pins ``transformers==4.57.3`` while the
application pins 5.2.0. It therefore runs in a **second, isolated environment** inside a worker subprocess
(``qwen3_worker.py``), one subprocess per source file. Since v0.8.2 Phase 5A that environment is installed by uv at
``.venv-engines/qwen3`` -- a sibling of the app's ``.venv`` (approved A1), on this copy's managed CPython, from the
engine's own locked project ``scripts/tts/engines/qwen3`` (:func:`engine_venv_dir`). An engine an earlier version
installed -- at ``.venv/engines/qwen3`` (v0.7.0 P04C to v0.8.1) or ``.venv-qwen3`` (before v0.7.0) -- keeps working until
a new one has passed its checks (:func:`venv_dir`). This module is the GUI-side
half of that arrangement that only *asks questions*: where things live, whether they are present and intact, and
what a person should be told when they are not. It imports nothing heavy (no torch, no numpy, no network) so it is
safe to call from a GUI build on a machine with nothing installed, and it never raises for a missing asset — a
missing asset is a status, with a sentence fit for a non-technical user.

Owner rulings it implements (``md-instructions/Decisions.md``, 2026-10-19, CP6):

* Q2 — the two models install independently (CustomVoice enables Aiden and Ryan; Base enables the six clones).
* Q3/Q4 — Windows first: CPU fallback is stated honestly, and every other platform reports "not yet available".
* Q8 (v0.7.0 P03C, supersedes the v0.6.7 Q5 local-only rule) — the six owner-approved clone transcripts ship with the
  app as curated data (``tts/data/bundled_clone_transcripts.json``). Narration uses only that verified bundle, bound to
  each registered recording's hash; a local store or ``ACT_QWEN3_TRANSCRIPTS`` never shadows it. The local store is
  maintainer tooling, read only when a caller passes it explicitly.
* v0.7.0 P03D — every local-transcript path is developer-only (``config.toml`` ``[development] developer_mode``, default
  false). In normal mode an explicit ``override=``, the ``ACT_QWEN3_TRANSCRIPTS`` variable and any selection are refused or
  ignored. In developer mode a local text is used for narration only after a deliberate per-voice selection
  (:func:`override_selection_path`) bound to the voice id, the recording's hash and the text's hash; a stale or damaged
  selection fails that clone closed instead of quietly falling back.

Nothing here downloads, installs or loads a model. That is ``qwen3_setup.py`` (explicit user action) and
``qwen3_synth.py`` (a conversion run).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

from shared import record_access, venv_layout

# --------------------------------------------------------------------------- #
# Identity of the eight voices
# --------------------------------------------------------------------------- #
#: The voice ids are the owner's (Decision B, 2026-10-19). ``voice_registry`` owns what people see (each voice's label
#: is read from it by stable id, so a renamed row renames every message); this table owns what the engine needs.
KIND_PRESET = "custom_voice"
KIND_CLONE = "clone"

MODEL_CUSTOMVOICE = "customvoice"
MODEL_BASE = "base"
MODEL_KEYS = (MODEL_CUSTOMVOICE, MODEL_BASE)
#: The local speech recognizer that drafts the six clones' reference transcripts once (``tts.qwen3_clone_setup``). It is
#: pinned and verified exactly like the two voice models, but it is not a voice model: it is never installed by "Install
#: Both" and no voice needs it at narration time.
TRANSCRIBER = "transcriber"


@dataclass(frozen=True)
class Qwen3Voice:
    voice_id: str
    kind: str  # KIND_PRESET | KIND_CLONE
    model_key: str  # MODEL_CUSTOMVOICE | MODEL_BASE
    speaker: str = ""  # the model's own preset speaker name (presets only)
    reference_name: str = ""  # stable key of a clone's reference (transcripts are stored under it), e.g. "Female-1"
    reference_sha256: str = ""  # the recording this clone was approved against (clones only)

    @property
    def label(self) -> str:
        """The name shown to people: this voice's *current* registry label (v0.7.0 P02A), looked up when asked.

        Imported here rather than at module level so the registry never depends on an engine module.
        """
        from tts.voice_registry import label_for

        return label_for("qwen3", self.voice_id)


#: Same bytes as ``chatterbox_synth.REFERENCE_VOICES`` (a test pins that they agree). They are repeated here, not
#: imported, because a Qwen clone is independent of its Chatterbox counterpart: it shares only the recording.
QWEN3_VOICES: tuple[Qwen3Voice, ...] = (
    Qwen3Voice("qwen3-aiden", KIND_PRESET, MODEL_CUSTOMVOICE, speaker="Aiden"),
    Qwen3Voice("qwen3-ryan", KIND_PRESET, MODEL_CUSTOMVOICE, speaker="Ryan"),
    Qwen3Voice("qwen3-female-1", KIND_CLONE, MODEL_BASE, reference_name="Female-1",
               reference_sha256="b740b9ed352e6a32d93f4e523b27c55a717d1818b137a3af7bc3585a838655e4"),
    Qwen3Voice("qwen3-female-2", KIND_CLONE, MODEL_BASE, reference_name="Female-2",
               reference_sha256="428d3869b6bc7a26125063dfdaa8da05f8dab015427197f62e84a59f44bdb205"),
    Qwen3Voice("qwen3-male-1", KIND_CLONE, MODEL_BASE, reference_name="Male-1",
               reference_sha256="45fbfba0815b76b88d00b47a3f0ac3e747c1269a17c5a2f7a75c1bbb8f9c0d58"),
    Qwen3Voice("qwen3-male-2", KIND_CLONE, MODEL_BASE, reference_name="Male-2",
               reference_sha256="592139a28e82aaf5c8a2b584eddd41540acbf35db91bf053ed76a8a959f0b355"),
    Qwen3Voice("qwen3-male-3", KIND_CLONE, MODEL_BASE, reference_name="Male-3",
               reference_sha256="4ab6bd671add539afb4e551683047a04cb4ce3a95b0e7584bd5c2801dd44ee80"),
    Qwen3Voice("qwen3-male-4", KIND_CLONE, MODEL_BASE, reference_name="Male-4",
               reference_sha256="47eff938180617c015959cc56c3744fad8812f021c81930bec055ad324312cad"),
)
_VOICE_BY_ID = {v.voice_id: v for v in QWEN3_VOICES}


class Qwen3Unavailable(RuntimeError):
    """The Qwen3 engine, a model, or a clone's reference/transcript is not usable right now.

    Always carries a message fit to show a non-technical user. Raised instead of falling back to another voice,
    another engine, another model or a transcript-free clone, so no substituted voice is ever produced.
    """


def get_voice(voice_id: str) -> Qwen3Voice:
    try:
        return _VOICE_BY_ID[voice_id]
    except KeyError:
        raise Qwen3Unavailable(
            f"Unknown Qwen3 voice '{voice_id}'. Known voices: {', '.join(sorted(_VOICE_BY_ID))}.") from None


# --------------------------------------------------------------------------- #
# Locations — everything lives inside the repository tree (AI-WORKSPACE containment)
# --------------------------------------------------------------------------- #
def repo_root() -> Path:
    """The folder containing both ``scripts/`` and ``files/``."""
    for parent in Path(__file__).resolve().parents:
        if (parent / "scripts").is_dir() and (parent / "files").is_dir():
            return parent
    return Path(__file__).resolve().parents[2]


def runtime_dir() -> Path:
    """``files/runtime-data/qwen3/`` — gitignored scratch: state, cache, job folders, local transcripts."""
    return repo_root() / "files" / "runtime-data" / "qwen3"


def set_aside_dir() -> Path:
    """``files/runtime-data/qwen3/set-aside/``: where an earlier version's engine is kept once a new one is in use
    (``shared.engine_env.retire``). Never deleted by the app."""
    return runtime_dir() / "set-aside"


def parent_venv_dir() -> Path:
    """The application's own environment, ``.venv`` (which held the engine from v0.7.0 P04C to v0.8.1)."""
    return repo_root() / ".venv"


#: The engine's key in the engine registry (``tts.engines.registry``) and ``shared.engine_env``.
ENGINE_KEY = "qwen3"


def engine_venv_dir() -> Path:
    """``.venv-engines/qwen3`` (v0.8.2 Phase 5A, approved A1): where the engine is installed, always, by uv. An
    independent environment beside the app's ``.venv``, never inside it."""
    return repo_root().joinpath(*venv_layout.ENGINE_QWEN3.split("/"))


def project_dir() -> Path:
    """``scripts/tts/engines/qwen3``: the engine's dependency project (``pyproject.toml`` + ``uv.lock``)."""
    from tts.engines import registry

    return repo_root().joinpath(*registry.QWEN3.project.split("/"))


def nested_venv_dir() -> Path:
    """``.venv/engines/qwen3``: where v0.7.0 P04C to v0.8.1 installed the engine (pip, inside the app's ``.venv``). Used
    while no newer engine is installed; never installed into by this version's installer. Once a new engine has passed
    its checks it is retired, whole, to ``files/runtime-data/qwen3/set-aside/`` (kept for the owner to delete)."""
    return repo_root().joinpath(*venv_layout.NESTED_QWEN3.split("/"))


def legacy_venv_dir() -> Path:
    """``.venv-qwen3``: where versions before v0.7.0 installed the engine. Used while it is the only one present; this
    app never installs into, rebuilds, moves or deletes it (removing it is the owner's decision)."""
    return repo_root() / venv_layout.LEGACY_QWEN3


def earlier_venv_dir() -> Optional[Path]:
    """The engine an earlier version installed, if anything is at one of its two places: ``.venv/engines/qwen3`` first,
    then ``.venv-qwen3``. Nothing else is searched for."""
    for folder in (nested_venv_dir(), legacy_venv_dir()):
        try:
            if os.path.lexists(folder):
                return folder
        except OSError:
            return folder
    return None


def engine_installed_record() -> bool:
    """Whether the install record says ``.venv-engines/qwen3`` finished installing (its last step, after every check)."""
    return environment_record(engine_venv_dir()).get("stage") == STAGE_INSTALLED


def venv_dir() -> Path:
    """The engine environment the app uses.

    * ``.venv-engines/qwen3`` once its install has finished (the record says so) -- whatever state it is in later, so
      a damaged engine is reported as damaged instead of being hidden behind an older one -- and whenever no earlier
      engine is there;
    * otherwise the engine an earlier version installed (:func:`earlier_venv_dir`): a working engine keeps working
      while its replacement is being built, and when that build fails or is interrupted.
    """
    canonical = engine_venv_dir()
    earlier = earlier_venv_dir()
    if earlier is None:
        return canonical
    try:
        present = os.path.lexists(canonical)
    except OSError:
        present = True
    if present and engine_installed_record():
        return canonical
    return earlier


def is_canonical(folder: Optional[Path] = None) -> bool:
    """Whether *folder* (default: the one in use) is the engine's own place, ``.venv-engines/qwen3``."""
    return venv_layout.same_path(venv_dir() if folder is None else folder, engine_venv_dir())


def is_nested(folder: Optional[Path] = None) -> bool:
    """Whether *folder* (default: the one in use) is the v0.7.0-v0.8.1 place ``.venv/engines/qwen3``."""
    return venv_layout.same_path(venv_dir() if folder is None else folder, nested_venv_dir())


def shown_path(folder: Path) -> str:
    """*folder* relative to the app's folder, the way a person would type it (``.venv\\engines\\qwen3``)."""
    try:
        return str(Path(os.path.abspath(folder)).relative_to(Path(os.path.abspath(repo_root()))))
    except ValueError:
        return str(folder)


def venv_python() -> Path:
    sub = ("Scripts", "python.exe") if sys.platform == "win32" else ("bin", "python")
    return venv_dir().joinpath(*sub)


def app_base_python() -> Path:
    """The app's own base CPython the Qwen3 engine is built from: the one its ``.venv`` runs on
    (``shared.app_python.app_env_base``). v0.8.2 Phase 4: the uv-managed interpreter in ``files/runtime-data/uv/python``
    on a fresh or migrated copy; the legacy ``files/runtime-data/python`` only while ``.venv`` itself still runs on it.
    An engine built earlier keeps running on whichever it was built from (transitional rule 2)."""
    from shared import app_python

    return app_python.app_env_base(repo_root())


def models_root() -> Path:
    """``files/runtime-data/models/qwen3-tts/`` — a sibling of the Kokoro Hugging Face cache, never inside it."""
    return repo_root() / "files" / "runtime-data" / "models" / "qwen3-tts"


def state_path() -> Path:
    return runtime_dir() / "state.json"


def jobs_root() -> Path:
    return runtime_dir() / "jobs"


def cache_root() -> Path:
    return runtime_dir() / "cache"


def tmp_root() -> Path:
    """Scratch space for the worker and the installer, inside the repository tree.

    pip stages a 2.9 GB wheel and builds source packages in the temp folder; left to the system default that lands in the
    user's profile and outlives a crash. Pointing ``TEMP``/``TMP`` here keeps it contained and removable.
    """
    return runtime_dir() / "tmp"


def inference_lock_path() -> Path:
    return runtime_dir() / "inference.lock"


def setup_lock_path() -> Path:
    return runtime_dir() / "setup.lock"


def engine_lock_path() -> Path:
    """Held by the worker process itself for as long as it runs (v0.7.0 P04C), so a repair of the app's environment
    sees an engine in use even when the app that started it has gone (``shared.engine_lease``)."""
    return runtime_dir() / "engine.lock"


def worker_script() -> Path:
    return Path(__file__).resolve().with_name("qwen3_worker.py")


TRANSCRIPTS_ENV = "ACT_QWEN3_TRANSCRIPTS"

#: What a developer-only transcript operation answers in normal mode (v0.7.0 P03D).
DEVELOPER_MODE_REQUIRED = ("This is a developer tool for the cloned voices' reference transcripts. It is available only "
                           "when developer_mode = true is set under [development] in config.toml (restart the app after "
                           "editing it). The voices themselves need nothing from it.")


class DeveloperModeRequired(PermissionError):
    """A developer-only transcript operation was asked for in normal mode. The message is :data:`DEVELOPER_MODE_REQUIRED`."""

    def __init__(self) -> None:
        super().__init__(DEVELOPER_MODE_REQUIRED)


def developer_mode() -> bool:
    """``[development] developer_mode`` from ``config.toml`` (v0.7.0 P03D); false whenever it cannot be read as ``true``."""
    try:
        from shared import config
    except ImportError:  # only the GUI side asks; without the app's own modules there is no developer mode
        return False
    return config.developer_mode()


def require_developer_mode() -> None:
    """Raise :class:`DeveloperModeRequired` unless developer mode is on. Every restricted transcript operation calls it."""
    if not developer_mode():
        raise DeveloperModeRequired()


def local_transcripts_path() -> Path:
    return runtime_dir() / "transcripts.json"


def local_store_path() -> Path:
    """The maintainer's local transcript store: in developer mode the ``ACT_QWEN3_TRANSCRIPTS`` file when set, else the
    local file.

    Only the maintainer tools write or read it, and only in developer mode; narration reads it only for a voice the
    developer deliberately selected (:func:`override_selection_path`). In normal mode the variable is ignored (P03D).
    """
    override = os.environ.get(TRANSCRIPTS_ENV) if developer_mode() else None
    return Path(override) if override else local_transcripts_path()


def override_selection_path() -> Path:
    """``files/runtime-data/qwen3/transcript-selection.json``: the developer's deliberate per-voice choice to narrate with a
    locally approved transcript. Private, untracked, never shipped, read only in developer mode."""
    return runtime_dir() / "transcript-selection.json"


def bundled_transcripts_path() -> Path:
    """The six reference transcripts shipped with the app (tracked under ``scripts/``, so every archive carries it)."""
    return Path(__file__).resolve().parent / "data" / "bundled_clone_transcripts.json"


def reference_path(voice: Qwen3Voice) -> Path:
    """Qwen3's own bundled copy of the recording: ``files/Cloned-Voice-Uploads/Qwen3/Qwen3 - <Voice>.wav``.

    These are the original v0.7.x recordings byte for byte, only renamed from ``Chatterbox - <Voice>.wav`` when each
    engine got its own references (owner decision 2026-11-13); ``reference_sha256`` and the transcript bundle are
    unchanged. The folder and file name come from the registry (the explicit reference tables, by stable id), never
    from a display label.
    """
    from tts.voice_registry import reference_recording_parts

    return repo_root().joinpath(*reference_recording_parts("qwen3", voice.voice_id))


# --------------------------------------------------------------------------- #
# Small helpers
# --------------------------------------------------------------------------- #
def sha256_file(path: Path, progress: Optional[Callable[[int], None]] = None) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
            if progress is not None:
                progress(len(block))
    return digest.hexdigest()


def format_bytes(count: int) -> str:
    """'4.5 GB' / '686 MB' — decimal units, the way download sizes are normally quoted."""
    if count >= 10**9:
        return f"{count / 10**9:.1f} GB"
    if count >= 10**6:
        return f"{count / 10**6:.0f} MB"
    return f"{max(count, 0) / 10**3:.0f} KB"


def refuse_link(folder: Path) -> None:
    """Refuse a folder that is a link or junction: state, locks and job text must land where the app put them."""
    if is_link(folder):
        raise Qwen3Unavailable(f"The Qwen3 data folder {Path(folder).name!r} is a link to another folder; the app "
                               "refuses to use it. Remove the link (not its target).")


def ensure_runtime_dir(path: Path) -> Path:
    """Create a folder inside the Qwen3 runtime folder, proving neither it nor the runtime folder is a link.

    (The models folder may be a link -- moving the models to another drive is a legitimate choice -- but state, locks,
    job text and scratch are small and local, and a link there could only ever be a redirect.)
    """
    path = Path(path)
    chain = [path]
    try:
        path.relative_to(runtime_dir())
        while chain[-1] != runtime_dir():
            chain.append(chain[-1].parent)  # every folder from here up to the runtime folder
    except ValueError:
        chain.append(runtime_dir())
    for folder in chain:  # nothing is created behind a link that is already there...
        if folder.exists() or folder.is_symlink():
            refuse_link(folder)
    path.mkdir(parents=True, exist_ok=True)
    for folder in chain:  # ...and what was created is checked again
        refuse_link(folder)
    return path


def atomic_write_text(path: Path, text: str) -> None:
    """Publish ``text`` at ``path`` through a fresh temporary file, so a planted link at ``path`` is replaced, not written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    refuse_link(path.parent)
    tmp = path.with_name(path.name + ".tmp")
    remove_entry(tmp)  # a leftover (or planted) link here must never be written through
    try:
        with open(tmp, "x", encoding="utf-8") as handle:  # exclusive create: never opens an existing file or link
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        # The destination is untouched until os.replace succeeds; only this call's own partial file is cleaned up.
        try:
            if tmp.is_file() and not tmp.is_symlink():
                tmp.unlink()
        except OSError:
            pass
        raise


def atomic_write_json(path: Path, data: dict) -> None:
    atomic_write_text(path, json.dumps(data, indent=2, sort_keys=True))


#: The identity of the Qwen3 package pins v0.7.0 to v0.8.1 installed (the SHA-256 of ``scripts/qwen3-requirements.txt``,
#: line endings normalised), which the install record of an earlier version's engine (``.venv/engines/qwen3`` or
#: ``.venv-qwen3``) carries. v0.8.2 Phase 6 retired that file -- the engine's ``uv.lock`` is the one source of its
#: packages and installs exactly those pins (``files/tests/test_qwen3_uv_project.py``) -- so the value is kept here: an
#: earlier engine stays current until a new one replaces it, exactly as before.
V081_REQUIREMENTS_SHA256 = "b1851204f0852fbdbf179186800727cba0e99b006adca0c43e6301d858a0ae6e"


def requirements_sha256() -> str:
    """What an install record's ``requirements_sha256`` must be for its engine to be current: the v0.8.1 pins'
    identity (:data:`V081_REQUIREMENTS_SHA256`), which the locked engine still installs."""
    return V081_REQUIREMENTS_SHA256


# --------------------------------------------------------------------------- #
# The pinned model manifest (tracked data: public facts about public Apache-2.0 models)
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class ModelSpec:
    key: str
    label: str
    repo: str
    revision: str
    license: str
    dir_name: str
    voices: tuple[str, ...]
    files: dict  # relative path -> {"size": int, "sha256": str}

    @property
    def total_bytes(self) -> int:
        return sum(f["size"] for f in self.files.values())

    @property
    def directory(self) -> Path:
        return models_root() / self.dir_name

    def manifest_sha256(self) -> str:
        blob = json.dumps({"repo": self.repo, "revision": self.revision, "files": self.files},
                          sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _manifest_path() -> Path:
    return Path(__file__).resolve().with_name("qwen3_models.json")


_MANIFEST_CACHE: dict = {}


def load_manifest() -> dict:
    path = _manifest_path()
    stamp = (path.stat().st_size, path.stat().st_mtime_ns)
    if _MANIFEST_CACHE.get("stamp") != stamp:
        _MANIFEST_CACHE["stamp"] = stamp
        _MANIFEST_CACHE["data"] = json.loads(path.read_text(encoding="utf-8"))
    return _MANIFEST_CACHE["data"]


_SEGMENT = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._+-]*$")
_WINDOWS_RESERVED = frozenset({"con", "prn", "aux", "nul", *(f"com{n}" for n in range(1, 10)),
                               *(f"lpt{n}" for n in range(1, 10))})


def check_relative_name(name: object, *, what: str = "file name") -> str:
    """A manifest name that can only ever mean a plain relative path below its own folder.

    Rejects (with the manifest named as the cause): non-strings, empty or oversized names, absolute paths, drive letters,
    backslashes, ``.``/``..``/empty segments, anything outside a conservative character set, Windows device names
    (``con``, ``nul``...), and segments ending in a dot or space (which Windows silently strips, aliasing another file).
    """
    if not isinstance(name, str) or not name or len(name) > 200:
        raise Qwen3Unavailable(f"The Qwen3 model list is invalid: a {what} is missing or too long.")
    if name.startswith("/") or "\\" in name or ":" in name:
        raise Qwen3Unavailable(f"The Qwen3 model list is invalid: {what} {name!r} is not a plain relative path.")
    for part in name.split("/"):
        if part in ("", ".", "..") or not _SEGMENT.match(part) or part != part.rstrip(". ") \
                or part.split(".")[0].lower() in _WINDOWS_RESERVED:
            raise Qwen3Unavailable(f"The Qwen3 model list is invalid: {what} {name!r} is not allowed.")
    return name


def _validate_model_entry(key: str, raw: dict) -> None:
    check_relative_name(raw.get("dir"), what="model folder")
    if "/" in raw["dir"]:
        raise Qwen3Unavailable(f"The Qwen3 model list is invalid: model folder {raw['dir']!r} must be one folder name.")
    if not re.fullmatch(r"[0-9a-f]{40}", str(raw.get("revision", ""))):
        raise Qwen3Unavailable("The Qwen3 model list is invalid: a revision is not a commit hash.")
    files = raw.get("files")
    if not isinstance(files, dict) or not files:
        raise Qwen3Unavailable("The Qwen3 model list is invalid: a model has no files.")
    seen: set[str] = set()
    for name, info in files.items():
        check_relative_name(name)
        if name.lower() in seen:
            raise Qwen3Unavailable(f"The Qwen3 model list is invalid: {name!r} appears twice (names differ only by case).")
        seen.add(name.lower())
        if not (isinstance(info, dict) and isinstance(info.get("size"), int) and info["size"] >= 0
                and re.fullmatch(r"[0-9a-f]{64}", str(info.get("sha256", "")))):
            raise Qwen3Unavailable(f"The Qwen3 model list is invalid: {name!r} has no valid size and SHA-256.")


def model_spec(key: str) -> ModelSpec:
    if key not in MODEL_KEYS and key != TRANSCRIBER:
        raise Qwen3Unavailable(f"Unknown Qwen3 model '{key}'.")
    raw = load_manifest()["models"][key] if key in MODEL_KEYS else load_manifest()["transcriber"]
    _validate_model_entry(key, raw)
    return ModelSpec(key=key, label=raw["label"], repo=raw["repo"], revision=raw["revision"], license=raw["license"],
                     dir_name=raw["dir"], voices=tuple(raw.get("voices", ())), files=dict(raw["files"]))


def transcriber_status() -> tuple[bool, str]:
    """``(ok, reason)`` for the speech recognizer that drafts the clone transcripts. Cheap: never hashes or loads."""
    spec = model_spec(TRANSCRIBER)
    size = format_bytes(spec.total_bytes)
    marker = marker_path(TRANSCRIBER)
    if not marker.is_file():
        if spec.directory.is_dir():
            return False, f"The speech recognizer ({size}) is only partly installed."
        return False, f"The speech recognizer ({size}) is not installed."
    try:
        recorded = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        recorded = None
    if not isinstance(recorded, dict) or recorded.get("manifest_sha256") != spec.manifest_sha256():
        return False, "The speech recognizer is a different or unreadable version; install it again."
    problems = model_file_problems(TRANSCRIBER)
    if problems:
        return False, f"The speech recognizer is damaged ({problems[0]}); install it again."
    return True, "ok"


def is_link(path: Path) -> bool:
    """A symbolic link or (on Windows) a junction: something that can make a path lead somewhere else."""
    try:
        return path.is_symlink() or bool(getattr(os.path, "isjunction", lambda p: False)(path))
    except OSError:
        return True


def link_below_root(path: Path) -> Optional[Path]:
    """The first component from just below the repository root down to ``path`` that is a link, or ``None``.

    ``path`` itself when it is not inside the root at all. A check on the last component alone misses a link one or
    more folders up (an environment kept inside another folder), which would lead the same path somewhere else.
    """
    root, target = Path(os.path.abspath(repo_root())), Path(os.path.abspath(path))
    try:
        relative = target.relative_to(root)
    except ValueError:
        return target
    walked = root
    for part in relative.parts:
        walked = walked / part
        if is_link(walked):
            return walked
    return None


def remove_entry(path: Path) -> None:
    """Remove a leftover file, or a link itself, without ever following a link (a junction goes as a directory).

    A real directory is refused rather than deleted. Nothing happens if the path does not exist.
    """
    if is_link(path):
        try:
            os.unlink(path)
        except OSError:
            os.rmdir(path)
    elif path.exists():
        path.unlink()


def scratch_is_unsafe(path: Path) -> bool:
    """A leftover scratch file that is a link, or that other names share (a hard link to a file elsewhere).

    Appending to such a file would write through to its target, outside the model folder, so it is never resumed.
    """
    if is_link(path):
        return True
    try:
        return path.is_file() and path.stat().st_nlink > 1
    except OSError:
        return True


def safe_model_path(spec: ModelSpec, name: str) -> Path:
    """The on-disk path of one manifest file, proved to stay inside that model's own folder.

    The manifest names are validated (:func:`check_relative_name`); this adds the filesystem half: no component from the
    model's folder down may be a link, and the resolved path must lie inside the resolved model folder. (The models root
    itself may be a link -- moving the models to another drive is a legitimate choice -- but nothing beneath it may be.)
    """
    check_relative_name(name)
    folder = spec.directory
    current = folder
    for part in ("", *name.split("/")):
        current = current / part if part else current
        if (current.exists() or current.is_symlink()) and is_link(current):
            raise Qwen3Unavailable(f"The Qwen3 model folder contains a link ({current.name}); refusing to use it.")
    candidate = folder.joinpath(*name.split("/"))
    real_folder = os.path.realpath(folder)
    if os.path.commonpath([real_folder, os.path.realpath(candidate)]) != real_folder:
        raise Qwen3Unavailable(f"The Qwen3 model file {name!r} resolves outside its model folder; refusing to use it.")
    return candidate


def shared_file_bytes() -> int:
    """Bytes of files that are identical (same path, size and hash) in both models — downloaded only once."""
    a, b = model_spec(MODEL_CUSTOMVOICE).files, model_spec(MODEL_BASE).files
    return sum(f["size"] for name, f in a.items() if b.get(name) == f)


def environment_download_bytes() -> int:
    return int(load_manifest()["environment"]["approx_download_bytes"])


def environment_installed_bytes() -> int:
    return int(load_manifest()["environment"]["approx_installed_bytes"])


# --------------------------------------------------------------------------- #
# Verified-model marker and file checks
# --------------------------------------------------------------------------- #
MARKER_NAME = "ACT-VERIFIED.json"


def marker_path(key: str) -> Path:
    return model_spec(key).directory / MARKER_NAME


def write_model_marker(key: str) -> None:
    """Record that every file of this model was verified by size and SHA-256 (called by the installer only)."""
    spec = model_spec(key)
    safe_model_path(spec, MARKER_NAME)  # the model folder must not be a link before anything is written into it
    atomic_write_json(marker_path(key), {
        "schema": 1, "model": key, "repo": spec.repo, "revision": spec.revision,
        "manifest_sha256": spec.manifest_sha256(), "files": {n: f["size"] for n, f in spec.files.items()},
        "verified_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    })


BAD_MISSING, BAD_SIZE, BAD_HASH = "is missing", "has the wrong size", "does not match its expected SHA-256"


def model_bad_files(key: str, *, full: bool = False,
                    progress: Optional[Callable[[int], None]] = None) -> list[tuple[str, str]]:
    """``(file name, what is wrong)`` for every manifest file of a model that is not present and correct.

    Cheap form (default): presence and exact size. ``full=True`` also hashes every file -- minutes for a 4.5 GB model --
    and is reserved for install and repair. A model folder that does not exist reports every file missing.
    """
    spec = model_spec(key)
    if not spec.directory.is_dir():
        return [(name, BAD_MISSING) for name in spec.files]
    bad: list[tuple[str, str]] = []
    for name, want in spec.files.items():
        path = safe_model_path(spec, name)
        if not path.is_file():
            bad.append((name, BAD_MISSING))
        elif path.stat().st_size != want["size"]:
            bad.append((name, BAD_SIZE))
        elif full and sha256_file(path, progress) != want["sha256"]:
            bad.append((name, BAD_HASH))
    return bad


def model_file_problems(key: str, *, full: bool = False,
                        progress: Optional[Callable[[int], None]] = None) -> list[str]:
    """What is wrong with the files of one model, as sentences. ``[]`` means every file is present and correct."""
    spec = model_spec(key)
    if not spec.directory.is_dir():
        return [f"the {spec.label} model folder is missing"]
    return [f"{name} {reason}" for name, reason in model_bad_files(key, full=full, progress=progress)]


def model_status(key: str) -> tuple[bool, str]:
    """``(ok, reason)`` for one model's files. Cheap: never hashes, never loads, never touches the network."""
    spec = model_spec(key)
    marker = marker_path(key)
    if not marker.is_file():
        if spec.directory.is_dir():
            return False, (f"The Qwen3 {spec.label} model ({format_bytes(spec.total_bytes)}) is only partly "
                           "installed. Choose \"Install / repair Qwen3 voices\" to finish or repair it.")
        return False, (f"The Qwen3 {spec.label} model ({format_bytes(spec.total_bytes)}) is not installed. "
                       "Choose \"Install / repair Qwen3 voices\" to install it; nothing is downloaded until you ask.")
    try:  # v0.8.2 Phase 9B-1U: through shared.record_access (the ordinary read unless a caller supplied its own reader)
        recorded = json.loads(record_access.read_bytes(marker).decode("utf-8"))
    except (OSError, ValueError):
        recorded = None
    if not isinstance(recorded, dict):  # unreadable, or valid JSON of the wrong shape (null, a list, a string)
        return False, f"The Qwen3 {spec.label} model's verification record is unreadable. Choose \"Install / repair Qwen3 voices\"."
    if recorded.get("manifest_sha256") != spec.manifest_sha256():
        return False, (f"The installed Qwen3 {spec.label} model is a different version from the one this app "
                       "expects. Choose \"Install / repair Qwen3 voices\" to update it.")
    problems = model_file_problems(key)
    if problems:
        return False, (f"The Qwen3 {spec.label} model is damaged ({problems[0]}). "
                       "Choose \"Install / repair Qwen3 voices\" to repair it.")
    return True, "ok"


# --------------------------------------------------------------------------- #
# Environment (the second venv) state
# --------------------------------------------------------------------------- #
def read_state() -> dict:
    try:
        data = json.loads(record_access.read_bytes(state_path()).decode("utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


#: The install record of each layout, in ``state.json`` -- outside every environment a repair may replace. The legacy
#: key keeps its pre-v0.7.0 name and shape, so an existing ``.venv-qwen3`` install stays recognised as it is; the nested
#: one is v0.7.0 P04C to v0.8.1's; the engine one is v0.8.2 Phase 5A's ``.venv-engines/qwen3``.
LEGACY_RECORD = "environment"
NESTED_RECORD = "nested_environment"
ENGINE_RECORD = "engine_environment"
#: How far an install of the canonical engine got: set before ``python -m venv`` runs, after it is verified, after
#: the probe passed; and while a rebuild deletes it. A record names the folder it is for and is never borrowed.
STAGE_CREATING = "creating"
STAGE_CREATED = "created"
STAGE_INSTALLED = "installed"
STAGE_REMOVING = "removing"

_INSTALL_ACTION = "Choose \"Install / repair Qwen3 voices\""
NOT_INSTALLED_MESSAGE = ("The Qwen3 voice engine is not installed on this computer (about {size} to download). "
                         + _INSTALL_ACTION + " to install it; nothing is downloaded until you ask.")
INCOMPLETE_MESSAGE = "The Qwen3 voice engine was not installed completely. " + _INSTALL_ACTION + " to finish it."
OUT_OF_DATE_MESSAGE = ("The installed Qwen3 voice engine is out of date for this version of the app. "
                       + _INSTALL_ACTION + " to update it.")


def _utc_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _record_key(folder: Optional[Path]) -> str:
    if folder is None:
        folder = venv_dir()
    if venv_layout.same_path(folder, engine_venv_dir()):
        return ENGINE_RECORD
    return NESTED_RECORD if venv_layout.same_path(folder, nested_venv_dir()) else LEGACY_RECORD


def _record_folder(key: str) -> Path:
    return engine_venv_dir() if key == ENGINE_RECORD else nested_venv_dir()


def environment_record(folder: Optional[Path] = None) -> dict:
    """The install record of *folder* (default: the environment in use), or ``{}``.

    An engine or nested record that names another folder is not this one's (``{}``): a copied ``state.json`` cannot
    vouch for an environment it was not written for.
    """
    key = _record_key(folder)
    record = read_state().get(key)
    if not isinstance(record, dict):
        return {}
    if key in (ENGINE_RECORD, NESTED_RECORD):
        named = record.get("path")
        if not isinstance(named, str) or not venv_layout.same_path(named, _record_folder(key)):
            return {}
    return record


def _write_record(key: str, record: Optional[dict]) -> None:
    state = read_state()
    if record is None:
        if key not in state:
            return
        del state[key]
    else:
        state["schema"] = 1
        state[key] = record
    atomic_write_json(state_path(), state)


def record_environment_stage(folder: Path, stage: str) -> None:
    """Record that an install of the engine at *folder* (``.venv-engines/qwen3``; an earlier version's nested engine
    keeps the record it was given) reached *stage*.

    :data:`STAGE_CREATING` and :data:`STAGE_REMOVING` are written before the step they name, so an interruption leaves
    a record of what was under way. :data:`STAGE_CREATED` captures the identity of the Python *folder* was just built
    from (``venv_layout.base_identity``); a later change of that Python is how a status notices a stale engine.
    """
    if venv_layout.same_path(folder, engine_venv_dir()):
        key = ENGINE_RECORD
    elif venv_layout.same_path(folder, nested_venv_dir()):
        key = NESTED_RECORD
    else:
        raise ValueError(f"{folder} is not an environment this app installs the Qwen3 engine in")
    record = {"path": os.path.normpath(os.path.abspath(folder)), "stage": stage, "recorded_utc": _utc_now()}
    if stage == STAGE_CREATED:
        base = venv_layout.base_identity(folder)
        if base is None:
            raise ValueError(f"{folder} names no Python it was built from")
        record["base"] = base
    _write_record(key, record)


def write_environment_state(probe: dict, folder: Optional[Path] = None) -> None:
    """Record a successful install of *folder* (default: the one in use): its requirements and the load probe's report.

    The engine and nested records keep the base identity captured when the folder was created (the engine record also
    names the uv lock it was synced from); the legacy one keeps its old shape. Written last, after every check: from
    then on ``.venv-engines/qwen3`` is the engine in use (:func:`venv_dir`).
    """
    key = _record_key(folder)
    record = dict(environment_record(folder)) if key in (ENGINE_RECORD, NESTED_RECORD) else {}
    record.update({"requirements_sha256": requirements_sha256(), "probe": probe, "probe_ok": True,
                   "recorded_utc": _utc_now()})
    if key in (ENGINE_RECORD, NESTED_RECORD):
        record.update({"path": os.path.normpath(os.path.abspath(_record_folder(key))), "stage": STAGE_INSTALLED})
    if key == ENGINE_RECORD:
        from shared import engine_env

        record.update({"installer": "uv", "lock": engine_env.lock_identity(repo_root(), ENGINE_KEY)})
    _write_record(key, record)


def clear_environment_state(folder: Optional[Path] = None) -> None:
    _write_record(_record_key(folder), None)


def _venv_home_exists(folder: Path) -> bool:
    """A venv is only as good as the interpreter it was created from; ``pyvenv.cfg`` names that interpreter."""
    cfg = folder / "pyvenv.cfg"
    try:
        for line in cfg.read_text(encoding="utf-8").splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "home":
                return Path(value.strip()).is_dir()
    except OSError:
        return False
    return False


def environment_location_problem(folder: Optional[Path] = None) -> str:
    """Why *folder* (default: the environment in use) cannot be trusted as the app's own, or ``""``.

    It must be a real folder inside the repository tree, reached through no link. A link or junction -- at the folder
    or at any folder above it, ``.venv`` and ``.venv/engines`` included -- would make the installer run pip in, and the
    worker run code from, an environment this app did not create. The folders above are checked even before the
    environment exists, so an install can never create one through a link either.
    """
    folder = venv_dir() if folder is None else folder
    name = shown_path(folder)
    linked = link_below_root(folder)
    if linked is not None and not venv_layout.same_path(linked, folder):
        return (f"The Qwen3 environment is reached through a link ({linked.name}); refusing to use it. Remove the "
                "link (not its target) so the app can create its own environment.")
    if not (folder.exists() or folder.is_symlink()):
        return ""
    if is_link(folder):
        return (f"{name} is a link to another folder. Remove the link (not its target) so the app can create its "
                "own environment.")
    real_root = os.path.realpath(repo_root())
    try:
        inside = os.path.commonpath([real_root, os.path.realpath(folder)]) == real_root
    except ValueError:
        inside = False
    return "" if inside else f"{name} resolves outside this app's folder; refusing to use it."


def engine_identity_problem(folder: Optional[Path] = None) -> str:
    """Why ``.venv-engines/qwen3`` (or *folder*) is not provably this copy's own uv-built engine on its managed CPython,
    or ``""`` (``shared.engine_env.identity_problem``; the import probe is still needed)."""
    from shared import engine_env

    return engine_env.identity_problem(repo_root(), ENGINE_KEY, engine_venv_dir() if folder is None else folder)


def _engine_status(folder: Path) -> tuple[bool, str]:
    """``.venv-engines/qwen3``: installed to the end, on this copy's own Python, for this version's lock, probed."""
    from shared import engine_env

    if not os.path.lexists(folder):
        return False, NOT_INSTALLED_MESSAGE.format(size=format_bytes(environment_download_bytes()))
    record = environment_record(folder)
    if record.get("stage") != STAGE_INSTALLED or not record.get("probe_ok"):
        return False, INCOMPLETE_MESSAGE
    problem = engine_identity_problem(folder)
    if problem:
        return False, (f"The Qwen3 voice engine's Python environment cannot be used ({problem}). "
                       f"{_INSTALL_ACTION} to rebuild it.")
    if record.get("lock") != engine_env.lock_identity(repo_root(), ENGINE_KEY):
        return False, OUT_OF_DATE_MESSAGE
    problem = engine_env.receipt_problem(repo_root(), ENGINE_KEY)
    if problem:
        return False, (f"The Qwen3 voice engine's installation cannot be confirmed ({problem}). "
                       f"{_INSTALL_ACTION} to repair it.")
    return True, "ok"


def nested_assessment(folder: Optional[Path] = None) -> venv_layout.ChildAssessment:
    """``venv_layout.assess_child`` for the v0.7.0-v0.8.1 nested engine, against the base identity recorded when it
    was created."""
    folder = nested_venv_dir() if folder is None else folder
    return venv_layout.assess_child(folder, final_path=nested_venv_dir(), root=repo_root(),
                                    parent=parent_venv_dir(), recorded_base=environment_record(folder).get("base"))


def _nested_status(folder: Path) -> tuple[bool, str]:
    if not os.path.lexists(folder):
        return False, NOT_INSTALLED_MESSAGE.format(size=format_bytes(environment_download_bytes()))
    record = environment_record(folder)
    if record.get("stage") in (STAGE_CREATING, STAGE_REMOVING):
        return False, INCOMPLETE_MESSAGE
    assessment = nested_assessment(folder)
    if assessment.state == venv_layout.BROKEN:
        return False, (f"The Qwen3 voice engine's Python environment is broken ({assessment.reason}). "
                       f"{_INSTALL_ACTION} to rebuild it.")
    if not assessment.identity_ok:
        return False, (f"The Qwen3 voice engine in {shown_path(folder)} cannot be verified ({assessment.reason}), so it "
                       f"is not used. {_INSTALL_ACTION} to rebuild it.")
    if not record.get("probe_ok"):
        return False, INCOMPLETE_MESSAGE
    if record.get("requirements_sha256") != requirements_sha256():
        return False, OUT_OF_DATE_MESSAGE
    return True, "ok"


def _legacy_status(folder: Path) -> tuple[bool, str]:
    if not venv_layout.interpreter(folder).is_file():
        return False, NOT_INSTALLED_MESSAGE.format(size=format_bytes(environment_download_bytes()))
    if not _venv_home_exists(folder):
        return False, ("The Qwen3 voice engine's Python environment is broken (the Python it was built from is "
                       f"gone). {_INSTALL_ACTION} to rebuild it.")
    record = environment_record(folder)
    if not record.get("probe_ok"):
        return False, INCOMPLETE_MESSAGE
    if record.get("requirements_sha256") != requirements_sha256():
        return False, OUT_OF_DATE_MESSAGE
    return True, "ok"


def environment_status() -> tuple[bool, str]:
    """Whether the engine in use (:func:`venv_dir`) can run, and if not, a sentence saying what to do.

    ``.venv-engines/qwen3`` is trusted only when its install finished, it is this copy's own uv-built environment on
    the managed CPython, it was synced from this version's lock and its receipt is current (``shared.engine_env``). An
    earlier version's engine keeps its own checks: the nested one its identity (``venv_layout.assess_child`` against the
    base identity recorded at creation) and complete record, ``.venv-qwen3`` its interpreter and record. An older engine
    is never used in place of a newer one that is in use, and the sentence says so.
    """
    folder = venv_dir()
    problem = environment_location_problem(folder)
    if problem:
        ok, message = False, f"The Qwen3 voice engine cannot be used: {problem}"
    elif is_canonical(folder):
        ok, message = _engine_status(folder)
    elif is_nested(folder):
        ok, message = _nested_status(folder)
    else:
        return _legacy_status(folder)
    older = earlier_venv_dir() if is_canonical(folder) else legacy_venv_dir()
    if not ok and os.path.lexists(folder) and older is not None and os.path.lexists(older):
        message += f" (The older engine in {shown_path(older)} is not used while {shown_path(folder)} is present.)"
    return ok, message


def unfinished_engine_install() -> bool:
    """Whether an install of ``.venv-engines/qwen3`` started and did not finish while an earlier engine is still the one
    in use (an interrupted or failed move to the new place): a repair finishes it."""
    canonical = engine_venv_dir()
    return (not is_canonical() and os.path.lexists(canonical)
            and environment_record(canonical).get("stage") != STAGE_INSTALLED)


def installed_probe() -> dict:
    """What the install-time load probe reported (torch/CUDA/device), or ``{}``."""
    return environment_record().get("probe") or {}


# --------------------------------------------------------------------------- #
# Locks that the operating system owns (so a crash can never leave one stale)
# --------------------------------------------------------------------------- #
class FileLock:
    """A non-blocking exclusive lock on a file, held for as long as this object holds it open.

    The operating system drops the lock when the process ends, however it ends, so there is no stale-lock case and no
    process-id bookkeeping. Two holders in the same process conflict too (separate handles), which is what keeps a
    conversion and an install apart even inside one app.
    """

    def __init__(self, path: Path) -> None:
        self.path = Path(path)
        self._fd: Optional[int] = None

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self) -> bool:
        if self._fd is not None:
            return True
        self.path.parent.mkdir(parents=True, exist_ok=True)
        refuse_link(self.path.parent)
        fd = os.open(str(self.path), os.O_CREAT | os.O_RDWR)
        try:
            if sys.platform == "win32":
                import msvcrt

                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            return False
        self._fd = fd
        return True

    def release(self) -> None:
        if self._fd is None:
            return
        fd, self._fd = self._fd, None
        try:
            if sys.platform == "win32":
                import msvcrt

                os.lseek(fd, 0, os.SEEK_SET)
                msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        finally:
            os.close(fd)


#: The shared name every copy of the app uses for its cross-installation Qwen3 guard (see ``MachineGuard``). Versioned
#: so a future, incompatible guard can never be confused with this one.
MACHINE_GUARD_NAME = "AudiobookCreationTool-Qwen3-ModelGuard-v1"

_WAIT_OBJECT_0, _WAIT_ABANDONED, _WAIT_TIMEOUT = 0x0, 0x80, 0x102
_ERROR_ACCESS_DENIED = 5


class MachineGuard:
    """One heavy Qwen3 model operation at a time across EVERY copy of the app on this computer (audit ACT67-AUD-003).

    ``FileLock`` lives in each installation's own runtime folder, so two extracted copies of the app lock two different
    files and could each load a multi-gigabyte model at once. This guard is a Windows named mutex instead: a kernel
    object every copy finds by name, with no file anywhere. It lives in the ``Global\\`` namespace only -- the whole
    machine, across Windows users and logon sessions (one GPU, one RAM) -- and it **fails closed**: a ``Local\\``
    mutex covers one logon session, so quietly falling back to it would drop the one-operation-per-computer guarantee
    (closure review ACT67-CLR-002). If the machine-wide mutex cannot be had, nothing is protected and the operation is
    refused, with ``failure`` saying which of three things happened:

    * ``"busy"``   -- another owner genuinely holds it right now (``acquire`` returns False);
    * ``"denied"`` -- Windows would not let this user open the existing mutex (``acquire`` returns False). Another Windows
      user's copy having it open is the usual cause, but that is not proven, so the message does not claim it;
    * creation or wait failed outright -- ``acquire`` raises ``Qwen3Unavailable`` carrying the Windows error number.

    Acquisition never waits: it succeeds at once or refuses, so nothing can hang on it. The kernel releases the mutex
    when its owner dies however it dies (the next owner sees WAIT_ABANDONED and simply takes it), so a crash cannot
    strand it. It belongs to the acquiring thread, which is why it is only ever used as a ``with`` block. Qwen3 runs on
    Windows only; elsewhere this is a no-op with ``scope`` "none".
    """

    DENIED_MESSAGE = ("Windows did not give this user permission to open the lock that keeps copies of this app from "
                      "loading Qwen3 models at the same time. Another Windows user's copy may have it open, or this may "
                      "be a permission problem. Qwen3 was not started, so two models cannot load at once. If no one else "
                      "is using Qwen3, restart the computer or ask an administrator.")

    def __init__(self, name: Optional[str] = None) -> None:
        self.name = name or MACHINE_GUARD_NAME
        self.scope: Optional[str] = None
        self.failure: Optional[str] = None
        self._handle = None

    @property
    def refusal_message(self) -> str:
        """What to tell the user after ``acquire`` returned False."""
        return self.DENIED_MESSAGE if self.failure == "denied" else MACHINE_BUSY_MESSAGE

    @property
    def held(self) -> bool:
        return self._handle is not None or self.scope == "none"

    @staticmethod
    def _kernel32():
        import ctypes
        from ctypes import wintypes

        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.argtypes = (ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR)
        k.CreateMutexW.restype = wintypes.HANDLE
        k.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
        k.WaitForSingleObject.restype = wintypes.DWORD
        k.ReleaseMutex.argtypes = (wintypes.HANDLE,)
        k.CloseHandle.argtypes = (wintypes.HANDLE,)
        return k, ctypes

    def acquire(self) -> bool:
        if self.held:
            return True
        if sys.platform != "win32":
            self.scope = "none"
            return True
        k, ctypes = self._kernel32()
        self.failure = None
        handle = k.CreateMutexW(None, False, "Global\\" + self.name)
        if not handle:
            error = ctypes.get_last_error()
            if error == _ERROR_ACCESS_DENIED:
                self.failure = "denied"
                return False
            raise Qwen3Unavailable("Windows could not create the lock that keeps two copies of this app from loading "
                                   f"Qwen3 models at the same time (error {error}), so Qwen3 was not started.")
        result = k.WaitForSingleObject(handle, 0)
        if result in (_WAIT_OBJECT_0, _WAIT_ABANDONED):
            self._handle = handle
            self.scope = "machine"
            return True
        error = ctypes.get_last_error()
        k.CloseHandle(handle)
        if result == _WAIT_TIMEOUT:
            self.failure = "busy"
            return False
        raise Qwen3Unavailable("Windows could not check the lock that keeps two copies of this app from loading Qwen3 "
                               f"models at the same time (error {error}), so Qwen3 was not started.")

    def release(self) -> None:
        if self.scope == "none":
            self.scope = None
            return
        if self._handle is None:
            return
        handle, self._handle = self._handle, None
        k, _ctypes = self._kernel32()
        try:
            k.ReleaseMutex(handle)
        finally:
            k.CloseHandle(handle)
            self.scope = None


MACHINE_BUSY_MESSAGE = ("Another copy of this app (possibly another Windows user's) is running a Qwen3 conversion, model "
                        "check or transcription right now, and only one can use the models at a time. Try again when "
                        "it has finished.")


class inference_lease:
    """Held while a conversion uses the Qwen3 environment and models, so an install or repair cannot change them under it.

    Two locks, two scopes. This installation's ``inference.lock`` keeps an install or repair of THIS copy from changing
    its files under a running worker. ``MachineGuard`` keeps every copy of the app on the computer to one heavy Qwen3
    model operation at a time -- the right limit for one GPU holding a multi-gigabyte model. Both are released when the
    block ends, by an exception too, and by the operating system if the process dies.
    """

    def __init__(self) -> None:
        self._lock = FileLock(inference_lock_path())
        self._guard = MachineGuard()

    def __enter__(self) -> "inference_lease":
        if not self._lock.acquire():
            raise Qwen3Unavailable(
                "The Qwen3 voices are being installed or repaired, or another conversion is using them right now. "
                "Try again when that has finished.")
        try:
            if not self._guard.acquire():
                raise Qwen3Unavailable(self._guard.refusal_message)
        except BaseException:
            self._lock.release()
            raise
        return self

    def __exit__(self, *exc) -> None:
        try:
            self._guard.release()
        finally:
            self._lock.release()


# --------------------------------------------------------------------------- #
# Platform and hardware
# --------------------------------------------------------------------------- #
def platform_supported() -> bool:
    """Windows only for now (owner ruling Q4). macOS is not claimed until it has been tested on a Mac."""
    return sys.platform == "win32"


def platform_reason() -> str:
    return ("The Qwen3 voices are not yet available on this platform. They currently need Windows; "
            "every other voice works as before.")


@dataclass(frozen=True)
class GpuInfo:
    name: str
    memory_mb: int


_GPU_CACHE: dict = {}


def _query_nvidia_smi() -> Optional[GpuInfo]:
    from shared import subprocess_utils

    try:
        result = subprocess_utils.run(
            ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=15)
    except Exception:  # noqa: BLE001 - no NVIDIA driver is an answer, not an error
        return None
    if result.returncode != 0 or not result.stdout.strip():
        return None
    name, _, memory = result.stdout.strip().splitlines()[0].partition(",")
    try:
        return GpuInfo(name.strip(), int(float(memory.strip())))
    except ValueError:
        return GpuInfo(name.strip(), 0)


#: Replaceable by tests; production always asks the driver.
gpu_probe: Callable[[], Optional[GpuInfo]] = _query_nvidia_smi


def detect_gpu(refresh: bool = False) -> Optional[GpuInfo]:
    """The first NVIDIA GPU the driver reports, or ``None``. Asked once per process."""
    if refresh or "gpu" not in _GPU_CACHE:
        _GPU_CACHE["gpu"] = gpu_probe()
    return _GPU_CACHE["gpu"]


def hardware_summary() -> str:
    """One sentence about where Qwen3 will run and how fast to expect it. Honest, never a promise.

    Empty on a platform where the voices are "not yet available": saying where Qwen3 *will run* there would claim a
    support that has not been tested (owner ruling Q4).
    """
    if not platform_supported():
        return ""
    gpu = detect_gpu()
    if gpu is not None:
        memory = f", {round(gpu.memory_mb / 1024)} GB" if gpu.memory_mb else ""
        return (f"Runs on your NVIDIA GPU ({gpu.name}{memory}). Speed depends on the computer: on the "
                "RTX 5070 it was tested on, narration took about 1.4 to 1.9 times as long as the audio it produced.")
    return ("No NVIDIA GPU was detected, so Qwen3 will run on the CPU, which is much slower and uses about 6 GB "
            "of memory. On the tested Ryzen 7 9800X3D it took about 2.2 times as long as the audio; "
            "your computer may be slower.")


# --------------------------------------------------------------------------- #
# Reference recording and transcript
# --------------------------------------------------------------------------- #
def reference_status(voice: Qwen3Voice) -> tuple[bool, str]:
    path = reference_path(voice)
    if not path.is_file():
        return False, (f"Setup required for {voice.label}: its reference recording '{reference_path(voice).name}' is "
                       "not present on this computer. This voice is unavailable here; every other voice is unaffected.")
    if sha256_file(path) != voice.reference_sha256:
        return False, (f"The reference recording '{reference_path(voice).name}' does not match the one {voice.label} "
                       "was approved against, so it will not be used. Restore the original file to use this voice.")
    return True, "ok"


@dataclass(frozen=True)
class Transcript:
    ok: bool
    text: str
    reason: str
    source: Optional[Path] = None
    #: True when the answer comes from (or failed on) a developer's deliberate local selection, not the shipped bundle.
    developer_override: bool = False


MAX_TRANSCRIPT_CHARS = 2000

BUNDLE_SCHEMA_VERSION = 1
BUNDLE_TOP_KEYS = frozenset({"schema_version", "bundle_revision", "entries"})
BUNDLE_ENTRY_KEYS = frozenset({"reference_id", "voice_id", "wav_sha256", "text", "text_sha256"})
BUNDLE_MAX_BYTES = 64 * 1024  # six short transcripts; anything larger is not the file the app shipped
_HEX64 = re.compile(r"[0-9a-f]{64}")


class TranscriptBundleError(ValueError):
    """The shipped transcript bundle is missing or not exactly what was approved. The message is a fixed sentence."""


def _reject_duplicate_keys(pairs: list) -> dict:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise TranscriptBundleError("the reference transcripts shipped with the app are damaged (a repeated field)")
    return dict(pairs)


def _bundle_text_problem(text: str) -> Optional[str]:
    import unicodedata

    if not text.strip():
        return "a blank transcript"
    if len(text) > MAX_TRANSCRIPT_CHARS:
        return "an implausibly long transcript"
    if text != text.strip():
        return "a transcript with leading or trailing spaces"
    if any(unicodedata.category(ch) == "Cc" for ch in text):
        return "a transcript with control characters"
    return None


def load_bundle(path: Optional[Path] = None) -> dict[str, str]:
    """``reference_id -> exact text`` for the six clones, after checking the WHOLE shipped bundle.

    The file must be exactly the approved shape: ``schema_version`` 1, an integer ``bundle_revision`` and exactly six
    ``entries``, each with exactly ``reference_id``, ``voice_id``, ``wav_sha256``, ``text`` and ``text_sha256``; the six
    reference ids are the registered clones, each with its registered voice id and recording hash, and each text is
    non-blank, within the production limit, without outer spaces or control characters, and hashes (UTF-8) to its
    ``text_sha256``. Anything else raises :class:`TranscriptBundleError` and no clone uses any of it: a damaged shipped
    file is not trusted in part. The text is returned exactly as stored (no strip, no normalisation). Hashing binds the
    texts to the recordings; it is integrity, not a publisher signature.
    """
    source = Path(path) if path is not None else bundled_transcripts_path()
    damaged = "the reference transcripts shipped with the app are damaged ({})".format
    try:
        if not source.is_file():
            raise TranscriptBundleError("the reference transcripts shipped with the app are missing")
        if source.stat().st_size > BUNDLE_MAX_BYTES:
            raise TranscriptBundleError(damaged("the file is too large"))
        raw = source.read_bytes()
    except OSError as exc:
        raise TranscriptBundleError("the reference transcripts shipped with the app could not be read") from exc
    if raw.startswith(b"\xef\xbb\xbf"):
        raise TranscriptBundleError(damaged("a byte-order mark"))
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
    except (UnicodeDecodeError, ValueError) as exc:
        if isinstance(exc, TranscriptBundleError):
            raise
        raise TranscriptBundleError(damaged("not valid JSON")) from exc
    if not isinstance(data, dict) or set(data) != BUNDLE_TOP_KEYS:
        raise TranscriptBundleError(damaged("unexpected top-level fields"))
    if type(data["schema_version"]) is not int or data["schema_version"] != BUNDLE_SCHEMA_VERSION:
        raise TranscriptBundleError(damaged("an unknown schema version"))
    if type(data["bundle_revision"]) is not int or data["bundle_revision"] < 1:
        raise TranscriptBundleError(damaged("an invalid bundle revision"))
    entries = data["entries"]
    clones = {v.reference_name: get_voice(v.voice_id) for v in QWEN3_VOICES if v.kind == KIND_CLONE}
    if not isinstance(entries, list) or len(entries) != len(clones):
        raise TranscriptBundleError(damaged(f"it must hold exactly {len(clones)} entries"))
    texts: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != BUNDLE_ENTRY_KEYS:
            raise TranscriptBundleError(damaged("an entry with unexpected fields"))
        if not all(isinstance(entry[key], str) for key in BUNDLE_ENTRY_KEYS):
            raise TranscriptBundleError(damaged("an entry field that is not text"))
        voice = clones.get(entry["reference_id"])
        if voice is None:
            raise TranscriptBundleError(damaged("an entry for an unknown recording"))
        if entry["reference_id"] in texts:
            raise TranscriptBundleError(damaged(f"two entries for {entry['reference_id']}"))
        if entry["voice_id"] != voice.voice_id:
            raise TranscriptBundleError(damaged(f"the wrong voice for {entry['reference_id']}"))
        if entry["wav_sha256"] != voice.reference_sha256:
            raise TranscriptBundleError(damaged(f"{entry['reference_id']} is bound to a different recording"))
        problem = _bundle_text_problem(entry["text"])
        if problem:
            raise TranscriptBundleError(damaged(f"{problem} for {entry['reference_id']}"))
        if not _HEX64.fullmatch(entry["text_sha256"]) or entry["text_sha256"] != transcript_sha256(entry["text"]):
            raise TranscriptBundleError(damaged(f"the transcript for {entry['reference_id']} fails its checksum"))
        texts[entry["reference_id"]] = entry["text"]
    return texts


def bundle_status() -> tuple[bool, str]:
    """``(ok, reason)`` for the shipped bundle as a whole. Cheap (one small file), never raises."""
    try:
        load_bundle()
    except TranscriptBundleError as exc:
        return False, str(exc)
    return True, "ok"


OVERRIDE_SCHEMA = 1
OVERRIDE_TOP_KEYS = frozenset({"schema", "voices"})
OVERRIDE_ENTRY_KEYS = frozenset({"reference_id", "wav_sha256", "text_sha256"})
OVERRIDE_MAX_BYTES = 16 * 1024


class OverrideSelectionError(ValueError):
    """The developer's transcript selection file cannot be trusted. The message is a fixed sentence (no file content)."""


def read_override_selection(path: Optional[Path] = None) -> dict[str, dict]:
    """``voice_id -> {"reference_id", "wav_sha256", "text_sha256"}`` from the developer's selection file; ``{}`` if absent.

    The whole file must be exactly ``{"schema": 1, "voices": {...}}`` with one exact entry per selected clone, keyed by its
    stable voice id; anything else raises :class:`OverrideSelectionError`. Reading this is not using it: callers check
    developer mode first.
    """
    source = Path(path) if path is not None else override_selection_path()
    damaged = OverrideSelectionError("the developer transcript selection file is damaged; clear it in Developer tools → "
                                     "Reference transcripts")
    try:
        if not os.path.lexists(source):
            return {}
        if is_link(source) or not source.is_file() or source.stat().st_size > OVERRIDE_MAX_BYTES:
            raise damaged
        data = json.loads(source.read_bytes().decode("utf-8"), object_pairs_hook=_reject_duplicate_keys)
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        raise damaged from exc
    if not isinstance(data, dict) or set(data) != OVERRIDE_TOP_KEYS or type(data["schema"]) is not int \
            or data["schema"] != OVERRIDE_SCHEMA or not isinstance(data["voices"], dict):
        raise damaged
    out: dict[str, dict] = {}
    for voice_id, entry in data["voices"].items():
        voice = _VOICE_BY_ID.get(voice_id)
        if voice is None or voice.kind != KIND_CLONE or not isinstance(entry, dict) or set(entry) != OVERRIDE_ENTRY_KEYS:
            raise damaged
        if not all(isinstance(entry[key], str) for key in OVERRIDE_ENTRY_KEYS) \
                or entry["reference_id"] != get_voice(voice_id).reference_name \
                or not _HEX64.fullmatch(entry["wav_sha256"]) or not _HEX64.fullmatch(entry["text_sha256"]):
            raise damaged
        out[voice_id] = dict(entry)
    return out


def _selected_local_transcript(voice: Qwen3Voice) -> Optional[Transcript]:
    """Developer mode only: the deliberately selected local text for *voice*, ``None`` when it was not selected, or a
    failed :class:`Transcript` when the selection no longer holds. It never falls back to the bundle."""
    selection_file = override_selection_path()

    def refused(reason: str, source: Optional[Path] = selection_file) -> Transcript:
        return Transcript(False, "", reason, source, developer_override=True)

    try:
        selected = read_override_selection(selection_file).get(voice.voice_id)
    except OverrideSelectionError as exc:
        return refused(str(exc))
    if selected is None:
        return None
    if selected["wav_sha256"] != voice.reference_sha256:
        return refused("the developer transcript selection was made for a different reference recording")
    store = local_store_path()
    try:
        data = json.loads(store.read_text(encoding="utf-8")) if store.is_file() else None
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict):
        return refused("the selected local transcript file is missing or could not be read", store)
    entry = data.get(voice.reference_name)
    text = entry.get("text") if isinstance(entry, dict) else None
    if not isinstance(entry, dict) or entry.get("approved") is not True or not isinstance(text, str):
        return refused("the selected local transcript is no longer approved", store)
    if entry.get("wav_sha256") != voice.reference_sha256:
        return refused("the selected local transcript is not bound to the current reference recording", store)
    problem = _bundle_text_problem(text)
    if problem:
        return refused(f"the selected local transcript is unusable ({problem})", store)
    if transcript_sha256(text) != selected["text_sha256"]:
        return refused("the selected local transcript changed after it was selected", store)
    return Transcript(True, text, "developer-selected local transcript", store, developer_override=True)


def load_transcript(voice_id: str, *, override: Optional[Path] = None) -> Transcript:
    """The approved reference transcript for one clone, or why there is none. Never approves anything.

    Normal use (no ``override``, developer mode off): the verified bundle shipped with the app, and nothing else — a
    local store, ``ACT_QWEN3_TRANSCRIPTS`` or a selection file is never consulted, so stale local state cannot shadow
    the shipped texts. There is no transcript-free fallback.

    Developer mode (v0.7.0 P03D) changes one thing: a clone the developer deliberately selected
    (:func:`override_selection_path`) uses its approved local text instead, but only while that text still hashes to the
    selected digest and is bound to the registered recording; otherwise the clone fails closed. Developer mode alone
    selects nothing.

    ``override`` is a maintainer's explicit choice of one local store (the clone-setup / transcript-review shape:
    ``{"Female-1": {"text": ..., "approved": true, "wav_sha256": ...}}``), refused outside developer mode. An entry
    there counts only when ``approved`` is the literal ``true`` and it was recorded against exactly the registered
    recording.
    """
    voice = get_voice(voice_id)
    if voice.kind != KIND_CLONE:
        return Transcript(True, "", "not needed")
    if override is None:
        if developer_mode():
            selected = _selected_local_transcript(voice)
            if selected is not None:
                return selected
        source = bundled_transcripts_path()
        try:
            return Transcript(True, load_bundle(source)[voice.reference_name], "ok", source)
        except TranscriptBundleError as exc:
            return Transcript(False, "", str(exc), source)
    source = Path(override)
    if not developer_mode():
        return Transcript(False, "", DEVELOPER_MODE_REQUIRED, source)
    if not source.is_file():
        return Transcript(False, "", "no approved reference transcript is available in the chosen file", source)
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Transcript(False, "", "the transcript file could not be read", source)
    entry = data.get(voice.reference_name) if isinstance(data, dict) else None
    if not isinstance(entry, dict):
        return Transcript(False, "", f"the transcript file has no entry for {voice.reference_name}", source)
    if entry.get("approved") is not True:
        return Transcript(False, "", "the reference transcript has not been approved yet", source)
    if entry.get("wav_sha256") != voice.reference_sha256:
        return Transcript(False, "", "the approved transcript is not bound to the current reference recording", source)
    text = entry.get("text")
    if not isinstance(text, str) or not text.strip():
        return Transcript(False, "", "the approved transcript is empty", source)
    if len(text) > MAX_TRANSCRIPT_CHARS:
        return Transcript(False, "", "the approved transcript is implausibly long", source)
    return Transcript(True, text.strip(), "ok", source)


def transcript_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- #
# The one question callers ask
# --------------------------------------------------------------------------- #
def voice_availability(voice_id: str, *, reference_check=None) -> tuple[bool, str]:
    """``(ok, reason)`` — can this Qwen3 voice run right now? Cheap, never raises, never touches the network.

    Order matters: the platform first (a Mac is told "not yet available", not "install it"), then the engine, then
    the model this voice needs, then — for clones — the reference recording and its approved transcript. Every
    reason names the single next step.
    """
    try:
        voice = get_voice(voice_id)
    except Qwen3Unavailable as exc:
        return False, str(exc)
    if not platform_supported():
        return False, platform_reason()
    try:
        ok, reason = environment_status()
        if not ok:
            return False, reason
        ok, reason = model_status(voice.model_key)
        if not ok:
            return False, reason
        if voice.kind == KIND_CLONE:
            ok, reason = (reference_check or reference_status)(voice)
            if not ok:
                return False, reason
            transcript = load_transcript(voice_id)
            if not transcript.ok and transcript.developer_override:
                return False, (f"Setup required for {voice.label}: {transcript.reason}. Select it again or return it to "
                               "the shipped transcript in Developer tools → Reference transcripts. The other voices are "
                               "unaffected.")
            if not transcript.ok:
                return False, (f"Setup required for {voice.label}: {transcript.reason}. Extract a fresh copy of the "
                               "app to restore the files it ships with. The Qwen3 preset voices, Edge, Kokoro and "
                               "Chatterbox are unaffected.")
    except Exception as exc:  # noqa: BLE001 - report it, never crash a panel
        return False, f"This voice could not be checked on this computer ({exc})."
    return True, "ok"


#: Inherited variables that steer which Python runs, what it imports or where pip installs, besides every ``PYTHON*`` and
#: ``PIP_*`` one: an activated venv or conda environment in the terminal (or IDE) that started the app sets these.
_INHERITED_STEERING = frozenset({"VIRTUAL_ENV", "VIRTUAL_ENV_PROMPT", "__PYVENV_LAUNCHER__", "CONDA_PREFIX",
                                 "CONDA_DEFAULT_ENV", "CONDA_PYTHON_EXE", "CONDA_EXE", "CONDA_SHLVL",
                                 "CONDA_PROMPT_MODIFIER"})


def _foreign_environment(entry: str, own: Path) -> bool:
    """Whether a ``PATH`` entry belongs to a Python environment other than *own*: a venv's ``Scripts``/``bin`` (its
    folder or the one above holds ``pyvenv.cfg``) or a conda environment's folders (``conda-meta`` up to two levels
    above, which covers ``Library\\bin``). Ordinary folders -- Windows, the GPU driver, CUDA, a base Python -- are not."""
    folder = Path(entry.strip().strip('"'))
    candidates = (folder, folder.parent, folder.parent.parent)
    try:
        for candidate in candidates[:2]:
            if (candidate / "pyvenv.cfg").is_file():
                return not venv_layout.same_path(candidate, own)
        return any((candidate / "conda-meta").is_dir() for candidate in candidates)
    except OSError:
        return False


def scrubbed_path(value: str, own: Path) -> str:
    """*value* (a ``PATH``) without empty entries and without folders of any other Python environment (the app's own
    ``.venv`` included). Order is kept; nothing is added."""
    return os.pathsep.join(entry for entry in value.split(os.pathsep)
                           if entry.strip() and not _foreign_environment(entry, own))


def worker_environment(base: Optional[dict] = None, own: Optional[Path] = None) -> dict:
    """The environment a Qwen3 worker or installer subprocess runs in.

    Isolated from the application's interpreter settings, offline for model loading, and with every cache pointed
    inside the repository tree so nothing is written to the user's profile. Every inherited ``PYTHON*``/``PIP_*``
    setting and activation variable is dropped, and ``PATH`` loses the folders of every other Python environment, so
    the engine's interpreter loads nothing of the app's ``.venv`` or of an environment activated where the app was
    started. Everything else on ``PATH`` (Windows, the GPU driver, CUDA) is kept as it was.
    """
    env = dict(os.environ if base is None else base)
    for name in list(env):
        upper = name.upper()
        if upper.startswith(("PYTHON", "PIP_")) or upper in _INHERITED_STEERING:
            del env[name]
        elif upper == "PATH":
            env[name] = scrubbed_path(env[name], venv_dir() if own is None else own)
    cache, scratch = cache_root(), ensure_runtime_dir(tmp_root())
    for name in ("hf", "torch", "numba", "xdg", "pip"):
        ensure_runtime_dir(cache / name)  # every cache destination handed to a subprocess is proved local first
    env.update({
        "TEMP": str(scratch), "TMP": str(scratch), "TMPDIR": str(scratch),
        "PYTHONNOUSERSITE": "1", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8",
        "HF_HOME": str(cache / "hf"), "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1",
        "TORCH_HOME": str(cache / "torch"), "NUMBA_CACHE_DIR": str(cache / "numba"),
        "XDG_CACHE_HOME": str(cache / "xdg"), "XDG_CONFIG_HOME": str(cache / "xdg"),
        "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_INPUT": "1",
        "GRADIO_ANALYTICS_ENABLED": "False", "HF_HUB_DISABLE_TELEMETRY": "1", "DO_NOT_TRACK": "1",
    })
    return env
