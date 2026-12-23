"""Permanent 10-second voice previews (v0.6.7; the 20 registered voices since v0.9.0 P09-E). Dev-only: never shipped, never
imported by the app.

Publication. Owner ruling Q8 (``md-instructions/Decisions.md``, 2026-10-19) made a preview publishable only for a voice
whose output rights were confirmed. The **owner's decision of 2026-10-20 supersedes that for preview audio**: short
generated previews of all 28 registered voices are authorized (``OWNER_DECISION``). It is a publication decision, not a
third-party legal finding, and it covers generated preview audio only -- never a reference recording or transcript.
A per-voice record (``files/voice-previews/previews.json``) is the single source: a voice is *authorized* (license
evidence or the owner decision), a preview is *generated* (a validated WAV with its SHA-256) or *pending* (authorized, not
yet generated, with the exact reason), and only a voice the owner withdraws is *blocked*. This tool validates every
preview it finds, regenerates the folder's README from the manifest, and states plainly how many of them exist.

    python files/dev-tools/voice_previews.py status              # counts, and why each missing preview is missing
    python files/dev-tools/voice_previews.py check               # validate manifest + files + README (exit 1 on a problem)
    python files/dev-tools/voice_previews.py sync                # list exactly the registry's voices; migrate the old block
    python files/dev-tools/voice_previews.py sync-labels         # metadata only: copy registry labels/order; never touches audio
    python files/dev-tools/voice_previews.py generate [VOICE_ID ...]   # make previews for authorized voices that lack one
    python files/dev-tools/voice_previews.py readme              # rewrite the folder README from the manifest

Previews are made through the PRODUCTION engine entry points (Kokoro and OmniVoice file-to-MP3 and the Edge folder route's
own request), with the pauses set to zero and the encode replaced by a lossless 16-bit WAV, so a preview is what
the app would say, not a different path. A voice's engine is never substituted.

v0.9.0 P01-C: the eight Qwen3-TTS previews (two preset voices, six clones) left the collection with that engine, and with
them everything only a Qwen3-TTS clone preview had: the provisional-transcript mode, seed takes, the speech read-back, the
removal of a leftover of the reference recording, and the clone generation profile. The owner's decisions are kept as they
were made.

v0.9.0 P01-D: the six Chatterbox Turbo previews left the collection with that engine (14 voices now: Edge and Kokoro), and
with them its clone publication basis and the per-voice availability check only it answered (a missing model or reference
recording kept a voice pending).

v0.9.0 P09-E: the owner authorized the six OmniVoice previews (``OMNIVOICE_DECISION``, a decision of its own: the 2026-10-20
one and its listening review cover other voices and are kept as they were made). Such a preview is made by the installed
engine from the voice's own approved recording, as a conversion is, and its record says what made it. Nothing is
installed, repaired or downloaded for it: a voice the app calls unavailable stays pending. The README's links are relative.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parents[2]
TOOLS_DIR = Path(__file__).resolve().parent
SCRIPTS = ROOT / "src"
PREVIEW_DIR = ROOT / "files" / "voice-previews"
MANIFEST = PREVIEW_DIR / "previews.json"
README = PREVIEW_DIR / "README.md"
#: What turns a relative link to a WAV into a link to its bytes. GitHub resolves a README's relative link on the branch, tag or
#: commit the page is read from, and ``?raw=true`` answers with the raw file instead of the file's page; it serves a raw file as a
#: download, so a click saves the WAV. (Until v0.9.0 P09-E the links named one commit, which predates the OmniVoice previews.)
RAW_QUERY = "?raw=true"

SAMPLE_TEXT = ("Welcome. This is a short sample of my voice, reading a calm passage at an even pace, "
               "so that you can decide whether it suits the story you want to hear, today or tomorrow.")
SAMPLE_RATE = 24000
MIN_SECONDS, MAX_SECONDS = 8.0, 13.0  # "about 10 seconds": one sentence read by every voice, so natural pace sets the length
EDGE_SILENCE_MS = 120  # leading/trailing silence is trimmed to this
SILENCE_DB = -50.0
PEAK_LIMIT = 0.999
MIN_RMS_DB = -45.0
#: A preview must begin from near-silence: loud sound in the first few milliseconds means the clip starts mid-sound, i.e. the first
#: word is cut or a cloned voice's output opens with a leftover of its reference recording.
ONSET_DB = -50.0
ONSET_MS = 10
#: Fields only a Qwen3-TTS clone preview recorded (removed in v0.9.0 P01-C). No preview in the collection may carry one now.
CLONE_ONLY_FIELDS = ("generation_profile", "transcript", "seed_take", "leading_fragment_trimmed_ms", "read_back_checked")

SCHEMA = 2  # 1 = the 2026-10-19 rights gate (17 voices blocked); 2 = the owner's 2026-10-20 publication decision

#: ``confirmed`` = a license a reader can check; ``owner_authorized`` = the owner's publication decision, with no
#: license review behind it; ``unresolved`` = withdrawn (or never decided): nothing is generated or published.
RIGHTS_CONFIRMED, RIGHTS_OWNER, RIGHTS_UNRESOLVED = "confirmed", "owner_authorized", "unresolved"
AUTHORIZED = (RIGHTS_CONFIRMED, RIGHTS_OWNER)
PREVIEW_GENERATED, PREVIEW_BLOCKED, PREVIEW_PENDING = "generated", "blocked", "pending"

OWNER_DECISION_DATE = "2026-10-20"
#: The voices the owner's decision named that are still registered (the registered roster then, minus the 11 already cleared by
#: license review; it also named the six Qwen3-TTS clones, removed in v0.9.0 P01-C, and the six Chatterbox Turbo voices,
#: removed in P01-D). A voice added to the registry later is NOT in this set, so it starts blocked until someone decides.
OWNER_AUTHORIZED_VOICES = frozenset({
    "en-US-SteffanNeural", "en-US-AndrewNeural", "en-US-AriaNeural", "en-US-AvaNeural", "en-US-JennyNeural"})
#: The owner's decision as it was made (it is recorded verbatim in ``previews.json``; it named 28 voices then).
OWNER_DECISION = {
    "date": OWNER_DECISION_DATE,
    "decided_by": "owner",
    "decision": "Short generated preview audio for all 28 registered ACT voices may be published in files/voice-previews/.",
    "supersedes": "The 2026-10-19 Q5/Q8 restriction on preview audio for the Edge, Chatterbox and Qwen3 clone voices "
                  "(kept as history in md-instructions/Decisions.md).",
    "scope": "Generated preview audio only.",
    "not_covered": ["private reference transcripts", "the reference recordings", "any untracked or private asset",
                    "any voice that is not one of the 28 registered voices"],
    "verification": "An owner publication decision. This project did not independently verify any third-party license "
                    "or service terms for the Edge, Chatterbox or Qwen3 clone voices, and makes no claim about them.",
    "separate_gates": ["A Qwen3 clone preview is only generated from an owner-approved transcript bound to its reference "
                       "recording's SHA-256.",
                       "Qwen3 production-clone qualification (S5) is unchanged by this decision."]}
#: The owner's listening review of the published files (a separate act from the publication decision above), as it was made.
OWNER_LISTENING = {
    "date": "2026-10-20",
    "result": "The owner listened to all 28 published previews and approved their audio quality. The six Qwen3 clones "
              "passed at temperature 0.70 and sub-talker temperature 0.80; no further experiments are planned.",
    "not_covered": "It does not approve any reference transcript for production use."}
#: The owner's decision about the six OmniVoice previews (v0.9.0 P09-E), made and recorded separately from the one above.
OMNIVOICE_DECISION_DATE = "2026-12-23"
OMNIVOICE_VOICE_IDS = ("omnivoice-female-1", "omnivoice-female-2", "omnivoice-male-1", "omnivoice-male-2",
                       "omnivoice-male-3", "omnivoice-male-4")
OMNIVOICE_AUTHORIZED_VOICES = frozenset(OMNIVOICE_VOICE_IDS)
OMNIVOICE_DECISION = {
    "date": OMNIVOICE_DECISION_DATE,
    "decided_by": "owner",
    "decision": "One short generated preview of each of the six OmniVoice voices may be made and published in "
                "files/voice-previews/.",
    "voices": list(OMNIVOICE_VOICE_IDS),
    "supersedes": "The earlier deferral of the six OmniVoice previews, and nothing else.",
    "scope": "Generated preview audio only.",
    "not_covered": ["the reference recordings", "the reference transcripts", "any untracked or private asset",
                    "approval of the audio quality of these six files",
                    "any voice that is not one of these six"],
    "verification": "An owner publication decision. This project states the licences of the model and of its audio "
                    "tokenizer but did not independently review what they mean for generated audio, and makes no claim "
                    "about it."}
#: Which owner decision authorizes a voice, by the date its record must carry.
OWNER_DECISION_DATES = {**{voice_id: OWNER_DECISION_DATE for voice_id in OWNER_AUTHORIZED_VOICES},
                        **{voice_id: OMNIVOICE_DECISION_DATE for voice_id in OMNIVOICE_VOICE_IDS}}
#: Stated after the owner's 2026-10-20 listening review, so it is never read as covering files made later.
LISTENING_SCOPE_NOTE = ("That review covers the previews that existed then. It does not cover the six OmniVoice previews, "
                        "which were made in v0.9.0; no listening review of those six is recorded.")
#: Stated in the README after the decision, so the dated records above are not read as describing today's collection.
RETIRED_NOTE = ("The eight Qwen3-TTS previews (the two preset voices and the six clones) and the six Chatterbox Turbo "
                "previews were removed with those engines in v0.9.0; the owner's decision above and their listening review "
                "are kept as they were made.")

KOKORO_REVISION = "f3ff3571791e39611d31c381e3a41a3af07b4987"
KOKORO_BASIS = (
    "Local Kokoro-82M engine. The pinned model card declares license: apache-2.0 for the weights and says the model was "
    "trained on permissive / non-copyrighted audio (audio licensed Apache or MIT, synthetic audio from closed TTS models "
    "of large providers, and CC BY audio it credits); that provenance is the model author's claim, not something this "
    "project has audited. ACT supplies no reference recording to a preset voice, and the Apache-2.0 license places no "
    "restriction on the audio the weights produce.")
KOKORO_EVIDENCE = [{
    "what": "Kokoro-82M model card at the pinned revision (front matter: license: apache-2.0; Training Details)",
    "url": f"https://huggingface.co/hexgrad/Kokoro-82M/resolve/{KOKORO_REVISION}/README.md",
    "sha256": "91dcabced89db6f109b8786642f50402d3ee87450e8189589b6f85520e7f4d78"}]
EDGE_BASIS = ("Microsoft's online Edge Read Aloud service, reached over the network. Publishing the short generated "
              "preview is authorized by the owner's decision of 2026-10-20. Microsoft's service terms have not been "
              "independently reviewed by this project, and this record makes no claim about them.")
OMNIVOICE_BASIS = (
    "Local OmniVoice engine; each voice is conditioned on its own approved reference recording. The model card licenses the "
    "weights CC-BY-NC (non-commercial, no version given) and the audio tokenizer has the Boson Higgs Audio 2 Community "
    "License. Publishing the short generated preview is authorized by the owner's decision of 2026-12-23. This project has "
    "not independently reviewed what those licences mean for generated audio, and this record makes no claim about it.")
#: What the record of an OmniVoice preview must also say: what made it, from which approved recording, and which committed
#: application code. (No Edge or Kokoro record carries these; those previews were made before the tool recorded them.)
OMNIVOICE_PROVENANCE_FIELDS = ("bytes", "engine", "reference_sha256", "application_commit")
GENERIC_PENDING = "Publication is authorized; the preview has not been generated yet."


class PreviewError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# Manifest
# --------------------------------------------------------------------------- #
#: The engines whose voices the collection covers: every registered one since v0.9.0 P09-E. (Until then the six OmniVoice voices,
#: registered since v0.8.0, waited for an owner authorization of their own and were display-only "To Be Added" rows.)
PREVIEW_BACKENDS = ("edge", "kokoro", "omnivoice")


def registry_voices() -> list:
    """The registry's voices that the preview collection covers, in registry order."""
    sys.path.insert(0, str(SCRIPTS))
    from act.features.tts import voices as voice_registry

    return [entry for entry in voice_registry.VOICES if entry.backend in PREVIEW_BACKENDS]


