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

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import common  # noqa: E402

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
            ready, reason = qwen3_runtime.environment_status()
        else:
            module = kokoro_env if key == "kokoro" else chatterbox_env
            folder, python = module.env_dir(root), module.python(root)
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
    cache = chatterbox_synth.conditionals_dir()
    if cache.is_dir():
        users = list(VOICES["chatterbox"])
        for path in sorted(item for item in cache.rglob("*") if item.is_file() or item.is_symlink()):
            files[str(path)] = {"engine": "chatterbox", "role": "cache", "size": None, "sha256": None, "voices": users}
    for path in files:
        if not Path(path).resolve().is_relative_to(Path(root).resolve()):
            problems.append(f"{path} is outside this application's folder")
    return files, problems


def voice_readiness_problems() -> tuple[dict[str, str], list[str]]:
    """``({label: the panel's answer}, [problems])``: each voice asked of the panel's own readiness question with the panel's
    own seams (``epub2tts_gui.voice_readiness``: the engine, the model the voice loads, a clone's reference and transcript).
    Cheap: no model is loaded and nothing is hashed in full that the production check would not hash itself."""
    from tts import epub2tts_gui, qwen3_runtime, voice_registry

    answers, problems = {}, []
    for engine, labels in VOICES.items():
        for label in labels:
            entry = voice_registry.get_voice(label)
            ok, reason = epub2tts_gui.voice_readiness(
                entry, qwen3=qwen3_runtime.voice_availability,
                omnivoice=lambda voice_id: (False, "OmniVoice is not part of this scenario"),
                chatterbox=epub2tts_gui.chatterbox_status, local_assets=epub2tts_gui._default_local_assets)
            answers[label] = "ready" if ok else str(reason)
            if not ok:
                problems.append(f"{engine} / {label}: the application would not run this voice: {reason}")
    return answers, problems


def receipts(root: Path, environments: dict[str, dict]) -> dict[str, dict]:
    """What vouches for each engine and model now, for the record: the engine environment's receipt (its own check's answer
    and the receipt's SHA-256), and each model's verification record (present, and its SHA-256)."""
    from shared import engine_env
    from tts import model_assets, qwen3_runtime

    def recorded(path: Path) -> dict:
        try:
            return {"path": _shown(path, root), "sha256": common.sha256(path)} if path.is_file() else {"path": _shown(path, root), "present": False}
        except OSError as exc:
            return {"path": _shown(path, root), "unreadable": type(exc).__name__}

    record = {}
    for engine, entry in environments.items():
        record[f"{engine}-engine"] = {"environment": _shown(entry["environment"], root), "interpreter": _shown(entry["python"], root),
                                      "receipt_problem": engine_env.receipt_problem(root, engine)}
    record["kokoro-models"] = recorded(model_assets.record_path(model_assets.kokoro_set()))
    record["chatterbox-models"] = recorded(model_assets.record_path(model_assets.chatterbox_set()))
    for key in sorted({qwen3_runtime.get_voice(identity["voice_id"]).model_key for label, identity in voice_identities().items()
                       if identity["engine"] == "qwen3" and identity["voice_id"]}):
        record[f"qwen3-{key}"] = recorded(qwen3_runtime.marker_path(key))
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
        if os.path.islink(target) or getattr(target, "is_junction", lambda: False)():
            problems.append(f"{shown} is reached through a link")
        elif not target.exists():
            problems.append(f"{shown} is missing ({want['engine']} {want['role']} for {want['voices']})")
        elif not target.is_file():
            problems.append(f"{shown} is not a regular file")
        elif want["size"] is not None and target.stat().st_size != want["size"]:
            problems.append(f"{shown} has {target.stat().st_size} bytes, not the pinned {want['size']}")
    _answers, unready = voice_readiness_problems()
    return environments, problems + unready


