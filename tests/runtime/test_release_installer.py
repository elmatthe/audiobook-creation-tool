"""v0.7.0 release installer: the consent byte budget, the client, the review panel and Install & Continue.

(v0.9.0 P01-C: the Qwen3 engine's exact wheel list, its earlier wheel store, its model-only/engine-unit installer wiring,
its unit ceilings and its engine probe went with that engine; the shared rules they sat beside stay here. P01-D: the
rules held with Chatterbox Turbo -- a model file lost after the plan, its engine unit's group -- are held with Kokoro.)

Nothing here reaches the network, a real pip or a real engine: downloads come from in-memory responses or the local
test hub, pip and the Tk dialogs are seams, and every write is inside ``tmp_path``.
"""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import pytest

from act.runtime.setup import client
from act.runtime.setup import protocol as proto
from act.runtime.setup import model_assets as assets
from act.runtime.setup import planner as osu
from act.runtime.setup import acquire as osa
from act.runtime import support as runtime_support
from act.features.tts import voice_install

from test_optional_setup_acquisition import (FakePip, acquirer, hub_path, install, no_sleep, server)  # noqa: F401
from test_optional_tts_setup import (K, OV, SESSION, facts, run_main, sandbox, tiny_assets, world)  # noqa: F401

pytestmark = pytest.mark.usefixtures('production_writes_refused')


# --------------------------------------------------------------------------- #
# In-memory HTTP responses
# --------------------------------------------------------------------------- #
class Response(io.BytesIO):
    def __init__(self, data: bytes, *, status: int = 200, length: int | None = None):
        super().__init__(data)
        self.status = status
        self.headers = {"Content-Length": str(len(data) if length is None else length)}
        self.closed_by_caller = False

    def getcode(self):
        return self.status

    def close(self):
        self.closed_by_caller = True
        super().close()


class Served:
    """An opener serving fixed bytes per URL, recording every request."""

    def __init__(self, files: dict[str, bytes]):
        self.files, self.requests, self.responses = files, [], []

    def __call__(self, request):
        self.requests.append(request.full_url)
        response = Response(self.files[request.full_url])
        self.responses.append(response)
        return response


# --------------------------------------------------------------------------- #
# The byte budget at the network door
# --------------------------------------------------------------------------- #
def test_a_response_longer_than_the_budget_is_refused_before_its_body_is_read():
    budget = osa.Budget(10)
    served = Served({"u://big": b"x" * 11})
    opener = osa.ScopedOpener(["u://big"], served, budget)
    with pytest.raises(osa.AcquisitionRefused, match="more than"):
        opener(type("R", (), {"full_url": "u://big"})())
    assert budget.used == 0 and served.responses[0].closed_by_caller


def test_bodies_are_charged_as_they_are_read_and_an_exhausted_budget_sends_no_request():
    budget = osa.Budget(8)
    served = Served({"u://a": b"12345", "u://b": b"123"})
    opener = osa.ScopedOpener(["u://a", "u://b"], served, budget)
    for url in ("u://a", "u://b"):
        with opener(type("R", (), {"full_url": url})()) as response:
            assert response.read1(100)
    assert budget.used == 8
    with pytest.raises(osa.AcquisitionRefused):
        opener(type("R", (), {"full_url": "u://a"})())
    assert served.requests == ["u://a", "u://b"]  # the third request was never sent


