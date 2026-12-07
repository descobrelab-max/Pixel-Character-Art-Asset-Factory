"""Layered scene composition: one fixed scenery layer + character zone.

A scene sheet (e.g. a desk scene) holds several states of the same scene.
The scenery (desk, monitor, plant, notebook, keyboard) must be pixel
identical in every delivered state, but generated art drifts between
states. The fix, applied here:

1. :func:`build_scenery_layer` takes state 1, erases the character zone
   (see :func:`character_zone_mask`) to transparent, inpaints the erased
   desk band from the nearest horizontal neighbour *inside the keyboard
   band* (so the plant and the monitor can never bleed into the keyboard),
   and restores the monitor from a provably arm-free column range.
   The result is a standalone scenery layer, saved on its own for
   independent inspection.
2. :func:`layered_compose` pastes each state's character zone over that
   one shared scenery layer, so the scenery is identical by construction.

All geometry comes from the character config's ``scene.geometry``; nothing
is hardcoded here.
"""

import numpy as np
from PIL import Image

from .sheets import join_cells, split_cells

# Geometry keys character_zone_mask requires (besides the optional ones).
_REQUIRED_GEOMETRY_KEYS = (
    "desk_line_y",
    "monitor",
    "monitor_stable_x",
    "torso_x_max",
    "hands_x",
    "keyboard_x",
    "zone_split_y",
)


def binary_opening_3x3(mask):
    """Binary morphological opening with a 3x3 all-ones structuring element.

    Pure NumPy (erosion then dilation), border treated as False. Verified
    bit-identical to ``scipy.ndimage.binary_opening`` with
    ``structure=np.ones((3, 3))`` on random, sparse, dense, edge and
    degenerate masks (see ``tests/test_scenery.py``), which is why this
    package does not depend on SciPy.
    """
    mask = np.asarray(mask, dtype=bool)

    def erode(m):
        padded = np.pad(m, 1, mode="constant", constant_values=False)
        out = np.ones_like(m)
        for dy in range(3):
            for dx in range(3):
                out &= padded[dy:dy + m.shape[0], dx:dx + m.shape[1]]
        return out

    def dilate(m):
        padded = np.pad(m, 1, mode="constant", constant_values=False)
        out = np.zeros_like(m)
        for dy in range(3):
            for dx in range(3):
                out |= padded[dy:dy + m.shape[0], dx:dx + m.shape[1]]
        return out

    return dilate(erode(mask))


def character_zone_mask(alpha, geometry, rgb=None):
    """Mask of the character/effects zone inside one scene cell.

    ``alpha`` is the cell's alpha channel (2D array), ``geometry`` is the
    character config's ``scene.geometry`` dict, and ``rgb`` (optional) is
    the cell's RGB array. Without ``rgb`` the mask is purely geometric;
    with ``rgb``, object strips (monitor, plant, ...) only count
    character-like pixels, so the scenery itself stays in the desk layer.

    Geometric zone: everything above the monitor top; the torso band
    (``monitor_top`` .. ``zone_split_y``, x < ``torso_x_max``); the hands
    band (``zone_split_y`` .. ``desk_line_y``, ``hands_x`` range).
    ``fixed_rects`` are cut out of the zone (a fixed object in front of
    the character wins entirely); ``desk_only_rects`` are forced out of
    the final mask.
    """
    missing = [k for k in _REQUIRED_GEOMETRY_KEYS if k not in geometry]
    if missing:
        raise ValueError(f"scene.geometry: missing required key(s): {', '.join(missing)}")
    g = geometry
    h, w = alpha.shape
    split_y = g["zone_split_y"]
    zone = np.zeros((h, w), dtype=bool)
    zone_top = g.get("monitor_top_y", g["monitor"][1])
    zone[:zone_top, :] = True
    zone[zone_top:split_y, :g["torso_x_max"]] = True
    zone[split_y:g["desk_line_y"], g["hands_x"][0]:g["hands_x"][1]] = True
    # fixed_rects: rects where a fixed object sits IN FRONT of the
    # character -- the scenery layer wins entirely and the pose never
    # pastes over it.
    for x0, y0, x1, y1 in g.get("fixed_rects", []):
        zone[y0:y1, x0:x1] = False
    mask = (alpha > 10) & zone
    if rgb is not None:
        r, gg, b = rgb[..., 0].astype(int), rgb[..., 1].astype(int), rgb[..., 2].astype(int)
        # Dark sleeve (R > G): the character's dark clothing.
        sleeve = (r < 110) & (gg < 110) & (b < 110) & (r > gg + 3)
        # NOTE (dark-magenta reversal): do NOT exclude near-black
        # magenta-tinted pixels (e.g. RGB (27, 1, 29)) from this test.
        # Tried before: it punched transparent holes in the monitor's top
        # edge in later states, because those pixels are the monitor
        # bezel's dark outline and each pose must supply its own edge.
        # The correct workaround for a rect polluted by such pixels is
        # fixed_rects.
        skin = (r > 190) & (gg > 120) & (gg < 210) & (b > 90) & (b < 180)
        red = (r > 150) & (gg < 90) & (b < 90)
        # Warm brown leather (armor, bracers): r-g > 15, mid browns.
        # Green foliage (g > r) and the monitor screen (g > r) are not
        # warm, so they stay in the scenery layer. A handle is also warm
        # and therefore pose-supplied; its position is stable across poses.
        leather = (r >= 90) & (r <= 180) & (gg >= 60) & (gg <= 130) & (b < 100) & ((r - gg) > 15)
        # Bright gold (golden armor, crowns): warm and saturated, b stays low.
        # Green foliage (g > r) and the monitor screen (g > r) are not
        # gold, so they stay in the scenery layer.
        gold = (r > 170) & (gg > 110) & (b < 140) & ((r - gg) > 20)
        char_like = sleeve | skin | red | leather | gold
        # Object rects (from config): scenery that overlaps the geometric
        # zone (monitor strip, plant). Inside them only character-like
        # pixels count; the scenery itself stays in the desk layer.
        # Morphological opening (3x3) keeps large solid regions (arm) and
        # drops 1-2 px dark outlines (monitor bezel, pot rim), so they
        # are not mistaken for the character.
        strip = np.zeros((h, w), dtype=bool)
        strip[g.get("monitor_top_y", g["monitor"][1]):split_y, g["monitor"][0]:] = True
        for rect in g.get("object_rects", []):
            x0, y0, x1, y1 = rect
            strip[y0:y1, x0:x1] = True
        opened = binary_opening_3x3(char_like & strip)
        char_like = (char_like & ~strip) | opened
        mask = mask & (~strip | char_like)
        # desk_only_rects: scenery that is ALWAYS scenery (never in the
        # mask), e.g. the plant pot, where no character part ever reaches.
        for rect in g.get("desk_only_rects", []):
            x0, y0, x1, y1 = rect
            mask[y0:y1, x0:x1] = False
    return mask


