"""v0.8.2 Phase 9B-1S (independent finding 9B-1F-A1): the exact qualification scenarios are accepted on what their evidence
says, not only on what it is called.

Each control below starts from complete, internally consistent inert evidence (``qualification_evidence``), changes ONE fact
while every check name, child label and contract field stays valid, and asks both acceptance paths what they make of it:
the gate's own validator (``verify.scenario_evidence_problems``, the initial acceptance) and the public reader of a run sealed
exactly as the gate seals one (``runstore.read_run_status``, what ``verify.py --status`` prints). Each must refuse it for that
fact, and only on semantic grounds (structure is intact). The expected fragments are written here independently of the
validator's code. Inert: no scenario, process, network or model.
"""

from __future__ import annotations

import functools
import json
from pathlib import Path

import pytest

import qualification_evidence as qe
from gate_locator import GATE_DIR, load_gate

POLICY = json.loads((GATE_DIR / "verification.json").read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=None)
def _gate():
    return load_gate("act_verify_scenario_semantics")


def _requires(name: str) -> dict:
    return POLICY["scenarios"][name]["pass_requires"]


def _build(root, name: str, change=None, **options):
    evidence = qe.build(root, name, _requires(name), **options)
    if change is not None:
        change(evidence)
    return evidence


def _live(evidence) -> list[str]:
    verdict = evidence.write()
    return _gate().scenario_evidence_problems(evidence.name, verdict, evidence.folder, qe.HEAD, evidence.requires,
                                              context=evidence.context, expectation=evidence.expectation)


def _sealed(evidence) -> dict:
    return _gate().runstore.read_run_status(qe.seal(_gate().runstore, evidence))


def _both(tmp_path, name: str, change, fragment: str) -> None:
    live = _live(_build(tmp_path / "live", name, change))
    assert any(fragment in problem for problem in live), (fragment, live)
    assert all(problem.startswith("semantic: ") for problem in live), ("structure must stay intact", live)
    sealed = _sealed(_build(tmp_path / "sealed", name, change))
    assert sealed["status"] == "INVALID" and any(fragment in problem for problem in sealed["problems"]), (fragment, sealed)


# --------------------------------------------------------------------------- small changes
def _result(label: str, **values):
    def change(e):
        for dotted, value in values.items():
            qe.put(e.results[label], dotted.replace("__", "."), value)
    return change


def _fact(name: str, **values):
    return lambda e: e.facts(name).update(values)


def _tree(label: str, tree):
    def change(e):
        next(run for run in e.runs if run["label"] == label)["tree"] = tree
    return change


def _identity(**values):
    return lambda e: e.identity.update(values)


def _stop(**values):
    return lambda e: e.results["B-stop"]["stop"].update(values)


def _production(**values):
    return lambda e: e.results["B-stop"]["stop"]["production"].update(values)


def _events(edit):
    """Edit C-offline's ordered events and keep its other records (uv_commands) as the seams derive them."""
    def change(e):
        result = e.results["C-offline"]
        edit(result["events"])
        result["uv_commands"] = [event["uv"] for event in result["events"] if "uv" in event]
    return change


def _renumber(events: list) -> None:
    for index, event in enumerate(events):
        event["seq"] = index


def _online_sync_first(events: list) -> None:
    events.insert(0, {"uv": dict(events[1]["uv"], offline=False, answer=0, cache_miss={"recognized": False})})
    _renumber(events)
    events[3]["after_uv"] = 2


def _archive(**values):
    def change(e):
        e.identity["archive"].update(values)
        e.files["package/package.json"] = json.dumps(e.identity["archive"], indent=1).encode()
        e.facts(qe.names_of([c["name"] for c in e.checks], "package: every member")).update(values)
    return change


def _package(changes=None, **modes):
    return lambda e: e.repackage(changes, modes=modes.get("modes"))


A_CHECK = "A: the environment check now says it can launch"
WINDOW = "A: the application's window opened"
ROUTE = "C: the next start takes the launcher's own route for that state"
RECOVERY = "C: (headless) with the network back and the download agreed to, the next start finishes the installation by itself"
FINAL = ("C: after recovery the environment is ready by every proof: the copy's managed interpreter, the current lock, its receipt "
         "and import proof, the user profile, and the launcher's own check")
SEED_B = "B: seeded only with what A verified -- stage 0's outputs, the uv cache, FFmpeg, sentence data -- and nothing set up"
SEED_C = "C: seeded with stage 0's outputs only: no package cache, FFmpeg or sentence data"
CONFIG = b'[project]\nversion = "9.9.9"\n\n[development]\ndeveloper_mode = %s\n'

