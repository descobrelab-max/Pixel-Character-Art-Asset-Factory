"""Character config: loading (JSON, or YAML when PyYAML is installed) and
schema validation.

Config schema (version 1)::

    {
      "version": 1,
      "name": "demo-knight",
      "display_name": "Aldric",
      "keying": {"color": [255, 0, 255], "tolerance": [40, 120]},
      "directions": [
        {"name": "right", "file": "walk-right.png",
         "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4},
        {"name": "left", "file": "walk-left.png", "mirror_of": "right",
         "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4}
      ],
      "foot_anchor_y": 744,
      "anim_duration_ms": 180,
      "walk_stability": {"head_top_spread": 2, "foot_y_spread": 1,
                         "height_spread": 2},
      "card": {"file": "card.png", "size": [800, 700]},
      "scene": {
        "profile": "desk-scene",
        "name": "desk",
        "file": "desk.png",
        "states": ["working", "thinking", "alert", "celebrating"],
        "cell": [660, 864],
        "sheet_size": [2640, 864],
        "geometry": {"desk_line_y": 700, "monitor": [430, 380],
                     "monitor_stable_x": 530, "plant": [100, 600],
                     "plant_rect": [0, 570, 100, 765],
                     "notebook": [460, 650], "torso_x_max": 520,
                     "hands_x": [100, 450], "keyboard_x": [110, 460],
                     "zone_split_y": 600,
                     "object_rects": [[0, 570, 100, 765]],
                     "fixed_rects": [], "desk_only_rects": []}
      }
    }

Rules:

* ``scene`` is optional: without it, processing and validation ignore the
  scene entirely.
* ``directions`` and ``states`` are arbitrary-length lists; no count is
  fixed in code.
* No dimension is hardcoded in code: every size comes from the config.
* ``mirror_of`` replaces a boolean flag: a direction with ``mirror_of``
  is generated (and validated) as the cell-by-cell mirror of the named
  direction, and needs no source sheet of its own.
* ``walk_stability`` is optional: per-character tolerances for the walk
  stability check (defaults: head 2 px, foot 1 px, height 2 px). Rigid
  characters use the defaults; characters with legitimate squash-and-
  stretch or generated-art drift declare their measured tolerances here.
  The effective values are recorded in the manifest and the validation
  report, so a relaxed tolerance is always visible, never silent.
* ``source`` (optional, on a direction, the card, or the scene) overrides
  the raw input filename; by default the raw file is ``<stem>.webp`` (or
  ``<stem>.png``) next to the output ``file`` name.
* ``scenario_source`` (optional, on the scene) names another character
  whose scenery layer (``<scene-name>-scenery.png`` in
  ``out/<scenario_source>/``) is reused instead of building one from
  this character's own state 1. It may not name the character itself.
  The two characters must share the same scene name and scene cell size;
  the scene geometry is always this character's own.
* Unknown keys are ignored (forward compatibility); known keys are
  validated strictly.
"""

import copy
import json
from pathlib import Path

from .errors import ConfigError

CURRENT_VERSION = 1

DEFAULT_WALK_STABILITY = {"head_top_spread": 2, "foot_y_spread": 1, "height_spread": 2}
DEFAULT_ANIM_DURATION_MS = 180

_CONFIG_EXTENSIONS = (".json", ".yaml", ".yml")


def load_config_file(path):
    """Load a config from a JSON or YAML file; returns the raw dict.

    YAML requires PyYAML; without it a clear :class:`ConfigError` is
    raised instead of a cryptic import error.
    """
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"config not found: {path}")
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"config {path}: invalid JSON: {exc}") from exc
    elif path.suffix.lower() in (".yaml", ".yml"):
        try:
            import yaml
        except ImportError:
            raise ConfigError(
                f"config {path}: YAML configs need PyYAML installed "
                f"(`pip install pyyaml`) -- or use JSON instead"
            ) from None
        try:
            data = yaml.safe_load(text)
        except Exception as exc:  # yaml.YAMLError and friends
            raise ConfigError(f"config {path}: invalid YAML: {exc}") from exc
    else:
        raise ConfigError(f"config {path}: unsupported extension '{path.suffix}' "
                          f"(use .json, .yaml or .yml)")
    if not isinstance(data, dict):
        raise ConfigError(f"config {path}: top level must be a mapping, got {type(data).__name__}")
    return data


