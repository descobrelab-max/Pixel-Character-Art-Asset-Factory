"""MCP server for Pixel Character Art Asset Factory.

Exposes the deterministic pipeline (process / validate / manifests) as
Model Context Protocol tools over the stdio transport, so an AI coding
assistant can drive a character project without hand-typing CLI commands.

Canonical start (from an installed package)::

    python -m pixel_character_art_asset_factory.mcp_server --root /path/to/project

The MCP Python SDK (``mcp`` package) is an optional dependency::

    pip install "pixel-character-art-asset-factory[mcp]"

Without it, starting this module fails with a clear error telling the
user to install the extra. The server works with both MCP SDK v1
(``mcp.server.fastmcp.FastMCP``) and v2 (``mcp.server.mcpserver.MCPServer``).

Security limits (fixed by design, see ``docs/mcp.md`` and ``SECURITY.md``):

* One configurable working root (``--root`` flag, else the ``PAF_ROOT``
  environment variable, else the current directory). Every file the
  server touches must resolve inside that root.
* Character names are validated against a strict pattern; ``..``,
  absolute paths, separators and symlinks escaping the root are rejected.
* No shell execution anywhere: the server only calls the pipeline's own
  Python functions.
* Writes happen only inside the root (``out/`` for assets, manifests and
  reports; ``logs/`` is not written by the server at all).
* Responses are capped: failure lists are truncated, large reports are
  summarized, and binary images are never returned -- the client reads
  the files from disk (paths are returned, relative to the root).
* No secrets: the pipeline needs no credentials, tokens, or API keys.
"""

import argparse
import json
import logging
import os
import re
import sys
from pathlib import Path

try:  # MCP SDK v2: FastMCP was renamed to MCPServer.
    from mcp.server.mcpserver import MCPServer as _ServerClass
except ImportError:  # MCP SDK v1.
    try:
        from mcp.server.fastmcp import FastMCP as _ServerClass
    except ImportError as exc:  # pragma: no cover - missing optional dep
        raise SystemExit(
            "The MCP server needs the MCP Python SDK, which is not "
            "installed. Install it with:\n"
            "    pip install \"pixel-character-art-asset-factory[mcp]\"\n"
            "or:\n"
            "    pip install mcp"
        ) from exc

from pixel_character_art_asset_factory import (
    PixelAssetFactoryError,
    load_config,
    validate_asset_set,
    write_manifest,
    write_validation_json,
)
# Aliased: the tool functions below share these names, so the core
# functions must not be shadowed by the tool definitions.
from pixel_character_art_asset_factory.processing import process_character as _core_process_character
from pixel_character_art_asset_factory.deliverables import validate_deliverables
from pixel_character_art_asset_factory.processing import deliverables_for

LOG = logging.getLogger("pixel_character_art_asset_factory.mcp_server")

# Response-size limits: tool results stay small text/JSON, never binary.
MAX_FAILURES_SHOWN = 50
MAX_JSON_BYTES = 100_000

_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_CONFIG_EXTENSIONS = (".json", ".yaml", ".yml")


def _safe_name(name):
    """Validate a character name; returns ``None`` when it is safe.

    Rejects anything that is not a plain file-stem-like name: path
    separators, ``..``, absolute paths, empty strings, control characters.
    """
    if not isinstance(name, str) or not name:
        return "character name must be a non-empty string"
    if name in (".", "..") or "/" in name or "\\" in name or "\x00" in name:
        return f"invalid character name {name!r}: path separators and '..' are rejected"
    if not _NAME_RE.match(name):
        return (f"invalid character name {name!r}: use letters, digits, '.', "
                f"'_' or '-', starting with a letter or digit")
    return None


def _inside_root(root, path):
    """Return *path* resolved, or ``None`` when it escapes *root*.

    Symlinks are resolved too, so a symlink inside the root pointing
    outside it is rejected just like ``..`` traversal.
    """
    resolved = Path(path).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        return None
    return resolved


def _error(message):
    return {"ok": False, "error": message}


def _summarize_report(report):
    """Per-file summary of a validation report (drops bulky detail).

    Keeps the measurements an assistant needs to judge a character
    (sizes, transparency, keying residue, frame diffs, walk stability,
    foot anchor) and replaces the scene fixed-region table with its
    per-region worst diffs, so a report stays small.
    """
    summary = {}
    for key, entry in report.items():
        if not isinstance(entry, dict):
            summary[key] = entry
            continue
        keep = {k: entry[k] for k in (
            "size", "size_ok", "mode", "transparent_pct",
            "keying_residue_px", "frame_diffs", "walk_stability",
            "walk_stability_tolerances", "foot_anchor_y",
        ) if k in entry}
        summary[key] = keep
    regions = report.get("scene_fixed_regions")
    if isinstance(regions, dict):
        worst = {}
        for label, diffs in regions.items():
            if isinstance(diffs, list) and diffs and all(
                    isinstance(v, (int, float)) for v in diffs):
                worst[label] = max(diffs)
            else:
                worst[label] = diffs
        summary["scene_fixed_regions_worst"] = worst
    return summary


