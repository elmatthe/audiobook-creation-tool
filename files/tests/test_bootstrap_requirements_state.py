"""v0.6.1 Plan 4 Phase 12 remediation — the requirements-drift upgrade path.

**The defect this file pins down.** ``Setup_and_Run-audiobook-creation-tool.bat``
treats the mere existence of ``.venv\\Scripts\\pythonw.exe`` as proof that setup is
current, and hands off to ``bootstrap.py --launch-only``. That path health-checked
**Kokoro only**. So an environment built before a dependency was pinned stayed
"valid" forever: the Phase 12 manual matrix found a perfectly working ``.venv``
that silently had no ``chatterbox-tts`` and no ``pillow-heif``, leaving the local
voices and HEIC support unavailable with nothing anywhere saying why. Only
deleting the whole environment by hand fixed it.

**The contract.** An environment is bound to the exact base project and lock
(``pyproject.toml`` + ``uv.lock``; until v0.8.1 ``scripts/requirements.txt``, retired
in v0.8.2 Phase 6) it was last successfully reconciled against, by content hash.
Launch compares the two:

* stamp matches  -> fast path, no pip, no cost;
* stamp missing  -> an older environment, reconcile **once**;
* stamp differs  -> pins changed, reconcile;
* reconcile fails -> no stamp is written, the truth is reported, and the app still
  opens so Edge TTS keeps working.

The stamp lives **inside the venv**, which is deliberate: it is disposable local
state, it is never tracked, and it travels with the environment when a directory is
renamed — so swapping an old venv back in is correctly detected as stale.

Nothing here installs anything, downloads weights or touches a real environment.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from act.runtime.bootstrap import bootstrap  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


@pytest.fixture
def fake_env(monkeypatch, tmp_path):
    """A disposable venv + base project, fully detached from the real ones.

    v0.8.2 Phase 4: the pins are the base project (``pyproject.toml``) and its lock (``uv.lock``); ``reqs`` is the
    lock, whose content stands in for "the pins" in every test below. The receipt also binds to the managed
    interpreter's uv BUILD stamp, which a test reports as the pinned one."""
    # v0.9.0 P03-C: env/.venv of an app folder of the test's own, which holds the engine lease every setup takes.
    venv = tmp_path / "env" / ".venv"
    (venv / "Scripts").mkdir(parents=True)
    monkeypatch.setattr(bootstrap, "REPO_ROOT", tmp_path)
    project = tmp_path / "pyproject.toml"
    project.write_text('[project]\nname = "audiobook-creation-tool"\n', encoding="utf-8")
    reqs = tmp_path / "uv.lock"
    reqs.write_text("pillow==12.2.0\nedge-tts==7.2.8\n", encoding="utf-8")
    monkeypatch.setattr(bootstrap, "VENV_DIR", venv)
    monkeypatch.setattr(bootstrap, "PYPROJECT_FILE", project)
    monkeypatch.setattr(bootstrap, "UV_LOCK_FILE", reqs)
    monkeypatch.setattr(bootstrap, "PROFILE_FILE", tmp_path / "environment-profile.json")
    monkeypatch.setattr(bootstrap.uv_runner, "interpreter_build",
                        lambda root, platform=None: bootstrap.uv_runner.PYTHON_BUILD)
    return SimpleNamespace(venv=venv, reqs=reqs, project=project, tmp=tmp_path)


class _Log:
    def __init__(self) -> None:
        self.lines: list[str] = []

    def line(self, text: str) -> None:
        self.lines.append(text)

    @property
    def text(self) -> str:
        return "\n".join(self.lines)


# --------------------------------------------------------------------------- #
# A. The fingerprint itself
# --------------------------------------------------------------------------- #
def test_the_fingerprint_is_deterministic(fake_env):
    assert bootstrap.requirements_fingerprint() == bootstrap.requirements_fingerprint()


def test_the_fingerprint_changes_when_a_pin_changes(fake_env):
    before = bootstrap.requirements_fingerprint()
    fake_env.reqs.write_text("pillow==12.2.0\nedge-tts==7.2.9\n", encoding="utf-8")
    assert bootstrap.requirements_fingerprint() != before


def test_the_fingerprint_changes_when_a_package_is_added(fake_env):
    before = bootstrap.requirements_fingerprint()
    fake_env.reqs.write_text(
        "pillow==12.2.0\nedge-tts==7.2.8\npillow-heif==1.5.0\n", encoding="utf-8")
    assert bootstrap.requirements_fingerprint() != before


def test_a_missing_requirements_file_does_not_raise(fake_env):
    fake_env.reqs.unlink()
    assert bootstrap.requirements_fingerprint() == ""


