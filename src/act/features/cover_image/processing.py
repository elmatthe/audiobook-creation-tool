"""Cover Image's work on the images: one resize, and one batch from its first image to its last.

Out of ``panel.py`` in v0.9.0 P06-A. Nothing here builds a window, reads a widget or a Tk variable, or holds an
estimator: :func:`run_batch` is handed the frozen run, the panel's cancel event and one ``post`` callable (the panel's
queue), and says everything through that callable and the run's reporter.

- :func:`resize_for_audiobook` makes one square cover: upright first, then letterboxed or centre-cropped, written in
  the source's own format (HEIC is refused where this machine cannot encode it, never written as a JPEG).
- :func:`run_batch` is the resize worker's whole body. Every mode writes a complete private temporary file beside its
  destination first; Cancel and the publication of each image are ordered by the run's controller, so exactly one of
  them wins; a replacement is read back and checked before its one atomic install; a failure removes only its own
  temporary file. Destinations, staging and publication are :mod:`act.core.output_paths`' and nothing here re-makes them.
- The queue messages a batch posts beside its transcript: :data:`TIMING_MESSAGE` (one finished image's measured
  duration) and :data:`RESULT_MESSAGE` (the settled run).
"""

import contextlib
from pathlib import Path

from PIL import Image, ImageOps  # needs: pip install pillow

from act.core import output_paths
from act.core.cancellation import ConversionCancelled
from act.core.job_reporting import TimingSample
from act.core.jobs import FailureLog, FailureRecord, JobState, RunResult
from act.features.cover_image import plan as cover_plan
from act.media import image_capabilities

# HEIC/HEIF is optional and is *probed*, not assumed (Decision 54A). The shared seam imports pillow-heif once, registers
# its Pillow plugin once, and reports decode and encode capability separately (Decision 3A). It never raises, so a
# machine without the codec still imports this module and still handles JPG/JPEG/PNG exactly as before. Called at
# import rather than lazily, as it was when the panel held this code, so the plugin is registered before the first
# image is opened; the probe is cached, so the modules that open images each asking costs nothing.
image_capabilities.heif_capability()

#: The one stage name this tool reports. An identifier, because that is what the
#: shared event vocabulary accepts.
STAGE_RESIZE = "resize"

#: The estimator's work category. One image is one comparable unit of work; the
#: estimate is thrown away rather than mixed if that ever stops being true.
ETA_CATEGORY = "image"

#: The queue message that hands a settled run back to the main thread. It travels
#: on the panel's existing worker queue beside "log", "progress" and "done"; it is
#: not a second event vocabulary, because the run's *events* go through the shared
#: stream and nothing here duplicates them.
RESULT_MESSAGE = "result"

#: The queue message that carries one finished image's measured duration, on that
#: same queue. See :class:`~act.core.job_reporting.TimingSample` for why timing travels as a message.
TIMING_MESSAGE = "timing"


# ---------- Cancel ordered against publication (v0.8.0 macOS Revision 1) ----------


def _stop_if_cancelled(cancel_event, controller) -> None:
    """Stop this image now if a Cancel was pressed. Raises :class:`ConversionCancelled`.

    The panel's cancel event is set before the controller is told, so a Cancel that has
    been pressed but not yet latched is latched here, by the worker, and acknowledged
    (``checkpoint`` records it). Only a Cancel does this: a Pause is honoured between
    images, never inside one. Saves work only; the authority is
    :func:`_authorized_publication`.
    """
    if not cancel_event.is_set():
        return
    if controller is not None:
        controller.request_cancel()
        controller.checkpoint()          # raises ConversionCancelled, and records the acknowledgement
    raise ConversionCancelled("Cancelled.")


def _acknowledge_pending_cancel(cancel_event, controller) -> bool:
    """True when a Cancel has been pressed or latched, after acknowledging it; False when there is none.

    For a run that failed on an image with a Cancel already in: the failure path used to fall out of the loop
    uncancelled, so a last image that failed while Cancel was latched settled ``COMPLETED_WITH_FAILURES`` and said
    "All done". The Cancel is acknowledged here (``checkpoint`` records it), never skipped, so the run can settle
    ``CANCELLED``. Does not wait and does not take the controller's lock over any work.
    """
    if controller is None:
        return cancel_event.is_set()
    if cancel_event.is_set():
        controller.request_cancel()
    if not controller.snapshot().cancel_requested:
        return False
    try:
        controller.checkpoint()
    except ConversionCancelled:
        pass
    return True