def _truncate_failures(failures):
    """Cap a failure list, noting how many were cut off."""
    shown = failures[:MAX_FAILURES_SHOWN]
    if len(failures) > MAX_FAILURES_SHOWN:
        shown = shown + [f"... and {len(failures) - MAX_FAILURES_SHOWN} more"]
    return shown


def _load_json_file(root, char_dir_name, filename):
    """Read a JSON file from ``out/<name>/`` after root/safety checks."""
    path = _inside_root(root, root / "out" / char_dir_name / filename)
    if path is None:  # pragma: no cover - name already validated
        return _error("path escapes the working root")
    if not path.is_file():
        return {"ok": False,
                "error": f"{filename} not found for character {char_dir_name!r} "
                         f"(run process_character first)",
                "path": str(path.relative_to(root))}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"ok": False, "error": f"{filename} unreadable: {exc}"}
    encoded = json.dumps(data, ensure_ascii=False).encode("utf-8")
    if len(encoded) > MAX_JSON_BYTES:
        return {"ok": False,
                "error": f"{filename} is {len(encoded)} bytes, over the "
                         f"{MAX_JSON_BYTES}-byte tool response limit; read it "
                         f"from disk instead",
                "path": str(path.relative_to(root)),
                "bytes": len(encoded)}
    return {"ok": True, "character": char_dir_name,
            "path": str(path.relative_to(root)), "data": data}


def _validate_one(root, name):
    """Validate one character (asset set + deliverables), write its
    validation.json. Returns ``(failures, report)``."""
    cfg, _ = load_config(name, root)
    report, failures = validate_asset_set(root, name, cfg)
    failures += validate_deliverables(root, name, cfg)
    write_validation_json(root, name, report, failures)
    return failures, report