FRESH_WINDOWS = {
    # identity and authority
    "elevated": (_identity(elevated=True), "elevation"),
    "no-network-grant": (_identity(network=""), "network grant"),
    # the archive: three independent descriptions and its own bytes
    "package-json-disagrees": (lambda e: e.files.__setitem__("package/package.json", json.dumps(
        {**e.identity["archive"], "version": "1.0.0"}).encode()), "package/package.json disagrees"),
    "archive-size-recorded": (_archive(bytes=7), "bytes, its record says 7"),
    "archive-members-recorded": (_archive(members=99), "its record says 99"),
    "package-check-facts": (_fact("package: every member is the commit's own file, nothing else is inside and nothing that "
                                  "ships is missing", sha256="0" * 64), "package check's own facts"),
    "version-not-shipped": (_package({"scripts/shared/version.py": b'VERSION = "1.0.0"\n'}), "version.py says '1.0.0'"),
    "config-version": (_package({"config.toml": b'[project]\nversion = "1.0"\n\n[development]\ndeveloper_mode = false\n'}),
                       "config.toml says '1.0'"),
    "developer-mode-on": (_package({"config.toml": CONFIG % b"true"}), "developer_mode is True"),
    "recording-missing": (_package({"files/Cloned-Voice-Uploads/Qwen3/Qwen3 - Male 4.wav": None}), "recordings"),
    "launcher-not-executable": (_package(modes={qe.BAT: 0o100644}), "not an executable regular file"),
    "mac-launcher-shipped": (_package({"Setup_and_Run-audiobook-creation-tool.command": b"#!/bin/sh\n"}), "macOS launcher"),
    "engine-lock-missing": (_package({"scripts/tts/engines/qwen3/uv.lock": None}), "without its project and lock"),
    "engine-project-and-lock-missing": (_package({"scripts/tts/engines/kokoro/pyproject.toml": None,
                                                   "scripts/tts/engines/kokoro/uv.lock": None}),
                                        "an engine without its project and lock: kokoro"),
    # stage 0, the extraction and the seeds
    "extraction-not-fresh": (_fact("A: a fresh extraction holds the application and nothing set up",
                                   entries=sorted(["scripts", "files", ".venv", *qe.ROOT_FILES, qe.BAT])), "extraction held"),
    "stage-zero-failed": (_fact("A: stage 0 gave the app its own Python, inside its folder", exit=1), "stage 0 exited 1"),
    "stage-zero-elsewhere": (_fact("A: stage 0 gave the app its own Python, inside its folder", python=qe.venv("A")),
                             "not the copy's managed interpreter"),
    "seed-transplanted": (lambda e: e.facts(SEED_B)["seeded"].update(transplanted=[".venv"]), "carried across"),
    "seed-unproved": (lambda e: e.facts(SEED_B)["seeded"]["proved"].update(uv="?"), "not proved where they landed"),
    "seed-other-interpreter": (lambda e: e.facts(SEED_B)["seeded"]["proved"]["managed python"].update(path=qe.managed("C")),
                               "not proved in copy B"),
    "c-seeded-with-cache": (lambda e: e.facts(SEED_C)["seeded"].update(copied={r"files\runtime-data\uv\uv.exe": 1,
                                                                               r"files\bin": 1, r"files\runtime-data\uvc": 1}),
                            "C was seeded with more"),
    # every child: its copy, its interpreter, its owned tree, its offline record
    "install-other-copy": (_result("A-install", copy=qe.copy_of("B")), "not copy A"),
    "status-on-managed-python": (_result("A-status", python=qe.managed("A")), "not the copy's environment"),
    "child-recorded-error": (_result("A-tools", error="Traceback (most recent call last)"), "recorded an error"),
    "descendant-left-running": (_tree("A-install", {"left_running": 1, "ever": 4, "confirmed": False, "ended_by_runner": True,
                                                    "problem": ""}), "still running when it ended"),
    "tree-unread": (_tree("A-status", {"confirmed": False, "problem": "the job's accounting could not be read"}), "unknown"),
    "offline-arm-connected": (_result("C-next-start-offline", network_attempts=[{"event": "socket.connect"}]),
                              "connections were attempted"),
    "offline-download-agreed": (lambda e: e.results["A-repair"]["events"].append(
        {"consent": "download?", "answer": True, "seq": len(e.results["A-repair"]["events"])}), "other than No"),
    "offline-uv-online": (lambda e: e.results["A-status"]["uv_commands"].append({"subcommand": "sync", "offline": False}),
                          "without --offline"),
    # A
    "install-not-ready": (_result("A-install", readiness__import_proof=False), "import_proof is missing"),
    "install-state-contradicted": (_result("A-install", environment__modules_present=False), "not what its own facts"),
    "install-steps": (_result("A-install", steps=[[n, "s", 0.0] for n in (0, 2, 1, 3, 4, 5)]), "steps [0, 2, 1"),
    "launch-check": (_fact(A_CHECK, venv_check=3), "--venv-check answered 3"),
    "ffmpeg-elsewhere": (_result("A-status", ffmpeg=r"C:\Tools\ffmpeg.exe"), "FFmpeg"),
    "sentence-data-missing": (_result("A-status", sentence_data_problem="the sentence data is missing"), "sentence data"),
    "cache-is-a-link": (_result("A-status", repair_cache__link=True), "package cache"),
    "edge-needs-install": (_result("A-status", **{"voices__edge:en-US-AriaNeural__usable": False}), "voice counts"),
    "optional-voice-usable": (_result("A-status", **{"voices__kokoro:kokoro-voice__usable": True}), "not reported absent"),
    "asking-connected": (_result("A-status", network_attempts=[{"event": "socket.getaddrinfo"}]), "asking made connections"),
    "engine-installed": (_result("A-status", engines__kokoro__environment=True), "installed ['kokoro']"),
    "model-present": (_result("A-status", model_files=3), "model files 3"),
    "not-offered": (_result("A-status", **{"voices__qwen3:qwen3-voice__offered": None}), "not offered"),
    "tools-settings-elsewhere": (_result("A-tools", settings_file=r"C:\Users\owner\settings.json"), "settings file"),
    "tools-output-elsewhere": (_result("A-tools", output_base=r"C:\Users\owner\Downloads"), "output base"),
    "tools-error": (_result("A-tools", errors=["TclError"]), "errors"),
    "window-not-this-copy": (_fact(WINDOW, image=r"C:\ACT-Dev\.venv\Scripts\python.exe"), "not this copy's"),
    "window-exit": (_fact("A: it closed and exited cleanly", exit=1), "it exited 1"),
    "window-left": (_fact("A: nothing the window started is left running", left=[5151]), "left running"),
    "installed-outside": (_fact("A: nothing was installed outside the app's folder", pythons=["python.exe"]),
                          "interpreters outside"),
    # repair
    "victim-absent": (_fact("repair: the package to damage is installed", present=False), "package to damage"),
    "repair-not-restored": (_fact("repair: the real repair restored the environment from the copy's own uv cache", restored=False),
                            "damaged package is back"),
    "repair-downloaded": (_result("A-repair", consent_asked=["download?"]), "asked to download"),
    "repair-no-sync": (lambda e: e.results["A-repair"]["uv_commands"][0].update(answer=1), "no offline sync"),
    "repair-not-ready": (_result("A-repair", readiness__receipt=False), "receipt is missing"),
    # B: the interrupted base sync (finding 9B-1F-B1) and the retry
    "stop-unrelated-exit": (_stop(exit_code=23), "attribution-unresolved"),
    "stop-no-creation-identity": (lambda e: e.results["B-stop"]["stop"].update(identity={"pid": 4242}, identity_after={"pid": 4242}),
                                  "ownership-unknown"),
    "stop-target-mismatch": (_production(pid=11), "target-mismatch"),
    # v0.8.2 Phase 9B-1T (Codex's 9B-1S B1, fresh-windows/2): the stopped sync's own Job Object
    "stop-launched-unowned": (lambda e: e.results["B-stop"]["stop"].pop("operation_job"), "ownership-unproved"),
    "stop-launch-refused": (lambda e: e.results["B-stop"]["stop"].update(operation_job={
        "owned_before_execution": False, "problem": "OwnershipUnavailable: no Job Object could be made"}), "ownership-unproved"),
    "stop-breakaway-allowed": (lambda e: e.results["B-stop"]["stop"]["operation_job"].update(breakaway_allowed=True),
                               "ownership-unproved"),
    "stop-production-found-no-job": (_production(operation={"owned": False, "why": "not launched into a Job Object"}),
                                     "ownership-unproved"),
    "stop-job-not-terminated": (lambda e: e.results["B-stop"]["stop"]["production"]["operation"].update(
        job_terminated=False, job_error=5), "own Job Object was not terminated"),
    "stop-owned-survivor": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["after"].update(active=1),
                            "still counted 1 active"),
    "stop-job-unread": (lambda e: e.results["B-stop"]["stop"]["operation_job"].update(
        after={"problem": "its accounting could not be read (OSError)"}), "its accounting could not be read"),
    "stop-job-not-released": (lambda e: e.results["B-stop"]["stop"]["operation_job"].update(closed=False), "was not released"),
    # v0.8.2 Phase 9B-1U (Codex's 9B-1T B1, fresh-windows/3): complete, non-contradictory operation-job evidence
    "stop-job-error-beside-success": (lambda e: e.results["B-stop"]["stop"]["production"]["operation"].update(job_error=5),
                                      "recorded terminated beside a termination error 5"),
    "stop-release-error-beside-closed": (lambda e: e.results["B-stop"]["stop"]["operation_job"].update(
        close_error="OSError: CloseHandle failed"), "released beside a release error"),
    "stop-active-zero-alone": (lambda e: e.results["B-stop"]["stop"]["operation_job"].update(after={"active": 0}),
                               "no lifetime count"),
    "stop-never-held": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["after"].update(ever=0), "no lifetime count"),
    "stop-ever-not-a-count": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["after"].update(ever=True),
                              "no lifetime count"),
    "stop-active-not-a-count": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["after"].update(active=False),
                                "still counted False active"),
    "stop-settle-negative": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["after"].update(settled_s=-4),
                             "outside its 5.0 s bound"),
    "stop-settle-past-bound": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["after"].update(settled_s=60.0),
                               "outside its 5.0 s bound"),
    "stop-settle-unbounded": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["after"].pop("bound_s"),
                              "names no settle bound"),
    "stop-accounting-problem-beside-numbers": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["after"].update(
        problem="its accounting could not be read (OSError)"), "its accounting could not be read"),
    "stop-release-unchecked": (lambda e: e.results["B-stop"]["stop"]["operation_job"].pop("release"),
                               "release was not checked against the kernel's answer"),
    "stop-release-refused": (lambda e: e.results["B-stop"]["stop"]["operation_job"].update(
        release={"checked": True, "ok": False, "error": 6, "handle": 0x2A4}), "not a checked success"),
    "stop-release-error-beside-ok": (lambda e: e.results["B-stop"]["stop"]["operation_job"]["release"].update(error=6),
                                     "not a checked success"),
    "stop-cleanup-unresolved": (lambda e: e.results["B-stop"]["stop"]["operation_job"].update(
        unresolved=["the operation's Job Object was not released (6); its handle is kept"]), "left cleanup unresolved"),
    "stop-cleanup-unrecorded": (lambda e: e.results["B-stop"]["stop"]["operation_job"].pop("unresolved"),
                                "no record of what cleanup is unresolved"),
    "stop-refused-exited": (lambda e: (e.results["B-stop"]["stop"]["production"]["termination"].update(ok=False, error=5),
                                       e.results["B-stop"]["stop"].update(exit_code=2)), "exited-independently"),
    "stop-wrong-code": (lambda e: e.results["B-stop"]["stop"]["production"]["termination"].update(exit_code=1),
                        "unexpected-termination-code"),
    "stop-not-requested": (lambda e: e.results["B-stop"]["stop"]["production"].pop("termination"), "termination-not-requested"),
    "stop-outcome-label": (_stop(outcome="exited-independently"), "the record names the outcome"),
    "stop-not-reported": (_stop(runner_answered=0), "not-reported-stopped"),
    "stop-slow": (_result("B-stop", seconds=99.0), "s after the stop"),
    "stopped-left-ready": (lambda e: e.results["B-stop"].update(environment=qe.environment("B", "ready")), "reads as ready"),
    "stopped-readiness": (_result("B-stop", readiness__receipt=True), "readiness was published"),
    "stopped-descendant": (_tree("B-stop", {"left_running": 1, "ever": 5, "confirmed": False, "ended_by_runner": False,
                                            "problem": "WAIT_FAILED"}), "unresolved"),
    "retry-asked": (_result("B-install", consent_asked=["download?"]), "asked to download"),
    "retry-sync-failed": (lambda e: e.results["B-install"]["uv_commands"][0].update(answer=2), "no offline base sync completed"),
    "retry-other-interpreter": (_result("B-install", python=qe.managed("C")), "not the interpreter seeded into copy B"),
    # C: the intended cache miss (finding 9B-1F-B3)
    "cache-miss-unrelated-exit": (_events(lambda ev: ev[1]["uv"].update(answer=-37)), "exit status of uv's own"),
    "cache-miss-not-recognized": (_events(lambda ev: ev[1]["uv"].update(cache_miss={"recognized": False, "marker": None,
                                                                                     "line": None})), "did not recognize"),
    "cache-miss-unrelated-consent": (_events(lambda ev: ev[2].update(after_uv=0)), "did not follow that sync directly"),
    "cache-miss-online-sync-earlier": (_events(_online_sync_first), "could go online"),
    "cache-miss-out-of-order": (_events(lambda ev: (ev[1].update(seq=2), ev[2].update(seq=1))), "do not carry their order"),
    "cache-miss-safe-early-refusal": (_events(lambda ev: ev.__delitem__(slice(1, None))), "safe early refusal"),
    "cache-miss-retried": (_events(lambda ev: ev.append({"uv": dict(ev[1]["uv"]), "seq": 3})), "base syncs"),
    "c-never-asked": (_result("C-offline", consent_asked=[]), "never asked"),
    "c-no-log": (_fact("C: the setup log is there to read", logs=[]), "setup logs"),
    "c-state-contradicted": (_result("C-offline", environment__modules_present=True), "not what its own facts"),
    "c-route-observed-otherwise": (_fact(ROUTE, venv_check=3), "does not route"),
    "c-next-readiness": (_result("C-next-start-offline", after__readiness__receipt=True), "readiness was published"),
    "c-next-packages-contradict-state": (_result("C-next-start-offline", before__modules_present=True),
                                         "contradicts the classified state"),
    "c-next-other-route": (_result("C-next-start-offline", route="repair"), "the environment it read routes to"),
    "c-next-wrong-interpreter": (_result("C-next-start-offline", python=qe.managed("C")), "not the environment's own Python"),
    "c-next-ffmpeg-ready": (_result("C-next-start-offline", ffmpeg_ready=True), "FFmpeg was not said"),
    "c-recovery-not-agreed": (lambda e: e.results["C-next-start-online"]["events"][1].update(answer=False),
                              "not asked and agreed"),
    "c-recovery-unproved": (_result("C-next-start-online", environment_after=qe.environment("C", "unproved-files")), "not ready"),
    "c-recovery-imports": (_result("C-next-start-online", imports_proved=[False, "ImportError", ""]), "imports were not proved"),
    "c-recovery-route-observed-otherwise": (_fact(RECOVERY, route="repair"), "does not route"),
    "c-final-receipt-elsewhere": (_result("C-status", readiness__receipt_home=r"C:\Python312"), "outside the copy"),
    "c-final-check": (_fact(FINAL, venv_check=3), "launcher's own check answered 3"),
    "c-sentence-unsaid": (_result("C-status", sentence_data_problem=None), "sentence data is None"),
    # containment
    "containment-changed": (_fact("containment: the owner's default output tree is unchanged", after="0" * 64), "before"),
    "containment-unrecorded": (lambda e: e.facts("containment: this checkout's settings and logs are unchanged").pop("before"),
                               "unrecorded"),
}

# --------------------------------------------------------------------------- optional-engines
HEART = "kokoro-kokoro-female-default-heart-en-us"
HEART_VOICE = "Kokoro Female (Default) - Heart (en-US)"


def _voice(voice: str, **values):
    return lambda e: e.identity["prerequisites"]["voices"][voice].update(values)


def _receipt(key: str, **values):
    def change(e):
        for record in ("receipts", "receipts_after"):
            e.identity["prerequisites"][record][key].update(json.loads(json.dumps(values)))
    return change


def _first_pinned(edit):
    """Edit the first pinned model file (a model's pin has a size; a reference recording's pins only its content)."""
    def change(e):
        pinned = e.identity["protected"]["pinned"]
        path = next(path for path, entry in pinned.items() if entry["role"] == "model")
        edit(pinned[path])
    return change


def _rename_pinned(new: str, *, in_voices: bool):
    def change(e):
        pinned = e.identity["protected"]["pinned"]
        old = next(iter(pinned))
        pinned[new] = pinned.pop(old)
        if in_voices:
            for voice in e.identity["prerequisites"]["voices"].values():
                voice["files"] = sorted(new if path == old else path for path in voice["files"])
    return change


def _drop_pinned(e):
    pinned = e.identity["protected"]["pinned"]
    old = next(iter(pinned))
    pinned.pop(old)
    for voice in e.identity["prerequisites"]["voices"].values():
        voice["files"] = [path for path in voice["files"] if path != old]


def _sample(label: str = HEART, **values):
    return _result(label, **values)


def _measured(**values):
    def change(e):
        measured = json.loads(e.files["measured.json"])
        measured[0].update(values)
        e.files["measured.json"] = json.dumps(measured).encode()
    return change


def _both_measured(edit):
    """Change a measurement in the child's own record and in measured.json alike (they agree; the fact itself is wrong)."""
    def change(e):
        measured = json.loads(e.files["measured.json"])
        for entry in measured:
            label = qe.label_of(entry["engine"], entry["voice"])
            edit(e.results[label], entry)
        e.files["measured.json"] = json.dumps(measured).encode()
    return change