def test_a_model_file_lost_after_the_plan_cannot_expand_the_confirmed_download(world, server):
    """P05B Stage 3 reproduction 3: 4 confirmed bytes, a 40-byte file disappears at the lock. (Until v0.9.0 P01-D:
    test_a_chatterbox_file_lost_after_the_plan_cannot_expand_the_confirmed_download, 7 bytes and a 300-byte Chatterbox
    Turbo file; Kokoro's model is the same rule.)"""
    install(world, [K], FakePip(installed="3.8.0"), health={K: True})
    folder = assets.snapshot_dir(assets.kokoro_set())
    (folder / "config.json").unlink()
    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([K], facts=osu.Facts(health={K: True}, python=(3, 12), is_64bit=True,
                                                          package_version=pip.version_of)))
    assert plan["totals"]["download"]["bytes"] == 4

    class Racing(osa.RealAcquirer):
        def acquire(self, plan, consent, **kwargs):
            (folder / "kokoro-v1_0.pth").unlink()  # gone between the worker's plan and the lock
            return super().acquire(plan, consent, **kwargs)

    acq = acquirer(pip)
    racing = Racing(opener=acq.opener, runner=pip, disk_free=lambda p: 10**12, sleep=no_sleep,
                    version_of=pip.version_of)
    _code, result, used = install(world, [K], pip, health={K: True}, acq=racing)
    assert result["state"] == proto.FAILED and "more than" in result["error"]["message"]
    assert used.budget.used <= 4 and not (folder / "kokoro-v1_0.pth").exists()


# --------------------------------------------------------------------------- #
# Engine scope: each remaining engine's environment is acquired only through its own unit
# --------------------------------------------------------------------------- #
def test_the_acquirer_has_no_qwen3_installer_wiring_left():
    """v0.9.0 P01-C: the acquirer's Qwen3 installer seams (``qwen_install``/``qwen_repair``, ``_acquire_qwen``) went with
    the engine; nothing can hand it a Qwen3 installer, and no unit states a ceiling of its own any more."""
    import inspect

    parameters = inspect.signature(osa.RealAcquirer).parameters
    assert not [name for name in parameters if "qwen" in name]
    assert not [name for name in vars(osa.RealAcquirer) if "qwen" in name.lower()]
    with pytest.raises(TypeError):
        osa.RealAcquirer(qwen_install=lambda *a, **k: None)
    assert osa.unit_ceiling("kokoro-model") == 0


def test_each_engine_unit_is_acquired_only_with_its_own_unit_and_in_its_own_group(world, monkeypatch):
    """The installer/unit wiring of the remaining engines: Kokoro's environment is acquired by its own engine unit, ahead
    of its model, in its own group, and OmniVoice's units go to OmniVoice's own installer. (Until v0.9.0 P01-D Chatterbox
    Turbo's engine and model were the second local group.)"""
    calls = []
    acq = osa.RealAcquirer(disk_free=lambda p: 10**13)
    monkeypatch.setattr(acq, "_acquire_local", lambda root, groups, *a, **k: calls.append(("local", groups)))
    monkeypatch.setattr(acq, "_acquire_omnivoice", lambda plan, wanted, *a, **k: calls.append(("omnivoice", wanted)))
    from test_optional_tts_setup import kokoro_engine

    kokoro_engine(world, monkeypatch, state="absent")
    plan = osu.plan_to_json(osu.plan([K], facts=facts(health={K: True}, spacy=True)))
    acq.acquire(plan, osu.consent_for(plan), progress=lambda p: None, cancel_check=lambda: False)
    (kind, groups), = [c for c in calls if c[0] == "local"]
    (kokoro,) = groups  # one local engine, one group
    assert kokoro[0] == osu.KOKORO_ENGINE_UNIT and "spacy-english" in kokoro and "kokoro-model" in kokoro
    assert kokoro.index(osu.KOKORO_ENGINE_UNIT) < kokoro.index("spacy-english")  # the environment, then its model
    assert sorted(kokoro) == sorted(plan["acquire_units"])  # every unit of it, and only its own
    assert not [c for c in calls if c[0] == "omnivoice"]


# --------------------------------------------------------------------------- #
# The client
# --------------------------------------------------------------------------- #
def test_the_clients_consent_has_exactly_the_terms_the_worker_derives(world):
    shown = osu.plan_to_json(osu.plan([K], facts=facts(health={K: True})))
    mine, theirs = client.consent_for(shown), osu.consent_for(shown)
    assert mine.terms_json() == theirs.terms_json() and mine.consent_id != theirs.consent_id
    assert client.acquirable(shown) == (K,) and client.needs_install(shown)
    text = client.disclosure(shown)
    assert "Kokoro: Install" in text and "Total download" in text and "SHA-256" in text


