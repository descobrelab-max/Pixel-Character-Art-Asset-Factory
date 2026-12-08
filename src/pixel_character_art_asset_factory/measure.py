"""Geometry measurement of delivered assets (``out/<name>``).

:func:`measure_geometry` reads the files a character actually delivered
and measures the scene-geometry landmarks per state (and the walk
landmarks per direction), so a corrected desk can be compared against a
reference character's desk with numbers instead of eyeballing pixels:

* ``head_top_y`` -- the highest opaque pixel of the character zone
  (see :func:`pixel_character_art_asset_factory.scenery.character_zone_mask`)
  in that state;
* ``monitor_top_y`` -- the top edge of the monitor, sampled the same way
  :func:`pixel_character_art_asset_factory.validation._scene_fixed_regions`
  samples it (first opaque row in the arm-free monitor x-range, inside
  the configured ``monitor_top_y`` window);
* ``desk_line_y`` -- taken from the config, reported as the reference
  value the other landmarks are judged against (it is a configured
  line, not something measured from pixels);
* ``hands`` -- the character-supplied pixels inside the hands band
  (``zone_split_y..desk_line_y``, ``hands_x``): pixels that are opaque
  in the composed state, differ from the scenery layer there, and are
  character-like in colour (the sleeve/skin/red/leather/gold tests of
  :mod:`pixel_character_art_asset_factory.scenery`). The colour test
  matters because the scenery layer's desk band is inpainted from one
  column and does not reproduce the keyboard's key pattern, so a plain
  difference would count keyboard keys as hands. This is an
  approximation, not hand detection: it counts every character part
  that reaches into the band (hands, forearms, the bottom edge of the
  torso), it cannot tell a hand from a sleeve, and a pose whose colours
  happen to match the scenery underneath is missed. The reported
  centroid/bbox describe that pixel set, not a detected hand.

The function is CLI-independent: it returns a plain JSON-serializable
dict, and the ``paf measure`` subcommand only formats it.
"""

import logging
from pathlib import Path

import numpy as np
from PIL import Image

from .config import load_config
from .errors import ProcessingError
from .scenery import character_zone_mask
from .sheets import split_cells

LOG = logging.getLogger(__name__)

# Alpha above this counts as opaque (same threshold as the rest of the
# package: scenery, validation).
OPAQUE_ALPHA = 10
# Mean RGB difference above this counts as "character-supplied" when
# comparing a composed state against the scenery layer: below it the
# difference is keying fringe / anti-aliasing, not a hand or an arm.
HANDS_DIFF = 10


def _open_rgba(path, what):
    """Open *path* as RGBA; a clear :class:`ProcessingError` if unusable."""
    try:
        image = Image.open(path).convert("RGBA")
        image.load()
    except (OSError, ValueError) as exc:
        raise ProcessingError(f"{what}: unreadable image {path} ({exc})") from exc
    return image


def _measure_head_top(cell, geometry):
    """Highest opaque pixel of the character zone in one scene cell.

    Returns ``None`` when the zone holds no opaque pixel at all.
    """
    arr = np.asarray(cell)
    mask = character_zone_mask(arr[:, :, 3], geometry, arr[:, :, :3])
    ys = np.where(mask)[0]
    return int(ys.min()) if len(ys) else None


def _measure_monitor_top(cell, geometry, cell_w):
    """Top edge of the monitor in one scene cell.

    Same criterion as ``validation._scene_fixed_regions``: sample the
    arm-free monitor x-range (``monitor_top_check_x``, default
    ``[monitor_stable_x, cell_w - 40]``) every 10 px, take the first
    opaque row per column, keep the values inside the configured window
    (``monitor_top_y_range``, default ``monitor_top_y +/- (60, 100)``),
    and report the highest one -- the flat top of the monitor, not a
    rounded corner. Returns ``None`` when no sampled column finds the
    edge inside the window.
    """
    g = geometry
    mon_top_y = g.get("monitor_top_y", g["monitor"][1])
    lo, hi = g.get("monitor_top_y_range", [mon_top_y - 60, mon_top_y + 100])
    cx0, cx1 = g.get("monitor_top_check_x",
                     [g.get("monitor_stable_x", g["monitor"][0]), cell_w - 40])
    alpha = np.asarray(cell)[:, :, 3] > OPAQUE_ALPHA
    tops = []
    for x in range(cx0, cx1, 10):
        ys = np.where(alpha[:, x])[0]
        if len(ys):
            value = int(ys.min())
            if lo <= value <= hi:
                tops.append(value)
    return min(tops) if tops else None


