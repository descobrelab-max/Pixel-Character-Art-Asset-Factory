"""Automated technical validation of delivered asset sets.

Every check reads the files actually delivered under ``<root>/out/<name>``;
nothing is validated from an in-memory plan. All thresholds that come from
the character config (frame counts, sizes, walk-stability tolerances) are
taken from that config, so a character with more directions, more states,
or measured stability tolerances is validated against its own numbers.

Checks (per character):

* every expected file present, with the exact configured size;
* real transparency (>= 40% fully-transparent pixels in walk/scene
  sheets; the card is exempt -- a decorative background is allowed);
* no residual keying colour in opaque pixels (0 px in the source library);
* frames: exact count, no empty frames, no duplicate frames;
* consecutive-frame diffs above a minimum (no near-identical frames);
* walk stability: head-top, foot and height spreads within the
  config tolerances (defaults: head 2 px, foot 1 px, height 2 px);
* mirrored directions are the cell-by-cell mirror of their source;
* foot anchor spread <= 1 px across all cells of a direction;
* scene fixed regions stable across states (desk front, monitor,
  plant, notebook, keyboard band) and the monitor top edge within 2 px;
* enclosed transparency: transparent regions fully surrounded by opaque
  pixels inside a walk/scene cell (holes and slits in the scene) that
  persist across every pose of the sheet -- a hole in the art is in
  every frame/state, a gap between moving parts is not;
* ``manifest.json`` exists and lists every expected asset.

An empty or inverted measurement region is a failure, never a silent
pass. A keyboard band with no measurable width (``hands_x`` starts at 0)
is recorded as ``"n/a"``, not ``0.00``.
"""

import json
import logging
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

from .config import DEFAULT_WALK_STABILITY, load_config
from .errors import ValidationError
from .sheets import split_cells

LOG = logging.getLogger(__name__)

# Minimum mean RGB difference between consecutive frames: below this the
# frames are near-identical and the cycle is not a real animation.
MIN_FRAME_DIFF = 10.0
# Minimum share of fully transparent pixels in a walk/scene sheet.
MIN_TRANSPARENT_PCT = 40.0
# Fixed-region stability limits (mean RGB diff across states).
FIXED_REGION_LIMIT = 0.5
PLANT_REGION_LIMIT = 2.0  # organic foliage with anti-aliased leaf edges
# Foot anchor spread allowed across the cells of one direction (px).
FOOT_ANCHOR_SPREAD = 1
# Monitor top-edge movement allowed across states (px).
MONITOR_TOP_SPREAD = 2
# Minimum size of an enclosed transparent region to report (px).
# A 3 px wide slit reaches it in ~9 px of length and a 5x5 px pinhole
# is exactly 25 px, so real holes and slits are caught; the 1-2 px
# specks keying leaves behind and single anti-aliased pinholes on edges
# stay below it. At the example cell sizes (200x200 and up) 25 px is a
# fraction of a percent of the cell, so the threshold is about shape,
# not scale.
MIN_ENCLOSED_TRANSPARENT_PX = 25


def _transparent_runs(transparent):
    """Runs of transparent pixels, one ``(row, x0, x1)`` per run.

    ``x1`` is exclusive, PIL-bbox style. Runs are returned row by row,
    left to right.
    """
    h, _ = transparent.shape
    runs = []
    for y in range(h):
        d = np.diff(transparent[y].astype(np.int8), prepend=0, append=0)
        for x0, x1 in zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)):
            runs.append((y, int(x0), int(x1)))
    return runs