def availability_for(backend: str) -> str:
    """The README's Availability cell: every registered engine is offered on both platforms (``act.runtime.engine_policy``,
    one roster since v0.9.0 P01-E); anything else is refused, never given a cell."""
    sys.path.insert(0, str(SCRIPTS))
    from act.runtime import engine_policy

    engine_policy.require_offered(backend)
    return "MacOS + Windows"


def rights_for(entry) -> dict:
    """The publication record a registry voice starts with.

    ``confirmed`` only where a license a reader can check is recorded; ``owner_authorized`` only for a voice one of the
    owner's decisions names; anything else starts ``unresolved`` (blocked) until someone decides.
    """
    reviewed = {"confirmed_on": "2026-10-19", "confirmed_by": "license review (Claude Code); the owner may withdraw it"}
    if entry.backend == "kokoro":
        return {"status": RIGHTS_CONFIRMED, "basis": KOKORO_BASIS, "evidence": KOKORO_EVIDENCE, **reviewed}
    if entry.voice_id in OWNER_AUTHORIZED_VOICES:  # Edge only (and Chatterbox Turbo until v0.9.0 P01-D)
        return {"status": RIGHTS_OWNER, "basis": EDGE_BASIS, "evidence": [], "authorized_on": OWNER_DECISION_DATE,
                "authorized_by": "owner (md-instructions/Decisions.md, 2026-10-20)"}
    if entry.backend == "omnivoice" and entry.voice_id in OMNIVOICE_AUTHORIZED_VOICES:
        return {"status": RIGHTS_OWNER, "basis": OMNIVOICE_BASIS, "evidence": [], "authorized_on": OMNIVOICE_DECISION_DATE,
                "authorized_by": f"owner (md-instructions/Decisions.md, {OMNIVOICE_DECISION_DATE})"}
    return {"status": RIGHTS_UNRESOLVED, "basis": "No publication decision is recorded for this voice, so no preview is "
            "generated or published until the owner decides.", "evidence": []}