def find_config_path(name, root):
    """Locate ``configs/<name>.json|yaml`` (or the shipped example).

    Search order, all relative to the project root:

    1. ``<root>/configs/<name>.json`` (then ``.yaml``, ``.yml``)
    2. ``<root>/examples/<name>/<name>.json`` (then ``.yaml``, ``.yml``)

    Returns the first path that exists, or raises :class:`ConfigError`
    listing the paths that were tried.
    """
    root = Path(root)
    candidates = []
    for sub in (root / "configs" / name, root / "examples" / name / name):
        for ext in _CONFIG_EXTENSIONS:
            candidates.append(sub.with_suffix(ext))
    for path in candidates:
        if path.exists():
            return path
    tried = ", ".join(str(p) for p in candidates)
    raise ConfigError(f"config for character '{name}' not found; tried: {tried}")


def load_config(name, root):
    """Load and validate the config for character *name* under *root*.

    Returns ``(config, config_path)`` where ``config`` is the normalized
    dict (defaults filled in) and ``config_path`` is where it was found.
    """
    path = find_config_path(name, root)
    cfg = validate_config(load_config_file(path), source=str(path))
    if cfg["name"] != name:
        raise ConfigError(
            f"config {path}: 'name' is {cfg['name']!r}, but the file was "
            f"requested as character {name!r} -- rename one of them"
        )
    return cfg, path


def find_raw_dir(root, name, config_path):
    """Locate the raw-art directory for a character.

    ``<config-dir>/raw`` wins when it exists (this is how the shipped
    examples are laid out: ``examples/<name>/raw``); otherwise the
    project layout ``<root>/characters/<name>/raw`` is used.
    """
    config_path = Path(config_path)
    sibling = config_path.parent / "raw"
    if sibling.is_dir():
        return sibling
    return Path(root) / "characters" / name / "raw"


# ---------------------------------------------------------------- validation
def _err(source, message):
    raise ConfigError(f"config {source}: {message}")


def _require(mapping, key, source):
    if key not in mapping:
        _err(source, f"missing required key '{key}'")
    return mapping[key]


def _is_int(value):
    return isinstance(value, int) and not isinstance(value, bool)


def _size_pair(value, label, source):
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or not all(_is_int(v) for v in value) or value[0] <= 0 or value[1] <= 0):
        _err(source, f"'{label}' must be [width, height] of positive integers, got {value!r}")
    return [int(value[0]), int(value[1])]


def _point(value, label, source, cell_w, cell_h):
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or not all(_is_int(v) for v in value)):
        _err(source, f"'{label}' must be [x, y] of integers, got {value!r}")
    x, y = int(value[0]), int(value[1])
    if not (0 <= x < cell_w and 0 <= y < cell_h):
        _err(source, f"'{label}' {value!r} is outside the {cell_w}x{cell_h} cell")
    return [x, y]


def _xrange(value, label, source, cell_w):
    if (not isinstance(value, (list, tuple)) or len(value) != 2
            or not all(_is_int(v) for v in value)):
        _err(source, f"'{label}' must be [x0, x1] of integers, got {value!r}")
    x0, x1 = int(value[0]), int(value[1])
    if not (0 <= x0 < x1 <= cell_w):
        _err(source, f"'{label}' {value!r} must satisfy 0 <= x0 < x1 <= {cell_w}")
    return [x0, x1]


def _rect(value, label, source, cell_w, cell_h):
    if (not isinstance(value, (list, tuple)) or len(value) != 4
            or not all(_is_int(v) for v in value)):
        _err(source, f"'{label}' must be [x0, y0, x1, y1] of integers, got {value!r}")
    x0, y0, x1, y1 = (int(v) for v in value)
    if not (0 <= x0 < x1 <= cell_w and 0 <= y0 < y1 <= cell_h):
        _err(source, f"'{label}' {value!r} must satisfy 0 <= x0 < x1 <= {cell_w} "
                     f"and 0 <= y0 < y1 <= {cell_h} (an empty or inverted region "
                     f"is a config error, never a silent pass)")
    return [x0, y0, x1, y1]


def _rect_list(value, label, source, cell_w, cell_h):
    if not isinstance(value, list):
        _err(source, f"'{label}' must be a list of [x0, y0, x1, y1] rects, got {value!r}")
    return [_rect(item, f"{label}[{i}]", source, cell_w, cell_h)
            for i, item in enumerate(value)]


