"""v0.8.0 Phase 2 correction -- the 12 engine-specific clone references and their transcripts (owner decision 2026-11-13).

Every cloned engine has its own six recordings: Chatterbox and OmniVoice the owner's new recordings with owner-written
transcripts. ``tts/data/clone_references.json`` lists all 12 and ``tts/clone_references.load`` refuses the whole list on
any problem. (Until v0.9.0 P01-C the list held 18: Qwen3-TTS's six original v0.7.x recordings too, whose transcripts
lived in their own bundle. That engine, its recordings and its bundle were removed; every entry now carries its text.) The owner's texts are written out literally below (from the owner's document, never derived from the code
under test or from a speech recognizer). Nothing here loads a model or writes a recording.
"""

from __future__ import annotations

import hashlib
import json
import wave
from pathlib import Path

import pytest

from tts import chatterbox_synth as cbx
from tts import clone_references as cr
from tts import omnivoice_runtime as ov
from tts import voice_registry as vr

pytestmark = pytest.mark.usefixtures("production_writes_refused")

REPO = Path(__file__).resolve().parents[2]

#: The owner's own words, verbatim from "Cloned-Voice-Transcripts-Personally-written-and-owner-approved.md" (2026-11-13).
OWNER_TEXTS = {
    "chatterbox-female-1": ("It had already been several weeks since I'd gone to town. After we came home, Tanya and the "
                            "rest of the servants were quite cross with me, but the trip had been incredibly beneficial."),
    "chatterbox-female-2": ("His direct superior, the Lord Chancellor Marquess Joric Reclentos, and his new subordinate, "
                            "Count Hughes Rudelberg, stood to the side of the dance floor chatting amicably."),
    "chatterbox-male-1": ("Zeth, Sun Sun, Balano, truthless of Shinovar, sat atop the highest tower in the world and "
                          "contemplated the end of all things."),
    "chatterbox-male-2": ("This was the Worm's Whiskers, a forest that separated the kingdom of Asura's northern border "
                          "from the valley known as the Red Worm's Upper Jaw."),
    "chatterbox-male-3": "Klein didn't stand on ceremony and said directly, I wish to borrow the magic wishing lamp for a day.",
    "chatterbox-male-4": ("The voice drifted to me through a haze, distant and ethereal but familiar. I was drowsing, "
                          "nestled deep within a cozy blanket of thoughtless fatigue."),
    "omnivoice-female-1": ("It had already been several weeks since I'd gone to town. After we came home, Tanya and the "
                           "rest of the servants were quite cross with me."),
    "omnivoice-female-2": "Vice Chancellor Cloud Legan Barth, his direct superior, the Lord Chancellor Marquess Joric Reclentos",
    "omnivoice-male-1": ("Zeth, Sun Sun, Balano, truthless of Shinovar, sat atop the highest tower in the world and "
                         "contemplated the end of all things."),
    "omnivoice-male-2": ("This was the Worm's Whiskers, a forest that separated the kingdom of Asura's northern border "
                         "from the valley known as the Red Worm's Upper Jaw."),
    "omnivoice-male-3": "Klein didn't stand on ceremony and said directly, I wish to borrow the magic wishing lamp for a day.",
    "omnivoice-male-4": "The voice drifted to me through a haze, distant and ethereal but familiar.",
}
#: The 12 new recordings, by the SHA-256 of the owner's supplied files (Cloned-Voice-Uploads.zip, 2026-11-13).
OWNER_RECORDINGS = {
    "chatterbox-female-1": "994b700eb4fa65fff22da7af6c69517afa637921a79e356b43ef414f2b096374",
    "chatterbox-female-2": "a1a6530fb06d8199a25e18224218c2d893b3c9a17f6c20738058a4da7947466e",
    "chatterbox-male-1": "8f1999ded53fefd80a5659cd75ac6d016a0cfbd6031e79dcface454c7b1d875c",
    "chatterbox-male-2": "d8939ad19dc90718efb2fb27251a5aa665c3cc76efa2ed161e6cac739400f69c",
    "chatterbox-male-3": "152b8aa13fbf23d5ce73beee1ba348009f9b7b01b6fc838b0ea94ea834f22b8b",
    "chatterbox-male-4": "9eb5722dee8fc186bcccdfef5b837160a8658374ac3d74106bb969184a96ca42",
    "omnivoice-female-1": "438329e6c39917b55a6833b0a1244c7375bf17a61580c3dc07b6098743d13249",
    "omnivoice-female-2": "909a0ea7935385792075771291fd1aa922c22e3a0756fb6210f0b69830141861",
    "omnivoice-male-1": "7753385380675913f0b97c5a03ca6d63702dec13c4905d7f014dc45ef7b1ccf7",
    "omnivoice-male-2": "0b2918438b877bbe35ff38d590adca2af00e213219588bbc39ad5505f4c5b678",
    "omnivoice-male-3": "5dc34276f15cb42b9a3a04dc67c6bc1fba1f3511c979c0ea81bc6751aa885b89",
    "omnivoice-male-4": "31d7305ce0257a56599607e575679763c49ce3ecd5541d81c6e6b877002d1d3d",
}
ENGINE = {"chatterbox": "Chatterbox", "omnivoice": "OmniVoice"}


