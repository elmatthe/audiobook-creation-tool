"""The ``optional-engines`` qualification: bounded REAL synthesis on Kokoro, Chatterbox Turbo and Qwen3-TTS (v0.7.2 Phase 8).

    verify.py --mode qualification --scenario optional-engines

Two voices per engine narrate one multi-paragraph text through the real TTS panel (``panel_run.py``, one contained process per
voice): for Chatterbox two of the six bundled reference voices, for Qwen3 one preset CustomVoice and one cloned voice. Eight workers
are asked for every time, because the local engines must stay at one whatever is asked.

**Offline, and nothing is installed.** The engines and models already on this computer are read where the application keeps them.
The panel uses a Python audit hook to refuse and record the non-loopback socket events it handles; it binds the panel's own
process only, never an engine's process or a native descendant. So (v0.8.2 Phase 9B-1F) each sample runs inside the per-run
offline boundary (``common.offline_boundary``), proved before anything is read in full or started; none is approved on this
computer yet, so the scenario is BLOCKED there, after its cheap prerequisites are named.

**Exact prerequisites** (v0.8.2 Phase 9B-1F). Each of the six voices is resolved through the voice registry to its engine and
voice id and asked of the panel's own readiness question (``epub2tts_gui.voice_readiness`` with the panel's own seams: the
engine, the model the voice loads, a clone's reference recording and transcript); a voice the application would refuse is
BLOCKED, never qualified. The exact files each voice loads are taken from the production contracts that pin them
(:func:`protected_files`: ``tts.model_assets`` for Kokoro's model and voice file and Chatterbox Turbo's nine files, the Qwen3
manifest for the model a Qwen3 voice uses, ``chatterbox_synth`` and ``qwen3_runtime`` for the reference recordings), with the
engine's interpreter and receipts, and recorded in ``identity.json``; Chatterbox's conditionals cache, which the two Chatterbox
voices read, is protected too (by its own content, which nothing pins). Every protected file is then read in full and its
SHA-256 held to the pinned one before anything runs (a missing, unreadable, resized or replaced file is BLOCKED as damaged),
and read in full again afterwards: the content must be unchanged.

**Protected paths and durable content** (v0.8.2 Phase 9B-1S, finding 9B-1F-C1). Every protected file is reached from the
application folder through real folders only: each component is walked without following any link, junction or other
reparse point (``venv_layout.unsafe_component``; one whose kind cannot be read counts as one), and a file outside the folder,
missing or not a regular file is named (:func:`path_problem`). Each full reading hashes the bytes of the very file that was
looked at, through the one handle it was opened with. Chatterbox's conditionals cache is listed the same way, before and
after the run, by its own inventory (:func:`conditionals_inventory`), separate from the pinned files. ``identity.json``'s
``protected`` section keeps both complete readings of every pinned file -- its path, engine, role, the voices that load it,
its pinned size and SHA-256, the reading before and the reading after (a read error in place of a reading) -- and the cache's
inventory and readings before and after; the receipts are recorded with their own SHA-256 and lock identity, before and
after. The gate's semantic contract (``helpers/scenario_semantics.py``) judges that record again.

**Held access** (v0.8.2 Phase 9B-1T, Codex's 9B-1S finding C1: a validated ancestor replaced by a junction between the walk
and the reading redirected the reading out of the application). A look at a path proves nothing about what a later open of it
resolves, so every protected reading and listing holds what it walks (:func:`_held_chain`, :func:`_read_held`): each folder
from the volume's root down to the file -- the application folder among them -- is opened without following it, judged by its
own handle (a real folder, no reparse point) and kept open while what is below it is opened. On Windows the folders are held
without delete sharing (``shared.work_area._pin_chain``'s pattern and handle primitives, but no anchor is followed), so none can
be renamed, moved or replaced until the reading ends; elsewhere each is opened relative to its held parent. The file is opened
in its held folder without following it (on Windows shared for reading only: no writer, no deletion while it is read), must be
the file just looked at and a regular one, and is read and hashed through that one descriptor; every handle is released on
every path. The pinned files and references, the conditionals cache (listed through held folders), the engine receipts (their
digest, and the lock parsed from the very bytes hashed) and the model verification records are all read this way. What it
guarantees: each reading read the file inside the application at that moment. Two equal readings show the same content at
two moments, not that the content never changed in between (during inference); neither reading changes any permission.

**Two different questions, kept apart.** The structural inventory (:func:`fingerprint`: names and sizes under each watched
folder, unreadable entries named) shows what was added, removed or resized there; it cannot see a file replaced by other bytes
of the same size. Content integrity (:func:`content_identity`) is the full SHA-256 of each exact protected file, and only it
can. Neither is taken for the other: the checks say which one they are.

**Which engine is qualified** (v0.8.2 Phase 9B-1, independent finding 9A-06). Each engine is the one the application itself would
run, asked of the application: the environment its own selection names (``kokoro_env.env_dir``, ``chatterbox_env.env_dir``,
``qwen3_runtime.venv_dir``), judged ready by its own readiness check (``kokoro_env.assess``, ``chatterbox_env.assess``,
``qwen3_runtime.environment_status``: install record, identity, lock and receipt), with its interpreter present -- and it must be
this version's own engine environment, ``.venv-engines/<engine>`` from the engine registry. An earlier version's engine the app
would still run (Qwen3's ``.venv/engines/qwen3`` or ``.venv-qwen3``) is not this version's engine, so it is BLOCKED, never
qualified in its place; so is an engine that is absent, unfinished, damaged or without its interpreter. What is fingerprinted is
that selected environment, never a folder beside it.

What is judged is the published MP3, decoded independently: that it is all there (a duration the text's length allows, speech
throughout, no long hole where a chunk went missing), that it ends as a narration ends (quiet, not cut off, no long tail), and
that source files are untouched. What is NOT judged: how it sounds. Listening is the owner's, and the samples are kept for it
under ``samples/`` in this run's folder.
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

sys.path.insert(0, str(HERE.parent))
from helpers import scenario_semantics  # noqa: E402  (standard library only: the semantic contract's own predicates)

RUNTIME = common.REPO_ROOT / "files" / "runtime-data"
#: engine -> the two voices narrated (the reviewed scope: three engines, two voices each)
VOICES = {
    "kokoro": ("Kokoro Female (Default) - Heart (en-US)", "Kokoro Male - George (en-UK)"),
    "chatterbox": ("Chatterbox - Female 1", "Chatterbox - Male 3"),
    "qwen3": ("Qwen3 - Ryan", "Qwen3 - Male 2"),
}
TEXT = """Chapter One.

The lighthouse keeper climbed the narrow stairs as the storm gathered over the harbour. He counted every step, as he had done for thirty years, and at the top he lit the great lamp. Far below, the first waves broke white against the rocks.

"Will it hold?" asked the boy, who had followed him up without being asked. The keeper did not answer at once. He trimmed the wick, wiped the glass with his sleeve, and listened to the wind find the gaps in the old stone.

By midnight the lamp was the only light for thirty miles. Two fishing boats came in under it, slowly, one behind the other, and the men on deck raised their hands to the tower as they passed.

In the morning the sea was flat and grey. The boy slept on a coil of rope by the door, and the keeper wrote one line in the log: the light was kept.
"""
#: Kokoro takes up to 3,000 characters in one piece, so its text is long enough to need two.
MORE = """
Chapter Two.