@contextlib.contextmanager
def _authorized_publication(cancel_event, controller):
    """One attempt to make an image final, ordered against Cancel.

    With a controller, ``authorize_commit`` decides under the lock the Cancel latch is
    taken under: Cancel or this publication, exactly one. A grant is recorded, the body
    runs with no lock held, and ``commit_finished`` gives it back however the body
    ends. A refusal acknowledges the Cancel and raises :class:`ConversionCancelled`
    without running the body. Without a controller (a plain, unreported batch) there is
    no latch to be ordered against, so this is a last look at the panel's event.
    """
    if controller is None:
        if cancel_event.is_set():
            raise ConversionCancelled("Cancelled.")
        yield
        return
    if cancel_event.is_set():
        controller.request_cancel()      # pressed, not yet latched: latch it before asking
    if not controller.authorize_commit():
        controller.checkpoint()          # acknowledges the Cancel (raises ConversionCancelled)
        raise ConversionCancelled("Cancelled.")
    try:
        yield
    finally:
        controller.commit_finished()


# ---------- image logic ----------


def resize_for_audiobook(in_path: Path, out_path: Path, size: int, letterbox: bool):
    """
    Always keep full image visible when letterbox=True:
      - Scale so the LONG side == size
      - Paste on a square canvas with bars if needed.
    """
    # Upright first (v0.6.6 Phase 10): a phone photo is stored sideways with an
    # EXIF Orientation tag that every viewer honours, and the save below drops
    # the tag, so the raw pixels came out turned from the photo the user chose.
    # HEIC is already upright here (pillow-heif rotates on decode, tag reset).
    with Image.open(in_path) as opened:
        img = ImageOps.exif_transpose(opened).convert("RGB")
    w, h = img.size

    if letterbox:
        scale = size / max(w, h)
        new_w, new_h = int(round(w * scale)), int(round(h * scale))
        img = img.resize((new_w, new_h), Image.LANCZOS)

        canvas = Image.new("RGB", (size, size), color=(0, 0, 0))
        offset_x = (size - new_w) // 2
        offset_y = (size - new_h) // 2
        canvas.paste(img, (offset_x, offset_y))
        img = canvas
    else:
        scale = size / min(w, h)
        new_w, new_h = int(round(w * scale)), int(round(h * scale))
        img = img.resize((new_w, new_h), Image.LANCZOS)
        left = (new_w - size) // 2
        upper = (new_h - size) // 2
        right = left + size
        lower = upper + size
        img = img.crop((left, upper, right, lower))

    ext = out_path.suffix.lower()
    save_kwargs = {}

    if ext in [".jpg", ".jpeg"]:
        save_kwargs = {"format": "JPEG", "quality": 95}
    elif ext == ".png":
        save_kwargs = {"format": "PNG", "compress_level": 6}
    elif ext in image_capabilities.HEIF_SUFFIXES:
        # Decision 3A: HEIC/HEIF in, HEIC/HEIF out. If this machine cannot
        # encode HEIF the item fails here with a truthful message; it is never
        # quietly written as a .jpg. Under source-side replacement that
        # substitution would silently change an original's format, so the
        # refusal has to happen before anything is written.
        image_capabilities.require_encoder(ext)
        save_kwargs = {"format": "HEIF", "quality": 95}
    else:
        out_path = out_path.with_suffix(".jpg")
        save_kwargs = {"format": "JPEG", "quality": 95}

    img.save(out_path, **save_kwargs)
    return out_path


# ---------- one batch (the resize worker's body) ----------


