"""Complete, internally consistent inert evidence of the two exact qualification scenarios (v0.8.2 Phase 9B-1S).

The independent Phase 9B-1F re-verification found that the earlier positive fixtures accepted placeholder identity sections
(``{"recorded": "an inert stand-in"}``) and child results holding only the contract's few listed fields. These builders write
what the scenario runners write -- every child's record in ``fresh_copy`` / ``panel_run``'s schema, the runner's own observations
as check facts, the archive, the samples and the source texts -- so a test can change ONE fact and ask the gate's own validators
what they make of it. Nothing here judges anything: the validators are the gate's (``runstore``, ``scenario_semantics``).

The stopped base sync's and the cache miss's records are written here in the shape the real seams emit;
``test_windows_qualification_adapters.py`` produces both through the real ``RunnerSeam`` / ``ConsentSeam`` and holds the shapes
equal. Inert: no process, download, archive build of the application or model read.

v0.8.2 Phase 9B-1T (Codex's 9B-1S A1/C1): the optional-engines evidence carries the candidate's own production identities --
the six voices' registry ids, the 38 pinned files with their production pins, the engine environments, receipt and record
paths and lock identities -- from ``optional_engines.expected_assets`` (lightweight contracts only; nothing is read from a
model, a recording or an installed environment), and the expectation the gate binds to the run (``expectation``). The readings
are the pins themselves: nothing is hashed.
"""

from __future__ import annotations

import functools
import hashlib
import importlib.util
import io
import json
import ntpath
import shutil
import zipfile
from pathlib import Path

from gate_locator import GATE_DIR, REPO_ROOT

HEAD, TREE, POLICY_SHA = "a" * 40, "b" * 40, "c" * 64
SCRATCH = r"C:\act-gate\fw"
VERSION = "9.9.9"
PROXY = "http://act-offline-arm.invalid:9"
BUILD = "cpython-3.12.15-windows-x86_64-none"
STOP_EXIT_CODE = 0x41435453
BAT = "Setup_and_Run-audiobook-creation-tool.bat"
ROOT_FILES = ("README.md", "config.toml", "LICENSE", "pyproject.toml", "uv.lock")
ENGINES = ("kokoro", "chatterbox", "qwen3", "omnivoice")


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def put(record: dict, dotted: str, value) -> None:
    keys = dotted.split(".")
    for key in keys[:-1]:
        record = record.setdefault(key, {})
    record[keys[-1]] = value


def contract_names(exact: dict) -> list[str]:
    names = list(exact.get("checks", []))
    for matrix in exact.get("check_matrix", []):
        names += [f"{prefix}{suffix}" for prefix in matrix["prefixes"] for suffix in matrix["suffixes"]]
    return names


class _Evidence:
    """Shared writing: identity.json, runs.json, each child's runs/<label>/result.json, any extra file, and the verdict."""

    def __init__(self, root: Path, name: str, requires: dict) -> None:
        self.name, self.requires = name, requires
        self.exact = requires["exact"]
        self.folder = Path(root) / "run" / "qualification"
        self.folder.mkdir(parents=True)
        self.context = {"head": HEAD, "tree": TREE, "policy_sha256": POLICY_SHA, "platform": self.exact["platform"]}
        self.identity: dict = {"scenario": name, "platform": self.exact["platform"], "head": HEAD, "tree": TREE,
                               "policy_sha256": POLICY_SHA, "branch": "0.8.2", "dirty": "", "code_digest": "d" * 64,
                               "python": "3.12.15", "windows": "Microsoft Windows [Version 10.0.26300]", "network": ""}
        if "offline_boundary" in self.exact.get("identity", []):
            self.identity["offline_boundary"] = {"name": "inert", "proved": True,
                                                 "controls": {c: "denied" for c in self.exact["offline_boundary_controls"]}}
        self.runs: list[dict] = []
        self.results: dict[str, dict] = {}
        self.checks: list[dict] = []
        self.files: dict[str, bytes] = {}
        self.raw: dict[str, bytes | None] = {}
        #: v0.8.2 Phase 9B-1T: the independent expectation the gate binds to the run (``None``: the contract names none).
        self.expectation: dict | None = None

    def check(self, name: str, **facts) -> None:
        self.checks.append({"name": name, "status": "PASS", "detail": "", **facts})

    def facts(self, name: str) -> dict:
        return next(item for item in self.checks if item["name"] == name)

    def child(self, label: str, result: dict) -> None:
        self.runs.append({"label": label, "exit": 0, "ended": "exited", "seconds": 1.0, "folder": label,
                          "tree": {"active_at_exit": 0, "left_running": 0, "ever": 3, "settled_s": 0.02, "confirmed": True}})
        self.results[label] = result

    def drop_run(self, label: str) -> None:
        self.runs = [run for run in self.runs if run["label"] != label]
        self.results.pop(label, None)

    def drop_check(self, name: str) -> None:
        self.checks = [check for check in self.checks if check["name"] != name]

    def containment(self) -> None:
        self.check("containment: the owner's default output tree is unchanged", before="e" * 64, after="e" * 64)
        self.check("containment: this checkout's settings and logs are unchanged", before="f" * 64, after="f" * 64)
        self.check("containment: no file-manager window was opened", before=0, after=0)

    def write(self) -> dict:
        shutil.rmtree(self.folder / "runs", ignore_errors=True)
        (self.folder / "identity.json").write_text(json.dumps(self.identity), encoding="utf-8")
        (self.folder / "runs.json").write_text(json.dumps(self.runs), encoding="utf-8")
        for relative, data in self.files.items():
            target = self.folder.joinpath(*relative.split("/"))
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        for label, result in self.results.items():
            (self.folder / "runs" / label).mkdir(parents=True)
            target = self.folder / "runs" / label / "result.json"
            if label in self.raw:
                if self.raw[label] is not None:
                    target.write_bytes(self.raw[label])
            else:
                target.write_text(json.dumps(result), encoding="utf-8")
        return {"scenario": self.name, "status": "PASS", "reason": "every case passed", "runs": len(self.runs),
                "checks": self.checks}


