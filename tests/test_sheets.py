"""Unit tests for sheet layout: split / join / align / pad / normalize."""

import numpy as np
import pytest
from PIL import Image

from pixel_character_art_asset_factory.sheets import (
    align_cells,
    join_cells,
    mirror_cells,
    normalize_sheet_size,
    pad_cell,
    pad_sheet_to_grid,
    split_cells,
)


def _cell_with_dot(cell_w, cell_h, dot, color=(40, 80, 180, 255)):
    img = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
    img.putpixel(dot, color)
    return img


def test_split_join_roundtrip():
    cells = [_cell_with_dot(50, 40, (10 + i, 20)) for i in range(4)]
    sheet = join_cells(cells, 50, 40)
    assert sheet.size == (200, 40)
    back = split_cells(sheet, 50, 40)
    assert len(back) == 4
    for original, restored in zip(cells, back):
        assert np.asarray(original).tobytes() == np.asarray(restored).tobytes()


def test_align_cells_foot_anchor():
    # Content sits at different heights; after aligning, every foot is at
    # the anchor and every content centre is at the cell centre.
    cells = [
        _cell_with_dot(100, 100, (20, 30)),
        _cell_with_dot(100, 100, (80, 70)),
        _cell_with_dot(100, 100, (50, 50)),
    ]
    aligned, foot = align_cells(cells, 100, 100, foot_anchor_y=90)
    assert foot == 90
    for cell in aligned:
        arr = np.asarray(cell)
        ys, xs = np.where(arr[:, :, 3] > 0)
        assert ys.max() == 89  # foot lands at anchor - 1 (bbox is exclusive)
        assert (xs.min() + xs.max()) // 2 == 50  # centred on the cell centre


def test_align_cells_derived_anchor():
    cells = [_cell_with_dot(100, 100, (10, 30)), _cell_with_dot(100, 100, (10, 60))]
    _, foot = align_cells(cells, 100, 100)
    assert foot == 61  # max bbox bottom (exclusive)


def test_align_cells_empty_raises():
    empty = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
    with pytest.raises(ValueError):
        align_cells([empty, empty], 50, 50)


def test_mirror_cells_preserves_order():
    cells = [_cell_with_dot(60, 40, (5 + 10 * i, 10)) for i in range(3)]
    mirrored = mirror_cells(cells)
    assert len(mirrored) == 3
    for original, flipped in zip(cells, mirrored):
        arr = np.asarray(flipped)
        ys, xs = np.where(arr[:, :, 3] > 0)
        assert xs.min() == 60 - 1 - np.where(np.asarray(original)[:, :, 3] > 0)[1].max()


def test_pad_cell_smaller_centres_content():
    small = Image.new("RGBA", (10, 6), (40, 80, 180, 255))
    padded = pad_cell(small, 20, 20)
    assert padded.size == (20, 20)
    arr = np.asarray(padded)
    assert arr[0, 0, 3] == 0
    assert arr[7, 5, 3] == 255  # centred: (20-10)//2=5, (20-6)//2=7


def test_pad_cell_larger_crops():
    big = Image.new("RGBA", (40, 40), (40, 80, 180, 255))
    padded = pad_cell(big, 20, 20)
    assert padded.size == (20, 20)
    assert np.asarray(padded)[:, :, 3].min() == 255


def test_pad_sheet_to_grid():
    sheet = Image.new("RGBA", (130, 40), (0, 0, 0, 0))
    padded = pad_sheet_to_grid(sheet, 50, 40)
    assert padded.size == (150, 40)
    assert pad_sheet_to_grid(Image.new("RGBA", (150, 40)), 50, 40).size == (150, 40)


def test_normalize_sheet_size_pads_with_fill():
    sheet = Image.new("RGB", (90, 80), (10, 20, 30))
    out = normalize_sheet_size(sheet, (100, 100), (255, 0, 255))
    assert out.size == (100, 100)
    assert out.getpixel((0, 0)) == (10, 20, 30)
    assert out.getpixel((95, 95)) == (255, 0, 255)


def test_normalize_sheet_size_crops_top_left():
    sheet = Image.new("RGB", (120, 110), (10, 20, 30))
    out = normalize_sheet_size(sheet, (100, 100), (255, 0, 255))
    assert out.size == (100, 100)
    assert out.getpixel((99, 99)) == (10, 20, 30)


def test_normalize_sheet_size_unchanged_when_exact():
    sheet = Image.new("RGB", (100, 100), (10, 20, 30))
    assert normalize_sheet_size(sheet, (100, 100), (255, 0, 255)).size == (100, 100)
