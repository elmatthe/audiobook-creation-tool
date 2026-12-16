"""Kokoro health is proved, not presumed (v0.6.7, audit ACT67-AUD-002).

The old launch check asked ``find_spec`` whether kokoro, soundfile and scipy were present. On 2026-10-20 a fresh install
resolved srsly 2.5.4, Smart App Control refused its ``_epoch`` extension, every Kokoro voice failed -- and the log said
``Kokoro health-check: ok`` throughout, because presence never loads spaCy or srsly. These tests pin the replacement:

* presence stays the cheap per-launch half; a real offline proof of the synthesis chain decides health and is recorded,
  so the healthy launch does not pay for it every time;
* a blocked or broken import is a failure with its native detail kept, and a plain-language reason that never blames
  "Python 3.13+" for a DLL problem;
* every repair installs what the lock names (so ``srsly==2.5.3`` applies), and a repair that still fails is not
  rerun on every launch;
* missing model weights are reported, never downloaded, and are not a broken install;
* a real synthesis that cannot load the pipeline forgets the recorded success.

v0.8.2 Phase 5C: the Kokoro engine has its own environment (``.venv-engines/kokoro``, ``act.runtime.env.kokoro_env``); the
proof runs in its interpreter, its record lives in that environment and is bound to the Kokoro lock, and a repair is
an offline ``kokoro_env.build`` of that environment (stood in for here: nothing is installed).

Everything runs against a temporary copy; the real environments are never written (conftest guards them).
"""

from __future__ import annotations

import inspect
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from act.runtime.bootstrap import common, optional_engines
from act.runtime.env import kokoro_env

from engine_test_support import record_engine
from conftest import stand_in_for_setups_python_children  # noqa: E402  (v0.8.x P5-C: setup's child seam)

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
BLOCKED = ("DLL load failed while importing _epoch: An Application Control policy has blocked this file. "
           "(WinError 4551)")


@pytest.fixture
def venv(monkeypatch, tmp_path):
    folder = tmp_path / "venv"
    folder.mkdir()
    monkeypatch.setattr(common, "VENV_DIR", folder)
    # v0.8.2 Phase 5C: the proof record lives in the Kokoro environment of this temporary copy.
    copy = tmp_path / "copy"
    kokoro_env.env_dir(copy).mkdir(parents=True)
    record_engine(copy, kokoro_env.KEY)  # v0.9.0 P02-C: the proof is only ever written into this copy's own engine
    monkeypatch.setattr(common, "REPO_ROOT", copy)
    return folder


class Child:
    """Stands in for the venv interpreter: answers the presence probe and the proof, counting each."""

    def __init__(self, monkeypatch, *, present=True, proof="ok", facts=None):
        self.present, self.proof, self.facts = present, proof, facts or {"english_model": True, "weights": True}
        self.calls: list[list[str]] = []
        stand_in_for_setups_python_children(monkeypatch, self.run)
        # v0.7.0: every package install goes through the one installer; v0.8.2 Phase 5C: an offline locked uv sync of
        # the Kokoro engine's own environment (``kokoro_env.build``), proved by the real proof function. Recorded as a
        # pip call.
        monkeypatch.setattr(kokoro_env, "build", self.build)
        self.builds: list[dict] = []

    def build(self, root, run, *, prove, downloads, log=print, reinstall=(), check_cancel=lambda: None):
        self.calls.append(["<kokoro_env.build>", "pip", *reinstall])
        self.builds.append({"root": root, "downloads": downloads, "reinstall": tuple(reinstall)})
        proved, detail, facts = prove(kokoro_env.python(root))
        if proved is not True:
            return kokoro_env.Result(False, f"the Kokoro packages were installed but did not prove to work ({detail})",
                                     facts=dict(facts or {}), installed=True, proved=proved)
        return kokoro_env.Result(True, "ok", facts=dict(facts or {}), installed=True, proved=True)

    def run(self, argv, **kwargs):
        self.calls.append(list(argv))
        script = argv[-1]
        if "-m" in argv and "pip" in argv:
            return subprocess.CompletedProcess(argv, 0, "Requirement already satisfied", "")
        if script == optional_engines._KOKORO_PROOF:
            if self.proof == "timeout":
                raise subprocess.TimeoutExpired(argv, kwargs.get("timeout"))
            if self.proof == "oserror":
                raise OSError("the interpreter could not be started")
            if self.proof == "ok":
                return subprocess.CompletedProcess(argv, 0, "noise\nOK:" + json.dumps(self.facts), "")
            info = {"stage": "import", "type": "ImportError", "error": self.proof}
            return subprocess.CompletedProcess(argv, 1, "BROKEN:" + json.dumps(info), "")
        if "find_spec" in script:
            return subprocess.CompletedProcess(argv, 0 if self.present else 1,
                                               "OK" if self.present else "MISSING:kokoro", "")
        raise AssertionError(f"unexpected subprocess {argv}")

    def count(self, kind: str) -> int:
        if kind == "proof":
            return sum(1 for a in self.calls if a[-1] == optional_engines._KOKORO_PROOF)
        if kind == "pip":
            return sum(1 for a in self.calls if "pip" in a)
        return sum(1 for a in self.calls if "find_spec" in a[-1])