def _character_like(rgb):
    """Character-like colour test, mirroring ``scenery.character_zone_mask``.

    Same predicates (dark sleeve, skin, red, warm leather, bright gold);
    kept in sync with :mod:`pixel_character_art_asset_factory.scenery`
    by convention -- the two copies must change together. Used here to
    keep static scenery (keyboard keys, wood) out of the hands band
    measurement: those pixels differ from the inpainted scenery layer
    without being character parts.
    """
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    sleeve = (r < 110) & (g < 110) & (b < 110) & (r > g + 3)
    skin = (r > 190) & (g > 120) & (g < 210) & (b > 90) & (b < 180)
    red = (r > 150) & (g < 90) & (b < 90)
    leather = (r >= 90) & (r <= 180) & (g >= 60) & (g <= 130) & (b < 100) & ((r - g) > 15)
    gold = (r > 170) & (g > 110) & (b < 140) & ((r - g) > 20)
    return sleeve | skin | red | leather | gold


def _measure_hands(cell, scenery_cell, geometry):
    """Character-supplied pixels inside the hands band of one scene cell.

    ``scenery_cell`` is the scenery layer for this character (its own,
    or its ``scenario_source``'s -- see :func:`_load_scenery_layer`).
    A pixel counts when it is opaque in the composed cell, differs from
    the scenery layer there (or the scenery is transparent there), and
    is character-like in colour (see :func:`_character_like`). The bbox
    corners are inclusive pixel coordinates inside the cell; the centroid
    is the mean of the counted pixels. Returns
    ``{"count": 0, "bbox": None, "centroid": None}`` when no character
    pixel reaches into the band.
    """
    g = geometry
    split_y = g["zone_split_y"]
    desk_y = g["desk_line_y"]
    hx0, hx1 = g["hands_x"]
    comp = np.asarray(cell, dtype=np.int16)[split_y:desk_y, hx0:hx1]
    scen = np.asarray(scenery_cell, dtype=np.int16)[split_y:desk_y, hx0:hx1]
    diff = np.mean(np.abs(comp[:, :, :3] - scen[:, :, :3]), axis=2)
    supplied = (comp[:, :, 3] > OPAQUE_ALPHA) & (
        (scen[:, :, 3] <= OPAQUE_ALPHA) | (diff > HANDS_DIFF)) & \
        _character_like(comp[:, :, :3])
    count = int(supplied.sum())
    if count == 0:
        return {"count": 0, "bbox": None, "centroid": None}
    ys, xs = np.where(supplied)
    return {
        "count": count,
        "bbox": {"x0": int(xs.min()) + hx0, "y0": int(ys.min()) + split_y,
                 "x1": int(xs.max()) + hx0, "y1": int(ys.max()) + split_y},
        "centroid": {"x": round(float(xs.mean()) + hx0, 2),
                     "y": round(float(ys.mean()) + split_y, 2)},
    }


def _load_scenery_layer(root, name, cfg):
    """The scenery layer for *name*: its own, else its scenario_source's.

    Returns ``None`` when no scenery layer file exists (e.g. an old
    delivery, or a scene processed before the layer was saved): hands
    cannot be measured then, and ``hands`` is reported as ``None``.
    """
    scene = cfg.get("scene")
    if scene is None:
        return None
    scenery_name = f"{scene['name']}-scenery.png"
    own = Path(root) / "out" / name / scenery_name
    if own.exists():
        return _open_rgba(own, f"{name} scenery layer")
    ref = scene.get("scenario_source")
    if ref:
        ref_path = Path(root) / "out" / ref / scenery_name
        if ref_path.exists():
            return _open_rgba(ref_path, f"{ref} scenery layer")
    return None


def _measure_walk(root, name, cfg):
    """Per-direction, per-frame head-top / foot / height of the walk sheets."""
    final_dir = Path(root) / "out" / name
    out = []
    for direction in cfg["directions"]:
        path = final_dir / direction["file"]
        if not path.exists():
            raise ProcessingError(
                f"{name}: delivered walk sheet not found: {path} "
                f"(process the character first)")
        sheet = _open_rgba(path, f"{name} walk sheet")
        cw, ch = direction["cell"]
        frames = []
        for i, cell in enumerate(split_cells(sheet, cw, ch)):
            ys = np.where(np.asarray(cell)[:, :, 3] > OPAQUE_ALPHA)[0]
            if len(ys):
                frames.append({"frame": i, "head_top_y": int(ys.min()),
                               "foot_y": int(ys.max()),
                               "height_px": int(ys.max()) - int(ys.min())})
            else:
                frames.append({"frame": i, "head_top_y": None,
                               "foot_y": None, "height_px": None})
        out.append({"direction": direction["name"], "frames": frames})
    return out


def _delta(value, ref_value):
    """``value - ref_value`` (rounded to 2 decimals for floats), or None."""
    if value is None or ref_value is None:
        return None
    diff = value - ref_value
    return round(diff, 2) if isinstance(diff, float) else diff


def _centroid_coord(hands, axis):
    """One centroid coordinate of a ``hands`` dict, or None."""
    if not hands or hands.get("centroid") is None:
        return None
    return hands["centroid"][axis]


