# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html)
from the first stable release.

## [Unreleased]

- Nothing yet.

## [0.2.0] — 2026-12-07

### Added

- `paf compare --character <name> --before <dir> --after <dir> --output <file.html>`:
  builds a self-contained HTML page comparing two versions of a character
  side by side, at enlarged resolution and at real scale, with a diff
  summary — so a correction is approved from the comparison, not from
  memory.
- `paf measure --character <name> [--reference <other>] [--json]`: measures
  per-state geometry landmarks (head top, monitor top, desk line, hand
  positions) and, with `--reference`, shows the deviations from another
  character; `--json` prints machine-readable output.
- Hole/gap validation integrated into `validate` and `validate-library`:
  transparency trapped inside the scene is a failure.
- `scenario_source` scene config option: reuses the scenery layer
  (`<scene-name>-scenery.png` in `out/<reference>/`) of another character
  instead of building a new one.
- Regeneration guide (`docs/regeneration.md`): four lessons for correcting
  characters — never use the defective version as the generation reference,
  revalidate all states after any edit, automated approval never replaces
  visual inspection, and regenerate instead of compensating with crops
  and masks — plus the recommended correction flow.

### Changed

- `validate` and `validate-library` now fail on transparency trapped
  inside the scene (holes/gaps); previously such pixels were not checked.

## [0.1.0] — 2026-12-07

### Added

- First public release: extraction of a validated internal asset pipeline
  into a standalone, config-driven open-source package, generalized so no
  internal project, character, or workflow name is carried over.
- Package `pixel-character-art-asset-factory` (Python ≥ 3.10) with console scripts `paf`
  and `pixel-character-art-asset-factory`, and `python -m pixel_character_art_asset_factory` support.
- CLI subcommands: `init`, `process`, `validate`, `validate-library`,
  `overviews`, `deliverables`, `version`; exit codes 0 (success), 1
  (validation failure), 2 (usage or configuration error).
- Deterministic processing: background keying with despill and 1 px erosion,
  sheet standardization (padding/cropping without resampling — no vertical
  resampling in 0.1.0), mirrored directions via `mirror_of`, fixed foot
  anchor, layered desk/scene composition with a standalone scenery layer.
  (Rigid realignment of drifting poses is **not** implemented in 0.1.0 —
  see `docs/limitations.md` §2 and §7.)
- Automated validation: file presence and exact dimensions, real alpha
  transparency, empty/duplicate frames, consecutive-frame diffs, mirror
  order, foot-anchor and walking stability, fixed scene-region stability,
  monitor top-edge position per state, overview and GIF integrity,
  manifest ↔ files consistency. Empty or inverted measurement regions are
  failures, never silent passes.
- Manifests: `manifest.json` and `validation.json` written from the files
  actually delivered.
- Deliverables: per-character overviews, library-wide overviews, per-direction
  GIFs plus one consolidated animated preview per character. (A demo HTML
  page is **not** shipped in 0.1.0 — see `docs/limitations.md` §11.)
- Demo character `examples/demo-knight/` exercising the full pipeline.
- MCP server exposing the pipeline to AI coding assistants (documented in
  `docs/mcp.md`).
- Agent skill in `skills/pixel-character-art-asset-factory/`.
- Documentation: README (English and pt-BR), architecture, configuration,
  known limitations (including the adapted visual checklist), licensing
  comparison (MIT × Apache 2.0 × AGPL 3.0), roadmap.
- Test suite (`python -m pytest tests/ -q`) and GitHub Actions CI
  (Ubuntu + Windows × Python 3.10/3.11/3.12).

### Provenance

- Extracted from an internal pipeline validated on a complete character
  library: 28 characters, 168 main assets, 448 walking frames, 588 visual
  elements, 140 GIFs, 346 automated tests passing, 0 px of residual keying
  colour in the final files. The extraction generalizes the pipeline; no
  internal names are included.

### Known limitations

- See [docs/limitations.md](docs/limitations.md): generated scenery drifts
  between poses (rigid realignment not implemented in 0.1.0); subtle magenta
  fringe at enlarged scale; keyboard comes from the poses and is not
  pixel-identical; scene corner is an occlusion zone; vertical normalization
  not implemented in 0.1.0; automated validation never replaces visual
  inspection; the demo HTML page is not shipped in 0.1.0.
- Licensed under the MIT License — see [LICENSE](LICENSE) and
  [docs/licensing.md](docs/licensing.md) for the comparison that led to
  this choice.
