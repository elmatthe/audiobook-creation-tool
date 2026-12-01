"""Reduced heavyweight admission (v0.8.2 Phase 9B-2, helpers/admission.py): authorization, the machine-wide lock, the
protected control directory, stage and child binding, interruption and manual recovery, evidence.

Every lock here is a synthetic authority (the one production name plus a test-unique suffix) and every control directory
lies in this session's basetemp, so nothing reaches the real admission authority. The production identity itself is only
computed and compared (from two checkout copies), never created. Children are owned, inert Python processes. On macOS
(A5-M, Revision 47) the stage is a held, observed POSIX session (helpers/posix_stage.py): the same flows run against the
POSIX lock, records and membership, and the Windows-only mechanisms keep their Windows-only tests.
"""

from __future__ import annotations

import ctypes
import importlib.util
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

import routine_effects
from gate_locator import GATE_DIR, REPO_ROOT

WINDOWS = sys.platform == "win32"
DARWIN = sys.platform == "darwin"
HELPERS = ("admission.py", "routine_context.py", "winproc.py", "posix_stage.py", "posix_hold.py")
#: Revision 47: each platform's own admission contract and a platform its identity can bind (POSIX /2: Revision 48).
CONTRACT = "act-admission/2" if WINDOWS else "act-admission-posix/2"
PLATFORM = "win32/AMD64" if WINDOWS else "darwin/arm64"
OTHER_PLATFORM = "darwin/arm64" if WINDOWS else "win32/AMD64"
GATE = "files/dev-work/verification-gate/"
PROBE_ENTRY = GATE + "qualification/probe.py"

#: An inert stage child. Modes: ``stage EFFECT`` and ``node EFFECT NODE`` print the stage problems as JSON; ``root`` runs a
#: gate root's own check; ``operation EFFECT`` an imported operation's; ``nested EFFECT`` reruns ``stage`` in a grandchild
#: placed in a nested job of its own (as the qualification's operation jobs are). Starts nothing else.
PROBE = '''
import importlib.util, json, subprocess, sys
from pathlib import Path
here = Path(__file__).resolve()
def load(name, stem):
    spec = importlib.util.spec_from_file_location(name, here.parents[1] / "helpers" / (stem + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
rc = load("probe_rc", "routine_context")
mode = sys.argv[1]
if mode == "stage":
    print(json.dumps(rc.admission_module().stage_problems(sys.argv[2], entry=rc.main_entry())))
elif mode == "node":
    print(json.dumps(rc.admission_module().stage_problems(sys.argv[2], node=sys.argv[3])))
elif mode == "root":
    rc.refuse_under_routine("qualification/probe.py", "real-app-launch", sys.argv[2:])
    print("RAN")
elif mode == "operation":
    try:
        rc.check_operation(sys.argv[2], "an imported heavyweight callable")
        print("RAN")
    except PermissionError as exc:
        print("REFUSED", exc)
elif mode == "nested":
    winproc = load("probe_winproc", "winproc")
    job = winproc._Job()
    child = subprocess.Popen([sys.executable, str(here), "stage", sys.argv[2]], creationflags=winproc.CREATE_SUSPENDED,
                             stdout=subprocess.PIPE, text=True)
    job.adopt_and_resume(child)
    print(child.communicate(timeout=60)[0].strip())
    job.close()
'''


# --------------------------------------------------------------------------- #
# Fixtures: a declared synthetic tree carrying copies of the admission helpers
# --------------------------------------------------------------------------- #
class Synthetic:
    def __init__(self, base: Path, *, interaction: str = "accept", namespace: str | None = None,
                 control: Path | None = None) -> None:
        self.root = (base / "t").resolve()
        helpers = self.root / GATE / "helpers"
        helpers.mkdir(parents=True)
        for name in HELPERS:
            shutil.copyfile(GATE_DIR / "helpers" / name, helpers / name)
        (self.root / GATE / "qualification").mkdir()
        (self.root / PROBE_ENTRY).write_text(PROBE, encoding="utf-8")
        self.control = control or (base / "adm").resolve()
        self.namespace = namespace or os.urandom(6).hex()
        self.leaders: list[subprocess.Popen] = []  # POSIX stage leaders this test started (ended at teardown)
        self.runs = 0
        self.declare(interaction)
        name = f"adm_{os.urandom(4).hex()}"
        spec = importlib.util.spec_from_file_location(name, helpers / "admission.py")
        self.admission = importlib.util.module_from_spec(spec)
        sys.modules[name] = self.admission
        spec.loader.exec_module(self.admission)

    def declare(self, interaction: str) -> None:
        (self.root / routine_effects.context.SYNTHETIC_DECLARATION).write_text(json.dumps(
            {"format": routine_effects.context.SYNTHETIC_FORMAT, "root": str(self.root), "recipes": {},
             "admission": {"namespace": self.namespace, "control": str(self.control), "interaction": interaction}}),
            encoding="utf-8")

    @property
    def authority(self):
        authority, why = self.admission.authority_for(self.root)
        assert authority is not None and authority.kind == "synthetic", why
        return authority

    def initialize(self):
        self.admission.ControlStore(self.authority).initialize()
        return self.authority

    def probe(self, *args, env=None, job=None, stage=None, timeout: float = 60, replace: bool = False) -> tuple[int, str]:
        """Run the probe with ``env`` added to this session's environment (or, with ``replace``, as its whole environment).
        POSIX: with ``stage=(attempt, binding)`` the probe is that admitted stage's held, observed leader."""
        argv = [sys.executable, str(self.root / PROBE_ENTRY), *args]
        environment = dict(env) if replace else {**os.environ, **(env or {})}
        if stage is not None:
            result, text = self.run_stage(stage, argv, environment, timeout=timeout)
            return result.returncode, text
        if job is None:
            done = subprocess.run(argv, env=environment, capture_output=True, text=True, timeout=timeout)
            return done.returncode, (done.stdout + done.stderr).strip()
        log = self.root.parent / f"probe-{os.urandom(3).hex()}.log"
        result = winproc().run_supervised(argv, log_path=log, cwd=self.root, env=environment, timeout=timeout,
                                          job_name=job, drain=2, kill_wait=5)
        text = log.read_text(encoding="utf-8", errors="replace").splitlines()
        return result.returncode, "\n".join(text[1:]).strip()

    def run_stage(self, stage, argv, environment, *, timeout: float = 60):
        """POSIX (Revision 47): run ``argv`` as the admitted stage's leader through the real held, observed supervision."""
        attempt, binding = stage
        posix = self.admission._posix_stage_module()
        recorded = Path(attempt.record["stages"][binding.index]["posix"]["registry"])
        self.runs += 1
        registry = recorded if self.runs == 1 and not recorded.exists() else recorded.with_name(f"reg-{self.runs}")
        observer = posix.StageObserver(registry, binding.env["ACT_ADMISSION_STAGE"],
                                       lambda kind, entry: attempt.posix_event(binding, kind, entry))
        log = self.root.parent / f"stage-{os.urandom(3).hex()}.log"
        result = winproc().run_supervised(
            argv, log_path=log, cwd=self.root, env=environment, timeout=timeout, drain=2, kill_wait=5,
            observer=observer, on_start=lambda r: attempt.stage_started(binding, r.pid, leader=r.posix["leader"]))
        text = log.read_text(encoding="utf-8", errors="replace").splitlines()
        return result, "\n".join(text[1:]).strip()

    def leader(self) -> dict:
        """POSIX: a real, inert process in a session of its own, standing for a stage's held leader."""
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], start_new_session=True)
        self.leaders.append(proc)
        identity = self.admission._posix_stage_module().identify(proc.pid)
        assert identity is not None and identity["sid"] == proc.pid
        return identity

    def end_leaders(self) -> None:
        for proc in self.leaders:
            if proc.poll() is None:
                proc.kill()
            proc.wait(timeout=30)


def winproc():
    spec = importlib.util.spec_from_file_location("adm_test_winproc", GATE_DIR / "helpers" / "winproc.py")
    module = sys.modules.get("adm_test_winproc")
    if module is None:
        module = importlib.util.module_from_spec(spec)
        sys.modules["adm_test_winproc"] = module
        spec.loader.exec_module(module)
    return module


@pytest.fixture
def synthetic(tmp_path):
    tree = Synthetic(tmp_path)
    yield tree
    tree.end_leaders()


def identity(**changes) -> dict:
    stage = {"name": "qualification", "count": 1, "entrypoints": [PROBE_ENTRY], "effects": ["real-app-launch"],
             "nodes": {"files/tests/test_x.py::test_heavy": ["real-app-launch"]},
             "budget": {"timeout_seconds": 60, "stall_seconds": 30, "drain_seconds": 2, "kill_wait_seconds": 5}}
    value = {"contract": CONTRACT, "head": "a" * 40, "tree": "b" * 40, "clean": True, "fingerprint": "c" * 64,
             "policy_digest": "d" * 64, "plan_digest": "e" * 64, "platform": PLATFORM, "mode": "qualification",
             "scope": "m4b-scaling", "scenario_contract": {"pass_requires": "f" * 64, "semantics": "fresh-windows/4",
                                                           "expectation_kind": "optional-engines-assets/1"},
             "expectation": "0" * 64, "effects": ["real-app-launch"], "network": None, "stages": [stage],
             "deadline_seconds": 77}
    value.update(changes)
    return value


def admit(synthetic: Synthetic, value=None, *, revalidated=None):
    value = value or identity()
    return synthetic.admission.admit(synthetic.authority, value, lambda: revalidated or value,
                                     gate={"checkout": str(synthetic.root), "run": "run-1"})


# --------------------------------------------------------------------------- #
# A. Authorization
# --------------------------------------------------------------------------- #
def test_one_authorization_admits_one_attempt_whose_record_is_consumed_exclusively(synthetic):
    synthetic.initialize()
    attempt = admit(synthetic)
    try:
        record = synthetic.admission.ControlStore(synthetic.authority).read(attempt.id)
        assert record["state"] == "admitted" and record["kind"] == "synthetic" and record["digest"] == \
            synthetic.admission.digest_of(identity())
        assert synthetic.admission.held_permits("real-app-launch") and not synthetic.admission.held_permits("install")
        with pytest.raises(synthetic.admission.Refused) as replay:
            attempt.store.consume(dict(record))
        assert replay.value.kind == "replayed"
    finally:
        attempt.interrupt("test end")
    assert not synthetic.admission.held_permits("real-app-launch"), "a finished attempt permits nothing"


@pytest.mark.parametrize("field, value", [
    ("head", "9" * 40), ("tree", "8" * 40), ("fingerprint", "7" * 64), ("policy_digest", "6" * 64),
    ("plan_digest", "5" * 64), ("platform", OTHER_PLATFORM), ("scope", "fresh-windows"), ("mode", "full"),
    ("effects", ["real-app-launch", "install"]), ("network", "online-setup"), ("expectation", "1" * 64),
    ("scenario_contract", {"pass_requires": "2" * 64, "semantics": "fresh-windows/3", "expectation_kind": None}),
    ("deadline_seconds", 7000)])