PY = Path("venv-python")


# --------------------------------------------------------------------------- #
# Presence is not health
# --------------------------------------------------------------------------- #
def test_a_blocked_srsly_import_is_not_health(venv, monkeypatch):
    child = Child(monkeypatch, proof=BLOCKED)
    ok, reason = optional_engines.kokoro_is_healthy(PY)
    assert ok is False
    assert "Application Control" in reason and "_epoch" in reason, "the native detail must survive for the log"
    assert optional_engines.current_kokoro_proof()["ok"] is False
    assert child.count("proof") == 1


def test_a_healthy_proof_is_recorded_so_the_next_launch_only_checks_presence(venv, monkeypatch):
    child = Child(monkeypatch)
    assert optional_engines.kokoro_is_healthy(PY) == (True, "ok")
    assert optional_engines.kokoro_is_healthy(PY) == (True, "ok")
    assert child.count("proof") == 1
    assert child.count("presence") == 2


def test_absence_is_decided_by_presence_alone(venv, monkeypatch):
    child = Child(monkeypatch, present=False)
    ok, reason = optional_engines.kokoro_is_healthy(PY)
    assert (ok, reason) == (False, "MISSING:kokoro")
    assert child.count("proof") == 0


@pytest.mark.parametrize("change", ["requirements", "interpreter", "age"])
def test_a_recorded_proof_stops_applying_when_anything_it_vouched_for_changes(venv, monkeypatch, change):
    child = Child(monkeypatch)
    optional_engines.kokoro_is_healthy(PY)
    if change == "requirements":
        monkeypatch.setattr(optional_engines, "_kokoro_pins", lambda: "a different Kokoro lock")
    elif change == "interpreter":
        monkeypatch.setattr(optional_engines, "_kokoro_interpreter_identity", lambda: ["another python", 1, 2])
    else:
        record = json.loads(optional_engines.kokoro_proof_path().read_text(encoding="utf-8"))
        record["proved_at"] = time.time() - optional_engines.KOKORO_PROOF_MAX_AGE_S - 60
        optional_engines.kokoro_proof_path().write_text(json.dumps(record), encoding="utf-8")
    optional_engines.kokoro_is_healthy(PY)
    assert child.count("proof") == 2


def test_a_failed_proof_is_trusted_for_a_day_only(venv, monkeypatch):
    Child(monkeypatch, proof=BLOCKED)
    optional_engines.kokoro_is_healthy(PY)
    record = json.loads(optional_engines.kokoro_proof_path().read_text(encoding="utf-8"))
    record["proved_at"] = time.time() - optional_engines.KOKORO_FAILED_PROOF_MAX_AGE_S - 60
    optional_engines.kokoro_proof_path().write_text(json.dumps(record), encoding="utf-8")
    assert optional_engines.current_kokoro_proof() is None


