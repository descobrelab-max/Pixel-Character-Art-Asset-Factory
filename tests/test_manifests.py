"""Unit tests for manifests: manifest.json / validation.json."""

import json

from pixel_character_art_asset_factory.manifests import write_manifest, write_validation_json
from pixel_character_art_asset_factory.validation import validate_asset_set


def test_write_manifest_lists_all_assets(synth_project):
    root, name, cfg = synth_project
    from pixel_character_art_asset_factory.processing import process_character
    process_character(root, name)
    report, _ = validate_asset_set(root, name, cfg)
    manifest = write_manifest(root, name, cfg, report)
    assert manifest["character"] == name
    assert set(manifest["assets"]) == {"walk-right.png", "walk-left.png",
                                        "walk-front.png", "walk-back.png",
                                        "desk.png", "card.png"}
    assert manifest["element_count"] == {"walk_frames": 16, "scene_states": 4,
                                         "card": 1, "total": 21}
    assert manifest["standard"]["walk_stability"] == {"head_top_spread": 2,
                                                      "foot_y_spread": 1,
                                                      "height_spread": 2}
    assert manifest["scene_fixed_regions"]["desk_front"] == [0.0, 0.0, 0.0]
    on_disk = json.loads((root / "out" / name / "manifest.json").read_text())
    assert on_disk == manifest


def test_write_manifest_walk_only_counts(minimal_project):
    root = minimal_project
    from conftest import run_cli
    run_cli(root, "process", "--character", "minimal", expect=0)
    from pixel_character_art_asset_factory.config import load_config
    cfg, _ = load_config("minimal", root)
    report, failures = validate_asset_set(root, "minimal", cfg)
    manifest = write_manifest(root, "minimal", cfg, report)
    assert manifest["element_count"] == {"walk_frames": 8, "scene_states": 0,
                                         "card": 1, "total": 9}
    assert manifest["standard"]["scene"] is None


def test_write_validation_json_records_pass_and_fail(synth_project):
    root, name, cfg = synth_project
    report = {"walk-right.png": {"size_ok": True}}
    payload = write_validation_json(root, name, report, [])
    assert payload["passed"] is True
    assert payload["failures"] == []
    payload = write_validation_json(root, name, report, ["something broke"])
    assert payload["passed"] is False
    assert payload["failures"] == ["something broke"]
    on_disk = json.loads((root / "out" / name / "validation.json").read_text())
    assert on_disk == payload
