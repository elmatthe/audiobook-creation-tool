"""v0.9.0 P03-B: the app's managed tooling in ``env/`` -- the pinned uv (``env/uv``), the managed CPython
(``env/python``), uv's package cache (``env/cache/uv``) and ACT's verified interpreter archive (``env/cache/mirror``).

``act.runtime.env.env_paths`` is the one authority; stage 0 (PowerShell, its CMD fallback, macOS bash) and the two launchers run
before any Python and spell the same places, so they are read here as text and held to it. Also held: what stage 0
reports as the selected interpreter on each platform, the link refusals before anything is written or run, that the
package cache never holds the mirror (``uv cache prune`` deletes what it does not know in its own folder), that nothing
falls back to the places earlier versions used, the developer passthrough's target check, and what a release may carry.
"""

from __future__ import annotations

import ast
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path, PureWindowsPath

import pytest

import source_probe
from act.runtime.env import env_paths, uv as uv_runner
from scripts.shared import release

REPO = Path(__file__).resolve().parents[2]
SHARED = REPO / "src/act/runtime/stage0"
PS1 = (SHARED / "bootstrap_host.ps1").read_text(encoding="ascii").replace("\r\n", "\n")
CMD = (SHARED / "bootstrap_host_fallback.cmd").read_text(encoding="ascii").replace("\r\n", "\n")
SH = (SHARED / "bootstrap_host_macos.sh").read_text(encoding="ascii")
BAT = (REPO / "Setup_and_Run-audiobook-creation-tool.bat").read_text(encoding="ascii").replace("\r\n", "\n")
COMMAND = (REPO / "Setup_and_Run-audiobook-creation-tool.command").read_text(encoding="utf-8")
WIN, MAC = uv_runner.pins("win32"), uv_runner.pins("darwin")
BUILD = uv_runner.PYTHON_BUILD
RESULT_FILE = "files/temp/bootstrap/selected-python.txt"


def relative(path: Path) -> str:
    """A path the authority made below ``Path("R")``, repo-relative and ``/``-separated."""
    return path.relative_to(Path("R")).as_posix()


def ancestors(place: str) -> list[str]:
    parts = place.split("/")
    return ["/".join(parts[:n]) for n in range(1, len(parts) + 1)]


def stage_zero_places(platform: str) -> set[str]:
    """Every place stage 0 reads, runs, writes or deletes in, below the app's folder (``/``-separated), from the authority."""
    places = {"files", "files/temp", "files/temp/bootstrap"}
    for folder in env_paths.TOOLING_FOLDERS:
        places.update(ancestors(folder))
    places.add(f"{env_paths.MIRROR}/{BUILD}")
    places.add(relative(uv_runner.uv_exe(Path("R"), platform)))
    places.update(ancestors(relative(uv_runner.managed_python(Path("R"), platform))))
    return places


def windows(places) -> set[str]:
    return {place.replace("/", "\\") for place in places}


