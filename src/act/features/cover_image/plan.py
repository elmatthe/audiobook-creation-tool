"""Cover Image's rules for one run: what it accepts, the sizes and modes it offers, and where each output goes.

Out of ``panel.py`` in v0.9.0 P06-A, unchanged. Plain values and pure functions: nothing here builds a window, starts a
thread, reserves a folder or opens an image. The panel freezes a run from these on the main thread, the preparation
worker plans its destinations with them and the resize worker names each output with them, so the three always agree.

- **What is imported.** :func:`build_catalog` and :func:`image_filetypes` follow the image-capability probe
  (:mod:`act.media.image_capabilities`): JPG/JPEG and PNG always, HEIC/HEIF only where this machine can decode it.
- **What a run is.** The square size (:func:`target_size_problem`: a whole number from :data:`MIN_SIZE` to
  :data:`MAX_SIZE`), letterbox or crop, and one of three modes: the standard numbered run folder, numbered copies
  beside each source, or replacement of the originals. :func:`freeze_cover_options` is what a run carries of them.
- **What is written.** :func:`written_suffix` and :func:`written_name` give the name
  :func:`~act.features.cover_image.processing.resize_for_audiobook` really writes (anything it cannot encode becomes
  ``.jpg``), so a destination is planned under the name that will exist.
- **Where it goes.** :func:`plan_destinations` gives every imported occurrence one collision-free destination inside a
  run folder, through the shared planners of :mod:`act.core.output_paths` and nothing else.
- **What may be replaced.** :func:`validated_replacement_sources` proves every source replaceable before the
  confirmation is shown.
"""

from pathlib import Path

from act.core import output_paths
from act.core.importing.importing import SupportedType, SupportedTypeCatalog, planning_groups
from act.core.output_paths import plan_flat, plan_mirrored, plan_multi_root
from act.media import image_capabilities

TARGET_SIZE = 1024  # default square size for covers
#: The square sizes Cover Image makes: the size box's own range. A typed size outside it, or anything that is not a whole
#: number, is refused at Start before anything is reserved or allocated (v0.7.2, ACT72-025): a typed 0 used to become
#: 1024 and 100000 reached Pillow as a 100000 x 100000 canvas.
MIN_SIZE = 256
MAX_SIZE = 4096


def target_size_problem(text: str) -> tuple[int | None, str]:
    """The square size *text* asks for, or ``(None, why it cannot be used)``. Accepts only a whole number of pixels from
    :data:`MIN_SIZE` to :data:`MAX_SIZE`, as typed: no fractions, signs, exponents, ``nan`` or ``inf``."""
    raw = str(text).strip()
    if not raw.isdigit() or not raw.isascii():
        return None, f"Target size must be a whole number of pixels from {MIN_SIZE} to {MAX_SIZE}; {raw or 'nothing'!r} is not."
    size = int(raw)
    if not MIN_SIZE <= size <= MAX_SIZE:
        return None, f"Target size must be from {MIN_SIZE} to {MAX_SIZE} pixels; {size} is outside that range."
    return size, ""


#: The three places a run can write: the standard numbered run folder, or beside each source as a numbered copy or
#: as the original's replacement.
MODE_STANDARD = "standard"
ACTION_NUMBERED = "numbered"
ACTION_REPLACE = "replace"

#: Extensions the writer can round-trip in place. Anything else is written as
#: .jpg, so it cannot be replaced under its own name and is refused before the
#: confirmation dialog rather than surprising the user mid-run.
REPLACEABLE_SUFFIXES = frozenset({".jpg", ".jpeg", ".png", ".heic", ".heif"})


# ---------- what is imported ----------