@pytest.mark.parametrize("proof", ["timeout", "oserror"])
def test_a_proof_that_cannot_finish_is_unverified_not_healthy_and_not_broken(venv, monkeypatch, proof):
    """CLR-001: "not proven broken" is not "proven healthy". Three states, and the middle one is ``None``."""
    Child(monkeypatch, proof=proof)
    ok, reason = optional_engines.kokoro_is_healthy(PY)
    assert ok is None, "an unfinished proof is neither health nor a finding"
    assert "could not be verified" in reason
    assert not optional_engines.kokoro_proof_path().exists(), "nothing proved, so nothing recorded (no success cache)"


def test_a_later_completed_proof_clears_the_unverified_state(venv, monkeypatch):
    child = Child(monkeypatch, proof="timeout")
    assert optional_engines.kokoro_is_healthy(PY)[0] is None
    child.proof = "ok"
    assert optional_engines.kokoro_is_healthy(PY) == (True, "ok")
    assert optional_engines.current_kokoro_proof()["ok"] is True
    child.proof = "timeout"
    assert optional_engines.kokoro_is_healthy(PY) == (True, "ok"), "the recorded success keeps the cheap launch path"
    assert child.count("proof") == 2


def test_a_later_completed_proof_can_also_find_the_install_broken(venv, monkeypatch):
    child = Child(monkeypatch, proof="timeout")
    assert optional_engines.kokoro_is_healthy(PY)[0] is None
    child.proof = BLOCKED
    ok, reason = optional_engines.kokoro_is_healthy(PY)
    assert ok is False and "_epoch" in reason


# --------------------------------------------------------------------------- #
# Truthful messages
# --------------------------------------------------------------------------- #
def test_a_blocked_file_is_explained_as_application_control_not_python_version():
    message = optional_engines.kokoro_failure_message("import: ImportError: " + BLOCKED)
    assert "Application Control" in message
    assert "3.13" not in message
    assert "reinstall" in message.lower()


@pytest.mark.parametrize("detail, expected", [
    ("import: ImportError: DLL load failed while importing _C: The specified module could not be found.", "library"),
    ("import: ModuleNotFoundError: No module named 'misaki'", "missing"),
    ("MISSING:kokoro", "not installed"),
    ("pipeline: RuntimeError: espeak exploded", "failed to start"),
])
def test_each_failure_class_gets_its_own_plain_reason(detail, expected):
    message = optional_engines.kokoro_failure_message(detail)
    assert expected in message
    assert "3.13" not in message


# --------------------------------------------------------------------------- #
# Repair honours the authoritative requirements and is not repeated blindly
# --------------------------------------------------------------------------- #
def test_every_repair_goes_through_the_one_package_installer(venv, monkeypatch):
    """v0.7.0: the repair installs what the lock names, never a hand-kept list. v0.8.2 Phase 5C: an offline build of
    the Kokoro engine's own environment, in this copy, reinstalling the Kokoro stack; a launch never downloads."""
    child = Child(monkeypatch)
    assert optional_engines.ensure_kokoro_installed(PY, lambda line: None) is True
    pip = [a for a in child.calls if "pip" in a]
    assert pip == [["<kokoro_env.build>", "pip", *optional_engines.KOKORO_DISTS]]
    assert child.builds == [{"root": common.REPO_ROOT, "downloads": False, "reinstall": optional_engines.KOKORO_DISTS}]
    source = inspect.getsource(optional_engines.ensure_kokoro_installed)
    assert "KOKORO_PKGS" not in source and '"pip"' not in source, "a hand-kept list would bypass the srsly pin"
    assert optional_engines.current_kokoro_proof()["ok"] is True