The supply boat came on the first calm day, low in the water with oil, flour and a crate of books that nobody had ordered. Its captain was a narrow woman called Maren, who talked the whole way up the path and stopped only to count the steps under her breath. She had counted them every month for eleven years and had never once reached the same number twice.

"You have a visitor," she said, and nodded at the boy, who was pretending to mend a net. "Does he belong to anyone?" The keeper said that he belonged to the weather, as far as he could tell, and that the weather had not been back to collect him.

They unloaded until noon. The oil went into the cool room under the stairs, forty tins in four rows, and the flour went up to the kitchen in two trips. The books stayed in their crate by the door. Maren said they were from a school on the mainland that had closed, and that the teacher had written the lighthouse on the lid because it was the only address she could think of where somebody would certainly be at home.

Chapter Three.

That winter the boy read every book in the crate, some of them twice. He read aloud in the evenings, slowly at first and then faster, while the keeper cleaned the lamp and pretended not to listen. There was a book about rivers, a book about the stars, and a thin green book of poems that neither of them understood and both of them liked.

On the longest night of the year the wind dropped completely. The sea lay still enough to show the light back to itself, one bright road running from the rocks to the edge of the world. The boy closed the book about the stars and went to the window. "It looks like a door," he said. The keeper came and stood beside him, and for once he agreed.

When spring came the boat brought a letter. It was addressed to the lighthouse, in careful handwriting, and it asked whether the books had arrived and whether anyone had found a use for them. The keeper gave the boy a pencil and the back of a chart, and the boy wrote for most of an afternoon. He began with the rivers.

Chapter Four.

The answer took a month to come back, and it was longer than the letter that had been sent. The teacher wrote that she had kept the school for nineteen years and had never been sure that anything she taught had travelled further than the playground wall. She asked which poem they had liked best. She asked whether the stars looked different from a tower. She asked, in a careful postscript, whether the boy would like more books, because she had a great many and nowhere to put them.

The keeper read it twice and put it under the lamp glass, where he kept the things he meant to answer. The boy read it nine times. Then he went down to the rocks to wait for the boat, although it was not due for another three weeks, and the keeper let him.
"""
TEXTS = {"kokoro": TEXT + MORE, "chatterbox": TEXT, "qwen3": TEXT}


def model_needs(root: Path) -> dict[str, tuple[Path, ...]]:
    """What each engine's two voices need besides the engine itself: the models (and Chatterbox's reference recordings)."""
    runtime = Path(root) / "files" / "runtime-data"
    hub = runtime / "models" / "huggingface" / "hub"
    return {"kokoro": (hub / "models--hexgrad--Kokoro-82M",),
            "chatterbox": (hub / "models--ResembleAI--chatterbox-turbo", Path(root) / "files" / "Cloned-Voice-Uploads"),
            "qwen3": (runtime / "models" / "qwen3-tts",)}


def _shown(path: Path, root: Path) -> str:
    try:
        return Path(path).relative_to(root).as_posix()
    except ValueError:
        return str(path)


def engine_environments(root: Path) -> tuple[dict[str, dict], list[str]]:
    """``({engine: {"environment", "python"}}, [why not])``: the environment the application itself would run each engine in, and
    why any of them cannot be qualified (see the module docstring). Cheap: the application's own checks start no process."""
    if str(common.SCRIPTS) not in sys.path:
        sys.path.insert(0, str(common.SCRIPTS))
    from shared import chatterbox_env, kokoro_env, venv_layout
    from tts import qwen3_runtime
    from tts.engines import registry

    root = Path(root)
    selected: dict[str, dict] = {}
    problems: list[str] = []
    for key in VOICES:
        own = root.joinpath(*registry.definition(key).environment.split("/"))
        if key == "qwen3":
            if not venv_layout.same_path(qwen3_runtime.repo_root(), root):
                problems.append(f"qwen3: the engine code answers for {qwen3_runtime.repo_root()}, not {root}")
                continue
            folder, python = qwen3_runtime.venv_dir(), qwen3_runtime.venv_python()
            with held_records(root):  # v0.8.2 Phase 9B-1U: its receipt is read held, never by path
                ready, reason = qwen3_runtime.environment_status()
        else:
            module = kokoro_env if key == "kokoro" else chatterbox_env
            folder, python = module.env_dir(root), module.python(root)
            with held_records(root):  # v0.8.2 Phase 9B-1U: its receipt is read held, never by path
                state = module.assess(root)
            ready, reason = state.state == module.READY, state.reason
        selected[key] = {"environment": Path(folder), "python": Path(python)}
        if not venv_layout.same_path(folder, own):
            problems.append(f"{key}: the application would run an earlier version's engine ({_shown(folder, root)}), not this "
                            f"version's {_shown(own, root)}, which is not installed; install it before qualifying")
            continue
        if not ready:
            problems.append(f"{key}: {reason or 'not ready'}")
        if not Path(python).is_file():
            problems.append(f"{key}: its interpreter {_shown(python, root)} is missing")
    return selected, problems


def watched_folders(root: Path, environments: dict[str, dict]) -> dict[str, Path]:
    """What must be unchanged by the run: the models, the environment the application selected for each engine (never another
    folder beside it), Chatterbox's conditionals cache and the reference recordings."""
    runtime = Path(root) / "files" / "runtime-data"
    return {"models": runtime / "models",
            **{f"{engine}-engine": Path(entry["environment"]) for engine, entry in environments.items()},
            "chatterbox-conditionals": runtime / "chatterbox", "reference-voices": Path(root) / "files" / "Cloned-Voice-Uploads"}


def fingerprint(root: Path) -> dict:
    """The structural inventory of *root*: how many files and bytes, a digest of every name and size, and every entry whose
    size could not be read (named, never skipped: an unreadable file is not an absent one). Names and sizes only -- a file
    replaced by other bytes of the same size is invisible here (that is :func:`content_identity`'s question). Reading it
    changes nothing."""
    import hashlib

    root = Path(root)
    digest, count, total, unreadable = hashlib.sha256(), 0, 0, []
    if not root.exists():
        return {"exists": False, "files": 0, "bytes": 0}
    if root.is_file():
        return {"exists": True, "files": 1, "bytes": root.stat().st_size}
    for folder, folders, files in os.walk(root):
        folders.sort()
        for name in sorted(files):
            if name.endswith((".pyc", ".lock")):
                continue
            path = Path(folder) / name
            try:
                size = path.stat().st_size
            except OSError as exc:
                unreadable.append(f"{path.relative_to(root).as_posix()} ({type(exc).__name__})")
                continue
            count += 1
            total += size
            digest.update(f"{path.relative_to(root).as_posix()}\0{size}\n".encode())
    record = {"exists": True, "files": count, "bytes": total, "digest": digest.hexdigest()[:16]}
    if unreadable:
        record["unreadable"] = unreadable[:20]
    return record


# --------------------------------------------------------------------------- the exact prerequisites (v0.8.2 Phase 9B-1F)
def voice_identities() -> dict[str, dict]:
    """``{label: {"engine", "voice_id"}}`` of the six voices, through the voice registry (the panel's one label-to-identity
    route). A label the registry does not hold, or holds for another engine, is a problem, never guessed around."""
    if str(common.SCRIPTS) not in sys.path:
        sys.path.insert(0, str(common.SCRIPTS))
    from tts import voice_registry

    identities = {}
    for engine, labels in VOICES.items():
        for label in labels:
            entry = voice_registry.get_voice(label)
            identities[label] = {"engine": engine, "voice_id": entry.voice_id if entry is not None else None,
                                 "registered_for": entry.backend if entry is not None else None}
    return identities


