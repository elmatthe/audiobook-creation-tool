"""Import closures over the repository's Python roots: which files a file depends on, statically.

The reverse import index the gate's ``changed`` routing uses (``helpers/selection.py`` ``ReverseIndex``) and the effect
classifier (``helpers/effects.py``) are built on :class:`Closures`. Until v0.9.0 P01-A it lived in ``evidence_ledger.py``
beside the incremental-evidence bookkeeping (``verify.py --evidence``), which was retired then; this is that class unchanged.

Python dependence is ``import`` statements, plus string constants that name a module (``importlib``, the launcher's tool
list) or a ``.py`` file (a script a test starts), over ``scripts``, ``src`` (the ``act`` package, v0.9.0 P04-A: ``act.x.y``
resolves to ``src/act/x/y.py``), the test tree and the gate folder.

v0.9.0 P04-D: the suite lives in area folders below ``tests/``, and a test imports a helper or a sibling test module by its
bare name (``import tk_gate``, ``import test_importing``) because ``tests/pytest.ini``'s ``pythonpath`` puts
``tests/support`` and every test folder on ``sys.path``. The test roots are read from that same declaration, so routing
resolves those names where pytest does; ``tests`` itself is a root too (pytest puts ``conftest.py``'s folder there).
"""

from __future__ import annotations

import ast
import posixpath
import re
from pathlib import Path

from helpers import repo_files

TEST_ROOT = "tests"
#: The roots before and after the test roots (``test_roots``). The repository root "" is last.
ROOTS = ("scripts", "src", TEST_ROOT, "files/dev-tools", "files/dev-work/verification-gate", "")


def test_roots(root: Path) -> tuple[str, ...]:
    """``tests`` and each ``pythonpath`` folder of ``tests/pytest.ini`` (relative to ``tests/``), as repository paths, in the
    order pytest puts them on ``sys.path``. A tree without that file (a synthetic gate fixture) has ``tests`` alone."""
    import configparser

    parser = configparser.RawConfigParser()
    try:
        parser.read_string((Path(root) / TEST_ROOT / "pytest.ini").read_text(encoding="utf-8"))
        declared = parser.get("pytest", "pythonpath", fallback="").split()
    except (OSError, configparser.Error, UnicodeDecodeError):
        declared = []
    found = [TEST_ROOT]
    for entry in declared:
        relative = posixpath.normpath(f"{TEST_ROOT}/{entry.replace(chr(92), '/')}")
        if relative not in found and not relative.startswith(("../", "/")) and relative != "..":
            found.append(relative)
    return tuple(found)

_MODULE_TEXT = re.compile(r"^[A-Za-z_]\w*(\.[A-Za-z_]\w*)+$")
#: Calls that import or run a module named by their first argument; with a computed argument the target is unknowable.
_DYNAMIC_CALLS = frozenset({"import_module", "__import__", "run_path", "run_module", "spec_from_file_location"})


