"""Unit tests for scenery: binary opening, the character-zone mask, the
scenery layer and layered composition."""

import numpy as np
import pytest
from PIL import Image

import synth
from pixel_character_art_asset_factory.keying import key_background
from pixel_character_art_asset_factory.scenery import (
    binary_opening_3x3,
    build_scenery_layer,
    character_zone_mask,
    layered_compose,
)
from pixel_character_art_asset_factory.sheets import split_cells

GEO = synth.example_geometry()
MAGENTA = (255, 0, 255)


def _keyed_scene():
    sheet = synth.draw_scene_sheet(GEO, 660, 864, 4)
    return key_background(sheet, MAGENTA, 40, 120)


def test_binary_opening_matches_scipy():
    pytest.importorskip("scipy")
    from scipy import ndimage
    rng = np.random.default_rng(7)
    cases = {
        "random 30%": rng.random((200, 300)) < 0.3,
        "random 70%": rng.random((200, 300)) < 0.7,
        "all false": np.zeros((50, 50), dtype=bool),
        "all true": np.ones((50, 50), dtype=bool),
        "single pixel": np.eye(1, dtype=bool),
        "thin 1px line": np.zeros((20, 20), dtype=bool),
        "checkerboard": (np.indices((40, 40)).sum(axis=0) % 2 == 0),
        "border ring": np.zeros((30, 30), dtype=bool),
        "block with hole": np.ones((40, 40), dtype=bool),
    }
    cases["thin 1px line"][10, :] = True
    cases["border ring"][[0, -1], :] = True
    cases["border ring"][:, [0, -1]] = True
    cases["block with hole"][15:25, 15:25] = False
    struct = np.ones((3, 3), dtype=bool)
    for name, mask in cases.items():
        expected = ndimage.binary_opening(mask, structure=struct)
        assert np.array_equal(binary_opening_3x3(mask), expected), name


def test_binary_opening_removes_thin_lines_keeps_blocks():
    thin = np.zeros((20, 20), dtype=bool)
    thin[10, :] = True
    assert not binary_opening_3x3(thin).any()
    # A solid block is a union of 3x3 blocks, so opening preserves it.
    block = np.zeros((20, 20), dtype=bool)
    block[5:12, 5:12] = True
    assert np.array_equal(binary_opening_3x3(block), block)
    # ... while a 1 px spike sticking out of a block is removed.
    spiked = block.copy()
    spiked[4, 8] = True
    opened = binary_opening_3x3(spiked)
    assert not opened[4, 8]
    assert opened[8, 8]


def test_character_zone_mask_geometric_without_rgb():
    alpha = np.zeros((864, 660), dtype=np.uint8)
    alpha[100:800, 100:600] = 255
    mask = character_zone_mask(alpha, GEO)
    # Above the monitor top everything counts; below the desk line nothing.
    assert mask[100, 300]
    assert mask[400, 300]  # torso band, x < torso_x_max
    assert not mask[650, 500]  # hands band ends at x=450
    assert mask[650, 300]  # hands band
    assert not mask[750, 300]  # below the desk line: no zone


def test_character_zone_mask_excludes_monitor_and_plant():
    sheet = _keyed_scene()
    cell = np.asarray(split_cells(sheet, 660, 864)[0])
    mask = character_zone_mask(cell[:, :, 3], GEO, cell[:, :, :3])
    # Monitor screen (black, and green code lines) is scenery, not character.
    assert not mask[450, 500]
    assert not mask[460, 500]
    # Plant leaves (green) inside the plant object rect are scenery.
    # (580, 50) is inside the torso band, the plant rect, and a leaf.
    assert not mask[580, 50]
    # The character torso (dark sleeve) IS in the mask.
    assert mask[400, 280]
    # The desk front (below the desk line) is never in the mask.
    assert not mask[800, 300]


def test_dark_magenta_pixels_count_as_character():
    """Regression test for the dark-magenta reversal: near-black
    magenta-tinted pixels (e.g. RGB (27, 1, 29)) must NOT be excluded
    from the sleeve test -- they are the monitor bezel's dark outline,
    and excluding them punched transparent holes in the monitor edge."""
    alpha = np.zeros((864, 660), dtype=np.uint8)
    rgb = np.zeros((864, 660, 3), dtype=np.uint8)
    # A solid 7x7 block of dark-magenta pixels inside the monitor strip.
    alpha[400:407, 500:507] = 255
    rgb[400:407, 500:507] = [27, 1, 29]
    mask = character_zone_mask(alpha, GEO, rgb)
    assert mask[403, 503]  # interior survives the 3x3 opening
    # ... while a single isolated pixel does not (opening drops 1-2 px).
    alpha2 = np.zeros((864, 660), dtype=np.uint8)
    rgb2 = np.zeros((864, 660, 3), dtype=np.uint8)
    alpha2[403, 503] = 255
    rgb2[403, 503] = [27, 1, 29]
    assert not character_zone_mask(alpha2, GEO, rgb2)[403, 503]


def test_character_zone_mask_requires_geometry_keys():
    alpha = np.zeros((10, 10), dtype=np.uint8)
    with pytest.raises(ValueError, match="zone_split_y"):
        character_zone_mask(alpha, {"desk_line_y": 8})


def test_build_scenery_layer_removes_character():
    sheet = _keyed_scene()
    layer = build_scenery_layer(sheet, GEO, 660, 864)
    arr = np.asarray(layer)
    # Where the character's torso was in state 1, the layer is transparent.
    assert arr[400, 280, 3] == 0
    # The monitor (right part, restored from state 1) is present.
    assert arr[450, 550, 3] > 0
    # The desk front is present.
    assert arr[800, 300, 3] > 0


def test_build_scenery_layer_inpaints_keyboard_band():
    sheet = _keyed_scene()
    layer = build_scenery_layer(sheet, GEO, 660, 864)
    arr = np.asarray(layer)
    # In the desk band (y >= split_y) inside the keyboard x-range there
    # must be no transparent holes left by the erased character zone.
    band = arr[600:700, 110:460]
    assert (band[:, :, 3] > 0).mean() > 0.99


def test_layered_compose_desk_identical_across_states():
    sheet = _keyed_scene()
    composed = layered_compose(sheet, GEO, 660, 864)
    arr = np.asarray(composed, dtype=np.int16)
    desk_diffs = []
    for i in range(1, 4):
        a = arr[700:, 0:660, :3]
        b = arr[700:, i * 660:i * 660 + 660, :3]
        m = (arr[700:, 0:660, 3] > 200) | (arr[700:, i * 660:i * 660 + 660, 3] > 200)
        desk_diffs.append(float(np.mean(np.abs(a - b)[m])) if m.any() else 0.0)
    assert desk_diffs == [0.0, 0.0, 0.0]


def test_layered_compose_character_differs_across_states():
    from pixel_character_art_asset_factory.validation import frame_diffs
    sheet = _keyed_scene()
    composed = layered_compose(sheet, GEO, 660, 864)
    diffs = frame_diffs(composed, 4)
    assert min(diffs) >= 10.0, diffs