def _validate_geometry(geo, source, cell_w, cell_h):
    if not isinstance(geo, dict):
        _err(source, "'scene.geometry' must be a mapping")
    out = dict(geo)
    out["desk_line_y"] = _require(geo, "desk_line_y", source)
    if not _is_int(out["desk_line_y"]) or not (0 < out["desk_line_y"] < cell_h):
        _err(source, f"'geometry.desk_line_y' must be an integer in (0, {cell_h}), "
                     f"got {geo.get('desk_line_y')!r}")
    out["monitor"] = _point(_require(geo, "monitor", source), "geometry.monitor",
                            source, cell_w, cell_h)
    msx = _require(geo, "monitor_stable_x", source)
    if not _is_int(msx) or not (0 <= msx < cell_w):
        _err(source, f"'geometry.monitor_stable_x' must be an integer in [0, {cell_w}), "
                     f"got {msx!r}")
    out["monitor_stable_x"] = msx
    out["plant"] = _point(_require(geo, "plant", source), "geometry.plant",
                          source, cell_w, cell_h)
    out["plant_rect"] = _rect(_require(geo, "plant_rect", source), "geometry.plant_rect",
                              source, cell_w, cell_h)
    out["notebook"] = _point(_require(geo, "notebook", source), "geometry.notebook",
                             source, cell_w, cell_h)
    torso = _require(geo, "torso_x_max", source)
    if not _is_int(torso) or not (0 < torso <= cell_w):
        _err(source, f"'geometry.torso_x_max' must be an integer in (0, {cell_w}], "
                     f"got {torso!r}")
    out["torso_x_max"] = torso
    out["hands_x"] = _xrange(_require(geo, "hands_x", source), "geometry.hands_x",
                             source, cell_w)
    out["keyboard_x"] = _xrange(_require(geo, "keyboard_x", source), "geometry.keyboard_x",
                                source, cell_w)
    split_y = _require(geo, "zone_split_y", source)
    if not _is_int(split_y) or not (out["monitor"][1] <= split_y <= out["desk_line_y"]):
        _err(source, f"'geometry.zone_split_y' must be an integer between the monitor "
                     f"top ({out['monitor'][1]}) and the desk line ({out['desk_line_y']}), "
                     f"got {split_y!r}")
    out["zone_split_y"] = split_y
    out["object_rects"] = _rect_list(geo.get("object_rects", []), "geometry.object_rects",
                                     source, cell_w, cell_h)
    out["fixed_rects"] = _rect_list(geo.get("fixed_rects", []), "geometry.fixed_rects",
                                    source, cell_w, cell_h)
    out["desk_only_rects"] = _rect_list(geo.get("desk_only_rects", []),
                                        "geometry.desk_only_rects", source, cell_w, cell_h)
    if "plant_check_rect" in geo:
        out["plant_check_rect"] = _rect(geo["plant_check_rect"], "geometry.plant_check_rect",
                                        source, cell_w, cell_h)
    if "monitor_corner" in geo:
        out["monitor_corner"] = _rect(geo["monitor_corner"], "geometry.monitor_corner",
                                      source, cell_w, cell_h)
    if "monitor_top_y" in geo:
        if not _is_int(geo["monitor_top_y"]):
            _err(source, "'geometry.monitor_top_y' must be an integer")
        out["monitor_top_y"] = geo["monitor_top_y"]
    if "monitor_top_y_range" in geo:
        rng = geo["monitor_top_y_range"]
        if (not isinstance(rng, (list, tuple)) or len(rng) != 2
                or not all(_is_int(v) for v in rng) or rng[0] >= rng[1]):
            _err(source, f"'geometry.monitor_top_y_range' must be [lo, hi] with lo < hi, "
                         f"got {rng!r}")
        out["monitor_top_y_range"] = [int(rng[0]), int(rng[1])]
    if "monitor_top_check_x" in geo:
        out["monitor_top_check_x"] = _xrange(geo["monitor_top_check_x"],
                                             "geometry.monitor_top_check_x", source, cell_w)
    return out