def detect_enclosed_transparency(cell_image, min_px=MIN_ENCLOSED_TRANSPARENT_PX):
    """Detect transparent regions fully enclosed by opaque pixels in one cell.

    A transparent pixel (alpha <= 10, the same cutoff the other checks
    use) belongs to an enclosed region when no 8-connected path of
    transparent pixels leads from it to the cell border: the region is
    then a hole or slit trapped inside the scene -- a gap in a waist, a
    slit between an arm and the monitor -- rather than legitimate
    background, which always touches the border. Regions smaller than
    ``min_px`` are ignored (see ``MIN_ENCLOSED_TRANSPARENT_PX`` for why
    the default is 25 px).

    Connectivity is 8-way on purpose: in pixel art a diagonal line is
    continuous, so a region that only touches the background through
    diagonal pixels is NOT enclosed -- it leaks out through a 1 px
    diagonal opening. The naive 4-connected version flagged such
    diagonal-leak specks as holes in the shipped demo art (three of
    them in demo-knight's walk sheets), so 4-connectivity is the wrong
    definition of "trapped" at this scale. A genuine hole or slit is
    sealed by solid opaque pixels on every side, diagonally included.

    Returns a list of ``{"bbox": [x0, y0, x1, y1], "pixels": n}`` dicts,
    one per enclosed region, sorted by top-left corner. The bbox uses
    PIL's exclusive upper bounds (``x1``/``y1`` are one past the last
    transparent pixel), so ``pixels`` is at most the bbox area. The
    cell/state a region belongs to is the caller's job: this function
    only sees one cell.

    Note what this function does NOT decide: a natural gap between
    body parts (armpit, crotch, sword and torso) is genuinely enclosed
    in a single pose, so a single cell cannot tell it from a hole.
    That distinction is made by the caller (see
    :func:`_persistent_enclosed_regions`): a hole in the art is
    present in every pose of the sheet, a gap between moving parts
    opens and closes as the parts move.
    """
    arr = np.asarray(cell_image.convert("RGBA"))
    h, w = arr.shape[0], arr.shape[1]
    transparent = arr[:, :, 3] <= 10
    if not transparent.any():
        return []
    runs = _transparent_runs(transparent)
    if not runs:
        return []
    # Union-find over runs: runs in adjacent rows that overlap in x or
    # touch at a corner share a pixel edge or corner, so they are
    # 8-connected and belong to one component. (A run ending at ax0
    # touches a run starting at ax0 diagonally; a run starting at ax1
    # touches a run ending at ax1 the same way.)
    parent = list(range(len(runs)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    by_row = {}
    for idx, (y, x0, x1) in enumerate(runs):
        by_row.setdefault(y, []).append(idx)
    for y in sorted(by_row):
        nxt = by_row.get(y + 1)
        if not nxt:
            continue
        j = 0
        for i in by_row[y]:
            _, ax0, ax1 = runs[i]
            while j < len(nxt) and runs[nxt[j]][2] < ax0:
                j += 1
            k = j
            while k < len(nxt) and runs[nxt[k]][1] <= ax1:
                union(i, nxt[k])
                k += 1
    # Aggregate per component: bbox, pixel count, border contact.
    components = {}
    for idx, (y, x0, x1) in enumerate(runs):
        root = find(idx)
        comp = components.get(root)
        if comp is None:
            comp = components[root] = [x0, y, x1, y + 1, 0, False]
        comp[0] = min(comp[0], x0)
        comp[1] = min(comp[1], y)
        comp[2] = max(comp[2], x1)
        comp[3] = max(comp[3], y + 1)
        comp[4] += x1 - x0
        if y == 0 or y == h - 1 or x0 == 0 or x1 == w:
            comp[5] = True
    regions = [{"bbox": [c[0], c[1], c[2], c[3]], "pixels": c[4]}
               for c in components.values() if c[4] >= min_px and not c[5]]
    regions.sort(key=lambda r: (r["bbox"][1], r["bbox"][0]))
    return regions


def _persistent_enclosed_regions(per_cell_regions, cell_w):
    """Keep only enclosed regions present in every cell of a sheet.

    ``per_cell_regions`` is a list (one entry per cell) of the region
    dicts :func:`detect_enclosed_transparency` returned for that cell.
    Returns a list of ``(cell_index, region)`` pairs for the regions
    that have a match in every other cell.

    Why persistence: a single cell cannot tell a hole in the art from a
    natural gap between body parts. Measured on the shipped demo art,
    the natural gaps are the same kind of object a per-cell check
    reports -- enclosed, 38 to 3158 px, compact or tall, thin- or
    thick-walled (demo-knight: armpit gaps of 168-658 px in the desk
    states, gaps of 968-1780 px between cape and arm in the back walk,
    a 3158 px gap between the legs in the side walk; the synthetic
    fixture: an 8668 px gap between the legs when the feet overlap).
    No per-cell measurement (size, shape, fill, wall thickness, ring
    colour) separates them from a real hole: they ARE enclosed
    transparency, and they are legitimate.

    What separates them is the sheet structure: the sheet shows the
    same character -- the same torso, the same fixed scenery -- in
    several poses. A hole in the art is a property of the art, so it is
    in every pose, at (nearly) the same place. A gap between moving
    parts is a property of the pose, so it opens and closes as the
    parts move: the armpit gap is gone when the arms are raised, the
    leg gap is gone when the feet are apart. Requiring a match in
    every cell is what makes the check report holes instead of anatomy.

    Two regions in different cells match when their bbox centres are
    within ``max(24, 0.06 * cell_w)`` px (Chebyshev). The 6% of the
    cell width covers the torso lean between poses (up to 5% of the
    width) plus margin; the 24 px floor keeps the tolerance usable on
    small cells. A sheet with a single cell has no cross-pose evidence,
    so every region in it counts as persistent -- with one pose the
    check falls back to the per-cell criterion, and that limitation is
    stated here rather than hidden.

    Residual risk, stated plainly: a natural gap that happens to be
    enclosed in the same place in every pose (for example a weapon held
    across the body in all frames) would still be reported. The report
    carries the bbox, so a human can judge it.
    """
    n_cells = len(per_cell_regions)
    if n_cells <= 1:
        return [(i, r) for i, regions in enumerate(per_cell_regions)
                for r in regions]
    tol = max(24.0, 0.06 * cell_w)

    def centre(region):
        x0, y0, x1, y1 = region["bbox"]
        return ((x0 + x1) / 2.0, (y0 + y1) / 2.0)

    def matches(a, b):
        ax, ay = centre(a)
        bx, by = centre(b)
        return abs(ax - bx) <= tol and abs(ay - by) <= tol

    kept = []
    for i, regions in enumerate(per_cell_regions):
        for region in regions:
            if all(any(matches(region, other)
                       for other in per_cell_regions[j])
                   for j in range(n_cells) if j != i):
                kept.append((i, region))
    return kept


def frame_diffs(sheet, frames=4):
    """Mean RGB difference between consecutive frames of a sheet.

    The diff is computed over the union of the two frames' opaque pixels,
    so transparent background (which carries meaningless RGB residue)
    never dilutes the number. A fully transparent frame pair scores
    ``0.0`` (the empty-mask guard avoids a NumPy "mean of empty slice"
    warning and a ``nan``).
    """
    im = np.asarray(sheet.convert("RGBA"), dtype=np.int16)
    h, w, _ = im.shape
    cw = w // frames
    cells = [im[:, i * cw:(i + 1) * cw] for i in range(frames)]
    diffs = []
    for a, b in zip(cells, cells[1:]):
        m = (a[:, :, 3] > 10) | (b[:, :, 3] > 10)
        # Guard: a fully transparent frame pair leaves the mask empty;
        # np.mean of an empty slice warns and returns nan -- treat as 0.0.
        diffs.append(round(float(np.mean(np.abs(a[:, :, :3] - b[:, :, :3])[m]))
                           if m.any() else 0.0, 2))
    return diffs


def walk_stability(sheet, frames=4):
    """Head-top, foot and height spreads across the frames of a walk sheet.

    Raises :class:`ValidationError` on an empty frame.
    """
    im = np.asarray(sheet.convert("RGBA"))
    h, w, _ = im.shape
    cw = w // frames
    heads, feet, heights = [], [], []
    for i in range(frames):
        alpha = im[:, i * cw:(i + 1) * cw, 3] > 10
        ys, _ = np.where(alpha)
        if len(ys) == 0:
            raise ValidationError("empty walk frame")
        heads.append(int(ys.min()))
        feet.append(int(ys.max()))
        heights.append(int(ys.max()) - int(ys.min()))
    return {"head_top_spread": max(heads) - min(heads),
            "foot_y_spread": max(feet) - min(feet),
            "height_spread": max(heights) - min(heights)}


def _visible_bytes(image):
    """RGBA bytes with fully transparent pixels normalized to (0, 0, 0, 0).

    Transparent pixels carry arbitrary RGB residue (magenta from keying,
    black from a paste), so byte comparisons of raw RGBA would call two
    identical poses "different" (or vice versa) based on invisible
    pixels. Only pixels with alpha > 10 count as visible content.
    """
    arr = np.asarray(image.convert("RGBA")).copy()
    arr[arr[:, :, 3] <= 10] = [0, 0, 0, 0]
    return arr.tobytes()


def _validate_frames(img, fname, n_frames, is_walk, tolerances, entry, failures):
    """Frame-level checks for one walk/scene sheet."""
    cells = split_cells(img.convert("RGBA"), img.width // n_frames, img.height)
    if len(cells) != n_frames:
        failures.append(f"{fname}: {len(cells)} frames, expected {n_frames}")
    # Duplicate check on visible content only (see _visible_bytes).
    hashes = [_visible_bytes(c) for c in cells]
    if len(set(hashes)) != len(hashes):
        failures.append(f"{fname}: duplicate frames detected")
    for i, c in enumerate(cells):
        if np.asarray(c)[:, :, 3].max() == 0:
            failures.append(f"{fname}: frame {i + 1} is empty")
    entry["frame_diffs"] = frame_diffs(img.convert("RGBA"), n_frames)
    if min(entry["frame_diffs"]) < MIN_FRAME_DIFF:
        failures.append(f"{fname}: near-identical consecutive frames "
                        f"{entry['frame_diffs']} (minimum {MIN_FRAME_DIFF})")
    if is_walk:
        try:
            entry["walk_stability"] = walk_stability(img.convert("RGBA"), n_frames)
        except ValidationError as exc:
            failures.append(f"{fname}: {exc}")
            return
        entry["walk_stability_tolerances"] = dict(tolerances)
        st = entry["walk_stability"]
        if (st["head_top_spread"] > tolerances["head_top_spread"]
                or st["foot_y_spread"] > tolerances["foot_y_spread"]
                or st["height_spread"] > tolerances["height_spread"]):
            failures.append(f"{fname}: unstable walk {st} "
                            f"(tolerances {tolerances})")


def _scene_fixed_regions(im, geometry, cell_w, cell_h, n_states, failures):
    """Fixed-scenery stability across scene states.

    ``im`` is the whole scene sheet as an int16 RGBA array. Returns the
    ``scene_fixed_regions`` report dict. An empty/inverted region is a
    failure, never a silent 0.00.
    """
    g = geometry
    split_y = g["zone_split_y"]
    # Rectangles (y0, y1, x0, x1) inside ONE cell, from scene.geometry.
    # monitor_main: the arm-free part of the monitor (x >= monitor_stable_x).
    # The corner x monitor[0]..monitor_stable_x is the character-occlusion
    # zone (a celebrating arm passes there), so it is measured separately
    # below, not as fixed scenery. The monitor's POSITION is checked
    # geometrically instead (monitor top edge, below).
    regions = {
        "desk_front": (g["desk_line_y"], im.shape[0], 0, cell_w),
        "monitor_main": (g["monitor"][1], split_y, g["monitor_stable_x"], cell_w),
        # Plant check rect: the plant ONLY (leaves + pot). The full
        # plant_rect is the object rect used for layering and may contain
        # the character's forearm path, which legitimately moves.
        "plant": tuple(g.get("plant_check_rect", g["plant_rect"])[i] for i in (1, 3, 0, 2)),
        "notebook": (g["notebook"][1], g["desk_line_y"], g["notebook"][0], cell_w),
    }
    desk_diffs = {}
    for label, (y0, y1, x0, x1) in regions.items():
        # An empty/inverted region means the config geometry is wrong:
        # fail loudly instead of reporting a vacuous 0.00.
        if y1 <= y0 or x1 <= x0:
            failures.append(f"scene: {label} region is empty ({y0},{y1},{x0},{x1}) "
                            f"-- check scene.geometry")
            desk_diffs[label] = []
            continue
        # Compare RGB only where either cell is opaque; transparent pixels
        # carry meaningless RGB residue (keying-colour leftovers).
        diffs = []
        for i in range(1, n_states):
            a = im[y0:y1, x0:x1, :3]
            b = im[y0:y1, i * cell_w + x0:i * cell_w + x1, :3]
            m = (im[y0:y1, x0:x1, 3] > 200) | (im[y0:y1, i * cell_w + x0:i * cell_w + x1, 3] > 200)
            diffs.append(round(float(np.mean(np.abs(a - b)[m])) if m.any() else 0.0, 2))
        desk_diffs[label] = diffs
        # Hard-edged scenery (desk, monitor, notebook, keyboard): 0.5.
        # The plant is organic foliage with anti-aliased leaf edges and
        # keying fringe, so its documented tolerance is 2.0.
        limit = PLANT_REGION_LIMIT if label == "plant" else FIXED_REGION_LIMIT
        if max(diffs) > limit:
            failures.append(f"scene: {label} not stable across states: {diffs} "
                            f"(limit {limit})")
    # Keyboard band (split_y..desk_line_y, hands zone excluded): the desk
    # itself must be stable there.
    if g["hands_x"][0] <= 0:
        # No measurable band: the hands zone covers the full width, so a
        # 0.00 here would be vacuous (same class of bug as an empty
        # region). Record as n/a instead of a fake pass.
        desk_diffs["keyboard_left"] = "n/a (no band: hands_x starts at 0)"
    else:
        kb = []
        for i in range(1, n_states):
            a = im[split_y:g["desk_line_y"], 0:g["hands_x"][0], :3]
            b = im[split_y:g["desk_line_y"], i * cell_w:i * cell_w + g["hands_x"][0], :3]
            m = (im[split_y:g["desk_line_y"], 0:g["hands_x"][0], 3] > 200) | \
                (im[split_y:g["desk_line_y"], i * cell_w:i * cell_w + g["hands_x"][0], 3] > 200)
            kb.append(round(float(np.mean(np.abs(a - b)[m])) if m.any() else 0.0, 2))
        desk_diffs["keyboard_left"] = kb
        if max(kb) > FIXED_REGION_LIMIT:
            failures.append(f"scene: keyboard_left not stable across states: {kb}")
    # Monitor top-edge position per state, arm-free x range: must match
    # within 2 px. The accepted window comes from the character's own
    # geometry (monitor_top_y +/- margin), NOT a hardcoded calibration.
    mon_top_y = g.get("monitor_top_y", g["monitor"][1])
    lo, hi = g.get("monitor_top_y_range", [mon_top_y - 60, mon_top_y + 100])
    cx0, cx1 = g.get("monitor_top_check_x", [g.get("monitor_stable_x", g["monitor"][0]),
                                             cell_w - 40])
    tops = []
    for i in range(n_states):
        col_tops = []
        # Sample only the monitor's flat top (config x-range); the arm
        # and the stand/right edge are not the monitor top.
        for x in range(cx0, cx1, 10):
            col = im[:, i * cell_w + x, 3] > 10
            yy = np.where(col)[0]
            v = int(yy.min()) if len(yy) else None
            col_tops.append(v if (v is not None and lo <= v <= hi) else None)
        tops.append(col_tops)
    desk_diffs["monitor_top_edge"] = tops
    if not any(v is not None for row in tops for v in row):
        failures.append(f"scene: monitor top edge not found in any state "
                        f"(window {lo}-{hi}) -- check monitor_top_y / monitor_top_check_x")
    # Compare per sampled x across states: the edge may sit lower at a
    # rounded corner (same value in every state), which is not movement.
    for j in range(len(tops[0])):
        col_vals = [row[j] for row in tops if row[j] is not None]
        if col_vals and max(col_vals) - min(col_vals) > MONITOR_TOP_SPREAD:
            failures.append(f"scene: monitor top edge moved across states "
                            f"at sample {j}: {tops}")
            break
    # Occlusion corner (monitor[0]..monitor_stable_x): informational only --
    # a celebrating arm legitimately passes there, so it cannot be
    # pixel-identical by design.
    if g.get("monitor_corner"):
        x0, y0, x1, y1 = g["monitor_corner"]
        corner = [round(float(np.mean(np.abs(
            im[y0:y1, x0:x1] - im[y0:y1, i * cell_w + x0:i * cell_w + x1]))), 2)
            for i in range(1, n_states)]
        desk_diffs["monitor_corner_occlusion_info"] = corner
    return desk_diffs


def validate_asset_set(root, name, cfg=None):
    """Validate one delivered character folder. Returns ``(report, failures)``.

    ``report`` maps each expected file to its measurements, plus
    ``"scene_fixed_regions"`` when the character has a scene. ``failures``
    is a list of human-readable failure strings (empty means the set
    passed). Visual checks are never counted here.
    """
    root = Path(root)
    if cfg is None:
        cfg, _ = load_config(name, root)
    final_dir = root / "out" / name
    failures, report = [], {}
    expected = {}
    for direction in cfg["directions"]:
        expected[direction["file"]] = tuple(direction["sheet_size"])
    if "card" in cfg:
        expected[cfg["card"]["file"]] = tuple(cfg["card"]["size"])
    if "scene" in cfg:
        expected[cfg["scene"]["file"]] = tuple(cfg["scene"]["sheet_size"])
    by_file = {d["file"]: d for d in cfg["directions"]}
    keying_color = tuple(cfg["keying"]["color"])

    for fname, size in expected.items():
        path = final_dir / fname
        if not path.exists():
            failures.append(f"missing file: {fname}")
            continue
        try:
            img = Image.open(path)
            img.load()
        except Exception as exc:
            failures.append(f"{fname}: unreadable image ({exc})")
            continue
        a = np.asarray(img.convert("RGBA"))
        is_card = "card" in cfg and fname == cfg["card"]["file"]
        entry = {"size": list(img.size), "size_ok": img.size == size,
                 "mode": img.mode,
                 "transparent_pct": round(float(np.mean(a[:, :, 3] == 0)) * 100, 1)}
        if not entry["size_ok"]:
            failures.append(f"{fname}: size {img.size} != {size}")
        # Transparency (card exempt: decorative background allowed).
        if not is_card and entry["transparent_pct"] < MIN_TRANSPARENT_PCT:
            failures.append(f"{fname}: transparency only {entry['transparent_pct']}% "
                            f"(minimum {MIN_TRANSPARENT_PCT}%)")
        # Residual keying colour in opaque pixels: keying must have removed it.
        residue = int(np.sum((a[:, :, 3] > 10)
                             & (a[:, :, 0] == keying_color[0])
                             & (a[:, :, 1] == keying_color[1])
                             & (a[:, :, 2] == keying_color[2])))
        entry["keying_residue_px"] = residue
        if not is_card and residue > 0:
            failures.append(f"{fname}: {residue} px of residual keying colour "
                            f"{list(keying_color)} in opaque pixels")
        # Frames: count, empty, duplicates, diffs, walk stability.
        if not is_card:
            direction = by_file.get(fname)
            n_frames = direction["frames"] if direction else len(cfg["scene"]["states"])
            tolerances = cfg.get("walk_stability") or DEFAULT_WALK_STABILITY
            _validate_frames(img, fname, n_frames, direction is not None,
                             tolerances, entry, failures)
            # Enclosed transparency: holes/slits trapped inside a cell.
            # The card is exempt (it is not a sheet); walk and scene
            # sheets are checked cell by cell. Only regions that persist
            # across every cell of the sheet are reported: a hole in the
            # art is in every pose, a gap between moving parts is not
            # (see _persistent_enclosed_regions).
            per_cell_regions = [
                detect_enclosed_transparency(cell)
                for cell in split_cells(img.convert("RGBA"),
                                        img.width // n_frames, img.height)]
            entry["enclosed_transparency"] = []
            for i, region in _persistent_enclosed_regions(
                    per_cell_regions, img.width // n_frames):
                found = {"cell": i, "bbox": region["bbox"],
                         "pixels": region["pixels"]}
                if direction is None:
                    states = cfg.get("scene", {}).get("states", [])
                    found["state"] = states[i] if i < len(states) else None
                    where = f"state {i}"
                    if found["state"]:
                        where += f" ({found['state']})"
                    tail = "in the scene"
                    unit = "states"
                else:
                    where = f"frame {i + 1}"
                    tail = "in the frame"
                    unit = "frames"
                entry["enclosed_transparency"].append(found)
                failures.append(
                    f"{fname}: enclosed transparent region {region['pixels']} px "
                    f"at {region['bbox']} in {where} -- possible hole/slit {tail} "
                    f"(present in all {n_frames} {unit})")
        # Mirrored frame order: a mirror direction must be the mirror of
        # its source, cell by cell.
        direction = by_file.get(fname)
        if direction and "mirror_of" in direction:
            source = next(d for d in cfg["directions"] if d["name"] == direction["mirror_of"])
            source_path = final_dir / source["file"]
            if source_path.exists():
                right = Image.open(source_path).convert("RGBA")
                cw, ch = direction["cell"]
                rcells = split_cells(right, cw, ch)
                lcells = split_cells(img.convert("RGBA"), cw, ch)
                for i, (r, l) in enumerate(zip(rcells, lcells)):
                    if _visible_bytes(ImageOps.mirror(r)) != _visible_bytes(l):
                        failures.append(f"{fname}: frame {i + 1} is not the mirror "
                                        f"of {source['file']} frame {i + 1}")
        # Anchor: feet aligned across all walk cells.
        if direction:
            im = np.asarray(img.convert("RGBA"))
            cw = direction["cell"][0]
            feet = []
            for i in range(direction["frames"]):
                ys, _ = np.where(im[:, i * cw:(i + 1) * cw, 3] > 0)
                if len(ys):
                    feet.append(int(ys.max()))
            if not feet:
                failures.append(f"{fname}: no opaque pixels in any walk cell")
            else:
                if max(feet) - min(feet) > FOOT_ANCHOR_SPREAD:
                    failures.append(f"{fname}: foot anchor spread "
                                    f"{max(feet) - min(feet)} px (limit {FOOT_ANCHOR_SPREAD})")
                entry["foot_anchor_y"] = max(feet)
        report[fname] = entry

    # Fixed-element stability (scene): desk front + monitor/plant/notebook
    # regions identical across states.
    if "scene" in cfg:
        scene_file = cfg["scene"]["file"]
        scene_path = final_dir / scene_file
        if scene_path.exists():
            try:
                im = np.asarray(Image.open(scene_path).convert("RGBA"), dtype=np.int16)
                report["scene_fixed_regions"] = _scene_fixed_regions(
                    im, cfg["scene"]["geometry"], cfg["scene"]["cell"][0],
                    cfg["scene"]["cell"][1], len(cfg["scene"]["states"]), failures)
            except Exception as exc:
                failures.append(f"{scene_file}: could not measure fixed regions ({exc})")

    # Manifest consistency.
    manifest_path = final_dir / "manifest.json"
    if manifest_path.exists():
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            failures.append(f"manifest.json: unreadable ({exc})")
        else:
            for fname in expected:
                if fname not in manifest.get("assets", {}):
                    failures.append(f"manifest.json: missing asset {fname}")
    else:
        failures.append("manifest.json: missing")
    return report, failures


def validate_library(root):
    """Validate every character in ``<root>/out`` (folders with a manifest).

    Returns ``{character_name: [failures]}`` for the characters that failed
    (empty dict means the whole library passed). Characters without a
    manifest are skipped (they were never delivered).
    """
    from .deliverables import validate_deliverables  # deferred: avoids a cycle

    root = Path(root)
    out_dir = root / "out"
    all_failures = {}
    if not out_dir.is_dir():
        return all_failures
    for char_dir in sorted(out_dir.iterdir()):
        if not char_dir.is_dir() or not (char_dir / "manifest.json").exists():
            continue
        _, failures = validate_asset_set(root, char_dir.name)
        failures += validate_deliverables(root, char_dir.name)
        if failures:
            all_failures[char_dir.name] = failures
    return all_failures
