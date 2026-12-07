# Licensing

> **Status: DECIDED — MIT License, chosen by the author on 2026-12-07.**
> The `LICENSE` file in the repository root contains the full MIT License
> text (Copyright (c) 2026 Jefferson Pintor). This document keeps the
> comparison of the candidates below as the record of how the decision was
> reached, plus the licenses of the project's dependencies. It is not legal
> advice.

## 1. Candidate licenses for this project

The three licenses under consideration are MIT, Apache License 2.0, and
GNU Affero General Public License v3.0 (AGPL 3.0). The comparison below is
factual: what each license permits, what it requires, and how it interacts
with the monetization paths in the roadmap (PyPI distribution, a hosted
service / SaaS, an Apify actor, and a possible commercial edition).

### Comparison table

| Aspect | MIT | Apache 2.0 | AGPL 3.0 |
|---|---|---|---|
| **Type** | Permissive | Permissive | Strong copyleft (network) |
| **Use (including commercial)** | Yes | Yes | Yes |
| **Modify** | Yes | Yes | Yes |
| **Distribute / sublicense** | Yes | Yes | Yes, under AGPL 3.0 only |
| **Private / closed-source use** | Yes | Yes | Yes, **unless** the software is offered over a network (see SaaS row) |
| **Attribution / copyright notice** | Must keep copyright notice and license text | Must keep copyright notice and license text; must state significant changes made | Must keep copyright notice and license text; must state changes and date |
| **Patent grant** | No express patent grant | **Yes** — express grant from each contributor; terminates if the recipient sues over patent infringement related to the work | **Yes** — express grant; terminates under similar conditions |
| **Trademark grant** | No | No | No |
| **Copyleft** | None | None | Strong: derivative works must be distributed under AGPL 3.0 |
| **Network use (SaaS) triggers source disclosure** | No | No | **Yes** — if a modified version is run as a network service, the source of that version must be offered to its users (Section 13) |
| **Compatibility with a future commercial edition** | Full: a closed-source commercial edition can be built on the MIT code | Full: same as MIT, plus patent protection | Restricted: a closed-source commercial edition built on AGPL code is not possible; a commercial edition would itself have to be AGPL-licensed (or the AGPL code relicensed/rewritten) |
| **Compatibility with PyPI distribution** | Yes | Yes | Yes |
| **Compatibility with an Apify actor** | Yes | Yes | Yes, but if the actor is a modified network service, the AGPL source-offer obligation applies |
| **Compatibility with a hosted service (SaaS)** | Yes, no source disclosure required | Yes, no source disclosure required | Yes, **with** source disclosure of the modified version to service users |
| **Compatibility with permissive dependencies** (NumPy BSD-3-Clause, Pillow HPND, SciPy BSD-3-Clause, MCP SDK MIT) | Yes — all are permissive and compatible | Yes — all are permissive and compatible | Yes for use as libraries: linking a permissive library into an AGPL project is permitted; the combined work is then AGPL-licensed |
| **Compatibility with receiving contributions under the same license** | Simple | Simple; the Apache contributor terms are well understood | Requires contributors to accept copyleft; some corporate contributors avoid AGPL projects |
| **Length / complexity** | ~170 words, very simple | ~9,000 words, moderate | ~35,000 words, complex |
| **Liability / warranty** | "As is", no warranty | "As is", no warranty | "As is", no warranty |

### Reading the trade-offs

- **MIT — maximum simplicity and freedom for downstream use.** The shortest,
  most widely understood permissive license. Anyone (including the author)
  can build closed-source commercial products on the code, offer it as a
  service, and never disclose source. Trade-off: it gives the project no
  patent protection and no mechanism to force improvements made by others
  back into the open.
- **Apache 2.0 — permissive, plus an express patent grant.** Functionally as
  free as MIT for commercial use, SaaS, and closed-source editions, with two
  additions: contributors grant patent rights (and lose them if they sue),
  and distributors must note significant changes. Trade-off: longer text and
  slightly more compliance work (change notices), but it is the most common
  license for infrastructure-style projects and the license of the MCP
  specification ecosystem's newer terms.
- **AGPL 3.0 — copyleft extended to network use.** Guarantees that anyone who
  runs a modified version as a service must offer the source to users, which
  protects the open version against being taken private as a hosted service.
  Trade-off: it rules out a closed-source commercial edition of this same
  codebase, it can deter some corporate users and contributors, and it adds
  real compliance complexity (tracking what counts as a modified version
  served over the network).

### Decision (2026-12-07)

The author chose the **MIT License**: maximum adoption and maximum freedom
for future commercial editions (PyPI package + SaaS + commercial edition),
with no copyleft friction for game studios and AI-agent integrations. The
comparison below is kept as the record of that decision. The choice depends
on the author's priorities, which are a business decision, not a technical
one:

- If the priority is **maximum adoption and maximum freedom for future
  commercial editions** (PyPI package + SaaS + commercial edition), MIT or
  Apache 2.0 keeps every door open.
- If the priority is **patent protection for contributors** on top of that
  freedom, Apache 2.0 adds it at the cost of a longer license text.
- If the priority is **guaranteeing that a hosted version of this tool can
  never be taken closed-source**, AGPL 3.0 is the only candidate that does
  that — at the cost of closing the door to a closed-source commercial
  edition of the same codebase.

A dual-licensing model (open-source license + separate commercial license) is
also possible later, but it requires that the author hold (or obtain) the
rights to all contributions; see §3.

## 2. Dependency licenses

Checked 2026-12-07. Versions are the latest stable versions reported by the
sources on that date; the project's own pinned versions may differ and must
be re-checked at release time (see §4).

| Dependency | Role in this project | License | Source consulted (2026-12-07) |
|---|---|---|---|
| **NumPy** (`numpy`) — latest reported 2.5.5 | Numerical arrays; frame diffs, masks, stability measurements | **BSD-3-Clause** (main license). Installed-package SPDX expression: `BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0` (vendored components). PyPI wheels additionally bundle `libopenblas` (BSD-3-Clause / BSD-3-Clause-Attribution) and `libgfortran` (GPL-3.0-with-GCC-exception) | NumPy license manual, https://numpy.org/devdocs/license.html; PyPI project page, https://pypi.org/project/numpy/ |
| **Pillow** (`Pillow`) — latest reported 13.0.0 | Image loading, saving, compositing, GIF output | **HPND** (Historical Permission Notice and Disclaimer) — permissive, BSD-style | PyPI project page, https://pypi.org/project/Pillow/; Pillow `LICENSE` file in the GitHub repository, https://github.com/python-pillow/Pillow/blob/main/LICENSE |
| **SciPy** (`scipy`) — latest reported 1.18.0 | Image correlation / rigid realignment of scene layers | **BSD-3-Clause** (main license); bundled components are compatibly licensed (mostly BSD variants and MIT) | SciPy license documentation, https://docs.scipy.org/doc/scipy/; PyPI project page, https://pypi.org/project/scipy/ |
| **MCP Python SDK** (`mcp`) — latest reported 2.3.0 | MCP server (optional; required only for the MCP server feature) | **MIT** | PyPI project page, https://pypi.org/project/mcp/ (v2.2.0 page states "This project is licensed under the MIT License"); MCP Python SDK repository, https://github.com/modelcontextprotocol/python-sdk (LICENSE: MIT) |

Notes:

- All four dependencies are **permissive**. None of them imposes copyleft on
  this project, and all four are compatible with MIT, Apache 2.0, and AGPL
  3.0 as the project's own license.
- NumPy and SciPy wheels bundle compiled runtime libraries (OpenBLAS,
  libgfortran/libquadmath) whose licenses (BSD variants; GPL-3.0-with-GCC-
  exception for the Fortran runtime) travel with the wheel. That affects
  redistribution of the *wheels*, not the choice of license for this
  project's own source code. If the project ever redistributes its own
  binaries, re-check the bundled-library notices in the exact wheel versions
  shipped.
- The MCP Python SDK is an **optional** dependency: it is needed only to run
  the MCP server. It is declared as the extra `pixel-character-art-asset-factory[mcp]`
  (`mcp>=1.0` in `pyproject.toml`, `[project.optional-dependencies]`), and
  was verified installed and working (MCP SDK 2.3.0) in the 0.1.0 final
  validation.

## 3. What the author decided before publication (done 2026-12-07)

1. **License chosen: MIT** — recorded here and in `CHANGELOG.md`.
2. **Placeholder `LICENSE` file replaced** with the full MIT License text,
   copyright line "Copyright (c) 2026 Jefferson Pintor".
3. **License identifier added to the packaging metadata** (`pyproject.toml`
   `license = {text = "MIT"}` and the `License :: OSI Approved :: MIT
   License` classifier) so PyPI displays it correctly.
4. **Contribution terms decided: "inbound = outbound"** — contributions are
   licensed under the same MIT License; no separate CLA is required (see
   `CONTRIBUTING.md`). Note: contributors keep copyright over their own
   contributions, so a later relicensing would still require each
   contributor's consent.
5. **Art question**: this tool processes pixel art; it does not own the art
   users feed into it. Users are responsible for having the rights to the
   art they process. The demo character (`examples/demo-knight/`, Aldric)
   is original art created for this project and distributed under the MIT
   License with the project.

## 4. Maintenance note

Re-check this file at every release: dependency versions change, and a major
version bump of a dependency can in principle change its license. The
canonical check is the license metadata of the exact pinned version
(`pip show <package>` / the PyPI page for that version / the `LICENSE` file
in the installed distribution), not this document.