def _attach_reference(result, ref_result):
    """Add per-state ``reference``/``delta`` and a ``summary`` to *result*.

    States are matched by name; a state missing from the reference (or
    unmeasurable on either side) gets ``None`` deltas. The summary
    records, per landmark, the largest absolute delta and the state
    where it occurs (``None`` when no state had a measurable delta).
    """
    ref_by_state = {s["state"]: s for s in ref_result["states"]}
    for entry in result["states"]:
        ref = ref_by_state.get(entry["state"])
        ref_entry = {}
        delta = {"state": entry["state"]}
        for key in ("head_top_y", "monitor_top_y", "desk_line_y"):
            ref_entry[key] = ref[key] if ref else None
            delta[key] = _delta(entry[key], ref_entry[key])
        ref_hands = ref["hands"] if ref else None
        ref_entry["hands"] = ref_hands
        delta["hands_centroid_x"] = _delta(_centroid_coord(entry["hands"], "x"),
                                           _centroid_coord(ref_hands, "x"))
        delta["hands_centroid_y"] = _delta(_centroid_coord(entry["hands"], "y"),
                                           _centroid_coord(ref_hands, "y"))
        delta["hands_count"] = _delta(
            entry["hands"]["count"] if entry["hands"] else None,
            ref_hands["count"] if ref_hands else None)
        entry["reference"] = ref_entry
        entry["delta"] = delta
    summary = {}
    for key in ("head_top_y", "monitor_top_y", "desk_line_y",
                "hands_centroid_x", "hands_centroid_y", "hands_count"):
        best = None
        for entry in result["states"]:
            value = entry["delta"][key]
            if value is None:
                continue
            if best is None or abs(value) > abs(best["value"]):
                best = {"value": value, "state": entry["state"]}
        summary[key] = best
    result["summary"] = {"max_abs_delta": summary}


def measure_geometry(root, name, cfg=None, reference=None):
    """Measure the geometry landmarks of a delivered character.

    Reads the files in ``out/<name>`` (the character must have been
    processed first) and returns a JSON-serializable dict::

        {
          "character": name,
          "scene": <scene name or None>,
          "states": [{"state", "head_top_y", "monitor_top_y",
                      "desk_line_y", "hands": {"count", "bbox",
                      "centroid"}} ...],
          "walk": [{"direction", "frames": [{"frame", "head_top_y",
                    "foot_y", "height_px"}]} ...],
        }

    ``head_top_y`` / ``monitor_top_y`` are ``None`` when the landmark
    cannot be found in that state; ``hands`` is ``None`` when no scenery
    layer is available to compare against (see :func:`_load_scenery_layer`).

    With ``reference`` (the name of another delivered character), each
    state also gains ``reference`` (the reference's landmark values) and
    ``delta`` (this character minus the reference, per landmark, plus
    the hands-centroid and hands-count deltas), and the result gains a
    top-level ``summary`` with the largest absolute delta per landmark
    and the state where it occurs. Walk landmarks are measured but not
    compared against the reference -- only scene states are.
    """
    root = Path(root)
    if cfg is None:
        cfg, _ = load_config(name, root)
    final_dir = root / "out" / name
    result = {"character": name,
              "scene": cfg["scene"]["name"] if "scene" in cfg else None,
              "states": [], "walk": []}
    if "scene" in cfg:
        scene = cfg["scene"]
        scene_path = final_dir / scene["file"]
        if not scene_path.exists():
            raise ProcessingError(
                f"{name}: delivered scene sheet not found: {scene_path} "
                f"(process the character first)")
        sheet = _open_rgba(scene_path, f"{name} scene sheet")
        cw, ch = scene["cell"]
        cells = split_cells(sheet, cw, ch)
        if len(cells) != len(scene["states"]):
            raise ProcessingError(
                f"{name}: scene sheet {scene_path} has {len(cells)} cells, "
                f"expected {len(scene['states'])} states")
        scenery = _load_scenery_layer(root, name, cfg)
        if scenery is not None and scenery.size != (cw, ch):
            raise ProcessingError(
                f"{name}: scenery layer is {scenery.size}, but the scene "
                f"cell is {(cw, ch)}")
        if scenery is None:
            LOG.warning("%s: no scenery layer found -- hands not measured",
                        name)
        for state_name, cell in zip(scene["states"], cells):
            result["states"].append({
                "state": state_name,
                "head_top_y": _measure_head_top(cell, scene["geometry"]),
                "monitor_top_y": _measure_monitor_top(cell, scene["geometry"], cw),
                "desk_line_y": scene["geometry"]["desk_line_y"],
                "hands": (_measure_hands(cell, scenery, scene["geometry"])
                          if scenery is not None else None),
            })
    result["walk"] = _measure_walk(root, name, cfg)
    if reference is not None:
        ref_result = measure_geometry(root, reference, cfg=None, reference=None)
        result["reference"] = reference
        _attach_reference(result, ref_result)
    return result