def pending_reason_for(entry) -> str:
    """The standing, machine-independent reason an authorized voice has no preview yet."""
    return GENERIC_PENDING


def new_entry(entry) -> dict:
    rights = rights_for(entry)
    preview = ({"status": PREVIEW_PENDING, "file": None, "pending_reason": pending_reason_for(entry)}
               if rights["status"] in AUTHORIZED else {"status": PREVIEW_BLOCKED, "file": None})
    return {"voice_id": entry.voice_id, "label": entry.display_label, "backend": entry.backend, "rights": rights,
            "preview": preview}


def load_manifest() -> dict:
    if not MANIFEST.is_file():
        return {"schema": SCHEMA, "owner_decision": OWNER_DECISION, "omnivoice_decision": OMNIVOICE_DECISION,
                "sample_text": SAMPLE_TEXT, "voices": []}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def write_atomic(path: Path, text: str) -> None:
    """Replace ``path`` with ``text`` in one step, so a failed write can never leave a truncated record."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)  # a failed write leaves the old file in place and no stray temporary
        raise


def save_manifest(data: dict) -> None:
    clean = {k: v for k, v in data.items() if not k.startswith("_")}  # run-time notes such as _failures are not data
    write_atomic(MANIFEST, json.dumps(clean, indent=2, ensure_ascii=False) + "\n")


def write_readme(data: dict) -> None:
    write_atomic(README, render_readme(data))


def sync(data: dict) -> dict:
    """Make the manifest list exactly the registry's voices, in registry order, keeping what is already recorded.

    A voice already authorized here and in the tool gets the tool's current basis text. A **schema-1** record that is
    ``unresolved`` was blocked by the 2026-10-19 rule, not withdrawn: if the owner's decision now authorizes it, it is
    migrated once to ``owner_authorized`` / ``pending``. From schema 2 on, ``unresolved`` means the owner withdrew it, and a
    sync never re-authorizes it.
    """
    old_schema = int(data.get("schema", 1))
    by_id = {v["voice_id"]: v for v in data.get("voices", [])}
    voices = []
    for entry in registry_voices():
        record = by_id.get(entry.voice_id) or new_entry(entry)
        record["label"], record["backend"] = entry.display_label, entry.backend
        fresh = rights_for(entry)
        if record["rights"]["status"] == RIGHTS_UNRESOLVED and old_schema < SCHEMA and fresh["status"] in AUTHORIZED:
            record["rights"], record["preview"] = fresh, {"status": PREVIEW_PENDING, "file": None,
                                                          "pending_reason": pending_reason_for(entry)}
        elif record["rights"]["status"] in AUTHORIZED and record["rights"]["status"] == fresh["status"]:
            record["rights"] = {**record["rights"], "basis": fresh["basis"], "evidence": fresh["evidence"]}
        if record["preview"]["status"] == PREVIEW_PENDING:
            record["preview"]["pending_reason"] = pending_reason_for(entry)
        voices.append(record)
    data["voices"], data["sample_text"], data["schema"], data["owner_decision"] = voices, SAMPLE_TEXT, SCHEMA, OWNER_DECISION
    data["omnivoice_decision"] = OMNIVOICE_DECISION
    return data


#: The only per-voice field a metadata-only label sync may change. Everything else -- the file, its SHA-256, durations,
#: dates, rights -- is history of how the audio was made and stays byte-for-byte.
LABEL_SYNC_FIELDS = frozenset({"label"})


def sync_labels(data: dict, voices: list | None = None) -> dict:
    """v0.7.0 P02A: carry cosmetic registry edits (display labels, row order) into the manifest. Nothing else.

    It cannot make audio: it reads no WAV, calls no engine and downloads nothing. It refuses -- leaving ``data``
    untouched -- when the registry and the manifest disagree about *which* voices exist or which engine a voice belongs
    to, because that is not a cosmetic edit (use ``sync`` and ``generate`` for a roster change). The result is
    checked by ``label_sync_problems`` before it is returned, so a change outside the label/order contract can never
    be written. Returns a new dict; the README is then re-rendered from it.
    """
    voices = registry_voices() if voices is None else list(voices)
    records = {r["voice_id"]: r for r in data.get("voices", [])}
    wanted = [entry.voice_id for entry in voices]
    if sorted(records) != sorted(wanted) or len(records) != len(data.get("voices", [])):
        raise PreviewError("the registry and the manifest list different voices; a label sync only renames and reorders "
                           "(run sync for a roster change)")
    for entry in voices:
        if records[entry.voice_id]["backend"] != entry.backend:
            raise PreviewError(f"{entry.voice_id}: the manifest records it as {records[entry.voice_id]['backend']!r} but the "
                               f"registry as {entry.backend!r}; that is an identity change, not a label edit")
    synced = json.loads(json.dumps(data))  # a deep copy: the caller's dict is never half-updated
    copies = {r["voice_id"]: r for r in synced["voices"]}
    synced["voices"] = [{**copies[e.voice_id], "label": e.display_label} for e in voices]
    problems = label_sync_problems(data, synced)
    if problems:
        raise PreviewError("refusing a label sync that would change more than labels and order: " + "; ".join(problems))
    return synced


def label_sync_problems(before: dict, after: dict) -> list[str]:
    """Every difference between two manifests other than per-voice labels and the order of the voices."""
    problems = [f"top-level field {key!r} changed" for key in sorted(set(before) | set(after))
                if key != "voices" and before.get(key) != after.get(key)]
    old = {r["voice_id"]: r for r in before.get("voices", [])}
    new = {r["voice_id"]: r for r in after.get("voices", [])}
    if sorted(old) != sorted(new) or len(new) != len(after.get("voices", [])):
        problems.append("the set of voices changed")
    for vid in sorted(set(old) & set(new)):
        changed = sorted(k for k in set(old[vid]) | set(new[vid])
                         if k not in LABEL_SYNC_FIELDS and old[vid].get(k) != new[vid].get(k))
        if changed:
            problems.append(f"{vid}: {', '.join(changed)} changed")
    return problems


# --------------------------------------------------------------------------- #
# Audio checks and trimming
# --------------------------------------------------------------------------- #
def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def trim_edges(audio: np.ndarray, rate: int, keep_ms: int = EDGE_SILENCE_MS, threshold_db: float = SILENCE_DB) -> np.ndarray:
    """Trim leading/trailing silence down to ``keep_ms`` each side. Never touches the speech itself."""
    amplitude = np.abs(audio)
    limit = 10 ** (threshold_db / 20)
    loud = np.flatnonzero(amplitude > limit)
    if loud.size == 0:
        return audio
    keep = int(rate * keep_ms / 1000)
    start, end = max(0, loud[0] - keep), min(audio.size, loud[-1] + 1 + keep)
    return audio[start:end]


def audio_problems(path: Path) -> list[str]:
    """Everything wrong with one preview file, as sentences. ``[]`` means it is a valid preview."""
    try:
        info = sf.info(str(path))
        data, rate = sf.read(str(path), dtype="float32")
    except Exception as exc:  # noqa: BLE001
        return [f"unreadable audio ({exc})"]
    problems = []
    if info.format != "WAV" or info.subtype != "PCM_16":
        problems.append(f"must be a 16-bit PCM WAV (found {info.format}/{info.subtype})")
    if rate != SAMPLE_RATE:
        problems.append(f"sample rate {rate} is not {SAMPLE_RATE}")
    if data.ndim != 1:
        problems.append("must be mono")
        return problems
    seconds = data.size / rate
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        problems.append(f"duration {seconds:.1f} s is outside {MIN_SECONDS:.0f}-{MAX_SECONDS:.0f} s")
    if not np.isfinite(data).all():
        problems.append("contains non-finite samples")
    elif float(np.max(np.abs(data))) > PEAK_LIMIT:
        problems.append("clips (peak at full scale)")
    rms_db = 20 * np.log10(max(float(np.sqrt(np.mean(np.square(data)))), 1e-9))
    if rms_db < MIN_RMS_DB:
        problems.append(f"is nearly silent (RMS {rms_db:.0f} dBFS)")
    head = data[:max(1, int(rate * ONSET_MS / 1000))]
    onset_db = 20 * np.log10(max(float(np.sqrt(np.mean(np.square(head)))), 1e-9))
    if onset_db > ONSET_DB:
        problems.append(f"begins mid-sound ({onset_db:.0f} dBFS in the first {ONSET_MS} ms): the first word is cut or a leftover "
                        "of the reference opens the clip")
    return problems


# --------------------------------------------------------------------------- #
# Validation of the whole folder
# --------------------------------------------------------------------------- #
def omnivoice_reference_sha256(voice_id: str) -> str | None:
    """The approved recording the application binds this OmniVoice voice to, or ``None`` for an id it does not have."""
    sys.path.insert(0, str(SCRIPTS))
    from act.features.tts.engines.omnivoice import runtime as ov

    return {voice.voice_id: voice.reference_sha256 for voice in ov.OMNIVOICE_VOICES}.get(voice_id)


def provenance_problems(record: dict) -> list[str]:
    """What the record of a generated OmniVoice preview does not say about its making, or says of another voice."""
    vid, preview = record["voice_id"], record["preview"]
    missing = [field for field in OMNIVOICE_PROVENANCE_FIELDS if not preview.get(field)]
    problems = [f"{vid}: a generated OmniVoice preview must record {', '.join(missing)}"] if missing else []
    if preview.get("reference_sha256") and preview["reference_sha256"] != omnivoice_reference_sha256(vid):
        problems.append(f"{vid}: made from another voice's reference recording, not from the one registered for it")
    return problems


def manifest_problems(data: dict) -> list[str]:
    """Every way the manifest contradicts itself or the owner's rights rule, judged from the manifest alone."""
    problems: list[str] = []
    if data.get("owner_decision") != OWNER_DECISION:  # the README states it, so a damaged one must stop the README
        problems.append("the manifest does not carry the owner's publication decision as the tool states it (run sync)")
    if data.get("omnivoice_decision") != OMNIVOICE_DECISION:
        problems.append("the manifest does not carry the owner's OmniVoice decision as the tool states it (run sync)")
    ids = [v["voice_id"] for v in data.get("voices", [])]
    if len(set(ids)) != len(ids):
        problems.append("a voice id appears twice")
    for record in data.get("voices", []):
        vid, rights, preview = record["voice_id"], record["rights"], record["preview"]
        if rights["status"] not in (*AUTHORIZED, RIGHTS_UNRESOLVED):
            problems.append(f"{vid}: unknown rights status {rights['status']!r}")
        if preview["status"] not in (PREVIEW_GENERATED, PREVIEW_PENDING, PREVIEW_BLOCKED):
            problems.append(f"{vid}: unknown preview status {preview['status']!r}")
        if not rights.get("basis"):
            problems.append(f"{vid}: no recorded basis for its rights status")
        if rights["status"] == RIGHTS_CONFIRMED and not rights.get("evidence"):
            problems.append(f"{vid}: rights are marked confirmed with no evidence")
        if rights["status"] == RIGHTS_OWNER:
            if vid not in OWNER_DECISION_DATES:
                problems.append(f"{vid}: marked owner-authorized but the owner's decision does not name this voice")
            if rights.get("authorized_on") != OWNER_DECISION_DATES.get(vid) or not rights.get("authorized_by"):
                problems.append(f"{vid}: an owner authorization must record its date and who gave it")
        if rights["status"] == RIGHTS_CONFIRMED and record["backend"] == "omnivoice":
            problems.append(f"{vid}: an OmniVoice preview is authorized only by the owner's decision, not by a licence review")
        if rights["status"] == RIGHTS_UNRESOLVED and preview["status"] != PREVIEW_BLOCKED:
            problems.append(f"{vid}: rights are unresolved but the preview is {preview['status']!r}, not blocked")
        if rights["status"] in AUTHORIZED and preview["status"] == PREVIEW_BLOCKED:
            problems.append(f"{vid}: publication is authorized, so the preview is pending or generated, never blocked")
        if preview["status"] == PREVIEW_BLOCKED and preview.get("file"):
            problems.append(f"{vid}: a blocked voice must have no preview file")
        if preview["status"] == PREVIEW_PENDING:
            if preview.get("file") or preview.get("sha256"):
                problems.append(f"{vid}: a pending voice must have no preview file")
            if not preview.get("pending_reason"):
                problems.append(f"{vid}: a pending preview must say exactly why it is not generated yet")
        if preview["status"] == PREVIEW_GENERATED:
            if rights["status"] not in AUTHORIZED:
                problems.append(f"{vid}: a preview exists for a voice whose publication is not authorized")
            if not preview.get("file") or not preview.get("sha256"):
                problems.append(f"{vid}: a generated preview must name its file and SHA-256")
            if record["backend"] == "omnivoice":
                problems.extend(provenance_problems(record))
        clone_fields = [field for field in CLONE_ONLY_FIELDS if field in preview]
        if clone_fields:
            problems.append(f"{vid}: records {', '.join(clone_fields)}, which only a Qwen3-TTS clone preview had (that engine "
                            "was removed in v0.9.0)")
    return problems


