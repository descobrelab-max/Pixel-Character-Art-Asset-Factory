# MCP server

Pixel Character Art Asset Factory ships an MCP (Model Context Protocol) server that
exposes the pipeline — processing, validation, manifests — as tools an
AI coding assistant can call. The assistant runs the same deterministic
pipeline on a character project and reads back the validation report,
without hand-typing CLI commands.

The server is implemented in `src/pixel_character_art_asset_factory/mcp_server.py`.
It uses only the package's public API (`load_config`,
`process_character`, `validate_asset_set`, `validate_library`,
`write_manifest`, `write_validation_json`, `validate_deliverables`,
`deliverables_for`); it never shells out to the CLI.

## Requirements

- Python 3.10 or later.
- The package installed (`pip install -e .` from a checkout, or
  `pip install pixel-character-art-asset-factory` once published).
- The MCP Python SDK, as the optional extra:

```bash
pip install "pixel-character-art-asset-factory[mcp]"
# or, equivalently:
pip install mcp
```

The server works with both MCP SDK **v1** (`mcp.server.fastmcp.FastMCP`)
and **v2** (`mcp.server.mcpserver.MCPServer`); it picks whichever is
installed. If the SDK is missing, the server exits with a clear error
telling you to install the extra — it does not fail with a bare
`ImportError`.

## Starting the server

Canonical entry point (stdio transport, the MCP default):

```bash
python -m pixel_character_art_asset_factory.mcp_server --root /path/to/project
```

The server speaks MCP over **stdio** only. It prints nothing to stdout
except the protocol stream; its own log line goes to stderr.

### Working root

All tools operate inside one working root, fixed at startup:

| Source | Priority |
|---|---|
| `--root <dir>` flag | highest |
| `PAF_ROOT` environment variable | middle |
| current directory | default |

```bash
# flag
python -m pixel_character_art_asset_factory.mcp_server --root ~/my-game/characters

# environment variable (same effect)
PAF_ROOT=~/my-game/characters python -m pixel_character_art_asset_factory.mcp_server
```

The root must exist and be a directory; otherwise the server exits
with code 2. The layout inside the root is the standard project
layout: `configs/<name>.json`, `characters/<name>/raw/`, `out/<name>/`,
`examples/<name>/` (see [configuration.md](configuration.md)).

## Tools

Every tool returns a JSON object with `"ok": true` on success or
`"ok": false` plus `"error"` on failure. Tool arguments are plain
strings; `character` is always the machine name from the config
(`"minimal"`, `"demo-knight"`), never a path.

| Tool | Purpose | Equivalent CLI |
|---|---|---|
| `list_characters` | List characters known in the root, with `configured` (has a config) and `delivered` (has `out/<name>/manifest.json`) flags. | — |
| `process_character` | Process one character (raw art → standardized assets), regenerate overviews and GIFs, write `manifest.json` and `validation.json`, then validate. Returns produced files, `passed`, failures, and a per-file report summary. | `paf process --character <name>` |
| `validate_character` | Validate one delivered character and rewrite its `validation.json`. Returns `passed`, failures, and a per-file report summary. | `paf validate --character <name>` |
| `validate_library` | Validate every delivered character in `out/`. Returns the per-character failures for characters that failed (empty = all passed). | `paf validate-library` |
| `get_manifest` | Return the character's `manifest.json` (standard, assets, element counts). | read `out/<name>/manifest.json` |
| `get_validation_report` | Return the character's `validation.json` (`passed`, failures, full per-file measurements). | read `out/<name>/validation.json` |

### `list_characters`

Call:

```json
{"name": "list_characters", "arguments": {}}
```

Response:

```json
{
  "ok": true,
  "root": "/path/to/project",
  "characters": [
    {"name": "demo-knight", "configured": true, "delivered": true},
    {"name": "minimal", "configured": true, "delivered": false}
  ]
}
```

### `process_character`

Call:

```json
{"name": "process_character", "arguments": {"character": "minimal"}}
```

Response (abbreviated):

```json
{
  "ok": true,
  "character": "minimal",
  "produced": ["card.png", "walk-front.png", "walk-right.png"],
  "passed": true,
  "failures": [],
  "failure_count": 0,
  "report": {
    "walk-right.png": {
      "size": [800, 200], "size_ok": true, "mode": "RGBA",
      "transparent_pct": 76.7, "keying_residue_px": 0,
      "frame_diffs": [45.65, 45.26, 48.6],
      "walk_stability": {"head_top_spread": 12, "foot_y_spread": 0, "height_spread": 12},
      "foot_anchor_y": 167
    }
  },
  "manifest": "out/minimal/manifest.json",
  "validation_json": "out/minimal/validation.json"
}
```

### `validate_character`

Call:

```json
{"name": "validate_character", "arguments": {"character": "minimal"}}
```

Response: same shape as `process_character` minus `produced` and
`manifest`. When validation fails, `passed` is `false` and `failures`
lists the human-readable failures (at most 50 shown), e.g.:

```json
{
  "ok": true,
  "character": "minimal",
  "passed": false,
  "failures": ["walk-right.png: transparency only 12.3% (minimum 40.0%)"],
  "failure_count": 1,
  "report": { "...": "..." },
  "validation_json": "out/minimal/validation.json"
}
```

Note: `passed: false` is a **validation result**, not a tool error —
`ok` stays `true`. A tool error (`ok: false`) means the tool could not
run at all (unknown character, missing config, unreadable art).