# --------------------------------------------------------------------------- #
# B. Where the stamp lives
# --------------------------------------------------------------------------- #
def test_the_stamp_lives_inside_the_disposable_environment(fake_env):
    assert bootstrap.requirements_state_path().is_relative_to(fake_env.venv)


def test_the_stamp_is_not_a_tracked_repository_file():
    """The real path must sit under the gitignored .venv, never in the tree."""
    assert bootstrap.requirements_state_path().is_relative_to(bootstrap.VENV_DIR)
    tracked = REPO_ROOT / ".gitignore"
    assert ".venv/" in tracked.read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# C. Deciding whether to reconcile
# --------------------------------------------------------------------------- #
def test_an_environment_with_no_stamp_needs_reconciling(fake_env):
    """C. First launch after an older version — reconcile once, not forever."""
    assert bootstrap.requirements_are_current() is False


def test_a_matching_stamp_is_current(fake_env):
    bootstrap.record_requirements_state()
    assert bootstrap.requirements_are_current() is True


def test_a_stamp_from_different_requirements_is_stale(fake_env):
    bootstrap.record_requirements_state()
    fake_env.reqs.write_text(
        "pillow==12.2.0\nedge-tts==7.2.8\nchatterbox-tts==0.1.7\n", encoding="utf-8")
    assert bootstrap.requirements_are_current() is False


def test_a_corrupt_stamp_is_treated_as_stale_rather_than_crashing(fake_env):
    bootstrap.requirements_state_path().write_text("not json{", encoding="utf-8")
    assert bootstrap.requirements_are_current() is False


def test_a_stamp_without_the_expected_key_is_treated_as_stale(fake_env):
    bootstrap.requirements_state_path().write_text(
        json.dumps({"something_else": 1}), encoding="utf-8")
    assert bootstrap.requirements_are_current() is False


def test_the_stamp_records_the_fingerprint_it_was_written_for(fake_env):
    bootstrap.record_requirements_state()
    payload = json.loads(bootstrap.requirements_state_path().read_text(encoding="utf-8"))
    assert payload["requirements_sha256"] == bootstrap.requirements_fingerprint()


# --------------------------------------------------------------------------- #
# D. Reconciliation behaviour
# --------------------------------------------------------------------------- #
@pytest.fixture
def install_spy(monkeypatch):
    calls = {"pip": 0, "validate": 0, "pip_ok": True, "validate_ok": True}

    def fake_pip(log):
        calls["pip"] += 1
        return calls["pip_ok"]

    def fake_validate(log):
        calls["validate"] += 1
        return calls["validate_ok"]

    monkeypatch.setattr(bootstrap, "install_requirements", fake_pip)
    monkeypatch.setattr(bootstrap, "validate_installed_packages", fake_validate)
    return calls


def test_a_current_environment_runs_no_pip_at_all(fake_env, install_spy):
    """A. Current environment — fast launch stays fast."""
    bootstrap.record_requirements_state()
    ok, _msg = bootstrap.ensure_requirements_current(_Log())
    assert ok is True
    assert install_spy["pip"] == 0


def test_a_stale_environment_reconciles_exactly_once(fake_env, install_spy):
    """B. Requirements changed — one truthful reconciliation."""
    ok, _msg = bootstrap.ensure_requirements_current(_Log())
    assert ok is True
    assert install_spy["pip"] == 1
    assert install_spy["validate"] == 1


def test_reconciliation_installs_from_the_base_project_and_its_lock(fake_env, monkeypatch):
    seen: list[tuple] = []

    def fake_pip(log):
        seen.append((bootstrap.PYPROJECT_FILE, bootstrap.UV_LOCK_FILE))
        return True

    monkeypatch.setattr(bootstrap, "install_requirements", fake_pip)
    monkeypatch.setattr(bootstrap, "validate_installed_packages", lambda log: True)
    bootstrap.ensure_requirements_current(_Log())
    assert seen == [(fake_env.project, fake_env.reqs)]


def test_a_changed_base_project_is_drift_too(fake_env):
    bootstrap.record_requirements_state()
    fake_env.project.write_text('[project]\nname = "audiobook-creation-tool"\nversion = "9"\n', encoding="utf-8")
    assert bootstrap.requirements_are_current() is False


def test_line_endings_alone_are_not_drift(fake_env):
    """A checkout with CRLF working copies (core.autocrlf) is the same lock."""
    fake_env.reqs.write_bytes(b"pillow==12.2.0\nedge-tts==7.2.8\n")
    bootstrap.record_requirements_state()
    fake_env.reqs.write_bytes(b"pillow==12.2.0\r\nedge-tts==7.2.8\r\n")
    assert bootstrap.requirements_are_current() is True