def _validate_direction(entry, index, source):
    if not isinstance(entry, dict):
        _err(source, f"'directions[{index}]' must be a mapping")
    label = f"directions[{index}]"
    name = _require(entry, "name", source)
    if not isinstance(name, str) or not name:
        _err(source, f"'{label}.name' must be a non-empty string")
    filename = _require(entry, "file", source)
    if not isinstance(filename, str) or not filename:
        _err(source, f"'{label}.file' must be a non-empty string")
    cell = _size_pair(_require(entry, "cell", source), f"{label}.cell", source)
    frames = _require(entry, "frames", source)
    if not _is_int(frames) or frames <= 0:
        _err(source, f"'{label}.frames' must be a positive integer, got {frames!r}")
    sheet_size = _size_pair(_require(entry, "sheet_size", source), f"{label}.sheet_size", source)
    if sheet_size != [cell[0] * frames, cell[1]]:
        _err(source, f"'{label}.sheet_size' {sheet_size} must equal "
                     f"[cell_w * frames, cell_h] = [{cell[0] * frames}, {cell[1]}]")
    out = {"name": name, "file": filename, "cell": cell,
           "sheet_size": sheet_size, "frames": frames}
    if "mirror_of" in entry:
        if not isinstance(entry["mirror_of"], str) or not entry["mirror_of"]:
            _err(source, f"'{label}.mirror_of' must be a non-empty string")
        out["mirror_of"] = entry["mirror_of"]
    if "source" in entry:
        if not isinstance(entry["source"], str) or not entry["source"]:
            _err(source, f"'{label}.source' must be a non-empty string")
        out["source"] = entry["source"]
    return out