def test_a_change_to_any_bound_field_after_authorization_is_refused_and_consumes_nothing(synthetic, field, value):
    synthetic.initialize()
    with pytest.raises(synthetic.admission.Refused) as refused:
        admit(synthetic, revalidated=identity(**{field: value}))
    assert refused.value.kind == "mismatch" and field in str(refused.value)
    assert synthetic.admission.ControlStore(synthetic.authority).records() == []


def test_a_changed_stage_scope_or_budget_is_a_mismatch(synthetic):
    synthetic.initialize()
    changed = identity()
    changed["stages"] = [dict(changed["stages"][0], budget={**changed["stages"][0]["budget"], "timeout_seconds": 6000})]
    with pytest.raises(synthetic.admission.Refused) as refused:
        admit(synthetic, revalidated=changed)
    assert refused.value.kind == "mismatch" and "stages" in str(refused.value)


@pytest.mark.parametrize("changes, needle", [({"clean": False}, "not clean"), ({"head": None}, "exact HEAD"),
                                             ({"contract": "act-admission/0"}, "contract")])
def test_an_inadmissible_identity_is_refused_before_anything_is_displayed(synthetic, changes, needle):
    synthetic.initialize()
    with pytest.raises(synthetic.admission.Refused) as refused:
        admit(synthetic, identity(**changes))
    assert refused.value.kind == "identity" and needle in str(refused.value)


def test_the_console_authorization_reads_only_the_exact_challenge_from_a_real_console(synthetic):
    adm = synthetic.admission
    value = identity()
    out = io.StringIO()
    with pytest.raises(adm.Refused) as refused:
        adm.console_confirm(value, "a" * 32, stdin=io.StringIO("ADMIT aaaaaa\n"), stdout=out, console=lambda: False)
    assert refused.value.kind == "noninteractive" and out.getvalue() == "", "nothing is displayed without a console"
    with pytest.raises(adm.Refused) as refused:
        adm.console_confirm(value, "a" * 32, stdin=io.StringIO("yes\n"), stdout=out, console=lambda: True)
    assert refused.value.kind == "declined"
    clock = iter([1000.0, 1000.0 + adm.AUTHORIZATION_SECONDS + 1])
    with pytest.raises(adm.Refused) as refused:
        adm.console_confirm(value, "a" * 32, stdin=io.StringIO("ADMIT aaaaaa\n"), stdout=io.StringIO(),
                            console=lambda: True, clock=lambda: next(clock))
    assert refused.value.kind == "expired"
    shown = io.StringIO()
    confirmation = adm.console_confirm(value, "a" * 32, stdin=io.StringIO("ADMIT aaaaaa\n"), stdout=shown,
                                       console=lambda: True)
    assert confirmation.kind == "owner" and confirmation.digest == adm.digest_of(value)
    text = shown.getvalue()
    for fact in ("a" * 40, "b" * 40, "m4b-scaling", "real-app-launch", PLATFORM, "qualification (real-app-launch; 60 s)"):
        assert fact in text, fact


def test_this_test_process_has_no_console_so_a_production_authorization_is_refused_here(synthetic):
    """The agent-shell case: pytest's stdin is not a console, so the production authority's one route refuses."""
    adm = synthetic.admission
    assert adm.console_input() is False
    production = adm.make_authority()
    with pytest.raises(adm.Refused) as refused:
        adm.confirm_for(production, identity(), "a" * 32)
    assert refused.value.kind == "noninteractive"


# --------------------------------------------------------------------------- #
# B. The authority and machine-wide serialization
# --------------------------------------------------------------------------- #
def test_every_checkout_copy_computes_the_same_production_authority_and_the_synthetic_one_differs_only_by_its_suffix(
        tmp_path, synthetic):
    copies = []
    for index in range(2):
        folder = tmp_path / f"checkout{index}" / "files" / "dev-work" / "verification-gate" / "helpers"
        folder.mkdir(parents=True)
        for name in HELPERS:
            shutil.copyfile(GATE_DIR / "helpers" / name, folder / name)
        spec = importlib.util.spec_from_file_location(f"adm_copy_{index}_{os.urandom(3).hex()}", folder / "admission.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        copies.append(module)
    production = [module.make_authority() for module in copies]
    facts = [(item.kind, item.mutex, item.control, item.anchor) for item in production]
    assert facts[0] == facts[1], "one authority for every checkout"
    if WINDOWS:
        assert production[0].mutex == "Global\\ACT-Dev-Heavyweight-Admission-1"
        assert Path(production[0].control) == Path("C:/ACT-Dev/files/dev-work/heavyweight-admission")
    else:  # A5-M: the owner-approved machine-common directory (Revision 47)
        assert production[0].mutex == "flock:ACT-Dev-Heavyweight-Admission-1"
        assert Path(production[0].control) == Path("/Users/Shared/ACT-Dev/heavyweight-admission")
        assert Path(production[0].anchor) == Path("/Users/Shared")
    assert all(not str(production[0].control).lower().startswith(str(tmp_path).lower()) for _ in copies), \
        "never relative to the checkout that computes it"
    found = copies[0].production_authority()
    assert (found is not None and (found.mutex, found.control) == (production[0].mutex, production[0].control)) is (
        WINDOWS or DARWIN)
    synthetic_authority = synthetic.authority
    assert synthetic_authority.mutex == production[0].mutex + "-synthetic-" + synthetic.namespace
    assert synthetic_authority.kind == "synthetic" and synthetic_authority.control == synthetic.control
    if WINDOWS:
        assert copies[0].expected_kernel_name(production[0].mutex) == "\\BaseNamedObjects\\ACT-Dev-Heavyweight-Admission-1"


def test_outside_a_declared_fixture_there_is_no_synthetic_or_checkout_local_authority(synthetic):
    adm = synthetic.admission
    (synthetic.root / routine_effects.context.SYNTHETIC_DECLARATION).write_text(json.dumps(
        {"format": routine_effects.context.SYNTHETIC_FORMAT, "root": str(synthetic.root), "recipes": {}}), encoding="utf-8")
    authority, why = adm.authority_for(synthetic.root)
    assert authority is None and "declares no valid synthetic admission authority" in why
    for control in (str(synthetic.root / "inside-the-tree"), "relative/path", str(REPO_ROOT / "files" / "run-temp" / "x"),
                    str(adm.PRODUCTION_CONTROL), str(adm.PRODUCTION_CONTROL / "attempts")):
        synthetic.control = Path(control)
        synthetic.declare("accept")
        assert adm.synthetic_authority(synthetic.root) is None, control
    unmarked = {key: value for key, value in os.environ.items() if key != routine_effects.CONTEXT_ENV}
    authority, why = adm.authority_for(synthetic.root, unmarked)
    assert (authority == adm.make_authority()) if WINDOWS or DARWIN else (authority is None and "BLOCKED" in why)


HOLDER = '''
import importlib.util, sys
spec = importlib.util.spec_from_file_location("holder_admission", sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules["holder_admission"] = module
spec.loader.exec_module(module)
lock = module.Lock(module.synthetic_authority(sys.argv[2]))
try:
    lock.acquire()
except module.Refused as exc:
    print("REFUSED", exc.kind, flush=True)
    sys.exit(3)
print("held", lock.abandoned, flush=True)
if sys.argv[3] == "wait":
    sys.stdin.read()
    print(lock.release(), flush=True)
'''


def _holder(tree: Synthetic, mode: str, *, shell: bool = False) -> subprocess.Popen:
    script = tree.root.parent / "holder.py"
    script.write_text(HOLDER, encoding="utf-8")
    argv = [sys.executable, str(script), str(tree.root / GATE / "helpers" / "admission.py"), str(tree.root), mode]
    if shell and WINDOWS:  # another process context: started through cmd.exe, not straight from this interpreter
        argv = ["cmd.exe", "/d", "/c", subprocess.list2cmdline(argv)]
    return subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def test_two_checkout_copies_sharing_one_authority_exclude_each_other_natively(tmp_path):
    """The cross-checkout control: two separate trees (each with its own copy of the helpers) declare one shared authority;
    a holder started from the first excludes the second, started through another shell, until it releases."""
    first = Synthetic(tmp_path / "one")
    second = Synthetic(tmp_path / "two", namespace=first.namespace, control=first.control)
    assert first.authority.mutex == second.authority.mutex and first.root != second.root
    if not WINDOWS:
        first.initialize()  # A5-M: the POSIX lock is a flock on the verified control directory itself
    holder = _holder(first, "wait")
    try:
        assert holder.stdout.readline().split()[0] == "held"
        contender = _holder(second, "once", shell=True)
        assert contender.communicate(timeout=60)[0].split()[:2] == ["REFUSED", "busy"]
    finally:
        # communicate() closes the holder's stdin itself (its end of input is the release signal).
        assert "'released': True" in holder.communicate(timeout=60)[0]
    contender = _holder(second, "once", shell=True)
    assert contender.communicate(timeout=60)[0].split()[0] == "held", "the control: free again, the second may take it"


@pytest.mark.skipif(not WINDOWS, reason="Windows behaviour")
def test_an_abandoned_lock_is_seen_as_abandoned_by_a_later_holder_and_still_refused_while_an_attempt_is_unresolved(
        synthetic):
    """A holder dies holding the mutex while another handle keeps the object alive: the next acquirer is told it was
    abandoned. The abandonment itself admits nothing: an unresolved record still refuses."""
    synthetic.initialize()
    adm = synthetic.admission
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenMutexW.restype = ctypes.c_void_p
    kernel32.OpenMutexW.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_wchar_p]
    holder = _holder(synthetic, "wait")
    keeper = None
    try:
        assert holder.stdout.readline().split()[0] == "held"
        keeper = kernel32.OpenMutexW(0x00100000, False, synthetic.authority.mutex)  # SYNCHRONIZE: keeps the object alive
        assert keeper
        holder.kill()
        holder.wait(timeout=30)
        stale = adm.Lock(synthetic.authority)
        assert stale.acquire()["abandoned"] is True
        stale.release()
        attempt = admit(synthetic)
        attempt.interrupt("simulated crash after admission")
        with pytest.raises(adm.Refused) as refused:
            admit(synthetic)
        assert refused.value.kind == "unresolved" and attempt.id in str(refused.value)
    finally:
        if keeper:
            kernel32.CloseHandle(ctypes.c_void_p(keeper))
        if holder.poll() is None:
            holder.kill()


