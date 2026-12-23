@echo off
REM ============================================================================
REM  Audiobook Creation Tool  -  Windows setup and launcher
REM
REM  Double-click this file. The FIRST time it runs it installs everything
REM  (a private Python environment + audio libraries + ffmpeg) using a small
REM  setup window. EVERY time after that it just opens the app instantly with
REM  no console window. All the real work lives in:
REM      src\act\runtime\bootstrap\__main__.py
REM
REM  This file deliberately knows nothing about Python versions, ssl or Tk.
REM  Deciding whether the environment is healthy is bootstrap's job; all this
REM  does is ask, then either launch or hand control back for a repair.
REM ============================================================================

setlocal EnableExtensions
cd /d "%~dp0"

set "BOOTSTRAP=src\act\runtime\bootstrap\__main__.py"
set "REPAIR="
REM The app's own Python: exactly the pinned build's folder (keep in step with
REM src\act\runtime\env\uv.py and env_paths.py; a test holds them together).
REM v0.9.0 P03-B: the app's tools live in env\ (env\python, env\uv, env\cache).
set "APP_PY_HOME=env\python\cpython-3.12.15-windows-x86_64-none"
set "APP_PY=%APP_PY_HOME%\python.exe"
set "APP_PY_BUILD=20261009"

REM ---------------------------------------------------------------------------
REM  Fast path: the environment is already set up.
REM
REM  This used to be "if pythonw.exe exists, start it and quit", which cannot
REM  tell a working environment from a wrecked one. An environment whose Python
REM  no longer runs, that lost ssl, or that sits on an incompatible version
REM  still has the file - so the launcher happily started something that could
REM  not work, and every recovery path bootstrap already owned was unreachable.
REM
REM  So ask bootstrap first. It answers in about 150ms with an exit code:
REM      0 = healthy enough to launch      3 = this environment needs rebuilding
REM  The check runs on python.exe because cmd waits for a console program.
REM
REM  The launch runs on a console python.exe too. It used to run on pythonw.exe
REM  so that no console stayed open, but Windows Smart App Control refuses that
REM  unsigned launcher (WinError 4551) while python.exe runs. --launch-only therefore
REM  hands itself to a hidden-console process and returns at once (see
REM  hand_off_launch_only in bootstrap.py), so this window closes right away and
REM  the app starts with no console, as before. It exits non-zero only when that
REM  hidden process could not even be started, and then says so below.
REM
REM  Both steps run on the app's OWN Python (the one stage 0 below installs and
REM  proves), never on env\.venv's interpreter: bootstrap runs that one only after
REM  its record shows this copy of the app made that very folder and the
REM  interpreter is still the file this copy's uv put there (v0.9.0 P02-B-R1 and
REM  P02-B-R2). It is found at its exact pinned folder, never by a wildcard that
REM  could pick another patch release, and only after cmd has checked that no
REM  folder on the way to it, and neither it nor its uv BUILD stamp, is a link
REM  (cmd shows a link's attributes with an "l"); the stamp must name the pinned
REM  build. A link means somebody else's folder: the app says so and changes
REM  nothing. Without that Python, or another build of it: repair, which starts
REM  with stage 0. No PowerShell runs on this path.
REM
REM  v0.9.0 P03-C: the app's environment is env\.venv (it was .venv at the top
REM  of the app's folder before; that one, if still there, is never looked at).
REM ---------------------------------------------------------------------------
if not exist "env\.venv\Scripts\python.exe" goto firstrun

call :linkedpart "env" "env\python" "%APP_PY_HOME%" "%APP_PY%" "%APP_PY_HOME%\BUILD"
if defined LINKED goto linkedrefusal
if not exist "%APP_PY%" goto needsrepair
set "BUILD="
if exist "%APP_PY_HOME%\BUILD" set /p BUILD=<"%APP_PY_HOME%\BUILD"
if not "%BUILD%"=="%APP_PY_BUILD%" goto needsrepair
"%APP_PY%" "%BOOTSTRAP%" --venv-check >nul 2>nul
if errorlevel 1 goto needsrepair

"%APP_PY%" "%BOOTSTRAP%" --launch-only
set "LRC=%errorlevel%"
if "%LRC%"=="0" exit /b 0
REM 3 = bootstrap asked for an environment repair after all (only seen when it ran here, not handed off).
if "%LRC%"=="3" goto needsrepair

:launchfailed
echo.
echo The app could not be started ^(exit code %LRC%^).
echo See the log under files\runtime-data\logs\ for details.
echo.
pause
exit /b 1

:linkedrefusal
REM v0.9.0 P02-B-R2: never run the app's Python, nor let stage 0 write, through a link.
echo.
echo One of the app's own folders or files is a link to somewhere else:
echo     %LINKED%
echo The app uses and changes nothing through it, so it was not started and
echo nothing was changed. Extract this version of the app into a new, empty
echo folder and start it from there.
echo.
pause
exit /b 1

:needsrepair
REM Any non-zero answer means repair - including the interpreter failing to
REM start at all, which is precisely the case bootstrap cannot report from
REM inside. The repair must run on a different interpreter: Windows locks a
REM running python.exe, so a venv can never replace itself.
set "REPAIR=1"
echo ============================================================
echo   Audiobook Creation Tool - repairing the app environment
echo ============================================================
echo.
echo The app's Python environment needs to be rebuilt.
echo Your settings and your audiobooks are not touched.
echo This can take a few minutes.
echo.
goto findpython

:firstrun
echo ============================================================
echo   Audiobook Creation Tool - first-time setup
echo ============================================================
echo.

REM ---------------------------------------------------------------------------
REM  First run, or an environment repair: we need a proven Python outside the venv.
REM  Stage 0 (src\act\runtime\stage0\bootstrap_host.ps1) uses the app's OWN pinned uv and
REM  Python in env\uv and env\python, proved by RUNNING it (the pinned build with
REM  ssl, venv and Tk), or - only after asking - downloads the pinned, hash-verified
REM  uv and standalone Python archive into that folder and lets uv install the
REM  Python from it. Nothing is installed on the computer: no installer, no
REM  administrator rights, no PATH change. It writes the interpreter's path, relative
REM  to this folder, to a file; exit 2 means the user said No, 3 means it could not
REM  be done.
REM ---------------------------------------------------------------------------
:findpython
REM v0.9.0 P02-B-R2: stage 0 (either one) writes the app's own uv and Python, its
REM downloads, its scratch and cache folders and the file naming the interpreter
REM in these places, and this file deletes that file first: none may be a link.
call :linkedpart "files" "files\temp" "files\temp\bootstrap" "files\temp\bootstrap\selected-python.txt" "env" "env\cache" "env\cache\uv" "env\cache\mirror" "env\cache\mirror\%APP_PY_BUILD%" "env\uv" "env\uv\uv.exe" "env\uv\t" "env\uv\home" "env\python" "%APP_PY_HOME%" "%APP_PY%"
if defined LINKED goto linkedrefusal
echo Preparing the app's own Python (kept inside this folder)...
set "PYCMD="
set "PYFILE=files\temp\bootstrap\selected-python.txt"
if not exist "files\temp\bootstrap" mkdir "files\temp\bootstrap"
if exist "%PYFILE%" del /q "%PYFILE%"
REM Windows PowerShell 5.1 must load its own modules: a PowerShell 7 module path inherited from the window this file
REM was started in stops some of them loading (Get-FileHash, found 2026-10-31). Without the variable, 5.1 uses its
REM defaults. Local to this file (setlocal above).
set "PSModulePath="
powershell -NoProfile -ExecutionPolicy Bypass -File "src\act\runtime\stage0\bootstrap_host.ps1" -OutFile "%PYFILE%"
set "HOSTRC=%errorlevel%"
if "%HOSTRC%"=="2" (
    echo.
    echo Setup cancelled. Python was not installed and nothing was changed.
    echo Run this file again whenever you are ready to set the app up.
    echo.
    pause
    exit /b 0
)
if "%HOSTRC%"=="0" if exist "%PYFILE%" for /f "usebackq delims=" %%P in ("%PYFILE%") do set "PYCMD=%%P"

REM PowerShell itself could not run (for example, scripts are blocked by an IT
REM policy): do the same with Windows' own curl.exe, certutil and tar.exe
REM (src\act\runtime\stage0\bootstrap_host_fallback.cmd; owner decision D-6). Never a
REM Python that merely happens to be on this computer.
if defined PYCMD goto havepython
if "%HOSTRC%"=="3" goto havepython
if "%HOSTRC%"=="0" goto havepython
echo PowerShell could not run here; setting the app up with Windows' own tools instead...
call "src\act\runtime\stage0\bootstrap_host_fallback.cmd" "%PYFILE%"
set "HOSTRC=%errorlevel%"
if "%HOSTRC%"=="2" (
    echo.
    echo Setup cancelled. Python was not installed and nothing was changed.
    echo Run this file again whenever you are ready to set the app up.
    echo.
    pause
    exit /b 0
)
if "%HOSTRC%"=="0" if exist "%PYFILE%" for /f "usebackq delims=" %%P in ("%PYFILE%") do set "PYCMD=%%P"

:havepython

if not defined PYCMD (
    echo.
    echo The app's own Python could not be set up ^(see the messages above^).
    echo Check the internet connection and run this file again.
    echo.
    pause
    exit /b 1
)

echo Using Python: %PYCMD%
if defined REPAIR goto runrepair

echo Starting setup...
echo.
"%PYCMD%" "%BOOTSTRAP%"
goto finished

:runrepair
REM Environment repair only. This rebuilds the private Python environment and
REM its packages and then launches; it is NOT the full first-run install.
echo Repairing...
echo.
"%PYCMD%" "%BOOTSTRAP%" --repair-venv

:finished
set "RC=%errorlevel%"

REM Exit code 2 means the user closed the setup window without starting it.
REM Declining an optional install is not a failure, so say so plainly and close
REM cleanly rather than showing the error text and holding the window open.
REM Anything else non-zero is still treated as a genuine failure.
REM v0.8.2 Phase 8: the app's own Python, prepared by the step before the setup
REM window, is already in this folder, so "nothing was installed" was not true;
REM and nothing was logged yet, so no log folder is named here.
if "%RC%"=="2" (
    echo.
    echo Setup cancelled. The app and its voices were not installed.
    echo The app's own Python, prepared in the step before, stays in this folder for next time.
    echo Run this file again whenever you are ready to set the app up.
    exit /b 0
)

if not "%RC%"=="0" (
    echo.
    echo Setup did not complete successfully ^(exit code %RC%^).
    echo See the log under files\runtime-data\logs\ for details.
    echo.
    pause
)
exit /b %RC%

:linkedpart
REM Sets LINKED to the first of the given paths that is a link (a junction or a
REM symbolic link, also one that leads nowhere), or clears it. %~a1 lists a
REM link's attributes with an "l"; the leading "-" keeps the empty attributes of
REM a path that does not exist from breaking the comparison.
set "LINKED="
:linkedpart_next
if "%~1"=="" exit /b 0
set "ATTR=-%~a1"
if not "%ATTR:l=%"=="%ATTR%" (
    set "LINKED=%~1"
    exit /b 0
)
shift
goto linkedpart_next
