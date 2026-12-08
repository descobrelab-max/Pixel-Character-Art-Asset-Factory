# Pixel Character Art Asset Factory

> **Deterministic post-processing, validation, and delivery for pixel-art game characters.**
> Art comes from your tools. This factory makes it shippable.

Pixel Character Art Asset Factory takes externally generated pixel-art sprite sheets — the kind
produced by an image generator, a pixel artist, or any other art tool — and turns
them into a consistent, validated, engine-ready character library: background
keying, standardized sheet layouts, layered desk/scene composition, automated
technical validation, manifests, overviews, and animated previews.

## What this tool is NOT

This is important, so it is stated plainly:

- **Pixel Character Art Asset Factory does NOT generate images.** It contains no image
  generation model, no diffusion pipeline, and no art prompt. The art always
  comes from an external tool of your choice (an image generator, a human
  pixel artist, or any other source).
- It does **not** judge artistic quality. Automated validation checks
  dimensions, transparency, frame distinctness, anchors, and stability — it
  cannot tell you whether a character looks good. Visual inspection is a
  required, separate step (see [docs/limitations.md](docs/limitations.md)).
- It does **not** invent missing art. If a direction, a pose, or an accessory
  is absent from the source sheets, the tool reports it; it will not draw it
  for you.
- It is **not** a game engine. It produces assets (PNG sheets, cards, GIF
  previews, manifests) that engines such as Godot or Unity can consume.

The pipeline is deliberately split into four layers
(see [docs/architecture.md](docs/architecture.md)):

1. **External artistic generation** — outside this tool.
2. **Deterministic processing** — keying, standardization, composition.
3. **Automated technical validation** — measurable, repeatable checks.
4. **Visual / artistic validation** — a human checklist, never automated away.

## The problem it solves

Generating pixel-art characters with an external tool is easy. Shipping 28 of
them as one coherent library is not. In practice, generated sheets drift:

- backgrounds are not perfectly uniform, so keying leaves fringes;
- sheets arrive in different sizes and need padding or cropping without
  resampling;
- a scene (desk, monitor, plant, notebook) slides a few pixels between poses,
  so compositing it per-pose produces a shaky result;
- mirrored directions (left = mirror of right) must stay cell-by-cell
  consistent, including asymmetric accessories;
- "it looks fine" is not a check — without fixed anchors, frame-diff
  thresholds, and stability measurements, regressions slip in silently.

Pixel Character Art Asset Factory encodes the fixes for all of that as a repeatable,
config-driven pipeline, so every character in a library is processed,
measured, and delivered the same way.

## Features

- **Background keying** — removes a solid background colour (with tolerance)
  and produces sprites with real alpha transparency. Includes despill and a
  1 px erosion pass to reduce colour fringes.
- **Sheet standardization** — walking sheets (4 directions × 4 frames) and
  desk/scene sheets (4 states) normalized to fixed cell and sheet sizes,
  padded or cropped without resampling, with a fixed foot anchor.
- **Mirrored directions** — one direction can be declared as the mirror of
  another (`mirror_of`), validated cell by cell, with rules for asymmetric
  accessories.
- **Layered scene composition** — a fixed scenery layer (desk, monitor, plant,
  notebook) is built once from the first pose and reused for every state, so
  the scene is pixel-identical across states; only the character zone changes.
  The scenery layer is also saved on its own for inspection.
- **Automated validation** — file presence and exact dimensions, real
  transparency, empty/duplicate frames, consecutive-frame diffs, mirror
  order, foot-anchor stability, walking stability (head/foot/height), fixed
  scene-region stability, overview and GIF integrity, manifest ↔ files
  consistency. Exit code `1` on validation failure, `2` on usage or
  configuration error.
- **Manifests and reports** — every processed character gets a `manifest.json`
  and a `validation.json` written from the files actually delivered.
- **Before/after comparison** — `paf compare` builds a self-contained HTML
  page comparing two versions of a character side by side, at enlarged
  resolution and at real scale, with a diff summary — so a correction is
  approved from the comparison, not from memory.
- **Geometry measurement** — `paf measure` reports per-state geometry
  landmarks (head top, monitor top, desk line, hand positions) and, with
  `--reference`, the deviations from another character that already meets
  the standard.
- **Hole/gap validation** — transparency trapped inside the scene (a hole
  or gap where the background shows through a region that should be solid)
  is a validation failure in `validate` and `validate-library`.
- **Scene reuse** — the `scenario_source` scene option reuses another
  character's scenery layer (`<scene-name>-scenery.png` in
  `out/<reference>/`) instead of building a new one, so a character with
  a good scene never needs a patched one.