def test_the_receipt_binds_the_lock_the_interpreter_and_the_profile(fake_env):
    bootstrap.record_requirements_state(distributions=["b==2", "a==1"], health={"imports": "ok"})
    receipt = bootstrap.read_receipt()
    assert receipt["manager"] == "uv" and receipt["uv"] == bootstrap.uv_runner.UV_VERSION
    assert receipt["profile"] == "user" and receipt["distributions"] == ["a==1", "b==2"]
    interpreter = receipt["interpreter"]
    pins = bootstrap.uv_runner.pins()
    assert interpreter["build"] == bootstrap.uv_runner.PYTHON_BUILD
    assert interpreter["archive_sha256"] == pins.python_sha256
    assert interpreter["sys_version"] == pins.python_sys_version
    assert interpreter["home"] == str(bootstrap.uv_runner.managed_venv_home(bootstrap.REPO_ROOT))
    assert set(interpreter) == {"home", "build", "archive_sha256", "sys_version"}, "every field it records is checked"
    assert bootstrap.receipt_distributions() == ("a==1", "b==2")


def test_a_different_interpreter_build_makes_the_receipt_stale(fake_env, monkeypatch):
    bootstrap.record_requirements_state()
    monkeypatch.setattr(bootstrap.uv_runner, "interpreter_build", lambda root, platform=None: "20250101")
    assert bootstrap.requirements_are_current() is False
    monkeypatch.setattr(bootstrap.uv_runner, "interpreter_build", lambda root, platform=None: None)
    assert bootstrap.requirements_are_current() is False, "no managed interpreter is never 'current'"


def test_a_profile_change_makes_the_receipt_stale_and_dev_is_never_inferred(fake_env):
    bootstrap.record_requirements_state()
    assert bootstrap.selected_profile() == "user"
    bootstrap.select_profile("dev")
    assert bootstrap.selected_profile() == "dev"
    assert bootstrap.requirements_are_current() is False
    bootstrap.record_requirements_state()
    assert bootstrap.requirements_are_current() is True
    bootstrap.select_profile("user")
    assert not bootstrap.PROFILE_FILE.exists() and bootstrap.requirements_are_current() is False
    bootstrap.PROFILE_FILE.write_text("{not json", encoding="utf-8")
    assert bootstrap.selected_profile() == "user", "an unreadable choice is the user profile"


def test_an_older_stamp_format_is_not_a_receipt(fake_env):
    """A v0.8.1 ``requirements_sha256``-only stamp (pip era) never passes for a uv receipt."""
    bootstrap.requirements_state_path().write_text(
        json.dumps({"requirements_sha256": bootstrap.requirements_fingerprint()}), encoding="utf-8")
    assert bootstrap.read_receipt() is None
    assert bootstrap.requirements_are_current() is False


def test_the_receipt_is_withdrawn_before_anything_is_installed(fake_env, monkeypatch):
    bootstrap.record_requirements_state()
    bootstrap.record_import_proof("3.12.15")
    seen: list[bool] = []

    def fake_install(log):
        seen.append(bootstrap.requirements_state_path().exists() or bootstrap.import_proof_path().exists())
        return False

    monkeypatch.setattr(bootstrap, "install_requirements", fake_install)
    ok, _reason = bootstrap.reconcile_requirements(_Log())
    assert ok is False and seen == [False]
    assert not bootstrap.requirements_state_path().exists()


def test_after_a_successful_repair_the_next_launch_is_fast(fake_env, install_spy):
    """D. Successful repair -> future launches return to the fast path."""
    bootstrap.ensure_requirements_current(_Log())
    assert install_spy["pip"] == 1
    bootstrap.ensure_requirements_current(_Log())
    assert install_spy["pip"] == 1, "a reconciled environment must not reinstall"


def test_a_failed_pip_writes_no_stamp_and_reports_truthfully(fake_env, install_spy):
    """E. Failed repair — never claim the environment is current."""
    install_spy["pip_ok"] = False
    ok, msg = bootstrap.ensure_requirements_current(_Log())
    assert ok is False
    assert not bootstrap.requirements_state_path().exists()
    assert msg


def test_a_failed_validation_writes_no_stamp(fake_env, install_spy):
    install_spy["validate_ok"] = False
    ok, _msg = bootstrap.ensure_requirements_current(_Log())
    assert ok is False
    assert not bootstrap.requirements_state_path().exists()


