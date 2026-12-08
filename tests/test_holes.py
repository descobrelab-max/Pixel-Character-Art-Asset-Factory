"""Tests for enclosed-transparency (hole/slit) detection.

The check has two layers, and the tests keep them separate:

* :func:`detect_enclosed_transparency` works on ONE cell: it reports
  transparent components that do not touch the cell border (8-connected).
  A natural gap between body parts IS enclosed in a single pose, so the
  single-cell function honestly reports it -- see
  :func:`test_detect_single_cell_leg_gap_is_enclosed`.
* :func:`validate_asset_set` only FAILS on regions that persist across
  every pose of the sheet (see ``_persistent_enclosed_regions``): a hole
  in the art is in every frame/state, a gap between moving parts opens
  and closes as the parts move.
"""

import pytest
from PIL import Image, ImageDraw

import synth
from pixel_character_art_asset_factory.keying import key_background
from pixel_character_art_asset_factory.sheets import split_cells
from pixel_character_art_asset_factory.validation import (
    _persistent_enclosed_regions,
    detect_enclosed_transparency,
    validate_asset_set,
)


def _opaque_cell(w=200, h=200, color=(40, 80, 180, 255)):
    """A fully opaque cell."""
    return Image.new("RGBA", (w, h), color)


def _punch(cell, box):
    """Make the PIL-exclusive ``box`` fully transparent.

    Drawn on the alpha channel only (PIL rectangles are inclusive of
    the second point, so the box is shrunk by one there); the RGB is
    left untouched, like the residue keying leaves behind.
    """
    alpha = cell.split()[3]
    d = ImageDraw.Draw(alpha)
    d.rectangle([box[0], box[1], box[2] - 1, box[3] - 1], fill=0)
    cell.putalpha(alpha)
    return cell


def test_detect_hole_reports_bbox_and_pixels():
    cell = _punch(_opaque_cell(), (80, 60, 120, 100))
    assert detect_enclosed_transparency(cell) == [
        {"bbox": [80, 60, 120, 100], "pixels": 1600}]


def test_detect_thin_slit():
    """A 3 px wide, 30 px long slit surrounded by opaque is detected."""
    cell = _punch(_opaque_cell(), (50, 100, 53, 130))
    assert detect_enclosed_transparency(cell) == [
        {"bbox": [50, 100, 53, 130], "pixels": 90}]


def test_detect_threshold_is_inclusive():
    """A 5x5 px pinhole is exactly the 25 px minimum, so it is reported."""
    cell = _punch(_opaque_cell(), (90, 90, 95, 95))
    assert detect_enclosed_transparency(cell) == [
        {"bbox": [90, 90, 95, 95], "pixels": 25}]


def test_detect_ignores_sub_threshold_speck():
    """A 2x2 px speck (keying noise) stays below the 25 px minimum."""
    cell = _punch(_opaque_cell(), (90, 90, 92, 92))
    assert detect_enclosed_transparency(cell) == []


def test_detect_ignores_border_touching_transparency():
    """A notch open to the top border is legitimate background."""
    cell = _punch(_opaque_cell(), (80, 0, 120, 60))
    assert detect_enclosed_transparency(cell) == []
    assert detect_enclosed_transparency(
        Image.new("RGBA", (200, 200), (0, 0, 0, 0))) == []


def test_detect_ignores_diagonal_leak():
    """A hole connected to the border only through a 1 px diagonal chain
    is NOT enclosed: in pixel art a diagonal line is continuous, so the
    hole leaks out. (4-connectivity would wrongly report it.)"""
    cell = _punch(_opaque_cell(), (80, 60, 120, 100))
    alpha = cell.split()[3]
    d = ImageDraw.Draw(alpha)
    d.line([(119, 99), (199, 179)], fill=0, width=1)
    cell.putalpha(alpha)
    assert detect_enclosed_transparency(cell) == []


def test_detect_ignores_natural_gap_touching_border():
    """A gap between arm and torso that opens to the bottom border is
    legitimate background, even though the arm and torso nearly close it."""
    cell = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    d = ImageDraw.Draw(cell)
    d.rectangle([60, 40, 140, 180], fill=(40, 80, 180, 255))  # torso
    d.line([50, 50, 40, 150], fill=(40, 80, 180, 255), width=12)  # arm
    d.ellipse([34, 144, 46, 156], fill=(235, 190, 150, 255))  # hand
    assert detect_enclosed_transparency(cell) == []


def test_detect_multiple_holes_sorted():
    cell = _opaque_cell()
    _punch(cell, (150, 150, 170, 170))  # 20x20 = 400 px, lower-right
    _punch(cell, (20, 20, 50, 40))  # 30x20 = 600 px, upper-left
    assert detect_enclosed_transparency(cell) == [
        {"bbox": [20, 20, 50, 40], "pixels": 600},
        {"bbox": [150, 150, 170, 170], "pixels": 400},
    ]


def test_detect_empty_and_opaque_cells():
    assert detect_enclosed_transparency(
        Image.new("RGBA", (200, 200), (0, 0, 0, 0))) == []
    assert detect_enclosed_transparency(_opaque_cell()) == []