def protected_files(root: Path) -> tuple[dict[str, dict], list[str]]:
    """``({path: {"engine", "role", "size", "sha256", "voices"}}, [problems])``: every file the six voices load, with the size
    and SHA-256 the production contract pins (``size`` is ``None`` where the contract pins only the content: a reference
    recording), and each file of Chatterbox's conditionals cache (role ``cache``: nothing pins it, so only its own content
    before the run is what it must still be after). A file two voices share is listed once, naming both. No file is read
    here; only the cache folder is listed."""
    files, problems = pinned_files(root)
    inventory, cached = conditionals_inventory(root)
    problems += [f"the Chatterbox conditionals cache: {problem}" for problem in inventory["problems"]]
    for path in cached:
        files[str(path)] = cache_entry()
    from shared import venv_layout

    for path in files:
        if not venv_layout.is_within(os.path.abspath(root), os.path.abspath(path)):
            problems.append(f"{path} is outside this application's folder")
    return files, problems


def pinned_files(root: Path) -> tuple[dict[str, dict], list[str]]:
    """The pinned part of :func:`protected_files` (v0.8.2 Phase 9B-1T): every file the six voices load with its production
    pin, from the production contracts alone -- nothing on disk is read or listed."""
    from tts import chatterbox_synth, model_assets, qwen3_runtime

    files: dict[str, dict] = {}
    problems: list[str] = []

    def add(engine: str, role: str, path: Path, size, sha256: str, label: str) -> None:
        entry = files.setdefault(str(path), {"engine": engine, "role": role, "size": size, "sha256": sha256, "voices": []})
        if (entry["size"], entry["sha256"]) != (size, sha256):
            problems.append(f"{_shown(path, root)} is pinned twice with different identities")
        entry["voices"].append(label)

    for label, identity in voice_identities().items():
        engine, voice_id = identity["engine"], identity["voice_id"]
        if voice_id is None or identity["registered_for"] != engine:
            problems.append(f"{engine} / {label}: the voice registry holds it for {identity['registered_for']!r}, not {engine}")
            continue
        try:
            if engine == "kokoro":
                folder = model_assets.snapshot_dir(model_assets.kokoro_set())
                for name in (*model_assets.KOKORO_MODEL_NAMES, model_assets.kokoro_voice_name(voice_id)):
                    size, sha256 = model_assets.KOKORO_FILES[name]
                    add(engine, "model", folder.joinpath(*name.split("/")), size, sha256, label)
            elif engine == "chatterbox":
                folder = model_assets.snapshot_dir(model_assets.chatterbox_set())
                for name, (size, sha256) in model_assets.CHATTERBOX_FILES.items():
                    add(engine, "model", folder.joinpath(*name.split("/")), size, sha256, label)
                reference = chatterbox_synth.get_reference_voice(voice_id)
                add(engine, "reference", chatterbox_synth.reference_source_path(voice_id), None, reference.source_sha256, label)
            else:
                voice = qwen3_runtime.get_voice(voice_id)
                spec = qwen3_runtime.model_spec(voice.model_key)
                for name, info in spec.files.items():
                    add(engine, "model", spec.directory.joinpath(*name.split("/")), info["size"], info["sha256"], label)
                if voice.kind == qwen3_runtime.KIND_CLONE:
                    add(engine, "reference", qwen3_runtime.reference_path(voice), None, voice.reference_sha256, label)
        except Exception as exc:  # noqa: BLE001 - a contract that cannot be read is a prerequisite problem, named
            problems.append(f"{engine} / {label}: its pinned files could not be listed ({type(exc).__name__}: {exc})")
    return files, problems


# --------------------------------------------------------------------------- the candidate's own expectation (9B-1T, A1/C1)
#: The kind of independent expectation the optional-engines contract names (``pass_requires.exact.expectation``).
EXPECTATION = "optional-engines-assets/1"


class ExpectationUnavailable(RuntimeError):
    """The candidate's production metadata could not give a complete expectation; nothing then qualifies."""


def expected_assets(root: Path) -> dict:
    """What the candidate's own production metadata says the qualification must observe (v0.8.2 Phase 9B-1T, Codex's 9B-1S
    findings A1/C1): independent of any run, derived only from lightweight production contracts -- the voice registry, the
    Kokoro and Chatterbox model pins (``tts.model_assets``), the reference pins (``chatterbox_synth``, ``qwen3_runtime``), the
    Qwen3 model manifest, the engine registry's environments and each engine project's lock identity (``engine_env``). No
    model or recording is read, no engine is imported or initialised, nothing is listed on disk. Paths are relative to the
    application folder at *root*:

    * ``voices``: each of the six voices' engine, registry voice id and the exact files it loads;
    * ``pinned``: each of those files (38), its engine, role, the voices that load it, and its pinned size and SHA-256;
    * ``engines``: each engine's own environment and interpreter; ``receipts``: each engine receipt's path and the lock
      identity it must name; ``records``: each model verification record's path.

    Raises :class:`ExpectationUnavailable` when the contracts cannot give it completely."""
    from shared import engine_env, uv_runner
    from tts import model_assets, qwen3_runtime
    from tts.engines import registry

    root = Path(root)
    files, problems = pinned_files(root)
    identities = voice_identities()

    def relative(path) -> str:
        shown = _shown(Path(path), root)
        if Path(shown).is_absolute() or shown.startswith(".."):
            problems.append(f"{path} is outside this application's folder")
        return shown

    pinned = {relative(path): {"engine": want["engine"], "role": want["role"], "voices": sorted(want["voices"]),
                               "size": want["size"], "sha256": want["sha256"]} for path, want in files.items()}
    voices = {label: {"engine": item["engine"], "voice_id": item["voice_id"],
                      "files": sorted(path for path, want in pinned.items() if label in want["voices"])}
              for label, item in identities.items()}
    engines, receipts = {}, {}
    for engine in VOICES:
        environment = root.joinpath(*registry.definition(engine).environment.split("/"))
        engines[engine] = {"environment": relative(environment), "python": relative(uv_runner.venv_python(environment))}
        receipts[engine] = {"path": relative(engine_env.receipt_path(root, engine)), "lock": engine_env.lock_identity(root, engine)}
        if receipts[engine]["lock"] is None:
            problems.append(f"{engine}: the candidate's engine project has no lock identity")
    records = {"kokoro-models": relative(model_assets.record_path(model_assets.kokoro_set())),
               "chatterbox-models": relative(model_assets.record_path(model_assets.chatterbox_set()))}
    for key in sorted({qwen3_runtime.get_voice(item["voice_id"]).model_key for item in identities.values()
                       if item["engine"] == "qwen3" and item["voice_id"]}):
        records[f"qwen3-{key}"] = relative(qwen3_runtime.marker_path(key))
    if problems:
        raise ExpectationUnavailable("; ".join(problems))
    return {"schema": EXPECTATION, "voices": voices, "pinned": pinned, "engines": engines, "receipts": receipts,
            "records": records}


def cache_entry() -> dict:
    """A file of Chatterbox's conditionals cache: nothing pins it; the two Chatterbox voices read it."""
    return {"engine": "chatterbox", "role": "cache", "size": None, "sha256": None, "voices": list(VOICES["chatterbox"])}


