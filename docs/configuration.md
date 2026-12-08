# Configuration

Character configuration is a single file per character (JSON or YAML).
No character-specific rule lives in the shared code: everything that is
specific to one character — background colour, cell sizes, foot anchor,
scene geometry — lives in that character's config file.

This document describes the schema as implemented in 0.1.0
(`src/pixel_character_art_asset_factory/config.py`: `load_config`, `validate_config`).
The shipped example `examples/demo-knight/demo-knight.json` is the
canonical example; the config loader enforces every rule below, and a
config that breaks one is a configuration error (exit code `2`).

## File layout

Config lookup, in order, relative to the project root (`--root`,
default: current directory):

1. `<root>/configs/<name>.json`, then `.yaml`, then `.yml`
2. `<root>/examples/<name>/<name>.json`, then `.yaml`, then `.yml`

(YAML configs need PyYAML installed; JSON always works.) The config's
`name` must match the name it was requested as.

Raw art lookup: the raw directory is `<config-dir>/raw` when that
directory exists (this is how the shipped examples are laid out:
`examples/<name>/raw/`); otherwise the project layout
`<root>/characters/<name>/raw/` is used.

For each config entry (a direction, the card, or the scene), the raw
input file is, in order:

1. the entry's `source` value, when set (a filename inside `raw/`);
2. `<stem>.webp` where `<stem>` is the stem of the entry's output
   `file` (e.g. `walk-right.webp` for `walk-right.png`);
3. `<stem>.png` as fallback.

## Fields

### Identity

| Field | Type | Description |
|---|---|---|
| `version` | integer | Config schema version. Must be `1` in 0.1.0. |
| `name` | string | Machine name of the character (lowercase, no spaces). Used for directory and file names, e.g. `demo-knight`. Must match the name the config was requested as. |
| `display_name` | string, optional | Human-readable name shown on the card, e.g. `Aldric`. Defaults to `name`. |

### Keying

| Field | Type | Description |
|---|---|---|
| `keying` | object | Background removal settings. |
| `keying.color` | `[R, G, B]` | The solid background colour to remove, as integers 0–255, e.g. `[255, 0, 255]` (magenta `#FF00FF`). |
| `keying.tolerance` | `[lo, hi]` | Distance thresholds from the background colour (Euclidean distance in RGB space). Pixels closer than `lo` become fully transparent; pixels farther than `hi` stay fully opaque; pixels in between get partial alpha with despill. Must satisfy `0 <= lo < hi`. |

### Directions

| Field | Type | Description |
|---|---|---|
| `directions` | list of objects | The walking directions, in order. Non-empty; names and output files must be unique. |
| `directions[].name` | string | Direction name, e.g. `right`, `front`, `back`, `left`. |
| `directions[].file` | string | Output file name for this direction's sheet, e.g. `walk-right.png`. |
| `directions[].cell` | `[w, h]` | Cell size of one walking frame, e.g. `[800, 800]`. |
| `directions[].sheet_size` | `[w, h]` | Full sheet size. Must equal `[cell_w * frames, cell_h]`, e.g. `[3200, 800]` for 4 frames. |
| `directions[].frames` | integer | Frame count per sheet (positive integer, e.g. `4`). |
| `directions[].mirror_of` | string, optional | If set, this direction is the cell-by-cell mirror of the named direction (e.g. `left` mirrors `right`). The pipeline generates it by mirroring and validates the mirror order. The mirrored direction must have the same `cell`, `sheet_size` and `frames` as its source, cannot mirror itself, cannot mirror another mirror (no mirror chains), and needs no source sheet of its own. Set only when the source art genuinely supports mirroring. |
| `directions[].source` | string, optional | Raw input filename override (see "File layout" above). |

There is no fixed direction count: `directions` is an arbitrary-length
list. The standard set is four directions × four frames per sheet, but
a walk-only character with two directions (like the `minimal` example)
is equally valid.

### Sheets and anchors

| Field | Type | Description |
|---|---|---|
| `foot_anchor_y` | integer, optional | Y coordinate of the feet anchor within a walking cell (e.g. `744` in an 800 px cell). Must be in `[0, min(cell_h))`. Feet must stay within 1 px of this anchor across frames. |
| `anim_duration_ms` | integer, optional | Frame duration for walking GIFs in milliseconds, e.g. `180`. Defaults to `180`. |
| `walk_stability` | object, optional | Per-character tolerances for the walk stability check (see below). Defaults: `{"head_top_spread": 2, "foot_y_spread": 1, "height_spread": 2}`. |