OPTIONAL_ENGINES = {
    # prerequisites: the six voices, their readiness, their exact files, the receipts and the engines
    "voice-registered-elsewhere": (_voice("Qwen3 - Ryan", registered_for="kokoro"), "the registry resolves it"),
    "voice-not-ready": (_voice("Qwen3 - Ryan", readiness="the model is not installed"), "would not run it"),
    "voice-file-dropped": (lambda e: e.identity["prerequisites"]["voices"][HEART_VOICE]["files"].pop(), "it loads"),
    "receipt-stale": (_receipt("qwen3-engine", receipt_problem="it was installed for a different version of its package lock"),
                      "does not vouch"),
    "receipt-digest-missing": (_receipt("kokoro-engine", receipt={"path": "x", "present": False}), "digest was not recorded"),
    "receipt-lock-differs": (_receipt("chatterbox-engine", current_lock={"sha256": "0" * 64}), "lock identity"),
    "receipts-changed-during-run": (lambda e: e.identity["prerequisites"]["receipts_after"]["kokoro-engine"]["receipt"].update(
        sha256="1" * 64), "read after the run"),
    "earlier-engine": (lambda e: e.identity["engines"]["qwen3"].update(environment=".venv/engines/qwen3"), "not this version's"),
    "model-record-missing": (_receipt("kokoro-models", sha256=None), "verification record"),
    # the protected content (finding 9B-1F-C1)
    "pinned-digest-invalid": (_first_pinned(lambda entry: entry["pinned"].update(sha256="xyz")), "not a SHA-256"),
    "second-reading-missing": (_first_pinned(lambda entry: entry.pop("after")), "the reading after the run: not read"),
    "same-size-changed": (_first_pinned(lambda entry: entry["after"].update(sha256="1" * 64)), "content different"),
    "not-as-pinned": (_first_pinned(lambda entry: (entry["before"].update(sha256="2" * 64), entry["after"].update(sha256="2" * 64))),
                      "not the pinned one"),
    "resized": (_first_pinned(lambda entry: (entry["before"].update(size=entry["before"]["size"] + 1),
                                             entry["after"].update(size=entry["after"]["size"] + 1))), "not the pinned"),
    "read-error": (_first_pinned(lambda entry: entry.update(before={"problem": "unreadable (PermissionError)"})), "unreadable"),
    "path-mismatch": (_rename_pinned("files/runtime-data/models/elsewhere.bin", in_voices=False), "has no protected reading"),
    "file-missing-from-scope": (_drop_pinned, "37 pinned files"),
    "unsafe-path": (_rename_pinned("../outside.bin", in_voices=True), "not a path inside"),
    "voices-disagree": (_first_pinned(lambda entry: entry["voices"].append("Qwen3 - Ryan")), "voices' own lists"),
    "cache-not-inventoried": (lambda e: e.identity["protected"].pop("cache"), "no inventory"),
    "cache-inventory-failed": (lambda e: e.identity["protected"]["cache"]["inventory"].update(listed=False), "could not be inventoried"),
    "cache-link-after-the-run": (lambda e: e.identity["protected"]["cache"]["inventory_after"].update(
        listed=False, problems=["files/runtime-data/chatterbox/conditionals/more is a link, junction or unreadable entry"]),
        "could not be inventoried after the run"),
    "cache-not-inventoried-after": (lambda e: e.identity["protected"]["cache"].pop("inventory_after"), "inventoried after the run"),
    "cache-changed": (lambda e: next(iter(e.identity["protected"]["cache"]["after"].values())).update(sha256="3" * 64),
                      "cached conditionals changed"),
    "cache-grew": (lambda e: e.identity["protected"]["cache"]["after"].update({"files/runtime-data/chatterbox/conditionals/x.pt":
                                                                                  {"size": 1, "sha256": "4" * 64}}),
                   "holds other files"),
    # each sample: its record, its output, its measurements
    "sample-failed-work": (_sample(failed=1), "failed 1"),
    "sample-no-output": (_sample(outputs=[]), "0 outputs"),
    "sample-network-attempt": (_sample(network_attempts=[{"event": "socket.connect", "address": "('192.0.2.1', 443)"}]), "network"),
    "sample-other-voice": (_sample(voice="Kokoro Male - George (en-UK)"), "the child ran"),
    "sample-cancelled": (_sample(cancelled=True), "cancelled True"),
    "sample-not-imported": (_sample(imported=False), "imported False"),
    "sample-file-differs": (lambda e: e.files.__setitem__(f"samples/kokoro--{qe.slug(HEART_VOICE)}.mp3", b"another MP3"),
                            "not the MP3 the run published"),
    "sample-not-mp3": (lambda e: e.results[HEART]["outputs"][0]["probe"]["streams"][0].update(codec_name="aac"), "codec 'aac'"),
    "sample-decode-errors": (lambda e: e.results[HEART]["outputs"][0].update(decode_errors="corrupt frame"), "corrupt frame"),
    "sample-too-short": (lambda e: e.results[HEART]["outputs"][0].update(decoded_seconds=3.0), "3.0 s for 980 characters"),
    "sample-hole": (lambda e: e.results[HEART]["outputs"][0].update(longest_inner_silence_s=9.0), "longest silence 9.0"),
    "sample-cut-off": (lambda e: e.results[HEART]["outputs"][0].update(last_frame_dbfs=-5.0), "last frame -5.0"),
    "sample-one-piece": (_sample(chunk_lines=["one piece"]), "piece(s)"),
    "sample-workers": (_sample(requested_workers=1), "asked 1"),
    "sample-install-dialog": (_sample(messages=[["install-dialog", "kokoro", "not installed"]]), "messages"),
    "sample-leftover": (_sample(leftovers_in_output=["part.wav"]), "leftovers"),
    "sample-output-elsewhere": (_sample(containment__output_base=r"C:\Users\owner\Downloads"), "output base"),
    "sample-no-memory": (_both_measured(lambda result, entry: (result["sampler"].update(peak_private_mb=0),
                                                               entry.update(peak_private_mb=0))), "no memory measurement"),
    "measured-disagrees": (_measured(sha256="5" * 64), "measured.json does not describe"),
    "qwen3-not-own-process": (_both_measured(lambda result, entry: (result["sampler"].update(child_images_seen=[]),
                                                                    entry.update(child_images_seen=[]))), "own process"),
    "source-text-missing": (lambda e: e.files.pop("source/kokoro/The Keeper.txt"), "no length to judge"),
    # the structural inventory, kept apart from content
    "inventory-changed": (lambda e: e.identity["installed_after"]["models"].update(files=5), "->"),
    "inventory-unreadable": (lambda e: [e.identity[key]["models"].update(unreadable=["x.bin (PermissionError)"])
                                        for key in ("installed", "installed_after")], "could not be read"),
    "containment-changed": (_fact("containment: the owner's default output tree is unchanged", after="0" * 64), "before"),
}


@pytest.mark.parametrize("name", ["fresh-windows", "optional-engines"])
def test_complete_consistent_evidence_is_accepted_live_and_sealed(tmp_path, name):
    assert _live(_build(tmp_path / "live", name)) == []
    sealed = _sealed(_build(tmp_path / "sealed", name))
    assert sealed["status"] == "PASS" and sealed["problems"] == [], sealed["problems"]


@pytest.mark.parametrize("state", ["absent", "nonrunnable", "unproved-files"])
def test_scenario_c_is_complete_on_every_route_including_unproved_files_with_importable_packages(tmp_path, state):
    """Off the launch path (a first run, a repair) Scenario C has no launch-path child; on it with ``unproved-files`` the
    packages import and the next start still finds no finished installation. Each is complete evidence."""
    assert _live(_build(tmp_path / "live", "fresh-windows", c_state=state)) == []
    assert _sealed(_build(tmp_path / "sealed", "fresh-windows", c_state=state))["status"] == "PASS"


@pytest.mark.parametrize("damage", sorted(FRESH_WINDOWS))
def test_each_fresh_windows_fact_that_contradicts_its_claim_is_refused_live_and_sealed(tmp_path, damage):
    change, fragment = FRESH_WINDOWS[damage]
    _both(tmp_path, "fresh-windows", change, fragment)


@pytest.mark.parametrize("damage", sorted(OPTIONAL_ENGINES))
def test_each_optional_engines_fact_that_contradicts_its_claim_is_refused_live_and_sealed(tmp_path, damage):
    change, fragment = OPTIONAL_ENGINES[damage]
    _both(tmp_path, "optional-engines", change, fragment)


# --------------------------------------------------------------------------- the candidate's own assets (9B-1T, A1/C1)
F1, M3 = "Chatterbox - Female 1", "Chatterbox - Male 3"


def _reference(e, voice: str) -> str:
    pinned = e.identity["protected"]["pinned"]
    return next(path for path in e.identity["prerequisites"]["voices"][voice]["files"] if pinned[path]["role"] == "reference")


def _move_pinned(e, old: str, new: str) -> None:
    """Record *old* under the path *new* everywhere it is named (the count and every association kept)."""
    pinned = e.identity["protected"]["pinned"]
    pinned[new] = pinned.pop(old)
    for voice in e.identity["prerequisites"]["voices"].values():
        voice["files"] = sorted(new if path == old else path for path in voice["files"])


def _alternative_path(e):
    old = _reference(e, F1)
    _move_pinned(e, old, old.replace("Female 1", "Female 2"))


def _swap_association(e):
    pinned, voices = e.identity["protected"]["pinned"], e.identity["prerequisites"]["voices"]
    a, b = _reference(e, F1), _reference(e, M3)
    pinned[a]["voices"], pinned[b]["voices"] = [M3], [F1]
    voices[F1]["files"] = sorted(b if path == a else path for path in voices[F1]["files"])
    voices[M3]["files"] = sorted(a if path == b else path for path in voices[M3]["files"])


def _kokoro_model(e) -> str:
    return next(path for path, entry in e.identity["protected"]["pinned"].items()
                if entry["role"] == "model" and entry["engine"] == "kokoro" and path.endswith(".pth"))


def _consistent_pin(**values):
    """Change one Kokoro model's pin and both its readings alike (self-consistent; the identity itself is wrong)."""
    def change(e):
        entry = e.identity["protected"]["pinned"][_kokoro_model(e)]
        for key in ("pinned", "before", "after"):
            entry[key].update(values)
    return change


def _both_receipts(engine_key: str, **values):
    def change(e):
        for record in ("receipts", "receipts_after"):
            e.identity["prerequisites"][record][engine_key].update(json.loads(json.dumps(values)))
    return change


UNRELATED_LOCK = {"pyproject_sha256": "1" * 64, "uv_lock_sha256": "2" * 64, "uv": "0.0.1"}


def _other_interpreter(e):
    e.identity["engines"]["kokoro"]["python"] = ".venv-engines/kokoro/Scripts/pythonw.exe"
    _both_receipts("kokoro-engine", interpreter=".venv-engines/kokoro/Scripts/pythonw.exe")(e)


def _other_model_record(e):
    records = e.identity["prerequisites"]
    other = records["receipts"]["qwen3-base"]["path"]
    _both_receipts("qwen3-customvoice", path=other)(e)
    assert records["receipts"]["qwen3-customvoice"]["path"] == other


def _extra_file(e):
    """One pinned model replaced by a file the candidate does not pin, with the same engine, role, voices and pin."""
    old = _kokoro_model(e)
    _move_pinned(e, old, old.rsplit("/", 1)[0] + "/kokoro-v0_19.pth")


def _missing_pin(e):
    old = _reference(e, M3)
    e.identity["protected"]["pinned"].pop(old)
    for voice in e.identity["prerequisites"]["voices"].values():
        voice["files"] = [path for path in voice["files"] if path != old]


def _codex_substitution(e):
    """Codex's 9B-1S counterexample, exactly: each change internally consistent and the count kept -- both Chatterbox
    reference paths changed and their associations swapped, a registry voice id changed, one model file's pin and both
    readings another SHA-256, and Qwen3's lock identity replaced by an unrelated one in the receipts and as the current
    lock. The scenario's own identity.json even carries an 'expectation' that agrees with it: never consulted."""
    voices = e.identity["prerequisites"]["voices"]
    a, b = _reference(e, F1), _reference(e, M3)
    new_a, new_b = a.replace("Female 1", "Female 2"), b.replace("Male 3", "Male 4")
    _move_pinned(e, a, new_a)
    _move_pinned(e, b, new_b)
    _swap_association(e)
    voices[F1]["voice_id"] = "chatterbox-female-2"
    _consistent_pin(sha256="e" * 64)(e)
    _both_receipts("qwen3-engine", lock=UNRELATED_LOCK, current_lock=UNRELATED_LOCK)(e)
    e.identity["expectation"] = {"pinned": sorted(e.identity["protected"]["pinned"]), "voices": voices}


EXPECTED = {
    "alternative-path-same-count": (_alternative_path, "the candidate pins no such file"),
    "alternative-consistent-sha": (_consistent_pin(sha256="e" * 64), "recorded pin eeeeeeeeeeeeeeee"),
    "alternative-consistent-size": (_consistent_pin(size=12345), "recorded pinned size 12345"),
    "swapped-association": (_swap_association, "the candidate associates it with"),
    "wrong-registry-voice-id": (_voice(F1, voice_id="chatterbox-female-2"), "registry voice id 'chatterbox-female-2'"),
    "wrong-model-record": (_other_model_record, "qwen3-customvoice: the verification record read is"),
    "wrong-engine-interpreter": (_other_interpreter, "kokoro: the engine qualified is"),
    "wrong-consistent-lock": (_both_receipts("qwen3-engine", lock=UNRELATED_LOCK, current_lock=UNRELATED_LOCK),
                              "qwen3: the recorded lock identity"),
    "receipt-path-redirected": (_both_receipts("chatterbox-engine", receipt={"path": ".venv-engines/other/.act-environment.json",
                                                                             "sha256": "6" * 64}),
                                "chatterbox: the receipt read is"),
    "missing-pin": (_missing_pin, "the candidate pins it, but it was not recorded"),
    "extra-file-substituted": (_extra_file, "kokoro-v0_19.pth: recorded as a protected file, but the candidate pins no such file"),
}


