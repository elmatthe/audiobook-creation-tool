"""Stage 1 of start-up: the launch fast path, first-run setup, the base environment and its repair.

Run as ``src/act/runtime/bootstrap/__main__.py`` by the root launchers (after stage 0, ``act.runtime.stage0``, has proved
the app's own Python and uv). Standard library only (plus Tk): it runs before the base environment exists. v0.9.0 P05-B
split the former single ``bootstrap.py`` into these modules; each imports only the ones listed before it:

* ``common`` -- this copy's places (tests relocate an installation by replacing them here), the platform, the Python
  range, the setup log and the process's exit statuses.
* ``ownership`` -- the base environment's ownership record: whether ``env/.venv`` is this copy's, and may be run or
  replaced.
* ``processes`` -- setup's child processes: hidden or contained runs, the uv runner, and the first-run window's stop.
* ``dialogs`` -- the small Tk windows outside the first-run wizard: the download question, the repair and warning windows.
* ``base_env`` -- the base environment: receipts and import proofs, the uv sync, health, the interpreter it is built on,
  the install-folder depth rule.
* ``optional_engines`` -- the optional voice engines as start-up sees them: the wizard's choices, its setup workers, and
  the Kokoro engine's proof and offline self-heal at launch.
* ``ffmpeg_repair`` -- the app's own FFmpeg, at setup and at launch.
* ``repair`` -- replacing the base environment: the recorded transaction, interrupted-repair recovery, ``repair_venv``.
* ``launch`` -- ``--venv-check``, ``--launch-only`` (with its hidden-console hand-off) and starting the app's window.
* ``first_run`` -- first-run setup: the install sequence (headless or under the window) and the window itself.
* ``cli`` -- ``main``: arguments and routes.

Every cross-module reference is written ``module.name``, so each name a test replaces has exactly one owner.
"""
