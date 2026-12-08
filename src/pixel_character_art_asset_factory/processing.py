"""Processing: raw sheets -> final assets (``characters/<name>/raw`` -> ``out/<name>``).

For each character, in config order:

* every non-mirror direction: key the background, normalize the sheet size
  (pad with the keying colour / crop, never resample), split into cells,
  align feet to the config anchor, rejoin;
* every ``mirror_of`` direction: mirror the source direction cell by cell
  (frame order preserved), from the produced sheet or from the delivered
  file when only the mirror is processed;
* the scene (when configured): key, build the standalone scenery layer
  (saved as ``<scene-name>-scenery.png`` for independent inspection),
  then compose each state as scenery + character zone; when the scene
  sets ``scenario_source``, the scenery layer of the named character is
  loaded from ``out/<scenario_source>/`` instead (that character must
  have been processed first) and no own scenery layer is generated;
* the card (when configured): copied through unchanged.

Nothing here depends on any virtual office, bot, or image generator: the
input is whatever art the config points at.
"""

import logging
from pathlib import Path

from PIL import Image, ImageOps

from .config import find_raw_dir, load_config
from .errors import ProcessingError
from .keying import key_background
from .scenery import build_scenery_layer, layered_compose
from .sheets import align_cells, join_cells, mirror_cells, normalize_sheet_size, split_cells

LOG = logging.getLogger(__name__)


def _raw_source(raw_dir, entry):
    """Resolve the raw input file for a config entry.

    An explicit ``source`` wins; otherwise ``<stem>.webp`` is preferred
    and ``<stem>.png`` is the fallback (same stem as the output ``file``).
    """
    raw_dir = Path(raw_dir)
    if "source" in entry:
        return raw_dir / entry["source"]
    stem = Path(entry["file"]).stem
    webp = raw_dir / f"{stem}.webp"
    if webp.exists():
        return webp
    return raw_dir / f"{stem}.png"


def _key_and_normalize(raw_path, cfg, expected_size):
    """Open a raw sheet, normalize its size, and key the background."""
    try:
        image = Image.open(raw_path)
        image.load()
    except (OSError, ValueError) as exc:
        raise ProcessingError(f"{raw_path.name}: unreadable image ({exc})") from exc
    bg = cfg["keying"]["color"]
    if image.size != tuple(expected_size):
        LOG.warning("%s: size %s != expected %s -- padding/cropping (no resampling)",
                    raw_path.name, image.size, tuple(expected_size))
        image = normalize_sheet_size(image.convert("RGB"), expected_size, tuple(bg))
    return key_background(image, bg, cfg["keying"]["tolerance"][0],
                          cfg["keying"]["tolerance"][1])


def process_walk(raw_path, cfg, direction):
    """Key + split + align one walk sheet. Returns the final RGBA sheet."""
    cw, ch = direction["cell"]
    sheet = _key_and_normalize(raw_path, cfg, direction["sheet_size"])
    cells, foot = align_cells(split_cells(sheet, cw, ch), cw, ch, cfg.get("foot_anchor_y"))
    LOG.info("%s: aligned %d cells, foot anchor y=%d",
             direction["name"], len(cells), foot)
    return join_cells(cells, cw, ch)


def process_mirror(source_sheet, cfg, direction):
    """Mirror one walk sheet cell by cell (frame order preserved)."""
    cw, ch = direction["cell"]
    mirrored = mirror_cells(split_cells(source_sheet.convert("RGBA"), cw, ch))
    sheet = join_cells(mirrored, cw, ch)
    LOG.info("%s: mirrored per cell from %s (order preserved)",
             direction["name"], direction["mirror_of"])
    return sheet


def _load_reference_scenery(root, name, scene, scenery_name, cell_w, cell_h):
    """Load the scenery layer named by ``scene['scenario_source']``.

    The referenced character must have been processed first: its scenery
    layer lives at ``out/<scenario_source>/<scene-name>-scenery.png``,
    looked up under *this* character's own scene name (so both characters
    must use the same scene name). A reused scenery layer is a whole
    scene cell, so the two characters must share the same scene cell
    size; the scene geometry (character zone, desk line, monitor
    position, ...) is always the processed character's own. The
    processed character's own scenery layer is never generated in this
    mode -- the reference's file is the scenery of record.
    """
    ref = scene["scenario_source"]
    ref_path = Path(root) / "out" / ref / scenery_name
    if not ref_path.exists():
        raise ProcessingError(
            f"{name}: scene.scenario_source {ref!r} -- scenery layer not found: "
            f"{ref_path} (process character {ref!r} first, so its scenery "
            f"layer is generated)")
    try:
        scenery = Image.open(ref_path).convert("RGBA")
        scenery.load()
    except (OSError, ValueError) as exc:
        raise ProcessingError(
            f"{name}: scene.scenario_source {ref!r} -- unreadable scenery "
            f"layer {ref_path} ({exc})") from exc
    if scenery.size != (cell_w, cell_h):
        raise ProcessingError(
            f"{name}: scene.scenario_source {ref!r} -- scenery layer is "
            f"{scenery.size}, but this character's scene cell is "
            f"{(cell_w, cell_h)}: a reused scenery layer is a whole cell, "
            f"so both characters must share the same scene cell size")
    return scenery