def run_batch(params: dict, *, cancel_event, post) -> None:
    """Resize every frozen item, cooperatively. **The resize worker's whole body.**

    Touches no widget, no Tk variable and no object the main thread also
    mutates: everything it needs arrived in *params*, and everything it says
    goes out through *post* (the panel's queue) and the run's reporter.
    *cancel_event* is the panel's own processing-cancel event, set by Cancel
    and by closing. **The estimator is deliberately not among its inputs** —
    it measures a duration and sends the number, because an estimator is
    mutable state that belongs to one thread. The job-control keys are all
    optional, so the same body still runs a plain, unreported batch when it
    is handed one.
    """
    files = params["files"]
    size = params["size"]
    letterbox = params["letterbox"]
    mode = params["mode"]
    planner = params["planner"]
    source_planner = params["source_planner"]
    item_ids = params.get("item_ids") or (None,) * len(files)
    destinations = params.get("destinations") or {}
    controller = params.get("controller")
    reporter = params.get("reporter")
    snapshot = params.get("snapshot")
    clock = params.get("clock")
    run_id = params.get("run_id")
    attempt = params.get("attempt", 0)
    timed = clock is not None and run_id is not None
    total = len(files)
    cancelled = False
    replaced = 0
    completed: list = []
    failures: list = []
    # This attempt's inputs, normalised once (v0.8.2 Checkpoint 5): each image's "never one of the inputs" check
    # is one lookup. Before, every image normalised every input again (5,000 images: about 25 million path
    # resolutions over the run). Same inputs (this attempt's files), same key, same refusal. Built at the first
    # image that asks, inside that image's own error handling, so a failure to build it fails images exactly as
    # the one-shot check's failure did; a replacement writes over its own validated source and never asks.
    index: list = []

    def not_an_input(destination: Path) -> None:
        if not index:
            index.append(output_paths.InputIndex(files))
        index[0].assert_not_input(destination)

    for idx, (item_id, in_file) in enumerate(zip(item_ids, files), start=1):
        # The one cooperative boundary, and it sits between images: a pause
        # asked for during a resize or a save is honoured here, not there.
        if controller is not None:
            if cancel_event.is_set():
                controller.request_cancel()
            try:
                controller.checkpoint()
            except ConversionCancelled:
                cancelled = True
                break
        elif cancel_event.is_set():
            cancelled = True
            break

        staged = None
        succeeded = False
        aborted = False
        stop = False
        if reporter is not None and item_id is not None:
            reporter.current_item(item_id, f"Resizing {in_file.name}")
        # The measurement brackets this image's own work and nothing else —
        # planning its destination, writing it, and for a replacement
        # validating and installing it. Time the message then spends waiting
        # in the queue is outside the bracket, so a slow drain can never be
        # mistaken for a slow image.
        started = clock() if timed else None
        try:
            planned_name = in_file.stem + cover_plan.written_suffix(in_file.suffix)
            if mode == cover_plan.ACTION_REPLACE:
                final_out = in_file
            elif mode == cover_plan.ACTION_NUMBERED:
                final_out = source_planner.plan_beside(in_file, name=planned_name)
                not_an_input(final_out)
            elif item_id is not None and item_id in destinations:
                # The destination this run planned before it started, which
                # is also the one a retry of this item will use.
                final_out = destinations[item_id]
                not_an_input(final_out)
                final_out.parent.mkdir(parents=True, exist_ok=True)
            else:
                final_out = planner.plan(planned_name)
                not_an_input(final_out)

            # Every mode writes a complete private sibling first (v0.8.0 macOS
            # Revision 1). Nothing carries its final name until the image is
            # whole, and a replacement's original stays untouched until the
            # one authorized install below.
            # The staging name is short and fixed ("cover"), never the source's stem plus a prefix: a file name that
            # fits the filesystem's 255-byte limit must still have a staging name that does.
            staged = output_paths.temporary_sibling(
                final_out.parent / "cover", suffix=cover_plan.written_suffix(in_file.suffix)
            )

            post(("log", f"\n[{idx}/{total}] Resizing:\n {in_file}\n -> {final_out}\n"))

            # A Cancel that arrived since the checkpoint is not worth a decode.
            # This look only saves work; the authorization below is what decides.
            _stop_if_cancelled(cancel_event, controller)

            written = resize_for_audiobook(in_file, staged, size=size, letterbox=letterbox)

            if mode == cover_plan.ACTION_REPLACE:
                # Validate the finished image before installing it, so a
                # truncated or unreadable write never reaches the original.
                with Image.open(written) as check:
                    check.load()
                    if check.size != (size, size):
                        raise ValueError(
                            f"resized image is {check.size}, expected {(size, size)}"
                        )

            # Cancel or this publication: whichever takes the controller's lock
            # first wins, and both know. Granted, the publication runs with no
            # lock held, so a slow filesystem cannot hold Cancel up, and a Cancel
            # that lost to it leaves the finished image in place (never rolled
            # back) and stops the run at the next checkpoint. Denied, the
            # run stops here and this image is not published.
            with _authorized_publication(cancel_event, controller):
                if mode == cover_plan.ACTION_REPLACE:
                    output_paths.atomic_replace(written, final_out)
                    replaced += 1
                else:
                    output_paths.publish_new(written, final_out)
            staged = None             # ownership transferred by the publication

            post(("log", " ✓ Done\n"))
            succeeded = True
            if item_id is not None:
                completed.append(item_id)

        except ConversionCancelled:
            # Cancel won before this image became final. Remove only this
            # operation's own staging file; the original and every earlier
            # result stay exactly as they are. The image is not a completed
            # item, so it is not reported as one.
            aborted = True
            cancelled = True
            try:
                output_paths.discard_temporary(staged)
            except output_paths.OutputPathError:
                pass
            post(("log", " ✗ Cancelled before this image was saved.\n"))

        except Exception as e:
            # Remove only this operation's own temporary artifact. The
            # original is byte-for-byte untouched, because the replacement
            # boundary was never crossed.
            try:
                output_paths.discard_temporary(staged)
            except output_paths.OutputPathError:
                pass
            reason = getattr(e, "detail", "") if isinstance(e, output_paths.OutputPathError) else ""
            post(("log", f" ✗ Error: {e}\n" + (f"   {reason}\n" if reason else "")))
            trouble = f"{in_file.name} could not be resized."
            detail = f"{type(e).__name__}: {e}" + (f" ({reason})" if reason else "")
            if snapshot is not None and item_id is not None:
                failures.append(FailureRecord(
                    item_id=item_id, stage=STAGE_RESIZE,
                    display_message=trouble, technical_detail=detail,
                    retryable=True, snapshot_id=snapshot.snapshot_id))
            if reporter is not None and item_id is not None:
                reporter.failure(trouble, detail, item_id=item_id,
                                 stage=STAGE_RESIZE)
            # A Cancel that was already in when this image failed still ends the run cancelled, and starts nothing more.
            if _acknowledge_pending_cancel(cancel_event, controller):
                cancelled = True
                stop = True

        finally:
            # Read once, first, so nothing this block does is counted as
            # work. A unit that did not honestly complete is not history and
            # sends nothing at all.
            ended = clock() if timed else None
            if succeeded and started is not None:
                post((TIMING_MESSAGE, TimingSample(
                    run_id=run_id, attempt=attempt, category=ETA_CATEGORY,
                    duration=float(ended) - float(started))))
            if aborted:
                pass                  # an image that was never saved is not progress
            elif reporter is None:
                post(("progress", (idx, total)))
            else:
                reporter.progress(idx, total, item_id=item_id, stage=STAGE_RESIZE)

        if aborted or stop:
            break

    # Truthful about a partial batch: anything already installed stays
    # installed, and cancellation never rolls a completed replacement back.
    tail = ""
    if mode == cover_plan.ACTION_REPLACE:
        tail = (f"{replaced} of {total} original(s) replaced; "
                "any not reached are unchanged.\n")

    if snapshot is not None:
        log = FailureLog(snapshot_id=snapshot.snapshot_id, records=tuple(failures))
        settled = RunResult.settle(snapshot, log, completed_ids=tuple(completed),
                                   cancelled=cancelled)
        if controller is not None:
            if cancelled:
                final = controller.finish_cancelled()
            elif settled.state is JobState.COMPLETED_WITH_FAILURES:
                final = controller.complete_with_failures()
            else:
                final = controller.succeed()
            if reporter is not None:
                if cancelled:
                    reporter.cancelled(final)
                else:
                    reporter.completed(final)
        post((RESULT_MESSAGE, settled))

    if cancelled:
        post(("done", "\nCancelled. " + tail))
    else:
        post(("done", "\nAll done. " + tail))
