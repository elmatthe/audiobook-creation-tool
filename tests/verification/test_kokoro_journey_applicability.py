"""v0.8.2 Revision 50 -- ``tts.kokoro-local`` is applicable only when the CANDIDATE could really synthesize with Kokoro.

Before Revision 50 the journey's applicability probe looked for the ``kokoro`` package in the gate's own interpreter. Since Phase 5C
Kokoro lives in the candidate's managed ``.venv-engines/kokoro``, so a correctly built candidate read NOT APPLICABLE (which the darwin
judge rightly turns into FAIL) and a gate interpreter that happened to hold ``kokoro`` would have read applicable. The probe now asks the
candidate's own production readiness questions -- ``act.runtime.env.kokoro_env.assess`` (its own location, no link, this copy's uv on the managed
Python, a current receipt), ``act.runtime.setup.model_assets.assess`` of the pinned model and the Heart voice (size and SHA-256), spaCy's English model in
that environment (metadata only) -- from an isolated child that imports nothing else. These tests hold:

  * a bare candidate, Kokoro only in the base ``.venv``, Kokoro only in the gate's interpreter, a foreign or relocated environment and a
    folder nothing vouches for are each NOT applicable, with their own reason, through the real child and the real production modules;
  * a READY managed environment is applicable although the gate's interpreter has no ``kokoro``; any missing, damaged or unverified model
    file, a missing spaCy model, a stale receipt, an answer from another copy or a child that imported more than the standard library is not;
  * the probe writes, downloads, loads and synthesizes nothing, and the journey's real-audio assertions are unchanged.

The real READY case is proved natively on the provisioned candidate (Revision 50 record), never by a stand-in here.
"""

from __future__ import annotations

import inspect
import os
import shutil
import sys
from pathlib import Path

import pytest

from engine_test_support import record_engine
from gate_locator import GATE_DIR, REPO_ROOT


def _tts():
    sys.path.insert(0, str(GATE_DIR))
    try:
        from journeys import tts
    finally:
        sys.path.remove(str(GATE_DIR))
    return tts


tts = _tts()
NAMES = ("config.json", "kokoro-v1_0.pth", "voices/af_heart.pt")


def _tree(root: Path) -> dict:
    found = {}
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            path = Path(dirpath, name)
            info = path.lstat()
            found[str(path.relative_to(root))] = (info.st_size, info.st_mtime_ns)
    return found


@pytest.fixture
def candidate(tmp_path):
    """A candidate-shaped copy holding the real production modules the probe reads (``scripts/shared``, ``scripts/tts``)."""
    root = tmp_path / "cand"
    shutil.copytree(REPO_ROOT / "src" / "act", root / "src" / "act", ignore=shutil.ignore_patterns("__pycache__"))
    (root / "files").mkdir()
    return root


def _ready(copy: Path, **changes) -> dict:
    """What the child reports for a candidate whose managed environment and pinned files are ready."""
    facts = {"root": str(copy), "modules": [str(copy / "src" / "act" / "runtime" / "env" / "kokoro_env.py"), str(copy / "src" / "act" / "runtime" / "setup" / "model_assets.py")],
             "env": ["ready", ""], "files": {name: ["ready", ""] for name in NAMES}, "spacy": ["ready", ""], "imported": []}
    facts.update(changes)
    return facts


def _without_gate_kokoro(monkeypatch):
    import importlib.util

    real = importlib.util.find_spec
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a, **k: None if name == "kokoro" else real(name, *a, **k))


def _with_gate_kokoro(monkeypatch):
    import importlib.util

    real = importlib.util.find_spec
    marker = object()
    monkeypatch.setattr(importlib.util, "find_spec", lambda name, *a, **k: marker if name == "kokoro" else real(name, *a, **k))


# --------------------------------------------------------------------------------------------------------------------- #
#  The real child against the real production modules
# --------------------------------------------------------------------------------------------------------------------- #
def test_a_bare_candidate_is_not_applicable_reports_its_missing_model_and_the_probe_changes_nothing(candidate):
    before = _tree(candidate)
    facts = tts.kokoro_facts(candidate)
    assert _tree(candidate) == before, "the probe wrote, fetched or installed something"
    assert Path(facts["root"]) == candidate.resolve() and facts["imported"] == [], facts
    assert facts["env"][0] == "absent" and "base_kokoro" not in facts and facts["spacy"] is None
    assert {name: state for name, (state, _detail) in facts["files"].items()} == dict.fromkeys(NAMES, "missing"), facts["files"]
    applicable, why = tts.kokoro_judgement(facts, candidate)
    assert not applicable and "managed Kokoro environment (env/.venv-engines/kokoro) is not installed" in why