@pytest.mark.skipif(not WINDOWS, reason="Windows behaviour")
def test_a_squatted_lock_name_is_refused_never_used(synthetic):
    """The name already belongs to something this design did not create: a mutex with a permissive descriptor, one this
    account may not modify, or another kind of object. Each refuses; none is used or replaced."""
    adm = synthetic.admission
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    kernel32.CreateMutexW.restype = kernel32.CreateEventW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel32.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]

    class SA(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("sd", ctypes.c_void_p), ("inherit", ctypes.c_int)]

    def squat(sddl: str):
        pointer = ctypes.c_void_p()
        assert advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, ctypes.byref(pointer), None)
        attributes = SA(ctypes.sizeof(SA), pointer, 0)
        return kernel32.CreateMutexW(ctypes.byref(attributes), False, synthetic.authority.mutex)

    sid = adm.current_user_sid()
    cases = [("D:(A;;0x1f0001;;;WD)", "lock-unverified", "grants access"),
             (f"D:(A;;0x100000;;;{sid})", "lock-unavailable", "access denied")]
    for sddl, kind, needle in cases:
        synthetic.namespace = os.urandom(6).hex()
        synthetic.declare("accept")
        handle = squat(sddl)
        assert handle
        try:
            with pytest.raises(adm.Refused) as refused:
                adm.Lock(synthetic.authority).acquire()
            assert refused.value.kind == kind and needle in str(refused.value), (sddl, refused.value)
        finally:
            kernel32.CloseHandle(ctypes.c_void_p(handle))
    synthetic.namespace = os.urandom(6).hex()
    synthetic.declare("accept")
    event = kernel32.CreateEventW(None, True, False, synthetic.authority.mutex)
    try:
        with pytest.raises(adm.Refused) as refused:
            adm.Lock(synthetic.authority).acquire()
        assert refused.value.kind == "lock-unavailable" and "another kind of object" in str(refused.value)
    finally:
        kernel32.CloseHandle(ctypes.c_void_p(event))
    with pytest.raises(adm.Refused) as refused:
        adm.expected_kernel_name("Local\\ACT-Dev-Heavyweight-Admission-1")
    assert "not in the global namespace" in str(refused.value)


# --------------------------------------------------------------------------- #
# B (continued). The protected control directory
# --------------------------------------------------------------------------- #
def test_the_control_directory_is_created_once_explicitly_and_verified_before_every_use(synthetic):
    adm = synthetic.admission
    store = adm.ControlStore(synthetic.authority)
    with pytest.raises(adm.Refused) as refused:
        store.verify()
    assert refused.value.kind == "control-unverified" and "not initialized" in str(refused.value)
    with pytest.raises(adm.Refused) as refused:
        admit(synthetic)
    assert refused.value.kind == "control-unverified" and not synthetic.control.exists(), "never created implicitly"
    synthetic.initialize()
    store.verify()
    with pytest.raises(adm.Refused) as refused:
        store.initialize()
    assert refused.value.kind == "control-exists", "an existing directory is verified, never replaced"


def _damage_cases():
    def stray(store):
        (store.root / "notes.txt").write_text("x", encoding="utf-8")

    def authority_file(store):
        (store.root / "authority.json").write_text('{"format": "act-admission-authority/1"}', encoding="utf-8")

    def unprotected(store):
        shutil.rmtree(store.root)
        store.root.mkdir()  # inherits the parent's access list: not the protected directory
        (store.root / "attempts").mkdir()
        record = {"format": "act-admission-authority/1", "mutex": store.authority.mutex, "kind": "synthetic"}
        record["seal"] = sys.modules[store.__class__.__module__].seal_of(record)
        (store.root / "authority.json").write_text(json.dumps(record), encoding="utf-8")

    # POSIX (Revision 47): the held-identity check of the lock refuses a rewritten authority file first.
    cases = [("a stray file", stray, "holds"),
             ("a rewritten authority file", authority_file, "does not name" if WINDOWS else "initialization recorded")]
    if WINDOWS:
        cases.append(("an unprotected directory", unprotected, "not protected"))
    return cases


@pytest.mark.parametrize("damage, needle", [(case[1], case[2]) for case in _damage_cases()],
                         ids=[case[0] for case in _damage_cases()])
def test_a_damaged_control_directory_refuses_admission(synthetic, damage, needle):
    adm = synthetic.admission
    synthetic.initialize()
    damage(adm.ControlStore(synthetic.authority))
    with pytest.raises(adm.Refused) as refused:
        admit(synthetic)
    assert refused.value.kind == "control-unverified" and needle in str(refused.value), refused.value


@pytest.mark.skipif(not WINDOWS, reason="Windows behaviour")
def test_a_junction_on_the_control_path_refuses(tmp_path):
    import _winapi

    real = tmp_path / "elsewhere"
    real.mkdir()
    link = tmp_path / "via"
    _winapi.CreateJunction(str(real), str(link))
    synthetic = Synthetic(tmp_path / "tree", control=link / "adm")
    with pytest.raises(synthetic.admission.Refused) as refused:
        synthetic.admission.ControlStore(synthetic.authority).initialize()
    assert "link or junction" in str(refused.value)


@pytest.mark.parametrize("plant, needle", [
    (lambda attempts: (attempts / ("0" * 32 + ".json")).write_text("{ not json", encoding="utf-8"), "malformed"),
    (lambda attempts: (attempts / ("1" * 32 + ".json.next")).write_text("{}", encoding="utf-8"), "interrupted record update"),
    (lambda attempts: (attempts / "stray.txt").write_text("x", encoding="utf-8"), "not an attempt record"),
], ids=["malformed-record", "interrupted-update", "stray-file"])
def test_missing_malformed_or_unknown_records_block_every_later_attempt(synthetic, plant, needle):
    synthetic.initialize()
    plant(synthetic.control / "attempts")
    with pytest.raises(synthetic.admission.Refused) as refused:
        admit(synthetic)
    assert refused.value.kind == "unresolved" and needle in str(refused.value), refused.value


def test_an_edited_record_is_malformed_and_blocks(synthetic):
    synthetic.initialize()
    attempt = admit(synthetic)
    attempt.close("run", "seal", "FAIL")
    path = synthetic.control / "attempts" / f"{attempt.id}.json"
    record = json.loads(path.read_text(encoding="utf-8"))
    record["state"] = "closed"
    record["identity"]["scope"] = "fresh-windows"  # unsealed edit
    path.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(synthetic.admission.Refused) as refused:
        admit(synthetic)
    assert "seal does not match" in str(refused.value)


# --------------------------------------------------------------------------- #
# C. Owned execution: roots, operations and stage children
# --------------------------------------------------------------------------- #
def _unmarked() -> dict:
    return {key: value for key, value in os.environ.items() if not key.startswith("ACT_VERIFY")}


def test_clearing_the_routine_marker_gives_a_gate_root_or_an_imported_operation_no_authority(synthetic):
    """Outside routine verification, a root the gate's stages start and an imported heavyweight operation refuse without an
    admitted stage binding (here the production authority answers, read-only); a data-only invocation still works."""
    env = _unmarked()
    code, text = synthetic.probe("root", env=env, replace=True)
    assert code == 2 and "outside an admitted heavyweight attempt" in text and "RAN" not in text, text
    code, text = synthetic.probe("root", "--help", env=env, replace=True)
    assert code == 0 and text == "RAN", "the control: a data-only shape needs no admission"
    code, text = synthetic.probe("operation", "real-app-launch", env=env, replace=True)
    assert text.startswith("REFUSED") and "outside an admitted heavyweight attempt" in text, text
    copied = {**env, "ACT_ADMISSION_STAGE": f"{'a' * 32}/0/{'b' * 16}"}
    code, text = synthetic.probe("root", env=copied, replace=True)
    assert code == 2 and "RAN" not in text, "a made-up binding is no authority either"


def test_under_the_routine_marker_a_root_refuses_whatever_binding_it_carries(synthetic):
    code, text = synthetic.probe("root", env={"ACT_ADMISSION_STAGE": f"{'a' * 32}/0/{'b' * 16}"})
    assert code == 2 and "inside routine verification" in text, text


def _bind(synthetic, attempt, name: str):
    """bind_stage with this platform's facts: POSIX stages name their observer's registry (Revision 47)."""
    registry = None if WINDOWS else synthetic.root.parent / f"reg-{os.urandom(3).hex()}"
    return attempt.bind_stage(name, registry=registry)


def _bound(synthetic, value=None, *, record_owned=True, initialize=True):
    if initialize:
        synthetic.initialize()
    attempt = admit(synthetic, value)
    binding = _bind(synthetic, attempt, value["stages"][0]["name"] if value else "qualification")
    if record_owned:
        if WINDOWS:
            attempt.stage_started(binding, os.getpid())
        else:
            leader = synthetic.leader()
            attempt.stage_started(binding, leader["pid"], leader=leader)
    return attempt, binding


def _stage_pid(attempt, binding) -> int:
    return attempt.record["stages"][binding.index]["pid"]


def _outcome(attempt, binding, **changes) -> dict:
    """An ended stage's outcome as the gate records it on this platform (POSIX: with its observer's accounting)."""
    outcome = {"ended": "exited", "returncode": 0, "pid": _stage_pid(attempt, binding), "seconds": 0.2,
               "remaining": [], "survivors": [], "job_closed": True if WINDOWS else None}
    if not WINDOWS:
        stage = attempt.record["stages"][binding.index]["posix"]
        outcome.update(doubts=[], posix={"leader": stage["leader"], "registry": stage["registry"],
                                         "coalition": stage["coalition"], "boot": stage["boot"], "census": "complete",
                                         "registered": [], "reservations": [], "refusals": [], "platform_services": []})
    outcome.update(changes)
    return outcome


def test_a_child_inside_its_admitted_stage_job_is_admitted_and_the_same_binding_outside_it_is_not(synthetic):
    value = identity(mode="full", scope="full")
    value["stages"][0]["name"] = "pytest"
    if not WINDOWS:
        synthetic.initialize()
        attempt = admit(synthetic, value)
        binding = _bind(synthetic, attempt, "pytest")
        try:
            _posix_membership_controls(synthetic, attempt, binding)
        finally:
            attempt.interrupt("test end")
        return
    attempt, binding = _bound(synthetic, value)
    try:
        code, text = synthetic.probe("stage", "real-app-launch", env=binding.env, job=binding.job)
        assert code == 0 and json.loads(text) == [], text
        code, text = synthetic.probe("nested", "real-app-launch", env=binding.env, job=binding.job)
        assert code == 0 and json.loads(text) == [], "a nested operation job inside the stage is still inside it"
        code, text = synthetic.probe("node", "real-app-launch", "files/tests/test_x.py::test_heavy[case]",
                                     env=binding.env, job=binding.job)
        assert json.loads(text) == [], "a permitted node (and its parameters) inside the stage"
        code, text = synthetic.probe("node", "real-app-launch", "files/tests/test_x.py::test_other", env=binding.env,
                                     job=binding.job)
        assert any("does not permit real-app-launch for" in problem for problem in json.loads(text)), text
        code, text = synthetic.probe("stage", "install", env=binding.env, job=f"{binding.job}x")
        problems = json.loads(text)
        assert any("does not permit install" in problem for problem in problems), text
        code, text = synthetic.probe("stage", "real-app-launch", env=binding.env)
        assert any("cannot be opened" in problem for problem in json.loads(text)), "the stage's job ended with its stage"
        # The same binding copied to a process outside a live stage job: the job exists, this process is not in it.
        job = winproc()._Job(binding.job)
        member = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"],
                                  creationflags=winproc().CREATE_SUSPENDED)
        try:
            job.adopt_and_resume(member)
            code, text = synthetic.probe("stage", "real-app-launch", env=binding.env)
            assert any("not inside stage 0's job" in problem for problem in json.loads(text)), text
        finally:
            job.terminate()
            member.wait(timeout=30)
            job.close()
    finally:
        attempt.interrupt("test end")