Sheets that arrive at a different size are padded with the keying
colour (no resampling) or cropped — never distorted. See
[limitations.md](limitations.md) §6.

#### `walk_stability`

The walk stability check measures the head-top, foot and height
spreads across the frames of each walk sheet. Rigid characters use the
defaults (head 2 px, foot 1 px, height 2 px). Characters with
legitimate squash-and-stretch or generated-art drift declare their
**measured** tolerances here, e.g. the `minimal` example declares
`{"head_top_spread": 12, "foot_y_spread": 1, "height_spread": 12}`
because its slime squashes 12 px on its passing frames. The effective
values are recorded in the manifest and the validation report, so a
relaxed tolerance is always visible, never silent. Unknown keys are a
configuration error.

### Card

| Field | Type | Description |
|---|---|---|
| `card` | object, optional | Card settings. Omit it for a character with no card. |
| `card.file` | string | Output file name, e.g. `card.png`. |
| `card.size` | `[w, h]` | Card size, e.g. `[800, 700]`. |
| `card.source` | string, optional | Raw input filename override (see "File layout" above). |

The card is copied through unchanged (no keying). The card shows
**photo + name only** — no class, stats, or other data. This is a
fixed project rule, not a per-character choice.

### Scene (optional)

The scene section describes the desk/scene sheet. It is optional: a
character without a desk scene omits it entirely.

| Field | Type | Description |
|---|---|---|
| `scene` | object | Desk/scene configuration. |
| `scene.profile` | string | Scene profile name. The standard profile is `"desk-scene"`. Other profiles may be added later; only `desk-scene` exists in 0.1.0. |
| `scene.name` | string | Scene name, e.g. `"desk"`. Used for the scenery layer file (`<name>-scenery.png`). |
| `scene.file` | string | Output file name for the composed scene sheet, e.g. `desk.png`. |
| `scene.states` | list of strings | The scene states in order, e.g. `["working", "thinking", "alert", "celebrating"]`. Non-empty; states must be unique. |
| `scene.cell` | `[w, h]` | Cell size of one scene state, e.g. `[660, 864]`. |
| `scene.sheet_size` | `[w, h]` | Full scene sheet size. Must equal `[cell_w * len(states), cell_h]`, e.g. `[2640, 864]` for 4 states. |
| `scene.geometry` | object | Measured geometry of the scene, in pixels, within one state cell. See below. |
| `scene.source` | string, optional | Raw input filename override (see "File layout" above). |
| `scene.scenario_source` | string, optional | Name of another character whose scenery layer is reused for this character's scene. When set, processing loads `out/<scenario_source>/<scene-name>-scenery.png` (the reference character must already have been processed) and composes this character's states over it instead of building a scenery layer from this character's own state 1; the character's own scenery layer is not generated. Both characters must share the same scene name and the same scene cell size, and the scene geometry (character zone, desk line, monitor, hands) still comes from this character's own config. Use it to standardize one desk across characters: fix the desk once on the reference character, then point the others at it. |

#### `scene.geometry`

All values are measured per character from the source art — never
forced to a standard value. A compact scene and a tall scene
legitimately have different numbers. Points are `[x, y]` inside one
cell; rects are `[x0, y0, x1, y1]` inside one cell; x-ranges are
`[x0, x1]`. An empty or inverted rect is a configuration error, never
a silent pass.