def test_a_failed_repair_is_retried_on_the_next_launch(fake_env, install_spy):
    install_spy["pip_ok"] = False
    bootstrap.ensure_requirements_current(_Log())
    bootstrap.ensure_requirements_current(_Log())
    assert install_spy["pip"] == 2, "a failure must not be remembered as success"


def test_reconciliation_never_downloads_the_chatterbox_model(fake_env, monkeypatch):
    """F. Package repair and the ~3.9 GiB model download stay separate."""
    # v0.7.0: the bootstrap has no model download at all any more (the consented setup worker owns it).
    for gone in ("predownload_chatterbox", "predownload_kokoro", "warmup_kokoro_pipeline", "warmup_chatterbox"):
        assert not hasattr(bootstrap, gone), gone
    monkeypatch.setattr(bootstrap, "install_requirements", lambda log: True)
    monkeypatch.setattr(bootstrap, "validate_installed_packages", lambda log: True)
    monkeypatch.setattr(bootstrap.subprocess, "Popen", lambda *a, **k: pytest.fail("a model download was started"))
    bootstrap.ensure_requirements_current(_Log())


def test_reconciliation_never_deletes_or_recreates_the_environment(
        fake_env, install_spy):
    """A changed pin must never cost the user their whole environment."""
    marker = fake_env.venv / "Scripts" / "sentinel.txt"
    marker.write_text("keep me", encoding="utf-8")
    bootstrap.ensure_requirements_current(_Log())
    assert marker.read_text(encoding="utf-8") == "keep me"


def test_a_missing_requirements_file_is_not_treated_as_drift(fake_env, install_spy):
    """No requirements file means nothing to reconcile — never loop on pip."""
    fake_env.reqs.unlink()
    ok, _msg = bootstrap.ensure_requirements_current(_Log())
    assert ok is True
    assert install_spy["pip"] == 0


# --------------------------------------------------------------------------- #
# E. Wiring — the launch path actually consults it
# --------------------------------------------------------------------------- #
def test_the_launch_path_reconciles_requirements_before_launching():
    import ast

    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef)
              and n.name == "_launch_with_kokoro_healthcheck")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "ensure_requirements_current" in called
    assert "launch_gui" in called


def test_setup_records_the_stamp_only_after_packages_validate():
    """run_setup owns no stamping of its own — it delegates to the one owner.

    This replaces a guard that asserted only that the *text*
    "validate_installed_packages" appeared before the *text*
    "record_requirements_state()" inside run_setup. That ordering was equally
    true of the defect it was supposed to catch: the call was there, in the right
    order, and its result was thrown away. Textual order is not a safety
    property. The behavioural proof lives in section G below; this states the
    structural half on the parsed tree.
    """
    import ast

    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef) and n.name == "run_setup")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "reconcile_requirements" in called
    assert "record_requirements_state" not in called
    assert "validate_installed_packages" not in called