def validate_config(cfg, source="<config>"):
    """Validate a raw config dict and return a normalized copy.

    Normalization fills in defaults (``display_name``, ``anim_duration_ms``,
    ``walk_stability``, optional geometry rect lists) and coerces sizes to
    ``[int, int]`` lists. Raises :class:`ConfigError` with a useful message
    on the first problem found.
    """
    if not isinstance(cfg, dict):
        _err(source, "top level must be a mapping")
    cfg = copy.deepcopy(cfg)
    version = _require(cfg, "version", source)
    if version != CURRENT_VERSION:
        _err(source, f"unsupported 'version' {version!r} (this package supports "
                     f"version {CURRENT_VERSION})")
    name = _require(cfg, "name", source)
    if not isinstance(name, str) or not name:
        _err(source, "'name' must be a non-empty string")
    display_name = cfg.get("display_name", name)
    if not isinstance(display_name, str) or not display_name:
        _err(source, "'display_name' must be a non-empty string")
    cfg["display_name"] = display_name

    keying = _require(cfg, "keying", source)
    if not isinstance(keying, dict):
        _err(source, "'keying' must be a mapping")
    color = _require(keying, "color", source)
    if (not isinstance(color, (list, tuple)) or len(color) != 3
            or not all(_is_int(v) and 0 <= v <= 255 for v in color)):
        _err(source, f"'keying.color' must be [R, G, B] of integers 0-255, got {color!r}")
    tol = _require(keying, "tolerance", source)
    if (not isinstance(tol, (list, tuple)) or len(tol) != 2
            or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in tol)
            or not (0 <= tol[0] < tol[1])):
        _err(source, f"'keying.tolerance' must be [lo, hi] with 0 <= lo < hi, got {tol!r}")
    cfg["keying"] = {"color": [int(v) for v in color],
                     "tolerance": [tol[0], tol[1]]}

    directions = _require(cfg, "directions", source)
    if not isinstance(directions, list) or not directions:
        _err(source, "'directions' must be a non-empty list")
    cfg["directions"] = [_validate_direction(d, i, source)
                         for i, d in enumerate(directions)]
    names = [d["name"] for d in cfg["directions"]]
    if len(set(names)) != len(names):
        _err(source, f"'directions' has duplicate names: {names}")
    files = [d["file"] for d in cfg["directions"]]
    if len(set(files)) != len(files):
        _err(source, f"'directions' has duplicate files: {files}")
    by_name = {d["name"]: d for d in cfg["directions"]}
    for d in cfg["directions"]:
        src = d.get("mirror_of")
        if src is None:
            continue
        if src == d["name"]:
            _err(source, f"direction {d['name']!r} cannot mirror itself")
        if src not in by_name:
            _err(source, f"direction {d['name']!r} mirrors unknown direction {src!r}")
        if "mirror_of" in by_name[src]:
            _err(source, f"direction {d['name']!r} mirrors {src!r}, which is itself "
                         f"a mirror -- mirror chains are not supported")
        s = by_name[src]
        if (d["cell"] != s["cell"] or d["sheet_size"] != s["sheet_size"]
                or d["frames"] != s["frames"]):
            _err(source, f"direction {d['name']!r} mirrors {src!r} but has different "
                         f"cell / sheet_size / frames -- a mirror must match its source")

    if "foot_anchor_y" in cfg:
        anchor = cfg["foot_anchor_y"]
        max_cell_h = min(d["cell"][1] for d in cfg["directions"])
        if not _is_int(anchor) or not (0 <= anchor < max_cell_h):
            _err(source, f"'foot_anchor_y' must be an integer in [0, {max_cell_h}), "
                         f"got {anchor!r}")

    duration = cfg.get("anim_duration_ms", DEFAULT_ANIM_DURATION_MS)
    if not _is_int(duration) or duration <= 0:
        _err(source, f"'anim_duration_ms' must be a positive integer, got {duration!r}")
    cfg["anim_duration_ms"] = duration

    stability = cfg.get("walk_stability", {})
    if not isinstance(stability, dict):
        _err(source, "'walk_stability' must be a mapping")
    merged = dict(DEFAULT_WALK_STABILITY)
    for key, value in stability.items():
        if key not in DEFAULT_WALK_STABILITY:
            _err(source, f"'walk_stability' has unknown key {key!r} "
                         f"(allowed: {sorted(DEFAULT_WALK_STABILITY)})")
        if not _is_int(value) or value < 0:
            _err(source, f"'walk_stability.{key}' must be a non-negative integer, "
                         f"got {value!r}")
        merged[key] = value
    cfg["walk_stability"] = merged

    if "card" in cfg:
        card = cfg["card"]
        if not isinstance(card, dict):
            _err(source, "'card' must be a mapping")
        filename = _require(card, "file", source)
        if not isinstance(filename, str) or not filename:
            _err(source, "'card.file' must be a non-empty string")
        size = _size_pair(_require(card, "size", source), "card.size", source)
        out = {"file": filename, "size": size}
        if "source" in card:
            if not isinstance(card["source"], str) or not card["source"]:
                _err(source, "'card.source' must be a non-empty string")
            out["source"] = card["source"]
        cfg["card"] = out

    if "scene" in cfg:
        scene = cfg["scene"]
        if not isinstance(scene, dict):
            _err(source, "'scene' must be a mapping")
        profile = _require(scene, "profile", source)
        if not isinstance(profile, str) or not profile:
            _err(source, "'scene.profile' must be a non-empty string")
        sname = _require(scene, "name", source)
        if not isinstance(sname, str) or not sname:
            _err(source, "'scene.name' must be a non-empty string")
        filename = _require(scene, "file", source)
        if not isinstance(filename, str) or not filename:
            _err(source, "'scene.file' must be a non-empty string")
        states = _require(scene, "states", source)
        if (not isinstance(states, list) or not states
                or not all(isinstance(s, str) and s for s in states)):
            _err(source, "'scene.states' must be a non-empty list of non-empty strings")
        if len(set(states)) != len(states):
            _err(source, f"'scene.states' has duplicate states: {states}")
        cell = _size_pair(_require(scene, "cell", source), "scene.cell", source)
        sheet_size = _size_pair(_require(scene, "sheet_size", source),
                                "scene.sheet_size", source)
        if sheet_size != [cell[0] * len(states), cell[1]]:
            _err(source, f"'scene.sheet_size' {sheet_size} must equal "
                         f"[cell_w * states, cell_h] = [{cell[0] * len(states)}, {cell[1]}]")
        geometry = _validate_geometry(_require(scene, "geometry", source), source,
                                      cell[0], cell[1])
        out = {"profile": profile, "name": sname, "file": filename,
               "states": list(states), "cell": cell, "sheet_size": sheet_size,
               "geometry": geometry}
        if "source" in scene:
            if not isinstance(scene["source"], str) or not scene["source"]:
                _err(source, "'scene.source' must be a non-empty string")
            out["source"] = scene["source"]
        if "scenario_source" in scene:
            ref = scene["scenario_source"]
            if not isinstance(ref, str) or not ref:
                _err(source, "'scene.scenario_source' must be a non-empty string")
            if ref == cfg["name"]:
                _err(source, f"'scene.scenario_source' cannot reference the "
                             f"character itself ({ref!r})")
            out["scenario_source"] = ref
        cfg["scene"] = out

    return cfg