def build_scenery_layer(scene_sheet, geometry, cell_w, cell_h):
    """Build the standalone scenery layer from state 1 of a scene sheet.

    State 1 with the character zone erased to transparent, then inpainted
    in the desk band (y >= ``zone_split_y``) by horizontal nearest
    neighbour, so no holes remain in the keyboard/wood. The inpaint donor
    range is restricted to the keyboard x-range, so plant leaves and the
    monitor can never bleed into the keyboard. The monitor is restored
    from state 1 for x >= ``monitor_stable_x``: that strip is provably
    arm-free, so the scenery layer carries a complete monitor,
    independent of any pose.
    """
    g = geometry
    cells = split_cells(scene_sheet, cell_w, cell_h)
    base = np.asarray(cells[0]).copy()
    mask = character_zone_mask(base[:, :, 3], g, base[:, :, :3])
    # Erase the character zone.
    base[mask] = [0, 0, 0, 0]
    # Inpaint erased pixels in the desk band (y >= split_y): the
    # keyboard/wood there is occluded by the hands in state 1. Fill each
    # erased pixel from the nearest non-erased pixel IN THE SAME ROW and
    # INSIDE the keyboard x-range.
    split_y = g["zone_split_y"]
    erased = mask & (np.arange(base.shape[0])[:, None] >= split_y)
    kx0, kx1 = g["keyboard_x"]
    for y in range(split_y, base.shape[0]):
        row_erased = erased[y]
        if not row_erased.any():
            continue
        xs = np.where(~row_erased)[0]
        xs = xs[(xs >= kx0) & (xs <= kx1)]
        if len(xs) == 0:
            continue
        for x in np.where(row_erased)[0]:
            nearest = xs[np.argmin(np.abs(xs - x))]
            base[y, x] = base[y, nearest]
    # Restore the monitor (screen + bezel) from state 1 for
    # x >= monitor_stable_x.
    orig = np.asarray(cells[0])
    msx = g.get("monitor_stable_x", g["monitor"][0])
    base[g["monitor"][1]:split_y, msx:] = orig[g["monitor"][1]:split_y, msx:]
    return Image.fromarray(base, "RGBA")


def layered_compose(scene_sheet, geometry, cell_w, cell_h, scenery_layer=None):
    """Compose a scene sheet: ONE scenery layer + each state's character zone.

    The scenery is pixel-identical in all states by construction. Returns
    the joined sheet (same size as the input).
    """
    g = geometry
    cells = split_cells(scene_sheet, cell_w, cell_h)
    if scenery_layer is None:
        scenery_layer = build_scenery_layer(scene_sheet, g, cell_w, cell_h)
    desk = np.asarray(scenery_layer)
    out = []
    for cell in cells:
        arr = np.asarray(cell)
        mask = character_zone_mask(arr[:, :, 3], g, arr[:, :, :3])
        comp = desk.copy()
        comp[mask] = arr[mask]
        out.append(Image.fromarray(comp, "RGBA"))
    return join_cells(out, cell_w, cell_h)