- **Overviews and deliverables** — per-character overviews, a whole-library
  overview, and animated GIF previews (per direction plus one consolidated
  preview per character). (A demo HTML page is **not** shipped in 0.1.0 —
  see [docs/limitations.md](docs/limitations.md) §11.)
- **Config-driven, per-character** — no character-specific rule lives in the
  shared code. Everything specific to a character (background colour, cell
  sizes, anchor, scene geometry) lives in that character's config file.
- **MCP server** — exposes the pipeline to AI coding assistants through the
  Model Context Protocol. See [MCP](#mcp) below and `docs/mcp.md`.
- **Skill** — a ready-to-use skill for AI coding assistants lives in
  `skills/pixel-character-art-asset-factory/`.

## Provenance

Pixel Character Art Asset Factory was extracted from an internal pipeline that was validated
in production on a complete character library: **28 characters, 168 main
assets, 448 walking frames, 588 visual elements, 140 GIFs, 346 automated
tests passing, 0 px of residual keying-marker colour in the final files**.
The extraction generalizes the pipeline — no character, project, or internal
name from that library is carried over. The demo character in this repository
(`examples/demo-knight/`) is a new, generic example created for this project.

## Requirements

- Python **3.10** or later.
- Pillow, NumPy, SciPy (installed automatically with the package).
- The MCP server additionally requires the MCP Python SDK
  (`mcp` package) — install it with `pip install "pixel-character-art-asset-factory[mcp]"`;
  see [docs/mcp.md](docs/mcp.md).

## Installation

From a checkout (development install):

```bash
git clone https://github.com/<org>/pixel-character-art-asset-factory.git
cd pixel-character-art-asset-factory
pip install -e .
```

Once published on PyPI (planned, not yet available — see
[docs/roadmap.md](docs/roadmap.md)):

```bash
pip install pixel-character-art-asset-factory
```

Verify the install:

```bash
paf version
python -m pixel_character_art_asset_factory version
```

## Quickstart

The repository ships a demo character, `demo-knight`, in
`examples/demo-knight/`. It is a generic knight used to exercise the full
pipeline end to end.

```bash
# 1. Create a project skeleton (config + directories)
paf init

# 2. Process the demo character (raw sheets -> standardized assets + validation)
paf process --character demo-knight --validate

# 3. Validate a character that already exists (without reprocessing)
paf validate --character demo-knight

# 4. Regenerate overviews and animated previews
paf overviews
paf deliverables --character demo-knight

# 5. Validate the whole library at once
paf validate-library
```

> **Note:** character selection uses `--character` (required by
> `paf process` and `paf deliverables`; optional for `paf validate` —
> without it, the whole library is validated). `paf process` also
> accepts `--asset` (e.g. `walk-front.png`) to process a single asset
> and `--validate` to validate after processing. `paf init` accepts
> `--name <character>` to also write a starter config. Run
> `paf <subcommand> --help` for the options of the version you have
> installed. The subcommand names and exit codes documented here are
> stable; `compare` and `measure` are new in 0.2.0 (the rest were
> verified against 0.1.0).

The standard workflow for a new character is:

1. Generate the art with an external tool (walking sheets, desk/scene sheet,
   card image) and place the raw files under the character's `raw/` directory.
2. Write the character's config file (see
   [docs/configuration.md](docs/configuration.md)) — background colour,
   cell sizes, foot anchor, scene geometry.
3. Run `paf process --character <name> --validate`.
4. Run the **visual checklist** in [docs/limitations.md](docs/limitations.md)
   — automated validation passing is necessary but not sufficient.
5. Run `paf deliverables --character <name>` and `paf overviews` to regenerate previews.

## Regenerating art

When a character comes out wrong, the correct move is usually to
regenerate the source art, not to patch the delivered files. The
[regeneration guide](docs/regeneration.md) covers the four lessons
that govern corrections — never use the defective version as the
generation reference, revalidate **all** states after any edit,
automated approval never replaces visual inspection, and regenerate
instead of compensating with crops and masks — plus the recommended
flow (generate → process → validate → measure → inspect visually →
compare before/after → deliver) and the `compare`, `measure`, and
`scenario_source` tools that support it.

## CLI reference