# --------------------------------------------------------------------------- held access (v0.8.2 Phase 9B-1T, Codex's 9B-1S C1)
# Codex reproduced a validated ancestor replaced by a junction between the walk (path_problem) and the reading: the reading
# then hashed the redirected out-of-root file. A look at a path proves nothing about the path a later open resolves. So every
# protected reading and listing HOLDS what it walks: each folder from the volume's root down is opened without following it,
# judged by its own handle (a real folder, no reparse point) and kept open while what is below it is opened -- on Windows
# without delete sharing (``shared.work_area._pin_chain``'s pattern, whose handle primitives these are), so a held folder cannot
# be renamed, moved or replaced until it is released; elsewhere opened relative to the held parent (``openat``), so a rename
# cannot redirect what is opened through it. Unlike the work area's TEMP anchor, no anchor is followed: an application folder
# reached through a link anywhere above it is refused too. Every handle is released on every path (an ExitStack).
_WINDOWS = sys.platform == "win32"
_ATTRIBUTE_DIRECTORY = 0x10
_ATTRIBUTE_REPARSE_POINT = 0x400
_GENERIC_READ = 0x80000000
_SHARE_READ = 0x1
#: The most a receipt or model verification record may hold to be parsed (they are small JSON records).
_RECORD_LIMIT = 1 << 20


class _Unsafe(Exception):
    """A component that is a link, junction or other reparse point, not a folder, or could not be held: never followed."""

    def __init__(self, path: str) -> None:
        super().__init__(path)
        self.path = path


class _Held:
    """One folder held open: its full path (messages; on Windows, what is opened below it resolves through held folders only)
    and its handle (Windows) or descriptor (elsewhere)."""

    __slots__ = ("path", "ref")

    def __init__(self, path: str, ref) -> None:
        self.path, self.ref = path, ref

    def __repr__(self) -> str:
        return f"_Held({self.path!r})"


def _hold_dir(parent: _Held | None, name: str) -> _Held:
    """Open the folder *name* below *parent* (*name* is the volume's root when *parent* is None) without following it, and
    hold it; raises :class:`_Unsafe` for a reparse point or a non-folder, ``OSError`` when it cannot be opened."""
    path = name if parent is None else os.path.join(parent.path, name)
    if _WINDOWS:
        from shared import work_area

        handle = work_area._open(path, work_area._FILE_LIST_DIRECTORY | work_area._FILE_READ_ATTRIBUTES
                                 | work_area._SYNCHRONIZE, work_area._SHARE_READ_WRITE)
        try:
            attributes = work_area._attributes(handle)
        except BaseException:
            work_area._close(handle)
            raise
        if attributes & _ATTRIBUTE_REPARSE_POINT or not attributes & _ATTRIBUTE_DIRECTORY:
            work_area._close(handle)
            raise _Unsafe(path)
        return _Held(path, handle)
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
    try:
        fd = os.open(name, flags) if parent is None else os.open(name, flags | os.O_NOFOLLOW, dir_fd=parent.ref)
    except OSError as exc:
        if exc.errno in (errno.ELOOP, errno.ENOTDIR):
            raise _Unsafe(path) from exc
        raise
    try:
        if not stat.S_ISDIR(os.stat(fd).st_mode):
            raise _Unsafe(path)
    except BaseException:
        os.close(fd)
        raise
    return _Held(path, fd)


def _open_leaf(parent: _Held, name: str) -> int:
    """Open the file *name* in the held folder *parent* for reading, without following it, and return a descriptor that owns
    the handle. On Windows it is shared for reading only (no writer and no deletion while it is held) and refused when the
    handle shows a reparse point; elsewhere O_NOFOLLOW (and O_NONBLOCK, so a FIFO cannot block) relative to the held folder."""
    path = os.path.join(parent.path, name)
    if _WINDOWS:
        import msvcrt

        from shared import work_area

        handle = work_area._open(path, _GENERIC_READ, _SHARE_READ)
        try:
            if work_area._attributes(handle) & _ATTRIBUTE_REPARSE_POINT:
                raise _Unsafe(path)
            return msvcrt.open_osfhandle(handle, os.O_RDONLY)
        except BaseException:
            work_area._close(handle)
            raise
    try:
        return os.open(name, os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0), dir_fd=parent.ref)
    except OSError as exc:
        if exc.errno == errno.ELOOP:
            raise _Unsafe(path) from exc
        raise


def _close_held(item) -> None:
    """Release a held folder (:class:`_Held`) or a leaf descriptor."""
    if isinstance(item, _Held):
        if _WINDOWS:
            from shared import work_area

            work_area._close(item.ref)
        else:
            os.close(item.ref)
    else:
        os.close(item)


def _list_held(held: _Held) -> list:
    """The entries of a held folder (on Windows by its path, which resolves through held folders only; elsewhere by its
    descriptor)."""
    with os.scandir(held.path if _WINDOWS else held.ref) as listing:
        return list(listing)


def _lstat_leaf(parent: _Held, name: str):
    return os.lstat(os.path.join(parent.path, name)) if _WINDOWS else os.lstat(name, dir_fd=parent.ref)


@contextlib.contextmanager
def _held_chain(path):
    """Hold every folder from the volume's root down to *path*'s parent; yields ``(parent, leaf name)``. A folder that cannot
    be held for any reason but its absence is :class:`_Unsafe` (an unreadable component); an absent one raises
    ``FileNotFoundError``. Everything held is released when the block ends, however it ends."""
    parts = Path(os.path.abspath(path)).parts
    with contextlib.ExitStack() as stack:
        held = None
        for name in parts[:-1]:
            try:
                held = _hold_dir(held, name)
            except (FileNotFoundError, _Unsafe):
                raise
            except OSError as exc:
                raise _Unsafe(name if held is None else os.path.join(held.path, name)) from exc
            stack.callback(_close_held, held)
        yield held, parts[-1]


def _component_problem(exc: _Unsafe, path, root) -> str:
    if os.path.normcase(exc.path) == os.path.normcase(os.path.abspath(path)):
        return "reached through a link"
    return f"reached through a link, junction or unreadable component ({_shown(Path(exc.path), root)})"