def test_kokoro_only_in_the_app_base_environment_or_the_gate_interpreter_is_never_enough(candidate, monkeypatch):
    site = candidate / "env" / ".venv" / ("Lib" if sys.platform == "win32" else "lib/python3.12") / "site-packages"
    (site / "kokoro-0.9.4.dist-info").mkdir(parents=True)
    # v0.9.0 P02-A: a Kokoro in the app's base .venv (the layout before v0.8.2 Phase 5C) is not recognised at all.
    _without_gate_kokoro(monkeypatch)
    applicable, why = tts.kokoro_applicable(candidate)
    assert not applicable and "managed Kokoro environment (env/.venv-engines/kokoro) is not installed" in why, why
    _with_gate_kokoro(monkeypatch)
    applicable, why = tts.kokoro_applicable(candidate)
    assert not applicable and "importable only by the gate's own interpreter" in why, why
    shutil.rmtree(candidate / "env" / ".venv")
    applicable, why = tts.kokoro_applicable(candidate)
    assert not applicable and "importable only by the gate's own interpreter" in why, why


def test_a_foreign_relocated_or_unvouched_environment_is_not_ready(candidate, tmp_path):
    from act.runtime.env import uv as uv_runner

    env = candidate / "env" / ".venv-engines" / "kokoro"
    env.mkdir(parents=True)
    unowned = tts.kokoro_facts(candidate)["env"]  # v0.9.0 P02-C: a folder the candidate did not make is refused
    assert unowned[0] == "refused" and "was not made by this copy" in unowned[1], unowned
    record_engine(candidate, "kokoro")
    tts_facts = tts.kokoro_facts(candidate)
    assert tts_facts["env"][0] == "not-ready" and "pyvenv.cfg" in tts_facts["env"][1], tts_facts["env"]
    # Built by uv on ANOTHER copy's Python: a moved or copied environment is never used.
    foreign = tmp_path / "another-copy" / "python" / "bin"
    (env / "pyvenv.cfg").write_text(f"home = {foreign}\ninclude-system-site-packages = false\nuv = 0.13.10\n", encoding="utf-8")
    python = uv_runner.venv_python(env)
    python.parent.mkdir(parents=True)
    python.write_bytes(b"")
    facts = tts.kokoro_facts(candidate)
    assert facts["env"][0] == "not-ready" and str(foreign) in facts["env"][1], facts["env"]
    applicable, why = tts.kokoro_judgement(facts, candidate)
    assert not applicable and "is not ready (foreign, moved, unfinished or stale)" in why and str(foreign) in why
    if os.name != "nt":  # a link anywhere on the way is never followed (a Windows junction is the same rule, held in test_kokoro_env)
        shutil.rmtree(env)
        env.symlink_to(tmp_path / "another-copy", target_is_directory=True)
        facts = tts.kokoro_facts(candidate)
        assert facts["env"][0] == "refused" and "link" in facts["env"][1], facts["env"]


def test_a_partial_or_wrong_model_is_reported_file_by_file(candidate):
    snapshot = candidate / "files" / "runtime-data" / "models" / "huggingface" / "hub" / "models--hexgrad--Kokoro-82M" / "snapshots"
    folder = snapshot / "f3ff3571791e39611d31c381e3a41a3af07b4987"
    (folder / "voices").mkdir(parents=True)
    (folder / "config.json").write_bytes(b"{}")  # the wrong size: damaged
    (folder / "voices" / "af_heart.pt").write_bytes(b"x" * 523_425)  # the right size, the wrong bytes: damaged by SHA-256
    other = snapshot / "0000000000000000000000000000000000000000"  # an arbitrary snapshot is never the pinned commit
    other.mkdir()
    (other / "kokoro-v1_0.pth").write_bytes(b"weights")
    states = {name: found for name, found in tts.kokoro_facts(candidate)["files"].items()}
    assert states["config.json"][0] == "damaged" and "bytes" in states["config.json"][1]
    assert states["voices/af_heart.pt"][0] == "damaged" and "SHA-256" in states["voices/af_heart.pt"][1]
    assert states["kokoro-v1_0.pth"][0] == "missing", "another snapshot's file is not the pinned one"