def test_kokoro_self_heal_is_still_wired_into_launch():
    """G. Existing Kokoro behaviour remains intact."""
    import ast

    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    tree = ast.parse(src)
    fn = next(n for n in ast.walk(tree)
              if isinstance(n, ast.FunctionDef)
              and n.name == "_launch_with_kokoro_healthcheck")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    # v0.8.2 Phase 5C: the launch's Kokoro check is its own function (the Kokoro engine has its own environment).
    assert "_check_kokoro_engine" in called
    check = next(n for n in ast.walk(tree)
                 if isinstance(n, ast.FunctionDef) and n.name == "_check_kokoro_engine")
    assert "kokoro_is_healthy" in {n.func.id for n in ast.walk(check)
                                   if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "ensure_kokoro_installed" in str(ast.dump(check))


def test_the_batch_launcher_does_not_hard_code_a_requirements_hash():
    """Dependency truth stays in the locked base project and bootstrap, not the .bat."""
    bat = (REPO_ROOT / "Setup_and_Run-audiobook-creation-tool.bat").read_text(
        encoding="utf-8", errors="replace")
    assert "sha256" not in bat.lower()
    assert "requirements" not in bat.lower() or "pip" not in bat.lower()


# --------------------------------------------------------------------------- #
# F. The concrete Phase 12 scenario
# --------------------------------------------------------------------------- #
def test_a_pre_pillow_heif_environment_is_detected_as_stale(fake_env, install_spy):
    """H. The exact upgrade the maintainer hit: a new pin appears."""
    bootstrap.record_requirements_state()
    assert bootstrap.requirements_are_current() is True
    fake_env.reqs.write_text(
        "pillow==12.2.0\nedge-tts==7.2.8\npillow-heif==1.5.0\n"
        "chatterbox-tts==0.1.7\n", encoding="utf-8")
    assert bootstrap.requirements_are_current() is False
    ok, _msg = bootstrap.ensure_requirements_current(_Log())
    assert ok is True and install_spy["pip"] == 1
    assert bootstrap.requirements_are_current() is True


# --------------------------------------------------------------------------- #
# G. run_setup obeys the SAME invariant as the drift path (PRE-PLAN-6 defect C2)
#
# The drift path was always correct. ``run_setup`` was not: it called
# ``validate_installed_packages(log)`` for its side effects, threw the boolean
# away, and stamped unconditionally. A first run whose package installed but did
# not import was therefore recorded as healthy forever -- ``requirements_are_current()``
# returned True on every later launch, so the reconcile never ran again and
# nothing re-probed the required imports.
#
# These are behavioural. The old guard asserted only that the text
# "validate_installed_packages" appeared before the text
# "record_requirements_state()" in the source, which is true of the defect too.
# --------------------------------------------------------------------------- #
@pytest.fixture
def setup_steps(monkeypatch, fake_env):
    """Stub every run_setup stage except the requirements work under test.

    ``fake_env`` is what keeps this honest: it redirects ``VENV_DIR`` at the
    module level, so the stamp these tests write lands in ``tmp_path`` and never
    in the developer's real ``.venv``.
    """
    monkeypatch.setattr(bootstrap, "find_suitable_python",
                        lambda log, prefer_tk=True: ["py", "-3.12"])
    monkeypatch.setattr(bootstrap, "_interp_version_argv", lambda argv: (3, 12))
    monkeypatch.setattr(bootstrap, "preflight_report", lambda py, log: {})
    monkeypatch.setattr(bootstrap, "_create_validated_venv",
                        lambda py, log, headless, txn=None: True)
    monkeypatch.setattr(bootstrap, "ensure_ffmpeg", lambda log: True)
    # The sentence-data step writes into the real checkout (files/runtime-data/nltk_data), which fake_env does not
    # redirect: on a fresh tree it created that folder and tripped the session's write guard (v0.8.x P1A D3).
    monkeypatch.setattr(bootstrap, "fetch_sentence_data", lambda log: True)
    return fake_env


def _setup() -> tuple[bool, str]:
    return bootstrap.run_setup(lambda *a: None, _Log())


def test_setup_writes_no_stamp_when_validation_fails(setup_steps, install_spy):
    """The defect, stated as behaviour: pip fine, imports broken, stamped anyway."""
    install_spy["validate_ok"] = False

    ok, msg = _setup()

    assert ok is False
    assert "import" in msg.lower()
    assert not bootstrap.requirements_state_path().exists()
    assert bootstrap.requirements_are_current() is False


def test_setup_writes_no_stamp_when_pip_fails(setup_steps, install_spy):
    install_spy["pip_ok"] = False

    ok, _msg = _setup()

    assert ok is False
    assert install_spy["validate"] == 0  # never validate what pip did not install
    assert not bootstrap.requirements_state_path().exists()


def test_setup_writes_one_correct_stamp_when_both_succeed(setup_steps, install_spy):
    ok, _msg = _setup()

    assert ok is True
    assert install_spy["pip"] == 1 and install_spy["validate"] == 1
    payload = json.loads(
        bootstrap.requirements_state_path().read_text(encoding="utf-8"))
    assert payload["requirements_sha256"] == bootstrap.requirements_fingerprint()
    assert bootstrap.requirements_are_current() is True


def test_a_setup_whose_validation_failed_is_retried_on_the_next_run(
        setup_steps, install_spy):
    """No stamp means the next invocation tries again instead of skipping."""
    install_spy["validate_ok"] = False
    assert _setup()[0] is False
    assert bootstrap.requirements_are_current() is False

    install_spy["validate_ok"] = True
    assert _setup()[0] is True
    assert bootstrap.requirements_are_current() is True


def test_setup_never_reaches_the_stamp_writer_when_validation_fails(
        setup_steps, install_spy, monkeypatch):
    """Not merely 'no file' -- the writer is not called at all."""
    calls: list[int] = []
    monkeypatch.setattr(bootstrap, "record_requirements_state",
                        lambda *a, **k: calls.append(1))
    install_spy["validate_ok"] = False

    assert _setup()[0] is False
    assert calls == []


def test_one_function_owns_pip_validation_and_the_stamp():
    """Structural, via AST: no second call site can reintroduce the bypass.

    Asserted on the parsed tree, never on source substrings or their ordering. v0.8.2 Phase 4: the shared tail
    ``_prove_and_record`` (RECORD proof, import proof, receipt) is the one writer; only the full reconcile and the
    targeted repair reach it, and both withdraw the receipt first.
    """
    import ast

    tree = ast.parse(Path(bootstrap.__file__).read_text(encoding="utf-8"))

    def callers(name):
        return sorted(
            n.name for n in ast.walk(tree)
            if isinstance(n, ast.FunctionDef)
            and any(isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == name
                    for c in ast.walk(n)))

    assert callers("record_requirements_state") == ["_prove_and_record"]
    assert callers("_prove_and_record") == ["reconcile_requirements", "repair_base_packages"]
    for owner in ("reconcile_requirements", "repair_base_packages"):
        fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == owner)
        body = [s for s in fn.body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
        first = body[0]
        assert (isinstance(first, ast.Expr) and isinstance(first.value, ast.Call)
                and isinstance(first.value.func, ast.Name) and first.value.func.id == "invalidate_receipt"), owner


# --------------------------------------------------------------------------- #
# H. A matching fingerprint is not a health claim
#
# The fingerprint answers "which pins was this environment reconciled against?".
# It cannot answer "are those packages still here?" -- a required package that
# was never installed, or that has been removed since, leaves the hash untouched.
# Before this, the drift gate short-circuited on the matching hash and nothing on
# the launch path ever looked at REQUIRED_IMPORTS again.
#
# The probe is deliberately *presence* (find_spec), not proof of importability.
# Measured on HOME-PC against the real 3.12.10 venv, median of five: presence of
# all seven in one subprocess ~32 ms; a real import of the same seven ~6 970 ms,
# dominated by torch arriving through chatterbox. The real proof therefore stays
# where its cost is justified -- setup, reconciliation and repair.
# --------------------------------------------------------------------------- #
def test_a_present_module_set_probes_clean(monkeypatch, tmp_path):
    # v0.9.0 P02-B-R2: this interpreter is only a stand-in Python; it must not be the app environment's own
    # (whose every run is refused unless this copy's ownership record names it).
    monkeypatch.setattr(bootstrap, "VENV_DIR", tmp_path / ".venv")
    monkeypatch.setattr(bootstrap, "REQUIRED_IMPORTS", ["json"])
    ok, detail = bootstrap.required_modules_present(Path(sys.executable))
    assert ok is True and detail == "ok"


def test_a_missing_module_is_a_decisive_negative(monkeypatch, tmp_path):
    # v0.9.0 P02-B-R2: this interpreter is only a stand-in Python; it must not be the app environment's own
    # (whose every run is refused unless this copy's ownership record names it).
    monkeypatch.setattr(bootstrap, "VENV_DIR", tmp_path / ".venv")
    """find_spec proves absence even though it cannot prove importability."""
    monkeypatch.setattr(bootstrap, "REQUIRED_IMPORTS",
                        ["json", "definitely_not_installed_xyz"])
    ok, detail = bootstrap.required_modules_present(Path(sys.executable))
    assert ok is False
    assert "definitely_not_installed_xyz" in detail


def test_a_probe_that_cannot_run_is_not_treated_as_missing(monkeypatch):
    """An unrunnable probe is absence of evidence, not evidence of absence."""
    def boom(*a, **k):
        raise OSError("blocked")

    # The probe cannot be started: Windows runs it through ``subprocess.run``; a contained POSIX setup (v0.8.x P5-C:
    # ``Owner.run_python`` no longer goes through ``subprocess.run``) creates it with ``subprocess.Popen``.
    monkeypatch.setattr(bootstrap.subprocess, "run", boom)
    monkeypatch.setattr(bootstrap.subprocess, "Popen", boom)
    ok, detail = bootstrap.required_modules_present(Path(sys.executable))
    assert ok is True
    assert "probe unavailable" in detail


def test_presence_and_importability_are_not_the_same_claim():
    """Stated once, in the code, so a later reader cannot conflate them."""
    doc = bootstrap.required_modules_present.__doc__ or ""
    assert "not" in doc.lower() and "proof" in doc.lower()


def test_a_fingerprint_match_no_longer_hides_a_missing_package(fake_env,
                                                               install_spy,
                                                               monkeypatch):
    """The whole point: current pins, absent package, repair still happens."""
    bootstrap.record_requirements_state()
    assert bootstrap.requirements_are_current() is True

    ok, msg = bootstrap.repair_missing_requirements(_Log(), "MISSING:pydub")

    assert ok is True
    assert install_spy["pip"] == 1 and install_spy["validate"] == 1
    assert "repair" in msg.lower()


def test_repairing_a_missing_package_still_obeys_the_stamp_invariant(
        fake_env, install_spy):
    """Bypassing the fingerprint gate does not bypass the proof."""
    install_spy["validate_ok"] = False

    ok, _msg = bootstrap.repair_missing_requirements(_Log(), "MISSING:pydub")

    assert ok is False
    assert not bootstrap.requirements_state_path().exists()


def test_the_launch_path_checks_presence_when_the_pins_already_match():
    """Wiring, on the parsed tree rather than on source text."""
    import ast

    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef)
              and n.name == "_launch_with_kokoro_healthcheck")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "required_modules_present" in called
    assert "repair_missing_requirements" in called
    # The existing behaviour it must not have displaced.
    assert "ensure_requirements_current" in called
    assert "_check_kokoro_engine" in called  # v0.8.2 Phase 5C: where kokoro_is_healthy is called now
    assert "launch_gui" in called