def test_the_disclosure_names_what_cannot_be_installed_and_a_ready_component(world):
    # (until v0.9.0 P01-D the blocked one was a busy Chatterbox Turbo; OmniVoice with no NVIDIA GPU found is now)
    shown = osu.plan_to_json(osu.plan([K, OV], facts=facts(health={K: True}, gpu=False)))
    assert client.blocked(shown) and OV not in client.acquirable(shown) and K in client.acquirable(shown)
    assert "cannot be installed now" in client.disclosure(shown)


def test_voice_components_map_by_stable_identity():
    assert voice_install.component_for("kokoro", "af_heart") == proto.KOKORO
    assert voice_install.component_for("omnivoice", "omnivoice-female-1") == proto.OMNIVOICE
    # v0.9.0 P01-C / P01-D: the retired Qwen3 and Chatterbox Turbo identities have no component (they mapped to the
    # removed components)
    assert voice_install.component_for("qwen3", "qwen3-aiden") is None
    assert voice_install.component_for("qwen3", "qwen3-male-4") is None
    assert voice_install.component_for("chatterbox", "chatterbox-female-1") is None
    assert voice_install.component_for("chatterbox", "anything") is None
    assert voice_install.component_for("edge", "en-US-SteffanNeural") is None
    assert voice_install.installable("kokoro", "af_heart", "a reference recording is missing") is None
    assert voice_install.installable("kokoro", "af_heart", "The Kokoro voices are not installed") == proto.KOKORO


# --------------------------------------------------------------------------- #
# The review panel (Tk)
# --------------------------------------------------------------------------- #
tk = pytest.importorskip("tkinter")
from test_tts_importing import make_panel, output_base, tk_root  # noqa: E402,F401
from test_tts_jobs import accept, direct_panel  # noqa: E402,F401


def _pump(widget, until, limit=400):
    import time
    for _ in range(limit):
        widget.update()
        if until():
            return
        time.sleep(0.01)
    pytest.fail("the panel never reached the expected state")


def _needs_install_plan(world):
    return osu.plan_to_json(osu.plan([K], facts=facts(health={K: True})))


def test_the_panel_installs_once_after_one_click_and_never_on_skip(world, tk_root):  # noqa: F811
    from act.ui.setup_panel import OptionalSetupPanel
    plan = _needs_install_plan(world)
    installs, outcomes = [], []

    def run_plan(root, components, **kwargs):
        return {"state": proto.SUCCEEDED, "plan": plan, "error": None}

    def run_install(root, shown, consent, **kwargs):
        installs.append(consent.consent_id)
        return {"state": proto.SUCCEEDED, "plan": None, "error": None, "verified": [K]}

    view = OptionalSetupPanel(tk_root, world, [K], on_done=outcomes.append, run_plan=run_plan,
                              run_install=run_install)
    view.start()
    _pump(view, lambda: view.state == "review")
    assert installs == []  # reviewing is not installing
    view._confirm()
    view._confirm()  # a double click mints nothing more
    _pump(view, lambda: view.state == "done")
    assert len(installs) == 1
    view._finish({"state": "installed", "verified": [K]})
    assert outcomes == [{"state": "installed", "verified": [K]}]
    view.destroy()

    skipped = []
    view = OptionalSetupPanel(tk_root, world, [K], on_done=skipped.append, run_plan=run_plan,
                              run_install=lambda *a, **k: pytest.fail("Skip installed something"))
    view.start()
    _pump(view, lambda: view.state == "review")
    view._finish({"state": "skipped"})
    assert skipped == [{"state": "skipped"}]
    view.destroy()


# --------------------------------------------------------------------------- #
# Install & Continue in the TTS panel
# --------------------------------------------------------------------------- #
def _kokoro_label():
    from act.features.tts import voices as vr
    return next(v.display_label for v in vr.VOICES if v.backend == "kokoro")


