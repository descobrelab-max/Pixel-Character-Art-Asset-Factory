---
name: pixel-character-art-asset-factory
description: Deterministic post-processing, validation and delivery for pixel-art game characters — keying, sheet standardization, layered scene composition, automated validation, manifests, overviews and GIF previews. Use when the user works on a pixel-art character library, asks to process/validate character sprite sheets, or mentions `paf`, `pixel-character-art-asset-factory`, walk sheets, desk scenes, manifests or validation reports.
---

# Pixel Character Art Asset Factory

Pixel Character Art Asset Factory turns externally generated pixel-art sprite sheets
into a consistent, validated, engine-ready character library. It does
**not** generate art: the art always comes from an external tool (an
image generator, a pixel artist, or any other source). This skill tells
an assistant how to drive the pipeline correctly.

## When to use this skill

- The user asks to process, validate, or deliver a pixel-art character
  (walk sheets, desk/scene sheet, card).
- The user asks about a `validation.json` / `manifest.json`, a failed
  validation, or why a character does not pass.
- The user mentions `paf`, `pixel-character-art-asset-factory`, or a project with
  `configs/`, `characters/`, `out/` directories.

Do **not** use this skill to generate images, judge artistic quality,
or invent missing art (a missing direction, pose, or accessory). Report
what is missing; never draw it.

## Project layout

```
<project-root>/
  configs/<name>.json        # one config per character (JSON or YAML)
  characters/<name>/raw/     # raw sheets: walk-*.webp/png, desk.webp/png, card.png
  out/<name>/                # processed assets, manifest.json, validation.json, previews/
  logs/                      # paf-<date>.log
  examples/<name>/           # shipped examples (demo-knight, minimal)
```

A character config lives at `configs/<name>.json` (or `.yaml`/`.yml`);
the shipped examples keep their config at
`examples/<name>/<name>.json` with raw art in `examples/<name>/raw/`.
See `docs/configuration.md` in the project for the full schema.

## CLI

The CLI is `paf` (also `python -m pixel_character_art_asset_factory`). Every command
takes `--root <project-dir>` (default: current directory). Exit codes:
`0` success / all checks passed, `1` validation failure,
`2` usage or configuration error. Logs go to stdout and to
`logs/paf-<date>.log`.

| Command | Purpose |
|---|---|
| `paf init [--name <name>]` | Scaffold a project; `--name` also writes a starter config |
| `paf process --character <name> [--asset <file>] [--validate]` | Raw art → standardized assets (+ validation when `--validate` or when processing the full character) |
| `paf validate --character <name>` | Validate a delivered character without reprocessing |
| `paf validate-library` | Validate every character in `out/` |
| `paf deliverables --character <name>` | Regenerate overview + GIFs for one character |
| `paf overviews` | Regenerate library-wide overviews |
| `paf compare --character <name> --before <dir> --after <dir> --output <file.html>` | Self-contained HTML page comparing two versions of a character side by side, at enlarged resolution and at real scale, with a diff summary |
| `paf measure --character <name> [--reference <other>] [--json]` | Per-state geometry landmarks (head top, monitor top, desk line, hand positions); with `--reference`, deviations from another character |
| `paf version` | Print the installed version |

## Workflow

Follow this order for every character. Do not skip the visual check:
automated validation passing is necessary but not sufficient.

### 1. Confirm the art and the config

- Raw sheets are in the character's `raw/` directory.
- The config matches the art: `keying.color` is the exact background
  colour as an `[R, G, B]` list, `keying.tolerance` is `[lo, hi]`;
  each direction declares `name`, output `file`, `cell` `[w, h]`,
  `sheet_size` `[cell_w * frames, cell_h]`, and `frames`;
  `foot_anchor_y` is the feet Y inside one cell; `card` declares
  `file` and `size`; an optional `scene` declares `profile`, `name`,
  `file`, `states`, `cell`, `sheet_size`, and `geometry`. An optional
  `scene.scenario_source` reuses another character's scenery layer
  (`<scene-name>-scenery.png` in `out/<reference>/`) instead of
  building a new one.
- A direction with `mirror_of` needs no raw sheet of its own; it is
  generated and validated as the cell-by-cell mirror of the named
  direction. Mirror chains are not supported.

### 2. Process

```bash
paf --root <project> process --character <name>
# or, from inside the project directory:
paf process --character <name>
```

This writes the assets to `out/<name>/`, regenerates the overview and
GIF previews, writes `manifest.json` and `validation.json`, and
validates. A single asset can be reprocessed with
`--asset <output-file>` (e.g. `--asset walk-front.png`); add
`--validate` to validate after a single-asset run.

### 3. Validate (and read the report)

```bash
paf validate --character <name>
paf validate-library   # whole library
```

Then read `out/<name>/validation.json`:

- `"passed": true` with `"failures": []` means the automated checks
  passed.
- `"failures"` is a list of human-readable strings, e.g.
  `"walk-right.png: transparency only 12.3% (minimum 40.0%)"` or
  `"manifest.json: missing asset desk.png"`.
