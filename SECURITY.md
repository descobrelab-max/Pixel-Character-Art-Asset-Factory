# Security Policy

## Reporting a vulnerability

If you discover a security vulnerability in Pixel Character Art Asset Factory, **do not
open a public issue, pull request, or discussion about it.**

Report it privately to:

> **[SECURITY CONTACT TO BE DEFINED BY THE AUTHOR]**

Please include:

- a description of the vulnerability and its impact;
- steps to reproduce it (commands, config, and inputs — redact any private
  data);
- the version you tested (`paf version`) and your operating system;
- whether you believe the issue also affects the MCP server, and if so, how
  the server was started (transport and working root).

The author will acknowledge receipt, investigate, and coordinate a fix and
disclosure timeline with you. Please allow a reasonable time for a fix
before any public disclosure.

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes — security fixes will be released as patch versions. |
| < 0.1 | No — pre-release code; upgrade to 0.1.0 or later. |

## Scope and threat model

Pixel Character Art Asset Factory is a **local, deterministic, offline** pipeline. It
processes image files from a local directory and writes standardized assets
to a local output directory. It makes no network calls in the processing
path, runs no model, and executes no shell commands as part of processing.

The main security-sensitive surface is the **MCP server**, which exposes the
pipeline to an AI coding assistant. Its limits are fixed by design:

- **Configurable working root.** The server only operates inside a working
  root set at startup. Paths outside that root are rejected.
- **No path traversal.** All file arguments are resolved inside the working
  root; `..` segments, absolute paths escaping the root, and symlinks
  pointing outside the root are rejected.
- **No shell execution.** The server never spawns a shell and never executes
  arbitrary commands. It only runs the pipeline's own functions.
- **Writes only inside the authorized output directory.** The server writes
  processed assets, manifests, validation reports, and previews only under
  the configured output directory. It never writes elsewhere on disk.
- **No secrets handling.** The pipeline needs no credentials, tokens, or API
  keys. Never pass secrets to it, and never store secrets in a character
  config or project directory.

## MCP server limits

The limits in the threat model above are implemented in
`src/pixel_character_art_asset_factory/mcp_server.py` and documented in full in
`docs/mcp.md`. In short:

- **One working root**, fixed at startup (`--root`, else `PAF_ROOT`,
  else the current directory). Every path the server uses is resolved
  and checked to stay inside it; `..`, absolute paths escaping the
  root, and symlinks pointing outside it are rejected.
- **Character names are not paths**: they must match
  `^[A-Za-z0-9][A-Za-z0-9._-]*$`. Anything else is a structured error,
  never a file access.
- **No shell execution** and no external commands: the server only
  calls the pipeline's own Python functions.
- **Writes only inside the root** (`out/<character>/` for assets,
  manifests, reports and previews).
- **No binary data in responses**: images are never returned over MCP;
  tools return small JSON summaries and paths relative to the root.
  Failure lists are capped at 50 entries and `manifest.json` /
  `validation.json` larger than 100,000 bytes are not returned inline.
- **No secrets**: the pipeline needs no credentials, tokens, or API
  keys.

## What is out of scope

- Vulnerabilities in third-party dependencies should be reported to the
  upstream project, unless the vulnerability is introduced by how this
  project uses the dependency.
- Issues in the **art** users feed into the pipeline (for example, an image
  containing unexpected content) are not security vulnerabilities of this
  tool.
- The demo HTML page is a local preview aid, not a hosted service; it is not
  in scope as a web application.

## Dependency hygiene

Dependency versions are pinned at release time and their licenses are
re-checked then (see `docs/licensing.md` §4). If a dependency publishes a
security fix, it is adopted in a patch release.
