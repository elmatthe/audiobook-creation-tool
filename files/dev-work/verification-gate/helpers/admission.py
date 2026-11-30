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

**macOS (A5-M).** Not approved: :func:`production_authority` is None and every heavyweight attempt there is BLOCKED.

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

#: The admission contract an attempt's identity and a run's evidence name.
CONTRACT = "act-admission/1"
ATTEMPT_FORMAT = "act-admission-attempt/1"
AUTHORITY_FORMAT = "act-admission-authority/1"
STAGE_ENV = "ACT_ADMISSION_STAGE"

#: A5-W: one name for every checkout on this machine, in the global (machine-wide) kernel namespace.
PRODUCTION_MUTEX = "Global\\ACT-Dev-Heavyweight-Admission-1"
#: A5-W: the protected control directory, inside the approved D-1 development checkout and nowhere else. A development
#: location only: no application code, launcher or package depends on it.
D1_ROOT = Path("C:/ACT-Dev")
PRODUCTION_CONTROL = D1_ROOT / "files" / "dev-work" / "heavyweight-admission"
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
#: The roots an admitted acceptance stage may start (the runner and its Windows adapters; the macOS ones wait for A5-M).
_GATE = "files/dev-work/verification-gate/"
ACCEPTANCE_ROOTS = (_GATE + "acceptance_runner.py", _GATE + "adapters/windows/")

_ATTEMPT_ID = re.compile(r"^[0-9a-f]{32}$")
_NAMESPACE = re.compile(r"^[a-z0-9]{8,32}$")
_RECORD_NAME = re.compile(r"^([0-9a-f]{32})\.json(\.next)?$")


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
    if namespace is None:
        return Authority("production", PRODUCTION_MUTEX, PRODUCTION_CONTROL, D1_ROOT)
    if not _NAMESPACE.match(namespace):
        raise Refused("authority", f"a synthetic namespace must be 8-32 lower-case letters or digits, not {namespace!r}")
    return Authority("synthetic", PRODUCTION_MUTEX + SYNTHETIC_SUFFIX + namespace, Path(control), Path(anchor), interaction)


