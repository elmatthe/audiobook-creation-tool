"""The exact committed candidate source, apart from the working tree (v0.8.2 Phase 9B-1U, Codex's 9B-1T finding A1/C1).

The gate derives what the optional-engines qualification must observe from the candidate's own production metadata. A clean
starting fingerprint proves nothing about what a later process executes: an ignored or untracked importable file, stale
bytecode, a module found somewhere else, a startup hook or a file swapped for a moment can supply the answer. So the
derivation does not run on the working tree at all:

* :func:`extract` lists the candidate tree's entries below the derivation's scopes (``git ls-tree`` of the exact tree the
  gate recorded) and writes each blob's exact bytes (``git cat-file --batch``: no filter, no attribute, no working-tree
  file) into a fresh folder of the gate's own scratch. Anything but a regular file (a link, a submodule) is refused, every
  written file's Git blob id is checked, and the folder must then hold exactly those files (:func:`tree_problems`).
* The derivation runs there in isolation (``derive_expectation.py``, itself one of the extracted files): no site
  processing, no inherited Python variables, no user site, no script folder on the path, bytecode neither read nor written,
  every candidate module executed only as the exact bytes of its manifest blob.
* :func:`report_problems` holds the derivation's own report to the manifest: every candidate module it executed and every
  candidate file it read is a manifest file with the manifest's blob id; every other module comes from the interpreter's
  own library or the named site-packages; nothing was opened anywhere else (the live checkout included); the isolation
  flags were in force; no bytecode was written anywhere.

Standard library only; it starts ``git`` and nothing else. Reading Git objects runs no historical code.
"""

from __future__ import annotations

import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

#: What the derivation needs of the candidate: the application's scripts (the production metadata it reads and the modules
#: that state it), and the gate's qualification runners and helpers (the derivation, its driver and the semantic contract).
DERIVATION_SCOPES = ("scripts", "files/dev-work/verification-gate/qualification", "files/dev-work/verification-gate/helpers")
#: The isolated derivation's driver, relative to the candidate's root (one of the extracted files).
DRIVER = "files/dev-work/verification-gate/helpers/derive_expectation.py"
#: The isolation the derivation runs under: ``-I`` (no ``PYTHON*`` variables, no user site, no script folder on the path),
#: ``-S`` (no ``site``: no ``.pth`` file, ``sitecustomize`` or ``usercustomize`` runs), ``-B`` (no bytecode written) and
#: ``-X pycache_prefix=<an empty folder>`` (no bytecode read: every module is compiled from its source).
ISOLATION = ("-I", "-S", "-B")
#: The record's own name for this kind of derivation.
SOURCE = "candidate-git-tree"

# The driver path gives its location for imports. Only the bytes received on stdin are compiled.
LOAD_DRIVER = (
    "import hashlib, sys; path = sys.argv.pop(1); sys.argv[0] = path; data = sys.stdin.buffer.read(); "
    "oid = hashlib.sha1(b'blob %d\\0' % len(data) + data).hexdigest(); "
    "exec(compile(data, path, 'exec'), {'__name__': '__main__', '__file__': path, '_driver_blob': oid})"
)
_REGULAR = ("100644", "100755")
_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


class SourceUnavailable(RuntimeError):
    """The candidate's committed source could not be extracted exactly; nothing may be derived from it."""


def blob_id(data: bytes) -> str:
    """Git's object id of a blob holding *data* (SHA-1 over ``blob <size>\\0`` and the bytes)."""
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()  # noqa: S324 - Git's own object id, not a security digest


