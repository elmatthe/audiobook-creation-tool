"""Reduced heavyweight admission (v0.8.2 Phase 9B-2; plan decisions A5-W, A6-R; independent finding 9A-07).

One owner-supervised interactive authorization admits exactly one execution attempt of a named heavyweight scope (``--mode
full`` or one ``--mode qualification --scenario``) on this platform and this exact clean candidate, within its budget and
before its expiry. Nothing here is a grant store: the authorization exists only inside the gate process that displayed the
bound identity and read the owner's answer, and it is consumed when the attempt is admitted. What persists is evidence --
one sealed record per admitted attempt -- and that record can only block, never admit.

**Order.** The gate resolves the plan and finishes its metadata-only preparation, then: display the bound identity and read
the owner's confirmation -> acquire the machine-wide lock -> verify the control directory -> refuse while any earlier attempt
is unresolved -> re-resolve the identity and check the expiry -> consume (create the attempt's record exclusively, durably)
-> for each supervised stage, record its binding before the stage starts -> record each stage's end -> after the run's
results are sealed, record the terminal outcome (``closed`` when cleanup is verified, else ``unresolved``) -> release the
lock. An interruption records ``interrupted``; a crash leaves the record as it was. Only ``closed`` and ``recovered``
records let a later attempt start, and a later attempt always needs a new authorization.

**Windows (A5-W).** The lock is one named kernel mutex in the global namespace, the same for every checkout on this machine
(:data:`PRODUCTION_MUTEX`), created with an explicit protected security descriptor and verified on every open: its kernel
name, owner and access list. The control directory is one protected directory inside the D-1 development checkout
(:data:`PRODUCTION_CONTROL`), created only by an explicit initialization and verified before every use (no link on its
path, owner and access list). There is no fallback of any kind: a lock or directory that cannot be verified refuses.

**macOS (A5-M, v0.8.2 Revision 47).** The owner-approved machine-common authority is the directory
:data:`POSIX_CONTROL` (``/Users/Shared/ACT-Dev/heavyweight-admission``) for one developer account and cooperating agents,
created only by ``--admission-init``. The lock is a non-blocking ``flock`` on a held no-follow descriptor of that directory;
its device, inode and owner are recorded when it is created and checked through held descriptors on every acquisition and
release, so a replaced or renamed directory refuses. No elevation, no privileged service: a hostile process of the same
account can defeat it, and that is outside this model. Records follow their own contract, ``act-admission-posix/2``: the
Windows Job Object facts are never reinterpreted, and a Windows ``act-admission/2`` record is never accepted here (nor the
reverse). Every POSIX attempt before Revision 47 stays ineligible, and Revision 47's ``act-admission-posix/1`` records
(which lack the recovery facts below) are refused, never upgraded. Other POSIX platforms have no authority (BLOCKED).

**POSIX stages.** A stage starts held in a session of its own and is released only after its identity (pid, kernel start
time, group, session) is durably recorded; intentional detachments inside it are reserved, identified, registered and
acknowledged before they run; its end is accounted by identity with doubts (``helpers/posix_stage.py``). A child proves
it is inside the running stage by its session (the stage's, or a registered detachment's), never by the variable alone.
Revision 48: each POSIX stage records, when it is bound and so before anything starts, the gate's resource coalition and
this boot's identity, and the held leader is checked to be in that coalition before it is released. Recovery of an
attempt whose gate died before its end-of-stage accounting takes its own census from those facts: a launchd-adopted
process of this account born after the stage began in that coalition is a possible unregistered descendant and keeps the
attempt unresolved; an unreadable observation is never an end; a recorded boot that is not this one proves every recorded
process ended.

**Stages.** A stage of an admitted attempt runs in a named kill-on-close Job Object (``helpers/winproc.py``) and receives
``ACT_ADMISSION_STAGE=<attempt>/<stage index>/<nonce>``. A heavyweight entrypoint the stage starts is admitted only when the
attempt's record shows that stage running with that nonce, permits the entrypoint and its effect, is within its deadline,
and the process is a member of that stage's Job Object (:func:`stage_problems`). A copied variable outside the job, a
finished stage, a replayed nonce, another entrypoint or effect: refused.

**Trust boundary.** This is accident prevention for cooperating agents and an owner at the console, not authentication:
a real console proves only that someone could type the challenge, and the owner's own account can edit these files.
Repository agents never answer the challenge (AGENTS.md, A6-R).

**Synthetic fixtures.** Inside routine verification, a declared synthetic gate fixture (``helpers/routine_context.py``) may
name a synthetic authority -- the same constructor with a namespace suffix and a control directory inside the session's
disposable roots -- and a declared interaction from a closed vocabulary. Its records say ``synthetic`` and can never be
read as an owner's authorization; such a tree's gate starts only its declared stand-ins.

Standard library only (ctypes on Windows); loaded by file path from ``routine_context`` for the child checks.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import stat
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"

#: The admission contract an attempt's identity and a run's evidence name: Windows (A5-W) keeps act-admission/2 unchanged;
#: POSIX (A5-M, Revision 47) has its own, whose authority, lock and stage facts are POSIX ones.
WINDOWS_CONTRACT, POSIX_CONTRACT = "act-admission/2", "act-admission-posix/2"
CONTRACT = WINDOWS_CONTRACT if IS_WINDOWS else POSIX_CONTRACT
ATTEMPT_FORMAT = "act-admission-attempt/2" if IS_WINDOWS else "act-admission-posix-attempt/2"
AUTHORITY_FORMAT = "act-admission-authority/1" if IS_WINDOWS else "act-admission-posix-authority/1"
STAGE_ENV = "ACT_ADMISSION_STAGE"
IS_DARWIN = sys.platform == "darwin"

#: A5-W: one name for every checkout on this machine, in the global (machine-wide) kernel namespace.
PRODUCTION_MUTEX = "Global\\ACT-Dev-Heavyweight-Admission-1"
#: A5-W: the protected control directory, inside the approved D-1 development checkout and nowhere else. A development
#: location only: no application code, launcher or package depends on it.
D1_ROOT = Path("C:/ACT-Dev")
WINDOWS_CONTROL = D1_ROOT / "files" / "dev-work" / "heavyweight-admission"
#: A5-M (owner-approved, Revision 39/46): one machine-common directory for every checkout of this developer account.
POSIX_ANCHOR = Path("/Users/Shared")
POSIX_CONTROL = POSIX_ANCHOR / "ACT-Dev" / "heavyweight-admission"
POSIX_LOCK = "flock:ACT-Dev-Heavyweight-Admission-1"
PRODUCTION_CONTROL = WINDOWS_CONTROL if IS_WINDOWS else POSIX_CONTROL
SYNTHETIC_SUFFIX = "-synthetic-"
AUTHORITY_FILE = "authority.json"
ATTEMPTS = "attempts"

#: How long a displayed authorization stays acceptable.
AUTHORIZATION_SECONDS = 600
#: Record states. Only RESOLVED let another attempt start.
STATES = ("admitted", "running", "interrupted", "closed", "unresolved", "recovered")
RESOLVED = ("closed", "recovered")
#: The interactions a synthetic fixture may declare. None of them is an owner's authorization.
SYNTHETIC_INTERACTIONS = ("accept", "decline", "no-console", "late")
#: The roots an admitted acceptance stage may start (the runner and this platform's adapters).
_GATE = "files/dev-work/verification-gate/"
ACCEPTANCE_ROOTS = tuple(_GATE + relative for relative in (
    "acceptance_runner.py", "adapters/windows/app_launcher.py", "adapters/windows/control_target.py",
    "adapters/windows/setup_launcher.py")) if IS_WINDOWS else tuple(_GATE + relative for relative in (
    "acceptance_runner.py", "adapters/macos/app_launcher.py", "adapters/macos/control_target.py",
    "adapters/macos/setup_launcher.py"))

_ATTEMPT_ID = re.compile(r"^[0-9a-f]{32}$")
_NAMESPACE = re.compile(r"^[a-z0-9]{8,32}$")
_RECORD_NAME = re.compile(r"^([0-9a-f]{32})\.json(\.next|\.interrupted)?$")


class Refused(Exception):
    """An admission, binding or recovery that may not proceed. ``kind`` names the refusal for the record."""

    def __init__(self, kind: str, detail: str, facts: dict | None = None) -> None:
        super().__init__(detail)
        self.kind = kind
        #: What was observed before the refusal (the lock's state when it was taken, for one).
        self.facts = facts or {}


# --------------------------------------------------------------------------- #
# Authority
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Authority:
    """Which lock and control directory decide admission. ``anchor`` is the directory every component below which, down to
    ``control``, must be a real directory: the D-1 checkout for production, the session's disposable root for a fixture."""

    kind: str  # production | synthetic
    mutex: str
    control: Path
    anchor: Path
    interaction: str | None = None  # synthetic only

    def describe(self) -> dict:
        return {"kind": self.kind, "mutex": self.mutex, "control": str(self.control)}


def make_authority(namespace: str | None = None, control: Path | None = None, anchor: Path | None = None,
                   interaction: str | None = None) -> Authority:
    """The one constructor. Without a namespace it is the production authority; a synthetic one differs only by the
    declared suffix of the same name and its declared control directory (the relationship the tests prove)."""
    lock = PRODUCTION_MUTEX if IS_WINDOWS else POSIX_LOCK
    if namespace is None:
        if IS_WINDOWS:
            return Authority("production", PRODUCTION_MUTEX, PRODUCTION_CONTROL, D1_ROOT)
        return Authority("production", POSIX_LOCK, POSIX_CONTROL, POSIX_ANCHOR)
    if not _NAMESPACE.match(namespace):
        raise Refused("authority", f"a synthetic namespace must be 8-32 lower-case letters or digits, not {namespace!r}")
    return Authority("synthetic", lock + SYNTHETIC_SUFFIX + namespace, Path(control), Path(anchor), interaction)


def production_authority() -> Authority | None:
    """A5-W's authority on Windows, A5-M's on macOS (Revision 47); None on any other platform (BLOCKED)."""
    return make_authority() if IS_WINDOWS or IS_DARWIN else None


def _load_sibling(stem: str):
    """A sibling helper loaded by its file path, one module object per file (so the gate, ``routine_context`` and this
    module share one in-process admitted attempt even though the gate imports its helpers as a package)."""
    import importlib.util

    path = Path(__file__).with_name(stem + ".py").resolve()
    name = f"act_gate_{stem}_{hashlib.sha256(os.path.normcase(str(path)).encode()).hexdigest()[:12]}"
    module = sys.modules.get(name)
    if module is None:
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return module


def _context():
    return _load_sibling("routine_context")


def _within(path: Path, base: Path) -> bool:
    real, root = os.path.normcase(os.path.realpath(path)), os.path.normcase(os.path.realpath(base))
    return real == root or real.startswith(root.rstrip(os.sep) + os.sep)


def synthetic_authority(root, environ=None) -> Authority | None:
    """The synthetic authority a valid synthetic gate fixture at ``root`` declares, or None. Only inside routine
    verification; the control directory must lie inside the session's disposable roots, outside the tree, and never at,
    above or below the production control directory; the interaction must be from the closed vocabulary."""
    context = _context()
    environ = os.environ if environ is None else environ
    declaration = context.synthetic_fixture(root, environ)
    section = (declaration or {}).get("admission")
    if not isinstance(section, dict):
        return None
    namespace, control, interaction = section.get("namespace"), section.get("control"), section.get("interaction")
    if not isinstance(namespace, str) or not isinstance(control, str) or interaction not in SYNTHETIC_INTERACTIONS:
        return None
    control_path = Path(control)
    if not control_path.is_absolute():
        return None
    roots = [Path(part) for part in environ.get(context.DISPOSABLE_ENV, "").split(os.pathsep) if part]
    anchor = next((part for part in roots if _within(control_path, part)), None)
    if anchor is None or _within(control_path, Path(root)) or _within(control_path, PRODUCTION_CONTROL) or \
            _within(PRODUCTION_CONTROL, control_path):
        return None
    try:
        return make_authority(namespace, control_path, anchor, interaction)
    except Refused:
        return None


def own_root() -> Path:
    """The checkout this copy of the module belongs to (``files/dev-work/verification-gate/helpers/admission.py``)."""
    return Path(__file__).resolve().parents[4]


def authority_for(root=None, environ=None) -> tuple[Authority | None, str]:
    """The authority for a checkout: a declared synthetic fixture's own inside routine verification, otherwise the
    production authority. ``(None, why)`` when there is none."""
    environ = os.environ if environ is None else environ
    root = own_root() if root is None else Path(root)
    synthetic = synthetic_authority(root, environ)
    if synthetic is not None:
        return synthetic, ""
    if _context().in_routine(environ) and _context().synthetic_fixture(root, environ) is not None:
        return None, "this synthetic gate fixture declares no valid synthetic admission authority"
    production = production_authority()
    if production is None:
        return None, ("heavyweight admission on this platform is BLOCKED: no reviewed machine-common admission authority "
                      "exists for it")
    return production, ""


