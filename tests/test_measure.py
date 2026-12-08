"""Tests for measure_geometry: landmarks measured from delivered files.

Expected values come from the synth drawing parameters (tests/synth.py),
not from the implementation: head height per state (``_HEAD_CY``), head
radius (0.068 * cell width), monitor position, desk line, walk head/foot.
Tolerances are +/-2 px, justified by Pillow rounding float ellipse
coordinates to integer pixels plus the pipeline's documented 1 px
keying erosion (``keying.key_background`` trims the outermost row of
every shape, so a landmark drawn at y becomes y + 1 in the delivered
file -- the measured values below are the post-erosion ones).
"""

import json

import pytest

import synth
from pixel_character_art_asset_factory.errors import ProcessingError
from pixel_character_art_asset_factory.measure import measure_geometry
from pixel_character_art_asset_factory.processing import process_character

# Head top per state, from synth._HEAD_CY * 864 - 0.068 * 660, + 1 px
# keying erosion.
EXPECTED_HEAD_TOPS = [189, 138, 103, 68]
# Monitor top: drawn at 380, + 1 px keying erosion.
EXPECTED_MONITOR_TOP = 381
HEAD_TOLERANCE = 2


def _character_with_monitor_top(root, name, monitor_y):
    """A synth character whose monitor sits at a different height."""
    geo = synth.example_geometry()
    geo["monitor"] = [430, monitor_y]
    cfg = synth.example_config(name)
    cfg["scene"]["geometry"] = geo
    (root / "configs" / f"{name}.json").write_text(
        json.dumps(cfg, indent=2), encoding="utf-8")
    raw = root / "characters" / name / "raw"
    raw.mkdir(parents=True)
    for direction in ("right", "front", "back"):
        synth.draw_walk_sheet(800, 800, 4, 744).save(
            raw / f"walk-{direction}.webp", "WEBP", lossless=True)
    synth.draw_scene_sheet(geo, 660, 864, 4).save(
        raw / "desk.webp", "WEBP", lossless=True)
    synth.draw_card(800, 700, "Second").save(raw / "card.png")
    return cfg


def test_measure_synth_geometry(synth_project):
    root, name, _ = synth_project
    process_character(root, name)
    result = measure_geometry(root, name)

    assert result["character"] == name
    assert result["scene"] == "desk"
    assert [s["state"] for s in result["states"]] == [
        "working", "thinking", "alert", "celebrating"]
    for state, expected_top in zip(result["states"], EXPECTED_HEAD_TOPS):
        assert state["head_top_y"] is not None
        assert abs(state["head_top_y"] - expected_top) <= HEAD_TOLERANCE, state
        assert state["monitor_top_y"] == EXPECTED_MONITOR_TOP, state
        assert state["desk_line_y"] == 700, state


def test_measure_walk_landmarks(synth_project):
    root, name, _ = synth_project
    process_character(root, name)
    result = measure_geometry(root, name)
    # Synth walk: head ellipse starts at 0.08 * 800 = 64 (+1 px erosion),
    # feet end at 744 (bbox bottom, exclusive, is 744; the last opaque
    # row after erosion is 743).
    for direction in result["walk"]:
        assert len(direction["frames"]) == 4
        for frame in direction["frames"]:
            assert abs(frame["head_top_y"] - 65) <= HEAD_TOLERANCE, frame
            assert frame["foot_y"] == 743, frame
            assert frame["height_px"] == frame["foot_y"] - frame["head_top_y"]


def test_measure_hands_band(synth_project):
    root, name, _ = synth_project
    process_character(root, name)
    result = measure_geometry(root, name)
    states = {s["state"]: s for s in result["states"]}
    for state in result["states"]:
        hands = state["hands"]
        assert hands is not None and hands["count"] > 0, state
        bbox = hands["bbox"]
        # Inside the hands band (zone_split_y..desk_line_y, hands_x).
        assert 600 <= bbox["y0"] <= bbox["y1"] < 700, state
        assert 100 <= bbox["x0"] <= bbox["x1"] < 450, state
        assert bbox["x0"] <= hands["centroid"]["x"] <= bbox["x1"], state
        assert bbox["y0"] <= hands["centroid"]["y"] <= bbox["y1"], state
    # Poses discriminate: hands on the keyboard (working) put far more
    # character pixels in the band, lower down, than hands at the chest
    # (alert) or raised (celebrating), where only the torso edge reaches.
    working = states["working"]["hands"]
    alert = states["alert"]["hands"]
    celebrating = states["celebrating"]["hands"]
    assert working["count"] > 1.5 * alert["count"]
    assert working["centroid"]["y"] > alert["centroid"]["y"] + 5
    assert celebrating["count"] < 0.6 * working["count"]


def test_measure_with_reference(synth_project):
    root, ref_name, _ = synth_project
    process_character(root, ref_name)
    _character_with_monitor_top(root, "test-knight-2", 360)
    process_character(root, "test-knight-2")
    result = measure_geometry(root, "test-knight-2", reference=ref_name)

    assert result["reference"] == ref_name
    for state in result["states"]:
        # The second character's monitor sits 20 px higher; head and desk
        # are identical, and so are the hands (same poses, same band).
        assert state["delta"]["monitor_top_y"] == -20, state
        assert state["delta"]["head_top_y"] == 0, state
        assert state["delta"]["desk_line_y"] == 0, state
        assert state["delta"]["hands_count"] == 0, state
        assert state["delta"]["hands_centroid_x"] == 0.0, state
        assert state["delta"]["hands_centroid_y"] == 0.0, state
        assert state["reference"]["monitor_top_y"] == EXPECTED_MONITOR_TOP, state
    summary = result["summary"]["max_abs_delta"]
    assert summary["monitor_top_y"] == {"value": -20, "state": "working"}
    assert summary["head_top_y"] == {"value": 0, "state": "working"}
    assert summary["hands_count"] == {"value": 0, "state": "working"}


def test_measure_output_is_json_serializable(synth_project):
    root, name, _ = synth_project
    process_character(root, name)
    result = measure_geometry(root, name, reference=name)
    text = json.dumps(result)
    assert json.loads(text)["states"] == result["states"]


def test_measure_unprocessed_character_fails(synth_project):
    root, name, _ = synth_project
    with pytest.raises(ProcessingError, match="not found"):
        measure_geometry(root, name)


def test_measure_character_without_scene(synth_project):
    root, name, cfg = synth_project
    del cfg["scene"]
    (root / "configs" / f"{name}.json").write_text(
        json.dumps(cfg, indent=2), encoding="utf-8")
    process_character(root, name)
    result = measure_geometry(root, name)
    assert result["scene"] is None
    assert result["states"] == []
    assert result["walk"]  # walk landmarks are still measured