### `validate_library`

Call:

```json
{"name": "validate_library", "arguments": {}}
```

Response:

```json
{
  "ok": true,
  "passed": true,
  "failed_characters": {},
  "failed_count": 0
}
```

When characters fail, `failed_characters` maps each failing name to
its (truncated) failure list.

### `get_manifest` / `get_validation_report`

Call:

```json
{"name": "get_manifest", "arguments": {"character": "minimal"}}
```

Response:

```json
{
  "ok": true,
  "character": "minimal",
  "path": "out/minimal/manifest.json",
  "data": { "...": "the manifest.json contents" }
}
```

`get_validation_report` has the same shape with
`path: "out/minimal/validation.json"`. Both fail with `ok: false` when
the file does not exist yet (run `process_character` or
`validate_character` first).

## Error handling

Errors are structured, never bare tracebacks:

```json
{"ok": false, "error": "config for character 'no-such' not found; tried: ..."}
```

Common cases:

| Situation | Response |
|---|---|
| Unknown character (no config) | `ok: false`, error names the config paths tried |
| Character never processed (no `manifest.json` / `validation.json`) | `ok: false`, error says to run `process_character` first |
| Invalid character name (see below) | `ok: false`, error explains the name rule |
| Raw art missing / unreadable, config invalid | `ok: false`, error from the core (`ConfigError` / `ProcessingError`) |
| Validation failures | `ok: true`, `passed: false`, failures listed |

## Security limits

Fixed by design; see also [SECURITY.md](../SECURITY.md).

- **Working root.** Every file the server touches must resolve inside
  the root set at startup. There is no way for a tool call to change
  the root.
- **Character names are not paths.** A `character` argument must match
  `^[A-Za-z0-9][A-Za-z0-9._-]*$` (letters, digits, `.`, `_`, `-`,
  starting with a letter or digit). `/`, `\`, `..`, absolute paths,
  empty names and control characters are rejected with a structured
  error. Example rejected call:
  `validate_character({"character": "../secret"})` →
  `{"ok": false, "error": "invalid character name '../secret': path separators and '..' are rejected"}`.
- **No path traversal, including via symlinks.** Every path the server
  uses is resolved (`Path.resolve()`) and checked to stay inside the
  root. A symlink inside the root pointing outside it is rejected the
  same way as `..`.
- **No shell execution.** The server never spawns a shell or runs an
  external command; it only calls the pipeline's own Python functions.
- **Writes only inside the root.** Processing writes under
  `out/<character>/` (assets, `manifest.json`, `validation.json`,
  `previews/`). The server writes no logs to disk at all.
- **No binary data in responses.** Images are never returned over MCP.
  Tools return file paths relative to the root (e.g.
  `out/minimal/manifest.json`) and small JSON summaries; the client
  reads the image files from disk.
- **Response-size caps.** Failure lists are truncated to 50 entries
  (with a count of the rest); `manifest.json` / `validation.json`
  larger than 100,000 bytes are not returned inline — the tool reports
  the path and size instead. Validation reports are summarized per file
  (sizes, transparency, keying residue, frame diffs, walk stability,
  foot anchor); the bulky scene fixed-region table is reduced to its
  per-region worst diffs.
- **No secrets.** The pipeline needs no credentials, tokens, or API
  keys. Never pass secrets to the server, and never store secrets in a
  character config or project directory.

## Registering in clients

The server is a plain stdio MCP server; register it like any other.
These are configuration examples only — no client integration is
bundled with this project.

### Claude Code

Add to `.mcp.json` in the project directory (or `~/.claude.json` for
a user-wide server):

```json
{
  "mcpServers": {
    "pixel-character-art-asset-factory": {
      "command": "python",
      "args": ["-m", "pixel_character_art_asset_factory.mcp_server", "--root", "/path/to/project"],
      "env": {
        "PAF_ROOT": "/path/to/project"
      }
    }
  }
}
```

Use either `--root` or `PAF_ROOT`, not both; the flag wins when both
are set. Replace `python` with the path to the Python that has the
package installed (for example the project's virtualenv Python).

### Codex

In `~/.codex/config.toml`:

```toml
[mcp_servers.pixel-character-art-asset-factory]
command = "python"
args = ["-m", "pixel_character_art_asset_factory.mcp_server", "--root", "/path/to/project"]
```

## Testing the server

The automated smoke test lives in `tests/test_mcp_stdio.py`: it spawns
the real server over stdio with the SDK client, calls every tool
against a copy of the `minimal` example, and checks the traversal
rejection. It is skipped when the MCP SDK is not installed.

```bash
pip install -e ".[mcp]"
python -m pytest tests/test_mcp_stdio.py -q
```

A manual smoke run (any MCP client works; the SDK's own client is the
simplest):

```bash
# in a scratch project containing examples/minimal/
python -m pixel_character_art_asset_factory.mcp_server --root /tmp/paf-smoke
```

Then, from a client, call `list_characters` and
`validate_character` with `{"character": "minimal"}`. The server log
line goes to stderr; stdout must stay clean for the protocol.

## Limitations

- **stdio only.** No HTTP/SSE transport is implemented in 0.1.0.
- **No resources or prompts.** The server exposes tools only; there
  are no MCP resources (file contents are returned by the tools) and no
  prompts.
- **Single root, fixed at startup.** A running server cannot switch
  projects; start one server per project root.
- **Synchronous tools.** Tool calls run the pipeline in-process; a
  large library validation blocks until it finishes.
