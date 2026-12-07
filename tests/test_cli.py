"""Integration tests: the CLI in a subprocess, end to end."""

import json
import shutil
import sys
from pathlib import Path

import pytest
from PIL import Image

from conftest import REPO_ROOT, run_cli


def test_cli_help_and_version(tmp_path):
    r = run_cli(tmp_path, "--help", expect=0)
    assert "process" in r.stdout and "validate" in r.stdout
    r = run_cli(tmp_path, "version", expect=0)
    assert r.stdout.strip() == "0.1.0"
    # `python -m pixel_character_art_asset_factory --help` (no --root) also works.
    import os
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src") + os.pathsep + env.get("PYTHONPATH", "")
    import subprocess
    r = subprocess.run([sys.executable, "-m", "pixel_character_art_asset_factory", "--help"],
                       capture_output=True, text=True, env=env, cwd=str(tmp_path))
    assert r.returncode == 0
    assert "Pixel Character Art Asset Factory" in r.stdout


def test_cli_process_validate_minimal(minimal_project):
    root = minimal_project
    run_cli(root, "process", "--character", "minimal", "--validate", expect=0)
    out = root / "out" / "minimal"
    assert (out / "walk-right.png").exists()
    assert (out / "walk-front.png").exists()
    assert (out / "card.png").exists()
    assert (out / "manifest.json").exists()
    assert (out / "validation.json").exists()
    assert (out / "previews" / "overview.png").exists()
    assert (out / "previews" / "preview-walk-right.gif").exists()
    assert (out / "previews" / "preview-consolidated.gif").exists()
    assert json.loads((out / "validation.json").read_text())["passed"] is True
    run_cli(root, "validate", "--character", "minimal", expect=0)
    run_cli(root, "validate", expect=0)  # no character: whole library


def test_cli_process_validate_synthetic_full(synth_project):
    root, name, _ = synth_project
    run_cli(root, "process", "--character", name, "--validate", expect=0)
    out = root / "out" / name
    assert (out / "desk-scenery.png").exists()  # standalone scenery layer
    assert (out / "walk-left.png").exists()     # mirrored direction
    assert json.loads((out / "validation.json").read_text())["passed"] is True
    run_cli(root, "validate", "--character", name, expect=0)


def test_cli_process_single_asset(synth_project):
    root, name, _ = synth_project
    # Full process first (as in the original pipeline's test): single-asset
    # --validate assumes the rest of the character is already delivered.
    run_cli(root, "process", "--character", name, expect=0)
    run_cli(root, "process", "--character", name, "--asset", "walk-front.png",
            "--validate", expect=0)
    out = root / "out" / name
    assert (out / "walk-front.png").exists()
    assert (out / "walk-right.png").exists()  # untouched, still there


def test_cli_process_unknown_asset(synth_project):
    root, name, _ = synth_project
    run_cli(root, "process", "--character", name, "--asset", "nope.png", expect=2)


def test_cli_process_unknown_character(tmp_path):
    run_cli(tmp_path, "process", "--character", "ghost", expect=2)


def test_cli_deliverables(synth_project):
    root, name, _ = synth_project
    run_cli(root, "process", "--character", name, expect=0)
    run_cli(root, "deliverables", "--character", name, expect=0)
    previews = root / "out" / name / "previews"
    assert (previews / "overview.png").exists()
    for gif in ("preview-walk-right.gif", "preview-walk-left.gif",
                "preview-walk-front.gif", "preview-walk-back.gif",
                "preview-consolidated.gif"):
        assert (previews / gif).exists(), gif
    from pixel_character_art_asset_factory.deliverables import check_gif
    assert check_gif(previews / "preview-walk-right.gif", 4)["ok"]


def test_cli_validate_library_and_overviews(synth_project):
    root, name, _ = synth_project
    run_cli(root, "process", "--character", name, "--validate", expect=0)
    # Add the minimal example as a second character in the same library.
    src = REPO_ROOT / "examples" / "minimal"
    dest = root / "examples" / "minimal"
    dest.mkdir(parents=True, exist_ok=True)
    for item in src.iterdir():
        if item.is_dir():
            shutil.copytree(item, dest / item.name)
        else:
            shutil.copy2(item, dest / item.name)
    run_cli(root, "process", "--character", "minimal", "--validate", expect=0)
    run_cli(root, "validate-library", expect=0)
    run_cli(root, "overviews", expect=0)
    assert (root / "out" / "overview-all.png").exists()
    assert (root / "out" / "overview-animations.png").exists()
    assert Image.open(root / "out" / "overview-all.png").size[1] > 1120


def test_cli_negative_corrupted_asset(synth_project):
    root, name, _ = synth_project
    run_cli(root, "process", "--character", name, "--validate", expect=0)
    target = root / "out" / name / "walk-right.png"
    backup = root / "walk-right-backup.png"
    shutil.copy(target, backup)
    try:
        Image.new("RGBA", (100, 100), (0, 0, 0, 0)).save(target)  # wrong size
        run_cli(root, "validate", "--character", name, expect=1)
        assert json.loads((root / "out" / name / "validation.json")
                          .read_text())["passed"] is False
    finally:
        shutil.copy(backup, target)
    run_cli(root, "validate", "--character", name, expect=0)
    assert json.loads((root / "out" / name / "validation.json")
                      .read_text())["passed"] is True


def test_cli_init(tmp_path):
    root = tmp_path / "project"
    run_cli(root, "init", "--name", "hero", expect=0)
    assert (root / "configs" / "hero.json").exists()
    assert (root / "characters" / "hero" / "raw").is_dir()
    assert (root / "out").is_dir()
    assert (root / "logs").is_dir()
    # Second init without --force refuses to overwrite the config.
    run_cli(root, "init", "--name", "hero", expect=2)
    run_cli(root, "init", "--name", "hero", "--force", expect=0)


def test_cli_overviews_empty_library_fails(tmp_path):
    run_cli(tmp_path, "overviews", expect=2)


def test_cli_demo_knight_process_validate(tmp_path):
    """The shipped demo character processes and validates end to end."""
    root = tmp_path / "project"
    dest = root / "examples" / "demo-knight"
    shutil.copytree(REPO_ROOT / "examples" / "demo-knight", dest)
    run_cli(root, "process", "--character", "demo-knight", "--validate", expect=0)
    out = root / "out" / "demo-knight"
    assert (out / "walk-left.png").exists()
    assert (out / "desk-scenery.png").exists()
    payload = json.loads((out / "validation.json").read_text())
    assert payload["passed"] is True, payload["failures"]
