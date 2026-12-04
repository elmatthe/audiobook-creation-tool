"""v0.7.0 release installer: exact Qwen3 wheels, the consent byte budget, engine scope, the client, the review panel
and Install & Continue.

Nothing here reaches the network, a real pip or a real engine: downloads come from in-memory responses or the local
test hub, pip and the Tk dialogs are seams, and every write is inside ``tmp_path``.
"""
from __future__ import annotations

import hashlib
import io
from pathlib import Path

import pytest

from shared import optional_setup_client as client
from shared import optional_setup_protocol as proto
from tts import model_assets as assets
from tts import optional_setup as osu
from tts import optional_setup_acquire as osa
from tts import qwen3_runtime as rt
from tts import runtime_support
from tts import qwen3_setup as su
from tts import qwen3_wheels as qw
from tts import voice_install

from test_optional_setup_acquisition import (FakePip, acquirer, hub_path, install, no_sleep, server)  # noqa: F401
from test_optional_tts_setup import (C, K, SESSION, facts, run_main, sandbox, tiny_assets, world)  # noqa: F401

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
# The real wheel list
# --------------------------------------------------------------------------- #
#: ACT's own sox derivative wheel: the supply commit and the wheel's SHA-256 (v0.7.0 M3; what the reviewed manifest that
#: v0.8.2 Phase 6 retired pinned, and what the engine's uv.lock still names).
SOX_SUPPLY_COMMIT = "b7e1b1aea9cd78c67c540b556a64392f22d0bfc1"
SOX_WHEEL_SHA256 = "d7f2d5a2390fa235b4195700e72d5bd9b507d88e4598cadcfd17aaccae2b8934"


def test_the_engine_is_the_reviewed_manifests_89_wheels_with_sox_from_its_pinned_supply_commit():
    """The engine's uv.lock on Windows: the 89 wheels the reviewed v0.8.1 manifest listed, sox from its pinned supply
    commit, nothing from anywhere else, and the download stated before anything is fetched is all of them."""
    import tomllib
    from urllib.parse import unquote

    from shared import engine_env

    artifacts = engine_env.locked_artifacts(runtime_support.repo_root(), rt.ENGINE_KEY, "win32")
    assert len(artifacts) == 89 and len({a.filename for a in artifacts.values()}) == 89
    assert all(a.filename.endswith(".whl") for a in artifacts.values())  # never a source archive: nothing is built
    lock = tomllib.loads((runtime_support.repo_root() / "scripts" / "tts" / "engines" / "qwen3" / "uv.lock").read_text("utf-8"))
    urls = {unquote(w["url"].rsplit("/", 1)[-1]): w for p in lock["package"] for w in p.get("wheels", [])}
    sox = urls[artifacts["sox"].filename]
    assert sox["hash"] == "sha256:" + SOX_WHEEL_SHA256
    assert f"/{SOX_SUPPLY_COMMIT}/" in sox["url"] and "/main/" not in sox["url"]
    assert sox["url"].startswith("https://raw.githubusercontent.com/elmatthe/audiobook-creation-tool/")
    hosts = {urls[a.filename]["url"].split("/")[2] for name, a in artifacts.items() if name != "sox"}
    assert hosts <= {"files.pythonhosted.org", "download-r2.pytorch.org"}
    stated = sum(a.size if a.size is not None else qw.UNSIZED_BYTES[a.filename] for a in artifacts.values())
    assert qw.total_bytes() == stated == 3_074_017_943  # unchanged by the retirement of the manifest
    assert qw.UNSIZED_BYTES["sox-1.5.0-py3-none-any.whl"] == 40164


def test_the_earlier_wheel_store_is_given_back_only_when_it_is_this_apps(tmp_path, monkeypatch):
    """v0.8.2 Phase 5A: uv installs the engine itself, so the wheel store v0.7.0-v0.8.1 kept between attempts
    (``files/runtime-data/qwen3/cache/wheels``) is removed after a successful install -- only when its record says it
    is this app's, and never through a link."""
    monkeypatch.setattr(runtime_support, "repo_root", lambda: tmp_path)
    store = qw.earlier_store()
    store.mkdir(parents=True)
    (store / "torch-2.10.0+cu128-cp312-cp312-win_amd64.whl").write_bytes(b"part of a wheel")
    assert qw.discard_earlier_store() is False and store.exists()  # no record: not recognised, left alone
    (store / qw.EARLIER_RECORD_NAME).write_text("{}", encoding="utf-8")
    assert qw.discard_earlier_store() is True and not store.exists()
    assert qw.discard_earlier_store() is False  # nothing there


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