def conditionals_inventory(root: Path) -> tuple[dict, list[Path]]:
    """Chatterbox's conditionals cache, listed without following any link (v0.8.2 Phase 9B-1S):
    ``({"folder", "exists", "listed", "problems"}, [files])``. The folder must be reached from the application folder through
    real folders only; inside it a link, junction or other reparse point, an entry that is neither a folder nor a regular
    file, or a folder that cannot be read is a problem, and the inventory is then not complete (``listed`` False). An absent
    cache is listed, and empty.

    v0.8.2 Phase 9B-1T (Codex's 9B-1S C1): listed through held folders only (:func:`_held_chain`): the cache folder and every
    folder above it is held while it is listed, and each folder below it is held before it is entered, so the traversal
    stays inside the folder it was asked for."""
    from shared import venv_layout
    from tts import chatterbox_synth

    folder = Path(chatterbox_synth.conditionals_dir())
    record: dict = {"folder": _shown(folder, root), "exists": False, "listed": False, "problems": []}
    problems = record["problems"]
    if not venv_layout.is_within(os.path.abspath(root), os.path.abspath(folder)):
        problems.append(f"{record['folder']} is a link, junction or unreadable component, or outside the application")
        return record, []
    files: list[Path] = []

    def visit(held: _Held) -> None:
        try:
            entries = _list_held(held)
        except OSError as exc:
            problems.append(f"{_shown(Path(held.path), root)}: unreadable ({type(exc).__name__})")
            return
        for entry in sorted(entries, key=lambda item: item.name):
            path = Path(held.path) / entry.name
            shown = _shown(path, root)
            try:
                info = entry.stat(follow_symlinks=False)
            except OSError as exc:
                problems.append(f"{shown}: unreadable ({type(exc).__name__})")
                continue
            if entry.is_symlink() or getattr(info, "st_file_attributes", 0) & _ATTRIBUTE_REPARSE_POINT:
                problems.append(f"{shown} is a link, junction or unreadable entry")
            elif stat.S_ISDIR(info.st_mode):
                try:
                    inner = _hold_dir(held, entry.name)
                except _Unsafe:
                    problems.append(f"{shown} is a link, junction or unreadable entry")
                    continue
                except OSError as exc:
                    problems.append(f"{shown}: unreadable ({type(exc).__name__})")
                    continue
                try:
                    visit(inner)
                finally:
                    _close_held(inner)
            elif stat.S_ISREG(info.st_mode):
                files.append(path)
            else:
                problems.append(f"{shown}: not a regular file")

    try:
        with _held_chain(folder) as (parent, name):
            try:
                held = _hold_dir(parent, name)
            except _Unsafe:
                raise
            except FileNotFoundError:
                raise
            except OSError as exc:
                raise _Unsafe(os.path.join(parent.path, name)) from exc
            try:
                record["exists"] = True
                visit(held)
            finally:
                _close_held(held)
    except FileNotFoundError:
        record.update(exists=False, listed=not problems)
        return record, []
    except _Unsafe as exc:
        problems.append(f"{_shown(Path(exc.path), root)} is a link, junction or unreadable component, or outside the application")
        return record, []
    record["listed"] = not problems
    return record, sorted(files)


def path_problem(root: Path, path) -> str:
    """Why *path* cannot be read as a protected file of the application at *root*, or ``""`` (v0.8.2 Phase 9B-1S): outside
    the application folder, reached through a link, junction or other reparse point -- or a component whose kind cannot be
    read -- on the way down from *root* (``venv_layout.unsafe_component``), missing, or not a regular file."""
    from shared import venv_layout

    root_abs, path_abs = os.path.abspath(root), os.path.abspath(path)
    if not venv_layout.is_within(root_abs, path_abs):
        return "outside this application's folder"
    unsafe = venv_layout.unsafe_component(root_abs, path_abs)
    if unsafe is not None:
        return ("reached through a link" if Path(unsafe) == Path(path_abs) else
                f"reached through a link, junction or unreadable component ({_shown(unsafe, root)})")
    try:
        info = os.lstat(path_abs)
    except FileNotFoundError:
        return "missing"
    except OSError as exc:
        return f"unreadable ({type(exc).__name__})"
    import stat

    return "" if stat.S_ISREG(info.st_mode) else "not a regular file"


class RecordRefused(OSError):
    """A protected record that the held reader would not give (v0.8.2 Phase 9B-1U): reached through a link, junction or
    unreadable component, outside the application, irregular, replaced between the look and the read, unreadable, or larger
    than a record may be. An ``OSError``: every production reader answers it as an unreadable record (not ready) -- and no
    production reader retries by path."""


def held_record_reader(root: Path):
    """The reader the qualification gives ``shared.record_access`` (v0.8.2 Phase 9B-1U, Codex's 9B-1T C1): each receipt or
    model verification record the production readiness checks read is read under held access (:func:`_read_held`) inside the
    application at *root*, at most :data:`_RECORD_LIMIT` bytes, or refused (:class:`RecordRefused`; a missing record is
    ``FileNotFoundError``). It never reads a path the ordinary way, so a refusal is never followed by a path read."""
    def read(path: Path) -> bytes:
        why = path_problem(root, path)
        if why == "missing":
            raise FileNotFoundError(errno.ENOENT, "the record is missing", str(path))
        reading = {"problem": why} if why else _read_held(root, path, keep=_RECORD_LIMIT)
        if "problem" in reading:
            raise RecordRefused(f"{_shown(Path(path), root)}: {reading['problem']}")
        if "bytes" not in reading:
            raise RecordRefused(f"{_shown(Path(path), root)}: {reading['size']} bytes, more than a record may hold "
                                f"({_RECORD_LIMIT})")
        return reading["bytes"]

    return read


@contextlib.contextmanager
def held_records(root: Path):
    """Every receipt and model verification record the production readiness checks read, read held (v0.8.2 Phase 9B-1U):
    the qualification's readiness probes run inside this block."""
    from shared import record_access

    with record_access.reading_through(held_record_reader(Path(root))):
        yield


def voice_readiness_problems(root: Path) -> tuple[dict[str, str], list[str]]:
    """``({label: the panel's answer}, [problems])``: each voice asked of the panel's own readiness question with the panel's
    own seams (``epub2tts_gui.voice_readiness``: the engine, the model the voice loads, a clone's reference and transcript).
    The readiness probe requires a usable model record and checks reference paths structurally. The two held full
    readings establish content.

    v0.8.2 Phase 9B-1U (Codex's 9B-1T C1): asked inside :func:`held_records` for the application at *root*, so every engine
    receipt and model verification record those checks read is read held, never by path."""
    from tts import chatterbox_synth, epub2tts_gui, qwen3_runtime, voice_registry

    def reference_available(path: Path) -> tuple[bool, str]:
        problem = path_problem(root, path)
        return (False, f"the reference recording {path.name} is not present as a safe file ({problem})") if problem else (True, "")

    def qwen3(voice_id: str) -> tuple[bool, str]:
        return qwen3_runtime.voice_availability(
            voice_id, reference_check=lambda voice: reference_available(qwen3_runtime.reference_path(voice)))

    def chatterbox(voice_id: str) -> tuple[bool, str]:
        return chatterbox_synth.voice_availability(
            voice_id, reference_check=lambda selected: reference_available(chatterbox_synth.reference_source_path(selected)))

    answers, problems = {}, []
    with held_records(root):
        for engine, labels in VOICES.items():
            for label in labels:
                entry = voice_registry.get_voice(label)
                ok, reason = epub2tts_gui.voice_readiness(
                    entry, qwen3=qwen3, omnivoice=lambda voice_id: (False, "OmniVoice is not part of this scenario"),
                    chatterbox=chatterbox, local_assets=epub2tts_gui._default_local_assets)
                answers[label] = "ready" if ok else str(reason)
                if not ok:
                    problems.append(f"{engine} / {label}: the application would not run this voice: {reason}")
    return answers, problems