def build_catalog() -> SupportedTypeCatalog:
    """The image types this machine can actually import.

    JPG/JPEG and PNG are always offered — Pillow provides them unconditionally
    and no probe can take them away. HEIC/HEIF is offered only when the
    centralized capability seam says this machine can *decode* it.

    **Decode is the right question here, and only decode.** A build that reads
    HEIC but cannot write it may still import one; the output side refuses
    separately at write time rather than silently substituting a JPEG
    (Decision 3A). Collapsing the two would either hide importable files or
    promise an output this machine cannot produce.

    Decision 16A supplies the rest: one control per type, every offered type
    selected by default — which is what ``ImportOptions.for_catalog`` does with
    ``default_selection()``.
    """
    offered = set(image_capabilities.decodable_suffixes())
    types = [
        SupportedType("jpg", "JPEG image", (".jpg", ".jpeg")),
        SupportedType("png", "PNG image", (".png",)),
    ]
    heif = tuple(s for s in image_capabilities.HEIF_SUFFIXES if s in offered)
    if heif:
        types.append(SupportedType("heic", "HEIC / HEIF image", heif))
    return SupportedTypeCatalog(tuple(types))


def image_filetypes() -> list[tuple[str, str]]:
    """The import dialog's filter, following the probe rather than a fixed list.

    Offering ``*.heic`` on a machine that cannot decode HEIC is exactly the
    untruthfulness the centralized probe removes: the user picks a file the
    tool then fails to open. JPG/JPEG/PNG are always present.
    """
    patterns = " ".join(f"*{s}" for s in image_capabilities.decodable_suffixes())
    return [("Images", patterns), ("All files", "*.*")]


# ---------- the name an output is written under ----------


def written_suffix(suffix: str) -> str:
    """The extension :func:`~act.features.cover_image.processing.resize_for_audiobook` will actually write.

    It falls back to ``.jpg`` for anything it cannot encode, so a caller that
    plans a destination has to plan the *written* name, not the source's.
    """
    lowered = (suffix or "").lower()
    return lowered if lowered in REPLACEABLE_SUFFIXES else ".jpg"


def written_name(source: Path) -> str:
    """The filename :func:`~act.features.cover_image.processing.resize_for_audiobook` will actually write for *source*.

    A destination has to be planned under the name that will exist, not under the
    source's own: a ``.webp`` is written as ``.jpg``, so planning ``art.webp``
    would reserve a name nothing ever occupies and leave the real one unchecked.
    """
    resolved = Path(source)
    return resolved.stem + written_suffix(resolved.suffix)


# ---------- where a standard run writes ----------
#
# Everything below is plain data and pure functions. It decides *where* a run's outputs go, before a resize worker
# exists -- which is what lets a later retry land exactly where the original attempt would have.


def _identity_buckets(snapshot):
    """Split a snapshot's occurrence ids the way :func:`planning_groups` splits paths.

    Returns ``(direct_ids, grouped_ids)`` — individually added occurrences in list
    order, then folder-derived occurrences grouped by root and ordered by the root
    order the user imported in, which is exactly the shared function's own rule.
    The caller cross-checks the two against each other, so this cannot quietly
    drift into a second grouping.
    """
    direct: list[str] = []
    buckets: dict[str, list[str]] = {}
    order: list[tuple[int, str]] = []
    for entry in snapshot.files:
        if entry.mirroring_root is None:
            direct.append(entry.occurrence_id)
            continue
        key = entry.source_root.root_id
        if key not in buckets:
            buckets[key] = []
            order.append((entry.source_root.order, key))
        buckets[key].append(entry.occurrence_id)
    order.sort()
    return tuple(direct), tuple(tuple(buckets[key]) for _order, key in order)