def _posix_membership_controls(synthetic, attempt, binding):
    """Revision 47: inside the running stage's own session a child is admitted, for its own effects and nodes only; the
    same binding in a process outside that session, or after the stage ended, is not."""
    stage = (attempt, binding)
    code, text = synthetic.probe("stage", "real-app-launch", env=binding.env, stage=stage)
    assert code == 0 and json.loads(text) == [], text
    code, text = synthetic.probe("node", "real-app-launch", "files/tests/test_x.py::test_heavy[case]", env=binding.env,
                                 stage=stage)
    assert json.loads(text) == [], "a permitted node (and its parameters) inside the stage"
    code, text = synthetic.probe("node", "real-app-launch", "files/tests/test_x.py::test_other", env=binding.env,
                                 stage=stage)
    assert any("does not permit real-app-launch for" in problem for problem in json.loads(text)), text
    code, text = synthetic.probe("stage", "install", env=binding.env, stage=stage)
    assert any("does not permit install" in problem for problem in json.loads(text)), text
    # The same binding in a process outside the stage's session while the stage (a held leader) still runs.
    leader = synthetic.leader()
    attempt.stage_started(binding, leader["pid"], leader=leader)
    code, text = synthetic.probe("stage", "real-app-launch", env=binding.env)
    assert any("outside the admitted stage's session" in problem for problem in json.loads(text)), text
    synthetic.end_leaders()
    code, text = synthetic.probe("stage", "real-app-launch", env=binding.env)
    assert any("leader has ended" in problem for problem in json.loads(text)), "the stage ended with its leader"


DETACHING_STAGE = '''
import importlib.util, json, os, subprocess, sys
from pathlib import Path
helpers = Path(sys.argv[1])
spec = importlib.util.spec_from_file_location("stage_rc", helpers / "routine_context.py")
rc = importlib.util.module_from_spec(spec)
sys.modules["stage_rc"] = rc
spec.loader.exec_module(rc)
adm = rc.admission_module()
probe = [sys.executable, sys.argv[2], "stage", "real-app-launch"]
mode = sys.argv[3]
if mode == "registered":
    child = adm.launch_detached(probe, label="inert registered window", stdout=subprocess.PIPE, text=True)
else:
    child = subprocess.Popen(probe, start_new_session=True, stdout=subprocess.PIPE, text=True)
print(json.dumps({"pid": child.pid, "sid": os.getsid(child.pid), "problems": json.loads(child.communicate(timeout=60)[0])}))
'''


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage handoff is macOS's (A5-M)")
@pytest.mark.parametrize("mode", ["registered", "unregistered"])
def test_a_registered_detachment_is_inside_its_stage_and_an_unregistered_one_is_not(synthetic, mode):
    """Revision 47: a separate-session child started through the pre-effect handoff is reserved, identified, registered
    and acknowledged before it runs, proves membership through its registered session, and is accounted ended; the same
    child started in a new session without the handoff is refused its effects. Neither leaves anything behind."""
    value = identity(mode="full", scope="full")
    value["stages"][0]["name"] = "pytest"
    synthetic.initialize()
    attempt = admit(synthetic, value)
    binding = _bind(synthetic, attempt, "pytest")
    script = synthetic.root.parent / "detaching.py"
    script.write_text(DETACHING_STAGE, encoding="utf-8")
    try:
        result, text = synthetic.run_stage((attempt, binding), [sys.executable, str(script),
                                                                str(synthetic.root / GATE / "helpers"),
                                                                str(synthetic.root / PROBE_ENTRY), mode],
                                           {**os.environ, **binding.env})
        reported = json.loads(text.splitlines()[-1])
        assert reported["sid"] == reported["pid"] != result.pid, "the child led a session of its own"
        stage = attempt.record["stages"][binding.index]["posix"]
        if mode == "registered":
            assert reported["problems"] == [], reported
            assert [item["child"]["pid"] for item in stage["detached"]] == [reported["pid"]]
            assert [item["id"] for item in stage["reservations"]] == [item["id"] for item in stage["detached"]]
            assert result.clean and result.posix["registered"][0]["retired"] is True, result.record()
        else:
            assert any("outside the admitted stage's session" in p for p in reported["problems"]), reported
            assert stage["detached"] == [] and stage["reservations"] == []
            assert result.clean, "the unregistered child ended before the stage did: nothing was left to account"
    finally:
        attempt.interrupt("test end")


@pytest.mark.parametrize("tamper, needle", [
    ("nonce", "copied or replayed binding"), ("ended", "is ended, not running"), ("deadline", "past its admitted deadline"),
    ("finished", "is interrupted, not running")])
def test_a_replayed_ended_late_or_finished_binding_is_refused_even_inside_a_job_of_the_same_name(synthetic, tamper, needle):
    attempt, binding = _bound(synthetic)
    env = dict(binding.env)
    try:
        if tamper == "nonce":
            env["ACT_ADMISSION_STAGE"] = env["ACT_ADMISSION_STAGE"][:-16] + "0" * 16
        elif tamper == "ended":
            attempt.stage_ended(binding, _outcome(attempt, binding))
        elif tamper == "deadline":
            attempt.record["stages"][0]["deadline_at"] = "2000-01-01T00:00:00Z"
            attempt.store.update(attempt.record)
        else:
            attempt.interrupt("finished before the replay")
        code, text = synthetic.probe("stage", "real-app-launch", env=env, job=binding.job if WINDOWS else None)
        assert any(needle in problem for problem in json.loads(text)), text
    finally:
        attempt.interrupt("test end")


def test_a_stage_outside_the_admitted_scope_or_count_never_binds(synthetic):
    attempt, _binding = _bound(synthetic)
    try:
        for name in ("pytest", "qualification"):
            with pytest.raises(synthetic.admission.Refused) as refused:
                _bind(synthetic, attempt, name)
            assert refused.value.kind == "scope", name
    finally:
        attempt.interrupt("test end")


def test_the_routine_guard_admits_no_declared_boundary_without_a_bound_stage(monkeypatch):
    monkeypatch.setenv("PYTEST_CURRENT_TEST", "files/tests/test_x.py::test_heavy (call)")
    assert routine_effects.admitted("real-app-launch") is False
    monkeypatch.setenv("ACT_ADMISSION_STAGE", f"{'a' * 32}/0/{'b' * 16}")
    assert routine_effects.admitted("real-app-launch") is False, "a made-up binding admits nothing"
    with routine_effects.expected_refusals("real-app-launch"):
        with pytest.raises(routine_effects.EffectRefused):
            routine_effects.require("real-app-launch", "a synthetic negative control")


# --------------------------------------------------------------------------- #
# D. Interruption, cleanup and manual recovery
# --------------------------------------------------------------------------- #
def test_an_interruption_after_consumption_but_before_any_stage_blocks_until_recovery_and_is_never_refunded(synthetic):
    adm = synthetic.admission
    synthetic.initialize()
    attempt = admit(synthetic)
    attempt.interrupt("failed before the stage started")
    record = adm.ControlStore(synthetic.authority).read(attempt.id)
    assert record["state"] == "interrupted" and record["stages"] == [] and record["terminal"] is None
    with pytest.raises(adm.Refused) as refused:
        admit(synthetic)
    assert refused.value.kind == "unresolved"
    disposition = adm.recover(synthetic.authority, attempt.id)
    assert disposition["previous_state"] == "interrupted" and disposition["stages"] == []
    again = admit(synthetic)
    try:
        assert again.id != attempt.id, "a new attempt, from a new authorization"
    finally:
        again.close("run", "seal", "FAIL")


def test_unverified_cleanup_leaves_the_attempt_unresolved(synthetic):
    adm = synthetic.admission
    attempt, binding = _bound(synthetic)
    attempt.stage_ended(binding, _outcome(attempt, binding, survivors=[{"pid": 1, "image": "x"}]))
    attempt.close("run", "seal", "FAIL")
    record = adm.ControlStore(synthetic.authority).read(attempt.id)
    assert record["state"] == "unresolved" and record["terminal"]["cleanup"] == "unresolved"
    assert "owned survivor" in record["terminal"]["doubts"][0]
    with pytest.raises(adm.Refused) as refused:
        admit(synthetic)
    assert refused.value.kind == "unresolved"


@pytest.mark.skipif(not WINDOWS, reason="Windows behaviour")
def test_recovery_refuses_while_a_recorded_stage_job_still_holds_a_process_and_never_touches_a_bystander(synthetic):
    """Manual recovery judges the job the record names, never a pid or an image name: while it still holds a process the
    recovery refuses and changes nothing; an unrelated python process (the same image) is never touched; once the job is
    gone the attempt is recovered with its original evidence kept."""
    adm = synthetic.admission
    attempt, binding = _bound(synthetic)
    attempt.interrupt("the gate stopped while its stage still ran")
    bystander = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"])
    job = winproc()._Job(binding.job)
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"],
                               creationflags=winproc().CREATE_SUSPENDED)
    try:
        job.adopt_and_resume(sleeper)
        with pytest.raises(adm.Refused) as refused:
            adm.recover(synthetic.authority, attempt.id)
        assert refused.value.kind == "unsafe" and "is active with" in str(refused.value)
        assert adm.ControlStore(synthetic.authority).read(attempt.id)["state"] == "interrupted", "nothing was changed"
        job.terminate()
        sleeper.wait(timeout=30)
        assert job.close() is True
        disposition = adm.recover(synthetic.authority, attempt.id)
        assert disposition["stages"][0]["job_state"] == "gone"
        assert bystander.poll() is None, "an unrelated process of the same image is untouched"
        record = adm.ControlStore(synthetic.authority).read(attempt.id)
        assert record["state"] == "recovered" and record["stages"][0]["nonce"] == binding.nonce
    finally:
        bystander.kill()
        bystander.wait(timeout=30)
        if sleeper.poll() is None:
            sleeper.kill()
        job.close()


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage recovery is macOS's (A5-M)")
def test_posix_recovery_refuses_while_a_recorded_stage_still_holds_a_process_and_never_touches_a_bystander(synthetic):
    """Revision 47: recovery judges the recorded leader's identity and session, never a name: while it still runs the
    recovery refuses and changes nothing; an unrelated process of the same image is untouched; once it is gone the attempt
    is recovered with its evidence kept. A recorded reservation that never reached a registration keeps it unrecoverable."""
    adm = synthetic.admission
    attempt, binding = _bound(synthetic)
    attempt.interrupt("the gate stopped while its stage still ran")
    bystander = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], start_new_session=True)
    try:
        with pytest.raises(adm.Refused) as refused:
            adm.recover(synthetic.authority, attempt.id)
        assert refused.value.kind == "unsafe" and "is active with" in str(refused.value)
        assert adm.ControlStore(synthetic.authority).read(attempt.id)["state"] == "interrupted", "nothing was changed"
        synthetic.end_leaders()
        disposition = adm.recover(synthetic.authority, attempt.id)
        assert disposition["stages"][0]["job_state"] == "gone"
        assert bystander.poll() is None, "an unrelated process of the same image is untouched"
        record = adm.ControlStore(synthetic.authority).read(attempt.id)
        assert record["state"] == "recovered" and record["stages"][0]["nonce"] == binding.nonce
    finally:
        bystander.kill()
        bystander.wait(timeout=30)
    attempt, binding = _bound(synthetic, initialize=False)
    attempt.posix_event(binding, "reservation", {"id": "c" * 32, "label": "never registered",
                                                 "launcher": {"pid": 1, "start": [1, 0]}})
    attempt.interrupt("the launcher died between reservation and registration")
    synthetic.end_leaders()
    with pytest.raises(adm.Refused) as refused:
        adm.recover(synthetic.authority, attempt.id)
    assert refused.value.kind == "unsafe" and "never reached a registration" in str(refused.value)