# =========================================================================== fresh-windows
def copy_of(letter: str) -> str:
    return ntpath.join(SCRATCH, letter, "Audiobook Creation Tool")


def managed(letter: str) -> str:
    return ntpath.join(copy_of(letter), "files", "runtime-data", "uv", "python", BUILD, "python.exe")


def venv(letter: str) -> str:
    return ntpath.join(copy_of(letter), ".venv", "Scripts", "python.exe")


def uv_exe(letter: str) -> str:
    return ntpath.join(copy_of(letter), "files", "runtime-data", "uv", "uv.exe")


def readiness(letter: str, ready: bool) -> dict:
    if not ready:
        return {"receipt": False, "current": False, "import_proof": False, "receipt_profile": None, "receipt_home": None}
    return {"receipt": True, "current": True, "import_proof": True, "receipt_profile": "user",
            "receipt_home": ntpath.dirname(managed(letter))}


def environment(letter: str, state: str) -> dict:
    """``fresh_copy.environment_facts`` for a state: its facts, then the state and route derived from them."""
    facts = {"absent": dict(venv=False, python=False, runs=False, modules_present=False),
             "nonrunnable": dict(venv=True, python=True, runs=False, modules_present=False),
             "missing-packages": dict(venv=True, python=True, runs=True, modules_present=False),
             "unproved-files": dict(venv=True, python=True, runs=True, modules_present=True),
             "ready": dict(venv=True, python=True, runs=True, modules_present=True)}[state]
    check = None if not facts["python"] else (0 if state in ("missing-packages", "unproved-files", "ready") else 3)
    route = "first-run" if not facts["python"] else ("launch-only" if check == 0 else "repair")
    return {**facts, "health": ["healthy", "ok"] if facts["python"] else None, "venv_check": check, "modules_detail": "",
            "readiness": readiness(letter, state == "ready"), "state": state, "route": route}


def _command(letter: str, *, base: bool, answer: int, offline: bool = True, **more) -> dict:
    copy = copy_of(letter)
    entry = {"program": "uv.exe", "program_path": uv_exe(letter), "subcommand": "sync", "project": copy,
             "environment": ntpath.join(copy, ".venv"), "offline": offline, "base_sync": base, "answer": answer}
    entry.update(more)
    return entry


def _step(label: str, letter: str, mode: str, python: str, *, offline: bool, events=(), consent=None, **more) -> dict:
    events = [dict(event, seq=index) for index, event in enumerate(events)]
    commands = [event["uv"] for event in events if "uv" in event]
    record = {"mode": mode, "python": python, "version": "3.12.15", "copy": copy_of(letter), "offline": offline,
              "app_root": copy_of(letter), "uv_commands": commands, "uv_refused": [],
              "consent_asked": consent if consent is not None else ([] if offline else None),
              "standing_consent_refused": [True] if offline else None,
              "acquisitions_refused": [] if offline else None, "events": events, "finished": True,
              "network_attempts": [], "total_seconds": 2.0}
    if offline:
        record["authority"] = {"HTTP_PROXY": PROXY, "HTTPS_PROXY": PROXY, "ALL_PROXY": PROXY, "NO_PROXY": "",
                               "http_proxy": None, "https_proxy": None}
    record.update(more)
    return record