# --------------------------------------------------------------------------- #
# The authority
# --------------------------------------------------------------------------- #
def test_the_tooling_places_are_env_s_own_and_the_mirror_is_never_inside_the_package_cache():
    assert env_paths.GENERATED_TOOLING == ("env/python", "env/uv", "env/cache")
    assert set(env_paths.TOOLING_FOLDERS) == {"env/python", "env/uv/t", "env/uv/home", "env/cache/uv",
                                              "env/cache/mirror"}
    root = Path("R")
    assert relative(env_paths.uv_home(root)) == "env/uv" and relative(env_paths.python_install_dir(root)) == "env/python"
    assert relative(env_paths.cache_root(root)) == "env/cache"
    assert relative(env_paths.cache_dir(root)) == "env/cache/uv" and relative(env_paths.mirror_dir(root)) == "env/cache/mirror"
    assert relative(env_paths.scratch_root(root)) == "env/uv/t" and relative(env_paths.confined_dir(root)) == "env/uv/home"
    assert env_paths.cache_dir(root).parent == env_paths.mirror_dir(root).parent == env_paths.cache_root(root)
    assert not env_paths.mirror_dir(root).is_relative_to(env_paths.cache_dir(root))
    assert not env_paths.cache_dir(root).is_relative_to(env_paths.mirror_dir(root))
    # No generated folder holds, or is, a tracked dependency project.
    for tooling in env_paths.GENERATED_TOOLING:
        assert tooling not in (env_paths.BASE_PROJECT, env_paths.ENGINE_PROJECTS)
        assert not env_paths.ENGINE_PROJECTS.startswith(tooling + "/") and not tooling.startswith(env_paths.ENGINE_PROJECTS)
    for platform in ("win32", "darwin"):
        assert relative(uv_runner.managed_python(root, platform)).startswith("env/python/")
        assert relative(uv_runner.mirror_archive(root, platform)).startswith(f"env/cache/mirror/{BUILD}/")


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_every_uv_setting_names_the_new_places(tmp_path, platform):
    """What every uv process is given: the package cache, never its parent (the mirror would be pruned)."""
    root = tmp_path / "ACT"

    class _Operation:
        tmp, python_cache = root / "env" / "uv" / "t" / "x" / "tmp", root / "env" / "uv" / "t" / "x" / "pyc"

    env = uv_runner.environment(root, _Operation(), base={"UV_CACHE_DIR": "C:/elsewhere"}, platform=platform)
    tools = {key: Path(env[key]).relative_to(root).as_posix() for key in (
        "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "UV_PYTHON_BIN_DIR", "UV_TOOL_DIR", "UV_TOOL_BIN_DIR",
        "UV_CREDENTIALS_DIR", "UV_PYTHON_CACHE_DIR", "TEMP")}
    assert tools == {
        "UV_CACHE_DIR": "env/cache/uv", "UV_PYTHON_INSTALL_DIR": "env/python", "UV_PYTHON_BIN_DIR": "env/uv/home/pybin",
        "UV_TOOL_DIR": "env/uv/home/tools", "UV_TOOL_BIN_DIR": "env/uv/home/tool-bin",
        "UV_CREDENTIALS_DIR": "env/uv/home/credentials", "UV_PYTHON_CACHE_DIR": "env/uv/t/x/pyc", "TEMP": "env/uv/t/x/tmp"}


def test_the_interpreter_install_reads_the_mirror_beside_the_cache(tmp_path):
    command = uv_runner.python_install_command(tmp_path, platform="win32")
    assert command[command.index("--mirror") + 1] == (tmp_path / "env" / "cache" / "mirror").resolve().as_uri()
    assert uv_runner.cache_prune_command(tmp_path)[1:3] == ["cache", "prune"]
    with pytest.raises(ValueError):
        uv_runner.cache_clean_command(tmp_path, [])  # never the whole cache