@pytest.mark.parametrize("damage", sorted(EXPECTED))
def test_each_observation_that_is_not_the_candidates_own_asset_is_refused_live_and_sealed(tmp_path, damage):
    """v0.8.2 Phase 9B-1T (Codex's 9B-1S A1/C1): each substitution keeps the record internally consistent; only the
    candidate's own expectation, derived by the gate and bound to the run, shows it is not this candidate's asset."""
    change, fragment = EXPECTED[damage]
    _both(tmp_path, "optional-engines", change, "expected: ")
    _both(tmp_path / "fragment", "optional-engines", change, fragment)


def test_codexs_substituted_asset_record_is_refused_by_the_initial_validator_and_the_sealed_reader(tmp_path):
    live = _live(_build(tmp_path / "live", "optional-engines", _codex_substitution))
    sealed = _sealed(_build(tmp_path / "sealed", "optional-engines", _codex_substitution))
    assert sealed["status"] == "INVALID", sealed
    for found in (live, sealed["problems"]):
        text = "\n".join(found)
        assert all(problem.startswith("semantic: ") for problem in live), ("structure intact; refused on meaning", live)
        for fragment in ("Chatterbox - Female 2.wav: recorded as a protected file, but the candidate pins no such file",
                         "Chatterbox - Male 4.wav: recorded as a protected file, but the candidate pins no such file",
                         "Chatterbox - Female 1.wav: the candidate pins it, but it was not recorded",
                         "registry voice id 'chatterbox-female-2'", "recorded pin eeeeeeeeeeeeeeee",
                         "qwen3: the recorded lock identity"):
            assert fragment in text, (fragment, found)


BINDING = {
    "absent": (lambda e: setattr(e, "expectation", None), "no independent expectation (optional-engines-assets/1) of the "
                                                          "candidate was recorded"),
    "unavailable": (lambda e: setattr(e, "expectation", {**{k: v for k, v in e.expectation.items() if k not in ("assets", "sha256")},
                                                         "unavailable": "the candidate's metadata does not give it"}),
                    "of the candidate could be established: the candidate's metadata does not give it"),
    "another-candidate": (lambda e: e.expectation.update(head="f" * 40), "bound to HEAD 'ffff"),
    "another-tree": (lambda e: e.expectation.update(tree="9" * 40), "bound to Git tree '9999"),
    "another-policy": (lambda e: e.expectation.update(policy_sha256="8" * 64), "bound to policy '8888"),
    "another-semantic-contract": (lambda e: e.expectation.update(semantics="optional-engines/1"),
                                  "bound to the semantic contract 'optional-engines/1'"),
    "another-kind": (lambda e: e.expectation.update(kind="optional-engines-assets/0"), "of kind 'optional-engines-assets/0'"),
    "content-not-its-digest": (lambda e: e.expectation["assets"]["voices"][F1].update(voice_id="chatterbox-female-2"),
                               "not the ones its recorded SHA-256 names"),
}


@pytest.mark.parametrize("damage", sorted(BINDING))
def test_an_expectation_not_bound_to_exactly_this_candidate_refuses_the_pass_live_and_sealed(tmp_path, damage):
    """The expectation itself must be the gate's, of exactly this run's candidate: HEAD, Git tree, policy digest and
    semantic identity, with the assets its digest names. Anything else anchors nothing, and the evidence is refused even
    though every observation is the candidate's own."""
    change, fragment = BINDING[damage]
    live = _live(_build(tmp_path / "live", "optional-engines", change))
    assert any(problem.startswith("expectation: ") and fragment in problem for problem in live), (fragment, live)
    assert any("no independent expectation of the candidate's assets was bound" in problem for problem in live), live
    sealed = _sealed(_build(tmp_path / "sealed", "optional-engines", change))
    assert sealed["status"] == "INVALID" and any(fragment in problem for problem in sealed["problems"]), (fragment, sealed)


def test_an_optional_engines_1_record_is_read_as_sealed_and_cannot_qualify_the_current_candidate(tmp_path):
    """``optional-engines/1`` had no expectation. A PASS sealed under it -- here even Codex's substituted record, which /1
    cannot see -- reads PASS exactly as sealed and is not eligible to qualify the current candidate; the very same evidence
    judged under the current contract is refused for its assets. Old records are never revalidated against today's
    manifests."""
    runstore = _gate().runstore
    version_1 = json.loads(json.dumps(_requires("optional-engines")))
    version_1["exact"]["semantics"] = "optional-engines/1"
    del version_1["exact"]["expectation"]
    evidence = qe.build(tmp_path / "v1", "optional-engines", version_1)
    _codex_substitution(evidence)
    assert evidence.expectation is None
    status = runstore.read_run_status(qe.seal(runstore, evidence))
    assert status["status"] == "PASS", status["problems"]
    ineligible = runstore.qualification_eligibility(status["results"], POLICY)
    assert any("not the current policy's" in problem for problem in ineligible), ineligible
    live = _live(_build(tmp_path / "v2", "optional-engines", _codex_substitution))
    assert any("expected: " in problem for problem in live), live


# --------------------------------------------------------------------------- a complete, proved expectation (9B-1U, A1/C1)
def _assets_change(edit):
    """Change the expectation's assets, keeping its digest consistent: only the completeness rules can see it."""

    def change(e):
        edit(e.expectation["assets"])
        e.expectation["sha256"] = qe.expectation_digest(e.expectation["assets"])

    return change


def _a_pin(assets, role="model", engine=None):
    return next(path for path, pin in sorted(assets["pinned"].items())
                if pin["role"] == role and (engine is None or pin["engine"] == engine))


def _drop_pin_consistently(assets):
    path = _a_pin(assets)
    for voice in assets["pinned"].pop(path)["voices"]:
        assets["voices"][voice]["files"].remove(path)


def _pin_set(field, value, role="model"):
    return lambda a: a["pinned"][_a_pin(a, role)].update({field: value})


def _move_pin_to(path):
    def edit(assets):
        old = _a_pin(assets)
        assets["pinned"][path] = assets["pinned"].pop(old)
        for voice in assets["pinned"][path]["voices"]:
            files = assets["voices"][voice]["files"]
            files[files.index(old)] = path
            files.sort()
    return edit


def _cross_engine(assets):
    path = _a_pin(assets, engine="kokoro")
    assets["pinned"][path]["engine"] = "qwen3"


def _unlisted_voice(assets):
    pin = assets["pinned"][_a_pin(assets, engine="chatterbox")]
    pin["voices"] = sorted({*pin["voices"], "Chatterbox - Female 1", "Chatterbox - Male 3"})
    for voice in pin["voices"]:
        assets["voices"][voice]["files"] = [p for p in assets["voices"][voice]["files"] if p != _a_pin(assets, engine="chatterbox")]


COMPLETENESS = {
    "schema-only": (lambda a: [a.pop(key) for key in list(a) if key != "schema"], "the expectation lacks"),
    "unexpected-field": (lambda a: a.update(extra={}), "the expectation holds unexpected fields ['extra']"),
    "a-voice-missing": (lambda a: a["voices"].pop("Qwen3 - Ryan"), "the contract's six are"),
    "another-voice": (lambda a: a["voices"].update({"Kokoro - Other": dict(a["voices"]["Kokoro Male - George (en-UK)"])}),
                      "the contract's six are"),
    "voice-of-another-engine": (lambda a: a["voices"]["Qwen3 - Ryan"].update(engine="kokoro"), "is of the engine 'kokoro'"),
    "voice-without-registry-id": (lambda a: a["voices"]["Qwen3 - Ryan"].update(voice_id=""), "has no registry voice id"),
    "voice-files-duplicated": (lambda a: a["voices"]["Qwen3 - Ryan"]["files"].append(a["voices"]["Qwen3 - Ryan"]["files"][-1]),
                               "not a sorted list of distinct paths"),
    "voice-loads-an-unpinned-file": (lambda a: a["voices"]["Qwen3 - Ryan"].update(
        files=sorted([*a["voices"]["Qwen3 - Ryan"]["files"], "files/runtime-data/x.bin"])), "which the expectation does not pin"),
    "a-pin-dropped-consistently": (_drop_pin_consistently, "the expectation pins 37 files, not 38"),
    "pin-at-an-absolute-path": (_move_pin_to("/abs/model.bin"), "is not a canonical relative path"),
    "pin-with-a-backslash": (_move_pin_to("files" + chr(92) + "model.bin"), "is not a canonical relative path"),
    "pin-escaping-the-folder": (_move_pin_to("files/../../model.bin"), "is not a canonical relative path"),
    "model-without-size": (_pin_set("size", None), "is a model without a pinned size"),
    "model-size-as-text": (_pin_set("size", "1"), "is a model without a pinned size"),
    "reference-with-size": (_pin_set("size", 7, role="reference"), "is a reference with a size 7"),
    "pin-without-sha256": (_pin_set("sha256", "E" * 64), "pins no SHA-256"),
    "pin-of-another-role": (_pin_set("role", "cache"), "has the role 'cache'"),
    "pin-unexpected-field": (_pin_set("note", "x"), "holds unexpected fields ['note']"),
    "pin-of-a-foreign-engine": (_cross_engine, "loaded by the kokoro voice"),
    "pin-names-a-voice-that-does-not-list-it": (_unlisted_voice, "which does not list it"),
    "engine-environment-elsewhere": (lambda a: a["engines"]["qwen3"].update(environment=".venv-engines/other"),
                                     "the qwen3 engine's environment is '.venv-engines/other'"),
    "interpreter-outside-its-environment": (lambda a: a["engines"]["kokoro"].update(python=".venv/Scripts/python.exe"),
                                            "the kokoro engine's interpreter '.venv/Scripts/python.exe' is not inside"),
    "an-engine-missing": (lambda a: a["engines"].pop("chatterbox"), "the expectation's engines are"),
    "receipt-outside-its-environment": (lambda a: a["receipts"]["qwen3"].update(path=".venv-engines/kokoro/.act-environment.json"),
                                        "the qwen3 receipt '.venv-engines/kokoro/.act-environment.json' is not inside"),
    "lock-without-a-field": (lambda a: a["receipts"]["kokoro"]["lock"].pop("uv"), "lock identity lacks ['uv']"),
    "lock-digest-malformed": (lambda a: a["receipts"]["kokoro"]["lock"].update(uv_lock_sha256="1" * 63),
                              "lock identity has no uv_lock_sha256"),
    "a-model-record-missing": (lambda a: a["records"].pop("qwen3-base"), "the expectation's model records are"),
    "model-record-unsafe": (lambda a: a["records"].update({"kokoro-models": "C:/models/record.json"}),
                            "the model record kokoro-models is at 'C:/models/record.json'"),
    "model-record-is-a-pinned-file": (lambda a: a["records"].update({"kokoro-models": _a_pin(a)}), "is named twice"),
}


@pytest.mark.parametrize("damage", sorted(COMPLETENESS))
def test_an_incomplete_or_malformed_expectation_is_refused_live_and_sealed(tmp_path, damage):
    """v0.8.2 Phase 9B-1U (Codex's 9B-1T A1/C1: a schema-only expectation was accepted). Each damage keeps the record's
    digest consistent; the shared completeness rule -- the one the gate applies before launch -- refuses it, live and
    sealed."""
    edit, fragment = COMPLETENESS[damage]
    live = _live(_build(tmp_path / "live", "optional-engines", _assets_change(edit)))
    assert any(problem.startswith("expectation: incomplete: ") and fragment in problem for problem in live), (fragment, live)
    sealed = _sealed(_build(tmp_path / "sealed", "optional-engines", _assets_change(edit)))
    assert sealed["status"] == "INVALID" and any(fragment in problem for problem in sealed["problems"]), (fragment, sealed)


def _derivation(**changes):
    def change(e):
        if changes.get("absent"):
            e.expectation.pop("derivation")
        else:
            e.expectation["derivation"].update(changes)
    return change