# --------------------------------------------------------------------------- #
# I. Present is not importable (PRE-PLAN-6 Phase 1 remediation)
#
# Section H closed the "current stamp, module absent" hole with a find_spec
# presence probe. That probe cannot close the neighbouring one: a module whose
# spec resolves perfectly but whose *import* raises -- a damaged native
# extension, a missing DLL dependency, a package whose import-time
# initialisation blows up. None of those changes the lock, so the
# fingerprint still matches and presence still says yes.
#
# The authority for that question is a real import, and the reason it is not on
# every launch is cost: measured on the real 3.12.10 venv, median of five, net
# of a 30 ms interpreter start -- chatterbox ~5895 ms on its own (torch), nltk
# ~994, edge_tts ~500, fitz ~66, pydub ~26, mutagen ~14, PIL ~1. So the proof is
# recorded when it succeeds and re-established on a bounded schedule, which is
# what stops a matching fingerprint from hiding a broken import indefinitely.
# --------------------------------------------------------------------------- #
def test_a_module_that_imports_is_proved(fake_env, monkeypatch):
    monkeypatch.setattr(bootstrap, "REQUIRED_IMPORTS", ["json", "pathlib"])
    ok, detail, version = bootstrap.prove_required_imports(Path(sys.executable))
    assert ok is True
    assert detail == "ok"
    assert version.startswith("3.")