def _code_strings(path: Path) -> set[str]:
    """Every string literal of *path* that is not a docstring (messages and comments may describe old places)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    docstrings = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant):
                docstrings.add(id(first.value))
    return {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)
            and id(node) not in docstrings}


def test_nothing_of_the_app_falls_back_to_an_earlier_versions_tool_places():
    """``files/runtime-data/uv``, ``uvc`` and ``python`` are left as they are and never used: no module, stage 0 or
    launcher names them as a place (only messages and comments mention them)."""
    earlier = re.compile(r"runtime-data[/\\]+(uvc?|python)\b|^uvc$")
    naming = {}
    for path in source_probe.application_python_files():
        found = {text for text in _code_strings(path) if earlier.search(text)}
        if found:
            naming[path.relative_to(REPO).as_posix()] = found
    assert naming == {}, naming
    for name, text in (("ps1", PS1[PS1.index("\n#>") + 3:]), ("cmd", CMD), ("bat", BAT)):  # (ps1: after its help)
        code = "\n".join(line for line in text.splitlines()
                         if not line.lstrip().upper().startswith(("REM", "ECHO", "#")) and "Say " not in line)
        assert not re.search(r"runtime-data\\+(uvc?|python)\b", code), name
    for name, text in (("sh", SH), ("command", COMMAND)):
        code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("#", "say ", "echo ")))
        assert not re.search(r"runtime-data/+(uvc?|python)\b", code), name


# --------------------------------------------------------------------------- #
# Stage 0 and the launchers spell the same places
# --------------------------------------------------------------------------- #
def _ps1_parts() -> set[str]:
    block = re.search(r"\$parts = @\((.*?)\)\n", PS1, re.S).group(1)
    items = {single or double for single, double in re.findall(r"'([^']*)'|\"([^\"]*)\"", block)}
    return {item.replace("$BuildTag", BUILD).replace("$PyKey", WIN.python_key) for item in items}


def _bat_sets() -> dict[str, str]:
    return dict(re.findall(r'^set "([A-Z_]+)=([^"]*)"$', BAT, re.M))


def _bat_linked_lists() -> list[set[str]]:
    values = _bat_sets()

    def expand(text: str) -> str:
        for _ in range(3):
            text = re.sub(r"%([A-Z_]+)%", lambda m: values.get(m.group(1), m.group(0)), text)
        return text

    return [{expand(item) for item in re.findall(r'"([^"]*)"', line)}
            for line in BAT.splitlines() if line.startswith("call :linkedpart ")]


def _sh_values(text: str, repo: str) -> dict[str, str]:
    values = {"REPO": repo}
    for name, value in re.findall(r'^([A-Z_]+)="([^"]*)"$', text, re.M):
        if name not in values:
            values[name] = value
    for _ in range(6):
        values = {name: re.sub(r"\$\{?([A-Z_]+)\}?", lambda m: values.get(m.group(1), m.group(0)), value)
                  for name, value in values.items()}
    return values


def _sh_expand(text: str, values: dict) -> str:
    return re.sub(r"\$\{?([A-Z_]+)\}?", lambda m: values.get(m.group(1), m.group(0)), text)


def _sh_parts() -> set[str]:
    values = _sh_values(SH, "R")
    body = SH[SH.index("linked_part() {"):SH.index("recover_stale() {")]
    block = body[body.index("for part in") + len("for part in"):body.index("; do")].replace("\\\n", " ")
    words = [word for word in shlex.split(block) if not word.startswith("${OUT_FILE")]
    assert '${OUT_FILE:+"$OUT_FILE"}' in block, "the result file is checked too"
    return {_sh_expand(word, values).removeprefix("R/") for word in words}


def _command_linked_lists() -> list[set[str]]:
    values = _sh_values(COMMAND, "R")
    found = []
    for match in re.finditer(r'LINKED="\$\(linked_part (.*?)\)" && refuse_linked', COMMAND, re.S):
        words = shlex.split(match.group(1).replace("\\\n", " "))
        found.append({_sh_expand(word, values) for word in words})
    return found


def test_windows_powershell_stage_zero_checks_exactly_the_places_it_uses():
    assert _ps1_parts() == windows(stage_zero_places("win32"))


def test_the_windows_launcher_checks_the_same_places_before_either_stage_zero_and_the_result_file():
    """The CMD fallback has no check of its own: the launcher's runs before PowerShell and before the fallback."""
    fast, first_run = _bat_linked_lists()
    assert first_run == windows(stage_zero_places("win32") | {RESULT_FILE})
    managed = relative(uv_runner.managed_python(Path("R"), "win32"))
    assert fast == windows(set(ancestors(managed)) | {managed.rsplit("/", 1)[0] + "/BUILD"})
    findpython = BAT.index(":findpython")
    assert BAT.index("call :linkedpart", findpython) < BAT.index("powershell -NoProfile", findpython)
    assert BAT.index("powershell -NoProfile", findpython) < BAT.index('call "src\\act\\runtime\\stage0\\bootstrap_host_fallback.cmd"')


def test_macos_stage_zero_checks_exactly_the_places_it_uses():
    assert _sh_parts() == stage_zero_places("darwin")


def test_the_macos_launcher_checks_the_same_places_before_stage_zero_and_the_app_s_python_before_launch():
    fast, first_run = _command_linked_lists()
    assert first_run == stage_zero_places("darwin") | {RESULT_FILE}
    managed = relative(uv_runner.managed_python(Path("R"), "darwin"))
    assert fast == set(ancestors(managed)) | {managed.rsplit("/", 2)[0] + "/BUILD"}


