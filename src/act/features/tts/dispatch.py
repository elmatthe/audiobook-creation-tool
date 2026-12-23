"""The TTS Audiobook's engine dispatch: which engine converts one item, and the one call into it (v0.9.0 P06-F).

Out of ``panel.py``, moved unchanged. **Nothing here imports Tk, ``act.ui`` or the panel**, and none of these functions
takes the panel: they take the item, the run's frozen parameters, the queue the panel's pump drains and the cancel predicate,
which is the whole of what a worker is allowed to hold. Each one calls an existing engine entry point, unchanged.

- :func:`convert_item` is where engine *selection* ends: the frozen backend decides, Edge splits by how the file was added (a
  directly added file takes the rich chapter/pause engine, a folder-derived one the chunked batch worker), Kokoro and OmniVoice
  take the same call whatever the provenance, and a backend that is not a registered engine is refused, never answered by Edge.
- :func:`convert_with_edge_engine`, :func:`convert_with_kokoro` and :func:`convert_with_omnivoice` are where engine-specific
  synthesis *begins*; the two local engines share :func:`_convert_with_local_engine` (one PDF-to-text seam and publication).
  Every one publishes through :mod:`act.features.tts.publication`, so a failed attempt leaves nothing at its destination and
  never touches what is there.

Dispatch is not provisioning: nothing here installs, repairs or acquires an engine, asks for consent or falls back to another
voice. A voice that cannot run is stopped before a run starts (the panel's readiness check and the preparation worker's second
look) and again by the worker, which asks the registry once more before any engine module is imported.

**None of them checkpoints.** Pause is a boundary between source files; asking for one inside a chapter, a synthesis chunk, a
network call or a PDF extraction would mean suspending an indivisible operation, which this design does not do.
"""

from __future__ import annotations

from pathlib import Path

from act.core import work_area
from act.features.tts import plan as run_plan
from act.features.tts import publication
from act.features.tts.audio import ffmpeg_watch
from act.features.tts.edge.epub2tts_edge import DEFAULT_TRIM_SILENCE_DB
from act.runtime import engine_policy


def convert_item(item, params, log_q, log, cancel_check) -> tuple[str, str | None]:
    """Convert one item with the run's frozen engine. Returns ``("success", None)`` or the folder route's own ending.

    The one place the engines differ -- three calls deep in one shared dispatch, not three pipelines. The folder route reports
    its own non-success status and message (a file it stopped for a Cancel had started: "stopped", not "skipped", as the
    caller words it); every other route raises what it raises (``ConversionCancelled``, or the failure that settles this one
    item, never the run).
    """
    backend = params["backend"]
    if backend == "kokoro":
        convert_with_kokoro(item, params, log_q, log, cancel_check)
    elif backend == "omnivoice":
        convert_with_omnivoice(item, params, log_q, log, cancel_check)
    elif backend != "edge":
        # Never a silent fall-through to Edge: a frozen backend that is not a registered engine (a removed engine's,
        # v0.9.0 P01-C/P01-D) is refused here too, after the run's own refusal before any item.
        raise engine_policy.EngineNotOffered(backend, engine_policy.not_offered_message(backend))
    elif item["direct"]:
        convert_with_edge_engine(item, params, log_q, cancel_check)
    else:
        from act.features.tts.edge import batch_convert

        status, _path, message = batch_convert.convert_single_pdf(
            item["source"], params["run_directory"], params["speaker"],
            params["rate"], log, None, cancel_check,
            item["destination"], bitrate=params["bitrate"], overwrite=params["overwrite"],
            **run_plan.speech_prep_kwargs(params),
        )
        if status != "success":
            return status, ("stopped" if status == "cancelled" else message)
    return "success", None


def convert_with_edge_engine(item, params, log_q, cancel_check) -> None:
    """One directly added file through ``run_conversion_job``, unchanged.

    The engine names its own artifact — ``<stem> (<speaker>).mp3`` — and places it
    in whatever directory it is handed. It is therefore handed a private scratch
    directory, so that engine-private name is never published: the finished file
    is published onto the ``<stem>-<label>.mp3`` destination the shared planner
    reserved for this occurrence (v0.7.0 P02B), through :mod:`act.features.tts.publication`, so
    the name appears only complete and the run's frozen ``overwrite`` is enforced
    (v0.7.1). The planned name is what keeps two directly
    added files with the same stem from writing the same name: the one queue can
    now hold both, where the retired single-file mode could only ever hold one.

    ``progress_callback`` is deliberately not supplied. The run has one progress
    model now — the shared job status view, counting completed *source files* — and
    a second stream counting paragraphs into the same bar would contradict it. Which
    file is being converted is reported instead, as a current-item event.
    """
    from act.features.tts.edge import runner

    pause_kw = dict(params["pause_kw"])
    skip = {"trim_tts_padding", "trim_silence_db"}
    destination = item["destination"]
    publication.refuse_existing(destination, params["overwrite"])  # before hours of synthesis it could never publish
    # A private folder of the TTS work area (v0.7.2): listed with its owner, so a killed program's is removed by a later run.
    # Its removal never fails the item: once the file is published, a scanner holding the scratch copy only delays it.
    with work_area.conversion_folder("direct") as stage:
        produced = runner.run_conversion_job(
            str(item["source"]),
            output_dir=str(stage),
            speaker=params["speaker"],
            audio_format="mp3",
            mp3_bitrate=params["bitrate"],
            cover=None,
            overwrite=params["overwrite"],
            trim_tts_padding=pause_kw.get("trim_tts_padding", True),
            trim_silence_db=pause_kw.get(
                "trim_silence_db", float(DEFAULT_TRIM_SILENCE_DB)),
            cancel_check=cancel_check,
            progress_callback=None,
            **{k: v for k, v in pause_kw.items() if k not in skip},
            **run_plan.speech_prep_kwargs(params),
        )
        publication.publish_file(produced, destination, overwrite=params["overwrite"], cancel_check=cancel_check)