def sha_file(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def real_path(asset: cr.ReferenceAsset) -> Path:
    return REPO.joinpath(*asset.parts)


# --------------------------------------------------------------------------- #
# The list against the real files and the registry
# --------------------------------------------------------------------------- #
def test_the_list_covers_exactly_the_12_registered_clones_each_in_its_own_engine_folder():
    assets = cr.load()
    assert set(assets) == set(vr.VOICE_REFERENCES) and len(assets) == 12
    assert {backend for backend, _voice in assets} == {"chatterbox", "omnivoice"}
    for (backend, voice_id), asset in assets.items():
        voice = voice_id.split("-", 1)[1].replace("-", " ").title()
        assert asset.file == f"{ENGINE[backend]}/{ENGINE[backend]} - {voice}.wav"
        assert asset.parts == vr.reference_recording_parts(backend, voice_id)
        assert asset.reference_id == vr.reference_id(backend, voice_id)
    assert len({a.wav_sha256 for a in assets.values()}) == 12, "12 distinct recordings, none shared between engines"
    assert all(a.text is not None and a.text_sha256 is not None for a in assets.values()), "every entry has its text"


@pytest.mark.parametrize("key", sorted(vr.VOICE_REFERENCES), ids=lambda k: k[1])
def test_each_entry_is_the_real_file_byte_for_byte(key):
    asset = cr.load()[key]
    path = real_path(asset)
    with wave.open(str(path), "rb") as w:
        assert (w.getcomptype(), w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()) == (
            "NONE", asset.sample_rate, asset.channels, asset.sample_width_bytes, asset.frames)
    assert sha_file(path) == asset.wav_sha256 == OWNER_RECORDINGS[key[1]]


@pytest.mark.parametrize("voice_id", sorted(OWNER_TEXTS))
def test_chatterbox_and_omnivoice_carry_the_owner_written_transcript_of_their_own_recording(voice_id):
    backend = voice_id.split("-", 1)[0]
    asset = cr.load()[(backend, voice_id)]
    assert asset.text == OWNER_TEXTS[voice_id]
    assert asset.text_sha256 == hashlib.sha256(OWNER_TEXTS[voice_id].encode("utf-8")).hexdigest()
    assert asset.wav_sha256 == OWNER_RECORDINGS[voice_id] and (asset.sample_rate, asset.channels) == (44100, 1)
    if backend == "chatterbox":
        assert cbx.REFERENCE_VOICES[voice_id].source_sha256 == asset.wav_sha256
        assert cbx.reference_status(voice_id) == (True, "ok")
    else:
        voice = ov.get_voice(voice_id)
        assert (voice.reference_sha256, voice.text_sha256) == (asset.wav_sha256, asset.text_sha256)


def test_the_two_female_2_recordings_open_differently_and_so_do_their_transcripts():
    """The owner's Chatterbox Female 2 starts at "His direct superior"; OmniVoice's at "Vice Chancellor"."""
    assert OWNER_TEXTS["chatterbox-female-2"].startswith("His direct superior")
    assert OWNER_TEXTS["omnivoice-female-2"].startswith("Vice Chancellor")
    # v0.9.0 P01-C: the Qwen3 bundle this was also compared with is gone; the two retained texts share no prefix rule.
    omni, chatterbox = OWNER_TEXTS["omnivoice-female-2"], OWNER_TEXTS["chatterbox-female-2"]
    assert not omni.startswith(chatterbox) and not chatterbox.startswith(omni), "no prefix rule any more"
    assets = cr.load()
    assert assets[("omnivoice", "omnivoice-female-2")].text != assets[("chatterbox", "chatterbox-female-2")].text


def test_chatterbox_is_never_given_a_transcript():
    """Chatterbox Turbo conditions on audio only: its owner texts are checked metadata and its engine never reads them."""
    import ast

    source = Path(cbx.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    assert not any(isinstance(n, ast.Name) and n.id == "clone_references" for n in ast.walk(tree))
    assert "ref_text" not in source and "clone_references.json" in source  # documented, never loaded


# --------------------------------------------------------------------------- #
# A damaged or mismatched list is refused whole
# --------------------------------------------------------------------------- #
def edited(tmp_path: Path, change) -> Path:
    data = json.loads(cr.manifest_path().read_text(encoding="utf-8"))
    change(data)
    path = tmp_path / "clone_references.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def entry(data: dict, voice_id: str) -> dict:
    return next(e for e in data["entries"] if e["voice_id"] == voice_id)


def _set(target: str, **fields):
    return lambda data: entry(data, target).update(fields)


def _swap_hashes(a: str, b: str):
    def change(data):
        ea, eb = entry(data, a), entry(data, b)
        ea["wav_sha256"], eb["wav_sha256"] = eb["wav_sha256"], ea["wav_sha256"]
    return change


@pytest.mark.parametrize("change, message", [
    (_set("omnivoice-male-4", text="The voice drifted to me through a haze."), "checksum"),
    (_set("chatterbox-female-2", text=""), "blank"),
    # v0.9.0 P01-C: no entry may defer its transcript elsewhere any more (Qwen3's bundle went with that engine)
    (_set("chatterbox-male-2", text=None, text_sha256=None), "blank"),
    (_set("chatterbox-female-1", backend="qwen3", voice_id="qwen3-female-1"), "not a registered cloned voice"),
    (_set("omnivoice-female-1", file="Chatterbox/Chatterbox - Female 1.wav"), "not the registry's"),
    (_set("omnivoice-female-1", file="OmniVoice - Female 1.wav"), "not the registry's"),
    (_set("chatterbox-male-3", reference_id="Male-4"), "clones it from Male-3"),
    (_set("chatterbox-male-3", voice_id="chatterbox-male-9"), "not a registered cloned voice"),
    (_set("chatterbox-female-1", channels=2), "16-bit mono"),
    (_set("chatterbox-female-1", wav_sha256="Z" * 64), "not a SHA-256"),
    (_set("omnivoice-male-2", frames="391826"), "wrong type"),
    (_set("omnivoice-male-1", wav_sha256=OWNER_RECORDINGS["chatterbox-male-1"]), "same recording bytes"),
    (lambda data: data["entries"].pop(), "exactly 12"),
    (lambda data: data["entries"].append(dict(data["entries"][0])), "exactly 12"),
    (lambda data: data.update(schema_version=2), "schema version 1"),
    (lambda data: data["entries"][3].update(extra=1), "unexpected fields"),
])
def test_a_damaged_list_is_refused_whole(tmp_path, change, message):
    with pytest.raises(cr.ReferenceManifestError, match=message):
        cr.load(edited(tmp_path, change))


def test_the_shipped_list_and_its_omnivoice_view_load_cleanly():
    assert len(cr.load()) == 12 and set(ov.load_references()) == {v.voice_id for v in ov.OMNIVOICE_VOICES}


@pytest.mark.parametrize("change, message", [
    # an edited transcript with a matching checksum still is not the owner's approved text for that recording
    (lambda data: entry(data, "omnivoice-male-4").update(
        text="The voice drifted to me through a haze.",
        text_sha256=hashlib.sha256(b"The voice drifted to me through a haze.").hexdigest()), "owner-approved"),
    # two voices' transcripts exchanged, each with its own checksum
    (lambda data: (lambda a, b: (a.update(text=b["text"], text_sha256=b["text_sha256"]),
                                 b.update(text=OWNER_TEXTS["omnivoice-female-1"],
                                          text_sha256=hashlib.sha256(OWNER_TEXTS["omnivoice-female-1"].encode()).hexdigest())))(
        entry(data, "omnivoice-female-1"), entry(data, "omnivoice-female-2")), "owner-approved"),
    # two voices' recordings exchanged
    (_swap_hashes("omnivoice-male-2", "omnivoice-male-3"), "different recording"),
])
def test_omnivoice_refuses_a_transcript_or_recording_that_is_not_the_approved_pair(tmp_path, change, message):
    path = edited(tmp_path, change)
    cr.load(path)  # a well-formed list...
    with pytest.raises(ov.ReferenceAssetError, match=message):
        ov.load_references(path)  # ...that is not what OmniVoice was approved with
