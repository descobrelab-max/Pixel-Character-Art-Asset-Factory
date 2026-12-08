"""Unit tests for config loading and schema validation."""

import json
import sys

import pytest

from conftest import REPO_ROOT
from pixel_character_art_asset_factory.config import (
    find_config_path,
    load_config,
    load_config_file,
    validate_config,
)
from pixel_character_art_asset_factory.errors import ConfigError


def _base_config(**overrides):
    cfg = {
        "version": 1,
        "name": "test",
        "keying": {"color": [255, 0, 255], "tolerance": [40, 120]},
        "directions": [
            {"name": "right", "file": "walk-right.png",
             "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4},
        ],
        "card": {"file": "card.png", "size": [800, 700]},
    }
    cfg.update(overrides)
    return cfg


def test_validate_minimal_config():
    cfg = validate_config(_base_config())
    assert cfg["display_name"] == "test"  # defaults to name
    assert cfg["anim_duration_ms"] == 180
    assert cfg["walk_stability"] == {"head_top_spread": 2, "foot_y_spread": 1,
                                     "height_spread": 2}


def test_shipped_minimal_config_validates():
    cfg, path = load_config("minimal", REPO_ROOT)
    assert path == REPO_ROOT / "examples" / "minimal" / "minimal.json"
    assert cfg["name"] == "minimal"
    assert "scene" not in cfg  # walk-only example
    assert cfg["walk_stability"]["head_top_spread"] == 12  # slime squash


def test_shipped_demo_knight_config_validates():
    cfg, path = load_config("demo-knight", REPO_ROOT)
    assert path == REPO_ROOT / "examples" / "demo-knight" / "demo-knight.json"
    assert cfg["name"] == "demo-knight"
    assert len(cfg["directions"]) == 4
    assert cfg["scene"]["profile"] == "desk-scene"
    assert len(cfg["scene"]["states"]) == 4


def test_config_not_found_lists_tried_paths(tmp_path):
    with pytest.raises(ConfigError, match="tried"):
        find_config_path("nope", tmp_path)


def test_missing_required_key():
    cfg = _base_config()
    del cfg["keying"]
    with pytest.raises(ConfigError, match="missing required key 'keying'"):
        validate_config(cfg)


def test_bad_version():
    with pytest.raises(ConfigError, match="unsupported 'version'"):
        validate_config(_base_config(version=2))


def test_bad_keying_color():
    with pytest.raises(ConfigError, match="keying.color"):
        validate_config(_base_config(
            keying={"color": [255, 0], "tolerance": [40, 120]}))


def test_bad_tolerance_order():
    with pytest.raises(ConfigError, match="keying.tolerance"):
        validate_config(_base_config(
            keying={"color": [255, 0, 255], "tolerance": [120, 40]}))


def test_sheet_size_must_match_cell_times_frames():
    cfg = _base_config()
    cfg["directions"][0]["sheet_size"] = [3000, 800]
    with pytest.raises(ConfigError, match="sheet_size"):
        validate_config(cfg)


def test_mirror_of_unknown_direction():
    cfg = _base_config()
    cfg["directions"].append({"name": "left", "file": "walk-left.png",
                              "mirror_of": "nope",
                              "cell": [800, 800], "sheet_size": [3200, 800],
                              "frames": 4})
    with pytest.raises(ConfigError, match="mirrors unknown direction"):
        validate_config(cfg)


def test_mirror_chain_rejected():
    cfg = _base_config()
    cfg["directions"].append({"name": "left", "file": "walk-left.png",
                              "mirror_of": "right",
                              "cell": [800, 800], "sheet_size": [3200, 800],
                              "frames": 4})
    cfg["directions"].append({"name": "other", "file": "walk-other.png",
                              "mirror_of": "left",
                              "cell": [800, 800], "sheet_size": [3200, 800],
                              "frames": 4})
    with pytest.raises(ConfigError, match="mirror chains"):
        validate_config(cfg)


def test_mirror_must_match_source_geometry():
    cfg = _base_config()
    cfg["directions"].append({"name": "left", "file": "walk-left.png",
                              "mirror_of": "right",
                              "cell": [400, 400], "sheet_size": [1600, 400],
                              "frames": 4})
    with pytest.raises(ConfigError, match="must match its source"):
        validate_config(cfg)


def test_duplicate_direction_names():
    cfg = _base_config()
    cfg["directions"].append(dict(cfg["directions"][0], file="walk-right-2.png"))
    with pytest.raises(ConfigError, match="duplicate names"):
        validate_config(cfg)


def _base_config_with_scene(**scene_overrides):
    cfg = _base_config()
    scene = {
        "profile": "desk-scene", "name": "desk", "file": "desk.png",
        "states": ["working", "thinking"],
        "cell": [660, 864], "sheet_size": [1320, 864],
        "geometry": {
            "desk_line_y": 700, "monitor": [430, 380], "monitor_stable_x": 530,
            "plant": [100, 600], "plant_rect": [0, 570, 100, 765],
            "notebook": [460, 650], "torso_x_max": 520, "hands_x": [100, 450],
            "keyboard_x": [110, 460], "zone_split_y": 600,
        },
    }
    scene.update(scene_overrides)
    cfg["scene"] = scene
    return cfg


def test_scenario_source_valid():
    cfg = validate_config(_base_config_with_scene(scenario_source="other"))
    assert cfg["scene"]["scenario_source"] == "other"


def test_scenario_source_self_reference_rejected():
    # _base_config() is named "test", so referencing "test" is a self-reference.
    with pytest.raises(ConfigError, match="cannot reference the character itself"):
        validate_config(_base_config_with_scene(scenario_source="test"))


def test_scenario_source_empty_rejected():
    with pytest.raises(ConfigError, match="scenario_source.*non-empty string"):
        validate_config(_base_config_with_scene(scenario_source=""))


def test_scenario_source_non_string_rejected():
    with pytest.raises(ConfigError, match="scenario_source.*non-empty string"):
        validate_config(_base_config_with_scene(scenario_source=42))


def test_empty_geometry_rect_is_config_error():
    cfg = _base_config()
    cfg["scene"] = {
        "profile": "desk-scene", "name": "desk", "file": "desk.png",
        "states": ["working", "thinking"],
        "cell": [660, 864], "sheet_size": [1320, 864],
        "geometry": {
            "desk_line_y": 700, "monitor": [430, 380], "monitor_stable_x": 530,
            "plant": [100, 600], "plant_rect": [100, 570, 100, 765],
            "notebook": [460, 650], "torso_x_max": 520, "hands_x": [100, 450],
            "keyboard_x": [110, 460], "zone_split_y": 600,
        },
    }
    with pytest.raises(ConfigError, match="plant_rect.*empty or inverted"):
        validate_config(cfg)


def test_scene_geometry_zone_split_bounds():
    cfg = _base_config()
    cfg["scene"] = {
        "profile": "desk-scene", "name": "desk", "file": "desk.png",
        "states": ["working", "thinking"],
        "cell": [660, 864], "sheet_size": [1320, 864],
        "geometry": {
            "desk_line_y": 700, "monitor": [430, 380], "monitor_stable_x": 530,
            "plant": [100, 600], "plant_rect": [0, 570, 100, 765],
            "notebook": [460, 650], "torso_x_max": 520, "hands_x": [100, 450],
            "keyboard_x": [110, 460], "zone_split_y": 750,
        },
    }
    with pytest.raises(ConfigError, match="zone_split_y"):
        validate_config(cfg)


def test_keyboard_band_na_when_hands_start_at_zero(tmp_path, synth_project):
    # A scene whose hands_x starts at 0 has no measurable keyboard band:
    # validation must record keyboard_left as "n/a", not a fake 0.00.
    root, name, cfg = synth_project
    cfg["scene"]["geometry"]["hands_x"] = [0, 450]
    (root / "configs" / f"{name}.json").write_text(json.dumps(cfg), encoding="utf-8")
    from pixel_character_art_asset_factory.processing import process_character
    from pixel_character_art_asset_factory.validation import validate_asset_set
    process_character(root, name)
    report, failures = validate_asset_set(root, name, cfg)
    assert report["scene_fixed_regions"]["keyboard_left"] == (
        "n/a (no band: hands_x starts at 0)")
    assert not any("keyboard_left" in f for f in failures), failures


def test_load_config_file_json(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps(_base_config()), encoding="utf-8")
    assert load_config_file(path)["name"] == "test"


def test_load_config_file_yaml(tmp_path):
    pytest.importorskip("yaml")
    import yaml
    path = tmp_path / "c.yaml"
    path.write_text(yaml.safe_dump(_base_config()), encoding="utf-8")
    assert load_config_file(path)["name"] == "test"


def test_yaml_without_pyyaml_gives_clear_error(tmp_path, monkeypatch):
    # Simulate a missing PyYAML: `import yaml` must fail inside the loader.
    monkeypatch.setitem(sys.modules, "yaml", None)
    path = tmp_path / "c.yaml"
    path.write_text("version: 1\nname: test\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="PyYAML"):
        load_config_file(path)


def test_config_name_mismatch(tmp_path):
    (tmp_path / "configs").mkdir()
    path = tmp_path / "configs" / "asked.json"
    path.write_text(json.dumps(_base_config(name="other")), encoding="utf-8")
    with pytest.raises(ConfigError, match="rename one of them"):
        load_config("asked", tmp_path)


def test_walk_stability_unknown_key():
    with pytest.raises(ConfigError, match="unknown key"):
        validate_config(_base_config(walk_stability={"head_top_spread": 2, "nope": 1}))