@pytest.mark.parametrize("platform", ["win32", "darwin"])
def test_the_launchers_and_stage_zeros_name_the_authority_s_variables(platform):
    if platform == "win32":
        assert "$UvHome = Join-Path $Repo 'env\\uv'" in PS1 and "$PyInstallDir = Join-Path $Repo 'env\\python'" in PS1
        assert "$CacheDir = Join-Path $Repo 'env\\cache\\uv'" in PS1
        assert "$MirrorDir = Join-Path $Repo 'env\\cache\\mirror'" in PS1
        assert "'UV_CACHE_DIR' = $CacheDir;" in PS1 and "'UV_PYTHON_INSTALL_DIR' = $PyInstallDir;" in PS1
        assert "$scratch = Join-Path (Join-Path $UvHome 't')" in PS1 and "$confined = Join-Path $UvHome 'home'" in PS1
        for line in ('set "UVHOME=%REPO%\\env\\uv"', 'set "PYINSTALL=%REPO%\\env\\python"',
                     'set "CACHEDIR=%REPO%\\env\\cache\\uv"', 'set "MIRROR=%REPO%\\env\\cache\\mirror"',
                     'set "UV_CACHE_DIR=%CACHEDIR%"', 'set "UV_PYTHON_INSTALL_DIR=%PYINSTALL%"',
                     'set "SCRATCH=%UVHOME%\\t\\b%OPID%"', 'set "UV_PYTHON_BIN_DIR=%UVHOME%\\home\\pybin"'):
            assert line in CMD, line
        assert _bat_sets()["APP_PY_HOME"] == str(PureWindowsPath(relative(uv_runner.managed_python_home(Path("R"),
                                                                                                         platform))))
    else:
        values = _sh_values(SH, "R")
        assert {name: values[name] for name in ("UV_HOME", "UV_EXE", "PY_INSTALL", "UV_CACHE", "MIRROR", "PY_HOME",
                                                "PYTHON_BIN")} == {
            "UV_HOME": "R/env/uv", "UV_EXE": "R/env/uv/uv", "PY_INSTALL": "R/env/python", "UV_CACHE": "R/env/cache/uv",
            "MIRROR": "R/env/cache/mirror", "PY_HOME": f"R/env/python/{MAC.python_key}",
            "PYTHON_BIN": "R/" + relative(uv_runner.managed_python(Path("R"), platform))}
        # Each uv setting must be its own word of the export (P03-B-R1); the assignments are held exactly below.
        assert _sh_export_assignments()["UV_CACHE_DIR"] == "$UV_CACHE"
        assert _sh_export_assignments()["UV_PYTHON_INSTALL_DIR"] == "$PY_INSTALL"
        assert 'SCRATCH="$UV_HOME/t/m$$"' in SH and 'UV_PYTHON_BIN_DIR="$UV_HOME/home/pybin"' in SH
        assert _sh_values(COMMAND, "R")["MANAGED_HOME"] == relative(uv_runner.managed_python_home(Path("R"), platform))


# What the macOS stage 0 exports to ``uv python install``, one assignment per setting. v0.9.0 P03-B-R1: P03-B published
# ``UV_CACHE_DIR="$UV_CACHE"UV_PYTHON_INSTALL_DIR="$PY_INSTALL"`` -- one word, so ``UV_CACHE_DIR`` got both texts run
# together and ``UV_PYTHON_INSTALL_DIR`` was never set. ``bash -n`` accepts that and so did two substring checks.
SH_EXPORT = {
    "UV_NO_CONFIG": "1", "UV_NO_ENV_FILE": "1", "UV_CACHE_DIR": "$UV_CACHE", "UV_PYTHON_INSTALL_DIR": "$PY_INSTALL",
    "UV_PYTHON_CACHE_DIR": "$SCRATCH/pyc", "UV_PYTHON_BIN_DIR": "$UV_HOME/home/pybin", "UV_PYTHON_INSTALL_BIN": "0",
    "UV_PYTHON_INSTALL_REGISTRY": "0", "UV_PYTHON_NO_REGISTRY": "1", "UV_PYTHON_PREFERENCE": "only-managed",
    "UV_PYTHON_DOWNLOADS": "manual", "UV_PYTHON_DOWNLOADS_JSON_URL": "$DOWNLOADS_JSON",
    "UV_TOOL_DIR": "$UV_HOME/home/tools", "UV_TOOL_BIN_DIR": "$UV_HOME/home/tool-bin",
    "UV_CREDENTIALS_DIR": "$UV_HOME/home/credentials", "UV_NO_PROGRESS": "1", "NO_COLOR": "1",
    "TMPDIR": "$SCRATCH/tmp/",
}