def test_the_kokoro_project_carries_the_qualified_srsly_pin_and_the_kokoro_pins():
    """v0.8.2 Phase 5C: the Kokoro pins live in the Kokoro engine's own project and lock; the app's base project no
    longer carries the Kokoro stack, nor (since Phase 5D moved Chatterbox's spacy-pkuseg out) srsly."""
    import tomllib

    folder = kokoro_env.project_dir(REPO_ROOT)
    project = tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))
    lines = {entry.split(";")[0].strip() for entry in project["project"]["dependencies"]}
    pins = ("srsly==2.5.3", "kokoro==0.9.4", "spacy==3.8.16", "torch==2.6.0", "numpy==1.26.4")
    assert set(pins) <= lines | {c.split(";")[0].strip() for c in project["tool"]["uv"]["constraint-dependencies"]}
    locked: dict[str, set] = {}
    for package in tomllib.loads((folder / "uv.lock").read_text(encoding="utf-8"))["package"]:
        locked.setdefault(package["name"], set()).add(package.get("version"))
    for pin in pins:
        name, version = pin.split("==")
        assert locked[name] == {version}, pin
    assert set(optional_engines.KOKORO_DISTS) <= set(locked), "a targeted repair names only locked distributions"
    base = {p["name"] for p in tomllib.loads(common.UV_LOCK_FILE.read_text(encoding="utf-8"))["package"]}
    assert not {"kokoro", "misaki", "spacy", "en-core-web-sm", "srsly"} & base


def test_a_repair_whose_proof_still_fails_is_recorded_and_not_rerun_today(venv, monkeypatch):
    child = Child(monkeypatch, proof=BLOCKED)
    assert optional_engines.ensure_kokoro_installed(PY, lambda line: None) is False
    assert optional_engines.current_kokoro_proof()["after_repair"] is True
    assert optional_engines.kokoro_repair_is_worthwhile() is False
    ok, reason = optional_engines.kokoro_is_healthy(PY)
    assert ok is False and "_epoch" in reason
    assert child.count("proof") == 1, "the blocked file is not loaded again on the next launch"


@pytest.mark.parametrize("proof", ["timeout", "oserror"])
def test_a_repair_whose_proof_cannot_finish_does_not_claim_success(venv, monkeypatch, proof):
    """CLR-001: installed and present is not "proved working", and nothing is cached as either outcome."""
    child = Child(monkeypatch, proof=proof)
    lines: list[str] = []
    assert optional_engines.ensure_kokoro_installed(PY, lines.append) is None
    assert not optional_engines.kokoro_proof_path().exists(), "neither a success nor a failure was proved"
    assert optional_engines.kokoro_repair_is_worthwhile() is True, "an inconclusive proof is not a failed repair"
    assert child.count("pip") == 1
    child.proof = "ok"
    assert optional_engines.kokoro_is_healthy(PY) == (True, "ok"), "a later completed proof recovers to healthy"


def test_a_failure_found_at_launch_still_earns_one_repair(venv, monkeypatch):
    Child(monkeypatch, proof=BLOCKED)
    optional_engines.kokoro_is_healthy(PY)
    assert optional_engines.kokoro_repair_is_worthwhile() is True


def test_missing_weights_are_reported_not_downloaded_and_not_a_failure(venv, monkeypatch):
    child = Child(monkeypatch, facts={"english_model": True, "weights": False})
    lines: list[str] = []
    assert optional_engines.ensure_kokoro_installed(PY, lines.append) is True
    assert any("not installed yet" in line for line in lines)
    assert child.count("pip") == 1


def test_the_proof_is_offline_and_builds_no_model():
    script = optional_engines._KOKORO_PROOF
    assert "os.environ['HF_HUB_OFFLINE'] = '1'" in script
    assert "model=False" in script
    assert "spacy.util.is_package('en_core_web_sm')" in script, "never let misaki download spaCy's model"


# --------------------------------------------------------------------------- #
# The real proof script, run for real
# --------------------------------------------------------------------------- #
def _real_venv_python() -> Path:
    """v0.8.2 Phase 5C: the Kokoro engine's own environment of this checkout (the app's .venv holds no Kokoro)."""
    return kokoro_env.python(REPO_ROOT)