def receipts(root: Path, environments: dict[str, dict]) -> dict[str, dict]:
    """What vouches for each engine and model now, for the record: the engine environment's receipt (its own check's answer
    and the receipt's SHA-256), and each model's verification record (present, and its SHA-256).

    v0.8.2 Phase 9B-1T (Codex's 9B-1S C1): each receipt and record is read under held access (:func:`_read_held`), and the
    lock a receipt names is parsed from the very bytes that were hashed, never read again by path: a receipt reached
    through a link is a named problem, and no lock is recorded from it.

    v0.8.2 Phase 9B-1U (Codex's 9B-1T C1: the readiness answer still read the receipt again by path, also after the held
    read refused it). Each receipt is read ONCE, held; its digest, its parsed payload, the lock it names and the
    application's own judgement of it (``engine_env.parse_receipt`` and ``receipt_payload_problem``: the production rules,
    not a copy) all come from those same bytes. A receipt that was refused, missing, oversized or malformed is judged as no
    receipt at all."""
    from shared import engine_env
    from tts import model_assets, qwen3_runtime

    def recorded(path: Path, *, keep: bool = False) -> tuple[dict, bytes | None]:
        shown = _shown(path, root)
        why = path_problem(root, path)
        if why == "missing":
            return {"path": shown, "present": False}, None
        reading = {"problem": why} if why else _read_held(root, path, keep=_RECORD_LIMIT)
        if "problem" in reading:
            return {"path": shown, "problem": reading["problem"]}, None
        return {"path": shown, "sha256": reading["sha256"]}, reading.get("bytes") if keep else None

    record = {}
    for engine, entry in environments.items():
        receipt, data = recorded(engine_env.receipt_path(root, engine), keep=True)
        payload = engine_env.parse_receipt(data, engine)
        record[f"{engine}-engine"] = {"environment": _shown(entry["environment"], root), "interpreter": _shown(entry["python"], root),
                                      "receipt_problem": engine_env.receipt_payload_problem(root, engine, payload),
                                      "receipt": receipt, "lock": payload.get("lock") if payload is not None else None,
                                      "current_lock": engine_env.lock_identity(root, engine)}
    record["kokoro-models"] = recorded(model_assets.record_path(model_assets.kokoro_set()))[0]
    record["chatterbox-models"] = recorded(model_assets.record_path(model_assets.chatterbox_set()))[0]
    for key in sorted({qwen3_runtime.get_voice(identity["voice_id"]).model_key for label, identity in voice_identities().items()
                       if identity["engine"] == "qwen3" and identity["voice_id"]}):
        record[f"qwen3-{key}"] = recorded(qwen3_runtime.marker_path(key))[0]
    return record


def prerequisites(root: Path) -> tuple[dict[str, dict], list[str]]:
    """``(selected environments, [why the scenario cannot run])``, cheaply, before anything is read in full or started: each
    engine the application would run (:func:`engine_environments`), its model folders, the exact files each voice loads
    (present, regular, never through a link, of the pinned size), and the panel's own readiness answer for each voice."""
    environments, problems = engine_environments(root)
    problems += [f"{engine}: {_shown(path, root)} is missing" for engine, needed in model_needs(root).items()
                 for path in needed if not path.exists()]
    files, listing = protected_files(root)
    problems += listing
    for path, want in files.items():
        target, shown = Path(path), _shown(Path(path), root)
        why = path_problem(root, target)
        if why == "missing":
            problems.append(f"{shown} is missing ({want['engine']} {want['role']} for {want['voices']})")
        elif why:
            problems.append(f"{shown} is {why}" if why.startswith(("outside", "reached", "not a")) else f"{shown}: {why}")
        elif want["size"] is not None and target.stat().st_size != want["size"]:
            problems.append(f"{shown} has {target.stat().st_size} bytes, not the pinned {want['size']}")
    _answers, unready = voice_readiness_problems(root)
    return environments, problems + unready


def content_identity(paths, *, root, hash_file=None) -> dict[str, dict]:
    """``{path: {"size", "sha256"}}`` of each file read in full, or ``{path: {"problem"}}``: outside the application folder at
    *root*, reached through a link, junction or unreadable component, missing, not a regular file, or unreadable
    (:func:`path_problem`, v0.8.2 Phase 9B-1S). The bytes hashed are those of the very file that was looked at: it is opened
    once and its identity through that handle must be the one the walk saw. A failed reading is named, never taken for an
    unchanged file. *hash_file* (a test's stand-in) hashes by path instead. v0.8.2 Phase 9B-1T: :func:`path_problem` is only
    the cheap first look; the reading itself holds every folder down to the file and judges each again
    (:func:`_read_held`), so a folder replaced after the look is refused, never read through."""
    reading = {}
    for path in paths:
        target = Path(path)
        try:
            why = path_problem(root, target)
            if why:
                reading[path] = {"problem": why}
                continue
            reading[path] = ({"size": target.stat().st_size, "sha256": hash_file(target)} if hash_file is not None
                             else _read_held(root, target))
        except OSError as exc:
            reading[path] = {"problem": f"unreadable ({type(exc).__name__}: {exc.strerror or exc})"}
    return reading


def _read_held(root, target, *, keep: int = 0) -> dict:
    """The size and SHA-256 of *target*'s bytes, read under held access (v0.8.2 Phase 9B-1T, Codex's 9B-1S C1): every folder
    from the volume's root down is held (:func:`_held_chain`; the application folder at *root* is one of them), the file is
    looked at in its held folder, opened there without following it (shared for reading only on Windows, so no writer or
    deletion while it is read), must be that same file and a regular one, and is read and hashed through that one descriptor.
    It judges every component itself: nothing here relies on a look made before it. A link, junction or unreadable component,
    a missing or irregular file, a file replaced between the look and the open, or an error while reading is a named
    problem, never a digest; every handle is released on every path. With *keep*, a file of at most *keep* bytes is also
    returned (``"bytes"``) -- the exact bytes hashed. An oversized file is refused before reading, with a bounded check for growth.

    What this proves is what one reading read: the file's content at that moment, inside the application. Two readings that
    agree show the same content at those two moments; they do not show it never changed in between (during inference)."""
    kept: list = []
    try:
        with _held_chain(target) as (parent, name):
            seen = _lstat_leaf(parent, name)
            if stat.S_ISLNK(seen.st_mode) or getattr(seen, "st_file_attributes", 0) & _ATTRIBUTE_REPARSE_POINT:
                return {"problem": "reached through a link"}
            fd = _open_leaf(parent, name)
            try:
                held = os.fstat(fd)
                if (held.st_dev, held.st_ino) != (seen.st_dev, seen.st_ino):
                    return {"problem": "replaced between the walk and the reading"}
                if not stat.S_ISREG(held.st_mode):
                    return {"problem": "not a regular file"}
                if keep and held.st_size > keep:
                    return {"problem": f"{held.st_size} bytes, more than a record may hold ({keep})"}
                digest, size = hashlib.sha256(), 0
                while True:
                    block = os.read(fd, min(1 << 20, keep + 1 - size) if keep else 1 << 20)
                    if not block:
                        break
                    size += len(block)
                    if keep and size > keep:
                        return {"problem": f"more than a record may hold ({keep} bytes)"}
                    digest.update(block)
                    if keep:
                        kept.append(block)
            finally:
                _close_held(fd)
    except _Unsafe as exc:
        return {"problem": _component_problem(exc, target, root)}
    except FileNotFoundError:
        return {"problem": "missing"}
    except OSError as exc:
        return {"problem": f"unreadable ({type(exc).__name__}: {exc.strerror or exc})"}
    if size != held.st_size:
        return {"problem": f"read {size} bytes of {held.st_size}"}
    reading = {"size": size, "sha256": digest.hexdigest()}
    if keep and size <= keep:
        reading["bytes"] = b"".join(kept)
    return reading


def protected_record(files: dict[str, dict], before: dict[str, dict], root: Path, inventory: dict) -> dict:
    """``identity.json``'s ``protected`` section before the run (v0.8.2 Phase 9B-1S): each pinned file under its path relative
    to the application folder, with its engine, role, the voices that load it, its pinned size and SHA-256 and its full
    reading before the run; and Chatterbox's conditionals cache -- its folder, its inventory and each file's reading -- kept
    apart. :func:`finish_protected` adds the readings after the run."""
    pinned, cache = {}, {"folder": inventory.get("folder"), "inventory": dict(inventory), "before": {}}
    for path, want in files.items():
        shown = _shown(Path(path), root)
        reading = before.get(path) or {"problem": "not read"}
        if want["role"] == "cache":
            cache["before"][shown] = reading
        else:
            pinned[shown] = {"engine": want["engine"], "role": want["role"], "voices": sorted(want["voices"]),
                             "pinned": {"size": want["size"], "sha256": want["sha256"]}, "before": reading}
    return {"pinned": pinned, "cache": cache}