def production_authority() -> Authority | None:
    """A5-W's authority on Windows; None elsewhere (A5-M is not approved, so macOS heavyweight admission is BLOCKED)."""
    return make_authority() if IS_WINDOWS else None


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
        return None, ("heavyweight admission on this platform is BLOCKED: A5-M (an owner-approved machine-common lock location "
                      "and its native cross-checkout proof) does not exist yet")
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
    for kind, _flags, rights, trustee in aces:
        if kind != "A":
            problems.append(f"an unexpected {kind} entry for {trustee}")
        trustees.setdefault(trustee, 0)
        trustees[trustee] |= _mask(rights)
    if set(trustees) != {"SY", sid, "OW"}:
        problems.append(f"the lock grants access to {sorted(set(trustees) - {'SY', 'OW'} - {sid}) or 'not the expected'} "
                        f"principals")
    if trustees.get(sid, 0) & ~(SYNCHRONIZE | MUTEX_MODIFY_STATE | READ_CONTROL):
        problems.append(f"the lock grants this account more than synchronize, modify-state and read-control "
                        f"({trustees.get(sid, 0):#x})")
    if trustees.get("OW", 0) & ~READ_CONTROL:
        problems.append("OWNER RIGHTS is not limited to read-control")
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
        except Refused:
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
            self.owned = False
        outcome["closed"] = bool(api.k.CloseHandle(self.handle))
        self.handle = None
        return outcome

    def close(self) -> None:
        if self.handle is not None and IS_WINDOWS:
            _api().k.CloseHandle(self.handle)
        self.handle = None

    # POSIX: only a synthetic authority reaches here (production_authority is None off Windows). An inert stand-in so the
    # synthetic gate trees keep running on macOS; it is not A5-M and admits nothing real.
    def _acquire_posix(self) -> dict:
        if self.authority.kind != "synthetic":
            raise Refused("platform", "no production admission lock exists on this platform (A5-M)")
        import fcntl

        try:  # the control directory itself is locked, so the lock adds no file to it
            handle = os.open(self.authority.control, os.O_RDONLY)
        except OSError as exc:
            raise Refused("control-unverified", f"the synthetic control directory cannot be opened: {exc}") from None
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(handle)
            raise Refused("busy", "another synthetic attempt holds the synthetic lock") from None
        self._posix, self.owned = handle, True
        self.facts = {"mutex": self.authority.mutex, "posix_synthetic": True, "acquired_at": now_utc(), "abandoned": False}
        return dict(self.facts)

    def _release_posix(self) -> dict:
        import fcntl

        fcntl.flock(self._posix, fcntl.LOCK_UN)
        os.close(self._posix)
        self._posix, self.owned = None, False
        return {"released": True, "closed": True}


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
            authority = self._read_json(self.root / AUTHORITY_FILE)
            if not isinstance(authority, dict) or authority.get("format") != AUTHORITY_FORMAT or \
                    authority.get("mutex") != self.authority.mutex or authority.get("seal") != seal_of(authority):
                problems.append(f"{AUTHORITY_FILE} does not name this authority's lock {self.authority.mutex}")
        if problems:
            raise Refused("control-unverified", "the admission control directory cannot be trusted: " + "; ".join(problems))

    @staticmethod
    def _read_json(path: Path):
        try:
            if _is_reparse(path) or not path.is_file():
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
        os.mkdir(self.attempts)
        record = {"format": AUTHORITY_FORMAT, "mutex": self.authority.mutex, "kind": self.authority.kind,
                  "created_at": now_utc()}
        record["seal"] = seal_of(record)
        self._write_new(self.root / AUTHORITY_FILE, record)
        return record

    @staticmethod
    def _write_new(path: Path, record: dict) -> None:
        data = json.dumps(record, indent=1, sort_keys=True).encode("utf-8")
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        try:
            os.write(handle, data)
            os.fsync(handle)
        finally:
            os.close(handle)

    def consume(self, record: dict) -> None:
        """Create the attempt's record exclusively and durably: the consumption itself. An existing record refuses."""
        record["seal"] = seal_of(record)
        try:
            self._write_new(self.attempts / f"{record['attempt']}.json", record)
        except FileExistsError:
            raise Refused("replayed", f"attempt {record['attempt']} was already consumed") from None

    def update(self, record: dict) -> None:
        """Replace an attempt's record durably (write beside it, flush, rename over)."""
        record["seal"] = seal_of(record)
        final = self.attempts / f"{record['attempt']}.json"
        pending = final.with_name(final.name + ".next")
        data = json.dumps(record, indent=1, sort_keys=True).encode("utf-8")
        handle = os.open(pending, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600)
        try:
            os.write(handle, data)
            os.fsync(handle)
        finally:
            os.close(handle)
        os.replace(pending, final)

    def read(self, attempt: str) -> dict:
        if not _ATTEMPT_ID.match(str(attempt)):
            raise Refused("malformed", f"{attempt!r} is not an attempt identity")
        record = self._read_json(self.attempts / f"{attempt}.json")
        problems = record_problems(record, attempt)
        if problems:
            raise Refused("malformed", f"attempt {attempt}: " + "; ".join(problems))
        return record

    def blocking(self) -> list[str]:
        """Every reason no new attempt may start: unresolved or unreadable records, stray files, interrupted updates."""
        reasons = []
        sid = current_user_sid() if IS_WINDOWS else ""
        for name in sorted(os.listdir(self.attempts)):
            match = _RECORD_NAME.match(name)
            path = self.attempts / name
            if not match or _is_reparse(path) or not path.is_file():
                reasons.append(f"{name}: not an attempt record")
                continue
            if match.group(2):
                reasons.append(f"{name}: an interrupted record update")
                continue
            security = _security_problems(path, sid, protected=False)
            if security:
                reasons.append("; ".join(security))
                continue
            record = self._read_json(path)
            problems = record_problems(record, match.group(1))
            if problems:
                reasons.append(f"attempt {match.group(1)}: malformed ({'; '.join(problems)})")
            elif record["state"] not in RESOLVED:
                reasons.append(f"attempt {match.group(1)} is {record['state']}: manual recovery first "
                               f"(verify.py --admission-recover {match.group(1)})")
        return reasons

    def records(self) -> list[dict]:
        found = []
        for name in sorted(os.listdir(self.attempts)):
            match = _RECORD_NAME.match(name)
            if match and not match.group(2):
                record = self._read_json(self.attempts / name)
                found.append(record if not record_problems(record, match.group(1)) else
                             {"attempt": match.group(1), "state": "malformed"})
        return found