def test_a_module_with_a_spec_that_cannot_import_is_caught(fake_env, monkeypatch,
                                                           tmp_path):
    """The exact gap: find_spec succeeds, the import raises.

    A real package on disk whose module body raises -- the shape of a damaged
    native extension -- so this is proved against a real interpreter rather than
    a stub.
    """
    site = tmp_path / "site"
    (site / "phase1_broken_pkg").mkdir(parents=True)
    (site / "phase1_broken_pkg" / "__init__.py").write_text(
        "raise ImportError('the native extension is damaged')", encoding="utf-8")
    monkeypatch.setattr(bootstrap, "REQUIRED_IMPORTS", ["phase1_broken_pkg"])
    monkeypatch.setenv("PYTHONPATH", str(site))

    # Presence is satisfied -- which is precisely why presence is not enough.
    present, _ = bootstrap.required_modules_present(Path(sys.executable))
    assert present is True

    ok, detail, _ = bootstrap.prove_required_imports(Path(sys.executable))

    assert ok is False
    assert "phase1_broken_pkg" in detail
    assert "damaged" in detail


def test_a_proof_probe_that_cannot_run_is_not_a_finding(fake_env, monkeypatch):
    """Tri-state: unable to prove is not the same as proved broken."""
    def boom(*a, **k):
        raise OSError("blocked")

    monkeypatch.setattr(bootstrap.subprocess, "run", boom)
    monkeypatch.setattr(bootstrap.subprocess, "Popen", boom)  # a contained POSIX setup creates it so (v0.8.x P5-C)
    ok, detail, _ = bootstrap.prove_required_imports(Path(sys.executable))
    assert ok is None
    assert "probe unavailable" in detail


# --- the recorded proof ---------------------------------------------------- #
def test_an_environment_with_no_proof_is_not_current(fake_env):
    assert bootstrap.import_proof_is_current() is False


def test_a_fresh_proof_is_current(fake_env):
    bootstrap.record_import_proof("3.12.10")
    assert bootstrap.import_proof_is_current() is True


def test_a_proof_for_different_pins_is_not_current(fake_env):
    bootstrap.record_import_proof("3.12.10")
    fake_env.reqs.write_text("pillow==12.2.0\nedge-tts==7.2.9\n", encoding="utf-8")
    assert bootstrap.import_proof_is_current() is False


