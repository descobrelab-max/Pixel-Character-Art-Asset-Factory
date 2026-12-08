"""Tests for the before/after comparison page (``compare`` module).

Each test processes a character twice into two output directories
(``before`` / ``after``), varies the second one, and checks the HTML
page and the returned diff summary.
"""

import json
import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from conftest import REPO_ROOT, run_cli
from pixel_character_art_asset_factory.compare import build_comparison


def _process(root, name):
    """Process one character; return its ``out/<name>`` directory.

    The exit code is deliberately not asserted: the delivered files are
    written before validation runs, and a validation outcome from
    another feature must not decide whether the comparison tests run.
    """
    run_cli(root, "process", "--character", name, "--validate")
    out = root / "out" / name
    assert out.is_dir() and list(out.glob("*.png")), f"no assets delivered in {out}"
    return out


def _copy_pair(out_dir, tmp_path):
    """Two copies of a delivered character: (before_dir, after_dir)."""
    before = tmp_path / "before"
    after = tmp_path / "after"
    shutil.copytree(out_dir, before)
    shutil.copytree(out_dir, after)
    return before, after


def _paint_region(path, box=(100, 100, 300, 300), color=(255, 0, 0, 255)):
    """Paint a solid region onto an asset (the visible change)."""
    im = Image.open(path).convert("RGBA")
    ImageDraw.Draw(im).rectangle(box, fill=color)
    im.save(path)


def _assert_page(html_path, summary, changed_file=None):
    text = html_path.read_text(encoding="utf-8")
    assert "<html" in text
    assert "data:image/png;base64," in text
    assert "Before" in text and "After" in text
    assert "Real scale" in text
    assert html_path == Path(summary["output_path"])
    if changed_file is not None:
        info = summary["files"][changed_file]
        assert info["status"] == "changed"
        assert info["mean_rgb_diff"] > 0
        assert info["changed_pct"] > 0
    return text


def test_compare_detects_changed_asset(synth_project, tmp_path):
    root, name, cfg = synth_project
    before, after = _copy_pair(_process(root, name), tmp_path)
    _paint_region(after / "walk-front.png")
    summary = build_comparison(before, after, name, cfg, tmp_path / "compare.html")
    assert summary["changed"] == 1
    assert summary["identical"] == summary["total"] - 1
    for fname, info in summary["files"].items():
        if fname == "walk-front.png":
            assert info["status"] == "changed"
        else:
            assert info["status"] == "identical", fname
            assert info["mean_rgb_diff"] == 0.0
            assert info["changed_pct"] == 0.0
    _assert_page(tmp_path / "compare.html", summary, "walk-front.png")


def test_compare_identical_versions(synth_project, tmp_path):
    root, name, cfg = synth_project
    before, after = _copy_pair(_process(root, name), tmp_path)
    summary = build_comparison(before, after, name, cfg, tmp_path / "compare.html")
    assert summary["changed"] == 0
    assert summary["identical"] == summary["total"]
    assert summary["total"] >= 6  # 4 walk sheets + scene + card
    _assert_page(tmp_path / "compare.html", summary)


def test_compare_file_only_on_one_side(synth_project, tmp_path):
    root, name, cfg = synth_project
    before, after = _copy_pair(_process(root, name), tmp_path)
    (after / "walk-back.png").unlink()  # only in before
    extra = Image.new("RGBA", (50, 50), (0, 255, 0, 255))
    extra.save(after / "bonus.png")  # only in after, not in the config
    summary = build_comparison(before, after, name, cfg, tmp_path / "compare.html")
    assert summary["files"]["walk-back.png"]["status"] == "only-in-before"
    assert summary["files"]["bonus.png"]["status"] == "only-in-after"
    assert summary["only_in_before"] == 1
    assert summary["only_in_after"] == 1
    text = _assert_page(tmp_path / "compare.html", summary)
    assert "only in before" in text
    assert "only in after" in text


def test_compare_character_without_scene(minimal_project, tmp_path):
    root = minimal_project
    cfg = json.loads((REPO_ROOT / "examples" / "minimal" / "minimal.json")
                     .read_text(encoding="utf-8"))
    before, after = _copy_pair(_process(root, "minimal"), tmp_path)
    _paint_region(after / "card.png", box=(10, 10, 200, 200))
    summary = build_comparison(before, after, "minimal", cfg,
                               tmp_path / "compare.html")
    assert summary["changed"] == 1
    assert summary["files"]["card.png"]["status"] == "changed"
    assert "desk.png" not in summary["files"]  # no scene in this config
    assert summary["total"] == 3  # 2 walk sheets + card
    _assert_page(tmp_path / "compare.html", summary, "card.png")


def test_compare_demo_knight(tmp_path):
    root = tmp_path / "project"
    dest = root / "examples" / "demo-knight"
    shutil.copytree(REPO_ROOT / "examples" / "demo-knight", dest)
    cfg = json.loads((dest / "demo-knight.json").read_text(encoding="utf-8"))
    before, after = _copy_pair(_process(root, "demo-knight"), tmp_path)
    _paint_region(after / "desk.png", box=(700, 100, 900, 300))
    summary = build_comparison(before, after, "demo-knight", cfg,
                               tmp_path / "compare.html")
    assert summary["files"]["desk.png"]["status"] == "changed"
    assert summary["files"]["desk.png"]["mean_rgb_diff"] > 0
    assert summary["changed"] == 1
    _assert_page(tmp_path / "compare.html", summary, "desk.png")


def test_compare_missing_directory(tmp_path):
    cfg = {"name": "ghost", "directions": [], "card": {"file": "card.png"}}
    with pytest.raises(FileNotFoundError):
        build_comparison(tmp_path / "nope", tmp_path, "ghost", cfg,
                         tmp_path / "compare.html")
    with pytest.raises(FileNotFoundError):
        build_comparison(tmp_path, tmp_path / "nope", "ghost", cfg,
                         tmp_path / "compare.html")