def record_problems(record, attempt: str | None = None) -> list[str]:
    if not isinstance(record, dict):
        return ["unreadable or not an object"]
    problems = []
    if record.get("format") != ATTEMPT_FORMAT:
        problems.append(f"format {record.get('format')!r}")
    if attempt is not None and record.get("attempt") != attempt:
        problems.append("it names another attempt")
    if record.get("seal") != seal_of(record):
        problems.append("its seal does not match")
    if record.get("state") not in STATES:
        problems.append(f"unknown state {record.get('state')!r}")
    if not isinstance(record.get("stages"), list) or not isinstance(record.get("identity"), dict):
        problems.append("no stages or identity")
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


def console_input() -> bool:
    """Whether this process reads from a real console (a pipe, a file or NUL is not one; ``isatty`` is not enough on
    Windows, where NUL is a character device)."""
    if not IS_WINDOWS:
        return os.isatty(0) and os.isatty(1)
    api = _api()
    handle = api.k.GetStdHandle(0xFFFFFFF6)  # STD_INPUT_HANDLE
    if not handle or handle == api.w.HANDLE(-1).value or api.k.GetFileType(handle) != 0x0002:  # FILE_TYPE_CHAR
        return False
    mode = api.w.DWORD()
    return bool(api.k.GetConsoleMode(handle, api.ctypes.byref(mode)))


def summary_lines(identity: dict, attempt: str) -> list[str]:
    stages = ", ".join(f"{stage['name']} ({', '.join(stage['effects']) or 'no effect'}; {stage['budget']['timeout_seconds']} s)"
                       for stage in identity["stages"])
    return [
        "HEAVYWEIGHT ADMISSION: one attempt, consumed when admitted, never refunded",
        f"  attempt     {attempt}",
        f"  candidate   HEAD {identity['head']}  tree {identity['tree']}  ({'clean' if identity['clean'] else 'NOT CLEAN'})",
        f"  platform    {identity['platform']}",
        f"  scope       {identity['mode']} {identity['scope']}",
        f"  contract    {identity.get('scenario_contract') or '-'}  expectation {identity.get('expectation') or '-'}",
        f"  effects     {', '.join(identity['effects']) or 'none'}   network {identity.get('network') or 'none'}",
        f"  stages      {stages}",
        f"  budget      at most {identity['deadline_seconds']} s in all",
        f"  policy {identity['policy_digest'][:16]}  plan {identity['plan_digest'][:16]}  identity {digest_of(identity)[:16]}",
    ]