def _status(letter: str, **more) -> dict:
    copy = copy_of(letter)
    voices = {"edge:en-US-AriaNeural": {"usable": True, "reason": "", "offered": None}}
    for engine in ENGINES:
        voices[f"{engine}:{engine}-voice"] = {"usable": False, "reason": f"{engine} is not installed", "offered": engine}
    record = _step(f"{letter}-status", letter, "status", venv(letter), offline=True, venv_python=True,
                   imports={"numpy": True, "soundfile": True, "tkinter": True}, readiness=readiness(letter, True),
                   ffmpeg_verified=True, ffmpeg=ntpath.join(copy, "files", "bin", "ffmpeg.exe"), sentence_data_problem="",
                   repair_cache={"path": ntpath.join(copy, "files", "runtime-data", "uvc"), "exists": True, "link": False},
                   voices=voices, voice_counts={"edge": 1, **{engine: 1 for engine in ENGINES}},
                   engines={engine: {"environment": False, "earlier": {f".venv/engines/{engine}": False},
                                     "receipt_problem": "it has no installation receipt"} for engine in ENGINES},
                   model_files=0, environment=environment(letter, "ready"))
    record.update(more)
    return record


def _tools(label: str, letter: str) -> dict:
    keys = ["tts", "m4b", "mp3", "metadata", "cover", "chapters"]
    return _step(label, letter, "tools", venv(letter), offline=True,
                 settings_file=ntpath.join(copy_of(letter), "files", "runtime-data", "settings.json"),
                 output_base=ntpath.join(SCRATCH.replace("fw", "outputs"), "run", "qualification", "runs", label, "outputs"),
                 reveals=[], offered=keys, visited=[[key, True] for key in keys], errors=[], message_boxes=[],
                 title="Audiobook Creation Tool", geometry="800x600+0+0", output_created=False)


def stopped_stop(letter: str = "B") -> dict:
    """The B-stop child's ``stop`` record as ``fresh_copy.RunnerSeam`` writes it when the scoped production stop terminated
    the observed base sync (times relative to the child's start). v0.8.2 Phase 9B-1T: the sync was launched into its own
    Job Object before it ran (``operation_job``), and the production stop ended its root and that job (``operation``).
    v0.8.2 Phase 9B-1U: the job's accounting names its settle bound, its release was checked against the kernel's own
    answer, and no cleanup is unresolved (``fresh-windows/3``)."""
    identity = {"pid": 4242, "created": 133_000_000_000_000_000}
    return {"intended": _command(letter, base=True, answer=-2), "began": 0.5,
            "operation_job": {"owned_before_execution": True, "created_suspended": True, "assigned": True, "member": True,
                              "breakaway_allowed": False, "unresolved": [],
                              "after": {"active": 0, "ever": 3, "settled_s": 0.02, "bound_s": 5.0},
                              "release": {"checked": True, "ok": True, "error": None}, "closed": True},
            "observed": True, "pid": 4242,
            "identity": identity, "owned_by_setup": True, "running_when_seen": True, "asked_at": 0.6, "requested": True,
            "production_said_running": True,
            "production": {"registered": True, "same": True, "pid": 4242, "running": True,
                           "termination": {"requested": True, "exit_code": STOP_EXIT_CODE, "ok": True, "error": 0},
                           "operation": {"owned": True, "member": True, "job_terminated": True, "job_error": None},
                           "end": "terminated through the held handle; the operation's own job was terminated"},
            "returned_at": 0.7, "runner_answered": -2, "runner_stopped_code": -2, "watcher_finished": True,
            "exit_code": STOP_EXIT_CODE, "identity_after": dict(identity), "outcome": "terminated"}


def cache_miss_events(letter: str = "C") -> list[dict]:
    """C-offline's ordered events as the real seams write them: ``uv venv``, then the copy's offline base sync failing with
    production's recognized cache-miss diagnostic, then the download question it leads to, refused."""
    copy = copy_of(letter)
    venv_command = {"program": "uv.exe", "program_path": uv_exe(letter), "subcommand": "venv", "project": None,
                    "environment": None, "offline": True, "base_sync": False, "answer": 0,
                    "cache_miss": {"recognized": False, "marker": None, "line": None}}
    sync = _command(letter, base=True, answer=2, cache_miss={
        "recognized": True, "marker": "network connectivity is disabled",
        "line": "  error: Network connectivity is disabled, but the requested data wasn't found in the cache"})
    del copy
    return [{"uv": venv_command}, {"uv": sync},
            {"consent": "Some of the app's Python packages are not kept on this computer yet, so they cannot be installed "
                        "offline.", "answer": False, "after_uv": 1}]