def _convert_with_local_engine(item, params, log, synthesize, cancel_check=None) -> None:
    """What the local engines share: their one PDF-to-text seam, and publication.

    Each engine writes one MP3 to the path it is given, and would truncate or replace whatever is there. It is given a
    private scratch path instead, and the finished file reaches the planned destination through :mod:`act.features.tts.publication`,
    under the run's frozen ``overwrite``: never over an existing file unless the person ticked the box for this run, and
    nothing at all at the destination from a failed or cancelled attempt. Checked first as well, so a doomed conversion
    never loads a model.

    ``synthesize(text_path, output_path)`` calls the engine. A PDF is extracted to a temporary ``.txt`` first, exactly as
    before; a TXT is handed over as it stands.
    """
    source = item["source"]
    destination = item["destination"]
    overwrite = params.get("overwrite", False)
    publication.refuse_existing(destination, overwrite)
    # The engine's own encode WAV goes here too (work_area.current_folder), so nothing of this file lies loose in the temp folder.
    with work_area.conversion_folder("local") as scratch:
        output = str(Path(scratch) / "output.mp3")
        if source.suffix.lower() == ".txt":
            synthesize(str(source), output)
        else:
            from act.features.tts.pdf_extractor import pdf_to_txt

            text_path = str(Path(scratch) / f"{source.stem}.txt")
            pdf_to_txt(str(source), text_path)
            synthesize(text_path, output)
        publication.publish_file(output, destination, overwrite=overwrite, cancel_check=cancel_check)
    log(f"Saved: {destination}")


def convert_with_kokoro(item, params, log_q, log, cancel_check) -> None:
    """One file through ``kokoro_file_to_mp3``, unchanged.

    A PDF is extracted to a temporary ``.txt`` first, exactly as before; a TXT is
    handed over as it stands. The import stays inside the function so loading the
    local model stack is still deferred to the first Kokoro conversion.
    """
    from act.features.tts.engines.kokoro import kokoro_file_to_mp3

    # No fine-grained callback, for the same reason as the Edge path: one run has
    # one progress model, and it counts completed source files.
    progress = None

    def synthesize(text_path: str, output: str) -> None:
        kokoro_file_to_mp3(
            text_path,
            output,
            voice_id=params["voice_id"],
            speed=params["kokoro_speed"],
            end_silence_ms=params["end_pause"],
            chunk_pause_ms=params["paragraph_pause"],
            log=log,
            cancel_check=cancel_check,
            progress_callback=progress,
            # The run's own "MP3 bitrate" choice. Until the Phase 12 audio audit
            # only the Edge direct path read it, so the local engines silently
            # produced whatever ffmpeg defaulted to.
            bitrate=params["bitrate"],
            **run_plan.speech_prep_kwargs(params),
        )

    # The engine's one encode goes through pydub, so under this control a Cancel kills it within one look (v0.7.2).
    with ffmpeg_watch.controlled(cancel_check):
        _convert_with_local_engine(item, params, log, synthesize, cancel_check)


def convert_with_omnivoice(item, params, log_q, log, cancel_check) -> None:
    """One file through ``omnivoice_file_to_mp3``, the OmniVoice engine's own entry point (v0.8.0).

    The same shape as :func:`convert_with_kokoro`: a PDF takes the one shared extractor, a TXT is handed over as it stands,
    pauses come from the run's frozen voice preset, the run's frozen speech-preparation snapshot is passed on (the engine
    prepares the text once), and each finished chunk refreshes the current-item message. The import stays inside the
    function so a machine without OmniVoice never loads it to open this panel.
    """
    from act.features.tts.engines.omnivoice.synth import omnivoice_file_to_mp3

    source = item["source"]
    publisher = params.get("publisher")

    def progress(done: int, total: int) -> None:
        if publisher is not None:
            publisher.current_item(item["item_id"], f"Converting {source.name} — chunk {done}/{total}")

    def synthesize(text_path: str, output: str) -> None:
        omnivoice_file_to_mp3(
            text_path,
            output,
            voice_id=params["voice_id"],
            end_silence_ms=params["end_pause"],
            chunk_pause_ms=params["paragraph_pause"],
            log=log,
            cancel_check=cancel_check,
            progress_callback=progress,
            bitrate=params["bitrate"],
            **run_plan.speech_prep_kwargs(params),
        )

    _convert_with_local_engine(item, params, log, synthesize, cancel_check)