def manifest_digest(manifest: dict) -> str:
    """The SHA-256 of a manifest (``{path: blob id}``), canonically serialised."""
    return hashlib.sha256(json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _git(repo_root, *args, data: bytes | None = None) -> bytes:
    proc = subprocess.run(["git", "--no-optional-locks", *args], cwd=str(repo_root), input=data, capture_output=True,
                          creationflags=_NO_WINDOW)
    if proc.returncode != 0:
        raise SourceUnavailable(f"git {args[0]} exited {proc.returncode}")
    return proc.stdout


def _safe(path: str) -> bool:
    parts = path.split("/")
    return bool(path) and "\\" not in path and ":" not in path and not path.startswith("/") \
        and all(part not in ("", ".", "..") for part in parts)


def list_tree(repo_root, tree: str, scopes=DERIVATION_SCOPES) -> dict[str, str]:
    """``{path: blob id}`` of every entry of *tree* below *scopes* (``git ls-tree -r -z --full-tree``). A link, a submodule
    or an unsafe path refuses the whole listing (:class:`SourceUnavailable`); so does an empty one."""
    if not isinstance(tree, str) or len(tree) not in (40, 64) or any(c not in "0123456789abcdef" for c in tree):
        raise SourceUnavailable(f"the candidate tree {tree!r} is not an object id")
    listing = _git(repo_root, "ls-tree", "-r", "-z", "--full-tree", tree, "--", *scopes)
    manifest: dict[str, str] = {}
    for record in filter(None, listing.split(b"\0")):
        head, _tab, raw = record.partition(b"\t")
        mode, kind, oid = head.decode("ascii").split(" ")
        path = raw.decode("utf-8", "surrogateescape")
        if kind != "blob" or mode not in _REGULAR:
            raise SourceUnavailable(f"{path} is a {kind} of mode {mode}, not a regular file")
        if not _safe(path):
            raise SourceUnavailable(f"{path!r} is not a plain relative path")
        manifest[path] = oid
    if not manifest:
        raise SourceUnavailable(f"the candidate tree holds nothing below {list(scopes)}")
    return manifest


def extract(repo_root, tree: str, dest: Path, scopes=DERIVATION_SCOPES) -> dict[str, str]:
    """Write the exact committed bytes of every file of *tree* below *scopes* into *dest* (which must not exist), read-only,
    and return the manifest (``{path: blob id}``). Each written file's blob id is checked; *dest* must then hold exactly the
    manifest (:func:`tree_problems`). Refused (:class:`SourceUnavailable`) on anything else, the driver's absence included."""
    manifest = list_tree(repo_root, tree, scopes)
    if DRIVER not in manifest:
        raise SourceUnavailable(f"the candidate has no {DRIVER}")
    dest = Path(dest)
    dest.mkdir(parents=False)
    order = sorted(manifest)
    out = _git(repo_root, "cat-file", "--batch", data="".join(f"{manifest[path]}\n" for path in order).encode("ascii"))
    offset = 0
    for path in order:
        try:
            newline = out.index(b"\n", offset)
            oid, kind, size = out[offset:newline].decode("ascii").split(" ")
            start, end = newline + 1, newline + 1 + int(size)
        except ValueError:
            raise SourceUnavailable(f"{path}: Git did not give the candidate's blob {manifest[path]}") from None
        data, offset = out[start:end], end + 1
        if oid != manifest[path] or kind != "blob" or len(data) != int(size) or blob_id(data) != oid:
            raise SourceUnavailable(f"{path}: the object read is not the candidate's blob {manifest[path]}")
        target = dest.joinpath(*path.split("/"))
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        os.chmod(target, stat.S_IREAD)
    problems = tree_problems(dest, manifest)
    if problems:
        raise SourceUnavailable(f"the extracted source is not exactly the candidate's: {problems[:3]}")
    return manifest


def tree_problems(dest: Path, manifest: dict[str, str]) -> list[str]:
    """Why *dest* does not hold exactly the manifest: a file missing, another file or folder (a ``__pycache__`` included), a
    link, or a file whose bytes are not its blob."""
    problems, seen = [], set()
    dest = Path(dest)
    for folder, folders, files in os.walk(dest):
        for name in folders:
            path = Path(folder) / name
            if path.is_symlink() or getattr(os.path, "isjunction", lambda p: False)(path) or name == "__pycache__":
                problems.append(f"{path.relative_to(dest).as_posix()}: not a folder of the candidate's")
        for name in files:
            path = Path(folder) / name
            relative = path.relative_to(dest).as_posix()
            seen.add(relative)
            if relative not in manifest:
                problems.append(f"{relative}: not a file of the candidate's")
            elif path.is_symlink() or blob_id(path.read_bytes()) != manifest[relative]:
                problems.append(f"{relative}: not the candidate's committed bytes")
    problems += [f"{path}: missing" for path in sorted(set(manifest) - seen)]
    return problems


def _key(path) -> str:
    return os.path.normcase(os.path.abspath(path))


def _roots(*paths) -> list[str]:
    """Each folder as written and as resolved (a name the derivation reports is resolved; the gate's may not be)."""
    return sorted({form for path in paths for form in (_key(path), _key(os.path.realpath(path)))})


def _within(path, roots) -> bool:
    folded = _key(path)
    return any(folded == root or folded.startswith(root.rstrip("\\/") + os.sep) for root in roots)


def _relative_to(path, roots) -> str | None:
    folded = _key(path)
    for root in roots:
        if folded.startswith(root.rstrip("\\/") + os.sep):
            return os.path.relpath(os.path.abspath(path), root).replace(os.sep, "/")
    return None


#: The folders below the candidate's root the derivation puts on its import path (the runner's own folder, the gate's
#: folder for ``helpers`` and the application's ``scripts``): a module named like one of their entries is the candidate's.
_IMPORT_BASES = ("scripts/", "files/dev-work/verification-gate/", "files/dev-work/verification-gate/qualification/")


def candidate_module_names(manifest: dict[str, str]) -> set[str]:
    """The top-level names the candidate itself provides on the derivation's import path."""
    names = set()
    for path in manifest:
        for base in _IMPORT_BASES:
            if path.startswith(base):
                first = path[len(base):].split("/")[0]
                if first.endswith(".py") or "/" in path[len(base):]:
                    names.add(first[:-3] if first.endswith(".py") else first)
    return names


def _manifest_case(manifest: dict[str, str]) -> dict[str, str]:
    return {os.path.normcase(path): path for path in manifest}


def report_problems(report, manifest: dict[str, str], dest: Path, *, sites, library, pycache: Path) -> list[str]:
    """Why the derivation's own report (``derive_expectation.py``) does not prove that the candidate's committed source alone
    supplied the answer: see the module docstring. *sites* are the site-packages folders the gate named to it; *library* the
    gate's own interpreter's standard library root (``sys.base_prefix``: the derivation runs that interpreter; its
    ``site-packages`` is not part of it); *pycache* the empty folder named as its bytecode prefix."""
    if not isinstance(report, dict) or not isinstance(report.get("provenance"), dict):
        return ["the derivation reported no provenance"]
    proof = report["provenance"]
    problems: list[str] = []
    root = _roots(dest)
    named = _roots(*sites)
    base = _roots(library)
    own_sites = [os.path.join(entry, "lib", "site-packages") for entry in base] + \
        [os.path.join(entry, "lib", f"python{sys.version_info[0]}.{sys.version_info[1]}", "site-packages") for entry in base]

    def interpreter(path) -> bool:
        return _within(path, base) and not _within(path, [_key(entry) for entry in own_sites])

    def known(path) -> bool:
        return _within(path, root) or _within(path, named) or interpreter(path)

    flags = proof.get("flags") if isinstance(proof.get("flags"), dict) else {}
    expected = {"isolated": 1, "no_site": 1, "dont_write_bytecode": 1, "ignore_environment": 1, "safe_path": True,
                "no_user_site": 1}
    if any(flags.get(key) != value for key, value in expected.items()):
        problems.append(f"the derivation did not run isolated: {flags}")
    prefix = proof.get("pycache_prefix")
    if not isinstance(prefix, str) or _key(prefix) not in _roots(pycache):
        problems.append(f"the derivation's bytecode prefix was {prefix!r}, not the empty folder given")
    if not Path(pycache).is_dir() or any(Path(pycache).iterdir()):
        problems.append("bytecode was written during the derivation (its prefix folder is no longer empty)")
    if not isinstance(proof.get("root"), str) or _key(proof["root"]) not in root:
        problems.append(f"the derivation ran from {proof.get('root')!r}, not the extracted candidate")
    if not isinstance(proof.get("base_prefix"), str) or _key(proof["base_prefix"]) not in base:
        problems.append(f"the derivation ran the interpreter of {proof.get('base_prefix')!r}, not the gate's own")
    cased = _manifest_case(manifest)
    executed = proof.get("executed") if isinstance(proof.get("executed"), dict) else {}
    if DRIVER not in executed:
        problems.append("the derivation's report does not name its own driver among what it executed")
    for path, oid in executed.items():
        if path not in manifest or manifest[path] != oid:
            problems.append(f"{path}: executed, but not as the candidate's committed blob")
    read = proof.get("read") if isinstance(proof.get("read"), dict) else None
    if read is None:
        problems.append("the derivation reported no record of what it read")
    for path, oid in (read or {}).items():
        if path not in manifest or manifest[path] != oid:
            problems.append(f"{path}: read, but not the candidate's committed bytes")
    modules = proof.get("modules") if isinstance(proof.get("modules"), dict) else None
    own_names = candidate_module_names(manifest)
    if modules is None:
        problems.append("the derivation reported no module origins")
    for name, origin in (modules or {}).items():
        if origin is None:
            continue  # built into or frozen in the interpreter
        if not isinstance(origin, str) or not known(origin):
            problems.append(f"module {name} came from {origin!r}: not the candidate, the interpreter's own library or a "
                            "named site-packages")
            continue
        relative = _relative_to(origin, root)
        if relative is not None and cased.get(os.path.normcase(relative)) not in executed:
            problems.append(f"module {name} came from the candidate's folder ({relative}) but was not executed as its blob")
        if relative is None and name.partition(".")[0] in own_names \
                and name.partition(".")[0] not in getattr(sys, "stdlib_module_names", ()):
            problems.append(f"module {name} is the candidate's, but came from {origin!r}")
    paths = proof.get("path")
    for entry in paths if isinstance(paths, list) else ["<no record>"]:
        if not isinstance(entry, str) or not known(entry):
            problems.append(f"the derivation's import path held {entry!r}")
    outside = proof.get("outside")
    if not isinstance(outside, list):
        problems.append("the derivation reported no record of what it opened outside the candidate")
    else:
        elsewhere = [entry for entry in outside if not isinstance(entry, str) or not known(entry)]
        if elsewhere:
            problems.append(f"the derivation opened or listed {len(elsewhere)} path(s) outside the candidate, its interpreter's "
                            f"own library and the named site-packages: {elsewhere[:3]}")
    third_party = proof.get("third_party")
    if not isinstance(third_party, dict):
        problems.append("the derivation reported no account of its third-party imports")
    else:
        for name, item in sorted(third_party.items()):
            origin = item.get("origin") if isinstance(item, dict) else None
            if origin != "absent" and (not isinstance(origin, str) or not _within(origin, named)):
                problems.append(f"the third-party module {name} came from {origin!r}, not a named site-packages")
    effects = proof.get("effects")
    if not isinstance(effects, list) or effects:
        problems.append(f"the derivation had effects a metadata reading never has: {effects if effects else '<no record>'}"[:400])
    libraries = proof.get("libraries")
    if not isinstance(libraries, list):
        problems.append("the derivation reported no record of the libraries it loaded")
    else:
        for name in libraries:
            if not isinstance(name, str) or (("/" in name or "\\" in name) and not known(name)):
                problems.append(f"the derivation loaded the library {name!r}")
    problems += [f"after the derivation: {problem}" for problem in tree_problems(dest, manifest)]
    return problems


def committed_file(repo_root, tree: str, path: str) -> bytes:
    """The exact committed bytes of one file of *tree* (a regular file, its blob id checked); :class:`SourceUnavailable`
    otherwise."""
    manifest = list_tree(repo_root, tree, (path,))
    if list(manifest) != [path]:
        raise SourceUnavailable(f"the candidate tree holds no single file {path}")
    data = _git(repo_root, "cat-file", "blob", manifest[path])
    if blob_id(data) != manifest[path]:
        raise SourceUnavailable(f"{path}: the object read is not the candidate's blob {manifest[path]}")
    return data