def test_a_chatterbox_file_lost_after_the_plan_cannot_expand_the_confirmed_download(world, server):
    """P05B Stage 3 reproduction 3: 7 confirmed bytes, a 300-byte file disappears at the lock."""
    install(world, [C], FakePip(installed="3.8.0"), health={C: True})
    folder = assets.snapshot_dir(assets.chatterbox_set())
    (folder / "vocab.json").unlink()
    pip = FakePip(installed="3.8.0")
    plan = osu.plan_to_json(osu.plan([C], facts=osu.Facts(health={C: True}, python=(3, 12), is_64bit=True,
                                                          package_version=pip.version_of)))
    assert plan["totals"]["download"]["bytes"] == 7

    class Racing(osa.RealAcquirer):
        def acquire(self, plan, consent, **kwargs):
            (folder / "t3_turbo_v1.safetensors").unlink()  # gone between the worker's plan and the lock
            return super().acquire(plan, consent, **kwargs)

    acq = acquirer(pip)
    racing = Racing(opener=acq.opener, runner=pip, disk_free=lambda p: 10**12, sleep=no_sleep,
                    version_of=pip.version_of)
    _code, result, used = install(world, [C], pip, health={C: True}, acq=racing)
    assert result["state"] == proto.FAILED and "more than" in result["error"]["message"]
    assert used.budget.used <= 7 and not (folder / "t3_turbo_v1.safetensors").exists()


# --------------------------------------------------------------------------- #
# Engine scope
# --------------------------------------------------------------------------- #
def test_a_model_only_consent_never_builds_the_engine(sandbox, monkeypatch):  # noqa: F811
    def forbidden(*args, **kwargs):
        pytest.fail("the engine was installed without its consent")
    monkeypatch.setattr(su, "install_environment", forbidden)
    result = su.install(["customvoice"], disk_free=lambda p: 10**13, allow_environment=False,
                        opener=lambda r: pytest.fail("nothing may be downloaded"))
    assert not result.ok and result.message == su.ENGINE_NOT_CONFIRMED


def test_the_acquirer_lets_the_installer_touch_the_engine_only_with_the_engine_unit(world):
    calls = []

    def fake_install(keys, **kwargs):
        calls.append((tuple(keys), kwargs["allow_environment"]))
        return su.SetupResult(True, "ok")

    acq = osa.RealAcquirer(qwen_install=fake_install, qwen_repair=fake_install, disk_free=lambda p: 10**13)
    plan = {"components": [{"id": proto.QWEN3_CUSTOMVOICE, "selected": True, "consent_scope": proto.SCOPE_INSTALL}],
            "units": [{"id": "qwen3-model:customvoice", "components": [proto.QWEN3_CUSTOMVOICE], "label": "m"}]}
    acq.budget = osa.Budget(0)
    acq._acquire_qwen(plan, ["qwen3-model:customvoice"], {u["id"]: u for u in plan["units"]}, [], [],
                      lambda p: None, lambda: False)
    plan["units"].append({"id": "qwen3-engine", "components": [proto.QWEN3_CUSTOMVOICE], "label": "e"})
    acq._acquire_qwen(plan, ["qwen3-engine", "qwen3-model:customvoice"], {u["id"]: u for u in plan["units"]}, [], [],
                      lambda p: None, lambda: False)
    assert calls == [(("customvoice",), False), (("customvoice",), True)]


def test_unknown_size_units_have_an_explicit_ceiling():
    spec = rt.model_spec("base")
    assert osa.unit_ceiling("qwen3-model:base") == spec.total_bytes
    assert osa.unit_ceiling("qwen3-engine") == qw.total_bytes()
    assert osa.unit_ceiling("kokoro-model") == 0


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
    shown = osu.plan_to_json(osu.plan([K, C], facts=facts(health={K: True}, busy=[C])))
    assert client.blocked(shown) and C not in client.acquirable(shown)
    assert "cannot be installed now" in client.disclosure(shown)


@pytest.mark.usefixtures("windows_engine_policy")  # macOS P4C: Chatterbox/Qwen3 as Windows offers them
def test_voice_components_map_by_stable_identity():
    assert voice_install.component_for("kokoro", "af_heart") == proto.KOKORO
    assert voice_install.component_for("chatterbox", "anything") == proto.CHATTERBOX
    assert voice_install.component_for("qwen3", "qwen3-aiden") == proto.QWEN3_CUSTOMVOICE
    assert voice_install.component_for("qwen3", "qwen3-male-4") == proto.QWEN3_BASE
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
    from shared.optional_setup_panel import OptionalSetupPanel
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
    from tts import voice_registry as vr
    return next(v.display_label for v in vr.VOICES if v.backend == "kokoro")


