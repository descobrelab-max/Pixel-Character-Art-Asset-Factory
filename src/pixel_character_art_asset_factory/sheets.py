"""Sprite-sheet layout: split, join, align, pad, crop.

A sheet is a horizontal strip of equal cells (one walk frame or one scene
state per cell). Nothing here resamples: cells are only cut, pasted, padded
(with a solid colour) or cropped, so no character pixel is ever distorted.
"""

from PIL import Image, ImageOps


def split_cells(sheet, cell_w, cell_h):
    """Split a sheet into its cells (left to right)."""
    n = sheet.width // cell_w
    return [sheet.crop((i * cell_w, 0, (i + 1) * cell_w, cell_h)) for i in range(n)]


def join_cells(cells, cell_w, cell_h):
    """Join cells back into one horizontal sheet."""
    sheet = Image.new("RGBA", (cell_w * len(cells), cell_h), (0, 0, 0, 0))
    for i, cell in enumerate(cells):
        sheet.paste(cell, (i * cell_w, 0))
    return sheet


def align_cells(cells, cell_w, cell_h, foot_anchor_y=None):
    """Center each cell horizontally on its content and align all feet.

    Every cell is re-pasted so the horizontal centre of its opaque content
    sits at the centre of the cell and the bottom of its opaque content
    (the feet) sits at ``foot_anchor_y``. When ``foot_anchor_y`` is None,
    the lowest foot among the cells is used as the anchor.

    Returns ``(aligned_cells, foot_anchor_y)``.
    """
    bboxes = [cell.getbbox() for cell in cells]
    if foot_anchor_y is None:
        present = [bbox[3] for bbox in bboxes if bbox]
        if not present:
            raise ValueError("align_cells: all cells are empty, no foot anchor to derive")
        foot_anchor_y = max(present)
    aligned = []
    for cell, bbox in zip(cells, bboxes):
        new = Image.new("RGBA", (cell_w, cell_h), (0, 0, 0, 0))
        if bbox:
            cx = (bbox[0] + bbox[2]) // 2
            new.paste(cell, (cell_w // 2 - cx, foot_anchor_y - bbox[3]))
        aligned.append(new)
    return aligned, foot_anchor_y


def mirror_cells(cells):
    """Mirror each cell horizontally, preserving frame order."""
    return [ImageOps.mirror(cell) for cell in cells]


def pad_cell(image, cell_w, cell_h, fill=(0, 0, 0, 0)):
    """Pad one image into a cell of exactly ``(cell_w, cell_h)``.

    The image is centred; if it is larger than the cell it is cropped
    (centred crop). Never resampled.
    """
    image = image.convert("RGBA")
    canvas = Image.new("RGBA", (cell_w, cell_h), fill)
    if image.width <= cell_w and image.height <= cell_h:
        canvas.paste(image, ((cell_w - image.width) // 2, (cell_h - image.height) // 2))
        return canvas
    left = max(0, (image.width - cell_w) // 2)
    top = max(0, (image.height - cell_h) // 2)
    cropped = image.crop((left, top, left + cell_w, top + cell_h))
    canvas.paste(cropped, (0, 0))
    return canvas


def pad_sheet_to_grid(sheet, cell_w, cell_h, fill=(0, 0, 0, 0)):
    """Pad a sheet so its width is a whole number of ``cell_w`` cells.

    The height is left unchanged. A sheet that is already on the grid is
    returned unchanged.
    """
    sheet = sheet.convert("RGBA")
    n = -(-sheet.width // cell_w)  # ceil division
    target_w = n * cell_w
    if target_w == sheet.width:
        return sheet
    canvas = Image.new("RGBA", (target_w, sheet.height), fill)
    canvas.paste(sheet, (0, 0))
    return canvas


def normalize_sheet_size(sheet, expected_size, fill):
    """Return *sheet* at exactly ``expected_size`` (pad or crop, no resample).

    Sheets that arrive smaller than configured are padded with ``fill``
    (normally the keying colour, so the padding keys out to transparent);
    sheets that arrive larger are cropped from the top-left corner.
    A sheet that already has the expected size is returned unchanged.
    """
    exp_w, exp_h = expected_size
    if sheet.size == (exp_w, exp_h):
        return sheet
    canvas = Image.new(sheet.mode, (exp_w, exp_h), fill)
    paste_w = min(sheet.width, exp_w)
    paste_h = min(sheet.height, exp_h)
    canvas.paste(sheet.crop((0, 0, paste_w, paste_h)), (0, 0))
    return canvas