def console_confirm(identity: dict, attempt: str, *, verb: str = "ADMIT", stdin=None, stdout=None, console=console_input,
                    clock=time.time) -> Confirmation:
    """Display the bound identity and read the owner's answer at this console: exactly ``<verb> <challenge>``."""
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    if not console():
        raise Refused("noninteractive", "heavyweight admission needs the owner at an interactive console; this process "
                                        "has none (a pipe, a file, NUL or an agent's shell). Nothing was consumed.")
    presented = clock()
    challenge = attempt[:6]
    for line in summary_lines(identity, attempt):
        stdout.write(line + "\n")
    stdout.write(f"Type '{verb} {challenge}' within {AUTHORIZATION_SECONDS // 60} minutes to authorize this one attempt; "
                 "anything else declines: ")
    stdout.flush()
    answer = stdin.readline()
    answered = clock()
    if answered - presented > AUTHORIZATION_SECONDS:
        raise Refused("expired", "the authorization was answered after it expired; nothing was consumed")
    if answer.strip() != f"{verb} {challenge}":
        raise Refused("declined", "the owner did not authorize this attempt; nothing was consumed")
    return Confirmation(attempt, digest_of(identity), "owner", _stamp(presented), _stamp(presented + AUTHORIZATION_SECONDS),
                        _stamp(answered), "console")


def synthetic_confirm(identity: dict, attempt: str, interaction: str, *, clock=time.time) -> Confirmation:
    """A declared synthetic fixture's interaction (never an owner's authorization)."""
    presented = clock()
    if interaction == "decline":
        raise Refused("declined", "the synthetic fixture declares a declined authorization; nothing was consumed")
    if interaction == "no-console":
        raise Refused("noninteractive", "the synthetic fixture declares no console; nothing was consumed")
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


def identity_problems(identity: dict) -> list[str]:
    problems = [f"no {name}" for name in IDENTITY_FIELDS if name not in identity]
    if identity.get("contract") != CONTRACT:
        problems.append(f"contract {identity.get('contract')!r} is not {CONTRACT}")
    if not identity.get("clean"):
        problems.append("the candidate is not clean (tracked changes or untracked in-scope files)")
    if not identity.get("head") or not identity.get("tree"):
        problems.append("the candidate has no exact HEAD and tree")
    return problems


@dataclass
class StageBinding:
    index: int
    name: str
    nonce: str
    job: str
    env: dict = field(default_factory=dict)