def check(data: dict | None = None, preview_dir: Path = PREVIEW_DIR) -> list[str]:
    """Every problem with the manifest, the files and the README. ``[]`` means the folder is consistent."""
    data = load_manifest() if data is None else data
    registry = registry_voices()
    ids = [v["voice_id"] for v in data.get("voices", [])]
    problems = manifest_problems(data)
    if ids != [e.voice_id for e in registry]:
        problems.append("the manifest does not list exactly the registry's voices in registry order (run sync)")
    labels = {v["voice_id"]: v.get("label") for v in data.get("voices", [])}
    stale = [e.voice_id for e in registry if e.voice_id in labels and labels[e.voice_id] != e.display_label]
    if stale:
        problems.append(f"the manifest's labels differ from the registry's for {', '.join(stale)} (run sync-labels)")
    engines = {e.voice_id: e.backend for e in registry}
    problems.extend(f"{v['voice_id']}: recorded as {v.get('backend')!r}, but the registry has it as {engines[v['voice_id']]!r}"
                    for v in data.get("voices", []) if engines.get(v["voice_id"], v.get("backend")) != v.get("backend"))
    if data.get("sample_text") != SAMPLE_TEXT:
        problems.append("the manifest's sample text differs from the tool's")
    if data.get("schema") != SCHEMA:
        problems.append(f"the manifest is schema {data.get('schema')!r}, not {SCHEMA} (run sync to migrate it)")
    wanted_files = set()
    for record in data.get("voices", []):
        vid, preview = record["voice_id"], record["preview"]
        if preview["status"] in (PREVIEW_BLOCKED, PREVIEW_PENDING) and (preview_dir / f"{vid}.wav").exists():
            problems.append(f"{vid}: a {preview['status']} voice must have no preview file")
        if preview["status"] == PREVIEW_GENERATED:
            path = preview_dir / (preview.get("file") or "")
            wanted_files.add(path.name)
            if not preview.get("file") or not path.is_file():
                problems.append(f"{vid}: the preview file is missing")
                continue
            if sha256_file(path) != preview.get("sha256"):
                problems.append(f"{vid}: the preview file does not match its recorded SHA-256")
            if preview.get("bytes") and preview["bytes"] != path.stat().st_size:
                problems.append(f"{vid}: the preview file's size differs from the recorded one")
            problems.extend(f"{vid}: {p}" for p in audio_problems(path))
    stray = sorted(p.name for p in preview_dir.glob("*") if p.suffix.lower() in (".wav", ".mp3", ".flac", ".ogg")
                   and p.name not in wanted_files)
    if stray:
        problems.append(f"files in the folder that the manifest does not list: {', '.join(stray)}")
    if not manifest_problems(data) and README.is_file() and preview_dir == PREVIEW_DIR \
            and README.read_text(encoding="utf-8") != render_readme(data):
        problems.append("README.md is out of date with the manifest (run readme)")
    return problems