def test_a_proof_older_than_the_window_is_not_current(fake_env):
    """The bound that stops a broken import hiding forever behind good pins."""
    bootstrap.record_import_proof("3.12.10")
    payload = json.loads(bootstrap.import_proof_path().read_text(encoding="utf-8"))
    payload["proved_at"] -= (bootstrap.IMPORT_PROOF_MAX_AGE_DAYS * 86400) + 60
    bootstrap.import_proof_path().write_text(json.dumps(payload), encoding="utf-8")

    assert bootstrap.import_proof_is_current() is False


def test_a_proof_from_the_future_is_not_trusted(fake_env):
    """A clock that moved backwards must not grant an unbounded proof."""
    bootstrap.record_import_proof("3.12.10")
    payload = json.loads(bootstrap.import_proof_path().read_text(encoding="utf-8"))
    payload["proved_at"] += 86400 * 365
    bootstrap.import_proof_path().write_text(json.dumps(payload), encoding="utf-8")

    assert bootstrap.import_proof_is_current() is False


def test_a_corrupt_proof_is_treated_as_absent(fake_env):
    bootstrap.import_proof_path().write_text("not json{", encoding="utf-8")
    assert bootstrap.import_proof_is_current() is False


def test_the_proof_lives_beside_the_stamp_and_is_a_separate_record(fake_env):
    """Two records, two questions -- the stamp is not overloaded."""
    assert bootstrap.import_proof_path().is_relative_to(fake_env.venv)
    assert bootstrap.import_proof_path() != bootstrap.requirements_state_path()


def test_a_successful_reconcile_records_both_the_stamp_and_the_proof(
        fake_env, install_spy):
    """validate_installed_packages just imported everything, so say so."""
    ok, _msg = bootstrap.ensure_requirements_current(_Log())

    assert ok is True
    assert bootstrap.requirements_are_current() is True
    assert bootstrap.import_proof_is_current() is True


def test_a_failed_reconcile_records_no_proof(fake_env, install_spy):
    install_spy["validate_ok"] = False

    ok, _msg = bootstrap.ensure_requirements_current(_Log())

    assert ok is False
    assert not bootstrap.requirements_state_path().exists()
    assert not bootstrap.import_proof_path().exists()
    assert bootstrap.import_proof_is_current() is False


def test_a_broken_import_is_repaired_proved_and_then_recorded(fake_env, install_spy):
    """Detection -> repair -> real proof -> success state, in one round trip.

    The environment is not deleted and the lock is not touched.
    """
    bootstrap.record_requirements_state()          # current pins, no proof yet
    before = fake_env.reqs.read_text(encoding="utf-8")
    assert bootstrap.requirements_are_current() is True
    assert bootstrap.import_proof_is_current() is False

    ok, msg = bootstrap.repair_missing_requirements(
        _Log(), "BROKEN:pydub (ImportError: DLL load failed)")

    assert ok is True
    assert install_spy["pip"] == 1 and install_spy["validate"] == 1
    assert bootstrap.import_proof_is_current() is True
    assert "repair" in msg.lower()
    assert fake_env.reqs.read_text(encoding="utf-8") == before
    assert fake_env.venv.is_dir()


def test_a_failed_repair_leaves_the_environment_retryable(fake_env, install_spy):
    """No false proof, no false stamp, and the next launch tries again."""
    install_spy["validate_ok"] = False

    ok, _msg = bootstrap.repair_missing_requirements(_Log(), "BROKEN:pydub")

    assert ok is False
    assert bootstrap.import_proof_is_current() is False
    assert not bootstrap.requirements_state_path().exists()

    install_spy["validate_ok"] = True
    ok2, _msg2 = bootstrap.repair_missing_requirements(_Log(), "BROKEN:pydub")
    assert ok2 is True
    assert bootstrap.import_proof_is_current() is True


def test_the_launch_path_reproves_imports_and_routes_failures_to_repair():
    """Wiring, on the parsed tree rather than on source text."""
    import ast

    src = Path(bootstrap.__file__).read_text(encoding="utf-8")
    fn = next(n for n in ast.walk(ast.parse(src))
              if isinstance(n, ast.FunctionDef)
              and n.name == "_launch_with_kokoro_healthcheck")
    called = {n.func.id for n in ast.walk(fn)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert "prove_required_imports" in called
    assert "import_proof_is_current" in called
    assert "record_import_proof" in called
    assert "repair_missing_requirements" in called
    # What it must not have displaced.
    assert "required_modules_present" in called
    assert "ensure_requirements_current" in called
    assert "_check_kokoro_engine" in called  # v0.8.2 Phase 5C: where kokoro_is_healthy is called now
    assert "launch_gui" in called
