"""Shared pytest fixtures: a synthetic character project in a tmp dir,
and a helper to run the CLI in a subprocess."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
SRC_DIR = REPO_ROOT / "src"

sys.path.insert(0, str(SRC_DIR))

import synth  # noqa: E402  (tests/synth.py, importable via tests/ on sys.path)


@pytest.fixture()
def synth_project(tmp_path):
    """A complete synthetic project: config + raw art for 'test-knight'.

    Uses the example dimensions (walk 800x800, desk 660x864, card
    800x700) with a mirror direction and a full scene, so the whole
    pipeline (process + validate + deliverables) runs end to end.
    Returns ``(root, name, cfg)``.
    """
    root = tmp_path / "project"
    name = "test-knight"
    cfg = synth.example_config(name)
    (root / "configs").mkdir(parents=True)
    (root / "configs" / f"{name}.json").write_text(
        json.dumps(cfg, indent=2), encoding="utf-8")
    raw = root / "characters" / name / "raw"
    raw.mkdir(parents=True)
    for direction in ("right", "front", "back"):
        synth.draw_walk_sheet(800, 800, 4, 744).save(raw / f"walk-{direction}.webp",
                                                     "WEBP", lossless=True)
    geo = synth.example_geometry()
    synth.draw_scene_sheet(geo, 660, 864, 4).save(raw / "desk.webp", "WEBP",
                                                  lossless=True)
    synth.draw_card(800, 700, "Test Knight").save(raw / "card.png")
    return root, name, cfg


@pytest.fixture()
def minimal_project(tmp_path):
    """A copy of the shipped minimal example as a runnable project.

    The config lives at ``examples/minimal/minimal.json`` and the raw art
    at ``examples/minimal/raw``; the project root is the tmp dir, so
    ``out/`` and ``logs/`` are written there, never into the repo.
    """
    root = tmp_path / "project"
    (root / "examples" / "minimal").mkdir(parents=True)
    src = REPO_ROOT / "examples" / "minimal"
    for item in src.iterdir():
        if item.is_dir():
            shutil.copytree(item, root / "examples" / "minimal" / item.name)
        else:
            shutil.copy2(item, root / "examples" / "minimal" / item.name)
    return root


def run_cli(root, *args, expect=None):
    """Run the CLI in a subprocess with ``--root``; return the CompletedProcess.

    ``python -m pixel_character_art_asset_factory`` with ``PYTHONPATH=src`` so the tests
    work from a plain checkout as well as from an installed package.
    """
    env = dict(os.environ)
    env["PYTHONPATH"] = str(SRC_DIR) + os.pathsep + env.get("PYTHONPATH", "")
    result = subprocess.run(
        [sys.executable, "-m", "pixel_character_art_asset_factory", "--root", str(root), *args],
        capture_output=True, text=True, env=env, timeout=300)
    if expect is not None:
        assert result.returncode == expect, (
            f"paf {' '.join(args)} exited {result.returncode}, expected {expect}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}")
    return result