def test_detect_single_cell_leg_gap_is_enclosed():
    """Documents the layering: the single-cell detector DOES report the
    synthetic walk's between-legs gap (it is genuinely enclosed in that
    cell -- the feet overlap and close it). It is the cross-pose
    persistence filter in validate_asset_set that keeps it out of
    failures, not the detector pretending it is background."""
    sheet = key_background(synth.draw_walk_sheet(800, 800, 4, 744),
                           (255, 0, 255), 40, 120)
    cells = split_cells(sheet, 800, 800)
    assert detect_enclosed_transparency(cells[2]) == [
        {"bbox": [380, 463, 422, 717], "pixels": 8668}]
    assert detect_enclosed_transparency(cells[0]) == []


def test_persistent_regions_requires_match_in_every_cell():
    per_cell = [
        [{"bbox": [10, 10, 50, 50], "pixels": 1600}],
        [{"bbox": [12, 10, 52, 50], "pixels": 1600}],
        [{"bbox": [10, 12, 50, 52], "pixels": 1600}],
        [{"bbox": [11, 11, 51, 51], "pixels": 1600}],
    ]
    kept = _persistent_enclosed_regions(per_cell, 800)
    assert [i for i, _ in kept] == [0, 1, 2, 3]
    # The gap is gone in the last pose: it is a property of the pose,
    # not of the art, so nothing persists.
    per_cell[3] = []
    assert _persistent_enclosed_regions(per_cell, 800) == []


def _process(synth_project):
    """Process the synthetic project and write its manifest (as in
    test_validation.py); returns ``(root, name, cfg)``."""
    from pixel_character_art_asset_factory.manifests import write_manifest
    from pixel_character_art_asset_factory.processing import process_character
    root, name, cfg = synth_project
    process_character(root, name)
    report, _ = validate_asset_set(root, name, cfg)
    write_manifest(root, name, cfg, report)
    return root, name, cfg


def test_validate_asset_set_passes_synthetic_project(synth_project):
    """No false positives: the synthetic project's walk leg gaps
    (genuinely enclosed in their cells) and its desk scene pass,
    because neither persists across every pose."""
    root, name, cfg = _process(synth_project)
    report, failures = validate_asset_set(root, name, cfg)
    assert failures == [], failures
    for fname in ("walk-right.png", "walk-left.png", "walk-front.png",
                  "walk-back.png", "desk.png"):
        assert report[fname]["enclosed_transparency"] == [], fname


def test_validate_asset_set_fails_persistent_hole_in_scene(synth_project):
    """A hole punched in the desk front of ALL FOUR states is a defect
    in the (fixed) scenery: it fails, with the location, size, state
    and report entry for every state."""
    root, name, cfg = _process(synth_project)
    desk = Image.open(root / "out" / name / "desk.png")
    for i in range(4):
        _punch(desk, (i * 660 + 300, 750, i * 660 + 340, 780))
    desk.save(root / "out" / name / "desk.png")
    report, failures = validate_asset_set(root, name, cfg)
    assert any("desk.png: enclosed transparent region 1200 px "
               "at [300, 750, 340, 780] in state 0 (working)" in f
               for f in failures), failures
    assert any("in state 3 (celebrating)" in f and "desk.png" in f
               for f in failures), failures
    regions = report["desk.png"]["enclosed_transparency"]
    assert [(r["cell"], r["state"], r["pixels"]) for r in regions] == [
        (0, "working", 1200), (1, "thinking", 1200),
        (2, "alert", 1200), (3, "celebrating", 1200)]


def test_validate_asset_set_ignores_single_state_hole(synth_project):
    """A hole in ONE state only is a property of that pose (here: a gap
    the arm leaves in the working pose), not a hole in the art, so the
    enclosed-transparency check does not fail it."""
    root, name, cfg = _process(synth_project)
    desk = Image.open(root / "out" / name / "desk.png")
    _punch(desk, (300, 750, 340, 780))  # state 0 only
    desk.save(root / "out" / name / "desk.png")
    report, failures = validate_asset_set(root, name, cfg)
    assert not any("enclosed transparent region" in f for f in failures), failures
    assert report["desk.png"]["enclosed_transparency"] == []


def test_validate_asset_set_fails_persistent_hole_in_walk(synth_project):
    """A hole punched in the torso of ALL FOUR walk frames is a defect
    in the character: it fails, with the location, size and frame for
    every frame."""
    root, name, cfg = _process(synth_project)
    front = Image.open(root / "out" / name / "walk-front.png")
    for i in range(4):
        _punch(front, (i * 800 + 360, 250, i * 800 + 400, 290))
    front.save(root / "out" / name / "walk-front.png")
    report, failures = validate_asset_set(root, name, cfg)
    assert any("walk-front.png: enclosed transparent region 1600 px "
               "at [360, 250, 400, 290] in frame 1" in f
               for f in failures), failures
    regions = report["walk-front.png"]["enclosed_transparency"]
    assert [(r["cell"], r["pixels"]) for r in regions] == [
        (0, 1600), (1, 1600), (2, 1600), (3, 1600)]