| Subcommand | Purpose |
|---|---|
| `paf init` | Create a project skeleton: `configs/`, `characters/`, `out/`, `logs/`. With `--name <character>` also writes a starter config `configs/<character>.json` and `characters/<character>/raw/`. `--force` overwrites an existing starter config. |
| `paf process` | Process raw sheets into standardized assets, with optional validation. |
| `paf validate` | Validate an already-processed character without reprocessing. |
| `paf validate-library` | Validate every character in the output library. |
| `paf overviews` | Regenerate library-wide overviews. |
| `paf compare --character <name> --before <dir> --after <dir> --output <file.html>` | Build a self-contained HTML page comparing two versions of a character side by side, at enlarged resolution and at real scale, with a diff summary. |
| `paf measure --character <name> [--reference <other>] [--json]` | Measure per-state geometry landmarks (head top, monitor top, desk line, hand positions); with `--reference`, show the deviations from another character. `--json` prints machine-readable output. |
| `paf deliverables` | Regenerate per-character previews (overviews, GIFs). |
| `paf version` | Print the installed version. |

The package also works as a module: `python -m pixel_character_art_asset_factory <subcommand>`.

**Exit codes:** `0` — success / all checks passed; `1` — validation
failure (details in the log / validation report); `2` — usage or
configuration error. Logs go to stdout and to a log file under `logs/`
(`logs/paf-YYYY-MM-DD.log`).

### What validation checks

- All expected files present, with exact dimensions.
- Real transparency (alpha) in sprites; cards are exempt.
- 4 frames per sheet, no empty frames, no duplicated frames.
- Consecutive-frame diffs above a minimum threshold (no near-identical pairs).
- Mirror order: the mirrored direction equals the source direction,
  cell by cell.
- Foot anchor stable (variation ≤ 1 px) and walking stability
  (head ≤ 2 px, foot ≤ 1 px, height ≤ 2 px).
- Fixed scene regions stable across states (desk front, monitor, plant,
  notebook, keyboard) and monitor top-edge position per state (≤ 2 px).
- No trapped transparency: fully transparent pixels enclosed inside the
  scene are a failure (holes/gaps).
- Overviews and GIFs intact (correct frame count, looping).
- Manifest consistent with the files actually delivered.

Checks that cannot be automated — walking direction per frame, true leg
alternation, identity preservation, loop closure — are listed in the visual
checklist in [docs/limitations.md](docs/limitations.md) and do **not** count
as automated approval.

## MCP

Pixel Character Art Asset Factory ships an MCP (Model Context Protocol) server that exposes
the pipeline — processing, validation, overviews, deliverables — as tools an
AI coding assistant can call. The server is documented in full in
`docs/mcp.md` (maintained separately); in short, it lets an assistant run the
same deterministic pipeline on a character directory without hand-typing CLI
commands, and read back the validation report.

How to start it:

```bash
python -m pixel_character_art_asset_factory.mcp_server --root /path/to/project
```

The server speaks MCP over stdio and exposes six tools:
`list_characters`, `process_character`, `validate_character`,
`validate_library`, `get_manifest`, and `get_validation_report`. Full
documentation, including the security limits and client registration
examples, is in [docs/mcp.md](docs/mcp.md).
The server's safety limits are fixed and documented in
[SECURITY.md](SECURITY.md): a configurable working root, no path traversal,
no shell execution, writes only inside the authorized output directory.

## Skill

An agent skill for AI coding assistants is bundled in
`skills/pixel-character-art-asset-factory/`. It describes the workflow (generate art
externally → configure → process → validate → visually inspect → deliver)
so an assistant can drive the pipeline correctly without re-reading this
README. See `skills/pixel-character-art-asset-factory/SKILL.md`.

## Architecture

The package is organized into focused modules — `keying`, `sheets`,
`scenery`, `validation`, `manifests`, `deliverables`, `config`, `cli` —
across four layers: (1) external artistic generation, (2) deterministic
processing, (3) automated technical validation, (4) visual/artistic
validation. Full details: [docs/architecture.md](docs/architecture.md).

## Known limitations

This tool inherits known limitations from the validated pipeline it was
extracted from — generated scenery drifts between poses, a subtle magenta
fringe can appear at enlarged scale, the keyboard comes from the poses and is
not pixel-identical, and automated validation never replaces visual
inspection. They are documented honestly, not hidden, in
[docs/limitations.md](docs/limitations.md).

## Roadmap

0.1.0 is the extraction release: CLI, config, validation, deliverables, MCP
server, skill. 0.2.0 adds the correction tooling: `paf compare` and
`paf measure`, hole/gap validation in `validate`/`validate-library`, the
`scenario_source` scene option, and the regeneration guide
([docs/regeneration.md](docs/regeneration.md)). Planned (not implemented):
PyPI publication, MCP registry listings, skill distribution, Godot/Unity
exporters, an Apify actor, and a hosted service. See
[docs/roadmap.md](docs/roadmap.md).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Tests run with:

```bash
python -m pytest tests/ -q
```

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE).
The comparison that led to this choice (MIT vs Apache 2.0 vs AGPL 3.0) is
documented in [docs/licensing.md](docs/licensing.md).