- `"report"` maps each expected file to its measurements: `size` /
  `size_ok`, `transparent_pct`, `keying_residue_px`,
  `frame_diffs` (mean RGB difference between consecutive frames;
  below 10.0 is near-identical), `walk_stability`
  (`head_top_spread` / `foot_y_spread` / `height_spread` vs the
  config tolerances), `foot_anchor_y`. For a scene,
  `"scene_fixed_regions"` reports the stability of the desk front,
  monitor, plant, notebook and keyboard band across states.

How to react to common failures:

| Failure | Meaning / fix |
|---|---|
| `missing file: <f>` | Raw art missing or the asset was never processed — check `raw/` and re-run `process` |
| `size X != Y` | Delivered sheet has the wrong dimensions — check the config `cell` / `sheet_size` against the raw art |
| `transparency only N% (minimum 40.0%)` | Keying did not remove enough background — check `keying.color` / `keying.tolerance` |
| `N px of residual keying colour` | Keying left the background colour in opaque pixels — tighten the tolerance or fix the art |
| `duplicate frames` / `near-identical consecutive frames` | The walk cycle is not a real animation — check the source frames |
| `unstable walk {...}` | Head/foot/height spread exceeds the config tolerances — either fix the art alignment or declare the *measured* tolerances in `walk_stability` (they are recorded in the manifest, so a relaxed tolerance is always visible, never silent) |
| `not the mirror of ...` | The mirrored direction drifted from its source — reprocess; do not hand-edit one side |
| `scene: <region> not stable across states` | The scenery moved between poses — check `scene.geometry` against the art |
| `manifest.json: missing asset <f>` | The manifest disagrees with the files on disk — re-run `process` (the manifest is written from the files actually delivered) |

Never "fix" a validation failure by editing a delivered file by hand
or by loosening a threshold without measuring it first. The numbers in
`validation.json` are the evidence; the config is where a measured
tolerance belongs.

### 4. Visual check (mandatory, human)

Automated validation cannot check walking direction per frame, true
leg alternation, identity preservation, or loop closure. Open
`out/<name>/previews/overview.png` and the GIFs in
`out/<name>/previews/` and run the visual checklist in
`docs/limitations.md` of the project. A character is done only when
both the automated validation and the visual check pass.

When a character comes out wrong, regenerate the source art instead
of patching the delivered files: see the regeneration guide in
`docs/regeneration.md` (never use the defective version as the
generation reference; revalidate all states after any edit; automated
approval never replaces visual inspection). To judge a correction,
measure it (`paf measure --character <name> [--reference <other>]`)
and compare before/after side by side
(`paf compare --character <name> --before <old-dir> --after <new-dir>
--output <file.html>`) before delivering.

### 5. Deliverables

```bash
paf deliverables --character <name>   # per-character overview + GIFs
paf overviews                          # library-wide overviews
```

## `manifest.json`

`out/<name>/manifest.json` is written from the files actually
delivered (never from a plan). It records:

- `character`, `display_name`;
- `standard`: the config-derived values the assets were built with
  (keying, directions, foot anchor, animation duration,
  walk-stability tolerances, card, scene + geometry);
- `assets`: per-file measurements (same data as the validation report);
- `scene_fixed_regions` (when the character has a scene);
- `element_count`: walk frames, scene states, card, total.

Use the manifest to answer "what was this character built with?" and
`validation.json` to answer "does it pass?".

## MCP server

The same pipeline is available as MCP tools (stdio) for assistants
that prefer tools over the CLI:

```bash
python -m pixel_character_art_asset_factory.mcp_server --root <project>
```

Tools: `list_characters`, `process_character`, `validate_character`,
`validate_library`, `get_manifest`, `get_validation_report`. Full
documentation: `docs/mcp.md` in the project. The server is optional —
everything it does is also available through the CLI above.

## Helper scripts

`scripts/` contains small wrappers around the CLI:

- `scripts/validate.sh <character> [root]` — validate one character
  (defaults: root = `$PAF_ROOT` or `.`).
- `scripts/process.sh <character> [root]` — process + validate one
  character.

Both are POSIX shell, take the project root as an optional second
argument, and pass through the CLI's exit code.

## Rules to remember

- No dimension is hardcoded: every size comes from the character's
  config. If a size looks wrong, fix the config, not the code.
- Never resample art: sheets are padded or cropped to the configured
  size, never distorted.
- The card shows **photo + name only** — no class, stats, or other
  data. This is a fixed project rule, not a per-character choice.
- A relaxed `walk_stability` tolerance must be the *measured* drift of
  that character's art, and it is recorded in the manifest.
- An empty or inverted measurement region is a failure, never a
  silent pass.
- When the source art is wrong, regenerate it — do not compensate
  with crops or masks on the delivered files (see
  `docs/regeneration.md`).
- Keep the register concrete and practical: report the numbers from
  `validation.json`, the file paths, and the next command to run.