class Attempt:
    """One admitted attempt, held by the gate process that consumed it."""

    def __init__(self, authority: Authority, store: ControlStore, lock: Lock, record: dict) -> None:
        self.authority, self.store, self.lock, self.record = authority, store, lock, record
        self.id = record["attempt"]
        self.kind = record["kind"]
        self.permitted = {stage["name"]: stage for stage in record["identity"]["stages"]}
        self.effects = frozenset(record["identity"]["effects"])

    @property
    def state(self) -> str:
        return self.record["state"]

    def _event(self, event: str, **facts) -> None:
        self.record["events"].append({"at": now_utc(), "event": event, **facts})

    def permits(self, effect: str) -> bool:
        return self.lock.owned and self.state in ("admitted", "running") and effect in self.effects

    def bind_stage(self, name: str) -> StageBinding:
        """Record the stage before it starts. Refuses an unadmitted stage name or a stage after the attempt's deadline."""
        if self.state not in ("admitted", "running") or not self.lock.owned:
            raise Refused("not-admitted", f"attempt {self.id} is {self.state}: no stage may start")
        scope = self.permitted.get(name)
        if scope is None:
            raise Refused("scope", f"stage {name} is not part of attempt {self.id}'s admitted scope")
        if sum(1 for stage in self.record["stages"] if stage["name"] == name) >= scope.get("count", 1):
            raise Refused("scope", f"stage {name} was admitted {scope.get('count', 1)} time(s), and has run that often")
        now = time.time()
        if now > _epoch(self.record["deadline_at"]):
            raise Refused("budget", f"attempt {self.id} is past its admitted deadline {self.record['deadline_at']}")
        index = len(self.record["stages"])
        nonce = secrets.token_hex(8)
        job = f"Local\\ACT-Admission-{self.id[:16]}-{index}-{nonce}"
        budget = scope["budget"]
        bound = min(now + budget["timeout_seconds"] + budget["drain_seconds"] + 2 * budget["kill_wait_seconds"],
                    _epoch(self.record["deadline_at"]))
        self.record["stages"].append({"index": index, "name": name, "nonce": nonce, "job": job, "state": "running",
                                      "entrypoints": scope["entrypoints"], "effects": scope["effects"],
                                      "nodes": scope.get("nodes", {}), "started_at": now_utc(), "deadline_at": _stamp(bound)})
        self.record["state"] = "running"
        self._event("stage-bound", stage=index, name=name)
        self.store.update(self.record)
        return StageBinding(index, name, nonce, job, {STAGE_ENV: f"{self.id}/{index}/{nonce}"})

    def stage_started(self, binding: StageBinding, pid) -> None:
        self.record["stages"][binding.index]["pid"] = pid
        self.store.update(self.record)

    def stage_ended(self, binding: StageBinding, outcome: dict) -> None:
        stage = self.record["stages"][binding.index]
        stage.update(state="ended", ended_at=now_utc(), outcome=outcome)
        self._event("stage-ended", stage=binding.index, ended=outcome.get("ended"))
        self.store.update(self.record)

    def cleanup_verified(self) -> tuple[bool, list[str]]:
        doubts = []
        for stage in self.record["stages"]:
            outcome = stage.get("outcome") or {}
            if stage.get("state") != "ended":
                doubts.append(f"stage {stage['index']} ({stage['name']}) has no recorded end")
            elif outcome.get("survivors"):
                doubts.append(f"stage {stage['index']} ({stage['name']}) left {len(outcome['survivors'])} owned survivor(s)")
            elif outcome.get("job_closed") is False:
                doubts.append(f"stage {stage['index']} ({stage['name']}) could not close its job")
        return not doubts, doubts

    def evidence(self) -> dict:
        """What a run's sealed results carry about its admission (``act-admission/1``)."""
        return {"format": CONTRACT, "attempt": self.id, "kind": self.kind, "authority": self.authority.describe(),
                "identity": self.record["identity"], "digest": self.record["digest"],
                "authorization": self.record["authorization"], "admitted_at": self.record["admitted_at"],
                "lock": self.record["lock"],
                "stages": [{key: stage.get(key) for key in ("index", "name", "nonce", "job", "state", "outcome")}
                           for stage in self.record["stages"]]}

    def close(self, run_id: str, seal: str, status: str) -> dict:
        """After the run's results are sealed: the terminal record, then the lock released. ``closed`` only with verified
        cleanup; otherwise ``unresolved`` and a later attempt waits for manual recovery."""
        verified, doubts = self.cleanup_verified()
        self.record["terminal"] = {"at": now_utc(), "run": run_id, "seal": seal, "status": status,
                                   "cleanup": "verified" if verified else "unresolved", "doubts": doubts}
        self.record["state"] = "closed" if verified else "unresolved"
        self._event("terminal", state=self.record["state"])
        self.store.update(self.record)
        return self.finish()

    def interrupt(self, reason: str) -> dict:
        """An interruption or error after admission: recorded as such (never a terminal result), then the lock released."""
        if self.state in ("admitted", "running"):
            self.record["state"] = "interrupted"
            self._event("interrupted", reason=reason[:500])
            self.store.update(self.record)
        return self.finish()

    def finish(self) -> dict:
        release = self.lock.release()
        drop(self)
        return release


#: The attempt this gate process admitted and still holds (never set by anything but :func:`admit`).
_HELD = None


def hold(attempt: Attempt) -> None:
    global _HELD
    _HELD = attempt


def drop(attempt: Attempt) -> None:
    global _HELD
    if _HELD is attempt:
        _HELD = None


def held_permits(effect: str) -> bool:
    """Whether this process itself holds an admitted attempt that permits ``effect`` (the gate's own operations)."""
    return _HELD is not None and _HELD.permits(effect)