def content_identity(paths, *, hash_file=None) -> dict[str, dict]:
    """``{path: {"size", "sha256"}}`` of each file read in full, or ``{path: {"problem"}}``: missing, not a regular file,
    reached through a link, or unreadable. A failed reading is named, never taken for an unchanged file."""
    hash_file = hash_file or common.sha256
    reading = {}
    for path in paths:
        target = Path(path)
        try:
            if os.path.islink(target) or getattr(target, "is_junction", lambda: False)():
                reading[path] = {"problem": "reached through a link"}
                continue
            if not target.exists():
                reading[path] = {"problem": "missing"}
                continue
            if not target.is_file():
                reading[path] = {"problem": "not a regular file"}
                continue
            reading[path] = {"size": target.stat().st_size, "sha256": hash_file(target)}
        except OSError as exc:
            reading[path] = {"problem": f"unreadable ({type(exc).__name__}: {exc.strerror or exc})"}
    return reading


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
    # The name is fixed (v0.8.2 Phase 9B-1F: the policy names every check exactly); the text's length is in the detail.
    run.check(f"{name}: its length is what its text takes to read", characters / 30 <= seconds <= characters / 5,
              f"{seconds} s for {characters} characters", seconds=seconds, sha256=audio["sha256"], bytes=audio["bytes"])
    run.check(f"{name}: there is speech throughout, with no hole where a chunk went missing",
              audio.get("voiced_fraction", 0) >= 0.4 and audio.get("rms_dbfs", -99) > -45 and audio.get("longest_inner_silence_s", 99) <= 3.5,
              {key: audio.get(key) for key in ("voiced_fraction", "rms_dbfs", "peak_dbfs", "longest_inner_silence_s")})
    run.check(f"{name}: it starts promptly and ends as a narration ends (quiet, not cut off, no long tail)",
              (audio.get("leading_silence_s") or 0) <= 2.0 and (audio.get("trailing_silence_s") or 0) <= 2.5
              and audio.get("last_frame_dbfs", 0) <= -30,
              {key: audio.get(key) for key in ("leading_silence_s", "trailing_silence_s", "last_frame_dbfs")})
    pieces = [int(number) for line in result["chunk_lines"] for found in re.findall(r"\d+\s*/\s*(\d+)|(\d+) (?:chunk|segment)", line)
              for number in found if number]
    run.check(f"{name}: the text was narrated in more than one piece", max(pieces, default=0) >= 2,
              f"largest count the log names: {max(pieces, default=0)}; {result['chunk_lines'][:2]}")
    one_worker = [line for line in result["worker_lines"] if re.search(r"\b1\b", line)]
    run.check(f"{name}: eight workers were asked for and one was used", bool(one_worker) and result["requested_workers"] == 8,
              result["worker_lines"][:4])
    run.check(f"{name}: nothing was downloaded, asked for or installed", not result["network_attempts"]
              and not [m for m in result["messages"] if m[0] in ("install-dialog", "showerror", "askyesno")],
              {"network": result["network_attempts"][:3], "messages": result["messages"][:3]})
    run.check(f"{name}: the source text is untouched and nothing but the MP3 was left in the output folder",
              result["sources_unchanged"] and not result["leftovers_in_output"], result["leftovers_in_output"][:5])
    sample = run.root / "samples" / f"{engine}--{re.sub(r'[^A-Za-z0-9]+', '-', voice).strip('-')}.mp3"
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
    protected = content_identity(files)
    damaged = content_problems(files, protected, root)
    if damaged:
        raise common.Blocked(f"a file a voice loads is not the one its contract pins (missing, unreadable or damaged); this "
                             f"scenario never repairs it: {damaged}")
    card = gpu()
    watched = watched_folders(root, environments)
    before = {name: fingerprint(path) for name, path in watched.items()}
    readiness, _unready = voice_readiness_problems()
    identity = run.identity(gpu=card, installed=before, offline_boundary=proof,
                            engines={engine: {name: _shown(path, root) for name, path in entry.items()}
                                     for engine, entry in environments.items()},
                            prerequisites={"voices": {label: {**voice, "readiness": readiness[label],
                                                              "files": sorted(_shown(Path(p), root) for p, f in files.items()
                                                                              if label in f["voices"])}
                                                      for label, voice in voice_identities().items()},
                                           "receipts": receipts(root, environments)},
                            protected={_shown(Path(path), root): {**reading, "role": files[path]["role"]}
                                       for path, reading in protected.items()})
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
        run.check(f"installed {name}: inventoried file names and sizes unchanged", before[name] == after[name], f"{before[name]} -> {after[name]}")
    # Content, not structure (v0.8.2 Phase 9B-1F): every exact protected file read in full again, held to its reading before.
    for engine, (ok, detail) in protected_content_verdicts(files, protected, content_identity(files), root).items():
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


def main(argv=None) -> int:
    run = common.start("optional-engines", argv)
    return run if isinstance(run, int) else run.finish(body)


if __name__ == "__main__":
    raise SystemExit(main())