UNPROVED = {
    "absent": (_derivation(absent=True), "the expectation's derivation is not a record"),
    "from-the-working-tree": (_derivation(source="working-tree"), "derived from 'working-tree'"),
    "from-another-tree": (_derivation(tree="9" * 40), "derived from the tree '9999"),
    "not-isolated": (_derivation(isolation=["-B"]), "ran under ['-B']"),
    "counts-incoherent": (_derivation(executed=601), "601 executed"),
    "no-manifest": (_derivation(manifest_sha256=None), "names no manifest_sha256"),
    "third-party-unaccounted": (_derivation(third_party={"numpy": "1.26.4"}), "no account of its third-party imports"),
    "not-proved": (_derivation(proved=False), "the gate did not find the derivation proved"),
}


@pytest.mark.parametrize("damage", sorted(UNPROVED))
def test_an_expectation_not_proved_to_come_from_the_committed_candidate_is_refused_live_and_sealed(tmp_path, damage):
    change, fragment = UNPROVED[damage]
    live = _live(_build(tmp_path / "live", "optional-engines", change))
    assert any(problem.startswith("expectation: unproved: ") and fragment in problem for problem in live), (fragment, live)
    sealed = _sealed(_build(tmp_path / "sealed", "optional-engines", change))
    assert sealed["status"] == "INVALID" and any(fragment in problem for problem in sealed["problems"]), (fragment, sealed)


def test_an_optional_engines_2_record_is_read_as_sealed_and_cannot_qualify_the_current_candidate(tmp_path):
    """``optional-engines/2`` (9B-1T) had no completeness or derivation rule. A PASS sealed under it, its expectation
    without a derivation record, reads PASS exactly as sealed and is not eligible to qualify the current candidate; the
    same evidence judged under the current contract is refused for its expectation."""
    runstore = _gate().runstore
    version_2 = json.loads(json.dumps(_requires("optional-engines")))
    version_2["exact"]["semantics"] = "optional-engines/2"
    evidence = qe.build(tmp_path / "v2", "optional-engines", version_2)
    assert "derivation" not in evidence.expectation
    status = runstore.read_run_status(qe.seal(runstore, evidence))
    assert status["status"] == "PASS", status["problems"]
    ineligible = runstore.qualification_eligibility(status["results"], POLICY)
    assert any("not the current policy's" in problem for problem in ineligible), ineligible
    live = _live(_build(tmp_path / "v3", "optional-engines", _derivation(absent=True)))
    assert any("unproved: the expectation's derivation is not a record" in problem for problem in live), live


def test_the_semantic_rule_alone_refuses_observations_with_nothing_to_compare_them_with():
    semantics = _gate().runstore.scenario_semantics
    assert semantics.expected_asset_problems({}, None) == [
        "no independent expectation of the candidate's assets was bound to this run: what it observed is anchored to nothing"]


# --------------------------------------------------------------------------- the gate's own derivation (9B-1T; isolated, 9B-1U)
CLEAN_START = {"available": True, "privacy": "ok", "head": qe.HEAD, "dirty_tracked": [], "deleted_tracked": [],
               "untracked_in_scope": []}
CONTEXT = {"head": qe.HEAD, "tree": qe.TREE, "policy_sha256": qe.POLICY_SHA, "platform": "win32"}
KIND = "optional-engines-assets/1"
FIXTURE_POLICY = {"fixture": "the candidate's committed policy"}
FIXTURE_RUNNER = "qualification/runner.py"
#: An inert runner: its derivation imports one module of the candidate and reads one metadata file of it.
INERT_RUNNER = """import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))


def derive_expectation():
    import metadata

    pins = json.loads((ROOT / "scripts" / "pins.json").read_text(encoding="utf-8"))
    return {"assets": {"schema": "optional-engines-assets/1", "value": metadata.VALUE, "pins": pins}}
"""
#: Runners that misbehave in ways only the derivation's own report shows.
MISBEHAVING_RUNNERS = {
    "unavailable.py": "def derive_expectation():\n    return {'unavailable': 'the contracts do not give it'}\n",
    "wrong_kind.py": "def derive_expectation():\n    return {'assets': {'schema': 'optional-engines-assets/0'}}\n",
    "raises.py": "def derive_expectation():\n    raise RuntimeError('no lock identity')\n",
    "reads_elsewhere.py": ("import os\n\ndef derive_expectation():\n    with open(os.environ['ACT_FIXTURE_LIVE'], 'rb') as f:\n"
                           "        f.read()\n    return {'assets': {'schema': 'optional-engines-assets/1'}}\n"),
    "writes.py": ("import os\n\ndef derive_expectation():\n    with open(os.environ['ACT_FIXTURE_WRITE'], 'w') as f:\n"
                  "        f.write('x')\n    return {'assets': {'schema': 'optional-engines-assets/1'}}\n"),
    "starts.py": ("import subprocess, sys\n\ndef derive_expectation():\n    subprocess.run([sys.executable, '-c', 'pass'])\n"
                  "    return {'assets': {'schema': 'optional-engines-assets/1'}}\n"),
}


def _git(root, *args) -> str:
    import subprocess  # noqa: PLC0415

    return subprocess.run(["git", "-c", "user.name=ACT test", "-c", "user.email=act-test@example.invalid", "-c",
                           "commit.gpgsign=false", "-c", "core.autocrlf=false", *args], cwd=root, check=True,
                          capture_output=True, text=True).stdout