def create_server(root):
    """Build the MCP server bound to working root *root* (a resolved Path)."""
    root = Path(root).resolve()
    server = _ServerClass(
        name="pixel-character-art-asset-factory",
        instructions=(
            "Pixel Character Art Asset Factory: deterministic post-processing, validation "
            "and delivery for pixel-art game characters. Tools operate only "
            "inside the configured working root; character names must be "
            "plain names (no paths). Use list_characters to discover "
            "characters, process_character to build assets, "
            "validate_character / validate_library to check them, and "
            "get_manifest / get_validation_report to read the reports."
        ),
    )

    @server.tool()
    def list_characters():
        """List the characters known in this project root.

        Returns each character's name, whether it has a config
        (configs/ or examples/) and whether it has delivered assets
        (out/<name>/manifest.json).
        """
        found = {}
        for sub in ("configs", "examples"):
            base = root / sub
            if not base.is_dir():
                continue
            if sub == "configs":
                for path in sorted(base.iterdir()):
                    if path.is_file() and path.suffix.lower() in _CONFIG_EXTENSIONS:
                        found.setdefault(path.stem, {})["configured"] = True
            else:
                for path in sorted(base.iterdir()):
                    if path.is_dir() and any(
                            (path / f"{path.name}{ext}").is_file()
                            for ext in _CONFIG_EXTENSIONS):
                        found.setdefault(path.name, {})["configured"] = True
        out_dir = root / "out"
        if out_dir.is_dir():
            for path in sorted(out_dir.iterdir()):
                if path.is_dir() and (path / "manifest.json").is_file():
                    found.setdefault(path.name, {})["delivered"] = True
        characters = [
            {"name": name,
             "configured": bool(info.get("configured")),
             "delivered": bool(info.get("delivered"))}
            for name, info in sorted(found.items())
        ]
        return {"ok": True, "root": str(root), "characters": characters}

    @server.tool()
    def validate_character(character: str):
        """Validate one delivered character's asset set.

        Runs the same automated checks as ``paf validate --character``:
        file presence and exact sizes, transparency, keying residue,
        frame count/duplicates/diffs, walk stability, mirror order, foot
        anchor, scene fixed-region stability, deliverables integrity and
        manifest consistency. Writes ``out/<character>/validation.json``.
        Returns whether it passed, the failures, and a per-file summary.
        """
        problem = _safe_name(character)
        if problem:
            return _error(problem)
        try:
            failures, report = _validate_one(root, character)
        except PixelAssetFactoryError as exc:
            return _error(str(exc))
        except OSError as exc:
            return _error(str(exc))
        return {"ok": True, "character": character,
                "passed": not failures,
                "failures": _truncate_failures(failures),
                "failure_count": len(failures),
                "report": _summarize_report(report),
                "validation_json": f"out/{character}/validation.json"}

    @server.tool()
    def process_character(character: str):
        """Process one character, then validate it.

        Runs raw art -> standardized assets (``out/<character>/``),
        regenerates overviews and GIF previews, writes ``manifest.json``
        and ``validation.json``, and validates the result -- the same
        steps as ``paf process --character <name>``. Returns the produced
        files, whether validation passed, and any failures.
        """
        problem = _safe_name(character)
        if problem:
            return _error(problem)
        try:
            cfg, config_path = load_config(character, root)
            config_resolved = _inside_root(root, config_path)
            if config_resolved is None:
                return _error("character config resolves outside the working root")
            produced = _core_process_character(root, character, None, cfg, config_path)
            deliverables_for(root, character, cfg)
            report, _ = validate_asset_set(root, character, cfg)
            write_manifest(root, character, cfg, report)
            report, failures = validate_asset_set(root, character, cfg)
            failures += validate_deliverables(root, character, cfg)
            write_validation_json(root, character, report, failures)
        except PixelAssetFactoryError as exc:
            return _error(str(exc))
        except OSError as exc:
            return _error(str(exc))
        return {"ok": True, "character": character,
                "produced": sorted(produced),
                "passed": not failures,
                "failures": _truncate_failures(failures),
                "failure_count": len(failures),
                "report": _summarize_report(report),
                "manifest": f"out/{character}/manifest.json",
                "validation_json": f"out/{character}/validation.json"}

    @server.tool()
    def validate_library():
        """Validate every delivered character in the library.

        Same checks as ``paf validate-library``: every folder in
        ``out/`` with a ``manifest.json`` is validated and its
        ``validation.json`` rewritten. Returns the per-character
        failures for the characters that failed (empty means all passed).
        """
        try:
            all_failures = {}
            out_dir = root / "out"
            if out_dir.is_dir():
                for char_dir in sorted(out_dir.iterdir()):
                    if not char_dir.is_dir() or not (char_dir / "manifest.json").is_file():
                        continue
                    failures, _ = _validate_one(root, char_dir.name)
                    if failures:
                        all_failures[char_dir.name] = _truncate_failures(failures)
        except PixelAssetFactoryError as exc:
            return _error(str(exc))
        except OSError as exc:
            return _error(str(exc))
        return {"ok": True, "passed": not all_failures,
                "failed_characters": all_failures,
                "failed_count": len(all_failures)}

    @server.tool()
    def get_manifest(character: str):
        """Return the manifest (``out/<character>/manifest.json``) for a
        processed character: its standard (config-derived values), the
        delivered assets with their measurements, and element counts.
        """
        problem = _safe_name(character)
        if problem:
            return _error(problem)
        return _load_json_file(root, character, "manifest.json")

    @server.tool()
    def get_validation_report(character: str):
        """Return the validation report (``out/<character>/validation.json``)
        for a character: whether it passed, the failures, and the full
        per-file measurements. Fails when the character has never been
        validated (run validate_character first).
        """
        problem = _safe_name(character)
        if problem:
            return _error(problem)
        return _load_json_file(root, character, "validation.json")

    return server


def main(argv=None):
    """Entry point: ``python -m pixel_character_art_asset_factory.mcp_server``."""
    parser = argparse.ArgumentParser(
        prog="pixel-character-art-asset-factory-mcp",
        description="Pixel Character Art Asset Factory MCP server (stdio transport).")
    parser.add_argument(
        "--root", default=None,
        help="project directory (default: $PAF_ROOT, else the current directory)")
    args = parser.parse_args(argv)
    root_arg = args.root or os.environ.get("PAF_ROOT") or "."
    root = Path(root_arg).resolve()
    if not root.is_dir():
        print(f"working root does not exist or is not a directory: {root}",
              file=sys.stderr)
        return 2
    # Logs go to stderr only: stdout is the MCP protocol stream.
    logging.basicConfig(level=logging.WARNING, stream=sys.stderr)
    LOG.warning("pixel-character-art-asset-factory MCP server starting; root=%s", root)
    server = create_server(root)
    server.run(transport="stdio")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