def process_character(root, name, asset=None, cfg=None, config_path=None):
    """Process a full character (raw/ -> out/) or a single asset.

    Returns ``{output_filename: PIL.Image}`` for the assets produced.
    ``asset`` is an output filename (e.g. ``walk-front.png``); unknown
    asset names are a :class:`ProcessingError`.
    """
    root = Path(root)
    if cfg is None:
        cfg, config_path = load_config(name, root)
    if config_path is None:
        from .config import find_config_path
        config_path = find_config_path(name, root)
    raw_dir = find_raw_dir(root, name, config_path)
    final_dir = root / "out" / name
    final_dir.mkdir(parents=True, exist_ok=True)
    if not raw_dir.is_dir():
        raise ProcessingError(
            f"raw folder not found: {raw_dir} (expected raw sheets there)")
    produced = {}

    def need(output_file):
        return asset is None or asset == output_file

    known_assets = [d["file"] for d in cfg["directions"]]
    if "card" in cfg:
        known_assets.append(cfg["card"]["file"])
    if "scene" in cfg:
        known_assets.append(cfg["scene"]["file"])
    if asset is not None and asset not in known_assets:
        raise ProcessingError(f"{name}: unknown asset {asset!r} "
                              f"(known: {', '.join(known_assets)})")

    # Walk directions (mirrors resolved after their sources).
    for direction in cfg["directions"]:
        if not need(direction["file"]):
            continue
        if "mirror_of" in direction:
            source = next(d for d in cfg["directions"]
                          if d["name"] == direction["mirror_of"])
            if source["file"] in produced:
                right = produced[source["file"]]
            else:
                source_path = final_dir / source["file"]
                if not source_path.exists():
                    raise ProcessingError(
                        f"{name}: cannot mirror {direction['file']} -- "
                        f"source {source['file']} has not been processed yet "
                        f"(process the full character or the source direction first)")
                right = Image.open(source_path)
            sheet = process_mirror(right, cfg, direction)
            sheet.save(final_dir / direction["file"])
            produced[direction["file"]] = sheet
            LOG.info("%s: %s -> %s", name, direction["file"], sheet.size)
        else:
            src = _raw_source(raw_dir, direction)
            if not src.exists():
                raise ProcessingError(f"raw sheet not found: {src}")
            sheet = process_walk(src, cfg, direction)
            sheet.save(final_dir / direction["file"])
            produced[direction["file"]] = sheet
            LOG.info("%s: %s -> %s", name, direction["file"], sheet.size)

    # Scene: true layered composition.
    if "scene" in cfg and need(cfg["scene"]["file"]):
        scene = cfg["scene"]
        src = _raw_source(raw_dir, scene)
        if not src.exists():
            raise ProcessingError(f"raw sheet not found: {src}")
        sheet = _key_and_normalize(src, cfg, scene["sheet_size"])
        cw, ch = scene["cell"]
        scenery_name = f"{scene['name']}-scenery.png"
        if "scenario_source" in scene:
            scenery = _load_reference_scenery(root, name, scene, scenery_name,
                                              cw, ch)
            composed = layered_compose(sheet, scene["geometry"], cw, ch,
                                       scenery_layer=scenery)
            composed.save(final_dir / scene["file"])
            produced[scene["file"]] = composed
            LOG.info("%s: %s composed over %s's scenery layer (%s) -- own "
                     "scenery layer not generated",
                     name, scene["file"], scene["scenario_source"], scenery_name)
        else:
            scenery = build_scenery_layer(sheet, scene["geometry"], cw, ch)
            scenery.save(final_dir / scenery_name)
            composed = layered_compose(sheet, scene["geometry"], cw, ch,
                                       scenery_layer=scenery)
            composed.save(final_dir / scene["file"])
            produced[scene["file"]] = composed
            LOG.info("%s: %s (layered, scenery layer saved as %s)",
                     name, scene["file"], scenery_name)

    # Card: copy the approved card through unchanged.
    if "card" in cfg and need(cfg["card"]["file"]):
        src = _raw_source(raw_dir, cfg["card"])
        if src.exists():
            Image.open(src).save(final_dir / cfg["card"]["file"])
            produced[cfg["card"]["file"]] = Image.open(final_dir / cfg["card"]["file"])
            LOG.info("%s: %s copied", name, cfg["card"]["file"])
        else:
            LOG.warning("%s: raw card not found: %s -- skipping (validation "
                        "will report the missing file)", name, src)

    return produced


def deliverables_for(root, name, cfg=None):
    """Regenerate a character's overview + GIFs. Returns the previews dir."""
    from .deliverables import build_gifs, build_overview

    root = Path(root)
    if cfg is None:
        cfg, _ = load_config(name, root)
    final_dir = root / "out" / name
    previews = final_dir / "previews"
    previews.mkdir(parents=True, exist_ok=True)
    build_overview(final_dir, cfg, previews / "overview.png")
    build_gifs(final_dir, previews, cfg)
    return previews
