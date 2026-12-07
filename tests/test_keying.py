"""Unit tests for background keying."""

import numpy as np
import pytest
from PIL import Image

from pixel_character_art_asset_factory.keying import key_background

MAGENTA = (255, 0, 255)


def _solid_bg_with_square(size=100, square=(30, 30, 70, 70), color=(40, 80, 180)):
    img = Image.new("RGB", (size, size), MAGENTA)
    px = img.load()
    for y in range(square[1], square[3]):
        for x in range(square[0], square[2]):
            px[x, y] = color
    return img


def test_removes_solid_background():
    keyed = key_background(_solid_bg_with_square(), MAGENTA, 40, 120)
    arr = np.asarray(keyed)
    assert keyed.mode == "RGBA"
    assert arr[0, 0, 3] == 0  # background corner is transparent
    assert arr[50, 50, 3] == 255  # square stays opaque
    assert tuple(arr[50, 50, :3]) == (40, 80, 180)


def test_transparent_pixels_keep_no_keying_colour_residue():
    # Opaque pixels must never be exactly the keying colour after keying.
    keyed = key_background(_solid_bg_with_square(), MAGENTA, 40, 120)
    arr = np.asarray(keyed)
    opaque = arr[:, :, 3] > 10
    residue = opaque & (arr[:, :, 0] == 255) & (arr[:, :, 1] == 0) & (arr[:, :, 2] == 255)
    assert not residue.any()


def test_despill_partial_alpha():
    # A 5x5 block of pixels at distance ~78 from magenta sits mid-tolerance:
    # partial alpha, and RGB despilled away from magenta. (A block, not a
    # single pixel, because the 1 px alpha erosion erases isolated pixels.)
    img = Image.new("RGB", (20, 20), MAGENTA)
    for y in range(8, 13):
        for x in range(8, 13):
            img.putpixel((x, y), (200, 0, 200))
    keyed = key_background(img, MAGENTA, 40, 120)
    r, g, b, a = np.asarray(keyed)[10, 10]
    dist = ((200 - 255) ** 2 + (200 - 255) ** 2) ** 0.5
    expected_alpha = (dist - 40) / (120 - 40)
    assert a == pytest.approx(expected_alpha * 255, abs=2)
    assert 0 < a < 255
    # Despill pushes the colour away from magenta (R and B drop from 200).
    assert r < 200 and b < 200
    assert r == pytest.approx(b, abs=2)


def test_tolerance_bounds():
    # Wide strips (not single pixels: the 1 px erosion erases isolated ones).
    # Inside tol_lo: fully transparent. Beyond tol_hi: fully opaque.
    img = Image.new("RGB", (40, 1), MAGENTA)
    for x in range(10, 20):
        img.putpixel((x, 0), (250, 0, 250))   # distance ~7 < 40
    for x in range(20, 30):
        img.putpixel((x, 0), (100, 0, 100))   # distance ~219 > 120
    for x in range(30, 40):
        img.putpixel((x, 0), (40, 80, 180))   # far away
    arr = np.asarray(key_background(img, MAGENTA, 40, 120))
    assert arr[0, 15, 3] == 0
    assert arr[0, 25, 3] == 255
    assert arr[0, 35, 3] == 255


def test_alpha_erosion_1px():
    # A 1 px wide opaque line is erased by the 1 px alpha erosion;
    # a 3 px wide line survives as 1 px.
    img = Image.new("RGB", (20, 20), MAGENTA)
    for y in range(20):
        img.putpixel((5, y), (40, 80, 180))          # 1 px line
        for x in (10, 11, 12):
            img.putpixel((x, y), (40, 80, 180))      # 3 px line
    arr = np.asarray(key_background(img, MAGENTA, 40, 120))
    assert arr[:, 5, 3].max() == 0
    assert arr[:, 11, 3].min() == 255
    assert arr[:, 10, 3].max() == 0
    assert arr[:, 12, 3].max() == 0