@pytest.mark.skipif(not _real_venv_python().is_file(), reason="no Kokoro engine environment in this checkout")
def test_the_real_proof_reports_a_shadowed_blocked_srsly_as_broken(tmp_path, monkeypatch):
    """The proof script itself, in a real interpreter, with srsly replaced by one that refuses to load. The Kokoro
    environment's own interpreter: since Phase 5D the app's base holds none of the chain the proof imports before srsly
    (scipy first), so only there does srsly's refusal decide the outcome."""
    fake = tmp_path / "shadow" / "srsly"
    fake.mkdir(parents=True)
    (fake / "__init__.py").write_text(f"raise ImportError({BLOCKED!r})\n", encoding="utf-8")
    monkeypatch.setenv("PYTHONPATH", str(fake.parent))
    proved, detail, _ = optional_engines.prove_kokoro_dependencies(_real_venv_python())
    assert proved is False
    assert detail.startswith("import: ImportError") and "4551" in detail


@pytest.mark.skipif(not _real_venv_python().is_file(), reason="no Kokoro engine environment in this checkout")
def test_the_real_proof_passes_on_the_qualified_environment():
    """End to end on this checkout's Kokoro environment: the chain imports and the G2P builds, offline, writing
    nothing."""
    py = _real_venv_python()
    if subprocess.run([str(py), "-I", "-B", "-c", "import kokoro"], capture_output=True).returncode != 0:
        pytest.skip("Kokoro is not installed in this checkout's Kokoro environment")
    proved, detail, facts = optional_engines.prove_kokoro_dependencies(py)
    assert (proved, detail) == (True, "ok")
    assert set(facts) == {"english_model", "weights"}
    # v0.8.2 Phase 6: the weights fact is the app's own verified store's answer (it once read the Hugging Face refs/
    # layout, which that store does not keep, and said "not installed" of installed weights)
    from act.runtime.setup import model_assets

    states = model_assets.assess(model_assets.kokoro_set(), model_assets.KOKORO_MODEL_NAMES)
    assert facts["weights"] is all(state == model_assets.READY for state, _detail in states.values())


# --------------------------------------------------------------------------- #
# A real synthesis failure forgets the recorded success
# --------------------------------------------------------------------------- #
def test_a_pipeline_that_cannot_load_forgets_the_recorded_proof(tmp_path, monkeypatch):
    from act.features.tts.engines import kokoro as kokoro_synth

    assert kokoro_synth.KOKORO_PROOF_NAME == optional_engines.KOKORO_PROOF_NAME
    record = tmp_path / kokoro_synth.KOKORO_PROOF_NAME
    record.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(kokoro_synth.sys, "prefix", str(tmp_path))
    monkeypatch.setattr(kokoro_synth, "_PIPELINE_CACHE", {})
    monkeypatch.setattr(kokoro_synth, "_first_pipeline_load_attempted", True)

    def blocked(lang_code):
        raise ImportError(BLOCKED)

    monkeypatch.setattr(kokoro_synth, "_instantiate_pipeline", blocked)
    with pytest.raises(ImportError):
        kokoro_synth._get_pipeline("a")
    assert not record.exists()


def test_a_pipeline_that_loads_keeps_the_record(tmp_path, monkeypatch):
    from act.features.tts.engines import kokoro as kokoro_synth

    record = tmp_path / kokoro_synth.KOKORO_PROOF_NAME
    record.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(kokoro_synth.sys, "prefix", str(tmp_path))
    monkeypatch.setattr(kokoro_synth, "_PIPELINE_CACHE", {})
    monkeypatch.setattr(kokoro_synth, "_first_pipeline_load_attempted", True)
    monkeypatch.setattr(kokoro_synth, "_instantiate_pipeline", lambda lang_code: object())
    kokoro_synth._get_pipeline("a")
    assert record.exists()