def bound_deadline(stages: list[dict]) -> int:
    """The whole attempt's wall budget: each admitted start of each stage at its own wall, drain and kill-wait bounds."""
    return int(sum(stage.get("count", 1) * (stage["budget"]["timeout_seconds"] + stage["budget"]["drain_seconds"]
                                            + 2 * stage["budget"]["kill_wait_seconds"]) for stage in stages))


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
    if confirmation.attempt != attempt or confirmation.digest != digest_of(identity):
        raise Refused("mismatch", "the confirmation is not for this attempt's identity")
    lock = Lock(authority)
    facts = lock.acquire()  # before anything is consumed (A6-R)
    log(f"admission: lock {authority.mutex} acquired ({'abandoned by its last holder' if lock.abandoned else 'free'})")
    try:
        store = ControlStore(authority)
        store.verify()
        blocking = store.blocking()
        if blocking:
            raise Refused("unresolved", "an earlier heavyweight attempt is not resolved: " + "; ".join(blocking[:4]))
        if _epoch(confirmation.confirmed_at) > _epoch(confirmation.expires_at) or time.time() > _epoch(confirmation.expires_at):
            raise Refused("expired", "the authorization expired before admission; nothing was consumed")
        current = revalidate()
        if digest_of(current) != confirmation.digest:
            changed = sorted(key for key in set(identity) | set(current) if identity.get(key) != current.get(key))
            raise Refused("mismatch", f"the attempt's identity changed after it was authorized ({changed}); nothing was "
                                      "consumed")
        admitted_at = time.time()
        record = {"format": ATTEMPT_FORMAT, "attempt": attempt, "kind": confirmation.kind,
                  "authority": authority.describe(), "identity": identity, "digest": confirmation.digest,
                  "authorization": {"presented_at": confirmation.presented_at, "expires_at": confirmation.expires_at,
                                    "confirmed_at": confirmation.confirmed_at, "interaction": confirmation.interaction},
                  "admitted_at": _stamp(admitted_at),
                  "deadline_at": _stamp(admitted_at + identity["deadline_seconds"]),
                  "lock": facts, "gate": gate or {}, "state": "admitted", "stages": [], "terminal": None,
                  "recovery": None, "events": [{"at": _stamp(admitted_at), "event": "consumed"}]}
        store.consume(record)
    except Refused as exc:
        lock.release()
        exc.facts = {**exc.facts, "lock": facts}
        raise
    except BaseException:
        lock.release()
        raise
    log(f"admission: attempt {attempt} consumed ({confirmation.kind})")
    admitted = Attempt(authority, store, lock, record)
    hold(admitted)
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
        result = api.w.BOOL()
        if not api.k.IsProcessInJob(api.k.GetCurrentProcess(), handle, ctypes.byref(result)):
            return None, f"IsProcessInJob failed (error {ctypes.get_last_error()})"
        return bool(result.value), ""
    finally:
        api.k.CloseHandle(handle)  # at once: a member holding its own job open would defeat kill-on-close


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
    attempt, index, nonce = parts[0], int(parts[1]), parts[2]
    authority, why = authority_for(root, environ)
    if authority is None:
        return [why]
    store = ControlStore(authority)
    try:
        store.verify()
        record = store.read(attempt)
    except Refused as exc:
        return [str(exc)]
    if record["state"] != "running":
        return [f"attempt {attempt} is {record['state']}, not running"]
    stages = record["stages"]
    if index >= len(stages) or stages[index].get("nonce") != nonce:
        return [f"attempt {attempt} has no stage {index} with this nonce (copied or replayed binding)"]
    stage = stages[index]
    problems = []
    if stage.get("state") != "running":
        problems.append(f"stage {index} ({stage.get('name')}) is {stage.get('state')}, not running")
    if time.time() > min(_epoch(stage["deadline_at"]), _epoch(record["deadline_at"])):
        problems.append(f"stage {index} is past its admitted deadline")
    if effect not in stage.get("effects", []):
        problems.append(f"stage {index} ({stage.get('name')}) does not permit {effect}")
    if entry is not None and not any(entry == allowed or (allowed.endswith("/") and entry.startswith(allowed))
                                     for allowed in stage.get("entrypoints", [])):
        problems.append(f"stage {index} ({stage.get('name')}) does not permit the entrypoint {entry}")
    if node is not None and effect not in (stage.get("nodes", {}).get(_node_key(node, stage.get("nodes", {}))) or []):
        problems.append(f"stage {index} does not permit {effect} for {node}")
    if entry is None and node is None:
        problems.append("no entrypoint or node was named")
    if problems:
        return problems
    if not IS_WINDOWS:
        return ["no stage binding is proved on this platform (A5-M)"]
    member, why = _in_job(stage["job"])
    if not member:
        return [why or f"this process is not inside stage {index}'s job (a copied binding outside the admitted stage)"]
    return []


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
    """``gone`` when no such job exists any more (kill-on-close ended everything in it when its last handle closed),
    ``empty`` or ``active`` with the pids it lists; ``unknown`` when that cannot be established."""
    api = _api()
    ctypes, w = api.ctypes, api.w
    handle = api.k.OpenJobObjectW(JOB_OBJECT_QUERY, False, name)
    if not handle:
        error = ctypes.get_last_error()
        return ("gone", []) if error == ERROR_FILE_NOT_FOUND else ("unknown", [])
    try:
        api.k.QueryInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD)]
        api.k.QueryInformationJobObject.restype = w.BOOL

        class List(ctypes.Structure):
            _fields_ = [("Assigned", w.DWORD), ("Listed", w.DWORD), ("Ids", ctypes.c_size_t * 1024)]

        data = List()
        if not api.k.QueryInformationJobObject(handle, 3, ctypes.byref(data), ctypes.sizeof(data), None):
            return "unknown", []
        pids = [int(pid) for pid in data.Ids[:data.Listed]]
        return ("active" if pids or data.Assigned else "empty"), pids
    finally:
        api.k.CloseHandle(handle)