def test_recovery_of_a_resolved_or_unknown_attempt_refuses(synthetic):
    adm = synthetic.admission
    synthetic.initialize()
    attempt = admit(synthetic)
    attempt.close("run", "seal", "FAIL")
    for target, kind in ((attempt.id, "resolved"), ("f" * 32, "malformed"), ("not-an-id", "malformed")):
        with pytest.raises(adm.Refused) as refused:
            adm.recover(synthetic.authority, target)
        assert refused.value.kind == kind, target


# --------------------------------------------------------------------------- #
# E. Evidence
# --------------------------------------------------------------------------- #
def _sealed(synthetic):
    adm = synthetic.admission
    requires = {"exact": {"semantics": "fresh-windows/4", "expectation": "optional-engines-assets/1"}}
    plan = {"mode": "qualification", "scenario": "m4b-scaling", "status": "COMPLETE", "policy_digest": "d" * 64}
    value = identity(plan_digest=adm.digest_of(plan), scenario_contract={"pass_requires": adm.digest_of(requires),
                     "semantics": "fresh-windows/4", "expectation_kind": "optional-engines-assets/1"})
    attempt, binding = _bound(synthetic, value)
    outcome = _outcome(attempt, binding)
    attempt.stage_ended(binding, outcome)
    system, machine = PLATFORM.split("/")
    results = {"mode": "qualification", "status": "PASS", "run_id": "run-1", "admission": attempt.evidence(),
               "identity": {"git_tree": value["tree"], "start": {"head": value["head"], "sha256": value["fingerprint"]}},
               "environment": {"sys_platform": system, "machine": machine},
               "stages": [{"name": "qualification:m4b-scaling", "argv": [],
                           "ownership": "job" if WINDOWS else "posix-session",
                           "owned_remaining": [], "owned_survivors": [], **outcome}],
               "qualification": {"ran": {"m4b-scaling": "PASS"},
                                 "contract": {"pass_requires": requires, "expectation": {"sha256": value["expectation"]}}}}
    results["seal"] = "s" * 64
    attempt.close("run-1", results["seal"], "PASS")
    return results, plan, value["tree"]


def test_admission_evidence_establishes_a_current_heavyweight_pass_only_when_complete_and_agreeing(synthetic):
    adm = synthetic.admission
    results, plan, tree = _sealed(synthetic)
    authority = synthetic.authority
    assert adm.evidence_problems(results, synthetic_ok=True, authority=authority, plan=plan, expected_tree=tree) == []
    assert any("not an owner's authorization" in p for p in adm.evidence_problems(results, synthetic_ok=False,
                                                                                  authority=authority))
    damages = {
        "another HEAD": lambda r: r["identity"]["start"].update(head="9" * 40),
        "another Git tree": lambda r: r["identity"].update(git_tree="9" * 40),
        "another fingerprint": lambda r: r["identity"]["start"].update(sha256="9" * 64),
        "another platform": lambda r: r["environment"].update(machine="aarch64"),
        "missing release": lambda r: r["admission"].pop("authorization"),
        "wrong job command": lambda r: r["stages"][0].update(argv=["other"]),
        "wrong child exit": lambda r: r["stages"][0].update(returncode=7),
        "absent closure": lambda r: r["admission"]["stages"][0]["outcome"].pop("job_closed" if WINDOWS else "posix"),
        "different expectation": lambda r: r["qualification"]["contract"]["expectation"].update(sha256="9" * 64),
        "another scenario": lambda r: r["qualification"].update(ran={"fresh-windows": "PASS"}),
        "an unended stage": lambda r: r["admission"]["stages"][0].update(state="running"),
        "survivors": lambda r: r["admission"]["stages"][0]["outcome"].update(survivors=[{"pid": 1}]),
        "an edited identity": lambda r: r["admission"]["identity"].update(network="online-setup"),
        "another run": lambda r: r.update(run_id="run-2"),
        "no stages": lambda r: r["admission"].update(stages=[]),
    }
    if not WINDOWS:  # Revision 47: the POSIX accounting is evidence too
        damages.update({
            "an ownership doubt": lambda r: r["admission"]["stages"][0]["outcome"].update(doubts=["x"]),
            "an incomplete census": lambda r: r["admission"]["stages"][0]["outcome"]["posix"].update(census="failed"),
            "a Job Object fact": lambda r: r["admission"]["stages"][0]["outcome"].update(job_closed=True),
            "a Windows contract": lambda r: r["admission"].update(format="act-admission/2"),
            "another stage ownership": lambda r: r["stages"][0].update(ownership="process-group"),
        })
    for name, damage in damages.items():
        damaged = json.loads(json.dumps(results))
        damage(damaged)
        assert adm.evidence_problems(damaged, synthetic_ok=True, authority=authority, plan=plan, expected_tree=tree), name
    historical = {key: value for key, value in results.items() if key != "admission"}
    assert "sealed before act-admission/1" in adm.evidence_problems(historical, synthetic_ok=True, authority=authority)[0]
    assert adm.evidence_problems({**historical, "mode": "focused"}, synthetic_ok=False, authority=None) == [], \
        "routine evidence is not judged by admission"
    assert adm.evidence_problems({**historical, "status": "FAIL"}, synthetic_ok=False, authority=None) == []

def test_expiry_is_checked_at_exclusive_consumption_after_revalidation(synthetic, monkeypatch):
    adm = synthetic.admission
    synthetic.initialize()
    starting = adm.time.time()
    value = identity()

    def confirm(authority, candidate, attempt):
        return adm.synthetic_confirm(candidate, attempt, "accept", clock=lambda: starting)

    def revalidate():
        monkeypatch.setattr(adm.time, "time", lambda: starting + adm.AUTHORIZATION_SECONDS + 1)
        return value

    with pytest.raises(adm.Refused, match="expired") as refused:
        adm.admit(synthetic.authority, value, revalidate, confirm=confirm)
    assert refused.value.kind == "expired"
    assert adm.ControlStore(synthetic.authority).records() == []


@pytest.mark.parametrize("changes", [{"kind": "owner"}, {"interaction": "console"},
                                     {"confirmed_at": "2000-01-01T00:00:00Z"}])
def test_confirmation_kind_interaction_and_chronology_cannot_disagree(synthetic, changes):
    adm = synthetic.admission
    synthetic.initialize()
    value = identity()

    def confirm(authority, candidate, attempt):
        return replace(adm.confirm_for(authority, candidate, attempt), **changes)

    with pytest.raises(adm.Refused) as refused:
        adm.admit(synthetic.authority, value, lambda: value, confirm=confirm)
    assert refused.value.kind == "confirmation"
    assert adm.ControlStore(synthetic.authority).records() == []


def test_console_expires_without_receiving_an_input_event(synthetic):
    from types import SimpleNamespace

    timestamps = iter([9.0, 10.0])
    keyboard = SimpleNamespace(kbhit=lambda: False)
    with pytest.raises(synthetic.admission.Refused, match="timed out"):
        synthetic.admission._console_answer(10.0, io.StringIO(), keyboard=keyboard,
                                           clock=lambda: next(timestamps), pause=lambda seconds: None)


def test_started_stage_missing_job_close_stays_unresolved(synthetic):
    """Windows: no verified job closure; POSIX (Revision 47): no observer accounting. Neither is verified cleanup."""
    attempt, binding = _bound(synthetic)
    attempt.stage_ended(binding, {"ended": "exited", "pid": _stage_pid(attempt, binding), "remaining": [], "survivors": []})
    verified, _ = attempt.cleanup_verified()
    attempt.close("run", "seal", "FAIL")
    assert verified is False
    assert attempt.state == "unresolved"


@pytest.mark.skipif(WINDOWS, reason="POSIX accounting (Revision 47)")
@pytest.mark.parametrize("damage, needle", [
    (None, None), ("doubt", "ownership doubts"), ("census", "census was not complete"),
    ("unretired", "was not confirmed ended"), ("unregistered", "never reached a registration"),
    ("job", "Job Object fact"), ("foreign", "not a POSIX stage"), ("revision-47", "not a POSIX stage"),
    ("other-coalition", "coalition and boot"), ("other-boot", "coalition and boot")])
def test_posix_cleanup_is_verified_only_with_complete_confirmed_accounting(synthetic, damage, needle):
    """Revision 47: a POSIX stage's cleanup is verified only by its observer's complete census with no doubt, every
    reservation registered and every durable registration confirmed ended -- never by a kill request or a Windows fact."""
    import copy

    attempt, binding = _bound(synthetic)
    try:
        child = {"pid": 4242, "start": [1, 2], "pgid": 4242, "sid": 4242, "ppid": _stage_pid(attempt, binding)}
        if damage in ("unretired", "unregistered"):
            attempt.posix_event(binding, "reservation", {"id": "d" * 32, "label": "window",
                                                         "launcher": {"pid": 1, "start": [1, 0]}})
        if damage == "unretired":
            attempt.posix_event(binding, "registration", {"id": "d" * 32, "label": "window", "child": child})
        stage = copy.deepcopy(attempt.record["stages"][binding.index])
        outcome = _outcome(attempt, binding)
        if damage == "doubt":
            outcome["doubts"] = ["pid 9 cannot be attributed"]
        elif damage == "census":
            outcome["posix"]["census"] = "failed"
        elif damage == "unretired":
            outcome["posix"]["registered"] = [{"id": "d" * 32, "label": "window", "child": child, "retired": False}]
        elif damage == "job":
            outcome["job_closed"] = True
        elif damage == "foreign":
            stage["job"] = "Global\\ACT-Admission-x"
        elif damage == "revision-47":  # act-admission-posix/1's stage facts: no recorded coalition or boot (Revision 48)
            del stage["posix"]["coalition"], stage["posix"]["boot"]
        elif damage == "other-coalition":
            outcome["posix"]["coalition"] += 1
        elif damage == "other-boot":
            outcome["posix"]["boot"] = "0" * 8 + "-0000-0000-0000-" + "0" * 12
        stage.update(state="ended", outcome=outcome)
        problems = synthetic.admission.cleanup_problems(stage, native=True)
        if damage is None:
            assert problems == [], problems
        else:
            assert problems and needle in problems[0], problems
    finally:
        attempt.interrupt("test end")