# --------------------------------------------------------------------------- #
# Windows primitives
# --------------------------------------------------------------------------- #
SYNCHRONIZE = 0x00100000
MUTEX_MODIFY_STATE = 0x0001
READ_CONTROL = 0x00020000
WRITE_DAC = 0x00040000
WRITE_OWNER = 0x00080000
JOB_OBJECT_QUERY = 0x0004
WAIT_OBJECT_0, WAIT_ABANDONED, WAIT_TIMEOUT, WAIT_FAILED = 0x0, 0x80, 0x102, 0xFFFFFFFF
ERROR_ALREADY_EXISTS, ERROR_ACCESS_DENIED, ERROR_INVALID_HANDLE = 183, 5, 6
ERROR_FILE_NOT_FOUND = 2
OWNER_SECURITY_INFORMATION, DACL_SECURITY_INFORMATION = 0x1, 0x4
SE_FILE_OBJECT, SE_KERNEL_OBJECT = 1, 6
SE_DACL_PROTECTED = 0x1000

_API = None


def _api():
    """Declared once per process. Every call that can fail is checked by its caller."""
    global _API
    if _API is not None:
        return _API
    import ctypes
    import ctypes.wintypes as w

    class SecurityAttributes(ctypes.Structure):
        _fields_ = [("nLength", w.DWORD), ("lpSecurityDescriptor", w.LPVOID), ("bInheritHandle", w.BOOL)]

    k = ctypes.WinDLL("kernel32", use_last_error=True)
    a = ctypes.WinDLL("advapi32", use_last_error=True)
    n = ctypes.WinDLL("ntdll")
    k.CreateMutexExW.argtypes = [ctypes.POINTER(SecurityAttributes), w.LPCWSTR, w.DWORD, w.DWORD]
    k.CreateMutexExW.restype = w.HANDLE
    k.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
    k.WaitForSingleObject.restype = w.DWORD
    k.ReleaseMutex.argtypes = [w.HANDLE]
    k.ReleaseMutex.restype = w.BOOL
    k.CloseHandle.argtypes = [w.HANDLE]
    k.CloseHandle.restype = w.BOOL
    k.CreateDirectoryW.argtypes = [w.LPCWSTR, ctypes.POINTER(SecurityAttributes)]
    k.CreateDirectoryW.restype = w.BOOL
    k.OpenJobObjectW.argtypes = [w.DWORD, w.BOOL, w.LPCWSTR]
    k.OpenJobObjectW.restype = w.HANDLE
    k.IsProcessInJob.argtypes = [w.HANDLE, w.HANDLE, ctypes.POINTER(w.BOOL)]
    k.IsProcessInJob.restype = w.BOOL
    k.GetCurrentProcess.restype = w.HANDLE
    k.LocalFree.argtypes = [w.HLOCAL]
    k.GetStdHandle.argtypes = [w.DWORD]
    k.GetStdHandle.restype = w.HANDLE
    k.GetFileType.argtypes = [w.HANDLE]
    k.GetFileType.restype = w.DWORD
    k.GetConsoleMode.argtypes = [w.HANDLE, ctypes.POINTER(w.DWORD)]
    k.GetConsoleMode.restype = w.BOOL
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.argtypes = [w.LPCWSTR, w.DWORD, ctypes.POINTER(w.LPVOID),
                                                                      ctypes.POINTER(w.ULONG)]
    a.ConvertStringSecurityDescriptorToSecurityDescriptorW.restype = w.BOOL
    a.ConvertSecurityDescriptorToStringSecurityDescriptorW.argtypes = [w.LPVOID, w.DWORD, w.DWORD,
                                                                      ctypes.POINTER(w.LPWSTR), ctypes.POINTER(w.ULONG)]
    a.ConvertSecurityDescriptorToStringSecurityDescriptorW.restype = w.BOOL
    a.GetSecurityInfo.argtypes = [w.HANDLE, ctypes.c_int, w.DWORD, w.LPVOID, w.LPVOID, w.LPVOID, w.LPVOID,
                                  ctypes.POINTER(w.LPVOID)]
    a.GetSecurityInfo.restype = w.DWORD
    a.GetNamedSecurityInfoW.argtypes = [w.LPCWSTR, ctypes.c_int, w.DWORD, w.LPVOID, w.LPVOID, w.LPVOID, w.LPVOID,
                                        ctypes.POINTER(w.LPVOID)]
    a.GetNamedSecurityInfoW.restype = w.DWORD
    a.OpenProcessToken.argtypes = [w.HANDLE, w.DWORD, ctypes.POINTER(w.HANDLE)]
    a.OpenProcessToken.restype = w.BOOL
    a.GetTokenInformation.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD)]
    a.GetTokenInformation.restype = w.BOOL
    a.ConvertSidToStringSidW.argtypes = [w.LPVOID, ctypes.POINTER(w.LPWSTR)]
    a.ConvertSidToStringSidW.restype = w.BOOL
    n.NtQueryObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.ULONG, ctypes.POINTER(w.ULONG)]
    n.NtQueryObject.restype = ctypes.c_long

    class Api:
        pass

    api = Api()
    api.ctypes, api.w, api.k, api.a, api.n, api.SecurityAttributes = ctypes, w, k, a, n, SecurityAttributes
    _API = api
    return api


def current_user_sid() -> str:
    """The string SID of this process's token user."""
    api = _api()
    ctypes, w = api.ctypes, api.w
    token = w.HANDLE()
    if not api.a.OpenProcessToken(api.k.GetCurrentProcess(), 0x0008, ctypes.byref(token)):  # TOKEN_QUERY
        raise Refused("identity", f"OpenProcessToken failed: error {ctypes.get_last_error()}")
    try:
        size = w.DWORD()
        api.a.GetTokenInformation(token, 1, None, 0, ctypes.byref(size))  # TokenUser
        buffer = ctypes.create_string_buffer(size.value)
        if not api.a.GetTokenInformation(token, 1, buffer, size, ctypes.byref(size)):
            raise Refused("identity", f"GetTokenInformation failed: error {ctypes.get_last_error()}")
        sid = ctypes.c_void_p.from_buffer(buffer).value  # TOKEN_USER.User.Sid is the first field
        text = w.LPWSTR()
        if not api.a.ConvertSidToStringSidW(sid, ctypes.byref(text)):
            raise Refused("identity", f"ConvertSidToStringSid failed: error {ctypes.get_last_error()}")
        try:
            return text.value
        finally:
            api.k.LocalFree(text)
    finally:
        api.k.CloseHandle(token)


def _descriptor(sddl: str):
    api = _api()
    pointer = api.w.LPVOID()
    if not api.a.ConvertStringSecurityDescriptorToSecurityDescriptorW(sddl, 1, api.ctypes.byref(pointer), None):
        raise Refused("descriptor", f"the security descriptor {sddl!r} is not valid: error {api.ctypes.get_last_error()}")
    return pointer


def _sddl_of(pointer) -> str:
    api = _api()
    text = api.w.LPWSTR()
    if not api.a.ConvertSecurityDescriptorToStringSecurityDescriptorW(
            pointer, 1, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION, api.ctypes.byref(text), None):
        raise Refused("descriptor", f"the security descriptor cannot be read: error {api.ctypes.get_last_error()}")
    try:
        return text.value
    finally:
        api.k.LocalFree(text)


def mutex_sddl(sid: str) -> str:
    """The lock's descriptor: owner the user; a protected DACL with SYSTEM all access, the user synchronize, modify-state
    and read-control only, and OWNER RIGHTS read-control only (the owner gets no implicit WRITE_DAC)."""
    return f"O:{sid}D:P(A;;0x1f0001;;;SY)(A;;0x120001;;;{sid})(A;;RC;;;OW)"


def directory_sddl(sid: str) -> str:
    """The control directory's descriptor: owner the user; protected (nothing inherited from the checkout); full control for
    SYSTEM, Administrators and the user only, inherited by its records."""
    return f"O:{sid}D:P(A;OICI;FA;;;SY)(A;OICI;FA;;;BA)(A;OICI;FA;;;{sid})"


_ACE = re.compile(r"\(([A-Z]+);([^;]*);([^;]*);([^;]*);([^;]*);([^)]*)\)")


def _parse(sddl: str) -> tuple[str | None, str, list[tuple[str, str, str, str]]]:
    owner = re.match(r"^O:(.*?)(?=G:|D:|S:|$)", sddl)
    dacl = sddl[sddl.index("D:") + 2:] if "D:" in sddl else ""
    flags = dacl.split("(", 1)[0]
    aces = [(m.group(1), m.group(2), m.group(3), m.group(6)) for m in _ACE.finditer(dacl)]
    return (owner.group(1) if owner else None), flags, aces


def _mask(rights: str) -> int:
    if rights.lower().startswith("0x"):
        return int(rights, 16)
    names = {"GA": 0x10000000, "RC": READ_CONTROL, "WD": WRITE_DAC, "WO": WRITE_OWNER, "SD": 0x00010000,
             "FA": 0x001F01FF}
    total = 0
    for index in range(0, len(rights), 2):
        total |= names.get(rights[index:index + 2], 0xFFFFFFFF)
    return total


def mutex_descriptor_problems(sddl: str, sid: str) -> list[str]:
    """Why an existing lock's descriptor is not the one this design creates (owner, protection, exact trustees, no
    write-DAC or write-owner for the user)."""
    owner, flags, aces = _parse(sddl)
    problems = []
    if owner != sid:
        problems.append(f"the lock's owner is {owner}, not this account")
    if "P" not in flags:
        problems.append("the lock's access list is not protected")
    trustees = {}
    for kind, ace_flags, rights, trustee in aces:
        if kind != "A" or ace_flags or trustee in trustees:
            problems.append(f"an unexpected access entry for {trustee}")
        trustees.setdefault(trustee, 0)
        trustees[trustee] |= _mask(rights)
    if set(trustees) != {"SY", sid, "OW"}:
        problems.append(f"the lock grants access to {sorted(set(trustees) - {'SY', 'OW'} - {sid}) or 'not the expected'} "
                        f"principals")
    if trustees.get(sid, 0) != SYNCHRONIZE | MUTEX_MODIFY_STATE | READ_CONTROL:
        problems.append("the lock does not grant exactly synchronize, modify-state and read-control to this account")
    if trustees.get("OW", 0) != READ_CONTROL or trustees.get("SY", 0) != 0x001F0001:
        problems.append("the lock does not grant the expected OWNER RIGHTS and SYSTEM rights")
    return problems


def file_descriptor_problems(sddl: str, sid: str, *, protected: bool) -> list[str]:
    """Why a control directory or record is not protected: an owner other than the user or Administrators, an unprotected
    directory, a deny or any entry for a principal other than SYSTEM, Administrators and the user."""
    owner, flags, aces = _parse(sddl)
    problems = []
    if owner not in (sid, "BA"):
        problems.append(f"owned by {owner}, not this account or Administrators")
    if protected and "P" not in flags:
        problems.append("its access list inherits from the checkout (not protected)")
    for kind, _flags, _rights, trustee in aces:
        if kind != "A" or trustee not in ("SY", "BA", sid):
            problems.append(f"an access entry {kind} for {trustee}")
    if not aces:
        problems.append("an empty access list")
    return problems