def _sh_export_statement(text: str = SH) -> str:
    """The stage-0 ``export UV_NO_CONFIG=1 ...`` statement with its line continuations joined."""
    lines = text.splitlines()
    start = next(n for n, line in enumerate(lines) if line.strip().startswith("export UV_NO_CONFIG=1 "))
    statement = []
    for line in lines[start:]:
        statement.append(line.strip())
        if not line.endswith("\\"):
            break
    return " ".join(part[:-1] if part.endswith("\\") else part for part in statement)


def _sh_export_assignments(text: str = SH) -> dict[str, str]:
    """Each word of the export, split by POSIX shell quoting rules, as ``name -> unexpanded value``."""
    words = shlex.split(_sh_export_statement(text), posix=True)
    assert words[0] == "export"
    assignments: dict[str, str] = {}
    for word in words[1:]:
        name, sep, value = word.partition("=")
        assert sep and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name), word
        assert name not in assignments, f"{name} is assigned twice"
        assignments[name] = value
    return assignments


def test_the_macos_stage_zero_exports_each_uv_setting_as_its_own_assignment():
    """Portable (no shell needed): every exported setting is a separate word with exactly its own value."""
    assignments = _sh_export_assignments()
    assert assignments == SH_EXPORT
    for name, value in assignments.items():
        assert not any(f"{other}=" in value for other in SH_EXPORT), (name, value)


def _working_bash():
    """A bash that actually runs (Git for Windows' own first: the first ``bash`` on Windows' PATH can be the WSL relay
    stub). Same search as test_release_packaging's helper."""
    candidates = []
    git_exe = shutil.which("git")
    if git_exe:
        install = Path(git_exe).resolve().parent.parent
        candidates += [install / "bin" / "bash.exe", install / "usr" / "bin" / "bash.exe"]
    candidates.append(shutil.which("bash"))
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            try:
                if subprocess.run([str(candidate), "-c", "exit 0"], capture_output=True, timeout=30).returncode == 0:
                    return str(candidate)
            except (OSError, subprocess.TimeoutExpired):
                continue
    return None


def test_the_macos_stage_zero_export_reaches_a_child_process_with_each_value_intact():
    """Bash itself evaluates the published export statement in isolation (no stage 0, no uv, nothing downloaded), with
    fixture places containing spaces, and a child bash reports what it received. Inherited ``UV_*`` are removed first,
    as stage 0 does, so a missing assignment cannot be filled in from outside."""
    bash = _working_bash()
    if bash is None:
        pytest.skip("no working bash on this machine")
    fixture = {"UV_CACHE": "/app folder/env/cache/uv", "PY_INSTALL": "/app folder/env/python",
               "SCRATCH": "/app folder/env/uv/t/m 1", "UV_HOME": "/app folder/env/uv",
               "DOWNLOADS_JSON": "/app folder/env/uv/t/m 1/downloads.json"}
    setup = "".join(f"{name}={shlex.quote(value)}\n" for name, value in fixture.items())
    names = " ".join(SH_EXPORT)
    report = ('for n in ' + names + '; do if [ -n "${!n+set}" ]; then printf "%s=%s\\n" "$n" "${!n}"; '
              'else printf "%s\\n" "$n"; fi; done')
    script = f"{setup}{_sh_export_statement()}\nexec \"$BASH\" -c {shlex.quote(report)}\n"
    env = {name: value for name, value in os.environ.items()
           if not name.startswith("UV_") and name not in fixture and name not in SH_EXPORT}
    result = subprocess.run([bash, "-c", script], capture_output=True, text=True, env=env, timeout=60)
    assert result.returncode == 0, result.stderr
    received = {}
    for line in result.stdout.splitlines():
        name, sep, value = line.partition("=")
        received[name] = value if sep else None
    expected = {name: re.sub(r"\$([A-Z_]+)", lambda m: fixture[m.group(1)], value) for name, value in SH_EXPORT.items()}
    assert received["UV_CACHE_DIR"] == "/app folder/env/cache/uv"
    assert received["UV_PYTHON_INSTALL_DIR"] == "/app folder/env/python"
    assert received == expected