def test_install_and_continue_resumes_the_frozen_run_exactly_once(make_panel, output_base, tmp_path,  # noqa: F811
                                                                  monkeypatch):
    from tts import epub2tts_gui as panel_module
    installed = {"done": False}
    dialogs = []

    def status(backend, voice_id):
        return (True, "") if installed["done"] else (False, "The Kokoro voices are not installed on this computer.")

    def dialog(panel, component, reason):
        dialogs.append(component)
        assert not output_base.exists() or not any(output_base.iterdir())  # nothing reserved before installing
        from tts import voice_registry as vr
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
    from tts import epub2tts_gui as panel_module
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
    (2026-11-27, v0.8.2 Phase 5A): ``.venv-engines/<engine>``, never another new top-level folder."""
    root = runtime_support.repo_root()
    assert rt.engine_venv_dir() == root / ".venv-engines" / "qwen3"  # never qwen3/, engines/ or .venv-qwen3/
    assert rt.nested_venv_dir() == root / ".venv" / "engines" / "qwen3"  # the earlier versions' place
    assert rt.parent_venv_dir() == root / ".venv"
    for folder in (qw.earlier_store(), assets.hf_hub_root(), assets.record_dir(), rt.models_root(), rt.runtime_dir(),
                   rt.cache_root(), rt.tmp_root(), rt.set_aside_dir(), proto.exchange_root(root)):
        assert folder.is_relative_to(root / "files"), folder


# --------------------------------------------------------------------------- #
# A copy extracted too deep for Windows is refused before anything is installed
# --------------------------------------------------------------------------- #
def test_the_install_folder_depth_limit_follows_windows_long_path_support(monkeypatch):
    from shared import bootstrap
    monkeypatch.setattr(bootstrap, "IS_WINDOWS", True)
    with_long = bootstrap.WINDOWS_MAX_PATH - bootstrap.DEEPEST_NATIVE_LIBRARY_CHARS
    without = bootstrap.WINDOWS_MAX_PATH - bootstrap.DEEPEST_FILE_CHARS
    assert bootstrap.install_path_problem("C:\\" + "a" * (with_long - 3), long_paths=True) == ""
    message = bootstrap.install_path_problem("C:\\" + "a" * (with_long - 2), long_paths=True)
    assert "too long for Windows" in message and "Nothing was installed" in message
    assert bootstrap.install_path_problem("C:\\" + "a" * (without - 2), long_paths=False)
    typical = "C:\\Users\\JohnSmith\\Downloads\\AudiobookTool-Windows-v0.7.0\\AudiobookTool-Windows-v0.7.0"
    assert bootstrap.install_path_problem(typical, long_paths=False) == ""


def test_first_run_setup_refuses_a_too_deep_folder_before_touching_anything(monkeypatch, tmp_path):
    from shared import bootstrap
    monkeypatch.setattr(bootstrap, "VENV_DIR", tmp_path / ".venv")
    monkeypatch.setattr(bootstrap, "install_path_problem", lambda *a, **k: "too deep")
    monkeypatch.setattr(bootstrap, "_take_engine_lease", lambda *a, **k: pytest.fail("setup went ahead"))
    class Quiet:  # never the real setup log
        def __init__(self):
            self.lines = []

        def line(self, text):
            self.lines.append(text)

    log = Quiet()
    assert bootstrap.run_setup(lambda *a: None, log) == (False, "too deep")
    assert bootstrap.repair_venv(log, headless=True) == (False, "too deep")
    assert log.lines.count("too deep") == 2


def test_a_source_changed_during_the_install_is_never_narrated_silently(make_panel, output_base, tmp_path,  # noqa: F811
                                                                         monkeypatch):
    from tts import epub2tts_gui as panel_module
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
    from tts import epub2tts_gui as panel_module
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
    from tts import epub2tts_gui as panel_module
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
    from tts import optional_setup_health as osh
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


def test_the_engine_probe_retries_an_application_control_block_and_nothing_else(monkeypatch):
    attempts = []

    def once(**kwargs):
        attempts.append(1)
        if len(attempts) < 3:
            raise su.SetupError("The Qwen3 voice engine did not start correctly: " + BLOCKED)
        return {"cuda_available": True}

    monkeypatch.setattr(su, "_probe_once", once)
    assert su.probe_environment() == {"cuda_available": True} and len(attempts) == 3
    monkeypatch.setattr(su, "_probe_once", lambda **k: (_ for _ in ()).throw(su.SetupError("ImportError: torch")))
    with pytest.raises(su.SetupError, match="torch"):
        su.probe_environment()
