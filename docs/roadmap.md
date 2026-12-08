# Roadmap

All items below are **planned, not implemented**, unless marked delivered.
Nothing in this document is a promise of a date; it is the author's
statement of direction. The project license is **MIT**, decided
2026-12-07 — see [licensing.md](licensing.md).

## 0.1.0 — Extraction release

Status: **delivered 2026-12-07** (released on GitHub as v0.1.0).

- Extract the validated internal pipeline into a standalone, config-driven
  package (`pixel-character-art-asset-factory`, Python ≥ 3.10).
- CLI: `init`, `process`, `validate`, `validate-library`, `overviews`,
  `deliverables`, `version`; exit codes 0/1/2.
- Modules: `keying`, `sheets`, `scenery`, `validation`, `manifests`,
  `deliverables`, `config`, `cli`.
- Demo character `examples/demo-knight/` exercising the full pipeline.
- Automated test suite (`python -m pytest tests/ -q`) and GitHub Actions CI
  (Ubuntu + Windows × Python 3.10/3.11/3.12).
- MCP server exposing the pipeline to AI coding assistants.
- Agent skill in `skills/pixel-character-art-asset-factory/`.
- Documentation: README (EN + pt-BR), architecture, configuration,
  limitations, licensing comparison, this roadmap.
- License: MIT (Copyright (c) 2026 Jefferson Pintor) — see
  [licensing.md](licensing.md).

## 0.2.0 — Correction tooling (delivered 2026-12-07)

- `paf compare`: self-contained HTML page comparing two versions of a
  character side by side, at enlarged resolution and at real scale, with
  a diff summary. **Delivered.**
- `paf measure`: per-state geometry landmarks (head top, monitor top,
  desk line, hand positions), with `--reference` deviations from another
  character and `--json` output. **Delivered.**
- Hole/gap validation integrated into `validate` and `validate-library`:
  transparency trapped inside the scene is a failure. **Delivered.**
- `scenario_source` scene config option: reuse another character's
  scenery layer (`<scene-name>-scenery.png` in `out/<reference>/`)
  instead of building a new one. **Delivered.**
- Regeneration guide (`docs/regeneration.md`): four lessons for
  correcting characters and the recommended correction flow.
  **Delivered.**

## 0.3.0 — Publication (planned, not implemented)

Originally scoped for 0.2.0; moved here when 0.2.0 became the correction
tooling release.

- Publish the package on **PyPI** (`pip install pixel-character-art-asset-factory`).
- Pin and audit dependency versions; re-verify dependency licenses at
  release time (see [licensing.md](licensing.md) §4).
- Publish the demo character's source sheets so the quickstart is runnable
  from a bare `pip install`.
- Tag the first stable release; adopt semantic versioning from here on.

## 0.4.0 — MCP distribution (planned, not implemented)

- List the MCP server in **MCP registries** (official registry and community
  registries, as applicable at the time).
- Document the server's tools, resources, and transports in `docs/mcp.md`
  (server reference, not just the short section in the README).
- Publish the skill for distribution to AI coding assistants
  (**Claude Code**, **Codex**, and other skill-compatible tools) — packaging
  and install path to be decided at the time.
- Harden the MCP server's sandboxing (working-root enforcement, resource
  limits) and document it in `SECURITY.md`.

## 0.5.0 — Engine exporters (planned, not implemented)

- **Godot** exporter: import-ready spritesheet resources / scene
  description for the standardized assets.
- **Unity** exporter: equivalent sprite + animation-clip metadata.
- Both exporters consume the same manifests and validation reports; no new
  art is generated.
- Keep exporters optional (extras or separate subcommands) so the core
  package stays dependency-light.

## 0.6.0 — Apify actor (planned, not implemented)

- Package the pipeline as an **Apify actor**: upload raw sheets, get
  standardized assets, validation reports, and previews back.
- Actor inputs mirror the character config schema; outputs mirror the
  deliverables directory.
- Pricing and usage limits to be decided at the time; the actor is a
  distribution channel for the same deterministic pipeline, not a new
  product.

## Future — Hosted service / SaaS (planned, not implemented)

- A hosted version of the pipeline (upload sheets in a browser, download the
  standardized library), with accounts, storage, and usage quotas.
- The AGPL-vs-permissive licensing decision (see [licensing.md](licensing.md))
  interacts directly with this item: a copyleft license would require source
  disclosure for a hosted modified version, while a permissive license would
  not.
- No timeline. This is the furthest item on the roadmap and the one most
  likely to change shape.

## Explicitly out of scope

- **Image generation.** The tool will never generate art. Art always comes
  from an external tool or a human artist.
- **Artistic judgement.** Automated checks measure technical properties only;
  visual inspection stays a human step.
- **Inventing missing art.** Missing directions, poses, or accessories are
  reported, never drawn.
- **A game engine.** The tool produces assets; engines consume them.