def test_the_pins_are_unchanged_and_held_equal_by_every_stage_zero():
    """Exact uv 0.13.10, CPython 3.12.15, python-build-standalone 20261009 and every approved size and SHA-256."""
    assert (uv_runner.UV_VERSION, uv_runner.PYTHON_VERSION, uv_runner.PYTHON_BUILD) == ("0.13.10", "3.12.15", "20261009")
    assert (WIN.uv_size, WIN.uv_sha256, WIN.uv_exe_sha256) == (
        15_641_577, "297b3881fe1adfb922becc2c1613202abb41dc83ea5ff43d472aa087ca1f8683",
        "9f9f3631112f847c81b2063637ce01f4dd8d65e8ac2a8f4bb1c121f7effa5c76")
    assert (WIN.python_size, WIN.python_sha256) == (
        46_352_482, "194c8f0d9e0de6f1c4576e5dfa67819a48c764be87608b74b8ad43387a57b93b")
    assert (MAC.uv_size, MAC.uv_sha256, MAC.uv_exe_sha256) == (
        14_700_626, "e419bf07533bdbf48795fc793601c834dd79db57a8c49ce8e25cfe3a8639958d",
        "4ff271e49765b1d8ed72cfbf720401941efccac6b2997ce87bb05ee790312ab3")
    assert (MAC.python_size, MAC.python_sha256) == (
        25_165_569, "83dcb04777c798bd95f3687acf9ae84b09860272ee6bdfb05be8bcf9447f75b8")
    for text in (PS1, CMD):
        assert WIN.uv_sha256 in text.lower() and WIN.uv_exe_sha256 in text.lower() and WIN.python_sha256 in text.lower()
        assert str(WIN.uv_size) in text and str(WIN.python_size) in text and WIN.python_key in text
        assert WIN.python_sys_version in text
    assert f'set "APP_PY_BUILD={BUILD}"' in BAT
    for value in (MAC.uv_sha256, MAC.uv_exe_sha256, MAC.python_sha256, str(MAC.uv_size), str(MAC.python_size),
                  MAC.python_key, MAC.python_minor_key, MAC.python_sys_version):
        assert value in SH, value
    assert f'MANAGED_BUILD="{BUILD}"' in COMMAND


# --------------------------------------------------------------------------- #
# The selected interpreter (files/temp/bootstrap/selected-python.txt, kept where it was)
# --------------------------------------------------------------------------- #
def test_windows_stage_zero_reports_the_interpreter_relative_to_the_app_folder_and_the_launcher_runs_it_from_there():
    managed = str(PureWindowsPath(relative(uv_runner.managed_python(Path("R"), "win32"))))
    assert managed == f"env\\python\\{WIN.python_key}\\python.exe" and managed.isascii()
    write = PS1[PS1.index("function Write-Result"):PS1.index("try {\n    $linked = Get-LinkedPart")]
    assert '[IO.File]::WriteAllText($OutFile, "env\\python\\$PyKey\\python.exe",' in write
    assert '>"%OUTFILE%" echo(env\\python\\%PY_KEY%\\python.exe' in CMD
    assert 'set "PYFILE=files\\temp\\bootstrap\\selected-python.txt"' in BAT
    assert BAT.index('cd /d "%~dp0"') < BAT.index('"%PYCMD%" "%BOOTSTRAP%"')


def test_macos_stage_zero_reports_the_absolute_interpreter_and_the_launcher_runs_exactly_that():
    assert 'REPO="$(cd "$SELF_DIR/../../../.." && pwd -P)" || exit 3' in SH  # absolute, links resolved
    values = _sh_values(SH, "/Users/a/My ACT")
    assert values["PYTHON_BIN"] == "/Users/a/My ACT/" + relative(uv_runner.managed_python(Path("R"), "darwin"))
    assert "printf '%s' \"$PYTHON_BIN\" >\"$OUT_FILE\"" in SH
    assert 'APP_PY_FILE="files/temp/bootstrap/selected-python.txt"' in COMMAND
    assert 'APP_PY="$(cat "$APP_PY_FILE")"' in COMMAND and '"$APP_PY" "$BOOTSTRAP"' in COMMAND