class Closures:
    """Import closures over the repository's three Python roots, memoised per entry.

    Phase 1A-1 R1 (C1, C4): every path is resolved and read through one no-follow inventory (``helpers/repo_files.py``),
    shared with the effect classifier: a file below a link or reparse point is never read, and is recorded in ``unsafe``
    (its edges are unknown, like an unparsed file's). A dotted name that resolves in more than one root is an edge to every
    candidate (``ambiguous`` keeps the names), never only the first found. A file importing a computed name
    (``importlib.import_module(name)``, ``runpy``, ``spec_from_file_location(path)`` with a non-literal argument) is
    recorded in ``dynamic``: what it loads cannot be read statically.
    """

    def __init__(self, root: Path, inventory=None) -> None:
        self.root = Path(root)
        self.inventory = inventory or repo_files.Inventory(self.root)
        #: The import roots of this tree: ROOTS with the test root widened to ``test_roots`` (v0.9.0 P04-D).
        self.roots = tuple(entry for start in ROOTS for entry in (test_roots(self.root) if start == TEST_ROOT else (start,)))
        self._edges: dict[str, set[str]] = {}
        #: Files that could not be read or parsed: their edge set is unknown, never "no dependencies" (v0.8.2 Phase 1A-1).
        self.unparsed: set[str] = set()
        #: Files reached through a link, reparse point or other irregular path: never read, edges unknown (R1, C1).
        self.unsafe: set[str] = set()
        #: Importing file -> the dotted names it imports that resolve in more than one root (R1, C4).
        self.ambiguous: dict[str, set[str]] = {}
        #: (importing file, dotted name) -> every file the name resolves to (R2, C4): the candidates of an ambiguous edge.
        self.ambiguous_candidates: dict[tuple[str, str], tuple[str, ...]] = {}
        #: Files with a dynamic import of a computed name (R1, C4).
        self.dynamic: set[str] = set()
        #: Every dotted name each parsed file imports, resolved or not, so a deleted module's consumers can still be found.
        self.names: dict[str, set[str]] = {}

    def _probe(self, relative: str) -> bool:
        """Whether ``relative`` is a readable regular file; a linked one is recorded as unsafe and is not an edge target."""
        kind = self.inventory.classify(relative)
        if kind in (repo_files.LINK, repo_files.INSIDE_LINK, repo_files.UNSUPPORTED, repo_files.AMBIGUOUS):
            self.unsafe.add(relative)
            return False
        return kind == repo_files.FILE

    def _resolve_all(self, dotted: str, base: str | None = None) -> list[str]:
        parts = dotted.split(".")
        if not all(parts):
            return []
        starts = list(self.roots) + ([base] if base is not None else [])
        found: list[str] = []
        for start in starts:
            prefix = f"{start}/" if start else ""
            hit = None
            for tail in ("/".join(parts) + ".py", "/".join(parts) + "/__init__.py"):
                if self._probe(prefix + tail):
                    hit = prefix + tail
                    break
            if hit is None and len(parts) > 1:  # "from a.b import name": name may be an attribute of a.b
                candidate = prefix + "/".join(parts[:-1]) + ".py"
                if self._probe(candidate):
                    hit = candidate
            if hit is not None and hit not in found:
                found.append(hit)
        return found

    def _resolve_module(self, dotted: str, base: str | None = None) -> str | None:
        found = self._resolve_all(dotted, base)
        return found[0] if found else None

    def _resolve_file(self, text: str, here: str) -> str | None:
        name = text.replace("\\", "/")
        if " " in name or not name.endswith(".py"):
            return None
        for start in (here, *self.roots, ""):
            joined = posixpath.normpath(f"{start}/{name}" if start else name)
            if joined.startswith("../") or joined == ".." or posixpath.isabs(joined) or ":" in joined:
                continue
            if self._probe(joined):
                return joined
        return None

    def edges(self, relative: str) -> set[str]:
        if relative in self._edges:
            return self._edges[relative]
        self._edges[relative] = found = set()
        try:
            text = self.inventory.read_text(relative)
        except repo_files.UnsafePath as exc:
            if exc.kind != repo_files.MISSING:
                self.unsafe.add(relative)
            return found
        except OSError:
            self.unparsed.add(relative)
            return found
        try:
            tree = ast.parse(text)
        except (SyntaxError, ValueError):
            self.unparsed.add(relative)
            return found
        here = posixpath.dirname(relative)
        raw = self.names.setdefault(relative, set())

        def add(dotted: str, base: str | None = here) -> None:
            targets = self._resolve_all(dotted, base)
            if len(targets) > 1:
                self.ambiguous.setdefault(relative, set()).add(dotted)
                self.ambiguous_candidates[(relative, dotted)] = tuple(sorted(targets))
            found.update(targets)

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                raw.update(alias.name for alias in node.names)
                for alias in node.names:
                    add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                raw.update([node.module or ""] + [f"{node.module}.{alias.name}" if node.module else alias.name
                                                  for alias in node.names])
                if node.level:
                    base = here
                    for _ in range(node.level - 1):
                        base = posixpath.dirname(base)
                    module = node.module or ""
                    for alias in node.names:
                        target =self._relative_target(f"{module}.{alias.name}".strip(".") if module else alias.name, base)
                        if target:
                            found.add(target)
                    if module:
                        target = self._relative_target(module, base)
                        if target:
                            found.add(target)
                    continue
                module = node.module or ""
                for name in [module] + [f"{module}.{alias.name}" for alias in node.names]:
                    add(name)
            elif isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) < 200:
                value = node.value
                target = self._resolve_file(value, here) if value.endswith(".py") else None
                if target:
                    found.add(target)
                elif _MODULE_TEXT.match(value):
                    found.update(self._resolve_all(value))
            elif isinstance(node, ast.Call):
                func = node.func
                name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
                if name in _DYNAMIC_CALLS and node.args and not (isinstance(node.args[0], ast.Constant)
                                                                 and isinstance(node.args[0].value, str)):
                    self.dynamic.add(relative)
        found.discard(relative)
        return found

    def _relative_target(self, dotted: str, base: str) -> str | None:
        """A relative import's target, below ``base`` only (``from . import x``)."""
        parts = dotted.split(".")
        if not all(parts):
            return None
        prefix = f"{base}/" if base else ""
        for tail in ("/".join(parts) + ".py", "/".join(parts) + "/__init__.py"):
            if self._probe(prefix + tail):
                return prefix + tail
        if len(parts) > 1 and self._probe(prefix + "/".join(parts[:-1]) + ".py"):
            return prefix + "/".join(parts[:-1]) + ".py"
        return None

    def closure(self, entries, *, exclude=()) -> set[str]:
        """Everything reachable from ``entries``. A file in ``exclude`` (and what only it reaches) is left out unless it is an
        entry: the launcher names every tool and the runner every journey module, but a journey opens one tool and is one module."""
        excluded = set(exclude) - set(entries)
        seen: set[str] = set()
        stack = [entry for entry in entries if self._probe(entry)]
        while stack:
            current = stack.pop()
            if current in seen or current in excluded:
                continue
            seen.add(current)
            stack.extend(self.edges(current) - seen)
        return seen
