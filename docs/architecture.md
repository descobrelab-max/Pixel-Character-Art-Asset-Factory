# Architecture

Pixel Character Art Asset Factory is a small, deterministic, config-driven pipeline. It is
organized into focused modules, grouped into four layers. The layering is
the architecture: each layer has one job, and no layer does another layer's
job.

## The four layers

```
Layer 1 — External artistic generation   (outside this tool)
Layer 2 — Deterministic processing       (keying, sheets, scenery)
Layer 3 — Automated technical validation (validation, manifests)
Layer 4 — Visual / artistic validation   (human checklist, outside the code)
```

### Layer 1 — External artistic generation

Art comes from outside: an image generator, a pixel artist, or any other art
tool. This layer is **not part of this package** and never will be (see the
roadmap's "explicitly out of scope"). Its outputs are the inputs of layer 2:
walking sheets (4 directions × 4 frames), a desk/scene sheet (4 states), and
a card image, placed under the character's `raw/` directory.

The contract between layer 1 and layer 2 is the character config
([configuration.md](configuration.md)): background colour, cell and sheet
sizes, foot anchor, scene geometry. If the art does not match the config,
processing fails loudly instead of silently "fixing" the art.

### Layer 2 — Deterministic processing

Same input + same config = same output, byte for byte. No randomness, no
model calls, no network. Processing is split into three modules:

- **`keying`** — removes the solid background colour (with tolerance),
  despill, 1 px erosion, and produces real alpha transparency. The keying
  marker colour is magenta; residual marker pixels in final files are a
  validation failure (the source library measured 0 px).
- **`sheets`** — standardizes sheet layouts: splits sheets into cells,
  pads (with the marker colour) or crops sheets that arrive at the wrong
  size without resampling, mirrors directions declared with `mirror_of`,
  and enforces the foot anchor. There is no vertical resampling in 0.1.0
  (see [limitations.md](limitations.md) §7).
- **`scenery`** — builds the fixed scenery layer once from pose 1 (desk,
  monitor, plant, notebook), restores the monitor from a stable column
  range, inpaints the keyboard band from the nearest horizontal neighbour
  inside the band so the plant and monitor never leak into the keyboard,
  and composites each state as scenery + character zone only. The scenery
  layer is also saved on its own (`<scene-name>-scenery.png`, e.g.
  `desk-scenery.png`) for independent inspection. No rigid realignment is
  applied in 0.1.0: poses are composited as-is, so drift between generated
  poses is not corrected — see [limitations.md](limitations.md) §2.

### Layer 3 — Automated technical validation

- **`validation`** — runs every measurable check: file presence and exact
  dimensions; real transparency (≥ 40% alpha in sprites; cards exempt);
  4 frames per sheet, no empty or duplicate frames; consecutive-frame diffs
  above a minimum threshold; mirror order cell by cell; foot-anchor
  stability (≤ 1 px); walking stability (head ≤ 2 px, foot ≤ 1 px, height
  ≤ 2 px); fixed scene-region stability (desk front, monitor, plant,
  notebook, keyboard) and monitor top-edge position per state (≤ 2 px);
  overview and GIF integrity; manifest ↔ files consistency. Empty or
  inverted measurement regions are failures, never silent passes.
  Since 0.2.0, validation also fails on enclosed transparency: a
  transparent region fully surrounded by opaque pixels inside a cell
  (a hole or a slit in the character or the scene) that persists in
  every cell of the sheet is reported with its bounding box. Natural
  gaps that open and close as parts move are not persistent and are not
  reported — see `validation.detect_enclosed_transparency`.
- **`manifests`** — writes `manifest.json` and `validation.json` **from the
  files actually delivered**, in two passes where needed (validation runs,
  then the manifest is written from the validation report), so the manifest
  can never describe files that do not exist.
- **`deliverables`** — builds the human-facing outputs from final files
  only: per-character overviews, the library-wide overview (cards plus
  characters standing at the same scale, feet aligned), the animations
  overview, per-direction GIFs plus one consolidated animated preview per
  character, and the demo HTML page.

### Layer 4 — Visual / artistic validation

A human checklist, not code. Direction per frame, true leg alternation,
identity preservation, loop closure, and overall look are verified by a
person against the checklist in [limitations.md](limitations.md). Layer 3
passing is necessary but never sufficient. This layer is deliberately kept
outside the package: automating it would mean pretending a pixel diff can
judge art.

## Package modules

```
pixel_character_art_asset_factory/
  __init__.py
  __main__.py      # `python -m pixel_character_art_asset_factory`
  cli.py           # subcommands: init, process, validate, validate-library,
                   #   overviews, deliverables, compare, measure, version;
                   #   exit codes 0/1/2
  config.py        # config loading, defaults, schema validation
  keying.py        # background removal, despill, erosion
  sheets.py        # cell splitting, padding/cropping, mirroring, anchors
  scenery.py       # fixed scenery layer, rigid realignment, compositing
  validation.py    # all automated checks
  manifests.py     # manifest.json / validation.json generation
  deliverables.py  # overviews, GIFs, demo page
  compare.py       # before/after comparison pages (0.2.0)
  measure.py       # geometry landmarks per state (0.2.0)
  mcp_server.py    # MCP server (optional; requires the `mcp` package)
                   #   entry point: `python -m pixel_character_art_asset_factory.mcp_server`
                   #   (see docs/mcp.md)
```

Module and entry-point names are as implemented in 0.2.0 and verified:
console scripts `paf` and `pixel-character-art-asset-factory` (see `pyproject.toml`,
`[project.scripts]`), module invocation `python -m pixel_character_art_asset_factory`,
and the MCP server module `pixel_character_art_asset_factory.mcp_server`.

## Data flow

```
raw sheets + card + config
        │
        ▼
   ┌─────────┐
   │ keying  │   background -> alpha
   └────┬────┘
        ▼
   ┌─────────┐
   │ sheets  │   standardize cells, mirror, anchor
   └────┬────┘
        ▼
   ┌─────────┐
   │ scenery │   fixed layer + character zone per state
   └────┬────┘
        ▼
   ┌────────────┐
   │ validation │   checks on the delivered files
   └────┬───────┘
        ▼
   ┌────────────┐
   │ manifests  │   manifest.json + validation.json
   └────┬───────┘
        ▼
   ┌──────────────┐
   │ deliverables │   overviews, GIFs, demo page
   └──────────────┘
        │
        ▼
  visual checklist (human) ──► approved library
```

## Design rules

1. **No character-specific rule in shared code.** Anything specific to a
   character lives in that character's config. Shared-code changes to fix
   one character's art are rejected.
2. **The original art rules.** When a briefing assumption conflicts with the
   delivered source art, the art wins; nothing is invented (no weapon,
   artefact, or accessory that does not exist in the originals).
3. **Determinism.** No randomness, no timestamps in outputs, no network.
   The same inputs produce the same outputs.
4. **Validate the delivered files, not the intention.** Validation reads
   `out/`, never the in-memory plan. Manifests are written from the
   validation report.
5. **Fail loudly.** A missing file, a wrong size, an empty region, or a
   broken mirror is an error with an exit code — never a silent default.
6. **No absolute paths.** Everything is relative to the project directory,
   so the project is portable across machines and operating systems
   (Windows and Linux are both supported; CI runs both).
7. **Tests are part of the design.** The source pipeline grew from 17 to 346
   tests as the library grew, including a negative test (deliberately
   truncated image) that must fail. The test suite runs with
   `python -m pytest tests/ -q`.

## Dependencies

- **Pillow** — image I/O, compositing, GIF output.
- **NumPy** — arrays, masks, frame diffs, stability measurements.
- **SciPy** — dev/test only: `tests/test_scenery.py` uses it to cross-check
  the pure-NumPy `binary_opening_3x3` implementation. It is not a runtime
  dependency (declared in the `dev` extra in `pyproject.toml`).
- **MCP Python SDK (`mcp`)** — optional; only for the MCP server.

Dependency licenses are recorded in [licensing.md](licensing.md).
