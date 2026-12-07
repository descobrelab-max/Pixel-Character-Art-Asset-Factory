"""End-to-end smoke test for the MCP server over stdio.

Spawns the real server (``python -m pixel_character_art_asset_factory.mcp_server``)
as a subprocess, drives it with the MCP SDK client, and checks the
tools against a copy of the shipped ``minimal`` example -- never the
repo's own ``examples/`` directory.

Skipped when the MCP SDK is not installed (it is an optional extra:
``pip install "pixel-character-art-asset-factory[mcp]"``).
"""

import json
import sys

import pytest

mcp = pytest.importorskip("mcp")

from mcp import ClientSession  # noqa: E402
from mcp.client.stdio import StdioServerParameters, stdio_client  # noqa: E402

import anyio  # noqa: E402  (a dependency of the MCP SDK)

from pixel_character_art_asset_factory import mcp_server  # noqa: E402


def _tool_result(result):
    """Parse a tool call result into the dict the server returned."""
    if getattr(result, "structuredContent", None):
        return result.structuredContent
    texts = [c.text for c in result.content if hasattr(c, "text")]
    assert texts, f"tool returned no text content: {result!r}"
    return json.loads(texts[0])


async def _drive(root):
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "pixel_character_art_asset_factory.mcp_server", "--root", str(root)],
    )
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = sorted(t.name for t in tools.tools)
            listed = _tool_result(await session.call_tool("list_characters", {}))
            processed = _tool_result(
                await session.call_tool("process_character", {"character": "minimal"}))
            validated = _tool_result(
                await session.call_tool("validate_character", {"character": "minimal"}))
            manifest = _tool_result(
                await session.call_tool("get_manifest", {"character": "minimal"}))
            report = _tool_result(
                await session.call_tool("get_validation_report",
                                        {"character": "minimal"}))
            library = _tool_result(await session.call_tool("validate_library", {}))
            traversal = _tool_result(
                await session.call_tool("validate_character",
                                        {"character": "../secret"}))
            missing = _tool_result(
                await session.call_tool("validate_character",
                                        {"character": "no-such-character"}))
            return {
                "tools": names, "listed": listed, "processed": processed,
                "validated": validated, "manifest": manifest, "report": report,
                "library": library, "traversal": traversal, "missing": missing,
            }


def test_mcp_stdio_tools(minimal_project):
    root = minimal_project
    out = anyio.run(_drive, root)
    assert out["tools"] == [
        "get_manifest",
        "get_validation_report",
        "list_characters",
        "process_character",
        "validate_character",
        "validate_library",
    ]
    assert out["listed"]["ok"] is True
    assert {"name": "minimal", "configured": True, "delivered": False} in \
        out["listed"]["characters"]
    assert out["processed"]["ok"] is True
    assert out["processed"]["passed"] is True, out["processed"]["failures"]
    assert sorted(out["processed"]["produced"]) == [
        "card.png", "walk-front.png", "walk-right.png"]
    assert out["validated"]["ok"] is True
    assert out["validated"]["passed"] is True, out["validated"]["failures"]
    assert out["manifest"]["ok"] is True
    assert out["manifest"]["data"]["character"] == "minimal"
    assert out["report"]["ok"] is True
    assert out["report"]["data"]["passed"] is True
    assert out["library"]["ok"] is True
    assert out["library"]["passed"] is True
    # Traversal is rejected as a structured error, not a crash.
    assert out["traversal"]["ok"] is False
    assert "invalid character name" in out["traversal"]["error"]
    # Unknown character is a structured error, not a crash.
    assert out["missing"]["ok"] is False


def test_character_name_validation():
    assert mcp_server._safe_name("demo-knight") is None
    assert mcp_server._safe_name("minimal") is None
    assert mcp_server._safe_name("../secret") is not None
    assert mcp_server._safe_name("/etc/passwd") is not None
    assert mcp_server._safe_name("a/b") is not None
    assert mcp_server._safe_name("..") is not None
    assert mcp_server._safe_name("") is not None
    assert mcp_server._safe_name("with space") is not None


def test_paths_outside_root_rejected(tmp_path):
    root = (tmp_path / "root").resolve()
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("secret", encoding="utf-8")
    assert mcp_server._inside_root(root, outside) is None
    assert mcp_server._inside_root(root, root / "out" / "x") is not None
    # A symlink inside the root pointing outside it is also rejected.
    link = root / "link.txt"
    link.symlink_to(outside)
    assert mcp_server._inside_root(root, link) is None