| Field | Type | Description |
|---|---|---|
| `desk_line_y` | integer | Y of the desk front line. Must be in `(0, cell_h)`. |
| `monitor` | `[x, y]` | Point on the monitor (its top-left reference), inside the cell. |
| `monitor_stable_x` | integer | X column from which the monitor is treated as stable scenery (the arm-free part, `x >= monitor_stable_x`). Must be in `[0, cell_w)`. |
| `plant` | `[x, y]` | Point on the plant, inside the cell. |
| `plant_rect` | `[x0, y0, x1, y1]` | Bounding rect of the plant (the object rect used for layering). |
| `notebook` | `[x, y]` | Point on the notebook, inside the cell. |
| `torso_x_max` | integer | Rightmost x of the torso zone, used by the character-zone mask. Must be in `(0, cell_w]`. |
| `hands_x` | `[x0, x1]` | X range of the hands. If it starts at 0 there is no measurable keyboard band — the validation records `keyboard_left` as "n/a", not 0.00. |
| `keyboard_x` | `[x0, x1]` | X range of the keyboard band. |
| `zone_split_y` | integer | Y that splits the upper (monitor) zone from the lower (desk) zone. Must be between the monitor top (`monitor[1]`) and the desk line (`desk_line_y`). |
| `object_rects` | list of `[x0, y0, x1, y1]`, optional | Rects for objects that sit in front of the character (plant, pot, notebook) — the character is masked out of these, the object is kept. Defaults to `[]`. |
| `fixed_rects` | list of `[x0, y0, x1, y1]`, optional | Rects where a fixed object stays in front of the character. Defaults to `[]`. |
| `desk_only_rects` | list of `[x0, y0, x1, y1]`, optional | Rects that contain desk only (used when a character-coloured test would otherwise misfire on desk pixels). Defaults to `[]`. |
| `plant_check_rect` | `[x0, y0, x1, y1]`, optional | The plant-only rect (leaves + pot) used for the stability check; defaults to `plant_rect`. The full `plant_rect` may contain the character's forearm path, which legitimately moves. |
| `monitor_corner` | `[x0, y0, x1, y1]`, optional | The monitor corner occluded by the character (a celebrating arm passes there); measured for information only, never as fixed scenery. |
| `monitor_top_y` | integer, optional | Expected Y of the monitor top edge; defaults to `monitor[1]`. |
| `monitor_top_y_range` | `[lo, hi]`, optional | Accepted window for the monitor top edge; defaults to `[monitor_top_y - 60, monitor_top_y + 100]`. |
| `monitor_top_check_x` | `[x0, x1]`, optional | X range sampled for the monitor top edge; defaults to `[monitor_stable_x, cell_w - 40]`. |

## Example — demo-knight

The file shipped at `examples/demo-knight/demo-knight.json` is the
authoritative example (abridged here; the geometry values were measured
from that character's art):

```json
{
  "version": 1,
  "name": "demo-knight",
  "display_name": "Aldric",
  "keying": {
    "color": [255, 0, 255],
    "tolerance": [40, 120]
  },
  "directions": [
    { "name": "right", "file": "walk-right.png",
      "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4 },
    { "name": "left", "file": "walk-left.png", "mirror_of": "right",
      "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4 },
    { "name": "front", "file": "walk-front.png",
      "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4 },
    { "name": "back", "file": "walk-back.png",
      "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4 }
  ],
  "foot_anchor_y": 795,
  "anim_duration_ms": 180,
  "walk_stability": {"head_top_spread": 16, "foot_y_spread": 1, "height_spread": 16},
  "card": {"file": "card.png", "size": [800, 700]},
  "scene": {
    "profile": "desk-scene",
    "name": "desk",
    "file": "desk.png",
    "states": ["working", "thinking", "alert", "celebrating"],
    "cell": [660, 864],
    "sheet_size": [2640, 864],
    "geometry": {
      "desk_line_y": 600,
      "monitor": [425, 272],
      "monitor_stable_x": 530,
      "plant": [600, 435],
      "plant_rect": [560, 400, 645, 535],
      "notebook": [420, 530],
      "torso_x_max": 420,
      "hands_x": [100, 450],
      "keyboard_x": [110, 460],
      "zone_split_y": 500,
      "object_rects": [[560, 400, 645, 535]],
      "fixed_rects": [],
      "desk_only_rects": [[575, 465, 630, 530], [420, 530, 550, 590]]
    }
  }
}
```

The minimal example (`examples/minimal/minimal.json`) shows the
walk-only shape: two directions, no scene, and declared
`walk_stability` tolerances for a squashing slime.

## Validation of configs

- A config that references a missing file, an out-of-range rectangle,
  or an empty/inverted measurement region is a **configuration error**
  (exit code `2`), not a validation failure.
- An empty or inverted region in `scene.geometry` is a failure, never
  a silent pass — see [limitations.md](limitations.md) §12.
- `paf validate` re-checks the config against the delivered files; a
  manifest that disagrees with the files on disk fails validation.
- Unknown keys are ignored (forward compatibility); known keys are
  validated strictly.