def _kernel_name(handle) -> str | None:
    api = _api()
    ctypes = api.ctypes
    buffer = ctypes.create_string_buffer(4096)
    length = api.w.ULONG()
    status = api.n.NtQueryObject(handle, 1, buffer, len(buffer), ctypes.byref(length))  # ObjectNameInformation
    if status != 0:
        return None

    class UnicodeString(ctypes.Structure):
        _fields_ = [("Length", ctypes.c_ushort), ("MaximumLength", ctypes.c_ushort), ("Buffer", ctypes.c_void_p)]

    name = UnicodeString.from_buffer(buffer)
    if not name.Buffer or not name.Length:
        return None
    return ctypes.wstring_at(name.Buffer, name.Length // 2)


def expected_kernel_name(mutex: str) -> str:
    """Where a ``Global\\`` object lives: the machine's own object directory, not a session's (``\\Sessions\\N\\...``)."""
    if not mutex.startswith("Global\\"):
        raise Refused("lock", f"{mutex} is not in the global namespace")
    return "\\BaseNamedObjects\\" + mutex[len("Global\\"):]


# --------------------------------------------------------------------------- #
# The lock
# --------------------------------------------------------------------------- #
class Lock:
    """The machine-wide admission lock of one authority. Acquired without waiting; ownership is per thread on Windows, so
    the thread that acquires releases."""

    def __init__(self, authority: Authority) -> None:
        self.authority = authority
        self.handle = None
        self.owned = False
        self.abandoned = False
        self.facts: dict = {}
        self._posix = None
        self._identity: dict | None = None

    def acquire(self) -> dict:
        if not IS_WINDOWS:
            return self._acquire_posix()
        api = _api()
        ctypes = api.ctypes
        sid = current_user_sid()
        pointer = _descriptor(mutex_sddl(sid))
        try:
            attributes = api.SecurityAttributes(ctypes.sizeof(api.SecurityAttributes), pointer, False)
            handle = api.k.CreateMutexExW(ctypes.byref(attributes), self.authority.mutex, 0,
                                          SYNCHRONIZE | MUTEX_MODIFY_STATE | READ_CONTROL)
            error = ctypes.get_last_error()
        finally:
            api.k.LocalFree(pointer)
        if not handle:
            kind = {ERROR_ACCESS_DENIED: "access denied", ERROR_INVALID_HANDLE: "the name belongs to another kind of object"}
            raise Refused("lock-unavailable", f"the admission lock {self.authority.mutex} cannot be opened: "
                                              f"{kind.get(error, f'error {error}')}")
        self.handle = handle
        self.facts = {"mutex": self.authority.mutex, "existed": error == ERROR_ALREADY_EXISTS}
        try:
            self._verify(sid)
        except BaseException:
            self.close()
            raise
        state = api.k.WaitForSingleObject(handle, 0)
        if state == WAIT_TIMEOUT:
            self.close()
            raise Refused("busy", f"another heavyweight attempt holds the admission lock {self.authority.mutex}")
        if state not in (WAIT_OBJECT_0, WAIT_ABANDONED):
            error = ctypes.get_last_error()
            self.close()
            raise Refused("lock-unavailable", f"waiting on the admission lock failed: {state:#x}, error {error}")
        self.owned, self.abandoned = True, state == WAIT_ABANDONED
        self.facts.update(acquired_at=now_utc(), abandoned=self.abandoned)
        return dict(self.facts)

    def _verify(self, sid: str) -> None:
        api = _api()
        ctypes = api.ctypes
        name = _kernel_name(self.handle)
        expected = expected_kernel_name(self.authority.mutex)
        if name != expected:
            raise Refused("lock-unverified", f"the admission lock's kernel name is {name!r}, not {expected!r}: not the "
                                             "machine-wide object")
        pointer = api.w.LPVOID()
        error = api.a.GetSecurityInfo(self.handle, SE_KERNEL_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
                                      None, None, None, None, ctypes.byref(pointer))
        if error:
            raise Refused("lock-unverified", f"the admission lock's security cannot be read: error {error}")
        try:
            sddl = _sddl_of(pointer)
        finally:
            api.k.LocalFree(pointer)
        problems = mutex_descriptor_problems(sddl, sid)
        if problems:
            raise Refused("lock-unverified", "the admission lock is not the protected object this design creates: "
                                             + "; ".join(problems))
        self.facts.update(kernel_name=name, descriptor=sddl)

    def release(self) -> dict:
        """Release and close, each answer recorded. A failed release is reported, never retried by a pid or name."""
        outcome = {"released": None, "closed": None}
        if self._posix is not None:
            return self._release_posix()
        if self.handle is None:
            return outcome
        api = _api()
        if self.owned:
            outcome["released"] = bool(api.k.ReleaseMutex(self.handle))
            if not outcome["released"]:
                outcome["release_error"] = api.ctypes.get_last_error()
            if not outcome["released"]:
                return outcome  # preserve this thread's ownership and handle until process exit
            self.owned = False
        outcome["closed"] = bool(api.k.CloseHandle(self.handle))
        if outcome["closed"]:
            self.handle = None
        else:
            outcome["close_error"] = api.ctypes.get_last_error()
        return outcome

    def close(self) -> bool:
        if self.handle is None:
            return True
        if self.owned or not _api().k.CloseHandle(self.handle):
            return False
        self.handle = None
        return True

    # POSIX (A5-M, Revision 47): the same code for the production authority and a synthetic one. The control directory is
    # opened through held no-follow descriptors from its anchor, its recorded identity is checked, and the held descriptor
    # carries a non-blocking flock (close-on-exec; the gate never forks without exec).
    def _acquire_posix(self) -> dict:
        if not IS_DARWIN and self.authority.kind == "production":
            raise Refused("platform", "no production admission lock exists on this platform")
        import fcntl

        problems = _path_problems(self.authority, must_exist=True)
        if problems:
            raise Refused("control-unverified", "; ".join(problems))
        handle, expected = _posix_open(self.authority)
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(handle)
            raise Refused("busy", f"another heavyweight attempt holds the admission lock {self.authority.mutex}") from None
        self._posix, self.owned = handle, True
        self._identity = expected
        self.facts = {"mutex": self.authority.mutex, "flock": True, "device": expected["device"],
                      "inode": expected["inode"], "uid": expected["uid"], "acquired_at": now_utc(), "abandoned": False}
        return dict(self.facts)

    def _release_posix(self) -> dict:
        import fcntl

        held = _posix_still_named(self.authority, self._posix, self._identity)
        fcntl.flock(self._posix, fcntl.LOCK_UN)
        os.close(self._posix)
        self._posix, self.owned = None, False
        # A directory replaced or renamed while held: the release is reported unverified, so the attempt stays unresolved.
        return {"released": True, "closed": True} if held else {"released": False, "closed": True,
                                                                  "release_error": "the authority directory was replaced"}


# --------------------------------------------------------------------------- #
# POSIX authority identity (A5-M)
# --------------------------------------------------------------------------- #
_DIRECTORY = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)


def _posix_facts(info) -> dict:
    return {"device": info.st_dev, "inode": info.st_ino, "uid": info.st_uid, "mode": stat.S_IMODE(info.st_mode)}


def _posix_chain(authority: Authority) -> list[str]:
    """Problems of the trusted parents of a production authority: ``/Users`` root-owned 0755 and ``/Users/Shared``
    root-owned, sticky and world-writable (1777), both real directories on the control directory's device."""
    if authority.kind != "production":
        return []
    found = []
    for path, mode in ((Path("/Users"), 0o755), (POSIX_ANCHOR, 0o1777)):
        try:
            info = os.lstat(path)
        except OSError as exc:
            return [f"{path} cannot be read: {exc}"]
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or stat.S_IMODE(info.st_mode) != mode:
            found.append(f"{path} is not the root-owned {mode:o} directory this design trusts")
    return found


def _posix_open(authority: Authority) -> tuple[int, dict]:
    """A held no-follow descriptor of the control directory, walked from its anchor, whose identity is the one its own
    ``authority.json`` recorded at creation, owned by this account and private (0700). Refused otherwise."""
    problems = _posix_chain(authority)
    if problems:
        raise Refused("control-unverified", "; ".join(problems))
    anchor = Path(os.path.abspath(authority.anchor))
    parts = Path(os.path.abspath(authority.control)).relative_to(anchor).parts
    fds = []
    try:
        fds.append(os.open(anchor, _DIRECTORY))
        for part in parts:
            fds.append(os.open(part, _DIRECTORY, dir_fd=fds[-1]))
        info = os.fstat(fds[-1])
        actual = _posix_facts(info)
        parent = _posix_facts(os.fstat(fds[-2])) if len(fds) > 1 else None
        if actual["uid"] != os.getuid() or actual["mode"] != 0o700:
            raise Refused("control-unverified", f"{authority.control} is not private to this account (0700)")
        if parent is None or parent["device"] != actual["device"] or (
                authority.kind == "production" and (parent["uid"] != os.getuid() or parent["mode"] != 0o700)):
            raise Refused("control-unverified", f"{authority.control}'s parent is not this account's private directory "
                                                "on the same device")
        recorded = _recorded_identity(fds[-1])
        if recorded != {"device": actual["device"], "inode": actual["inode"], "uid": actual["uid"],
                        "parent_inode": parent["inode"]}:
            raise Refused("control-unverified", f"{authority.control} is not the directory its initialization recorded "
                                                "(replaced, copied or never initialized)")
        handle = fds.pop()
        return handle, recorded
    except OSError as exc:
        raise Refused("control-unverified", f"the admission control directory cannot be opened safely: {exc}") from None
    finally:
        for fd in fds:
            os.close(fd)


def _recorded_identity(directory_fd: int) -> dict | None:
    try:
        fd = os.open(AUTHORITY_FILE, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0),
                     dir_fd=directory_fd)
    except OSError:
        return None
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid != os.getuid() or info.st_size > 65536:
            return None
        value = json.loads(os.read(fd, 65537).decode("utf-8"))
    except (OSError, ValueError):
        return None
    finally:
        os.close(fd)
    identity = value.get("posix") if isinstance(value, dict) else None
    if not isinstance(identity, dict) or set(identity) != {"device", "inode", "uid", "parent_inode"} or not all(
            type(identity[key]) is int for key in identity):
        return None
    return identity


def _posix_still_named(authority: Authority, handle: int, expected: dict) -> bool:
    """The held directory is still the one its path names (not renamed or replaced while the lock was held)."""
    try:
        held, named = os.fstat(handle), os.lstat(authority.control)
    except OSError:
        return False
    return (held.st_dev, held.st_ino) == (named.st_dev, named.st_ino) == (expected["device"], expected["inode"])


def _sync_directory(path: Path) -> None:
    """POSIX: make a created or renamed entry durable against a process crash of this gate (not a power loss claim)."""
    if IS_WINDOWS:
        return
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


# --------------------------------------------------------------------------- #
# The control directory and its records
# --------------------------------------------------------------------------- #
def now_utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def _epoch(text: str) -> float:
    import calendar

    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))


def seal_of(record: dict) -> str:
    body = {key: value for key, value in record.items() if key != "seal"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=True).encode("ascii")).hexdigest()


def digest_of(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True).encode("ascii")).hexdigest()


def _is_reparse(path: Path) -> bool:
    try:
        info = os.lstat(path)
    except FileNotFoundError:
        return False
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) & 0x400)


def _path_problems(authority: Authority, *, must_exist: bool) -> list[str]:
    """Every component from the anchor down to the control directory is a real directory: no link, junction or file on
    the way, and the anchor itself is real. The authoritative location is a constant, so nothing here can be redirected."""
    anchor, control = Path(os.path.abspath(authority.anchor)), Path(os.path.abspath(authority.control))
    try:
        parts = control.relative_to(anchor).parts
    except ValueError:
        return [f"the control directory {control} is not inside {anchor}"]
    if not parts:
        return ["the control directory cannot be its anchor"]
    if not anchor.is_dir() or _is_reparse(anchor):
        return [f"{anchor} is not a real directory"]
    if os.path.normcase(os.path.realpath(anchor)) != os.path.normcase(str(anchor)):
        return [f"{anchor} resolves elsewhere ({os.path.realpath(anchor)})"]
    current = anchor
    for part in parts:
        current = current / part
        if _is_reparse(current):
            return [f"{current} is a link or junction"]
        if not current.exists():
            return [f"{current} does not exist: the admission authority is not initialized "
                    "(verify.py --admission-init)"] if must_exist else []
        if not current.is_dir():
            return [f"{current} is not a directory"]
    return []


def _security_problems(path: Path, sid: str, *, protected: bool) -> list[str]:
    if not IS_WINDOWS:
        return []
    api = _api()
    pointer = api.w.LPVOID()
    error = api.a.GetNamedSecurityInfoW(str(path), SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
                                        None, None, None, None, api.ctypes.byref(pointer))
    if error:
        return [f"{path.name}: its security cannot be read (error {error})"]
    try:
        sddl = _sddl_of(pointer)
    finally:
        api.k.LocalFree(pointer)
    return [f"{path.name}: {problem}" for problem in file_descriptor_problems(sddl, sid, protected=protected)]