def test_failed_native_close_preserves_the_job_handle():
    from types import SimpleNamespace

    job = winproc()._Job.__new__(winproc()._Job)
    job.handle = 123
    job._kernel32 = SimpleNamespace(CloseHandle=lambda handle: False)
    assert job.close() is False
    assert job.handle == 123


def test_global_recovery_refuses_a_local_job_and_uncertain_suspended_launch(synthetic, monkeypatch):
    adm = synthetic.admission
    assert adm._job_state(r"Local\\ACT-Admission-unknown-session") == ("unknown", [])
    attempt, binding = _bound(synthetic, record_owned=False)
    attempt.begin_launch(binding)
    attempt.interrupt("inert reproduction of a crash before assignment")
    monkeypatch.setattr(adm, "_job_state", lambda name: ("gone", []))
    with pytest.raises(adm.Refused) as refusal:
        adm.recover(synthetic.authority, attempt.id)
    assert refusal.value.kind == "unsafe"
    assert any(attempt.id in problem for problem in attempt.store.blocking())


def test_pending_ownership_is_reviewed_and_preserved_without_a_permanent_block(synthetic, monkeypatch):
    adm = synthetic.admission
    attempt, binding = _bound(synthetic, record_owned=False)
    attempt.interrupt("interrupted before launch was published")
    store = attempt.store
    pending = store.attempts / f"{attempt.id}.json.next"
    update = store.read(attempt.id)
    if WINDOWS:
        update["stages"][0].update(launch="owned", pid=1234)
    else:  # Revision 47: the pending update names a real, still-running held leader
        leader = synthetic.leader()
        update["stages"][0].update(launch="owned", pid=leader["pid"])
        update["stages"][0]["posix"]["leader"] = {key: leader[key] for key in ("pid", "start", "pgid", "sid", "ppid")}
    update["seal"] = adm.seal_of(update)
    store._write_new(pending, update)
    if WINDOWS:
        monkeypatch.setattr(adm, "_job_state", lambda name: ("active", [1234]))
    with pytest.raises(adm.Refused, match="active"):
        adm.recover(synthetic.authority, attempt.id)
    assert pending.exists()
    if WINDOWS:
        monkeypatch.setattr(adm, "_job_state", lambda name: ("gone", []))
    else:
        synthetic.end_leaders()
    adm.recover(synthetic.authority, attempt.id)
    assert not pending.exists()
    assert store.read(attempt.id, suffix=".interrupted") == update
    assert store.blocking() == []


def test_attempt_budget_caps_stage_and_revokes_gate_permission(synthetic, monkeypatch):
    adm = synthetic.admission
    synthetic.initialize()
    attempt = admit(synthetic)
    started = adm.time.monotonic()
    wall = adm.time.time()

    try:
        monkeypatch.setattr(adm.time, "monotonic", lambda: started + 50)
        monkeypatch.setattr(adm.time, "time", lambda: wall + 50)
        binding = _bind(synthetic, attempt, "qualification")
        assert 8 < binding.execution_end - adm.time.monotonic() <= 10
        monkeypatch.setattr(adm.time, "monotonic", lambda: started + 78)
        monkeypatch.setattr(adm.time, "time", lambda: wall - 1000)
        assert not attempt.permits("real-app-launch")
    finally:
        attempt.interrupt("inert budget control")

@pytest.mark.parametrize("entry", ["fresh_copy", "panel_run"])
def test_qualification_child_callable_refuses_before_parsing_or_effects(entry):
    folder = GATE_DIR / "qualification"
    program = (
        f"import sys; sys.path.insert(0, {str(folder)!r}); import {entry}; "
        f"sys.argv[:] = ['unrelated-main']; {entry}.main()"
    )
    process = subprocess.run([sys.executable, "-B", "-c", program], env=_unmarked(),
                             capture_output=True, text=True, timeout=30)
    assert process.returncode == 2
    assert "outside an admitted heavyweight attempt" in process.stderr, process.stderr


@pytest.mark.parametrize("failure", ["assign", "publish", "resume"])
def test_a_failed_launch_stops_the_exact_child_before_releasing_the_job(monkeypatch, tmp_path, failure):
    from types import SimpleNamespace

    wp = winproc()
    calls = []

    def assign(job, process):
        calls.append(("assign", process))
        return failure != "assign"

    def resume(process):
        calls.append(("resume", process))
        return -1 if failure == "resume" else 0

    def publish(child):
        calls.append(("publish", child.pid))
        if failure == "publish":
            raise OSError("publication failed")

    job = wp._Job.__new__(wp._Job)
    job.handle = 12
    job._kernel32 = SimpleNamespace(AssignProcessToJobObject=assign,
                                    CloseHandle=lambda handle: calls.append(("close", handle)) or True)
    job._ntdll = SimpleNamespace(NtResumeProcess=resume)
    child = SimpleNamespace(_handle=24, pid=42, kill=lambda: calls.append(("kill", 24)),
                            wait=lambda timeout: calls.append(("wait", timeout)) or 1)
    monkeypatch.setattr(wp, "IS_WINDOWS", True)
    monkeypatch.setattr(wp, "_Job", lambda name: job)
    monkeypatch.setattr(wp.subprocess, "Popen", lambda argv, **kwargs: child)
    if not WINDOWS:
        monkeypatch.setattr(wp.ctypes, "get_last_error", lambda: 5, raising=False)
    with (tmp_path / "never-launched.log").open("w") as log, pytest.raises(OSError):
        wp._start(["inert"], log, tmp_path, {}, "global-test", before_resume=publish, kill_wait=1.0)
    expected = [("assign", 24)]
    if failure != "assign":
        expected.append(("publish", 42))
    if failure == "resume":
        expected.append(("resume", 24))
    assert calls == [*expected, ("kill", 24), ("wait", 1.0), ("close", 12)]

@pytest.mark.parametrize("stall, expected", [(None, "timeout"), (0.2, "stall")])
def test_native_inert_supervision_honors_the_absolute_execution_deadline(tmp_path, stall, expected):
    import time

    wp = winproc()
    deadline = time.monotonic() + 0.8
    child = wp.run_supervised([sys.executable, "-B", "-c", "import time; time.sleep(20)"],
                              log_path=tmp_path / "owned.log", cwd=tmp_path, env=os.environ,
                              timeout=15, execution_end=deadline, stall=stall, kill_wait=2.0, drain=0.2,
                              job_name=f"Global\\ACT-Admission-inert-{os.urandom(12).hex()}" if WINDOWS else None)
    assert child.ended == expected and child.pid is not None
    assert child.clean and child.returncode is not None
    assert child.job_closed is (True if WINDOWS else None)
    assert child.seconds < 5


# --------------------------------------------------------------------------- #
# F. The POSIX pre-effect handoff and its accounting (A5-M, Revision 47; helpers/posix_stage.py)
# --------------------------------------------------------------------------- #
#: A stage leader's body: ``launch`` an inert program through the handoff (it writes ``effect`` only if it ever runs),
#: with an optional fault; or ``member`` (a session member that outlives the leader). Prints what happened as JSON.
STAGE_BODY = '''
import importlib.util, json, os, subprocess, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location("stage_posix", sys.argv[1])
ps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ps)
mode, fault, out = sys.argv[2], sys.argv[3], Path(sys.argv[4])
registry = Path(os.environ["R47_REGISTRY"])
if mode == "member":
    subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    sys.exit(0)
kwargs = {}
if fault == "substituted-identity":
    real = ps.identify
    ps.identify = lambda pid: dict(real(pid), start=[1, 0]) if pid != os.getpid() else real(pid)
elif fault == "no-observer":
    registry = out / "nobody"
    registry.mkdir()
    kwargs["timeout"] = 1.0
elif fault == "child-dies":
    kwargs["after_spawn"] = lambda proc: (proc.kill(), proc.wait())
program = [sys.executable, "-c", "import sys; open(sys.argv[1], 'w').write('ran')", str(out / "effect")]
try:
    child = ps.launch_detached(program, registry=registry, token=os.environ["R47_TOKEN"], label="inert", **kwargs)
    print(json.dumps({"launched": child.pid, "code": child.wait(30), "sid": os.getsid(0)}))
except ps.HandoffRefused as exc:
    print(json.dumps({"refused": str(exc)}))
'''