class FreshWindows(_Evidence):
    """*c_state*: the unfinished state Scenario C's offline setup left (it decides the launcher's route, which interpreter each
    next start runs on, and whether the launch-path child and its check are part of the record)."""

    def __init__(self, root: Path, requires: dict, *, c_state: str = "missing-packages") -> None:
        super().__init__(root, "fresh-windows", requires)
        self.c_state = c_state
        c_env = environment("C", c_state)
        route = {"python_exists": c_env["python"], "venv_check": c_env["venv_check"], "route": c_env["route"]}
        archive = self._archive()
        self.identity.update(network="online-setup", elevated=False, scratch=SCRATCH, long_paths=False, archive=archive)
        self.files["package/package.json"] = json.dumps(archive, indent=1).encode()
        names = contract_names(self.exact)
        built = {key: archive[key] for key in ("archive", "sha256", "bytes", "members", "commit", "tree", "version", "toolchain")}
        facts = {
            names_of(names, "package: every member"): built,
            "A: a fresh extraction holds the application and nothing set up": {"entries": sorted(["scripts", "files", *ROOT_FILES, BAT])},
            "A: stage 0 gave the app its own Python, inside its folder": {"python": managed("A"), "exit": 0},
            "A: the environment check now says it can launch": {"venv_check": 0},
            "repair: the environment check says it can launch again": {"venv_check": 0},
            "B: the environment check says it can launch": {"venv_check": 0},
            "A: FFmpeg is the app's own, inside its folder": {"programs": [r"files\bin\ffmpeg.exe", r"files\bin\ffprobe.exe"]},
            "A: the application's window opened": {"hwnd": 4660, "title": "Audiobook Creation Tool", "pid": 5150,
                                                   "image": ntpath.join(copy_of("A"), ".venv", "Scripts", "python.exe")},
            "A: it closed and exited cleanly": {"exit": 0},
            "A: nothing the window started is left running": {"left": []},
            "A: nothing was installed outside the app's folder": {"files": 0, "pythons": []},
            "repair: the package to damage is installed": {"victim": ntpath.join(copy_of("A"), ".venv", "Lib", "site-packages",
                                                                                  "mutagen"), "present": True},
            "repair: the real repair restored the environment from the copy's own uv cache": {"restored": True},
            "B: seeded only with what A verified -- stage 0's outputs, the uv cache, FFmpeg, sentence data -- and nothing set up":
                {"seeded": self._seeded("B", 6)},
            "C: seeded with stage 0's outputs only: no package cache, FFmpeg or sentence data": {"seeded": self._seeded("C", 3)},
            "C: the setup log is there to read": {"logs": ["setup_20261130_101010.log"]},
            "C: the next start takes the launcher's own route for that state": dict(route),
            "C: (headless) with the network back and the download agreed to, the next start finishes the installation by itself":
                dict(route),
            "C: after recovery the environment is ready by every proof: the copy's managed interpreter, the current lock, its "
            "receipt and import proof, the user profile, and the launcher's own check": {"venv_check": 0},
        }
        for name in names:
            if name.startswith("containment:"):
                continue
            self.check(name, **facts.get(name, {}))
        self.containment()
        if c_env["route"] == "launch-only":
            # Scenario C took the launch path: its conditional child and check are part of the complete record.
            self.check("C: as its message says, the application still opens: the launcher builds all six tools with no error")
        self._children()

    def repackage(self, changes: dict | None = None, *, modes: dict | None = None) -> None:
        """Build the archive again with *changes* (a member's bytes, or ``None`` to leave it out) and *modes*, and record it
        consistently in every place the runner does (identity, ``package/package.json``, the package check's facts)."""
        del self.files[f"package/{self.identity['archive']['archive']}"]
        archive = self._archive(changes, modes)
        self.identity["archive"] = archive
        self.files["package/package.json"] = json.dumps(archive, indent=1).encode()
        name = names_of([check["name"] for check in self.checks], "package: every member")
        self.facts(name).update({key: archive[key] for key in ("archive", "sha256", "bytes", "members", "commit", "tree",
                                                                "version", "toolchain")})

    def _archive(self, changes: dict | None = None, modes: dict | None = None) -> dict:
        members = {name: f"{name}\n".encode() for name in ROOT_FILES if name != "config.toml"}
        members["config.toml"] = f'[project]\nversion = "{VERSION}"\n\n[development]\ndeveloper_mode = false\n'.encode()
        members[BAT] = b"@echo off\r\n"
        members["scripts/shared/version.py"] = f'"""Version."""\nVERSION = "{VERSION}"\n'.encode()
        members["scripts/launcher.py"] = b"print('launcher')\n"
        for engine in ("kokoro", "chatterbox", "qwen3", "omnivoice"):
            for name in ("pyproject.toml", "uv.lock"):
                members[f"scripts/tts/engines/{engine}/{name}"] = f"{engine} {name}\n".encode()
        for engine in ("Chatterbox", "OmniVoice", "Qwen3"):
            for voice in ("Female 1", "Female 2", "Male 1", "Male 2", "Male 3", "Male 4"):
                members[f"files/Cloned-Voice-Uploads/{engine}/{engine} - {voice}.wav"] = f"RIFF {engine} {voice}".encode()
        for name, data in (changes or {}).items():
            if data is None:
                members.pop(name, None)
            else:
                members[name] = data
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as bundle:
            for name, data in sorted(members.items()):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                info.external_attr = (modes or {}).get(name, 0o100755 if name == BAT else 0o100644) << 16
                bundle.writestr(info, data)
        data = buffer.getvalue()
        name = f"AudiobookCreationTool-{VERSION}-Windows.zip"
        self.files[f"package/{name}"] = data
        return {"archive": name, "sha256": _sha(data), "bytes": len(data), "members": len(members), "commit": HEAD,
                "tree": TREE, "version": VERSION, "toolchain": {"python": "3.12.15", "zlib": "1.3.2"},
                "candidate_binding": {"matched": None, "detail": "no release candidate of this commit yet"}}

    def _seeded(self, letter: str, count: int) -> dict:
        items = [r"files\runtime-data\uv\uv.exe", r"files\runtime-data\uv\mirror", rf"files\runtime-data\uv\python\{BUILD}",
                 r"files\runtime-data\uvc", r"files\bin", r"files\runtime-data\nltk_data"][:count]
        return {"copied": {item: 3 for item in items}, "transplanted": [],
                "proved": {"uv": "the pinned uv", "python archive": "the pinned archive",
                           "managed python": {"path": managed(letter), "build": BUILD, "sys_version": "3.12.15 (main) [MSC]"}}}

    def _children(self) -> None:
        sync_a = [{"uv": _command("A", base=True, answer=0)}]
        self.child("A-install", _step("A-install", "A", "install", managed("A"), offline=False, events=sync_a, ok=True,
                                      final="Setup is complete.", steps=[[n, f"step {n}", float(n)] for n in range(6)],
                                      seconds=60.0, readiness=readiness("A", True), uv_exe=uv_exe("A"),
                                      environment=environment("A", "ready")))
        self.child("A-status", _status("A"))
        self.child("A-tools", _tools("A-tools", "A"))
        repair = [{"uv": _command("A", base=False, answer=0, reinstall=["mutagen"])}]
        self.child("A-repair", _step("A-repair", "A", "repair", managed("A"), offline=True, events=repair, ok=True,
                                     final="The app's Python environment was repaired (Python 3.12).", steps=[], seconds=8.0,
                                     readiness=readiness("A", True), uv_exe=uv_exe("A"), environment=environment("A", "ready")))
        stop = stopped_stop("B")
        self.child("B-stop", _step("B-stop", "B", "install", managed("B"), offline=True, events=[{"uv": stop["intended"]}],
                                   ok=False, final="Setup was stopped.", stopped_message="Setup was stopped.", steps=[[0, "a", 0.1]],
                                   seconds=1.5, readiness=readiness("B", False), stop=stop, uv_exe=uv_exe("B"),
                                   environment=environment("B", "missing-packages")))
        self.child("B-install", _step("B-install", "B", "install", managed("B"), offline=True,
                                      events=[{"uv": _command("B", base=True, answer=0)}], ok=True, final="Setup is complete.",
                                      steps=[[n, f"step {n}", float(n)] for n in range(6)], seconds=30.0,
                                      readiness=readiness("B", True), uv_exe=uv_exe("B"), environment=environment("B", "ready")))
        events = cache_miss_events("C")
        unfinished = environment("C", self.c_state)
        route = unfinished["route"]
        python = venv("C") if route == "launch-only" else managed("C")
        present = self.c_state == "unproved-files"
        self.child("C-offline", _step("C-offline", "C", "install", managed("C"), offline=True, events=events,
                                      consent=[events[2]["consent"][:200]], ok=False,
                                      final="Some of the app's Python packages could not be installed.",
                                      steps=[[0, "a", 0.1], [1, "b", 0.2], [2, "c", 0.3]], seconds=5.0,
                                      readiness=readiness("C", False), uv_exe=uv_exe("C"), environment=dict(unfinished)))
        reading = {"health": ["healthy", "ok"], "requirements_current": False, "modules_present": present, "modules_detail": "",
                   "readiness": readiness("C", False)}
        self.child("C-next-start-offline", _step(
            "C-next-start-offline", "C", "next-start", python, offline=True,
            events=[{"uv": _command("C", base=True, answer=2)},
                    {"consent": "Some of the app's Python packages are not kept", "answer": False, "after_uv": 0}],
            consent=["Some of the app's Python packages are not kept"],
            surface="headless: the launcher's route by its production functions, not the desktop launch",
            runs_on_the_copys_environment=route == "launch-only", environment_before=dict(unfinished), route=route,
            before=dict(reading), reconciled=False, message="Some dependencies could not be installed.", steps=[],
            after=dict(reading), imports_proved=[False, "not attempted: required packages are missing", ""], ffmpeg_ready=False,
            ffmpeg_notice="FFmpeg is not available offline: the portable download was refused.", seconds=4.0,
            environment_after=dict(unfinished)))
        if route == "launch-only":
            self.child("C-tools", _tools("C-tools", "C"))
        self.child("C-next-start-online", _step(
            "C-next-start-online", "C", "next-start", python, offline=False,
            events=[{"uv": _command("C", base=True, answer=2, offline=True)},
                    {"consent": "Some of the app's Python packages are not kept", "answer": True, "after_uv": 0},
                    {"uv": _command("C", base=True, answer=0, offline=False)}],
            consent=["Some of the app's Python packages are not kept"],
            surface="headless: the launcher's route by its production functions, not the desktop launch",
            runs_on_the_copys_environment=route == "launch-only", environment_before=dict(unfinished), route=route,
            before=dict(reading), reconciled=True, message="Dependencies reconciled.", steps=[],
            after={"health": ["healthy", "ok"], "requirements_current": True, "modules_present": True, "modules_detail": "",
                   "readiness": readiness("C", True)},
            imports_proved=[True, "", "3.12.15"], ffmpeg_ready=True, ffmpeg_notice="", seconds=90.0,
            environment_after=environment("C", "ready")))
        self.child("C-status", _status("C", sentence_data_problem="the sentence data is deferred: it downloads on first use"))


