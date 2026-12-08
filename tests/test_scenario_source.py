"""Tests for scene.scenario_source: reuse another character's scenery layer."""

import json

import numpy as np
import pytest
from PIL import Image

import synth
from pixel_character_art_asset_factory.errors import ProcessingError
from pixel_character_art_asset_factory.processing import process_character
from pixel_character_art_asset_factory.scenery import character_zone_mask
from pixel_character_art_asset_factory.sheets import split_cells

# A desk colour the reference character never uses: if the second
# character's scenery were built from its own art, its desk would be
# this colour instead of the reference's wood.
OTHER_WOOD = (120, 180, 200)


def _second_character(root, name, scenario_source):
    """A synth character whose raw desk art has a recolored desk.

    Same geometry and poses as the reference, so the only difference
    between "scenery built from its own art" and "scenery reused from
    the reference" is the desk colour.
    """
    cfg = synth.example_config(name)
    cfg["scene"]["scenario_source"] = scenario_source
    (root / "configs" / f"{name}.json").write_text(
        json.dumps(cfg, indent=2), encoding="utf-8")
    raw = root / "characters" / name / "raw"
    raw.mkdir(parents=True)
    for direction in ("right", "front", "back"):
        synth.draw_walk_sheet(800, 800, 4, 744).save(
            raw / f"walk-{direction}.webp", "WEBP", lossless=True)
    sheet = synth.draw_scene_sheet(synth.example_geometry(), 660, 864, 4)
    arr = np.asarray(sheet).copy()
    arr[np.all(arr == np.asarray(synth.WOOD), axis=2)] = OTHER_WOOD
    Image.fromarray(arr, "RGB").save(raw / "desk.webp", "WEBP", lossless=True)
    synth.draw_card(800, 700, "Second").save(raw / "card.png")
    return cfg


def test_scenario_source_reuses_reference_scenery(synth_project):
    root, ref_name, _ = synth_project
    process_character(root, ref_name)
    cfg = _second_character(root, "test-knight-2", ref_name)
    process_character(root, "test-knight-2")

    # The character's own scenery layer is NOT generated.
    assert not (root / "out" / "test-knight-2" / "desk-scenery.png").exists()

    # The composed scene's scenery region is pixel-identical to the
    # reference's scenery layer in every state (outside the character
    # zone, the composed cell must be the reference layer, verbatim).
    ref_scenery = np.asarray(Image.open(
        root / "out" / ref_name / "desk-scenery.png").convert("RGBA"))
    composed = Image.open(root / "out" / "test-knight-2" / "desk.png").convert("RGBA")
    geo = cfg["scene"]["geometry"]
    cw, ch = cfg["scene"]["cell"]
    for cell in split_cells(composed, cw, ch):
        arr = np.asarray(cell)
        mask = character_zone_mask(arr[:, :, 3], geo, arr[:, :, :3])
        assert np.array_equal(arr[~mask], ref_scenery[~mask])
    # Direct check: the desk front is the reference's wood, not the
    # recolored desk of this character's own raw art.
    assert tuple(ref_scenery[800, 10, :3]) == synth.WOOD
    assert tuple(np.asarray(composed)[800, 10, :3]) == synth.WOOD


def test_scenario_source_missing_reference_fails(synth_project):
    root, _, _ = synth_project
    _second_character(root, "test-knight-2", "never-processed")
    with pytest.raises(ProcessingError,
                       match="process character 'never-processed' first"):
        process_character(root, "test-knight-2")


def test_scenario_source_cell_mismatch_fails(synth_project):
    root, _, _ = synth_project
    # A reference scenery layer of the wrong cell size: the reuse must
    # fail loudly instead of pasting a mismatched layer.
    ref_dir = root / "out" / "fake-ref"
    ref_dir.mkdir(parents=True)
    Image.new("RGBA", (100, 100), (0, 0, 0, 0)).save(
        ref_dir / "desk-scenery.png")
    _second_character(root, "test-knight-2", "fake-ref")
    with pytest.raises(ProcessingError, match="same scene cell size"):
        process_character(root, "test-knight-2")