class ControlStore:
    """The verified control directory of one authority: ``authority.json`` and ``attempts/<id>.json`` and nothing else."""

    def __init__(self, authority: Authority) -> None:
        self.authority = authority
        self.root = Path(os.path.abspath(authority.control))
        self.attempts = self.root / ATTEMPTS
        #: POSIX: the verified directory identity (device, inode, owner, parent inode), set by :meth:`verify`.
        self.identity: dict | None = None

    def verify(self) -> None:
        problems = _path_problems(self.authority, must_exist=True)
        if problems:
            raise Refused("control-unverified", "; ".join(problems))
        sid = current_user_sid() if IS_WINDOWS else ""
        problems = _security_problems(self.root, sid, protected=True)
        entries = sorted(os.listdir(self.root))
        if entries != sorted([AUTHORITY_FILE, ATTEMPTS]):
            problems.append(f"the control directory holds {entries}, not exactly {[AUTHORITY_FILE, ATTEMPTS]}")
        for name in (AUTHORITY_FILE, ATTEMPTS):
            path = self.root / name
            if _is_reparse(path):
                problems.append(f"{name} is a link")
        if not problems:
            if not self.attempts.is_dir():
                problems.append(f"{ATTEMPTS} is not a directory")
            else:
                problems += _security_problems(self.attempts, sid, protected=False)
            path = self.root / AUTHORITY_FILE
            problems += _security_problems(path, sid, protected=False)
            authority = None if problems else self._read_json(path)
            if not isinstance(authority, dict) or authority.get("format") != AUTHORITY_FORMAT or \
                    authority.get("mutex") != self.authority.mutex or authority.get("kind") != self.authority.kind or \
                    not timestamp(authority.get("created_at")) or authority.get("seal") != seal_of(authority):
                problems.append(f"{AUTHORITY_FILE} does not name this authority's lock {self.authority.mutex}")
            elif not IS_WINDOWS:
                try:
                    handle, self.identity = _posix_open(self.authority)
                    os.close(handle)
                except Refused as exc:
                    problems.append(str(exc))
                if self.identity is not None and authority.get("posix") != self.identity:
                    problems.append(f"{AUTHORITY_FILE} does not record this directory's identity")
        if problems:
            raise Refused("control-unverified", "the admission control directory cannot be trusted: " + "; ".join(problems))

    @staticmethod
    def _read_json(path: Path):
        try:
            if _is_reparse(path) or not path.is_file() or path.stat().st_nlink != 1:
                return None
            return json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def initialize(self) -> dict:
        """Create the control directory with its protected descriptor, once. Refuses anything already there."""
        problems = _path_problems(self.authority, must_exist=False)
        if problems:
            raise Refused("control-unverified", "; ".join(problems))
        if os.path.lexists(self.root):
            raise Refused("control-exists", f"{self.root} already exists; it is verified, never replaced")
        parent = self.root.parent
        if not IS_WINDOWS:
            problems = _posix_chain(self.authority)
            if problems:
                raise Refused("control-unverified", "; ".join(problems))
            if self.authority.kind == "production" and not os.path.lexists(parent):
                os.mkdir(parent, 0o700)  # /Users/Shared/ACT-Dev: this account's, private
                _sync_directory(parent.parent)
            info = os.lstat(parent) if os.path.lexists(parent) else None
            if info is None or not stat.S_ISDIR(info.st_mode) or (self.authority.kind == "production" and (
                    info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700)):
                raise Refused("control-unverified", f"{parent} is not this account's private (0700) directory")
        if not parent.is_dir():
            raise Refused("control-unverified", f"{parent} does not exist")
        if IS_WINDOWS:
            api = _api()
            pointer = _descriptor(directory_sddl(current_user_sid()))
            try:
                attributes = api.SecurityAttributes(api.ctypes.sizeof(api.SecurityAttributes), pointer, False)
                if not api.k.CreateDirectoryW(str(self.root), api.ctypes.byref(attributes)):
                    raise Refused("control-unverified", f"cannot create {self.root}: error {api.ctypes.get_last_error()}")
            finally:
                api.k.LocalFree(pointer)
        else:
            os.mkdir(self.root, 0o700)
        os.mkdir(self.attempts, 0o700) if not IS_WINDOWS else os.mkdir(self.attempts)
        record = {"format": AUTHORITY_FORMAT, "mutex": self.authority.mutex, "kind": self.authority.kind,
                  "created_at": now_utc()}
        if not IS_WINDOWS:
            info, above = os.lstat(self.root), os.lstat(parent)
            record["posix"] = {"device": info.st_dev, "inode": info.st_ino, "uid": info.st_uid,
                               "parent_inode": above.st_ino}
        record["seal"] = seal_of(record)
        self._write_new(self.root / AUTHORITY_FILE, record)
        _sync_directory(parent)
        return record

    @staticmethod
    def _write_new(path: Path, record: dict, *, before_create=None) -> None:
        data = json.dumps(record, indent=1, sort_keys=True).encode("utf-8")
        if before_create is not None:
            before_create()
        with path.open("xb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        _sync_directory(path.parent)

    def consume(self, record: dict, *, before_create=None) -> None:
        """Exclusively publish the consumed attempt before any stage can start."""
        record["seal"] = seal_of(record)
        try:
            self._write_new(self.attempts / f"{record['attempt']}.json", record, before_create=before_create)
        except FileExistsError:
            raise Refused("replayed", f"attempt {record['attempt']} was already consumed") from None

    def update(self, record: dict, *, replaces: str | None = None) -> None:
        """Never overwrite a pending update. An interrupted writer leaves evidence and a blocker."""
        record["seal"] = seal_of(record)
        final = self.attempts / f"{record['attempt']}.json"
        pending = final.with_name(final.name + ".next")
        self._write_new(pending, record)
        if replaces is not None and self.read(record["attempt"])["seal"] != replaces:
            raise Refused("mismatch", "the durable attempt changed before final publication")
        os.replace(pending, final)
        _sync_directory(final.parent)

    def read(self, attempt: str, *, suffix: str = "") -> dict:
        if not isinstance(attempt, str) or not _ATTEMPT_ID.fullmatch(attempt):
            raise Refused("malformed", f"{attempt!r} is not an attempt identity")
        path = self.attempts / f"{attempt}.json{suffix}"
        sid = current_user_sid() if IS_WINDOWS else ""
        if not path.is_file() or _is_reparse(path) or path.stat().st_nlink != 1:
            raise Refused("malformed", f"attempt {attempt}: missing or linked record")
        problems = _security_problems(path, sid, protected=False)
        record = None if problems else self._read_json(path)
        try:
            problems += record_problems(record, attempt, authority=self.authority)
            if not problems and not IS_WINDOWS and self.identity is not None and any(
                    record["lock"].get(key) != self.identity[key] for key in ("device", "inode", "uid")):
                problems.append("the attempt's lock was not this authority's directory")
        except (KeyError, TypeError, ValueError, OSError, OverflowError):
            problems.append("invalid attempt record fields")
        if problems:
            raise Refused("malformed", f"attempt {attempt}: " + "; ".join(problems))
        return record

    def blocking(self) -> list[str]:
        """Unresolved records, interrupted updates and unexpected directory contents all block admission."""
        reasons = []
        for name in sorted(os.listdir(self.attempts)):
            match = _RECORD_NAME.fullmatch(name)
            if not match:
                reasons.append(f"{name}: not an attempt record")
                continue
            attempt, suffix = match.groups()
            if suffix == ".next":
                reasons.append(f"{name}: an interrupted record update")
                continue
            try:
                record = self.read(attempt)
                if suffix:
                    archived = self.read(attempt, suffix=suffix)
                    if record["state"] != "recovered" or (record.get("recovery") or {}).get("interrupted_seal") != archived["seal"]:
                        reasons.append(f"{name}: an unresolved interrupted record update")
                elif record["state"] not in RESOLVED:
                    reasons.append(f"attempt {attempt} is {record['state']}: manual recovery first "
                                   f"(verify.py --admission-recover {attempt})")
            except Refused as exc:
                reasons.append(f"{name}: malformed ({exc})")
        return reasons

    def records(self) -> list[dict]:
        found = []
        for name in sorted(os.listdir(self.attempts)):
            match = _RECORD_NAME.fullmatch(name)
            if match and not match.group(2):
                try:
                    found.append(self.read(match.group(1)))
                except Refused:
                    found.append({"attempt": match.group(1), "state": "malformed"})
        return found



def record_problems(record, attempt: str | None = None, *, authority: Authority | None = None) -> list[str]:
    if not isinstance(record, dict):
        return ["unreadable or not an object"]
    problems = []
    if record.get("format") != ATTEMPT_FORMAT:
        problems.append(f"format {record.get('format')!r}")
    key = record.get("attempt")
    if not _hex(key, 32) or (attempt is not None and key != attempt):
        problems.append("it names another attempt")
    if record.get("seal") != seal_of(record):
        problems.append("its seal does not match")
    state = record.get("state")
    if state not in STATES:
        problems.append(f"unknown state {state!r}")
    identity = record.get("identity")
    problems += identity_problems(identity)
    if problems:
        return problems
    authority_entry = record.get("authority")
    if not isinstance(authority_entry, dict) or (authority and authority_entry != authority.describe()):
        return ["the record does not belong to this authority"]
    if record.get("digest") != digest_of(identity):
        problems.append("the admitted identity does not match its digest")
    admitted = record.get("admitted_at")
    problems += authorization_problems(record.get("kind"), record.get("authorization"), admitted, authority_entry.get("kind"))
    deadline = record.get("deadline_at")
    if not timestamp(deadline) or not timestamp(admitted) or _epoch(deadline) - _epoch(admitted) != identity["deadline_seconds"]:
        problems.append("the attempt deadline disagrees with its budget")
    lock = record.get("lock")
    if not isinstance(lock, dict) or lock.get("mutex") != authority_entry.get("mutex") or type(lock.get("abandoned")) is not bool:
        problems.append("the lock identity or abandonment fact is missing")
    elif not timestamp(lock.get("acquired_at")) or not timestamp(admitted) or _epoch(lock["acquired_at"]) > _epoch(admitted):
        problems.append("invalid lock acquisition chronology")
    elif IS_WINDOWS:
        owner = _parse(lock.get("descriptor", ""))[0] if isinstance(lock.get("descriptor"), str) else None
        if (not owner or lock.get("kernel_name") != expected_kernel_name(lock["mutex"])
                or type(lock.get("existed")) is not bool
                or (lock["abandoned"] and not lock["existed"])
                or mutex_descriptor_problems(lock["descriptor"], current_user_sid())):
            problems.append("the native lock was not the verified machine-wide object")
    elif (lock.get("flock") is not True or lock["abandoned"] is not False or "kernel_name" in lock or "descriptor" in lock
          or not all(type(lock.get(key)) is int for key in ("device", "inode", "uid"))):
        problems.append("the evidence lacks the POSIX authority's flock facts (or carries Windows ones)")
    if not isinstance(record.get("gate"), dict) or not isinstance(record.get("events"), list):
        problems.append("the gate or lifecycle evidence is missing")
    stages = record.get("stages")
    if not isinstance(stages, list):
        return problems + ["no stages"]
    scopes = {scope["name"]: scope for scope in identity["stages"]}
    counts: dict[str, int] = {}
    for index, stage in enumerate(stages):
        if not isinstance(stage, dict) or type(stage.get("index")) is not int or stage["index"] != index or not _hex(stage.get("nonce"), 16):
            return problems + [f"stage {index} has malformed identity"]
        name = stage.get("name")
        if not isinstance(name, str) or name not in scopes:
            return problems + [f"stage {index} is outside the admitted scope"]
        scope = scopes[name]
        ordinal = counts.get(name, 0)
        counts[name] = ordinal + 1
        if ordinal >= scope["count"] or any(stage.get(field) != scope[field] for field in ("entrypoints", "effects", "nodes")):
            problems.append(f"stage {index} exceeds its admitted scope")
        if IS_WINDOWS and stage.get("job") != stage_job_name(key, index, stage["nonce"]):
            problems.append(f"stage {index} does not identify its global Job Object")
        if not IS_WINDOWS:
            problems += [f"stage {index}: {problem}" for problem in posix_stage_problems(stage)]
        if stage.get("state") not in ("running", "ended") or stage.get("launch") not in ("bound", "creating", "owned"):
            problems.append(f"stage {index} lacks a valid launch state")
        if stage.get("launch") == "owned" and (type(stage.get("pid")) is not int or stage["pid"] <= 0):
            problems.append(f"stage {index} lacks its launched process identity")
        if not all(timestamp(value) for value in (stage.get("started_at"), stage.get("deadline_at"))):
            problems.append(f"stage {index} has invalid timestamps")
        if not isinstance(stage.get("argv"), list):
            problems.append(f"stage {index} lacks its command")
        elif scope.get("program") and ordinal < scope["count"]:
            problems += command_problems(scope, ordinal, stage["argv"], identity["network"])
    if state == "admitted" and stages or state == "running" and not stages:
        problems.append("the attempt state disagrees with its stage records")
    terminal = record.get("terminal")
    if state == "closed":
        release = terminal.get("release") if isinstance(terminal, dict) else None
        if (not isinstance(release, dict) or release.get("released") is not True or release.get("closed") is not True
                or terminal.get("cleanup") != "verified" or terminal.get("doubts") != [] or not timestamp(terminal.get("at"))
                or not terminal.get("run") or not terminal.get("seal") or terminal.get("status") not in ("PASS", "FAIL", "BLOCKED", "NOT RUN")):
            problems.append("closed attempt has incomplete terminal, cleanup or release evidence")
        if any(cleanup_problems(stage, native=True) for stage in stages):
            problems.append("closed attempt has stages with unverified cleanup")
    if state == "closed" and isinstance(terminal, dict) and terminal.get("status") == "PASS" and not stages:
        problems.append("a PASS spent no admitted stages")
    if state == "recovered":
        recovery = record.get("recovery")
        if (not isinstance(recovery, dict) or recovery.get("previous_state") not in STATES
                or recovery["previous_state"] in RESOLVED or not timestamp(recovery.get("at"))
                or not isinstance(recovery.get("release"), dict) or recovery["release"].get("released") is not True
                or recovery["release"].get("closed") is not True or not _hex(recovery.get("request_digest"), 64)
                or not isinstance(recovery.get("stages"), list) or not recovery.get("disposition")):
            problems.append("recovered attempt has no complete recovery disposition")
        else:
            problems += authorization_problems(record["kind"], recovery.get("authorization"), recovery["at"],
                                               authority_entry["kind"])
            jobs = {item.get("job") for item in recovery["stages"] if isinstance(item, dict)
                    and item.get("job_state") in ("gone", "empty") and item.get("pids") == []}
            if any(_unit(stage) not in jobs for stage in stages):
                problems.append("recovery did not resolve the recorded jobs")
    return problems



# --------------------------------------------------------------------------- #
# Authorization
# --------------------------------------------------------------------------- #
@dataclass
class Confirmation:
    attempt: str
    digest: str
    kind: str  # owner | synthetic
    presented_at: str
    expires_at: str
    confirmed_at: str
    interaction: str
    monotonic_expiry: float | None = None


def console_input() -> bool:
    """A console must be available for both the exact display and the keyboard input."""
    if not IS_WINDOWS:
        return os.isatty(0) and os.isatty(1)
    api = _api()
    for selector in (0xFFFFFFF6, 0xFFFFFFF5):  # STD_INPUT_HANDLE, STD_OUTPUT_HANDLE
        handle = api.k.GetStdHandle(selector)
        if not handle or handle == api.w.HANDLE(-1).value or api.k.GetFileType(handle) != 0x0002:
            return False
        mode = api.w.DWORD()
        if not api.k.GetConsoleMode(handle, api.ctypes.byref(mode)):
            return False
    return True


def summary_lines(identity: dict, attempt: str) -> list[str]:
    lines = [
        "HEAVYWEIGHT ADMISSION: one attempt, consumed when admitted, never refunded",
        f"  attempt     {attempt}",
        f"  candidate   HEAD {identity['head']}  tree {identity['tree']}  ({'clean' if identity['clean'] else 'NOT CLEAN'})",
        f"  candidate fingerprint {identity['fingerprint']}",
        f"  platform    {identity['platform']}",
        f"  scope       {identity['mode']} {identity['scope']}",
        f"  contract    {identity.get('scenario_contract') or '-'}  expectation {identity.get('expectation') or '-'}",
        f"  effects     {', '.join(identity['effects']) or 'none'}   network {identity.get('network') or 'none'}",
        f"  budget      at most {identity['deadline_seconds']} s in all",
        f"  policy {identity['policy_digest']}  plan {identity['plan_digest']}  identity {digest_of(identity)}",
    ]
    for stage in identity["stages"]:
        budget = stage["budget"]
        lines.append(f"  stage {stage['name']} ({', '.join(stage['effects']) or 'no effect'}; {budget['timeout_seconds']} s)"
                     f" x{stage['count']}, stall {budget['stall_seconds']} s, drain {budget['drain_seconds']} s,"
                     f" termination wait {budget['kill_wait_seconds']} s")
        for label, values in (("program", stage.get("program", [])), ("entrypoints", stage["entrypoints"]),
                              ("selection", stage.get("selection", []))):
            if values:
                lines.append(f"    {label} {json.dumps(values)}")
        for node, effects in stage["nodes"].items():
            lines.append(f"    node {node}: {', '.join(effects)}")
    if "recovery" in identity:
        lines.append("  recovery   " + json.dumps(identity["recovery"], sort_keys=True))
    return lines


def _console_answer(deadline: float, stdout, *, keyboard=None, clock=time.monotonic, pause=time.sleep) -> str:
    """Poll the Windows console so an idle prompt exits without a worker reading stray input."""
    if keyboard is None:
        import msvcrt as keyboard
    chars = []
    while clock() < deadline:
        if not keyboard.kbhit():
            pause(0.05)
            continue
        char = keyboard.getwch()
        if char in ("\r", "\n"):
            stdout.write("\n")
            return "".join(chars)
        if char == "\b" and chars:
            chars.pop()
            stdout.write("\b \b")
        elif char.isascii() and char.isprintable() and len(chars) < 80:
            chars.append(char)
            stdout.write(char)
        else:
            raise Refused("declined", "the console input did not contain an authorization")
        stdout.flush()
    stdout.write("\n")
    raise Refused("expired", "the interactive authorization timed out; nothing was consumed")


def console_confirm(identity: dict, attempt: str, *, verb: str = "ADMIT", stdin=None, stdout=None, console=console_input,
                    clock=time.time) -> Confirmation:
    """Display the exact scope before reading one bounded console answer."""
    stdout = sys.stdout if stdout is None else stdout
    if not console():
        raise Refused("noninteractive", "heavyweight admission needs an interactive input and output console; nothing was consumed")
    presented = clock()
    deadline = time.monotonic() + AUTHORIZATION_SECONDS
    challenge = attempt[:6]
    for line in summary_lines(identity, attempt):
        stdout.write(line + "\n")
    stdout.write(f"Type '{verb} {challenge}' within {AUTHORIZATION_SECONDS // 60} minutes to authorize this one attempt; "
                 "anything else declines: ")
    stdout.flush()
    answer = stdin.readline() if stdin is not None else _console_answer(deadline, stdout)
    answered = clock()
    if answered < presented or answered - presented >= AUTHORIZATION_SECONDS:
        raise Refused("expired", "the authorization was answered outside its window; nothing was consumed")
    if answer.strip() != f"{verb} {challenge}":
        raise Refused("declined", "the owner did not authorize this attempt; nothing was consumed")
    return Confirmation(attempt, digest_of(identity), "owner", _stamp(presented), _stamp(presented + AUTHORIZATION_SECONDS),
                        _stamp(answered), "console", deadline)



def synthetic_confirm(identity: dict, attempt: str, interaction: str, *, clock=time.time) -> Confirmation:
    """A declared synthetic fixture's interaction (never an owner's authorization)."""
    presented = clock()
    if interaction == "decline":
        raise Refused("declined", "the synthetic fixture declares a declined authorization; nothing was consumed")
    if interaction == "no-console":
        raise Refused("noninteractive", "the synthetic fixture declares no console; nothing was consumed")
    if interaction not in ("accept", "late"):
        raise Refused("declined", "the synthetic fixture declares no recognized interaction")
    answered = presented + (AUTHORIZATION_SECONDS + 1 if interaction == "late" else 0)
    return Confirmation(attempt, digest_of(identity), "synthetic", _stamp(presented),
                        _stamp(presented + AUTHORIZATION_SECONDS), _stamp(answered), interaction)


def _stamp(seconds: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(seconds))


def confirm_for(authority: Authority, identity: dict, attempt: str, *, verb: str = "ADMIT") -> Confirmation:
    """A production authority asks the console, always; a synthetic one answers its declared interaction."""
    if authority.kind == "synthetic":
        return synthetic_confirm(identity, attempt, authority.interaction)
    return console_confirm(identity, attempt, verb=verb)


def new_attempt_id() -> str:
    return secrets.token_hex(16)


# --------------------------------------------------------------------------- #
# Admission, stages and terminal records
# --------------------------------------------------------------------------- #
IDENTITY_FIELDS = ("contract", "head", "tree", "clean", "fingerprint", "policy_digest", "plan_digest", "platform", "mode",
                   "scope", "scenario_contract", "expectation", "effects", "network", "stages", "deadline_seconds")


def timestamp(value) -> bool:
    try:
        return isinstance(value, str) and _stamp(_epoch(value)) == value
    except (TypeError, ValueError, OverflowError):
        return False


def _hex(value, width: int) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(f"[a-f0-9]{{{width}}}", value))