# --------------------------------------------------------------------------- #
# A linked tooling folder: refused before anything is created, run or written through it
# --------------------------------------------------------------------------- #
def _link(link: Path, target: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        import _winapi

        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def _tree(folder: Path) -> list:
    return sorted((p.relative_to(folder).as_posix(), p.stat().st_size if p.is_file() else -1) for p in folder.rglob("*"))


@pytest.mark.parametrize("linked", ["env", "env/uv", "env/uv/t", "env/uv/home", "env/python", "env/cache",
                                    "env/cache/uv", "env/cache/mirror"])
def test_a_uv_operation_refuses_a_linked_tooling_folder_and_changes_nothing_through_it(tmp_path, linked):
    root, foreign = tmp_path / "ACT", tmp_path / "someone else's"
    foreign.mkdir()
    (foreign / "sentinel.bin").write_bytes(b"not the app's")
    before = _tree(foreign)
    _link(root.joinpath(*linked.split("/")), foreign)
    try:
        assert uv_runner.tooling_problem(root)
        with pytest.raises(uv_runner.TargetRefused):
            with uv_runner.Operation(root):
                pytest.fail("a uv call would have run")
        assert _tree(foreign) == before, "something was created through the link"
    finally:
        link = root.joinpath(*linked.split("/"))
        link.rmdir() if sys.platform == "win32" else link.unlink()


def test_without_a_link_an_operation_makes_and_removes_only_its_own_scratch(tmp_path):
    root = tmp_path / "ACT"
    assert uv_runner.tooling_problem(root) == ""
    with uv_runner.Operation(root) as operation:
        assert operation.path.parent == root / "env" / "uv" / "t" and operation.tmp.is_dir()
    assert list((root / "env" / "uv" / "t").iterdir()) == []
    assert sorted(p.relative_to(root).as_posix() for p in root.rglob("*")) == ["env", "env/uv", "env/uv/t"]


def test_the_pinned_uv_reached_through_a_linked_env_uv_is_not_this_copys(tmp_path):
    root, foreign = tmp_path / "ACT", tmp_path / "foreign uv"
    foreign.mkdir()
    (foreign / "uv.exe").write_bytes(b"x")
    _link(root / "env" / "uv", foreign)
    try:
        assert "is missing" in uv_runner.uv_problem(root, "win32")
    finally:
        (root / "env" / "uv").rmdir() if sys.platform == "win32" else (root / "env" / "uv").unlink()


# --------------------------------------------------------------------------- #
# The developer passthrough (P03-A's --engine) aims only at the copy's own place, reached through no link
# --------------------------------------------------------------------------- #
@pytest.fixture
def developer(monkeypatch):
    started = []

    class _Operation:
        def __init__(self, root):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(uv_runner, "uv_problem", lambda root, platform=None: "")
    monkeypatch.setattr(uv_runner, "Operation", _Operation)
    monkeypatch.setattr(uv_runner, "environment", lambda root, operation, **kw: {})
    monkeypatch.setattr(uv_runner, "run", lambda command, env, **kw: started.append((list(command), dict(env))) or 0)
    return started


@pytest.fixture
def copy(tmp_path):
    root = tmp_path / "ACT"
    for project in ("env", "env/projects/kokoro", "env/projects/omnivoice"):
        folder = root.joinpath(*project.split("/"))
        folder.mkdir(parents=True)
        for name in env_paths.PROJECT_FILES:
            shutil.copyfile(REPO.joinpath(*project.split("/"), name), folder / name)
    return root


@pytest.mark.parametrize("engine, linked", [("", "env/.venv"), ("kokoro", "env/.venv-engines"),  # v0.9.0 P03-C
                                            ("omnivoice", "env/.venv-engines/omnivoice")])
def test_the_developer_passthrough_refuses_an_environment_reached_through_a_link(developer, copy, tmp_path, capsys,
                                                                                 engine, linked):
    foreign = tmp_path / "someone else's environment"
    foreign.mkdir()
    (foreign / "sentinel.bin").write_bytes(b"x")
    _link(copy.joinpath(*linked.split("/")), foreign)
    argv = ["uv"] + (["--engine", engine] if engine else []) + ["--", "sync"]
    try:
        assert uv_runner._main(argv, root=copy) == 2
        assert developer == [] and "Refused" in capsys.readouterr().out
        assert _tree(foreign) == [("sentinel.bin", 1)]
    finally:
        link = copy.joinpath(*linked.split("/"))
        link.rmdir() if sys.platform == "win32" else link.unlink()


@pytest.mark.parametrize("engine", ["", "kokoro", "omnivoice"])
def test_the_developer_passthrough_aims_at_the_copy_s_own_place_with_its_own_project(developer, copy, engine):
    argv = ["uv"] + (["--engine", engine] if engine else []) + ["--", "tree"]
    assert uv_runner._main(argv, root=copy) == 0
    [(command, env)] = developer
    project = env_paths.engine_project(copy, engine) if engine else env_paths.base_project(copy)
    target = env_paths.engine_env(copy, engine) if engine else env_paths.base_env(copy)
    assert command[1:] == ["tree"] and env == {"UV_PROJECT": str(project), "UV_PROJECT_ENVIRONMENT": str(target)}


@pytest.mark.parametrize("action", [["uv", "--engine", "{key}", "--", "tree"], ["check-lock", "--engine", "{key}"]])
@pytest.mark.parametrize("key", ["nope", "base", "qwen3"])
def test_the_developer_passthrough_names_an_unknown_engine_without_a_traceback(developer, copy, capsys, action, key):
    # v0.9.0 P03-D: an unknown key, the base (no project of its own under env/projects) or a retired engine.
    argv = [part.format(key=key) for part in action]
    assert uv_runner._main(argv, root=copy) == 2
    assert developer == []
    assert f"--engine {key!r} is not an engine with its own project here" in capsys.readouterr().out


def test_the_developer_passthrough_refuses_a_project_without_its_lock(developer, copy, capsys):
    (copy / "env" / "projects" / "kokoro" / "uv.lock").unlink()
    assert uv_runner._main(["uv", "--engine", "kokoro", "--", "tree"], root=copy) == 2
    assert developer == []


# --------------------------------------------------------------------------- #
# Ignored, never packaged; the dependency projects stay tracked and shipped
# --------------------------------------------------------------------------- #
def test_the_generated_tooling_is_ignored_folder_by_folder_and_the_projects_are_not():
    ignored = ["env/python/x", "env/uv/uv.exe", "env/uv/t/0a1b2c3d/tmp/x", "env/uv/home/tools/x",
               "env/cache/uv/CACHEDIR.TAG", f"env/cache/mirror/{BUILD}/{WIN.python_archive}"]
    for path in ignored:
        assert subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO).returncode == 0, path
    for path in (*release.PROJECT_FILES, "env/new-file.toml"):
        assert subprocess.run(["git", "check-ignore", "-q", path], cwd=REPO).returncode == 1, path
    tracked = subprocess.run(["git", "ls-files", "env"], cwd=REPO, capture_output=True, text=True, check=True)
    assert sorted(tracked.stdout.split()) == sorted(release.PROJECT_FILES)


#: The named pre-move commit the legacy packager still builds: HEAD carries the relocated layout once the P04-B/C candidate is
#: committed, which that packager refuses by design (the release packaging tests read the same commit).
LEGACY_COMMIT = "45785a38661a8aa65850e0bee8791a8693667c7e"


@pytest.mark.parametrize("os_name", ["Windows", "MacOS"])
def test_a_release_carries_the_six_projects_and_no_generated_tool(os_name):
    selection = release.select(REPO, LEGACY_COMMIT, [os_name])
    names = [member.name for member in selection.members[os_name]]
    under_env = sorted(name for name in names if name.startswith("env/"))
    assert under_env == sorted(release.PROJECT_FILES)
    for name in names:
        assert not name.startswith(tuple(f"{place}/" for place in env_paths.GENERATED_TOOLING)), name
        assert not re.search(r"(^|/)runtime-data/", name), name