def names_of(names: list[str], prefix: str) -> str:
    return next(name for name in names if name.startswith(prefix))


# =========================================================================== optional-engines
#: (engine, voice, its own files beyond what it shares): the shape of the production contracts, with inert names.
VOICES = (
    ("kokoro", "Kokoro Female (Default) - Heart (en-US)"),
    ("kokoro", "Kokoro Male - George (en-UK)"),
    ("chatterbox", "Chatterbox - Female 1"),
    ("chatterbox", "Chatterbox - Male 3"),
    ("qwen3", "Qwen3 - Ryan"),
    ("qwen3", "Qwen3 - Male 2"),
)
TEXT = "The lighthouse keeper climbed the narrow stairs. " * 20  # 980 characters: about 33 to 196 seconds to read


def slug(voice: str) -> str:
    import re

    return re.sub(r"[^A-Za-z0-9]+", "-", voice).strip("-")


def label_of(engine: str, voice: str) -> str:
    return f"{engine}-{slug(voice).lower()}"


@functools.lru_cache(maxsize=None)
def runner():
    """The optional-engines runner module, loaded once (its derivation reads only production contracts)."""
    spec = importlib.util.spec_from_file_location("act_qe_optional_engines", GATE_DIR / "qualification" / "optional_engines.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@functools.lru_cache(maxsize=None)
def _candidate_assets() -> str:
    return json.dumps(runner().expected_assets(REPO_ROOT), sort_keys=True)


def candidate_assets() -> dict:
    """The candidate's own expected optional-engine assets (``optional_engines.expected_assets``), a fresh copy each time."""
    return json.loads(_candidate_assets())


def expectation_digest(assets: dict) -> str:
    """The canonical SHA-256 of *assets*, written here independently of ``runstore.expectation_digest``."""
    return _sha(json.dumps(assets, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii"))


def derivation_record(tree: str = TREE) -> dict:
    """How the gate records an expectation derived in isolation from the candidate's committed tree (v0.8.2 Phase 9B-1U),
    with inert counts and digests."""
    return {"source": "candidate-git-tree", "tree": tree, "files": 600, "manifest_sha256": "d" * 64,
            "policy_sha256": "e" * 64, "isolation": ["-I", "-S", "-B", "pycache_prefix"], "executed": 35,
            "third_party": {"numpy": {"present": True, "version": "1.26.4"}, "pickle5": {"present": False, "version": None}},
            "proved": True}


#: The semantic contracts sealed before the gate recorded how it derived an expectation.
UNDERIVED = ("optional-engines/1", "optional-engines/2")


def bound_expectation(assets: dict, *, semantics: str, head: str = HEAD, tree: str = TREE, policy: str = POLICY_SHA) -> dict:
    """An expectation record as the gate binds one to a run (``verify.candidate_expectation``); from ``optional-engines/3``
    on with its derivation."""
    record = {"kind": assets.get("schema"), "head": head, "tree": tree, "policy_sha256": policy, "semantics": semantics,
              "assets": assets, "sha256": expectation_digest(assets)}
    if semantics not in UNDERIVED:
        record["derivation"] = derivation_record(tree)
        if semantics == "optional-engines/4":
            record["derivation"]["inputs"] = "consumed-git-blobs"
    return record


#: An inert size for a pinned reference recording (the contract pins only its content).
REFERENCE_SIZE = 1000


class OptionalEngines(_Evidence):
    def __init__(self, root: Path, requires: dict) -> None:
        super().__init__(root, "optional-engines", requires)
        self.assets = candidate_assets()
        if self.exact.get("expectation"):
            self.expectation = bound_expectation(candidate_assets(), semantics=self.exact.get("semantics"))
        self.pinned, self.voice_files = self._pinned()
        receipts = self._receipts()
        installed = {name: {"exists": True, "files": 4, "bytes": 4096, "digest": "0123456789abcdef"}
                     for name in ("models", "kokoro-engine", "chatterbox-engine", "qwen3-engine", "chatterbox-conditionals",
                                  "reference-voices")}
        cache = {"files/runtime-data/chatterbox/conditionals/female-1.pt": self._reading(b"female 1 conditionals")}
        self.identity.update(
            gpu={"present": True, "line": "an inert GPU"}, installed=installed, installed_after=json.loads(json.dumps(installed)),
            engines=json.loads(json.dumps(self.assets["engines"])),
            prerequisites={"voices": {voice: {"engine": engine, "voice_id": self.assets["voices"][voice]["voice_id"],
                                              "registered_for": engine, "readiness": "ready",
                                              "files": sorted(self.voice_files[voice])}
                                      for engine, voice in VOICES},
                           "receipts": receipts, "receipts_after": json.loads(json.dumps(receipts))},
            protected={"pinned": self.pinned,
                       "cache": {"folder": "files/runtime-data/chatterbox/conditionals",
                                 "inventory": {"listed": True, "exists": True, "problems": []},
                                 "inventory_after": {"listed": True, "exists": True, "problems": []},
                                 "before": cache, "after": json.loads(json.dumps(cache))}})
        for engine in ("kokoro", "chatterbox", "qwen3"):
            self.files[f"source/{engine}/The Keeper.txt"] = TEXT.encode("utf-8")
        measured = []
        for engine, voice in VOICES:
            label = label_of(engine, voice)
            mp3 = f"ID3 an inert MP3 of {voice}".encode() * 40
            self.files[f"samples/{engine}--{slug(voice)}.mp3"] = mp3
            result = self._sample(engine, voice, label, mp3)
            self.child(label, result)
            measured.append({"engine": engine, "voice": voice, "seconds": 100.0, "sha256": _sha(mp3), **result["sampler"],
                             "run_seconds": result["run_seconds"], "identity": result["identity"]})
        self.files["measured.json"] = json.dumps(measured, indent=1).encode()
        for name in contract_names(self.exact):
            if not name.startswith("containment:"):
                self.check(name)
        self.containment()

    @staticmethod
    def _reading(data: bytes) -> dict:
        return {"size": len(data), "sha256": _sha(data)}

    def _pinned(self) -> tuple[dict, dict]:
        """The candidate's 38 pinned files as the runner records them, each read (inertly) as exactly its pin."""
        pinned, voice_files = {}, {voice: [] for _engine, voice in VOICES}
        for path, want in self.assets["pinned"].items():
            reading = {"size": want["size"] if want["size"] is not None else REFERENCE_SIZE, "sha256": want["sha256"]}
            pinned[path] = {"engine": want["engine"], "role": want["role"], "voices": sorted(want["voices"]),
                            "pinned": {"size": want["size"], "sha256": want["sha256"]},
                            "before": dict(reading), "after": dict(reading)}
            for voice in want["voices"]:
                voice_files[voice].append(path)
        return pinned, voice_files

    def _receipts(self) -> dict:
        record = {}
        for engine, receipt in self.assets["receipts"].items():
            environment = self.assets["engines"][engine]
            record[f"{engine}-engine"] = {"environment": environment["environment"], "interpreter": environment["python"],
                                          "receipt_problem": "",
                                          "receipt": {"path": receipt["path"], "sha256": _sha(f"{engine} receipt".encode())},
                                          "lock": dict(receipt["lock"]), "current_lock": dict(receipt["lock"])}
        for key, path in self.assets["records"].items():
            record[key] = {"path": path, "sha256": _sha(key.encode())}
        return record

    @staticmethod
    def _sample(engine: str, voice: str, label: str, mp3: bytes) -> dict:
        out = rf"C:\ACT-Dev\files\dev-work\verification-gate\outputs\run\qualification\runs\{label}"
        audio = {"name": f"{engine} - The Keeper.mp3", "bytes": len(mp3), "sha256": _sha(mp3),
                 "probe": {"streams": [{"codec_name": "mp3", "sample_rate": "24000", "channels": 1}],
                           "format": {"duration": "100.0"}},
                 "decode_errors": "", "decode_exit": 0, "decoded_seconds": 100.0, "peak_dbfs": -1.0, "rms_dbfs": -20.0,
                 "voiced_fraction": 0.8, "leading_silence_s": 0.2, "trailing_silence_s": 0.5, "last_frame_dbfs": -60.0,
                 "longest_inner_silence_s": 1.2}
        return {"label": label, "voice": voice, "requested_workers": 8, "imported": True, "wanted_files": 1, "finished": True,
                "run_seconds": 120.0, "containment": {"settings_file": rf"{out}\runtime-data\settings.json",
                                                      "output_base": rf"{out}\output-base", "temp": rf"{out}\tmp",
                                                      "real_runtime": r"C:\ACT-Dev\files\runtime-data",
                                                      "shell_reveal_neutralized": True, "reveals": []},
                "state": "SUCCEEDED", "succeeded": 1, "failed": 0, "cancelled": False,
                "worker_lines": ["Workers: 8 requested, 1 used (local engines run one at a time)"],
                "chunk_lines": ["chunk 1/3", "chunk 2/3", "chunk 3/3"], "files": [], "requests": [], "assemblies": [],
                "actions": [], "outputs": [audio], "leftovers_in_output": [], "settled_at": 120.0,
                "published_at_settle": [audio["name"]], "published_at_end": [audio["name"]], "messages": [],
                "network_attempts": [], "temp_left": [], "memory_lines": [], "sources_unchanged": True,
                "assembly_reservation_after": 0, "memory_limit": None,
                "sampler": {"peak_private_mb": 2048, "peak_working_set_mb": 1500,
                            "child_images_seen": ["python.exe"] if engine == "qwen3" else [], "gpu_used_mb_min": 100,
                            "gpu_used_mb_max": 4000, "gpu_mb_attributed_to_this_tree": 3800},
                "summary_tail": [], "details_tail": [], "failure_messages": [],
                "identity": {"python": "3.12.15", "torch": "2.6.0", "cuda_available": True, "cuda_device": "an inert GPU"}}


def build(root: Path, name: str, requires: dict, **options) -> _Evidence:
    return {"fresh-windows": FreshWindows, "optional-engines": OptionalEngines}[name](root, requires, **options)


_UNSET = object()


def seal(runstore, evidence: _Evidence, *, requires: dict | None = None, expectation=_UNSET) -> Path:
    """Seal *evidence*'s run directory exactly as the gate does (``runstore.RunRecord``: start, log, marker, the artifact
    manifest with every hash, the result seal), as one qualification the gate recorded PASS under *requires* (default: the
    contract the evidence was built from) with a clean outer stage and its named PASS checks. Returns the run directory, for
    the public reader (``runstore.read_run_status``, what ``verify.py --status`` prints).

    v0.8.2 Phase 9B-1T: the gate's bound expectation is recorded with the contract (default: the evidence's own,
    ``evidence.expectation``; ``None`` records none)."""
    name = evidence.name
    expectation = evidence.expectation if expectation is _UNSET else expectation
    verdict = evidence.write()
    (evidence.folder / "verdict.json").write_text(json.dumps(verdict), encoding="utf-8")
    directory = evidence.folder.parent
    record = runstore.RunRecord(directory)
    record.write_start({"mode": "qualification"})
    record.log("an inert sealed qualification record")
    record.close()
    (directory / runstore.SUMMARY_NAME).write_text("inert\n", encoding="utf-8")
    record.mark("finalizing")
    record.finalize({
        "schema_version": runstore.SCHEMA_VERSION, "run_id": directory.name, "nonce": record.nonce, "lifecycle": "completed",
        "mode": "qualification", "status": "PASS", "exit_code": 0,
        "checks": [{"name": f"scenario:{name}", "status": "PASS", "required": True},
                   {"name": f"scenario-evidence:{name}", "status": "PASS", "required": True}],
        "stages": [{"name": f"qualification:{name}", "ended": "exited", "returncode": 0}],
        "identity": {"start": {"head": HEAD}, "start_end_match": True}, "cleanup": {"owned_children_remaining": 0},
        "counts": {"executed": 0, "journeys_passed": 0},
        "qualification": {"ran": {name: "PASS"}, "satisfied": [name],
                          "contract": {"scenario": name, "pass_requires": requires or evidence.requires,
                                       "context": evidence.context,
                                       **({"expectation": expectation} if expectation is not None else {})}}})
    return directory