def identity_problems(identity: dict) -> list[str]:
    if not isinstance(identity, dict):
        return ["missing identity"]
    problems = [f"no {name}" for name in IDENTITY_FIELDS if name not in identity]
    if identity.get("contract") != CONTRACT:
        problems.append(f"contract {identity.get('contract')!r} is not {CONTRACT}")
    if not IS_WINDOWS and not str(identity.get("platform") or "").startswith(sys.platform + "/"):
        problems.append("the POSIX contract binds this platform only")
    if identity.get("clean") is not True:
        problems.append("the candidate is not clean (tracked changes or untracked in-scope files)")
    if not all(_hex(identity.get(key), 40) for key in ("head", "tree")):
        problems.append("the candidate has no exact HEAD and tree")
    if not all(_hex(identity.get(key), 64) for key in ("fingerprint", "policy_digest", "plan_digest")):
        problems.append("the candidate, policy or plan digest is missing or invalid")
    mode, scope = identity.get("mode"), identity.get("scope")
    if (mode not in ("full", "qualification") or not isinstance(scope, str) or not scope
            or not isinstance(identity.get("platform"), str) or not identity["platform"]
            or (mode == "full") != (scope == "full")):
        problems.append("the platform, mode or scope is missing or invalid")
    if not isinstance(identity.get("effects"), list) or (identity.get("network") is not None
                                                          and not isinstance(identity["network"], str)):
        problems.append("the effects or explicit network policy is invalid")
    try:
        stages = identity["stages"]
        if not stages or len({stage["name"] for stage in stages}) != len(stages) or any(
                type(stage["count"]) is not int or stage["count"] < 1 or not isinstance(stage["nodes"], dict)
                or not isinstance(stage["effects"], list) or not isinstance(stage["entrypoints"], list)
                or any(type(stage["budget"][key]) not in (int, float) or stage["budget"][key] < 0
                       for key in ("timeout_seconds", "drain_seconds", "kill_wait_seconds"))
                or stage["budget"]["timeout_seconds"] <= 0 for stage in stages):
            problems.append("invalid stage scope or budget")
        if identity["deadline_seconds"] != bound_deadline(stages) or identity["deadline_seconds"] <= 0:
            problems.append("invalid overall stage budget")
    except (KeyError, TypeError, ValueError, OverflowError):
        problems.append("missing or malformed stage scope or budget")
    return problems


def authorization_problems(kind, authorization, admitted_at, authority_kind) -> list[str]:
    if not isinstance(authorization, dict):
        return ["missing authorization"]
    expected = ("owner", "console") if authority_kind == "production" else ("synthetic", "accept")
    if authority_kind not in ("production", "synthetic") or (kind, authorization.get("interaction")) != expected:
        return ["authorization kind or interaction disagrees with its authority"]
    times = [authorization.get(key) for key in ("presented_at", "confirmed_at", "expires_at")] + [admitted_at]
    if not all(timestamp(value) for value in times):
        return ["invalid authorization timestamps"]
    presented, confirmed, expires, admitted = map(_epoch, times)
    if expires - presented != AUTHORIZATION_SECONDS or not presented <= confirmed <= admitted < expires:
        return ["authorization was expired or its chronology is invalid"]
    return []


def confirmation_record(confirmation: Confirmation) -> dict:
    return {key: getattr(confirmation, key) for key in ("presented_at", "confirmed_at", "expires_at", "interaction")}


def validate_confirmation(authority: Authority, confirmation: Confirmation, identity: dict, attempt: str,
                          at: float) -> None:
    if confirmation.attempt != attempt or confirmation.digest != digest_of(identity):
        raise Refused("mismatch", "the confirmation is not for this attempt's identity")
    expiry = confirmation.monotonic_expiry
    if (timestamp(confirmation.expires_at) and at >= _epoch(confirmation.expires_at)) or (
            timestamp(confirmation.confirmed_at) and timestamp(confirmation.expires_at)
            and _epoch(confirmation.confirmed_at) >= _epoch(confirmation.expires_at)) or (
            expiry is not None and time.monotonic() >= expiry):
        raise Refused("expired", "the authorization expired before consumption")
    problems = authorization_problems(confirmation.kind, confirmation_record(confirmation), _stamp(at), authority.kind)
    if problems:
        raise Refused("confirmation", "; ".join(problems))



@dataclass
class StageBinding:
    index: int
    name: str
    nonce: str
    job: str
    env: dict = field(default_factory=dict)
    execution_end: float = 0.0