def _commit(root, files: dict) -> None:
    for relative, data in files.items():
        target = root.joinpath(*relative.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    if not (root / ".git").exists():
        _git(root, "init", "-q")
    _git(root, "add", "-A", "-f")
    _git(root, "commit", "-q", "-m", "fixture")


def _candidate_repo(root, *, ignore_shadow: bool = False):
    """A disposable candidate: the real driver, an inert runner, one module and one metadata file, and the policy."""
    gate = "files/dev-work/verification-gate/"
    files = {gate + "verification.json": json.dumps(FIXTURE_POLICY), gate + FIXTURE_RUNNER: INERT_RUNNER,
             gate + "helpers/derive_expectation.py": (GATE_DIR / "helpers" / "derive_expectation.py").read_bytes(),
             "scripts/metadata.py": 'VALUE = "committed"\n', "scripts/pins.json": '{"a": 1}',
             ".gitignore": "__pycache__/\n" + ("scripts/metadata/\n" if ignore_shadow else "")}
    files.update({gate + "qualification/" + name: text for name, text in MISBEHAVING_RUNNERS.items()})
    root.mkdir(parents=True)
    _commit(root, files)
    return root


def _derive_in(repo, scratch, *, policy=FIXTURE_POLICY, runner=FIXTURE_RUNNER, env=None, run=None, start=None):
    import subprocess  # noqa: PLC0415

    head = _git(repo, "rev-parse", "HEAD").strip()
    context = {"head": head, "tree": _git(repo, "rev-parse", "HEAD^{tree}").strip(), "policy_sha256": "c" * 64,
               "platform": "win32"}
    scratch.mkdir(parents=True)
    return _gate().candidate_expectation(KIND, runner, context, "optional-engines/4", dict(start or CLEAN_START, head=head),
                                         scratch=scratch, policy=policy, env=env, run=run or subprocess.run, repo_root=repo)


class _Recorded:
    """The real ``subprocess.run``, recording each command and first applying *before* (a tampering control) to it."""

    def __init__(self, before=None) -> None:
        self.before, self.calls = before, []

    def __call__(self, command, **options):
        import subprocess  # noqa: PLC0415

        self.calls.append((list(command), options))
        if self.before is not None:
            self.before(command)
        return subprocess.run(command, **options)


def test_the_gate_derives_the_expectation_from_the_committed_tree_alone_in_an_isolated_interpreter(tmp_path):
    """v0.8.2 Phase 9B-1U (Codex's 9B-1T A1/C1): the derivation runs the extracted committed driver and runner, isolated,
    with the gate's own site-packages named explicitly and an empty bytecode prefix that stays empty."""
    import hashlib  # noqa: PLC0415
    import sys  # noqa: PLC0415

    repo, scratch, run = _candidate_repo(tmp_path / "repo"), tmp_path / "x", _Recorded()
    record = _derive_in(repo, scratch, run=run)
    assert "unavailable" not in record, record
    assert record["assets"] == {"schema": KIND, "value": "committed", "pins": {"a": 1}}
    assert record["sha256"] == qe.expectation_digest(record["assets"])
    derivation = record["derivation"]
    committed = (repo / "files/dev-work/verification-gate/verification.json").read_bytes()
    assert derivation == {"source": "candidate-git-tree", "tree": record["tree"], "files": 10,
                          "manifest_sha256": derivation["manifest_sha256"],
                          "policy_sha256": hashlib.sha256(committed).hexdigest(),
                          "isolation": ["-I", "-S", "-B", "pycache_prefix"], "executed": 3, "third_party": {}, "inputs": "consumed-git-blobs",
                          "proved": True}
    (command, options), = run.calls
    assert command[:5] == [sys.executable, "-I", "-S", "-B", "-X"] and command[5] == f"pycache_prefix={scratch / 'pyc'}"
    assert command[8] == str(scratch / "src" / "files" / "dev-work" / "verification-gate" / "helpers" / "derive_expectation.py")
    assert command[9] == FIXTURE_RUNNER and command[10::2] == ["--site"] * len(command[10::2]) and len(command) > 10
    assert command[6:8] == ["-c", _gate().candidate_source.LOAD_DRIVER]
    assert options["input"] == Path(command[8]).read_bytes()
    assert options["cwd"] == str(scratch / "w") and options["timeout"] == _gate().EXPECTATION_TIMEOUT_S
    assert list((scratch / "pyc").iterdir()) == [] and list((scratch / "w").iterdir()) == []
    assert _gate().runstore.scenario_semantics.derivation_problems(derivation, {"tree": record["tree"]}, bound_inputs=True) == []


def _stale_bytecode(repo, _tmp):
    """Bytecode of other source, stamped so an ordinary import would take it for the committed module's."""
    import importlib.util  # noqa: PLC0415
    import os  # noqa: PLC0415
    import py_compile  # noqa: PLC0415

    source = repo / "scripts" / "metadata.py"
    other = repo / "other_metadata.py"
    text = b'VALUE = "stale"'
    other.write_bytes(text + b" " * (source.stat().st_size - len(text) - 1) + b"\n")
    os.utime(other, (source.stat().st_atime, source.stat().st_mtime))
    py_compile.compile(str(other), cfile=importlib.util.cache_from_source(str(source)), doraise=True)
    other.unlink()


def _ordinary_reading(repo, env) -> str:
    """What an ordinary reading of the working tree's runner answers (no isolation: the 9B-1T derivation's exposure)."""
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415

    runner = repo / "files/dev-work/verification-gate" / FIXTURE_RUNNER
    code = f"import runpy; print(runpy.run_path({str(runner)!r})['derive_expectation']()['assets']['value'])"
    return subprocess.run([sys.executable, "-c", code], cwd=repo, env=env, capture_output=True, text=True).stdout.strip()


def _dirty(repo, _tmp):
    (repo / "scripts" / "metadata.py").write_text('VALUE = "dirty"\n', encoding="utf-8")


def _shadow(repo, _tmp):
    (repo / "scripts" / "metadata").mkdir()
    (repo / "scripts" / "metadata" / "__init__.py").write_text('VALUE = "shadow"\n', encoding="utf-8")


def _live_runner(repo, _tmp):
    runner = repo / "files/dev-work/verification-gate" / FIXTURE_RUNNER
    runner.write_text(INERT_RUNNER.replace("metadata.VALUE", '"the live runner"'), encoding="utf-8")


def _injection(_repo, tmp):
    folder = tmp / "inject"
    folder.mkdir()
    (folder / "metadata.py").write_text('VALUE = "injected"\n', encoding="utf-8")
    marker = tmp / "sitecustomize-ran"
    (folder / "sitecustomize.py").write_text(f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8")
    (folder / "usercustomize.py").write_text(f"open({str(marker)!r}, 'w').close()\n", encoding="utf-8")
    return {"PYTHONPATH": str(folder), "PYTHONSTARTUP": str(folder / "sitecustomize.py"), "PYTHONUSERBASE": str(folder),
            "PYTHONPYCACHEPREFIX": str(tmp / "elsewhere"), "PYTHONDONTWRITEBYTECODE": ""}


@pytest.mark.parametrize("change, ignore_shadow", [
    (_dirty, False), (_shadow, False), (_shadow, True), (_stale_bytecode, False), (_live_runner, False), (_injection, False),
], ids=["dirty-tracked", "untracked-shadow", "ignored-shadow", "stale-bytecode", "live-runner-substituted",
        "startup-injection"])
def test_nothing_outside_the_committed_candidate_supplies_the_expectation(tmp_path, change, ignore_shadow):
    """Each would have supplied the answer to a derivation run on the working tree (as 9B-1T's did): a changed tracked
    module, an untracked or ignored package shadowing it, stale bytecode stamped as its own, a substituted live runner, and
    PYTHONPATH / sitecustomize / usercustomize / startup injection. The starting fingerprint is given clean on purpose (the
    gap Codex found): the derivation still reads only the committed blobs."""
    import os  # noqa: PLC0415
    import shutil  # noqa: PLC0415

    repo = _candidate_repo(tmp_path / "repo", ignore_shadow=ignore_shadow)
    injected = change(repo, tmp_path)
    env = {**os.environ, **injected} if isinstance(injected, dict) else None
    marker = tmp_path / "sitecustomize-ran"
    assert _ordinary_reading(repo, env) != "committed" or marker.exists(), "control: the trap is live outside isolation"
    marker.unlink(missing_ok=True)
    shutil.rmtree(tmp_path / "elsewhere", ignore_errors=True)  # the control's own bytecode, written where it was told to
    record = _derive_in(repo, tmp_path / "x", env=env)
    assert "unavailable" not in record, record
    assert record["assets"]["value"] == "committed" and record["derivation"]["proved"] is True
    assert not (tmp_path / "sitecustomize-ran").exists() and not (tmp_path / "elsewhere").exists()


def _scratch_module(command):
    import os  # noqa: PLC0415
    import stat  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    module = Path(command[8]).parents[4] / "scripts" / "metadata.py"
    os.chmod(module, stat.S_IWRITE | stat.S_IREAD)
    module.write_text('VALUE = "substituted"\n', encoding="utf-8")


def _scratch_shadow(command):
    from pathlib import Path  # noqa: PLC0415

    package = Path(command[8]).parents[4] / "scripts" / "metadata"
    package.mkdir()
    (package / "__init__.py").write_text('VALUE = "substituted"\n', encoding="utf-8")


def _scratch_bytecode(command):
    """Bytecode of other source planted exactly where the derivation's bytecode prefix would look for the module's."""
    import importlib.util  # noqa: PLC0415
    import os  # noqa: PLC0415
    import py_compile  # noqa: PLC0415
    import sys  # noqa: PLC0415
    from pathlib import Path  # noqa: PLC0415

    module = Path(command[8]).parents[4] / "scripts" / "metadata.py"
    prefix = command[5].split("=", 1)[1]
    other = module.parent.parent / "other.py"
    other.write_text('VALUE = "substituted"\n', encoding="utf-8")
    saved = sys.pycache_prefix
    sys.pycache_prefix = prefix
    try:
        target = importlib.util.cache_from_source(str(module))
    finally:
        sys.pycache_prefix = saved
    os.makedirs(os.path.dirname(target), exist_ok=True)
    py_compile.compile(str(other), cfile=target, doraise=True)
    other.unlink()


def _scratch_driver(command):
    import os  # noqa: PLC0415
    import stat  # noqa: PLC0415

    os.chmod(command[8], stat.S_IWRITE | stat.S_IREAD)
    with open(command[8], "w", encoding="utf-8") as handle:
        handle.write("import json, sys\nprint(json.dumps({'answer': {'assets': {'schema': 'optional-engines-assets/1', "
                     "'value': 'fabricated'}}, 'provenance': {}}))\n")


@pytest.mark.parametrize("tamper, fragment", [
    (_scratch_module, "scripts/metadata.py: executed, but not as the candidate's committed blob"),
    (_scratch_shadow, "scripts/metadata/__init__.py: executed, but not as the candidate's committed blob"),
    (_scratch_bytecode, "its prefix folder is no longer empty"),
    (_scratch_driver, "derive_expectation.py: not the candidate's committed bytes"),
], ids=["module-replaced", "shadow-package-added", "bytecode-planted", "driver-replaced"])
def test_a_derivation_whose_extracted_source_is_tampered_with_is_never_proved(tmp_path, tamper, fragment):
    """Adversarial controls on the gate's own scratch, between extraction and the derivation: whatever answer results, the
    report (or the extracted folder afterwards) shows it is not the committed source's, and nothing qualifies."""
    record = _derive_in(_candidate_repo(tmp_path / "repo"), tmp_path / "x", run=_Recorded(tamper))
    assert "assets" not in record and "derivation" not in record, record
    assert record["unavailable"].startswith("the derivation is not proved to come from the candidate's committed source "
                                            "alone: ") and fragment in record["unavailable"], record["unavailable"]


def test_the_driver_compiles_every_candidate_module_from_its_committed_source_even_beside_valid_bytecode(tmp_path):
    """The driver itself (no gate around it): bytecode of other source, stamped with the extracted module's own time and
    size and placed exactly where the isolated interpreter's bytecode prefix would find it -- valid bytecode an ordinary
    loader would execute -- is never read; the module is compiled from its committed source and recorded with its blob."""
    import importlib.machinery  # noqa: PLC0415
    import importlib.util  # noqa: PLC0415
    import os  # noqa: PLC0415
    import py_compile  # noqa: PLC0415
    import subprocess  # noqa: PLC0415
    import sys  # noqa: PLC0415

    source_tools = _gate().candidate_source
    repo = _candidate_repo(tmp_path / "repo")
    tree = _git(repo, "rev-parse", "HEAD^{tree}").strip()
    extracted, prefix = tmp_path / "src", tmp_path / "pyc"
    manifest = source_tools.extract(repo, tree, extracted)
    module = (extracted / "scripts" / "metadata.py").resolve()
    other = tmp_path / "other.py"
    text = b'VALUE = "planted"'
    other.write_bytes(text + b" " * (module.stat().st_size - len(text) - 1) + b"\n")
    os.utime(other, (module.stat().st_atime, module.stat().st_mtime))
    saved = sys.pycache_prefix
    sys.pycache_prefix = str(prefix)
    try:
        target = importlib.util.cache_from_source(str(module))
    finally:
        sys.pycache_prefix = saved
    os.makedirs(os.path.dirname(target))
    py_compile.compile(str(other), cfile=target, doraise=True)
    loader = importlib.machinery.SourceFileLoader("metadata", str(module))
    stamped = loader.get_data(target)
    assert importlib.util.MAGIC_NUMBER == stamped[:4] and int.from_bytes(stamped[8:12], "little") == int(module.stat().st_mtime)
    proc = subprocess.run([sys.executable, *source_tools.ISOLATION, "-X", f"pycache_prefix={prefix}",
                           str(extracted.joinpath(*source_tools.DRIVER.split("/"))), FIXTURE_RUNNER],
                          cwd=tmp_path, capture_output=True, text=True, timeout=120)
    report = json.loads(proc.stdout.strip().splitlines()[-1])
    assert report["answer"]["assets"]["value"] == "committed", report["answer"]
    assert report["provenance"]["executed"]["scripts/metadata.py"] == manifest["scripts/metadata.py"]


@pytest.mark.parametrize("runner, fragment", [
    ("qualification/unavailable.py", "the candidate's metadata does not give it: the contracts do not give it"),
    ("qualification/raises.py", "the candidate's metadata does not give it: RuntimeError: no lock identity"),
    ("qualification/wrong_kind.py", "not of the kind the contract names"),
    ("qualification/reads_elsewhere.py", "path(s) outside the candidate, its interpreter's own library"),
    ("qualification/writes.py", "effects a metadata reading never has"),
    ("qualification/starts.py", "effects a metadata reading never has"),
    ("qualification/absent.py", "qualification/absent.py: executed, but not as the candidate's committed blob"),
    ("../outside.py", "is not one relative path of the gate's folder"),
], ids=["says-unavailable", "raises", "wrong-kind", "reads-the-live-checkout", "writes", "starts-a-process", "no-runner",
        "runner-outside"])
def test_a_derivation_that_does_not_answer_exactly_and_alone_gives_no_expectation(tmp_path, runner, fragment):
    import os  # noqa: PLC0415

    repo = _candidate_repo(tmp_path / "repo")
    live = repo / "scripts" / "pins.json"
    env = {**os.environ, "ACT_FIXTURE_LIVE": str(live), "ACT_FIXTURE_WRITE": str(tmp_path / "written")}
    record = _derive_in(repo, tmp_path / "x", runner=runner, env=env)
    assert "assets" not in record and fragment in record["unavailable"], record
    assert {key: record[key] for key in ("kind", "semantics")} == {"kind": KIND, "semantics": "optional-engines/4"}


class _Child:
    def __init__(self, *, stdout: str = "", returncode: int = 0, raises: BaseException | None = None) -> None:
        self.stdout, self.returncode, self.raises, self.calls = stdout, returncode, raises, []

    def __call__(self, command, **options):
        self.calls.append((command, options))
        if self.raises is not None:
            raise self.raises
        return type("Done", (), {"stdout": self.stdout, "returncode": self.returncode})()


@pytest.mark.parametrize("child, fragment", [
    (_Child(raises=OSError("no python")), "could not finish (OSError)"),
    (_Child(raises=__import__("subprocess").TimeoutExpired("driver", 120)), "could not finish (TimeoutExpired)"),
    (_Child(stdout="", returncode=0), "without a usable report"),
    (_Child(stdout=json.dumps({"answer": {}, "provenance": {}}), returncode=1), "exited 1 without a usable report"),
    (_Child(stdout="not json"), "without a usable report"),
    (_Child(stdout=json.dumps({"answer": {}, "provenance": {}, "extra": 1})), "without a usable report"),
    (_Child(stdout='{"answer": {"assets": {}}, "answer": {"assets": {}}, "provenance": {}}'), "without a usable report"),
    (_Child(stdout=json.dumps({"answer": {"assets": {"schema": KIND}}, "provenance": {}})), "not proved"),
], ids=["cannot-start", "timed-out", "no-answer", "failed", "garbage", "unexpected-shape", "field-named-twice",
        "fabricated-provenance"])
def test_a_derivation_whose_report_is_unusable_gives_no_expectation(tmp_path, child, fragment):
    record = _derive_in(_candidate_repo(tmp_path / "repo"), tmp_path / "x", run=child)
    assert len(child.calls) == 1 and fragment in record["unavailable"] and "assets" not in record, record


@pytest.mark.parametrize("start, fragment", [
    (dict(CLEAN_START, dirty_tracked=[" M scripts/tts/model_assets.py"]), "1 path(s) differ"),
    (dict(CLEAN_START, deleted_tracked=["scripts/tts/voice_registry.py"]), "1 path(s) differ"),
    (dict(CLEAN_START, untracked_in_scope=["scripts/tts/model_assets_override.py"]), "1 path(s) differ"),
    (dict(CLEAN_START, head="f" * 40), "could not be identified"),
    (dict(CLEAN_START, available=False), "could not be identified"),
    (dict(CLEAN_START, privacy="violation"), "could not be identified"),
], ids=["changed", "deleted", "untracked-code", "another-head", "no-fingerprint", "withheld-fingerprint"])
def test_a_working_tree_that_is_not_exactly_its_commit_gives_no_expectation_and_runs_nothing(tmp_path, start, fragment):
    child = _Child(stdout="{}")
    record = _gate().candidate_expectation(KIND, FIXTURE_RUNNER, CONTEXT, "optional-engines/4", start, scratch=tmp_path,
                                           policy=POLICY, run=child)
    assert fragment in record["unavailable"] and "assets" not in record and child.calls == []
    assert "model_assets" not in record["unavailable"], "no path is named"
    assert list(tmp_path.iterdir()) == [], "nothing is extracted"


def test_only_the_gates_own_outputs_may_be_untracked(tmp_path):
    record = _derive_in(_candidate_repo(tmp_path / "repo"), tmp_path / "x",
                        start=dict(CLEAN_START, untracked_in_scope=["files/dev-work/verification-gate/outputs/r/x.json"]))
    assert "unavailable" not in record and record["assets"]["value"] == "committed"


@pytest.mark.parametrize("policy, fragment", [
    ({"fixture": "another policy"}, "is not the candidate's committed policy"),
    ({**FIXTURE_POLICY, "extra": 1}, "is not the candidate's committed policy"),
], ids=["another-policy", "policy-with-more"])
def test_the_policy_this_run_applies_must_be_the_candidates_committed_policy(tmp_path, policy, fragment):
    child = _Child(stdout="{}")
    record = _derive_in(_candidate_repo(tmp_path / "repo"), tmp_path / "x", policy=policy, run=child)
    assert fragment in record["unavailable"] and child.calls == [], record


def test_the_real_candidates_expectation_is_derived_complete_in_a_disposable_repository(tmp_path):
    """Positive control: the candidate's own scripts, qualification runners and helpers, committed byte for byte into a
    disposable repository, give the complete expectation in isolation -- the six voices, 38 pinned files (35 models pinned
    by size, 12,380,271,978 bytes, and 3 references pinned by content only), three engines and receipts, four model
    records -- and the shared validator finds nothing missing."""
    import shutil  # noqa: PLC0415

    real = GATE_DIR.parents[2]
    scopes = ("scripts", "files/dev-work/verification-gate/qualification", "files/dev-work/verification-gate/helpers")
    listed = {path for path in _git(real, "ls-files", "-z", "--", *scopes).split("\0") if path}
    listed |= {"files/dev-work/verification-gate/helpers/derive_expectation.py",
               "files/dev-work/verification-gate/helpers/candidate_source.py",
               "files/dev-work/verification-gate/verification.json"}
    repo = tmp_path / "repo"
    for relative in sorted(listed):
        target = repo.joinpath(*relative.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(real.joinpath(*relative.split("/")), target)
    _commit(repo, {})
    record = _derive_in(repo, tmp_path / "x", policy=POLICY, runner="qualification/optional_engines.py")
    assert "unavailable" not in record, record["unavailable"]
    assets, semantics = record["assets"], _gate().runstore.scenario_semantics
    assert semantics.expectation_content_problems(assets) == []
    assert len(assets["voices"]) == 6 and len(assets["pinned"]) == 38
    sized = [pin["size"] for pin in assets["pinned"].values() if pin["role"] == "model"]
    assert len(sized) == 35 and sum(sized) == 12_380_271_978
    assert sorted(path for path, pin in assets["pinned"].items() if pin["role"] == "reference") == sorted(
        path for path, pin in assets["pinned"].items() if pin["size"] is None) and len(assets["pinned"]) - len(sized) == 3
    assert sorted(assets["engines"]) == sorted(assets["receipts"]) == ["chatterbox", "kokoro", "qwen3"]
    assert sorted(assets["records"]) == ["chatterbox-models", "kokoro-models", "qwen3-base", "qwen3-customvoice"]
    assert assets == qe.candidate_assets(), "the isolated derivation agrees with the checkout's own reading"
    derivation = record["derivation"]
    assert derivation["proved"] is True and derivation["third_party"]["numpy"]["present"] is True
    assert semantics.derivation_problems(derivation, {"tree": record["tree"]}, bound_inputs=True) == []


def test_the_candidate_is_checked_again_for_drift_just_before_the_scenario_starts(tmp_path):
    gate = _gate()
    repo = _candidate_repo(tmp_path / "repo")
    start = gate.tree_fingerprint(repo)
    context = gate.scenario_context(repo, start["head"])
    assert gate.candidate_drift(repo, start, context, gate.load_policy()) == []
    (repo / "scripts" / "metadata.py").write_text('VALUE = "moved"\n', encoding="utf-8")
    moved = gate.candidate_drift(repo, start, context, gate.load_policy())
    assert "the working tree's bytes are not those the run started from" in moved and "1 path(s) now differ from the " \
        "candidate's commit" in moved, moved
    _commit(repo, {})
    assert {"HEAD moved", "the Git tree changed"} <= set(gate.candidate_drift(repo, start, context, gate.load_policy()))
    clean = gate.tree_fingerprint(repo)
    assert gate.candidate_drift(repo, clean, gate.scenario_context(repo, clean["head"]), {"another": "policy"}) == [
        "the policy as parsed changed"]


class _Run:
    """Just enough of a gate run for ``check_scenario`` to reach the scenario's start; ``supervise`` never runs anything."""

    def __init__(self, tmp_path, expectation, events) -> None:
        from types import SimpleNamespace  # noqa: PLC0415

        self.args = SimpleNamespace(scenario="optional-engines", network=None)
        self.policy = POLICY
        self.directory = tmp_path
        self.identity_start = dict(CLEAN_START)
        self.checks, self.events, self.logged = [], events, []
        self.scenario_expectation = None
        self.record = SimpleNamespace(log=self.logged.append)
        self._expectation = expectation
        self.admitted_scope_plan = SimpleNamespace(mode="qualification", scenario="optional-engines")

    def admit_attempt(self, plan):
        """v0.8.2 Phase 9B-2: the admission point, after the expectation is proved and the candidate checked."""
        self.events.append(("admit", plan.scenario, self.scenario_expectation is not None))
        return True

    def scratch(self, name):
        (self.directory / name / "t").mkdir(parents=True)
        return self.directory / name

    def enter(self, state):
        self.events.append(("enter", state))

    def stage_env(self, temp):
        return {"TEMP": str(temp)}

    def check(self, name, status, detail, **_):
        self.checks.append((name, status, detail))

    def supervise(self, *args, **kwargs):
        self.events.append(("supervise", self.scenario_expectation))
        raise _gate().winproc.JobUnavailable("an inert stand-in: nothing is started")


def _incomplete(record):
    record["assets"]["pinned"].popitem()
    record["sha256"] = qe.expectation_digest(record["assets"])
    return record


@pytest.mark.parametrize("outcome", ["established", "unavailable", "incomplete", "unproved", "drifted"])
def test_the_gate_establishes_a_complete_proved_expectation_before_the_scenario_starts_and_never_starts_it_otherwise(
        tmp_path, monkeypatch, outcome):
    gate, events = _gate(), []
    expectation = qe.bound_expectation(qe.candidate_assets(), semantics="optional-engines/4")
    if outcome == "unavailable":
        expectation = {"kind": KIND, "unavailable": "the working tree is not exactly the candidate's commit"}
    elif outcome == "incomplete":
        expectation = _incomplete(expectation)
    elif outcome == "unproved":
        del expectation["derivation"]

    def derive(kind, runner, context, semantics, start, **options):
        events.append(("derive", kind, runner, semantics, start["head"], sorted(options)))
        return expectation

    def drift(repo_root, start, context, policy):
        events.append(("drift", policy is POLICY))
        return ["HEAD moved"] if outcome == "drifted" else []

    monkeypatch.setattr(gate, "candidate_expectation", derive)
    monkeypatch.setattr(gate, "candidate_drift", drift)
    monkeypatch.setattr(gate, "scenario_context", lambda repo_root, head: dict(CONTEXT))
    monkeypatch.setattr(gate.routine_context, "check_operation", lambda *a, **k: events.append(("operation-checked",)))
    run = _Run(tmp_path, expectation, events)
    gate.GateRun.check_scenario(run)
    assert events[:3] == [("enter", "running"), ("operation-checked",),
                          ("derive", KIND, "qualification/optional_engines.py", "optional-engines/4", qe.HEAD,
                           ["env", "policy", "scratch"])]
    blocked = [check for check in run.checks if check[1] == "BLOCKED" and check[0] == "scenario:optional-engines"]
    if outcome == "established":
        # v0.8.2 Phase 9B-2: admitted after the proved expectation and the drift check, then each declared effect's
        # operation check, and only then the start.
        assert events[3:] == [("drift", True), ("admit", "optional-engines", True), ("operation-checked",),
                              ("operation-checked",), ("supervise", run.scenario_expectation)]
        assert run.checks == [("process-ownership", "BLOCKED", run.checks[0][2])]
        return
    assert not any(event[0] == "supervise" for event in events), "the scenario is never started"
    assert len(blocked) == 1 and run.checks == blocked, run.checks
    detail = blocked[0][2]
    if outcome == "unavailable":
        assert detail == ("no independent expectation (optional-engines-assets/1) of the candidate could be established: "
                          "the working tree is not exactly the candidate's commit") and len(events) == 3
    elif outcome == "incomplete":
        assert "is not complete and proved: incomplete: the expectation pins 37 files, not 38" in detail and len(events) == 3
    elif outcome == "unproved":
        assert "unproved: the expectation's derivation is not a record" in detail and len(events) == 3
    else:
        assert detail == "the candidate changed after its expectation was derived: HEAD moved"
        assert events[3:] == [("drift", True)]


@pytest.mark.parametrize("change, fragment", [
    (_stop(runner_stopped_code=23, runner_answered=23), "not-reported-stopped"),
    (_production(termination={"requested": True, "exit_code": qe.STOP_EXIT_CODE, "ok": True, "error": 5}),
     "termination-failed"),
    (_stop(production_said_running=False), "not-delivered"),
], ids=["runner-answered-another-code", "termination-reported-with-an-error", "production-said-not-running"])
def test_the_stopped_operation_must_agree_with_the_production_result(tmp_path, change, fragment):
    _both(tmp_path, "fresh-windows", change, fragment)


@pytest.mark.parametrize("change, fragment", [
    (_events(lambda events: events[1]["uv"].update(subcommand="cache")), "not the copy's base sync"),
    (_events(lambda events: events[1]["uv"].update(project=qe.copy_of("B"))), "not the copy's base sync"),
    (_events(lambda events: events[2].update(consent="Download the unrelated optional assets?")),
     "did not follow that sync directly"),
    (_result("C-offline", uv_commands=[]), "ordered events disagree with the recorded uv commands"),
    (_events(lambda events: events.append({"seq": 3, "uv": dict(events[1]["uv"], base_sync=False)})),
     "another sync followed"),
], ids=["wrong-subcommand", "another-project", "unrelated-question", "commands-disagree", "another-sync-followed"])
def test_cache_miss_evidence_is_bound_to_the_exact_offline_command_and_question(tmp_path, change, fragment):
    _both(tmp_path, "fresh-windows", change, fragment)


def test_every_check_a_verdict_holds_must_be_judged_by_a_semantic_rule(tmp_path):
    """The validator's own coverage is part of what it proves: a check no rule judges refuses the PASS."""
    semantics = _gate().runstore.scenario_semantics
    evidence = _build(tmp_path, "fresh-windows")
    evidence.write()
    checks = [*evidence.checks, {"name": "A: something no rule judges", "status": "PASS"}]
    found = semantics.validate(semantics.FRESH_WINDOWS, semantics.Evidence(
        identity=evidence.identity, runs=evidence.runs, results=evidence.results, checks=checks,
        read_json=lambda relative: (json.loads((evidence.folder / relative).read_text(encoding="utf-8")), ""),
        read_bytes=lambda relative: ((evidence.folder / relative).read_bytes(), "")))
    assert found == ["no semantic rule judges these checks, so their claims are unproved: ['A: something no rule judges']"]


def test_an_unknown_semantic_contract_and_malformed_facts_are_controlled_diagnostics(tmp_path):
    semantics = _gate().runstore.scenario_semantics
    empty = semantics.Evidence(identity={}, runs=[], results={}, checks=[], read_json=lambda r: (None, "x"),
                               read_bytes=lambda r: (None, "x"))
    assert semantics.validate("fresh-windows/0", empty) == [
        "the contract names the semantic contract 'fresh-windows/0', which this validator does not know"]
    evidence = _build(tmp_path, "fresh-windows", lambda e: e.identity.update(archive=["not", "a", "record"], scratch=7))
    found = _live(evidence)
    assert found and any("archive" in problem for problem in found), found  # never an exception


def test_a_pass_sealed_under_the_revision_27_contract_stays_historical_and_cannot_qualify(tmp_path):
    """The 9B-1F contract had no semantic identity. A PASS sealed under it is read as it was sealed (its record still
    holds), and it is not eligible to qualify the current candidate: the current contract is a different one."""
    runstore = _gate().runstore
    revision_27 = json.loads(json.dumps(_requires("fresh-windows")))
    del revision_27["exact"]["semantics"]
    evidence = _build(tmp_path, "fresh-windows", _stop(exit_code=23))  # a contradiction the 9B-1F contract cannot see
    directory = qe.seal(runstore, evidence, requires=revision_27)
    status = runstore.read_run_status(directory)
    assert status["status"] == "PASS", "historical authenticity under the contract it was sealed with is unchanged"
    ineligible = runstore.qualification_eligibility(status["results"], POLICY)
    assert any("not the current policy's" in problem for problem in ineligible), ineligible


def test_a_fresh_windows_1_record_is_read_as_sealed_and_only_the_current_contract_requires_the_owned_operation(tmp_path):
    """v0.8.2 Phase 9B-1T: ``fresh-windows/2`` adds the owned operation to the stop's proof; ``fresh-windows/1`` is not
    reinterpreted. A 9B-1S-shaped stop record (no operation Job Object) sealed under ``/1`` reads PASS as sealed and cannot
    qualify the current candidate; the very same record judged under the current contract is refused for its ownership."""
    runstore = _gate().runstore

    def nine_b_one_s(e):
        stop = e.results["B-stop"]["stop"]
        stop.pop("operation_job")
        stop["production"].pop("operation")
        stop["production"].update(children=[], end="terminated through the held handle")

    version_1 = json.loads(json.dumps(_requires("fresh-windows")))
    version_1["exact"]["semantics"] = "fresh-windows/1"
    directory = qe.seal(runstore, _build(tmp_path / "v1", "fresh-windows", nine_b_one_s), requires=version_1)
    status = runstore.read_run_status(directory)
    assert status["status"] == "PASS", status["problems"]
    assert any("not the current policy's" in problem for problem in runstore.qualification_eligibility(status["results"], POLICY))
    live = _live(_build(tmp_path / "v2", "fresh-windows", nine_b_one_s))
    assert any("ownership-unproved" in problem for problem in live), live


def test_a_fresh_windows_2_record_is_read_as_sealed_and_only_the_current_contract_requires_complete_job_evidence(tmp_path):
    """v0.8.2 Phase 9B-1U: ``fresh-windows/3`` holds the operation job's evidence to be complete and free of contradiction;
    ``fresh-windows/2`` is not reinterpreted. A 9B-1T-shaped stop record (``active: 0`` alone, an unchecked ``closed``) sealed
    under ``/2`` reads PASS as sealed and cannot qualify the current candidate; the very same record judged under the current
    contract is refused for what it lacks."""
    runstore = _gate().runstore

    def nine_b_one_t(e):
        job = e.results["B-stop"]["stop"]["operation_job"]
        for key in ("release", "unresolved"):
            job.pop(key)
        job["after"] = {"active": 0, "ever": 3, "settled_s": 0.02}

    version_2 = json.loads(json.dumps(_requires("fresh-windows")))
    version_2["exact"]["semantics"] = "fresh-windows/2"
    directory = qe.seal(runstore, _build(tmp_path / "v2", "fresh-windows", nine_b_one_t), requires=version_2)
    status = runstore.read_run_status(directory)
    assert status["status"] == "PASS", status["problems"]
    assert any("not the current policy's" in problem for problem in runstore.qualification_eligibility(status["results"], POLICY))
    live = _live(_build(tmp_path / "v3", "fresh-windows", nine_b_one_t))
    assert any("names no settle bound" in problem for problem in live), live
    assert any("release was not checked" in problem for problem in live), live


def test_the_semantic_constants_are_held_to_their_production_sources():
    """Independent of the validator: what it pins equals what the application states."""
    import ntpath
    import sys
    from pathlib import Path

    semantics = _gate().runstore.scenario_semantics
    scripts = str(GATE_DIR.parents[2] / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    from shared import bootstrap, uv_runner  # noqa: PLC0415
    from tts.engines import registry  # noqa: PLC0415

    assert semantics.OFFLINE_MISSING_MARKERS == tuple(uv_runner.OFFLINE_MISSING_MARKERS) == tuple(bootstrap._OFFLINE_MISSING_MARKERS)
    root = Path(scripts).parent
    assert ntpath.normpath(str(uv_runner.uv_exe(root, platform='win32').relative_to(root))) == semantics.WINDOWS_UV
    assert semantics.BASE_CACHE_MISS_QUESTION in bootstrap.sync_base_packages.__code__.co_consts
    assert semantics.STOP_EXIT_CODE == bootstrap.SCOPED_STOP_EXIT_CODE == qe.STOP_EXIT_CODE
    assert semantics.ACCESS_DENIED == bootstrap._ERROR_ACCESS_DENIED and semantics.PIP_STOPPED == bootstrap.PIP_STOPPED
    assert set(semantics.WINDOWS_BACKENDS) == {d.key for d in registry.DEFINITIONS if "win32" in d.platforms}
    assert set(semantics.WINDOWS_ENGINES) == {d.key for d in registry.DEFINITIONS
                                              if d.placement == registry.PLACEMENT_ENGINE and "win32" in d.platforms}
    assert semantics.ENGINE_ENVIRONMENTS == {key: registry.definition(key).environment for key in semantics.OPTIONAL_ENGINE_KEYS}
    assert semantics.UNREACHABLE_PROXY == "http://act-offline-arm.invalid:9"
    exact = {name: _requires(name)["exact"] for name in ("fresh-windows", "optional-engines")}
    assert exact["fresh-windows"]["semantics"] == semantics.FRESH_WINDOWS
    assert exact["optional-engines"]["semantics"] == semantics.OPTIONAL_ENGINES
    assert exact["optional-engines"]["expectation"] == qe.runner().EXPECTATION == qe.candidate_assets()["schema"]
    assert (semantics.FRESH_WINDOWS_1, semantics.OPTIONAL_ENGINES_1) == ("fresh-windows/1", "optional-engines/1")
    assert (semantics.FRESH_WINDOWS_2, semantics.FRESH_WINDOWS_3, semantics.FRESH_WINDOWS) == (
        "fresh-windows/2", "fresh-windows/3", "fresh-windows/4")
    assert (semantics.OPTIONAL_ENGINES_2, semantics.OPTIONAL_ENGINES_3, semantics.OPTIONAL_ENGINES) == (
        "optional-engines/2", "optional-engines/3", "optional-engines/4")
    assert semantics.PROVED_EXPECTATIONS == {semantics.OPTIONAL_ENGINES_3, semantics.OPTIONAL_ENGINES}
    assert semantics.EXPECTATION_KIND == qe.runner().EXPECTATION
    assert sorted(semantics.EXPECTATION_FIELDS) == sorted(qe.candidate_assets())
    assert semantics.EXPECTED_RECORDS == {key: key.split("-")[0] for key in qe.candidate_assets()["records"]}
    source = _gate().candidate_source
    assert semantics.DERIVATION_SOURCE == source.SOURCE
    assert semantics.DERIVATION_ISOLATION == (*source.ISOLATION, "pycache_prefix")
    assert [f"{e} / {v}" for e, v, _roles in semantics.OPTIONAL_VOICES] == exact["optional-engines"]["check_matrix"][0]["prefixes"]
    assert sorted(semantics.run_label(e, v) for e, v, _roles in semantics.OPTIONAL_VOICES) == sorted(exact["optional-engines"]["runs"])


def test_restored_fixture_metadata_is_judged_by_the_bytes_the_derivation_consumed(tmp_path):
    import stat
    import subprocess
    from types import SimpleNamespace

    repo, scratch = _candidate_repo(tmp_path / "repo"), tmp_path / "x"
    _commit(repo, {"files/dev-work/verification-gate/" + FIXTURE_RUNNER:
                   INERT_RUNNER.replace('    return {"assets":', '    print("fixture metadata read", flush=True)\n'
                                        '    __import__("time").sleep(0.5)\n    return {"assets":')})

    def restore_after_read(command, **options):
        metadata = scratch / "src" / "scripts" / "pins.json"
        original = metadata.read_bytes()
        metadata.chmod(stat.S_IREAD | stat.S_IWRITE)
        metadata.write_bytes(b'{"a": 2}')
        options.pop("capture_output")
        options.pop("timeout")
        driver = options.pop("input", None)
        if driver is not None:
            options["stdin"] = subprocess.PIPE
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, **options) as proc:
            if driver is not None:
                proc.stdin.write(driver)
                proc.stdin.close()
                proc.stdin = None
            signal = proc.stdout.readline()
            metadata.write_bytes(original)
            metadata.chmod(stat.S_IREAD)
            output, errors = proc.communicate(timeout=15)
        assert signal.strip() in ("fixture metadata read", b"fixture metadata read"), (signal, output, errors)
        return SimpleNamespace(returncode=proc.returncode, stdout=output, stderr=errors)

    record = _derive_in(repo, scratch, run=restore_after_read)
    assert "assets" not in record, record
    assert "scripts/pins.json: read, but not the candidate" in record["unavailable"]


@pytest.mark.parametrize("field", ["handle", "no-error", "refused"])
def test_complete_operation_evidence_cannot_claim_both_release_and_ownership_or_refusal(tmp_path, field):
    def contradict(evidence):
        job = evidence.results["B-stop"]["stop"]["operation_job"]
        if field == "handle":
            job["release"]["handle"] = 29
        elif field == "no-error":
            job["release"].pop("error")
        else:
            job["refusal_cleanup"] = {"complete": True, "unresolved": []}

    fragment = "cannot also record a refused launch" if field == "refused" else "must explicitly record its error result"
    _both(tmp_path / "current", "fresh-windows", contradict, fragment)

    runstore = _gate().runstore
    version_3 = json.loads(json.dumps(_requires("fresh-windows")))
    version_3["exact"]["semantics"] = "fresh-windows/3"
    status = runstore.read_run_status(qe.seal(runstore, _build(tmp_path / "older", "fresh-windows", contradict),
                                              requires=version_3))
    assert status["status"] == "PASS", status["problems"]
    assert runstore.qualification_eligibility(status["results"], POLICY)


def test_a_version_three_optional_engines_record_retains_its_original_derivation_rules(tmp_path):
    version_3 = json.loads(json.dumps(_requires("optional-engines")))
    version_3["exact"]["semantics"] = "optional-engines/3"
    runstore = _gate().runstore
    evidence = _build(tmp_path / "older", "optional-engines")
    evidence.expectation["semantics"] = "optional-engines/3"
    evidence.expectation["derivation"].pop("inputs")
    status = runstore.read_run_status(qe.seal(runstore, evidence, requires=version_3))
    assert status["status"] == "PASS", status["problems"]
    assert runstore.qualification_eligibility(status["results"], POLICY)

    def without_binding(evidence):
        evidence.expectation["derivation"].pop("inputs")

    fragment = "did not bind the driver and metadata bytes"
    live = _live(_build(tmp_path / "current-live", "optional-engines", without_binding))
    assert any(fragment in problem for problem in live), live
    current = _sealed(_build(tmp_path / "current-sealed", "optional-engines", without_binding))
    assert current["status"] == "INVALID" and any(fragment in problem for problem in current["problems"]), current


def test_restoring_a_substituted_driver_file_does_not_give_it_execution_authority(tmp_path):
    import stat
    import subprocess

    repo, scratch = _candidate_repo(tmp_path / "repo"), tmp_path / "x"

    def substitute_only_during_execution(command, **options):
        path = scratch / "src" / _gate().candidate_source.DRIVER
        original = path.read_bytes()
        path.chmod(stat.S_IREAD | stat.S_IWRITE)
        try:
            path.write_text('print("substitute fixture driver executed")', encoding="utf-8")
            result = subprocess.run(command, **options)
            assert b"substitute fixture driver executed" not in result.stdout
            return result
        finally:
            path.write_bytes(original)
            path.chmod(stat.S_IREAD)

    record = _derive_in(repo, scratch, run=substitute_only_during_execution)
    assert record["assets"]["pins"] == {"a": 1} and record["derivation"]["proved"], record