def test_install_and_continue_resumes_the_frozen_run_exactly_once(make_panel, output_base, tmp_path,  # noqa: F811
                                                                  monkeypatch):
    from act.features.tts import panel as panel_module
    installed = {"done": False}
    dialogs = []

    def status(backend, voice_id):
        return (True, "") if installed["done"] else (False, "The Kokoro voices are not installed on this computer.")

    def dialog(panel, component, reason):
        dialogs.append(component)
        assert not output_base.exists() or not any(output_base.iterdir())  # nothing reserved before installing
        from act.features.tts import voices as vr
        panel.selected_voice_label.set(vr.DEFAULT_VOICE_LABEL)  # a later change is never read again
        installed["done"] = True
        return {"state": "installed", "verified": [component]}

    monkeypatch.setattr(panel_module.messagebox, "showinfo", lambda *a, **k: pytest.fail("unexpected message"))
    monkeypatch.setattr(panel_module.messagebox, "showwarning", lambda *a, **k: pytest.fail("unexpected warning"))
    panel, _chosen = direct_panel(make_panel, tmp_path, "book.txt", local_assets=status,
                                  installable=lambda b, v, r: proto.KOKORO if b == "kokoro" else None,
                                  install_dialog=dialog)
    panel.selected_voice_label.set(_kokoro_label())
    captured = accept(panel)
    assert dialogs == [proto.KOKORO]
    assert captured and captured["params"]["backend"] == "kokoro"


def test_a_skipped_install_abandons_the_run_and_creates_nothing(make_panel, output_base, tmp_path,  # noqa: F811
                                                               monkeypatch):
    from act.features.tts import panel as panel_module
    told = []
    monkeypatch.setattr(panel_module.messagebox, "showinfo", lambda *a, **k: told.append(a))
    panel, _chosen = direct_panel(make_panel, tmp_path, "book.txt",
                                  local_assets=lambda b, v: (False, "Kokoro voices are not installed"),
                                  installable=lambda b, v, r: proto.KOKORO,
                                  install_dialog=lambda panel, c, r: {"state": "skipped"})
    panel.selected_voice_label.set(_kokoro_label())
    captured = accept(panel)
    assert captured == {} and told
    assert not output_base.exists() or not any(output_base.iterdir())


# --------------------------------------------------------------------------- #
# The one approved directory layout (owner clarification 2026-10-30)
# --------------------------------------------------------------------------- #
def test_every_installer_location_is_inside_the_approved_environment_folders_or_files():
    """The owner's 2026-10-30 layout, with the approved A1 sibling folder for independent engine environments
    (2026-11-27, v0.8.2 Phase 5A): ``.venv-engines/<engine>``, never another new top-level folder; since v0.9.0 P03-C
    under ``env/``, beside the base environment."""
    from act.runtime.env import kokoro_env
    from act.features.tts.engines.omnivoice import runtime as ov

    root = runtime_support.repo_root()
    # (v0.9.0 P01-C: pinned with the Qwen3 engine's places until it was removed, and with Chatterbox Turbo's until
    # P01-D; every remaining engine's now)
    assert kokoro_env.env_dir(root) == root / "env" / ".venv-engines" / "kokoro"
    # never engines/ or a new top-level folder
    assert ov.engine_venv_dir() == root / "env" / ".venv-engines" / "omnivoice"
    for folder in (assets.hf_hub_root(), assets.record_dir(), ov.runtime_dir(), ov.cache_root(), ov.tmp_root(),
                   ov.model_dir(), runtime_support.setup_lock_path().parent,
                   proto.exchange_root(root)):
        assert folder.is_relative_to(root / "files"), folder