def _observed_stage(tmp_path, mode: str, fault: str = "none", *, persist=None, timeout: float = 30):
    """Run STAGE_BODY as a real held, observed stage leader (winproc.run_supervised with a StageObserver)."""
    ps = winproc()._posix_stage()
    records = []

    def keep(kind, entry):
        if persist is not None:
            persist(kind, entry)
        records.append(kind)

    token = f"{'a' * 32}/0/{'b' * 16}"
    observer = ps.StageObserver(tmp_path / "reg", token, keep)
    body = tmp_path / "stage.py"
    body.write_text(STAGE_BODY, encoding="utf-8")
    log = tmp_path / "stage.log"
    result = winproc().run_supervised(
        [sys.executable, "-B", str(body), str(GATE_DIR / "helpers" / "posix_stage.py"), mode, fault, str(tmp_path)],
        log_path=log, cwd=tmp_path, env={**os.environ, "R47_REGISTRY": str(tmp_path / "reg"), "R47_TOKEN": token},
        timeout=timeout, drain=1.0, kill_wait=3.0, observer=observer)
    said = [line for line in log.read_text(encoding="utf-8").splitlines() if line.startswith("{")]
    return result, records, json.loads(said[-1]) if said else {}


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage handoff is macOS's (A5-M)")
def test_the_pre_effect_handoff_releases_only_an_acknowledged_registered_identity(tmp_path):
    """Reserved and registered (durably, in that order) before the child runs; the child runs as that very process in a
    session of its own; the observer confirms it ended and the stage is clean."""
    result, records, said = _observed_stage(tmp_path, "launch")
    assert said.get("code") == 0 and (tmp_path / "effect").read_text() == "ran", said
    assert records == ["reservation", "registration"]
    [registered] = result.posix["registered"]
    assert registered["child"]["pid"] == said["launched"] == registered["child"]["sid"] != said["sid"]
    assert result.clean and registered["retired"] is True and result.ownership == "posix-session", result.record()


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage handoff is macOS's (A5-M)")
@pytest.mark.parametrize("fault", ["substituted-identity", "record-fails", "no-observer", "child-dies"])
def test_a_refused_or_unanswered_handoff_never_runs_the_child_and_never_reads_clean(tmp_path, fault):
    persist = None
    if fault == "record-fails":
        def persist(kind, _entry):
            if kind == "registration":
                raise OSError("inert record fault")
    result, records, said = _observed_stage(tmp_path, "launch", fault, persist=persist)
    assert "refused" in said and not (tmp_path / "effect").exists(), (said, "the held child never ran")
    if fault == "no-observer":
        assert "no acknowledgement" in said["refused"] and records == [], "nothing was reserved with this stage"
        return
    assert records == ["reservation"] and not result.clean, result.record()
    assert any("never reached a registration" in doubt for doubt in result.doubts), result.doubts


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage accounting is macOS's (A5-M)")
def test_a_kill_request_is_never_counted_as_an_end(tmp_path, monkeypatch):
    """A stage member the stop cannot end (the stop is faulted here) is a survivor: only a confirmed absence counts."""
    ps = winproc()._posix_stage()
    real = ps.signal_identity
    monkeypatch.setattr(ps, "signal_identity", lambda identity, sig: True)  # claims delivery, delivers nothing
    result, _records, _said = _observed_stage(tmp_path, "member")
    monkeypatch.setattr(ps, "signal_identity", real)
    assert result.remaining and result.survivors and not result.clean, result.record()
    for item in result.survivors:  # this test's own cleanup, by the recorded identity
        real(item, signal.SIGKILL)
    deadline = time.monotonic() + 10
    while any(ps.alive(item) for item in result.survivors) and time.monotonic() < deadline:
        time.sleep(0.05)
    assert not any(ps.alive(item) for item in result.survivors)


# --------------------------------------------------------------------------- #
# G. Unknown is never an end; interrupted recovery sees what the stage left (Revision 48, P48-1 and P48-2)
# --------------------------------------------------------------------------- #
class _KernelFault:
    """A deterministic native read fault for one pid, in front of the real libc/libproc (everything else is real):
    ``sysctl`` KERN_PROC_PID (its start time, state and account) or ``proc_pidinfo`` of one flavor fails with EIO."""

    def __init__(self, real, pid: int, kind: str) -> None:
        self.real, self.pid, self.kind = real, pid, kind

    def sysctl(self, mib, count, old, size, new, new_size):
        if self.kind == "kinfo" and count == 4 and list(mib[:3]) == [1, 14, 1] and mib[3] == self.pid:
            ctypes.set_errno(5)
            return -1
        return self.real.sysctl(mib, count, old, size, new, new_size)

    def proc_pidinfo(self, pid, flavor, arg, buffer, size):
        if pid == self.pid and self.kind == {3: "bsdinfo", 20: "coalition"}.get(flavor):
            ctypes.set_errno(5)
            return 0
        return self.real.proc_pidinfo(pid, flavor, arg, buffer, size)

    def __getattr__(self, name):
        return getattr(self.real, name)


def _fault(monkeypatch, ps, pid: int, kind: str) -> None:
    if kind == "kinfo":
        monkeypatch.setattr(ps, "_LIBC", _KernelFault(ps._libc(), pid, kind))
    else:
        monkeypatch.setattr(ps, "_LIBPROC", _KernelFault(ps._libproc(), pid, kind))


def _end_by_identity(ps, identity: dict) -> None:
    """The test's own cleanup of a process it made: by its exact recorded identity, confirmed."""
    if ps.signal_identity(identity, signal.SIGKILL):
        deadline = time.monotonic() + 10
        while ps.alive(identity) and time.monotonic() < deadline:
            time.sleep(0.05)
    assert not ps.alive(identity), identity


#: Leads a session of its own; starts one inert sleeper (``member``: in this session; ``orphan``: in a session of its
#: own, never registered), prints both identities' pids, and exits when its stdin closes, leaving the sleeper behind.
LEAVER = '''
import json, subprocess, sys
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=sys.argv[1] == "orphan")
print(json.dumps({"child": child.pid}), flush=True)
sys.stdin.read()
'''


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage accounting is macOS's (A5-M)")
@pytest.mark.parametrize("fault", ["kinfo", "bsdinfo", "coalition"])
def test_an_unreadable_owned_or_uncertain_process_is_never_accounted_as_ended_or_absent(tmp_path, monkeypatch, fault):
    """P48-1: a native read that fails is unknown, never an end and never an empty census entry. ``kinfo``: a registered
    detachment still running whose start time cannot be read; ``bsdinfo``: a member of the stage's session (its leader
    gone) whose process facts cannot be read; ``coalition``: a launchd-adopted, never-registered orphan born during the
    stage whose coalition cannot be read. Each still runs, so the stage is never clean; the fault removed, the test ends
    each by its exact identity."""
    ps = winproc()._posix_stage()
    observer = ps.StageObserver(tmp_path / "reg", "t", lambda kind, entry: None)
    observer.open()
    leaver = subprocess.Popen([sys.executable, "-c", LEAVER, "member" if fault == "bsdinfo" else "orphan"],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, start_new_session=True)
    target = None
    try:
        leader = ps.identify(leaver.pid)
        child = json.loads(leaver.stdout.readline())["child"]
        target = ps.identify(child)
        assert leader and target and leader["sid"] == leaver.pid
        leaver.stdin.close()
        leaver.wait(timeout=30)
        observer.set_leader(leader)
        if fault == "kinfo":  # a registered detachment (its reservation and registration as the observer records them)
            observer.reservations["e" * 32] = {"id": "e" * 32, "label": "window", "launcher": ps.brief(leader)}
            observer.registrations["e" * 32] = {"id": "e" * 32, "label": "window", "child": ps.brief(target)}
        deadline = time.monotonic() + 10
        while ps.identify(child) is None or ps.identify(child)["ppid"] != 1:  # adopted once its parent is gone
            assert time.monotonic() < deadline
            time.sleep(0.02)
        observer.close()
        _fault(monkeypatch, ps, child, fault)
        facts = observer.account(ended="exited", drain=0.3, kill_wait=0.5)
        monkeypatch.undo()
        assert ps.alive(target), "the faulted process still runs"
        assert facts["doubts"], facts
        if fault == "kinfo":
            assert facts["posix"]["registered"][0]["retired"] is not True, facts
        if fault == "bsdinfo":
            assert facts["posix"]["census"] != "complete", facts
    finally:
        monkeypatch.undo()
        if leaver.poll() is None:
            leaver.kill()
            leaver.wait(timeout=30)
        if target is not None:
            _end_by_identity(ps, target)


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage recovery is macOS's (A5-M)")
def test_posix_recovery_never_reads_an_unreadable_recorded_leader_as_gone(synthetic, monkeypatch):
    """P48-1 at recovery: the interrupted stage's recorded leader still runs but its start time cannot be read; recovery
    refuses and changes nothing. With the fault removed and the leader ended by identity, it recovers."""
    adm = synthetic.admission
    ps = adm._posix_stage_module()
    attempt, binding = _bound(synthetic)
    attempt.interrupt("the gate stopped while its stage still ran")
    leader = attempt.record["stages"][binding.index]["posix"]["leader"]
    _fault(monkeypatch, ps, leader["pid"], "kinfo")
    with pytest.raises(adm.Refused) as refused:
        adm.recover(synthetic.authority, attempt.id)
    monkeypatch.undo()
    assert refused.value.kind == "unsafe", refused.value
    assert adm.ControlStore(synthetic.authority).read(attempt.id)["state"] == "interrupted", "nothing was changed"
    synthetic.end_leaders()
    assert adm.recover(synthetic.authority, attempt.id)["stages"][0]["job_state"] == "gone"


#: An admitted gate in miniature, from the synthetic tree's own helpers: admit, bind, and run the stage body held and
#: observed exactly as verify.py does; the test kills it while the stage works (before any end-of-stage accounting).
KILLED_GATE = '''
import importlib.util, json, os, sys
from pathlib import Path
helpers, root, value, body, out = Path(sys.argv[1]), sys.argv[2], json.loads(Path(sys.argv[3]).read_text()), sys.argv[4], Path(sys.argv[5])
def load(name, stem):
    spec = importlib.util.spec_from_file_location(name, helpers / (stem + ".py"))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module
adm = load("kg_admission", "admission")
winproc = load("kg_winproc", "winproc")
authority, why = adm.authority_for(root)
attempt = adm.admit(authority, value, lambda: value, gate={"checkout": root, "run": "run-1"})
binding = attempt.bind_stage("qualification", registry=out / "reg")
observer = adm._posix_stage_module().StageObserver(out / "reg", binding.env["ACT_ADMISSION_STAGE"],
                                                   lambda kind, entry: attempt.posix_event(binding, kind, entry))
winproc.run_supervised([sys.executable, body, str(out)], log_path=out / "stage.log", cwd=out,
                       env={**os.environ, **binding.env}, timeout=120, drain=2, kill_wait=5, observer=observer,
                       on_start=lambda r: attempt.stage_started(binding, r.pid, leader=r.posix["leader"]))
'''