class Attempt:
    """One admitted attempt, held by the gate process that consumed it."""

    def __init__(self, authority: Authority, store: ControlStore, lock: Lock, record: dict) -> None:
        self.authority, self.store, self.lock, self.record = authority, store, lock, record
        self.id = record["attempt"]
        self.kind = record["kind"]
        self.permitted = {stage["name"]: stage for stage in record["identity"]["stages"]}
        self.effects = frozenset(record["identity"]["effects"])
        self.deadline = time.monotonic() + record["identity"]["deadline_seconds"]
        import threading

        #: POSIX: a stage's observer records registrations from its own thread (helpers/posix_stage.py).
        self.mutation = threading.RLock()

    @property
    def state(self) -> str:
        return self.record["state"]

    def _event(self, event: str, **facts) -> None:
        self.record["events"].append({"at": now_utc(), "event": event, **facts})

    def permits(self, effect: str, entry: str | None = None) -> bool:
        return (self.lock.owned and self.state in ("admitted", "running") and effect in self.effects
                and time.monotonic() < self.deadline and time.time() < _epoch(self.record["deadline_at"])
                and (effect != "external-network" or bool(self.record["identity"]["network"]))
                and (entry is None or any(effect in stage["effects"] and entry in stage["entrypoints"]
                                         for stage in self.permitted.values())))

    def bind_stage(self, name: str, argv=(), registry: Path | None = None) -> StageBinding:
        """Persist the exact stage and its cross-session job name (POSIX: its observer's registry) before launch."""
        if self.state not in ("admitted", "running") or not self.lock.owned:
            raise Refused("not-admitted", f"attempt {self.id} is {self.state}: no stage may start")
        scope = self.permitted.get(name)
        if scope is None:
            raise Refused("scope", f"stage {name} is not part of attempt {self.id}'s admitted scope")
        ordinal = sum(stage["name"] == name for stage in self.record["stages"])
        if ordinal >= scope["count"]:
            raise Refused("scope", f"stage {name} already ran its admitted {scope['count']} time(s)")
        argv = list(map(str, argv))
        if scope.get("program"):
            problems = command_problems(scope, ordinal, argv, self.record["identity"]["network"])
            if problems:
                raise Refused("scope", "; ".join(problems))
        wall, mono = time.time(), time.monotonic()
        budget = scope["budget"]
        reserve = budget["drain_seconds"] + 3 * budget["kill_wait_seconds"]
        remaining = min(self.deadline - mono, _epoch(self.record["deadline_at"]) - wall)
        execution = min(budget["timeout_seconds"], remaining - reserve)
        if execution <= 0:
            raise Refused("budget", f"attempt {self.id} has insufficient time for stage {name} and its cleanup reserve")
        index = len(self.record["stages"])
        nonce = secrets.token_hex(8)
        job = stage_job_name(self.id, index, nonce) if IS_WINDOWS else None
        stage = {"index": index, "name": name, "nonce": nonce, "job": job, "state": "running",
                 "launch": "bound", "argv": argv, "entrypoints": scope["entrypoints"],
                 "effects": scope["effects"], "nodes": scope["nodes"], "started_at": _stamp(wall),
                 "deadline_at": _stamp(wall + execution)}
        if not IS_WINDOWS:
            if registry is None:
                raise Refused("platform", "a POSIX stage needs its observer's registry before it is bound")
            # Revision 48: what recovery needs to take its own census if this gate dies before the stage's accounting.
            observed = _posix_stage_module()
            group, boot = observed.coalition(os.getpid()), observed.boot_session()
            if group is None or boot is None:
                raise Refused("ownership", "this gate's resource coalition or boot session cannot be read")
            del stage["job"]
            stage["posix"] = {"registry": str(registry), "leader": None, "reservations": [], "detached": [],
                              "coalition": group, "boot": boot}
        self.record["stages"].append(stage)
        self.record["state"] = "running"
        self._event("stage-bound", stage=index, name=name)
        self.store.update(self.record)
        return StageBinding(index, name, nonce, job, {STAGE_ENV: f"{self.id}/{index}/{nonce}"}, mono + execution)

    def begin_launch(self, binding: StageBinding) -> None:
        self.record["stages"][binding.index]["launch"] = "creating"
        self.store.update(self.record)

    def stage_started(self, binding: StageBinding, pid, leader: dict | None = None) -> None:
        with self.mutation:
            stage = self.record["stages"][binding.index]
            stage.update(launch="owned", pid=pid)
            if not IS_WINDOWS:
                if not isinstance(leader, dict) or leader.get("pid") != pid:
                    raise Refused("ownership", "a POSIX stage starts only with its held leader's identity")
                if _posix_stage_module().coalition(pid) != stage["posix"]["coalition"]:
                    raise Refused("ownership", "the held leader is not in the stage's recorded resource coalition")
                stage["posix"]["leader"] = {key: leader[key] for key in ("pid", "start", "pgid", "sid", "ppid")}
            self.store.update(self.record)

    def posix_event(self, binding: StageBinding, kind: str, entry: dict) -> None:
        """POSIX: durably record a reservation or registration of an intentional detachment before it is acknowledged."""
        with self.mutation:
            stage = self.record["stages"][binding.index]
            if stage.get("state") != "running" or self.state != "running" or not self.lock.owned:
                raise Refused("not-admitted", "the stage is not running")
            key = {"reservation": "reservations", "registration": "detached"}[kind]
            stage["posix"][key].append({name: value for name, value in entry.items() if name != "at"})
            self._event(f"posix-{kind}", stage=binding.index, id=entry.get("id"))
            self.store.update(self.record)

    def stage_ended(self, binding: StageBinding, outcome: dict) -> None:
        with self.mutation:
            stage = self.record["stages"][binding.index]
            stage.update(state="ended", ended_at=now_utc(), outcome=outcome)
            self._event("stage-ended", stage=binding.index, ended=outcome.get("ended"))
            self.store.update(self.record)

    def cleanup_verified(self) -> tuple[bool, list[str]]:
        doubts = [f"stage {stage['index']} ({stage['name']}): {problem}"
                  for stage in self.record["stages"] for problem in cleanup_problems(stage, native=True)]
        return not doubts, doubts

    def evidence(self) -> dict:
        return evidence_of(self.record)

    def close(self, run_id: str, seal: str, status: str) -> dict:
        """Publish terminal evidence while holding the mutex, then publish checked release."""
        verified, doubts = self.cleanup_verified()
        terminal = {"at": now_utc(), "run": run_id, "seal": seal, "status": status,
                    "cleanup": "verified" if verified else "unresolved", "doubts": doubts}
        record = {**self.record, "terminal": terminal, "state": "unresolved"}
        self.store.update(record)
        self.record = record
        release = self.finish()
        if release.get("released") is not True or release.get("closed") is not True:
            raise Refused("lock-release", f"attempt {self.id} has unresolved mutex release: {release}")
        terminal = {**terminal, "release": release}
        final = {**record, "terminal": terminal, "state": "closed" if verified else "unresolved"}
        self.store.update(final, replaces=record["seal"])
        self.record = final
        return release

    def interrupt(self, reason: str) -> dict:
        """If publication fails, retain the committed or pending blocker and still release the mutex."""
        try:
            if self.state in ("admitted", "running"):
                record = {**self.record, "state": "interrupted", "events": [
                    *self.record["events"], {"at": now_utc(), "event": "interrupted", "reason": reason[:500]}]}
                self.store.update(record)
                self.record = record
        finally:
            release = self.finish()
        return release

    def finish(self) -> dict:
        try:
            return self.lock.release()
        finally:
            drop(self)


def stage_job_name(attempt: str, index: int, nonce: str) -> str:
    return f"Global\\ACT-Admission-{attempt}-{index}-{nonce}"


def _unit(stage: dict) -> str:
    """What recovery resolves for a stage: its Job Object (Windows) or its POSIX stage identity."""
    return stage["job"] if IS_WINDOWS else f"posix:{stage.get('index')}/{stage.get('nonce')}"


def posix_stage_problems(stage: dict) -> list[str]:
    """The shape of a POSIX stage record: no Windows facts; a registry; a leader identity once owned; registrations."""
    posix = stage.get("posix")
    if "job" in stage or not isinstance(posix, dict) or set(posix) != POSIX_STAGE_FACTS:
        return ["it is not a POSIX stage record (missing POSIX facts, or Windows ones)"]
    if not isinstance(posix["registry"], str) or not isinstance(posix["reservations"], list) or \
            not isinstance(posix["detached"], list) or type(posix["coalition"]) is not int or posix["coalition"] <= 0 \
            or not isinstance(posix["boot"], str) or not _BOOT.fullmatch(posix["boot"]):
        return ["malformed POSIX stage facts"]
    leader = posix["leader"]
    if stage.get("launch") == "owned":
        if not _posix_identity(leader) or leader["pid"] != stage.get("pid") or leader["sid"] != leader["pid"]:
            return ["the owned stage lacks its leader's identity in a session of its own"]
    elif leader is not None:
        return ["a leader identity without an owned launch"]
    ids = [item.get("id") for item in posix["reservations"] if isinstance(item, dict)]
    if len(ids) != len(posix["reservations"]) or len(set(ids)) != len(ids) or not all(_hex(i, 32) for i in ids):
        return ["malformed reservations"]
    for item in posix["detached"]:
        if not isinstance(item, dict) or item.get("id") not in ids or not _posix_identity(item.get("child")):
            return ["a registration without its reservation or identity"]
    return []


#: Revision 48 (act-admission-posix/2): the facts every POSIX stage record carries from the moment it is bound.
POSIX_STAGE_FACTS = frozenset({"registry", "leader", "reservations", "detached", "coalition", "boot"})
_BOOT = re.compile(r"[0-9A-F]{8}(-[0-9A-F]{4}){3}-[0-9A-F]{12}")


def _posix_identity(value) -> bool:
    return (isinstance(value, dict) and all(type(value.get(key)) is int and value[key] > 0
                                            for key in ("pid", "pgid", "sid", "ppid"))
            and isinstance(value.get("start"), list) and len(value["start"]) == 2
            and all(type(part) is int for part in value["start"]))


def cleanup_problems(stage: dict, *, native: bool) -> list[str]:
    if not IS_WINDOWS:
        return _posix_cleanup_problems(stage)
    outcome = stage.get("outcome")
    if stage.get("state") != "ended" or not isinstance(outcome, dict):
        return ["no recorded end"]
    if not isinstance(outcome.get("remaining"), list) or not isinstance(outcome.get("survivors"), list):
        return ["missing owned-process accounting"]
    if outcome["survivors"]:
        return ["owned survivors remain"]
    if outcome.get("ended") == "not-started" and outcome.get("start_clean") is True:
        if stage.get("launch") == "owned" and outcome.get("job_closed") is not True:
            return ["the refused owned launch did not close its job"]
        return []
    if stage.get("launch") != "owned" or outcome.get("pid") != stage.get("pid") or type(stage.get("pid")) is not int:
        return ["the process launch or ownership was not accounted for"]
    if native and outcome.get("job_closed") is not True:
        return ["the job closure was not verified"]
    return []


def _posix_cleanup_problems(stage: dict) -> list[str]:
    """POSIX: verified only with the observer's confirmed accounting -- census complete, no doubt, every reservation
    registered, every registration (the durable list, not only the outcome's) confirmed ended, the leader's identity."""
    outcome = stage.get("outcome")
    if stage.get("state") != "ended" or not isinstance(outcome, dict):
        return ["no recorded end"]
    if not isinstance(outcome.get("remaining"), list) or not isinstance(outcome.get("survivors"), list):
        return ["missing owned-process accounting"]
    if outcome["survivors"]:
        return ["owned survivors remain"]
    shape = posix_stage_problems(stage)
    if shape:
        return shape
    posix = stage["posix"]
    if outcome.get("ended") == "not-started" and outcome.get("start_clean") is True:
        return [] if not posix["reservations"] else ["a stage that never started has reservations"]
    if stage.get("launch") != "owned" or outcome.get("pid") != stage.get("pid") or type(stage.get("pid")) is not int:
        return ["the process launch or ownership was not accounted for"]
    if outcome.get("job_closed") is not None:
        return ["a POSIX stage carries a Job Object fact"]
    doubts, facts = outcome.get("doubts"), outcome.get("posix")
    if not isinstance(doubts, list) or not isinstance(facts, dict):
        return ["no POSIX ownership accounting"]
    if doubts:
        return [f"ownership doubts: {'; '.join(map(str, doubts))[:600]}"]
    if facts.get("census") != "complete" or facts.get("leader") != posix["leader"] \
            or facts.get("coalition") != posix["coalition"] or facts.get("boot") != posix["boot"]:
        return ["the end-of-stage census was not complete for this stage's leader, coalition and boot"]
    retired = {item.get("id"): item for item in facts.get("registered") or [] if isinstance(item, dict)}
    for item in posix["detached"]:
        seen = retired.get(item["id"])
        if seen is None or seen.get("retired") is not True or seen.get("child") != item["child"]:
            return [f"registered {item.get('label')} was not confirmed ended"]
    registered = {item["id"] for item in posix["detached"]}
    if any(item["id"] not in registered for item in posix["reservations"]):
        return ["a reservation never reached a registration"]
    return []


def evidence_of(record: dict) -> dict:
    keys = ("attempt", "kind", "authority", "identity", "digest", "authorization", "admitted_at", "deadline_at",
            "lock", "gate", "stages")
    return {"format": CONTRACT, **{key: record[key] for key in keys}}


def command_problems(scope: dict, ordinal: int, argv: list[str], network) -> list[str]:
    program = scope["program"]
    if argv[:len(program)] != program:
        return [f"the actual {scope['name']} program differs from its admitted program"]
    selection = scope.get("selection") or []
    if scope["name"] == "pytest" and argv[len(program):len(program) + len(selection)] != selection:
        return ["the pytest selection differs from its admitted selection"]
    if scope["name"] == "guarded":
        targets = selection[ordinal]
        if argv[len(program) + 2:len(program) + 2 + len(targets)] != targets:
            return ["the guarded selection differs from its admitted selection"]
    if scope["name"] == "acceptance":
        if [arg for flag, arg in zip(argv, argv[1:]) if flag == "--only"] != selection:
            return ["the acceptance journeys differ from their admitted selection"]
    if scope["name"] == "qualification":
        args = argv[len(program):]
        tail = ["--network", network] if network else []
        if len(args) < 2 or args[0] != "--out" or args[2:] != tail:
            return ["the scenario arguments or network policy differ from what was admitted"]
    return []



#: The attempt this gate process admitted and still holds (never set by anything but :func:`admit`).
_HELD = None


def hold(attempt: Attempt) -> None:
    global _HELD
    _HELD = attempt


def drop(attempt: Attempt) -> None:
    global _HELD
    if _HELD is attempt:
        _HELD = None


def held_permits(effect: str, entry: str | None = None) -> bool:
    """Whether this process itself holds an admitted attempt that permits ``effect`` (the gate's own operations)."""
    return _HELD is not None and _HELD.permits(effect, entry)


def bound_deadline(stages: list[dict]) -> int:
    """The whole attempt's wall budget: each admitted start of each stage at its own wall, drain and kill-wait bounds."""
    import math

    return math.ceil(sum(stage["count"] * (stage["budget"]["timeout_seconds"] + stage["budget"]["drain_seconds"]
                                           + 3 * stage["budget"]["kill_wait_seconds"]) for stage in stages))