# --------------------------------------------------------------------------- #
# A copy extracted too deep for Windows is refused before anything is installed
# --------------------------------------------------------------------------- #
def test_the_install_folder_depth_limit_follows_windows_long_path_support(monkeypatch):
    from act.runtime.bootstrap import common, base_env
    monkeypatch.setattr(common, "IS_WINDOWS", True)
    with_long, without = base_env.app_path_limits().long_paths, base_env.app_path_limits().default
    assert (without, with_long) == (82, 107)  # v0.9.0 P05-A: 116 with long paths until the loader limit was measured
    assert base_env.install_path_problem("C:\\" + "a" * (with_long - 3), long_paths=True) == ""
    message = base_env.install_path_problem("C:\\" + "a" * (with_long - 2), long_paths=True)
    assert "too long for Windows" in message and "Nothing was installed" in message
    assert base_env.install_path_problem("C:\\" + "a" * (without - 2), long_paths=False)
    typical = "C:\\Users\\JohnSmith\\Downloads\\AudiobookTool-Windows-v0.7.0"
    assert base_env.install_path_problem(typical, long_paths=False) == ""
    # v0.9.0 P03-C: env/ makes every environment four characters deeper; v0.9.0 P03-D measured real installs there
    # (177/143), so the limit without long paths is 82: a folder extracted twice into Downloads (86 here, within the
    # 87 before P03-C) now needs Windows long paths, which the first-run window offers; with them it is within 107.
    twice = typical + "\\AudiobookTool-Windows-v0.7.0"
    assert len(twice) == 86 and "long paths" in base_env.install_path_problem(twice, long_paths=False)
    assert base_env.install_path_problem(twice, long_paths=True) == ""


def test_first_run_setup_refuses_a_too_deep_folder_before_touching_anything(monkeypatch, tmp_path):
    from act.runtime.bootstrap import common, base_env, repair, first_run
    monkeypatch.setattr(common, "VENV_DIR", tmp_path / "env" / ".venv")
    monkeypatch.setattr(base_env, "install_path_problem", lambda *a, **k: "too deep")
    monkeypatch.setattr(repair, "_take_engine_lease", lambda *a, **k: pytest.fail("setup went ahead"))
    class Quiet:  # never the real setup log
        def __init__(self):
            self.lines = []

        def line(self, text):
            self.lines.append(text)

    log = Quiet()
    assert first_run.run_setup(lambda *a: None, log) == (False, "too deep")
    assert repair.repair_venv(log, headless=True) == (False, "too deep")
    assert log.lines.count("too deep") == 2


def test_a_source_changed_during_the_install_is_never_narrated_silently(make_panel, output_base, tmp_path,  # noqa: F811
                                                                         monkeypatch):
    from act.features.tts import panel as panel_module
    told = []
    monkeypatch.setattr(panel_module.messagebox, "showinfo", lambda *a, **k: told.append(a))
    state = {"installed": False}

    def dialog(panel, component, reason):
        chosen[0].write_text("Chapter One\n\nA different text.\n", encoding="utf-8")  # edited meanwhile
        state["installed"] = True
        return {"state": "installed", "verified": [component]}

    panel, chosen = direct_panel(make_panel, tmp_path, "book.txt",
                                 local_assets=lambda b, v: (True, "") if state["installed"] else
                                 (False, "Kokoro voices are not installed"),
                                 installable=lambda b, v, r: proto.KOKORO, install_dialog=dialog)
    panel.selected_voice_label.set(_kokoro_label())
    captured = accept(panel)
    assert captured == {} and told and "changed" in told[0][1]
    assert not output_base.exists() or not any(output_base.iterdir())


def test_closing_the_panel_during_the_install_abandons_the_run_even_when_the_install_succeeds(
        make_panel, output_base, tmp_path, monkeypatch):  # noqa: F811
    from act.features.tts import panel as panel_module
    for name in ("showinfo", "showwarning", "showerror"):
        monkeypatch.setattr(panel_module.messagebox, name, lambda *a, **k: pytest.fail("a closed panel spoke"))
    state = {"installed": False}

    def dialog(panel, component, reason):
        panel.close()  # the person closed the tool while the install ran
        state["installed"] = True
        return {"state": "installed", "verified": [component]}

    panel, _chosen = direct_panel(make_panel, tmp_path, "book.txt",
                                  local_assets=lambda b, v: (True, "") if state["installed"] else
                                  (False, "Kokoro voices are not installed"),
                                  installable=lambda b, v, r: proto.KOKORO, install_dialog=dialog)
    panel.selected_voice_label.set(_kokoro_label())
    captured = accept(panel)
    assert captured == {} and state["installed"]
    assert not output_base.exists() or not any(output_base.iterdir())