# --------------------------------------------------------------------------------------------------------------------- #
#  The judgement
# --------------------------------------------------------------------------------------------------------------------- #
def test_a_ready_managed_environment_is_applicable_although_the_gate_interpreter_has_no_kokoro(candidate, monkeypatch):
    _without_gate_kokoro(monkeypatch)
    applicable, why = tts.kokoro_applicable(candidate, facts_of=lambda root: _ready(root))
    assert applicable and "managed env/.venv-engines/kokoro is ready" in why and "nothing was loaded or downloaded" in why


@pytest.mark.parametrize("change, expected", [
    ({"files": {**{name: ["ready", ""] for name in NAMES}, "kokoro-v1_0.pth": ["missing", "kokoro-v1_0.pth is not on this computer"]}},
     "kokoro-v1_0.pth missing: kokoro-v1_0.pth is not on this computer"),
    ({"files": {**{name: ["ready", ""] for name in NAMES}, "voices/af_heart.pt": ["unverified", "reached through a link"]}},
     "voices/af_heart.pt unverified"),
    ({"files": {}}, "no files were judged"),
    ({"spacy": ["missing", "the spaCy English model is not installed"]}, "English pronunciation model (spaCy) is not ready"),
    ({"spacy": None}, "English pronunciation model (spaCy) is not ready"),
    ({"env": ["not-ready", "its receipt was written for another lock"]}, "its receipt was written for another lock"),
    ({"imported": ["torch"]}, "imported more than the standard library"),
    ({"root": "/somewhere/else"}, "came from another copy"),
], ids=["weights-missing", "voice-unverified", "nothing-judged", "spacy-missing", "spacy-unjudged", "stale-receipt", "heavy-import",
        "another-copy"])
def test_anything_short_of_a_whole_verified_candidate_is_not_applicable(candidate, monkeypatch, change, expected):
    _with_gate_kokoro(monkeypatch)  # whatever the gate's interpreter holds
    applicable, why = tts.kokoro_applicable(candidate, facts_of=lambda root: _ready(root, **change))
    assert not applicable and expected in why, why


def test_modules_read_from_another_copy_are_refused(candidate, tmp_path):
    facts = _ready(candidate, modules=[str(tmp_path / "primary" / "src" / "act" / "runtime" / "env" / "kokoro_env.py")])
    applicable, why = tts.kokoro_judgement(facts, candidate)
    assert not applicable and "came from another copy" in why


def test_an_unanswerable_probe_is_not_applicable_with_its_reason(candidate):
    def broken(root):
        raise RuntimeError("exit 1: ModuleNotFoundError: No module named 'shared'")

    applicable, why = tts.kokoro_applicable(candidate, facts_of=broken)
    assert not applicable and "could not be read" in why and "ModuleNotFoundError" in why


# --------------------------------------------------------------------------------------------------------------------- #
#  What the probe may do, and what the journey still proves
# --------------------------------------------------------------------------------------------------------------------- #
def test_the_probe_asks_production_readiness_only_and_never_touches_the_engine():
    source = tts._KOKORO_PROBE
    imports = sorted(line.strip() for line in source.splitlines() if line.strip().startswith(("import ", "from ")))
    assert imports == ["from act.runtime import support as rs", "from act.runtime.env import kokoro_env",
                       "from act.runtime.setup import model_assets as assets", "from pathlib import Path", "import json, sys"], imports
    # (v0.9.0 P01-B: the app folder is asked of act.runtime.support, which replaced qwen3_runtime's repo_root)
    for forbidden in ("KPipeline", "torch", "build(", "acquire", "record_verified", "download", "synth", "subprocess"):
        assert forbidden not in source, forbidden
    caller = inspect.getsource(tts.kokoro_facts)
    assert '"-I", "-B"' in caller and "sys.executable" in caller


def test_the_journey_still_requires_real_audio_from_the_real_engine_on_both_platforms():
    sys.path.insert(0, str(GATE_DIR))
    try:
        from journeys.common import SCENARIOS  # what the runner loads (registered when journeys.tts is imported)
    finally:
        sys.path.remove(str(GATE_DIR))
    scenario = SCENARIOS["tts.kokoro-local"]
    assert scenario.applicable is tts.kokoro_applicable and scenario.tool == "tts-audiobook"
    body = inspect.getsource(tts.kokoro)
    for check in ('wait_for_job(session, TOOL, timeout=360), "SUCCEEDED"', '"one MP3", len(outputs), 1', "3.0 <= seconds <= 30.0",
                  "level > 0.01", "rate == 160000", "real_model_cache=str(MODEL_CACHE)", "context.require_unchanged(before)"):
        assert check in body, check