def admit(authority: Authority, identity: dict, revalidate, *, confirm=None, gate: dict | None = None, log=None) -> Attempt:
    """The whole admission. ``revalidate`` re-resolves the identity from the authoritative request and the tree as they are
    now (raising Refused when they cannot be resolved). Returns the admitted attempt; raises Refused otherwise, having
    consumed nothing unless the attempt's record was created."""
    log = log or (lambda _text: None)
    if authority.kind == "production" and _context().in_routine():
        raise Refused("routine", "the production admission authority is never used inside routine verification")
    problems = identity_problems(identity)
    if problems:
        raise Refused("identity", "the attempt's identity is not admissible: " + "; ".join(problems))
    attempt = new_attempt_id()
    confirmation = (confirm or confirm_for)(authority, identity, attempt)
    validate_confirmation(authority, confirmation, identity, attempt, time.time())
    lock = Lock(authority)
    facts = lock.acquire()  # before anything is consumed (A6-R)
    try:
        log(f"admission: lock {authority.mutex} acquired ({'abandoned by its last holder' if lock.abandoned else 'free'})")
        store = ControlStore(authority)
        store.verify()
        blocking = store.blocking()
        if blocking:
            raise Refused("unresolved", "an earlier heavyweight attempt is not resolved: " + "; ".join(blocking[:4]))
        current = revalidate()
        if digest_of(current) != confirmation.digest:
            changed = sorted(key for key in set(identity) | set(current) if identity.get(key) != current.get(key))
            raise Refused("mismatch", f"the attempt's identity changed after it was authorized ({changed}); nothing was "
                                      "consumed")
        admitted_at = time.time()
        execution_end = time.monotonic() + identity["deadline_seconds"]
        record = {"format": ATTEMPT_FORMAT, "attempt": attempt, "kind": confirmation.kind,
                  "authority": authority.describe(), "identity": identity, "digest": confirmation.digest,
                  "authorization": confirmation_record(confirmation),
                  "admitted_at": _stamp(admitted_at),
                  "deadline_at": _stamp(admitted_at + identity["deadline_seconds"]),
                  "lock": facts, "gate": gate or {}, "state": "admitted", "stages": [], "terminal": None,
                  "recovery": None, "events": [{"at": _stamp(admitted_at), "event": "consumed"}]}
        store.consume(record, before_create=lambda: validate_confirmation(
            authority, confirmation, current, attempt, time.time()))
    except Refused as exc:
        lock.release()
        exc.facts = {**exc.facts, "lock": facts}
        raise
    except OSError as exc:
        lock.release()
        raise Refused("control-unverified", f"the admission record could not be verified or published: {exc}",
                      {"lock": facts}) from exc
    except BaseException:
        lock.release()
        raise
    admitted = Attempt(authority, store, lock, record)
    admitted.deadline = execution_end
    hold(admitted)
    try:
        log(f"admission: attempt {attempt} consumed ({confirmation.kind})")
    except BaseException:
        admitted.interrupt("could not publish the gate's admission log")
        raise
    return admitted


# --------------------------------------------------------------------------- #
# A stage's child: is it inside its admitted stage?
# --------------------------------------------------------------------------- #
def _in_job(name: str) -> tuple[bool | None, str]:
    api = _api()
    ctypes = api.ctypes
    handle = api.k.OpenJobObjectW(JOB_OBJECT_QUERY, False, name)
    if not handle:
        return None, f"the stage's job cannot be opened (error {ctypes.get_last_error()})"
    try:
        if _kernel_name(handle) != expected_kernel_name(name):
            return None, "the opened Job Object is outside the admitted namespace"
        result = api.w.BOOL()
        if not api.k.IsProcessInJob(api.k.GetCurrentProcess(), handle, ctypes.byref(result)):
            return None, f"IsProcessInJob failed (error {ctypes.get_last_error()})"
        member = bool(result.value)
    finally:
        closed = api.k.CloseHandle(handle)  # a member retaining a handle would defeat kill-on-close
    return (member, "") if closed else (None, "the stage job query handle could not be closed")


def stage_problems(effect: str, *, entry: str | None = None, node: str | None = None, environ=None,
                   root=None) -> list[str]:
    """Why this process is not inside an admitted stage that permits ``effect`` for ``entry`` (a launch root's path
    relative to its checkout) or ``node`` (a pytest node id). Empty when it is."""
    environ = os.environ if environ is None else environ
    value = environ.get(STAGE_ENV, "")
    parts = value.split("/")
    if len(parts) != 3 or not _ATTEMPT_ID.match(parts[0]) or not parts[1].isdigit() or not re.fullmatch(r"[0-9a-f]{16}",
                                                                                                         parts[2]):
        return ["no admitted stage binding (a heavyweight entrypoint starts only inside an admitted gate stage)"]
    if len(parts[1]) > 8:
        return ["invalid admitted stage index"]
    attempt, index, nonce = parts[0], int(parts[1]), parts[2]
    authority, why = authority_for(root, environ)
    if authority is None:
        return [why]
    store = ControlStore(authority)
    try:
        store.verify()
        record = store.read(attempt)
    except (OSError, Refused) as exc:
        return [str(exc)]
    checkout = record["gate"].get("checkout")
    root = own_root() if root is None else Path(root)
    if not isinstance(checkout, str) or os.path.normcase(os.path.realpath(checkout)) != os.path.normcase(os.path.realpath(root)):
        return ["the stage belongs to another checkout"]
    if record["state"] != "running":
        return [f"attempt {attempt} is {record['state']}, not running"]
    stages = record["stages"]
    if index >= len(stages) or stages[index].get("nonce") != nonce:
        return [f"attempt {attempt} has no stage {index} with this nonce (copied or replayed binding)"]
    stage = stages[index]
    problems = []
    if stage.get("state") != "running":
        problems.append(f"stage {index} ({stage.get('name')}) is {stage.get('state')}, not running")
    if time.time() >= min(_epoch(stage["deadline_at"]), _epoch(record["deadline_at"])):
        problems.append(f"stage {index} is past its admitted deadline")
    if effect not in stage.get("effects", []):
        problems.append(f"stage {index} ({stage.get('name')}) does not permit {effect}")
    if effect == "external-network" and not record["identity"]["network"]:
        problems.append("the attempt did not authorize a network policy")
    if stage["launch"] != "owned":
        problems.append("the stage has no durably recorded process assignment")
    if entry is not None and not any(entry == allowed or (allowed.endswith("/") and entry.startswith(allowed))
                                     for allowed in stage.get("entrypoints", [])):
        problems.append(f"stage {index} ({stage.get('name')}) does not permit the entrypoint {entry}")
    if node is not None and (record["identity"]["mode"] != "full" or stage["name"] != "pytest"
                             or effect not in (stage["nodes"].get(_node_key(node, stage["nodes"])) or [])):
        problems.append(f"stage {index} does not permit {effect} for {node}")
    if entry is None and node is None:
        problems.append("no entrypoint or node was named")
    if problems:
        return problems
    if not IS_WINDOWS:
        return _posix_membership(stage)
    member, why = _in_job(stage["job"])
    if not member:
        return [why or f"this process is not inside stage {index}'s job (a copied binding outside the admitted stage)"]
    return []


def _posix_stage_module():
    return _load_sibling("posix_stage")


def _posix_membership(stage: dict) -> list[str]:
    """POSIX: this process is in the running stage's session (its leader still the recorded process), or in the session
    of one of its registered detachments. The variable alone, a copied binding or another session proves nothing."""
    if not IS_DARWIN:
        return ["no stage binding is proved on this platform"]
    posix = stage.get("posix") or {}
    leader = posix.get("leader")
    if not _posix_identity(leader):
        return ["the stage has no recorded leader"]
    observed = _posix_stage_module()
    if not observed.alive(leader):
        return ["the stage's leader has ended (a copied binding outside the admitted stage)"]
    try:
        # Revision 48: a registered session counts only while its number still names it (never a recycled one).
        sessions = {leader["sid"]} | {item["child"]["sid"] for item in posix.get("detached") or []
                                      if isinstance(item, dict) and _posix_identity(item.get("child"))
                                      and (item["child"]["pid"] != item["child"]["sid"]
                                           or observed.session_current(item["child"]["sid"], item["child"]["start"]))}
        session = os.getsid(0)
    except OSError as exc:
        return [f"this process's session or the stage's sessions cannot be read: {exc}"]
    if session not in sessions:
        return ["this process is outside the admitted stage's session and its registered detachments"]
    return []


def launch_detached(argv, *, label: str, environ=None, root=None, **popen_kwargs):
    """POSIX (Revision 47): start ``argv`` as an intentional detachment of the admitted stage this process belongs to,
    through the pre-effect handoff (helpers/posix_stage.launch_detached). Refused (Refused, nothing run) outside a running
    admitted POSIX stage or when the observer does not acknowledge."""
    environ = os.environ if environ is None else environ
    if IS_WINDOWS:
        raise Refused("platform", "intentional detachments are handed off on POSIX only; Windows stages use their job")
    value = environ.get(STAGE_ENV, "")
    parts = value.split("/")
    if len(parts) != 3 or not _ATTEMPT_ID.match(parts[0]) or not parts[1].isdigit() or len(parts[1]) > 8 or \
            not re.fullmatch(r"[0-9a-f]{16}", parts[2]):
        raise Refused("not-admitted", "no admitted stage binding: a detachment starts only inside an admitted stage")
    authority, why = authority_for(root, environ)
    if authority is None:
        raise Refused("platform", why)
    store = ControlStore(authority)
    store.verify()
    record = store.read(parts[0])
    index = int(parts[1])
    if record["state"] != "running" or index >= len(record["stages"]) or record["stages"][index].get("nonce") != parts[2]:
        raise Refused("not-admitted", "the binding names no running stage of a running attempt")
    stage = record["stages"][index]
    problems = _posix_membership(stage)
    if stage.get("state") != "running" or problems:
        raise Refused("not-admitted", "; ".join(problems) or "the stage has ended")
    observed = _posix_stage_module()
    try:
        return observed.launch_detached(argv, registry=Path(stage["posix"]["registry"]), token=value, label=label,
                                        **popen_kwargs)
    except observed.HandoffRefused as exc:
        raise Refused("ownership", f"the detachment {label!r} was not acknowledged: {exc}") from None


def _node_key(node: str, nodes: dict) -> str | None:
    """The permitted selector covering a node id: itself, or a module or test it belongs to (``x.py::t[param]``)."""
    for selector in nodes:
        if node == selector or node.startswith(selector + "::") or node.startswith(selector + "["):
            return selector
    return None


# --------------------------------------------------------------------------- #
# Manual recovery and status
# --------------------------------------------------------------------------- #
def _job_state(name: str) -> tuple[str, list[int]]:
    """A missing name is evidence only in the machine-wide namespace."""
    if not name.startswith("Global\\ACT-Admission-"):
        return "unknown", []
    api = _api()
    ctypes, w = api.ctypes, api.w
    handle = api.k.OpenJobObjectW(JOB_OBJECT_QUERY, False, name)
    if not handle:
        return ("gone", []) if ctypes.get_last_error() == ERROR_FILE_NOT_FOUND else ("unknown", [])
    try:
        if _kernel_name(handle) != expected_kernel_name(name):
            return "unknown", []
        api.k.QueryInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD)]
        api.k.QueryInformationJobObject.restype = w.BOOL

        class List(ctypes.Structure):
            _fields_ = [("Assigned", w.DWORD), ("Listed", w.DWORD), ("Ids", ctypes.c_size_t * 1024)]

        data = List()
        if not api.k.QueryInformationJobObject(handle, 3, ctypes.byref(data), ctypes.sizeof(data), None):
            return "unknown", []
        pids = [int(pid) for pid in data.Ids[:data.Listed]]
        state = ("active" if pids or data.Assigned else "empty"), pids
    finally:
        closed = api.k.CloseHandle(handle)
    return state if closed else ("unknown", [])


def _posix_recovery_findings(records: list[dict]) -> list[dict]:
    """POSIX (Revision 48, P48-2): a stage is resolved only on this boot's complete census showing its recorded leader
    and every registered detachment observed ended (an unreadable one is unknown, never ended), nothing left in their
    sessions, and no launchd-adopted process of this account born after the stage's leader in the stage's recorded
    coalition (a possible descendant nobody registered: the gate may have died before its own accounting, so empty
    recorded sessions prove nothing); and every reservation registered and no recorded doubt. A recorded boot that is not
    this one proves every recorded process ended. Nothing is signalled."""
    observed = _posix_stage_module()
    findings = {}
    boot = observed.boot_session() if IS_DARWIN else None
    try:
        table = observed.snapshot() if boot is not None else None
    except OSError:
        table = None
    for record in records:
        for stage in record["stages"]:
            posix = stage.get("posix") if isinstance(stage.get("posix"), dict) else {}
            outcome = stage.get("outcome") or {}
            leader = posix.get("leader")
            detached = [item for item in posix.get("detached") or [] if isinstance(item, dict)]
            registered = {item.get("id") for item in detached}
            pids: list[int] = []
            earlier_boot = boot is not None and isinstance(posix.get("boot"), str) and posix["boot"] != boot
            if earlier_boot:
                state = "gone"  # nothing outlives a restart: every process the stage could have left has ended
            elif table is None:
                state = "unknown (this boot's process table cannot be read completely here)"
            elif leader is None:
                state = "gone" if outcome.get("start_clean") is True else (
                    "unknown (a held launch was not proved ended)" if stage.get("launch") != "bound" else "gone")
            elif type(posix.get("coalition")) is not int:
                state = "unknown (the stage's coalition was not recorded)"
            else:
                identities = [leader] + [item["child"] for item in detached]
                seen = [observed.observe(item) for item in identities]
                sessions = {leader["sid"]} | {item["child"]["sid"] for item in detached}
                active = {pid for pid, item in table.items() if item["sid"] in sessions} | {
                    item["pid"] for item, what in zip(identities, seen) if what == observed.RUNNING}
                born = leader["start"][0] + leader["start"][1] / 1e6
                adopted = {pid for pid, item in table.items() if pid not in active
                           and observed.adopted_in(item, posix["coalition"], born)
                           and not str(item.get("path") or "").startswith(observed.PLATFORM_PREFIXES)}
                if active:
                    state, pids = "active", sorted(active)
                elif observed.UNKNOWN in seen:
                    state = "unknown (a recorded process could not be observed)"
                elif adopted:
                    state, pids = ("unknown (processes of this account adopted by launchd after the stage began, in its "
                                   "coalition, may be descendants nobody registered; never signalled)"), sorted(adopted)
                else:
                    state = "gone"
            if not earlier_boot and state == "gone" and any(item.get("id") not in registered
                                                            for item in posix.get("reservations") or []):
                state = "unknown (a reservation never reached a registration)"
            if not earlier_boot and state == "gone" and outcome.get("doubts"):
                state = "unknown (the stage ended with ownership doubts)"
            unit = _unit(stage)
            previous = findings.get(unit)
            if previous is None or state not in ("gone", "empty"):
                findings[unit] = {"stage": stage["index"], "name": stage["name"], "job": unit, "job_state": state,
                                  "pids": pids}
    return list(findings.values())