def _pair(occurrence_ids, plan, sources, lookup) -> dict:
    """Attach one planned destination to each occurrence, or refuse.

    The two walks above are independent, so they are verified against each other
    rather than trusted: if the ids and the paths ever stopped lining up, a run
    would write one occurrence's image to another's destination, and that has to
    be a loud error rather than a quiet mix-up.
    """
    if len(occurrence_ids) != len(plan.items):
        raise output_paths.UnsafePathError(
            "the output plan does not cover every imported image",
            f"{len(occurrence_ids)} occurrences, {len(plan.items)} planned outputs",
        )
    mapping = {}
    for occurrence_id, item, source in zip(occurrence_ids, plan.items, sources):
        if lookup[occurrence_id] != source:
            raise output_paths.UnsafePathError(
                "an imported image was matched to another image's destination",
                f"{lookup[occurrence_id]} vs {source}",
            )
        mapping[occurrence_id] = item.destination
    return mapping


def plan_destinations(snapshot, run_root: Path, *, planner=None, checkpoint=None) -> dict:
    """Where every occurrence of *snapshot* writes inside *run_root*.

    :func:`~act.core.importing.importing.planning_groups` is the only bridge from an imported
    list to Plan 2, and the three approved planners are the only things that
    decide a destination: individually chosen files land flat (Decision 31A), one
    folder root mirrors its relative parents (Decision 7A), and several roots each
    get their own collision-safe container (Decision 41A). Direct files are
    planned first and the roots follow, which is the order the shared grouping
    presents them in.

    All of them share one :class:`~act.core.output_paths.DestinationPlanner`, so a
    flat file and a mirrored file can never be planned onto the same path, and
    ``Cover.jpg`` twice becomes ``Cover.jpg`` and ``Cover-1.jpg``. Nothing is
    created here: this reserves no directory and opens no file.

    *checkpoint* (optional, v0.8.2 Checkpoint 5) is called once before each
    source is named, so the preparation worker can stop at Cancel or Close and
    report progress; it may raise to stop planning. It changes no name.
    """
    root = Path(run_root)
    tracker = output_paths.DestinationPlanner(root) if planner is None else planner
    rename = written_name
    if checkpoint is not None:
        def rename(source):
            checkpoint()
            return written_name(source)
    groups = planning_groups(snapshot)
    direct_ids, grouped_ids = _identity_buckets(snapshot)
    lookup = {entry.occurrence_id: entry.path for entry in snapshot.files}

    mapping: dict = {}
    if groups.direct:
        plan = plan_flat(root, groups.direct, planner=tracker, rename=rename)
        mapping.update(_pair(direct_ids, plan, groups.direct, lookup))
    if groups.grouped:
        if groups.needs_multi_root:
            plan = plan_multi_root(
                root, groups.grouped, planner=tracker, rename=rename)
        else:
            source_root, sources = groups.grouped[0]
            plan = plan_mirrored(
                root, sources, source_root, planner=tracker, rename=rename)
        flattened_ids = tuple(entry for group in grouped_ids for entry in group)
        flattened_sources = tuple(
            entry for _root, sources in groups.grouped for entry in sources)
        mapping.update(_pair(flattened_ids, plan, flattened_sources, lookup))
    return mapping


def freeze_cover_options(size: int, letterbox: bool, mode: str) -> dict:
    """Everything about a run that changes its output, as plain frozen values.

    Deliberately small and deliberately opaque to the shared foundation: Plan 2
    stays the only owner of what a destination *means*, so a mode travels here as
    a word and is turned into paths by this tool's own modules alone.
    """
    return {"size": int(size), "letterbox": bool(letterbox), "mode": str(mode)}


# ---------- what may be replaced ----------


def validated_replacement_sources(files) -> list:
    """Every source proved replaceable, or raise before anything happens."""
    validated = []
    for src in files:
        resolved = output_paths.validate_source_for_replacement(src)
        if resolved.suffix.lower() not in REPLACEABLE_SUFFIXES:
            raise output_paths.UnsafePathError(
                f"{resolved.name} cannot be replaced in place because its "
                f"format is written as .jpg; use numbered copies instead",
                f"unsupported suffix {resolved.suffix!r}",
            )
        validated.append(resolved)
    if not validated:
        raise output_paths.UnsafePathError(
            "no image could be replaced", "empty validated source list"
        )
    return validated