def test_a_second_create_while_an_install_is_pending_opens_nothing_and_starts_nothing(
        make_panel, output_base, tmp_path, monkeypatch):  # noqa: F811
    from act.features.tts import panel as panel_module
    dialogs = []
    state = {"installed": False}

    def dialog(panel, component, reason):
        dialogs.append(component)
        panel.run_job()  # a duplicate click reaches Create while the modal install is open
        assert len(dialogs) == 1
        assert not output_base.exists() or not any(output_base.iterdir())
        state["installed"] = True
        return {"state": "installed", "verified": [component]}

    monkeypatch.setattr(panel_module.messagebox, "showinfo", lambda *a, **k: pytest.fail("unexpected message"))
    monkeypatch.setattr(panel_module.messagebox, "showwarning", lambda *a, **k: pytest.fail("unexpected warning"))
    panel, _chosen = direct_panel(make_panel, tmp_path, "book.txt",
                                  local_assets=lambda b, v: (True, "") if state["installed"] else
                                  (False, "Kokoro voices are not installed"),
                                  installable=lambda b, v, r: proto.KOKORO, install_dialog=dialog)
    panel.selected_voice_label.set(_kokoro_label())
    captured = accept(panel)
    assert dialogs == [proto.KOKORO]
    assert captured and captured["params"]["backend"] == "kokoro"


# --------------------------------------------------------------------------- #
# Smart App Control: a new engine's first loads are evaluated, then allowed
# --------------------------------------------------------------------------- #
BLOCKED = "DLL load failed while importing x: An Application Control policy has blocked this file."


def test_a_health_proof_is_repeated_only_while_windows_is_still_evaluating_new_files():
    from act.runtime.setup import health as osh
    answers = [(False, BLOCKED), (False, BLOCKED), (True, "ok")]
    assert osh.retry_application_control(lambda: answers.pop(0), lambda: False) == (True, "ok") and answers == []
    other = [(False, "ImportError: No module named kokoro"), (True, "ok")]
    assert osh.retry_application_control(lambda: other.pop(0), lambda: False)[0] is False and len(other) == 1
    calls = []
    stuck = osh.retry_application_control(lambda: calls.append(1) or (False, BLOCKED), lambda: False)
    assert stuck == (False, BLOCKED) and len(calls) == osh.APPLICATION_CONTROL_ATTEMPTS  # bounded, then reported
    calls.clear()
    osh.retry_application_control(lambda: calls.append(1) or (False, BLOCKED), lambda: True)
    assert len(calls) == 1  # a cancel stops the repetition


def test_the_engine_probe_retries_an_application_control_block_and_nothing_else(monkeypatch, tmp_path):
    """(v0.9.0 P01-C: was the Qwen3 engine's probe; OmniVoice's proof follows the same rule.)"""
    import types

    from act.features.tts.engines.omnivoice import runtime as ov
    from act.features.tts.engines.omnivoice import setup as ovs

    monkeypatch.setattr(ov, "device_policy", lambda: types.SimpleNamespace(device="cuda"))  # no hardware is asked
    attempts = []

    def once(**kwargs):
        attempts.append(1)
        if len(attempts) < 3:
            raise ovs.ProofFailed("The OmniVoice voice engine did not pass its check: " + BLOCKED, stage="import")
        return {"cuda_available": True}

    monkeypatch.setattr(ovs, "_prove_once", once)
    proof = dict(runner=None, progress=lambda p: None, cancel_check=lambda: False, folder=tmp_path)
    assert ovs.prove(**proof) == {"cuda_available": True} and len(attempts) == 3
    monkeypatch.setattr(ovs, "_prove_once",
                        lambda **k: (_ for _ in ()).throw(ovs.ProofFailed("ImportError: torch", stage="import")))
    with pytest.raises(ovs.ProofFailed, match="torch"):
        ovs.prove(**proof)