def recovery_findings(records: list[dict]) -> list[dict]:
    if not IS_WINDOWS:
        return _posix_recovery_findings(records)
    findings = {}
    owned_jobs = {stage["job"] for record in records for stage in record["stages"] if stage["launch"] == "owned"}
    for record in records:
        for stage in record["stages"]:
            state, pids = _job_state(stage["job"]) if IS_WINDOWS else ("unknown", [])
            outcome = stage.get("outcome") or {}
            uncertain_launch = (stage["launch"] == "creating" and outcome.get("start_clean") is not True
                                and stage["job"] not in owned_jobs)
            uncertain_release = outcome.get("job_closed") is False
            # A crash during suspended creation may leave a process which was never assigned to the named job.
            if state in ("gone", "empty") and uncertain_launch:
                state = "unknown (suspended launch was not proved owned or stopped)"
            if state == "empty" and uncertain_release:
                state = "unknown (the job handle was not proved closed)"
            previous = findings.get(stage["job"])
            if previous is None or state not in ("gone", "empty"):
                findings[stage["job"]] = {"stage": stage["index"], "name": stage["name"], "job": stage["job"],
                                           "job_state": state, "pids": pids}
    return list(findings.values())


def recover(authority: Authority, attempt: str, *, confirm=None, log=None) -> dict:
    """Manual recovery binds the original attempt, pending ownership, and exact observed disposition."""
    if authority.kind == "production" and _context().in_routine():
        raise Refused("routine", "the production admission authority is never used inside routine verification")
    if not isinstance(attempt, str) or not _ATTEMPT_ID.fullmatch(attempt):
        raise Refused("malformed", "invalid recovery attempt identity")
    lock = Lock(authority)
    lock.acquire()
    try:
        store = ControlStore(authority)
        store.verify()
        record = store.read(attempt)
        if record["state"] in RESOLVED:
            raise Refused("resolved", f"attempt {attempt} is already {record['state']}")
        pending = store.attempts / f"{attempt}.json.next"
        archive = store.attempts / f"{attempt}.json.interrupted"
        if os.path.lexists(pending) and os.path.lexists(archive):
            raise Refused("unsafe", "two interrupted publications require manual inspection; nothing was changed")
        extra = pending if os.path.lexists(pending) else archive if os.path.lexists(archive) else None
        records = [record]
        if extra is not None:
            update = store.read(attempt, suffix=".next" if extra == pending else ".interrupted")
            if any(update[key] != record[key] for key in ("kind", "authority", "identity", "digest", "authorization", "lock", "gate")):
                raise Refused("unsafe", "the pending attempt identity disagrees with the committed record")
            records.append(update)
        findings = recovery_findings(records)
        unsafe = [f"stage {row['stage']} ({row['name']}): its job is {row['job_state']}"
                  + (f" with {len(row['pids'])} process(es)" if row["pids"] else "")
                  for row in findings if row["job_state"] not in ("gone", "empty")]
        if unsafe:
            raise Refused("unsafe", f"attempt {attempt} cannot be recovered safely: " + "; ".join(unsafe))
        interrupted_seal = records[-1]["seal"] if extra is not None else None
        identity = {**record["identity"], "recovery": {
            "attempt": attempt, "state": record["state"], "record_seal": record["seal"], "stages": findings,
            "interrupted_seal": interrupted_seal, "abandoned_lock": lock.abandoned,
            "disposition": "resolve this attempt after verifying the recorded jobs are gone or empty"}}
        interaction = confirm or (lambda a, i, n: confirm_for(a, i, n, verb="RECOVER"))
        confirmation = interaction(authority, identity, attempt)
        validate_confirmation(authority, confirmation, identity, attempt, time.time())
        # A completed terminal publication may race a new lock holder. Accept only the displayed snapshots.
        if store.read(attempt)["seal"] != record["seal"] or (
                extra is not None and store.read(attempt, suffix=".next" if extra == pending else ".interrupted")["seal"]
                != interrupted_seal) or (extra is None and (os.path.lexists(pending) or os.path.lexists(archive))):
            raise Refused("mismatch", "the recovery inputs changed while confirmation was pending")
        if recovery_findings(records) != findings:
            raise Refused("unsafe", "the recorded Job Object observations changed during recovery")
        validate_confirmation(authority, confirmation, identity, attempt, time.time())
        if extra == pending:
            os.replace(pending, archive)
        recovery = {"at": now_utc(), "previous_state": record["state"], "stages": findings,
                    "lock_abandoned": lock.abandoned, "interrupted_seal": interrupted_seal,
                    "request_digest": confirmation.digest, "authorization": confirmation_record(confirmation),
                    "disposition": identity["recovery"]["disposition"]}
        old_seal = record["seal"]
        record["recovery"] = recovery
        store.update(record, replaces=old_seal)
    finally:
        release = lock.release()
    if release.get("released") is not True or release.get("closed") is not True:
        raise Refused("lock-release", f"manual recovery mutex release is unresolved: {release}")
    final_seal = record["seal"]
    record["state"] = "recovered"
    record["recovery"]["release"] = release
    record["events"].append({"at": now_utc(), "event": "recovered"})
    store.update(record, replaces=final_seal)
    (log or (lambda _text: None))(f"admission: attempt {attempt} recovered")
    return record["recovery"]



def status(authority: Authority) -> dict:
    """Read-only: the control directory's verification and each attempt's state."""
    store = ControlStore(authority)
    try:
        store.verify()
    except Refused as exc:
        return {"authority": authority.describe(), "verified": False, "problem": str(exc), "attempts": []}
    return {"authority": authority.describe(), "verified": True, "blocking": store.blocking(),
            "attempts": [{"attempt": item.get("attempt"), "state": item.get("state"), "kind": item.get("kind"),
                          "scope": (item.get("identity") or {}).get("scope"),
                          "admitted_at": item.get("admitted_at")} for item in store.records()]}


# --------------------------------------------------------------------------- #
# Evidence: can a sealed heavyweight PASS stand for the current candidate?
# --------------------------------------------------------------------------- #
def execution_problems(evidence: dict, actual_stages: list[dict], plan: dict) -> list[str]:
    """Independently compare admission with the sealed selection and supervised execution."""
    identity = evidence["identity"]
    stages = evidence["stages"]
    problems = []
    if (identity["plan_digest"] != digest_of(plan) or identity["policy_digest"] != plan.get("policy_digest")
            or identity["mode"] != plan.get("mode") or (plan.get("scenario") or "full") != identity["scope"]
            or plan.get("status") != "COMPLETE"):
        problems.append("the admitted plan or policy identity differs from the selected plan")
    expected = ["qualification"] if plan.get("mode") == "qualification" else (
        (["acceptance"] if plan.get("journeys") else []) + (["pytest"] if plan.get("ordinary") else [])
        + ["guarded"] * len(plan.get("guarded") or {}))
    authorized = [scope["name"] for scope in identity["stages"] for _ in range(scope["count"])]
    actual = [stage for stage in actual_stages if not stage["name"].startswith("collect-")]
    if authorized != expected or [stage["name"] for stage in stages] != expected or len(actual) != len(stages):
        return problems + ["the executed stage count or order differs from the admitted plan"]
    for stage, launched in zip(stages, actual):
        outcome = stage.get("outcome") or {}
        name = launched["name"].split(":", 1)[0]
        if name.startswith("guarded-"):
            name = "guarded"
        if (name != stage["name"] or launched.get("argv") != stage["argv"]
                or launched.get("ownership") != ("job" if IS_WINDOWS else "posix-session")
                or (not IS_WINDOWS and (outcome.get("doubts") != launched.get("doubts") or launched.get("doubts")
                                        or outcome.get("posix") != launched.get("posix")))
                or any(outcome.get(field) != launched.get(field) for field in
                       ("pid", "ended", "returncode", "job_closed", "seconds"))
                or any(outcome.get(field) != launched.get("owned_" + field) for field in ("remaining", "survivors"))
                or outcome.get("ended") != "exited" or type(outcome.get("returncode")) is not int or outcome["returncode"] != 0
                or outcome.get("remaining") or cleanup_problems(stage, native=True)):
            problems.append(f"admitted stage {stage['index']} has inconsistent execution or cleanup evidence")
    return problems


def evidence_problems(results: dict, *, synthetic_ok: bool, authority: Authority | None, plan: dict | None = None,
                      expected_tree: str | None = None, checkout: Path | None = None) -> list[str]:
    if results.get("mode") not in ("full", "qualification") or results.get("status") != "PASS":
        return []
    evidence = results.get("admission")
    if not isinstance(evidence, dict):
        return ["a heavyweight PASS sealed before act-admission/1 remains historical"]
    if evidence.get("format") != CONTRACT:
        return [f"its {evidence.get('format')!r} admission is historical; current acceptance requires {CONTRACT}"]
    if evidence.get("kind") != "owner" and not (evidence.get("kind") == "synthetic" and synthetic_ok):
        return ["its admission is not an owner's authorization"]
    if authority is None:
        return ["no admission authority can be read here, so the attempt's terminal record cannot be checked"]
    try:
        store = ControlStore(authority)
        store.verify()
        record = store.read(evidence.get("attempt"))
    except (OSError, Refused) as exc:
        return [f"the attempt's terminal record cannot be read: {exc}"]
    problems = []
    if evidence != evidence_of(record):
        problems.append("the attempt's record does not match the run's admission evidence")
    identity = record["identity"]
    start = (results.get("identity") or {}).get("start") or {}
    if (identity["head"] != start.get("head") or identity["fingerprint"] != start.get("sha256")
            or identity["tree"] != (results.get("identity") or {}).get("git_tree") or identity["tree"] != expected_tree
            or start.get("privacy", "ok") != "ok" or any(start.get(key) for key in
                ("private_tracked", "dirty_tracked", "untracked_in_scope", "deleted_tracked", "unreadable"))):
        problems.append("its admitted candidate is not the run's exact clean HEAD, Git tree and fingerprint")
    if identity["mode"] != results.get("mode"):
        problems.append("its admitted mode is not the run's")
    env = results.get("environment") or {}
    if identity["platform"] != f"{env.get('sys_platform')}/{env.get('machine')}":
        problems.append("its admitted platform is not the run's")
    qualification = results.get("qualification") or {}
    if results["mode"] == "qualification":
        if qualification.get("ran") != {identity["scope"]: "PASS"}:
            problems.append("its admitted scope is not the scenario that passed")
        contract = qualification.get("contract") or {}
        requires = contract.get("pass_requires")
        exact = (requires or {}).get("exact") or {}
        expected_contract = {"pass_requires": digest_of(requires), "semantics": exact.get("semantics"),
                             "expectation_kind": exact.get("expectation")}
        if identity["scenario_contract"] != expected_contract or identity["expectation"] != (contract.get("expectation") or {}).get("sha256"):
            problems.append("its scenario semantic contract or independent expectation differs")
    terminal = record.get("terminal") or {}
    if not isinstance(terminal, dict):
        return problems + ["the terminal record is malformed"]
    if checkout is not None and record["gate"].get("checkout") != str(checkout):
        problems.append("the attempt's record belongs to another checkout")
    if record["state"] != "closed" or terminal.get("cleanup") != "verified":
        problems.append("the attempt is not closed with verified cleanup")
    if (terminal.get("run") != results.get("run_id") or terminal.get("seal") != results.get("seal")
            or terminal.get("status") != "PASS" or record["gate"].get("run") != results.get("run_id")):
        problems.append("the attempt's terminal record names another run or status")
    if plan is None:
        problems.append("no sealed selection plan is available")
    else:
        try:
            problems += execution_problems(evidence_of(record), results.get("stages") or [], plan)
        except (KeyError, TypeError, ValueError, AttributeError):
            problems.append("malformed supervised execution or plan evidence")
    return problems


def eligibility(results: dict, root, directory) -> list[str]:
    if results.get("mode") not in ("full", "qualification") or results.get("status") != "PASS":
        return []
    import subprocess

    authority, _why = authority_for(root)
    plan = ControlStore._read_json(Path(directory) / "selection.json")
    head = (results.get("identity") or {}).get("start", {}).get("head")
    tree = None
    if _hex(head, 40):
        try:
            tree = subprocess.check_output(["git", "rev-parse", f"{head}^{{tree}}"], cwd=root, text=True,
                                           stderr=subprocess.DEVNULL, timeout=15).strip()
        except (OSError, subprocess.SubprocessError):
            pass
    return evidence_problems(results, synthetic_ok=bool(authority is not None and authority.kind == "synthetic"),
                             authority=authority, plan=plan, expected_tree=tree, checkout=Path(root))
