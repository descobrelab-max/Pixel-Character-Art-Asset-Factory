"""Unit tests for validation: frame diffs, walk stability, asset sets."""

import json
import warnings

import numpy as np
import pytest
from PIL import Image

import synth
from pixel_character_art_asset_factory.keying import key_background
from pixel_character_art_asset_factory.validation import frame_diffs, validate_asset_set, walk_stability
from pixel_character_art_asset_factory.errors import ValidationError


def _transparent_sheet(w=400, h=100, frames=4):
    return Image.new("RGBA", (w, h), (0, 0, 0, 0))


def test_frame_diffs_transparent_pair_is_zero_without_warning():
    sheet = _transparent_sheet()
    with warnings.catch_warnings():
        warnings.simplefilter("error")  # a NumPy "mean of empty slice" would fail here
        assert frame_diffs(sheet, 4) == [0.0, 0.0, 0.0]


def test_frame_diffs_distinct_frames_positive():
    sheet = key_background(synth.draw_walk_sheet(400, 400, 4, 372),
                           (255, 0, 255), 40, 120)
    diffs = frame_diffs(sheet, 4)
    assert len(diffs) == 3
    assert min(diffs) >= 10.0, diffs


def test_duplicate_check_ignores_transparent_rgb_residue(tmp_path):
    """Regression test: two frames that are identical in visible content
    but differ in the RGB of transparent pixels must still count as
    duplicates. (The shipped slime fixture had this bug: frames 1 and 3
    were the same pose, differing only in transparent-pixel RGB left by
    keying vs. pasting, and a raw byte hash missed it.)"""
    from pixel_character_art_asset_factory.config import validate_config
    from pixel_character_art_asset_factory.processing import process_character
    from pixel_character_art_asset_factory.manifests import write_manifest

    root = tmp_path / "project"
    name = "dup"
    cfg = validate_config({
        "version": 1, "name": name,
        "keying": {"color": [255, 0, 255], "tolerance": [40, 120]},
        "directions": [{"name": "right", "file": "walk-right.png",
                        "cell": [200, 200], "sheet_size": [800, 200], "frames": 4}],
        "foot_anchor_y": 168,
        "card": {"file": "card.png", "size": [200, 175]},
    })
    (root / "configs").mkdir(parents=True)
    (root / "configs" / f"{name}.json").write_text(
        json.dumps(cfg), encoding="utf-8")
    raw = root / "characters" / name / "raw"
    raw.mkdir(parents=True)
    # Frames 1 and 3 are the same pose; frame 3 is only shifted, which the
    # foot-anchor alignment erases.
    base = synth.draw_walk_sheet(200, 200, 4, 168)
    shifted = base.copy()
    cell3 = base.crop((600, 0, 800, 200))
    shifted.paste(cell3, (200, 0))  # frame 1 := frame 3 (same pose)
    shifted.save(raw / "walk-right.webp", "WEBP", lossless=True)
    synth.draw_card(200, 175, "Dup").save(raw / "card.png")
    process_character(root, name)
    report, _ = validate_asset_set(root, name, cfg)
    write_manifest(root, name, cfg, report)
    _, failures = validate_asset_set(root, name, cfg)
    assert any("duplicate frames" in f for f in failures), failures


def test_walk_stability_stable_character():
    sheet = key_background(synth.draw_walk_sheet(400, 400, 4, 372),
                           (255, 0, 255), 40, 120)
    st = walk_stability(sheet, 4)
    # Head and feet never move by design; 1 px of keying erosion may shift
    # a bbox edge, so the strict tolerances (head 2, foot 1, height 2) apply.
    assert st["head_top_spread"] <= 2
    assert st["foot_y_spread"] <= 1
    assert st["height_spread"] <= 2


def test_walk_stability_raises_on_empty_frame():
    sheet = Image.new("RGBA", (400, 100), (0, 0, 0, 0))
    with pytest.raises(ValidationError, match="empty walk frame"):
        walk_stability(sheet, 4)


def test_validate_asset_set_passes_synthetic(synth_project, tmp_path):
    root, name, cfg = synth_project
    from pixel_character_art_asset_factory.processing import process_character
    from pixel_character_art_asset_factory.manifests import write_manifest
    process_character(root, name)
    report, _ = validate_asset_set(root, name, cfg)
    write_manifest(root, name, cfg, report)
    report, failures = validate_asset_set(root, name, cfg)
    assert failures == [], failures
    assert set(report) >= {"walk-right.png", "walk-left.png", "walk-front.png",
                           "walk-back.png", "desk.png", "card.png"}
    assert report["desk.png"]["frame_diffs"] and min(report["desk.png"]["frame_diffs"]) >= 10
    assert report["scene_fixed_regions"]["desk_front"] == [0.0, 0.0, 0.0]
    assert report["scene_fixed_regions"]["monitor_main"] == [0.0, 0.0, 0.0]
    # Feet land at the anchor; the measured max opaque row is anchor - 1
    # (PIL bboxes are exclusive at the bottom).
    assert report["walk-right.png"]["foot_anchor_y"] == 743


def test_validate_asset_set_fails_wrong_size(synth_project):
    root, name, cfg = synth_project
    from pixel_character_art_asset_factory.processing import process_character
    from pixel_character_art_asset_factory.manifests import write_manifest
    process_character(root, name)
    report, _ = validate_asset_set(root, name, cfg)
    write_manifest(root, name, cfg, report)
    # Corrupt one asset: wrong size.
    bad = Image.new("RGBA", (100, 100), (0, 0, 0, 0))
    bad.save(root / "out" / name / "walk-right.png")
    _, failures = validate_asset_set(root, name, cfg)
    assert failures, "wrong-size asset must fail validation"
    assert any("walk-right.png" in f and "size" in f for f in failures)


def test_validate_asset_set_fails_duplicate_frames(synth_project):
    root, name, cfg = synth_project
    from pixel_character_art_asset_factory.processing import process_character
    from pixel_character_art_asset_factory.manifests import write_manifest
    process_character(root, name)
    report, _ = validate_asset_set(root, name, cfg)
    write_manifest(root, name, cfg, report)
    # Duplicate frame 1 over frame 2 of the front walk.
    front = Image.open(root / "out" / name / "walk-front.png")
    cells = [front.crop((i * 800, 0, (i + 1) * 800, 800)) for i in range(4)]
    sheet = Image.new("RGBA", (3200, 800), (0, 0, 0, 0))
    for i, cell in enumerate([cells[0], cells[0], cells[2], cells[3]]):
        sheet.paste(cell, (i * 800, 0))
    sheet.save(root / "out" / name / "walk-front.png")
    _, failures = validate_asset_set(root, name, cfg)
    assert any("duplicate frames" in f for f in failures), failures


def test_validate_asset_set_reports_missing_manifest(synth_project):
    root, name, cfg = synth_project
    from pixel_character_art_asset_factory.processing import process_character
    process_character(root, name)
    _, failures = validate_asset_set(root, name, cfg)
    assert any("manifest.json: missing" in f for f in failures), failures


def test_validate_library_empty(tmp_path):
    from pixel_character_art_asset_factory.validation import validate_library
    assert validate_library(tmp_path) == {}