def finish_protected(record: dict, files: dict[str, dict], root: Path) -> dict:
    """The ``protected`` section with the second complete reading: every pinned file read in full again, and the conditionals
    cache inventoried again and every file read -- the files it held before and any it holds now."""
    inventory, cached = conditionals_inventory(root)
    after_files = {path: want for path, want in files.items() if want["role"] != "cache"}
    cache_paths = {path for path, want in files.items() if want["role"] == "cache"} | {str(path) for path in cached}
    after_files.update({path: cache_entry() for path in cache_paths})
    reading = content_identity(after_files, root=root)
    record = json.loads(json.dumps(record))
    for path, want in after_files.items():
        shown = _shown(Path(path), root)
        if want["role"] == "cache":
            if path in {str(item) for item in cached}:
                record["cache"].setdefault("after", {})[shown] = reading[path]
        else:
            record["pinned"].setdefault(shown, {})["after"] = reading[path]
    record["cache"].setdefault("after", {})
    record["cache"]["inventory_after"] = inventory
    return record


def content_problems(files: dict[str, dict], reading: dict[str, dict], root: Path) -> list[str]:
    """Why a full reading does not show each protected file as the production contract pins it."""
    problems = []
    for path, want in files.items():
        got = reading.get(path) or {"problem": "not read"}
        shown = _shown(Path(path), root)
        if "problem" in got:
            problems.append(f"{shown}: {got['problem']}")
        elif want["size"] is not None and got["size"] != want["size"]:
            problems.append(f"{shown}: {got['size']} bytes, not the pinned {want['size']}")
        elif want["sha256"] is not None and got["sha256"] != want["sha256"]:
            problems.append(f"{shown}: its SHA-256 is not the pinned one (another file, or changed content)")
    return problems


def protected_content_verdicts(files: dict[str, dict], before: dict[str, dict], after: dict[str, dict],
                               root: Path) -> dict[str, tuple[bool, object]]:
    """``{engine: (ok, detail)}``: each engine's protected files, read in full after the run, are their readings before it
    and still as their contract pins them. An engine with no protected file listed is never a pass."""
    verdicts = {}
    for engine in VOICES:
        mine = {path: reading for path, reading in before.items() if files[path]["engine"] == engine}
        changed = content_changes(mine, after, root) + content_problems({path: files[path] for path in mine}, after, root)
        verdicts[engine] = (bool(mine) and not changed,
                            changed[:5] or f"{len(mine)} files, {sum(item.get('size') or 0 for item in mine.values())} bytes")
    return verdicts


def protected_verdicts(record: dict, voices: dict) -> dict[str, tuple[bool, object]]:
    """``{engine: (ok, detail)}`` of the finished ``protected`` record, by the semantic contract's own predicate
    (``scenario_semantics.protected_problems``) -- the one the gate and the reader of sealed evidence apply to it again. A
    problem of the record as a whole (the count of pinned files, a file a voice loads with no reading) fails every engine."""
    judged = scenario_semantics.protected_problems(record, voices)
    whole = judged.pop("record")
    out = {}
    for engine, problems in judged.items():
        mine = [entry for entry in record.get("pinned", {}).values() if entry.get("engine") == engine]
        problems = whole + problems
        out[engine] = (bool(mine) and not problems, problems[:5] or f"{len(mine)} pinned files, both readings the pinned content")
    return out


def content_changes(before: dict[str, dict], after: dict[str, dict], root: Path) -> list[str]:
    """Each protected file whose full reading after the run is not its reading before it (changed, gone or unreadable)."""
    return [f"{_shown(Path(path), root)}: {before[path]} -> {after.get(path)}" for path in before if after.get(path) != before[path]
            or "problem" in (after.get(path) or {"problem": "not read"})]


def gpu() -> dict:
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,driver_version,memory.total,memory.used", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=20, creationflags=0x08000000)
        return {"present": out.returncode == 0 and bool(out.stdout.strip()), "line": out.stdout.strip()}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"present": False, "line": f"{type(exc).__name__}: {exc}"}


def judge(run: common.Scenario, engine: str, voice: str, record: dict) -> None:
    result = record.get("result")
    name = f"{engine} / {voice}"
    code = record.get("exit")
    exited_cleanly = record.get("ended") == "exited" and type(code) is int and code == 0
    if not run.check(f"{name}: the run produced a record", isinstance(result, dict) and exited_cleanly,
                     record.get("no_result") or f"{record.get('ended')}, exit {code} after {record.get('seconds')} s"):
        return
    run.check(f"{name}: narrated to the end", result["finished"] and result["state"] == "SUCCEEDED" and result["succeeded"] == 1
              and not result["failed"], {key: result[key] for key in ("state", "succeeded", "failed", "cancelled")})
    outputs = result["outputs"]
    if not run.check(f"{name}: exactly one MP3 was published", len(outputs) == 1, [item["name"] for item in outputs]):
        return
    audio = outputs[0]
    stream = (audio["probe"].get("streams") or [{}])[0]
    run.check(f"{name}: it is a real MP3 that decodes without error", stream.get("codec_name") == "mp3" and audio["decode_exit"] == 0
              and not audio["decode_errors"], {"codec": stream.get("codec_name"), "errors": audio["decode_errors"]})
    characters = len(TEXTS[engine])
    seconds = audio["decoded_seconds"]
    # v0.8.2 Phase 9B-1S: the semantic contract's own predicates (scenario_semantics), applied again by the gate.
    length = scenario_semantics.length_problem(characters, seconds)
    run.check(f"{name}: its length is what its text takes to read", not length,
              f"{seconds} s for {characters} characters", seconds=seconds, sha256=audio["sha256"], bytes=audio["bytes"])
    speech = scenario_semantics.speech_problem(audio)
    run.check(f"{name}: there is speech throughout, with no hole where a chunk went missing", not speech,
              speech or {key: audio.get(key) for key in ("voiced_fraction", "rms_dbfs", "peak_dbfs", "longest_inner_silence_s")})
    ending = scenario_semantics.ending_problem(audio)
    run.check(f"{name}: it starts promptly and ends as a narration ends (quiet, not cut off, no long tail)", not ending,
              ending or {key: audio.get(key) for key in ("leading_silence_s", "trailing_silence_s", "last_frame_dbfs")})
    pieces = scenario_semantics.pieces(result["chunk_lines"])
    run.check(f"{name}: the text was narrated in more than one piece", pieces >= 2,
              f"largest count the log names: {pieces}; {result['chunk_lines'][:2]}")
    run.check(f"{name}: eight workers were asked for and one was used",
              scenario_semantics.one_worker(result["worker_lines"]) and result["requested_workers"] == 8, result["worker_lines"][:4])
    downloaded = scenario_semantics.downloaded_problem(result)
    run.check(f"{name}: nothing was downloaded, asked for or installed", not downloaded,
              downloaded or {"network": result["network_attempts"][:3], "messages": result["messages"][:3]})
    run.check(f"{name}: the source text is untouched and nothing but the MP3 was left in the output folder",
              result["sources_unchanged"] and not result["leftovers_in_output"], result["leftovers_in_output"][:5])
    sample = run.root.joinpath(*scenario_semantics.sample_name(engine, voice).split("/"))
    sample.parent.mkdir(exist_ok=True)
    shutil.copyfile(Path(result["containment"]["output_base"]) / result["published_at_end"][0], sample)
    record["sample"] = str(sample.relative_to(run.root))
    record["measured"] = {"engine": engine, "voice": voice, "seconds": seconds, "sha256": audio["sha256"], **result["sampler"],
                          "run_seconds": result["run_seconds"], "identity": result["identity"]}