def is_available(record: dict) -> bool:
    """A preview counts as available only when publication is authorized AND a generated file is recorded for it."""
    return (record["rights"]["status"] in AUTHORIZED and record["preview"]["status"] == PREVIEW_GENERATED
            and bool(record["preview"].get("file")))


def counts(data: dict) -> dict:
    """Available / pending / blocked, derived from rights and preview together so a status can never over-claim."""
    voices = data["voices"]
    generated = sum(is_available(v) for v in voices)
    pending = sum(v["rights"]["status"] in AUTHORIZED and v["preview"]["status"] == PREVIEW_PENDING for v in voices)
    return {"total": len(voices), "generated": generated, "pending": pending, "blocked": len(voices) - generated - pending}


def tokenizer_attribution() -> str:
    """The attribution the audio tokenizer's licence asks for in documentation, in the application's own words for it."""
    sys.path.insert(0, str(SCRIPTS))
    from act.features.tts.engines.omnivoice import runtime as ov

    return ov.TOKENIZER_ATTRIBUTION


def render_readme(data: dict) -> str:
    problems = manifest_problems(data)
    if problems:  # never publish, or claim completeness for, a manifest that contradicts the rights rule
        raise PreviewError("the manifest is inconsistent, so no README is written: " + "; ".join(problems[:3]))
    c = counts(data)
    complete = c["generated"] == c["total"]
    decision, omnivoice = data["owner_decision"], data["omnivoice_decision"]
    lines = [
        "# Voice previews", "",
        "Short (about 10 second) samples of the voices in the Audiobook Creation Tool, all reading the same sentence so "
        "they can be compared.", "",
        f"> **{c['generated']} of {c['total']} previews are available.** "
        + ("" if complete else f"The other {c['total'] - c['generated']} are **pending generation**"
           + (f" and {c['blocked']} are **withdrawn**" if c["blocked"] else "")
           + ": publication is authorized, but the audio cannot be made yet (see \"Pending previews\"). "
           "This folder is not a complete set until every row is available."), "",
        f"The sentence: *{data['sample_text']}*", "",
        "Each link below is the raw WAV. GitHub serves raw files as downloads, so a click saves the file and your audio player opens it. "
        "Publishing a sample is not an approval of its audio quality"
        + ("; the owner's separate listening review is recorded under \"Owner listening review\"." if complete else "."), "",
        "| Voice | Engine | Preview (raw WAV) | Availability |", "|---|---|---|---|"]
    for v in data["voices"]:
        preview = v["preview"]
        link = f"[{preview['file']}]({preview['file']}{RAW_QUERY})" if is_available(v) else \
            ("pending generation" if preview["status"] == PREVIEW_PENDING else "withdrawn")
        # Availability is platform only (the owner's presentation).
        lines.append(f"| {v['label']} | {v['backend']} | {link} | {availability_for(v['backend'])} |")
    lines += [
        "", "## Publication decision", "",
        f"On {decision['date']} the owner decided: {decision['decision']} This supersedes the earlier restriction: "
        f"{decision['supersedes']}", "",
        f"- **Scope:** {decision['scope']} Not covered: {', '.join(decision['not_covered'])}.",
        f"- **What this is:** {decision['verification']}",
        "- **Kokoro voices** are generated by a local model whose license is Apache-2.0 (the evidence is recorded per voice "
        "in `previews.json`).",
        *(f"- **Separate gate:** {gate}" for gate in decision["separate_gates"]), "", RETIRED_NOTE, "",
        "## Publication decision for the OmniVoice voices", "",
        f"On {omnivoice['date']} the owner decided: {omnivoice['decision']} This supersedes: {omnivoice['supersedes']}", "",
        f"- **Scope:** {omnivoice['scope']} Not covered: {', '.join(omnivoice['not_covered'])}.",
        f"- **What this is:** {omnivoice['verification']}",
        "- **Licences:** OmniVoice's model weights are CC-BY-NC, **NON-COMMERCIAL** use only; its audio tokenizer has the "
        "Boson Higgs Audio 2 Community License, which also forbids using its outputs to improve another large language model.",
        f"- {tokenizer_attribution()}", ""]
    if complete:
        lines += ["## Owner listening review", "",
                  f"On {OWNER_LISTENING['date']}: {OWNER_LISTENING['result']} {OWNER_LISTENING['not_covered']}", "",
                  LISTENING_SCOPE_NOTE, ""]
    pending = [v for v in data["voices"] if v["preview"]["status"] == PREVIEW_PENDING and v["rights"]["status"] in AUTHORIZED]
    if pending:
        lines += ["## Pending previews", ""]
        lines += [f"- **{v['label']}**: {v['preview']['pending_reason']}" for v in pending]
        lines.append("")
    lines += [
        "## How they are made", "",
        "Each preview is produced by the app's own engine for that voice (not a separate path), with leading and trailing "
        f"silence trimmed to {EDGE_SILENCE_MS} ms, saved as 24 kHz mono 16-bit WAV, and checked for length "
        f"({MIN_SECONDS:.0f}-{MAX_SECONDS:.0f} s), clipping and silence. The Edge previews are a snapshot of Microsoft's "
        "online service on the date recorded in `previews.json`. The OmniVoice previews were made by the installed engine, "
        "each from its voice's own reference recording. That file records every voice's publication basis, each preview's "
        "SHA-256, duration and date, and for OmniVoice the engine, model revision and application commit. Regenerate or "
        "validate with "
        "`python files/dev-tools/voice_previews.py generate | check | status`.", "",
        "These files live in the repository only. They are not part of the release archives, and no preview is rendered "
        "for the voices the maintainer excluded from the app.", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# Generation through the production engines
# --------------------------------------------------------------------------- #
def synthesize(entry, text_path: Path, out_wav: Path) -> dict | None:
    """Run the app's own entry point for this voice, capturing PCM instead of encoding an MP3.

    Returns what the record must say about the making of an OmniVoice preview; ``None`` for the other engines."""
    sys.path.insert(0, str(SCRIPTS))
    if entry.backend not in PREVIEW_BACKENDS:
        raise PreviewError(f"{entry.voice_id}: no preview path exists for backend {entry.backend!r}")
    if entry.backend not in {e.backend for e in registry_voices() if e.voice_id == entry.voice_id}:
        raise PreviewError(f"{entry.voice_id}: not registered with the engine {entry.backend!r}, so nothing was made")
    if entry.backend == "kokoro":
        from act.features.tts.engines import kokoro as kokoro_synth

        original = kokoro_synth._export_mp3
        kokoro_synth._export_mp3 = lambda arr, rate, output, bitrate=None: sf.write(
            output, np.asarray(arr, dtype="float32"), rate, subtype="PCM_16")
        try:
            kokoro_synth.kokoro_file_to_mp3(str(text_path), str(out_wav), voice_id=entry.voice_id,
                                            end_silence_ms=0, chunk_pause_ms=0)
        finally:
            kokoro_synth._export_mp3 = original
    elif entry.backend == "edge":
        _synthesize_edge(entry, text_path, out_wav)
    else:
        return _synthesize_omnivoice(entry, text_path, out_wav)
    return None


def application_commit() -> str:
    """The last commit that changed the application (``src/act``), which is what an OmniVoice preview was made with.

    Refused while the application has uncommitted changes: the record would name code that did not make the audio."""
    def git(*args: str) -> str:
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
        if done.returncode != 0:
            raise PreviewError(f"git {args[0]} failed, so the application's commit is unknown: {done.stderr.strip()[:200]}")
        return done.stdout.strip()

    if git("status", "--porcelain", "--untracked-files=all", "--", "src/act"):
        raise PreviewError("src/act has uncommitted changes, so no commit can be named as what made this preview")
    commit = git("log", "-1", "--format=%H", "--", "src/act")
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise PreviewError("no commit of the application was found")
    return commit


def _synthesize_omnivoice(entry, text_path: Path, out_wav: Path) -> dict:
    """One OmniVoice conversion as the app makes it, its assembled 16-bit PCM kept instead of being encoded.

    Everything is the entry point's own: whether the voice is available, the engine's locks, the managed environment, the
    contained worker, the voice's one approved recording and transcript, the seeds and the tail policy. Only two of its
    arguments are given: no pauses, as for every preview, and an ``encoder`` that copies the WAV the app would encode.
    """
    from act.features.tts.engines.omnivoice import runtime as ov
    from act.features.tts.engines.omnivoice import synth as omnivoice_synth

    commit = application_commit()  # before the engine runs: a preview that could not be recorded is not made
    said: list[str] = []

    def keep_pcm(wav: Path, encoded: Path, bitrate, *, work_dir: Path, cancel_check=None) -> None:
        shutil.copyfile(wav, encoded)

    def log(line: str) -> None:
        said.append(str(line))
        print(line)

    omnivoice_synth.omnivoice_file_to_mp3(str(text_path), str(out_wav), voice_id=entry.voice_id, end_silence_ms=0,
                                          chunk_pause_ms=0, log=log, encoder=keep_pcm)
    device = next((m.group(1) for m in (re.search(r"OmniVoice is running on (?:the )?(.+?) \(model ", s) for s in said) if m),
                  None)
    if device is None:
        raise PreviewError(f"{entry.voice_id}: the engine did not say what it ran on, so the preview is not recorded")
    pinned = ov.load_manifest()
    return {"engine": {"omnivoice": pinned["engine"]["omnivoice"], "model": pinned["model"]["repo"],
                       "model_revision": pinned["model"]["revision"],
                       "pipeline_revision": omnivoice_synth.PIPELINE_REVISION, "device": device},
            "reference_sha256": ov.reference_spec(entry.voice_id).wav_sha256, "application_commit": commit}


def _synthesize_edge(entry, text_path: Path, out_wav: Path) -> None:
    """The Edge folder route's own request for this voice: its chunker, its ``synthesize_chunk_mp3`` and the voice's rate.

    Nothing is re-encoded to MP3: the service's MP3 is decoded straight to a WAV. There is no retry, fallback voice or
    other engine here -- a refusal or outage is reported (in ``edge_failures`` wording) and the voice stays pending.
    """
    from act.features.tts.edge import batch_convert, edge_failures

    text = text_path.read_text(encoding="utf-8")
    chunks = batch_convert.split_into_chunks(text)
    if len(chunks) != 1:
        raise PreviewError(f"{entry.voice_id}: the sample text must be a single Edge chunk (found {len(chunks)})")
    mp3 = out_wav.with_suffix(".mp3")
    try:
        batch_convert.synthesize_chunk_mp3(chunks[0], str(mp3), entry.voice_id, entry.timing_preset["rate"])
    except Exception as exc:  # noqa: BLE001
        final = edge_failures.final_error(exc, 1)
        if final is exc:
            raise
        raise final from exc
    audio, rate = sf.read(str(mp3), dtype="float32")
    sf.write(str(out_wav), audio, rate, subtype="PCM_16")


class RollbackError(PreviewError):
    """A publish failed AND could not be undone; the recovery files are kept in the scratch folder."""


def _back_up(path: Path, backup: Path) -> bool:
    """Copy ``path`` to ``backup`` BEFORE anything is changed (so a full disk stops the publish, not its rollback)."""
    if path.is_file():
        shutil.copyfile(path, backup)
        return True
    return False


def _put_back(path: Path, backup: Path, existed: bool) -> None:
    """Restore by renaming: needs no new disk space, unlike writing the old bytes out again."""
    if existed:
        os.replace(backup, path)
    else:
        path.unlink(missing_ok=True)


def publish(record: dict, meta: dict, candidate: Path, target: Path, data: dict, scratch: Path) -> None:
    """Make one validated take the published preview, all-or-nothing.

    The previous audio, manifest and README are first set aside in ``scratch`` (copies for the two documents, a rename
    for the audio); then the new audio is moved in and the manifest and README rewritten atomically. If any step fails,
    everything is put back by renaming, so the folder never holds new audio under an old hash (or the reverse), even when
    the disk is full. If even that fails, :class:`RollbackError` names the recovery files, which are kept.
    """
    previous = record["preview"]
    audio_backup = scratch / f"{target.stem}.previous.wav"
    manifest_backup, readme_backup = scratch / "previews.json.bak", scratch / "README.md.bak"
    had_audio = target.exists()
    had_manifest = _back_up(MANIFEST, manifest_backup)  # a failure here changes nothing
    had_readme = _back_up(README, readme_backup)
    moved = False
    try:
        if had_audio:
            os.replace(target, audio_backup)
            moved = True
        os.replace(candidate, target)
        record["preview"] = meta
        save_manifest(data)
        write_readme(data)
    except BaseException as failure:
        record["preview"] = previous
        try:
            if moved or not had_audio:
                _put_back(target, audio_backup, had_audio)
            _put_back(MANIFEST, manifest_backup, had_manifest)
            _put_back(README, readme_backup, had_readme)
        except OSError as problem:
            raise RollbackError(f"{target.name} could not be rolled back after: {failure}. Recovery files are in "
                                f"{scratch}; put back whichever of previews.json.bak, README.md.bak and {audio_backup.name} "
                                "is still there.") from problem
        raise


def generate(voice_ids: list[str] | None = None, log=print) -> dict:
    """Make previews for confirmed voices. A voice that fails is reported and skipped; the others are kept.

    A failed take never touches the previous good preview: the new audio is validated and its metadata computed in the
    scratch folder first, and only then published with :func:`publish`.
    """
    data = sync(load_manifest())
    problems = manifest_problems(data)
    if problems:
        raise PreviewError("the manifest is inconsistent; fix it before generating: " + "; ".join(problems[:3]))
    failures: list[str] = []
    registry = {e.voice_id: e for e in registry_voices()}
    unknown = [vid for vid in voice_ids or () if vid not in registry]
    if unknown:  # a mistyped id must not look like a run that had nothing to do
        raise PreviewError(f"not a registered voice: {', '.join(unknown)}")
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scratch = PREVIEW_DIR / ".scratch"
    recovery = sorted(p.name for pattern in ("*.bak", "*.previous.wav") for p in scratch.glob(pattern))
    if recovery:  # left by a publish that could not be undone: the only copy of what was there, never to be cleaned up silently
        raise PreviewError(f"{scratch} still holds recovery files from a failed publish ({', '.join(recovery)}). Put "
                           "them back by hand (or delete the folder once the previews are as you want them), then run again.")
    scratch.mkdir(exist_ok=True)
    text_path = scratch / "sample.txt"
    text_path.write_text(SAMPLE_TEXT, encoding="utf-8")
    keep_scratch = False
    try:
        for record in data["voices"]:
            vid = record["voice_id"]
            if voice_ids and vid not in voice_ids:
                continue
            if record["rights"]["status"] not in AUTHORIZED:
                log(f"BLOCKED  {vid}: publication is not authorized; no preview is made")
                continue
            if is_available(record) and not voice_ids:
                continue
            target = PREVIEW_DIR / f"{vid}.wav"
            candidate = scratch / f"{vid}.candidate.wav"
            try:
                raw = scratch / f"{vid}.wav"
                made = synthesize(registry[vid], text_path, raw)
                audio, rate = sf.read(str(raw), dtype="float32")
                if audio.ndim != 1:
                    raise PreviewError(f"{vid}: the engine returned a non-mono waveform")
                sf.write(str(candidate), trim_edges(audio, rate), rate, subtype="PCM_16")
                issues = audio_problems(candidate)
                if issues:
                    log(f"REJECTED {vid}: {'; '.join(issues)}")
                    raise PreviewError(f"{vid}: the generated preview is not valid: {'; '.join(issues)}")
                meta = {"status": PREVIEW_GENERATED, "file": target.name, "sha256": sha256_file(candidate),
                        "duration_s": round(sf.info(str(candidate)).duration, 2), "sample_rate": rate,
                        "generated_on": datetime.date.today().isoformat()}
                if made:
                    meta.update(bytes=candidate.stat().st_size, **made)
            except Exception as exc:  # noqa: BLE001 - one voice failing must not lose the others
                failures.append(f"{vid}: {exc}")  # nothing was published, so the previous good preview is untouched
                log(f"FAILED   {vid}: {exc}")
                continue
            publish(record, meta, candidate, target, data, scratch)
            log(f"GENERATED {vid}: {meta['duration_s']} s")
    except RollbackError:
        keep_scratch = True  # the recovery files are the only copy of what was there before
        raise
    finally:
        if not keep_scratch:
            for leftover in scratch.glob("*"):
                leftover.unlink(missing_ok=True)
            scratch.rmdir()
    data["_failures"] = failures
    return data


def main(argv: list[str]) -> int:
    for stream in (sys.stdout, sys.stderr):  # the engines print arrows and quotes that a legacy console cannot encode
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    command = argv[0] if argv else "status"
    try:
        if command == "sync":
            data = sync(load_manifest())
            save_manifest(data)
            write_readme(data)
            print(json.dumps(counts(data)))
            return 0
        if command == "sync-labels":
            data = sync_labels(load_manifest())
            save_manifest(data)
            write_readme(data)
            print(json.dumps(counts(data)))
            return 0
        if command == "generate":
            options = [a for a in argv[1:] if a.startswith("-")]
            if options:  # --provisional-transcripts and --takes were Qwen3-TTS clone options (removed in v0.9.0)
                raise PreviewError(f"generate takes voice ids only; not an option: {' '.join(options)}")
            data = generate(argv[1:] or None)
            print(json.dumps(counts(data)))
            return 1 if data.get("_failures") else 0
        if command == "readme":
            write_readme(load_manifest())
            return 0
        data = load_manifest()
        if command == "check":
            problems = check(data)
            for problem in problems:
                print("PROBLEM:", problem)
            print("OK" if not problems else f"{len(problems)} problem(s)")
            return 1 if problems else 0
        problems = manifest_problems(data)
        if problems:  # a status that contradicts the rights rule must not read as a count
            for problem in problems:
                print("PROBLEM:", problem)
            return 3
        c = counts(data)
        print(f"{c['generated']} of {c['total']} previews available; {c['pending']} pending generation, {c['blocked']} withdrawn.")
        for v in data["voices"]:
            if not is_available(v):
                print(f"  {v['preview']['status']:8} {v['voice_id']:24} {v['rights']['status']}: "
                      f"{v['preview'].get('pending_reason') or 'publication not authorized'}")
        return 0 if c["generated"] == c["total"] else 2
    except PreviewError as exc:
        print("ERROR:", exc)
        return 3


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