#: The stage: one never-registered sleeper in a session of its own (the negative control), its pid reported, then work.
LEAVING_STAGE = '''
import json, subprocess, sys, time
from pathlib import Path
out = Path(sys.argv[1])
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"], start_new_session=True)
(out / "child.json").write_text(json.dumps({"pid": child.pid}))
time.sleep(120)
'''


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage recovery is macOS's (A5-M)")
def test_interrupted_recovery_refuses_while_an_unregistered_descendant_of_the_stage_survives(synthetic):
    """P48-2: the gate is killed before end-of-stage accounting, the stage leader then ends, and a never-registered
    separate-session descendant of the stage keeps running. The attempt's recorded sessions are empty, but recovery must
    not resolve it: the stage's recorded coalition and birth show a survivor nobody accounted for. Recovery changes
    nothing and signals nothing (an unrelated sentinel is untouched); once the test ends that descendant by its exact
    identity, recovery resolves the attempt with its evidence kept."""
    adm = synthetic.admission
    ps = adm._posix_stage_module()
    synthetic.initialize()
    work = synthetic.root.parent / "kg"
    work.mkdir()
    (work / "identity.json").write_text(json.dumps(identity(deadline_seconds=adm.bound_deadline(identity()["stages"]))))
    (work / "gate.py").write_text(KILLED_GATE, encoding="utf-8")
    (work / "stage.py").write_text(LEAVING_STAGE, encoding="utf-8")
    sentinel = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(300)"], start_new_session=True)
    gate = subprocess.Popen([sys.executable, str(work / "gate.py"), str(synthetic.root / GATE / "helpers"),
                             str(synthetic.root), str(work / "identity.json"), str(work / "stage.py"), str(work)],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    descendant = None
    try:
        deadline = time.monotonic() + 60
        while not (work / "child.json").exists() and gate.poll() is None and time.monotonic() < deadline:
            time.sleep(0.05)
        descendant = ps.identify(json.loads((work / "child.json").read_text())["pid"])
        assert descendant is not None and descendant["sid"] == descendant["pid"]
        gate.kill()
        gate.wait(timeout=30)
        [name] = [path.name for path in (synthetic.control / "attempts").iterdir()]
        record = adm.ControlStore(synthetic.authority).read(name.split(".")[0])
        stage = record["stages"][0]
        assert record["state"] == "running" and stage["posix"]["detached"] == [] and "outcome" not in stage
        leader = stage["posix"]["leader"]
        _end_by_identity(ps, leader)  # the owner ends the recorded leader after inspection, as in the killed-gate test
        assert ps.alive(descendant), "the unregistered descendant outlived its stage"
        with pytest.raises(adm.Refused) as refused:
            adm.recover(synthetic.authority, record["attempt"])
        assert refused.value.kind == "unsafe", refused.value
        assert adm.ControlStore(synthetic.authority).read(record["attempt"])["state"] == "running", "nothing changed"
        assert ps.alive(descendant) and sentinel.poll() is None, "recovery signals nothing"
        _end_by_identity(ps, descendant)
        descendant = None
        disposition = adm.recover(synthetic.authority, record["attempt"])
        assert disposition["stages"][0]["job_state"] == "gone", disposition
        after = adm.ControlStore(synthetic.authority).read(record["attempt"])
        assert after["state"] == "recovered" and after["stages"] == record["stages"], "the original evidence stays"
        assert sentinel.poll() is None
    finally:
        if gate.poll() is None:
            gate.kill()
            gate.wait(timeout=30)
        if descendant is not None and ps.alive(descendant):
            _end_by_identity(ps, descendant)
        sentinel.kill()
        sentinel.wait(timeout=30)


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage recovery is macOS's (A5-M)")
def test_posix_recovery_findings_keep_this_boots_doubts_and_resolve_only_an_earlier_boots(synthetic):
    """Revision 48: in this boot an unregistered reservation or a recorded doubt keeps the stage unknown even when its
    leader is gone; a stage recorded in an earlier boot (nothing survives a restart) is gone. Read-only findings."""
    import copy

    adm = synthetic.admission
    attempt, binding = _bound(synthetic)
    try:
        synthetic.end_leaders()
        record = copy.deepcopy(attempt.record)
        stage = record["stages"][binding.index]
        assert [row["job_state"] for row in adm.recovery_findings([record])] == ["gone"]
        stage["posix"]["reservations"].append({"id": "c" * 32, "label": "never registered",
                                               "launcher": {"pid": 1, "start": [1, 0]}})
        stage["outcome"] = {"doubts": ["pid 9 cannot be attributed"]}
        [row] = adm.recovery_findings([record])
        assert row["job_state"].startswith("unknown"), row
        stage["posix"]["boot"] = "0" * 8 + "-0000-0000-0000-" + "0" * 12
        [row] = adm.recovery_findings([record])
        assert row["job_state"] == "gone" and row["pids"] == [], row
    finally:
        attempt.interrupt("test end")


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage accounting is macOS's (A5-M)")
def test_an_observation_tells_running_exited_reused_and_unknown_apart(monkeypatch):
    """P48-1's four dispositions on real inert processes: (A) the same identity still running; (B) exited, as a zombie
    and once reaped; (C) the pid naming a later process (here: a recorded start time it does not have) -- the recorded
    one is gone and the other is never signalled; (D) a failed read -- unknown: neither alive nor ended, never signalled."""
    ps = winproc()._posix_stage()
    proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        running = ps.identify(proc.pid)
        assert ps.observe(running) == ps.RUNNING and ps.alive(running) and not ps.retired(running)
        reused = dict(running, start=[running["start"][0] - 1, 0])
        assert ps.observe(reused) == ps.REUSED and ps.retired(reused) and not ps.signal_identity(reused, signal.SIGKILL)
        _fault(monkeypatch, ps, proc.pid, "kinfo")
        assert ps.observe(running) == ps.UNKNOWN and not ps.alive(running) and not ps.retired(running)
        assert not ps.signal_identity(running, signal.SIGKILL) and ps.identify(proc.pid) is None
        monkeypatch.undo()
        assert proc.poll() is None, "nothing was signalled"
        proc.kill()
        deadline = time.monotonic() + 10
        while ps.observe(running) == ps.RUNNING and time.monotonic() < deadline:
            time.sleep(0.02)
        assert ps.observe(running) == ps.EXITED and ps.retired(running), "a zombie has exited"
        proc.wait(timeout=30)
        assert ps.observe(running) == ps.EXITED and ps.retired(running), "reaped"
    finally:
        monkeypatch.undo()
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=30)


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage accounting is macOS's (A5-M)")
def test_a_recycled_session_number_is_never_owned_or_signalled(tmp_path):
    """Revision 48 (adjacent integrity): a registered detachment led session S and ended; later an unrelated process got
    pid S and started a session of its own, so S names that unrelated session now. The record is exactly that: the
    registration names session S with the earlier leader's start time, and an unrelated sentinel leads session S. Its
    session number is not the recorded session, so the stage's accounting must neither own nor signal it."""
    ps = winproc()._posix_stage()
    sentinel = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"], start_new_session=True)
    gone = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True)
    try:
        leader = ps.identify(gone.pid)
        bystander = ps.identify(sentinel.pid)
        assert leader and bystander and bystander["sid"] == sentinel.pid
        gone.wait(timeout=30)
        observer = ps.StageObserver(tmp_path / "reg", "t", lambda kind, entry: None)
        observer.open()
        observer.set_leader(leader)
        recorded = dict(ps.brief(bystander), start=[bystander["start"][0] - 5, 0], ppid=os.getpid())
        observer.reservations["f" * 32] = {"id": "f" * 32, "label": "window", "launcher": ps.brief(leader)}
        observer.registrations["f" * 32] = {"id": "f" * 32, "label": "window", "child": recorded}
        observer.close()
        facts = observer.account(ended="exited", drain=0.2, kill_wait=1.0)
        assert sentinel.poll() is None and ps.alive(bystander), "the unrelated session was signalled"
        assert sentinel.pid not in [item["pid"] for item in facts["remaining"]], facts
        assert facts["posix"]["registered"][0]["retired"] is True, "the recorded leader of S is gone (its pid reused)"
    finally:
        sentinel.kill()
        sentinel.wait(timeout=30)


# --------------------------------------------------------------------------- #
# H. One shared cleanup deadline (Revision 49): POSIX cleanup stays inside the reserve admission subtracts
# --------------------------------------------------------------------------- #
#: A stage leader that ignores SIGTERM and leaves one session member that ignores it too; prints the member's pid.
STUBBORN_STAGE = '''
import json, signal, subprocess, sys, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
member = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
print(json.dumps({"member": member.pid}), flush=True)
time.sleep(60)
'''


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage accounting is macOS's (A5-M)")
def test_posix_cleanup_never_outlasts_the_admitted_reserve_and_an_exhausted_budget_is_never_clean(tmp_path, monkeypatch):
    """Revision 49: admission reserves drain + 3 x kill-wait after a stage's execution window. Before, a stage whose
    processes outlived their stop could spend about 5 x kill-wait (leader stop, then four accounting waits). Here the leader
    ignores SIGTERM and the member's stop is faulted (it never ends), so every wait runs to its bound: cleanup must still
    end within the reserve, with the member a survivor (its exact identity kept, so it stays recoverable), a doubt naming
    the exhausted budget, and never a clean result."""
    ps = winproc()._posix_stage()
    real = ps.signal_identity
    monkeypatch.setattr(ps, "signal_identity", lambda identity, sig: True)  # claims delivery, delivers nothing
    observer = ps.StageObserver(tmp_path / "reg", "t", lambda kind, entry: None)
    body = tmp_path / "stage.py"
    body.write_text(STUBBORN_STAGE, encoding="utf-8")
    timeout, drain, kill_wait = 1.5, 0.5, 1.0
    result = winproc().run_supervised([sys.executable, "-B", str(body)], log_path=tmp_path / "stage.log", cwd=tmp_path,
                                      env=os.environ, timeout=timeout, drain=drain, kill_wait=kill_wait, observer=observer)
    monkeypatch.setattr(ps, "signal_identity", real)
    said = [json.loads(line) for line in (tmp_path / "stage.log").read_text().splitlines() if line.startswith("{")]
    survivors = result.survivors
    try:
        assert result.ended == "timeout" and said, result.record()
        assert result.seconds <= timeout + drain + 3 * kill_wait + 0.75, ("cleanup outlasted the reserve", result.seconds)
        assert [item["pid"] for item in survivors] == [said[0]["member"]] and ps.alive(survivors[0]), result.record()
        assert not result.clean and any("cleanup budget" in doubt for doubt in result.doubts), result.doubts
    finally:
        for item in survivors:  # the test's own cleanup, by the recorded identity
            _end_by_identity(ps, item)


@pytest.mark.skipif(not DARWIN, reason="the POSIX stage accounting is macOS's (A5-M)")
def test_a_failed_census_still_ends_known_identities_only_within_the_shared_cleanup_deadline(tmp_path, monkeypatch):
    """Revision 49: when the census fails, the identities already known are ended by identity, but only until the shared
    cleanup deadline: never two more full kill-waits past it. What is not confirmed ended stays a survivor."""
    ps = winproc()._posix_stage()
    sleeper = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    try:
        identity = ps.identify(sleeper.pid)
        observer = ps.StageObserver(tmp_path / "reg", "t", lambda kind, entry: None)
        observer.open()
        observer.tracked[identity["pid"]] = identity
        monkeypatch.setattr(ps, "signal_identity", lambda item, sig: True)  # claims delivery, delivers nothing
        monkeypatch.setattr(ps, "snapshot", lambda: (_ for _ in ()).throw(ps.Unobservable("inert census fault")))
        began = time.monotonic()
        facts = observer.account(ended="timeout", drain=0.0, kill_wait=2.0, end=began + 0.5)
        spent = time.monotonic() - began
        monkeypatch.undo()
        assert spent <= 0.5 + 0.5, ("the fallback outlasted the shared deadline", spent)
        assert facts["posix"]["census"] == "failed" and [item["pid"] for item in facts["survivors"]] == [sleeper.pid]
        assert any("cleanup budget" in doubt for doubt in facts["doubts"]), facts["doubts"]
    finally:
        sleeper.kill()
        sleeper.wait(timeout=30)