def body(run: common.Scenario) -> None:
    if not (common.SCRIPTS / "tts" / "epub2tts_gui.py").is_file():
        raise common.Blocked("the application's TTS code is not here")
    root = common.REPO_ROOT
    environments, problems = prerequisites(root)
    if problems:
        raise common.Blocked(f"not installed or not ready on this computer, and this scenario never downloads or repairs: "
                             f"{problems}")
    # v0.8.2 Phase 9B-1F: the samples are offline runs of engines the panel's audit hook cannot bind; without a proved per-run
    # boundary nothing is read in full and nothing starts.
    boundary, why = common.offline_boundary()
    if boundary is None:
        raise common.Blocked(f"the six samples are offline runs and cannot run: {why}; nothing was read in full or started")
    proof = boundary.prove(run.root / "boundary")
    unproved = common.boundary_proof_problems(proof)
    if unproved:
        raise common.Blocked(f"the per-run offline boundary {getattr(boundary, 'name', '?')!r} was not proved: {unproved}")
    files, _listing = protected_files(root)
    run.log(f"reading {len(files)} protected files in full ({sum(Path(p).stat().st_size for p in files) / 2**30:.1f} GiB)")
    protected = content_identity(files, root=root)
    damaged = content_problems(files, protected, root)
    if damaged:
        raise common.Blocked(f"a file a voice loads is not the one its contract pins (missing, unreadable or damaged); this "
                             f"scenario never repairs it: {damaged}")
    inventory, _cached = conditionals_inventory(root)
    card = gpu()
    watched = watched_folders(root, environments)
    before = {name: fingerprint(path) for name, path in watched.items()}
    readiness, unready = voice_readiness_problems(root)
    if unready:
        raise common.Blocked(f"voice readiness changed before the samples could start: {unready}")
    voices = {label: {**voice, "readiness": readiness[label],
                      "files": sorted(_shown(Path(p), root) for p, f in files.items() if label in f["voices"] and f["role"] != "cache")}
              for label, voice in voice_identities().items()}
    facts = {"gpu": card, "installed": before, "offline_boundary": proof,
             "engines": {engine: {name: _shown(path, root) for name, path in entry.items()} for engine, entry in environments.items()},
             "prerequisites": {"voices": voices, "receipts": receipts(root, environments)},
             "protected": protected_record(files, protected, root, inventory)}
    identity = run.identity(**facts)
    run.log(f"identity: HEAD {identity['head']}, code {identity['code_digest'][:12]}, GPU {card['line']}")
    measured = []
    for engine, voices in VOICES.items():
        source = run.root / "source" / engine / "The Keeper.txt"
        source.parent.mkdir(parents=True)
        source.write_text(TEXTS[engine], encoding="utf-8")
        for voice in voices[:1] if run.args.smoke else voices:
            label = f"{engine}-{re.sub(r'[^A-Za-z0-9]+', '-', voice).strip('-').lower()}"
            case = run.root / "cases" / f"{label}.json"
            case.parent.mkdir(exist_ok=True)
            case.write_text(json.dumps({"label": label, "voice": voice, "workers": 8, "direct": [str(source)], "gpu": True,
                                        "timeout": 2400}), encoding="utf-8")
            record = run.child(label, HERE / "panel_run.py", ["--case", str(case)], timeout=2700,
                               env={"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_HUB_DISABLE_TELEMETRY": "1"},
                               wrap=boundary.wrap)
            judge(run, engine, voice, record)
            if record.get("measured"):
                measured.append(record["measured"])
    (run.root / "measured.json").write_text(json.dumps(measured, indent=1), encoding="utf-8")
    after = {name: fingerprint(path) for name, path in watched.items()}
    for name in watched:
        run.check(f"installed {name}: inventoried file names and sizes unchanged", before[name] == after[name]
                  and "unreadable" not in before[name] and "unreadable" not in after[name], f"{before[name]} -> {after[name]}")
    # Content, not structure (v0.8.2 Phase 9B-1F/1S): every exact protected file read in full again, through the same walk, and
    # the conditionals cache inventoried and read again; both complete readings are kept in identity.json beside the receipts
    # read again, and judged by the semantic contract's own predicate.
    facts["protected"] = finish_protected(facts["protected"], files, root)
    facts["prerequisites"]["receipts_after"] = receipts(root, environments)
    run.identity(**facts, installed_after=after)
    for engine, (ok, detail) in protected_verdicts(facts["protected"], voices).items():
        run.check(f"protected {engine} files: full SHA-256 content unchanged and still as pinned", ok, detail)
    if not run.args.smoke:
        kinds = {item["engine"] for item in measured}
        run.check("every engine produced a measured sample", kinds == set(VOICES), sorted(kinds))
        qwen = [item for item in measured if item["engine"] == "qwen3"]
        run.check("Qwen3 ran in its own engine process", all(any("python" in image for image in item["child_images_seen"]) for item in qwen)
                  and bool(qwen), [item["child_images_seen"] for item in qwen])
        # Recorded, not required: which device each engine ran on is a fact of this installation (its own Python packages decide),
        # and the report names it. What is required is that the measurement exists for every sample.
        run.check("memory was measured for every sample", all(item.get("peak_private_mb") for item in measured),
                  [(item["engine"], item.get("peak_private_mb"), item.get("gpu_used_mb_min"), item.get("gpu_used_mb_max"),
                    item.get("gpu_mb_attributed_to_this_tree")) for item in measured])


def derive_expectation() -> dict:
    """``{"assets": ...}`` or ``{"unavailable": why}``: :func:`expected_assets` of this file's own candidate (v0.8.2 Phase
    9B-1U). The gate calls it through ``helpers/derive_expectation.py`` in an isolated interpreter, from the candidate's
    committed source extracted into its own scratch (``helpers.candidate_source``), never from the working tree; starts
    nothing, reads no model and writes nothing."""
    if str(common.SCRIPTS) not in sys.path:
        sys.path.insert(0, str(common.SCRIPTS))
    try:
        return {"assets": expected_assets(common.REPO_ROOT)}
    except Exception as exc:  # noqa: BLE001 - an expectation that cannot be made is reported, and nothing qualifies
        return {"unavailable": f"{type(exc).__name__}: {exc}"[:2000]}


def print_expected_assets() -> int:
    """``optional_engines.py --expected-assets``: :func:`derive_expectation` of this checkout, as one JSON line (a reading
    for people; since v0.8.2 Phase 9B-1U the gate derives its expectation in isolation from the committed candidate instead)."""
    print(json.dumps(derive_expectation(), sort_keys=True), flush=True)
    return 0


def main(argv=None) -> int:
    if list(sys.argv[1:] if argv is None else argv) == ["--expected-assets"]:
        if str(common.SCRIPTS) not in sys.path:
            sys.path.insert(0, str(common.SCRIPTS))
        return print_expected_assets()
    run = common.start("optional-engines", argv)
    return run if isinstance(run, int) else run.finish(body)


if __name__ == "__main__":
    raise SystemExit(main())