def recover(authority: Authority, attempt: str, *, confirm=None, log=None) -> dict:
    """Manual recovery of one interrupted or unresolved attempt: under the lock, every stage job the record names must be
    gone or empty (never judged by a pid or an image name); the record keeps everything it held and gains the disposition.
    Refuses when that cannot be established. A later attempt still needs a new authorization."""
    log = log or (lambda _text: None)
    lock = Lock(authority)
    lock.acquire()
    try:
        store = ControlStore(authority)
        store.verify()
        stray = sorted(name for name in os.listdir(store.attempts) if name.startswith(attempt) and name.endswith(".next"))
        record = store.read(attempt)
        if record["state"] in RESOLVED:
            raise Refused("resolved", f"attempt {attempt} is already {record['state']}")
        findings, unsafe = [], []
        if not IS_WINDOWS:
            unsafe.append("process ownership cannot be established on this platform")
        for stage in record["stages"]:
            state, pids = _job_state(stage["job"]) if IS_WINDOWS else ("unknown", [])
            findings.append({"stage": stage["index"], "name": stage["name"], "job": stage["job"], "job_state": state,
                             "pids": pids})
            if state not in ("gone", "empty"):
                unsafe.append(f"stage {stage['index']} ({stage['name']}): its job is {state}"
                              + (f" with {len(pids)} process(es)" if pids else ""))
        if unsafe:
            raise Refused("unsafe", f"attempt {attempt} cannot be recovered safely: " + "; ".join(unsafe)
                          + ". Nothing was changed.")
        identity = {"attempt": attempt, "state": record["state"], "stages": findings, "abandoned_lock": lock.abandoned}
        (confirm or (lambda a, i, n: confirm_for(a, i, n, verb="RECOVER")))(authority, {**record["identity"],
                                                                                        "recovery": identity}, attempt)
        pending = []
        for name in stray:
            path = store.attempts / name
            pending.append({"name": name, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()})
            os.replace(path, store.attempts / f"{attempt}.superseded-{secrets.token_hex(4)}")
        record["recovery"] = {"at": now_utc(), "previous_state": record["state"], "stages": findings,
                              "lock_abandoned": lock.abandoned, "interrupted_updates": pending,
                              "disposition": "every stage job named by the record is gone or empty; the original record "
                                             "is kept and a new attempt needs a new authorization"}
        record["state"] = "recovered"
        record["events"].append({"at": now_utc(), "event": "recovered"})
        store.update(record)
        log(f"admission: attempt {attempt} recovered")
        return record["recovery"]
    finally:
        lock.release()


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
def evidence_problems(results: dict, *, synthetic_ok: bool, authority: Authority | None) -> list[str]:
    """Why a sealed full or qualification PASS lacks the admission, owned execution and cleanup evidence act-admission/1
    requires. A record sealed without any admission section is historical: authentic as its own run, never current."""
    if results.get("mode") not in ("full", "qualification") or results.get("status") != "PASS":
        return []
    admission = results.get("admission")
    if not isinstance(admission, dict):
        return [f"a heavyweight PASS sealed before {CONTRACT}: authentic as a record of its own run, never admission of the "
                "current candidate (a new owner-authorized attempt is needed)"]
    problems = []
    if admission.get("format") != CONTRACT:
        problems.append(f"its admission evidence is {admission.get('format')!r}, not {CONTRACT}")
    kind = admission.get("kind")
    if kind != "owner" and not (kind == "synthetic" and synthetic_ok):
        problems.append(f"its admission is {kind!r}, not an owner's authorization")
    identity = admission.get("identity") if isinstance(admission.get("identity"), dict) else {}
    if admission.get("digest") != digest_of(identity):
        problems.append("its admitted identity does not match its digest")
    start = (results.get("identity") or {}).get("start") or {}
    if identity.get("head") != start.get("head") or identity.get("fingerprint") != start.get("sha256"):
        problems.append("its admitted candidate is not the run's own HEAD and tree")
    if identity.get("mode") != results.get("mode"):
        problems.append("its admitted mode is not the run's")
    ran = list(((results.get("qualification") or {}).get("ran") or {}))
    if results.get("mode") == "qualification" and [identity.get("scope")] != ran:
        problems.append(f"its admitted scope {identity.get('scope')!r} is not the scenario it ran {ran}")
    stages = admission.get("stages") if isinstance(admission.get("stages"), list) else []
    if not stages:
        problems.append("no stage ran inside the admitted attempt")
    for stage in stages:
        outcome = stage.get("outcome") if isinstance(stage, dict) else None
        if not isinstance(outcome, dict) or stage.get("state") != "ended":
            problems.append(f"admitted stage {stage.get('index') if isinstance(stage, dict) else '?'} has no recorded end")
        elif outcome.get("survivors") or outcome.get("job_closed") is False:
            problems.append(f"admitted stage {stage.get('index')} has unverified cleanup")
    if authority is None:
        problems.append("no admission authority can be read here, so the attempt's terminal record cannot be checked")
        return problems
    try:
        store = ControlStore(authority)
        store.verify()
        record = store.read(str(admission.get("attempt")))
    except Refused as exc:
        return problems + [f"the attempt's terminal record cannot be read: {exc}"]
    terminal = record.get("terminal") or {}
    if record.get("state") != "closed" or terminal.get("cleanup") != "verified":
        problems.append(f"attempt {admission.get('attempt')} is {record.get('state')}, not closed with verified cleanup")
    if terminal.get("run") != results.get("run_id") or terminal.get("seal") != results.get("seal"):
        problems.append("the attempt's terminal record names another run")
    if record.get("digest") != admission.get("digest") or record.get("kind") != kind:
        problems.append("the attempt's record does not match the run's admission evidence")
    return problems


def eligibility(results: dict, root) -> list[str]:
    """:func:`evidence_problems` for a reader in the checkout at ``root``: a synthetic admission counts only when that
    reader is itself a declared synthetic fixture with an authority."""
    authority, _why = authority_for(root)
    return evidence_problems(results, synthetic_ok=bool(authority is not None and authority.kind == "synthetic"),
                             authority=authority)
