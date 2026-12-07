"""Command-line interface: ``paf`` / ``pixel-character-art-asset-factory``.

Subcommands:

* ``init`` -- scaffold a project (configs/, characters/, out/, logs/)
  and optionally a starter config for one character.
* ``process`` -- process a character (or a single asset) from raw art.
* ``validate`` -- validate a delivered character (or the whole library
  when ``--character`` is omitted).
* ``validate-library`` -- validate every delivered character.
* ``overviews`` -- build the library-wide overviews.
* ``deliverables`` -- regenerate one character's overview + GIFs.
* ``version`` -- print the package version.

Exit codes: 0 = success / all checks passed, 1 = validation failure
(details in the log), 2 = usage or configuration error. Logs go to stdout
and to ``<root>/logs/paf-<date>.log``. All paths are relative to the
project root (``--root``, default: current directory); no absolute path
is ever embedded.
"""

import argparse
import json
import logging
import sys
from datetime import date
from pathlib import Path

from . import __version__
from .config import find_config_path, load_config
from .errors import ConfigError, ProcessingError, ValidationError
from .manifests import write_manifest, write_validation_json
from .processing import deliverables_for, process_character
from .validation import validate_asset_set, validate_library
from .deliverables import general_overviews, validate_deliverables

LOG = logging.getLogger("pixel_character_art_asset_factory.cli")


def setup_logging(root):
    """Log to stdout and to ``<root>/logs/paf-<date>.log`` (idempotent)."""
    log_dir = Path(root) / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("pixel_character_art_asset_factory")
    logger.setLevel(logging.INFO)
    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    stdout = logging.StreamHandler(sys.stdout)
    stdout.setFormatter(fmt)
    logger.addHandler(stdout)
    file_handler = logging.FileHandler(log_dir / f"paf-{date.today().isoformat()}.log",
                                       encoding="utf-8")
    file_handler.setFormatter(fmt)
    logger.addHandler(file_handler)
    logger.propagate = False
    return logger


def _starter_config(name):
    """Starter walk-only config written by ``paf init --name``.

    The dimensions below are EXAMPLE values (the standard demo sizes),
    not code defaults: edit them, the foot anchor and the scene geometry
    to match your own art before processing.
    """
    return {
        "_comment": ("Starter template written by `paf init`. Edit the cell/sheet "
                     "sizes, foot anchor and scene geometry to match your art; "
                     "the values here are examples, not defaults."),
        "version": 1,
        "name": name,
        "display_name": name,
        "keying": {"color": [255, 0, 255], "tolerance": [40, 120]},
        "directions": [
            {"name": "right", "file": "walk-right.png",
             "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4},
            {"name": "left", "file": "walk-left.png", "mirror_of": "right",
             "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4},
        ],
        "foot_anchor_y": 744,
        "anim_duration_ms": 180,
        "card": {"file": "card.png", "size": [800, 700]},
    }


def _cmd_init(args):
    root = Path(args.root)
    for sub in ("configs", "characters", "out", "logs"):
        (root / sub).mkdir(parents=True, exist_ok=True)
    LOG.info("initialized project at %s", root)
    if args.name:
        config_path = root / "configs" / f"{args.name}.json"
        if config_path.exists() and not args.force:
            raise ConfigError(f"config already exists: {config_path} "
                              f"(use --force to overwrite)")
        config_path.write_text(json.dumps(_starter_config(args.name), indent=2,
                                          ensure_ascii=False) + "\n", encoding="utf-8")
        (root / "characters" / args.name / "raw").mkdir(parents=True, exist_ok=True)
        LOG.info("wrote starter config %s (edit it to match your art)", config_path)
        LOG.info("put raw sheets in %s", root / "characters" / args.name / "raw")
    return 0


def _validate_one(root, name):
    """Validate one character (asset set + deliverables), write its
    validation.json, log the outcome. Returns ``(failures, report)``."""
    cfg, _ = load_config(name, root)
    report, failures = validate_asset_set(root, name, cfg)
    failures += validate_deliverables(root, name, cfg)
    write_validation_json(root, name, report, failures)
    if failures:
        for failure in failures:
            LOG.error("FAIL [%s]: %s", name, failure)
    else:
        LOG.info("validate: %s PASSED", name)
    return failures, report


def _validate_all(root):
    """Validate every delivered character. Returns {name: failures}."""
    out_dir = Path(root) / "out"
    all_failures = {}
    if not out_dir.is_dir():
        return all_failures
    for char_dir in sorted(out_dir.iterdir()):
        if not char_dir.is_dir() or not (char_dir / "manifest.json").exists():
            continue
        failures, _ = _validate_one(root, char_dir.name)
        if failures:
            all_failures[char_dir.name] = failures
    return all_failures


def _cmd_process(args):
    root = Path(args.root)
    cfg, config_path = load_config(args.character, root)
    produced = process_character(root, args.character, args.asset, cfg, config_path)
    LOG.info("processed %s: %s", args.character, sorted(produced))
    if args.validate or args.asset is None:
        deliverables_for(root, args.character, cfg)
        # First pass collects the report; the manifest is written from
        # it, then a second pass validates manifest x files (a new
        # character has no manifest before the first run).
        report, _ = validate_asset_set(root, args.character, cfg)
        write_manifest(root, args.character, cfg, report)
        report, failures = validate_asset_set(root, args.character, cfg)
        failures += validate_deliverables(root, args.character, cfg)
        write_validation_json(root, args.character, report, failures)
        if failures:
            for failure in failures:
                LOG.error("FAIL: %s", failure)
            return 1
        LOG.info("validate: %s PASSED", args.character)
    return 0


def _cmd_validate(args):
    root = Path(args.root)
    if args.character:
        failures, report = _validate_one(root, args.character)
        LOG.info(json.dumps(report, indent=1, ensure_ascii=False))
        if failures:
            return 1
        return 0
    all_failures = _validate_all(root)
    if all_failures:
        LOG.error("library validation FAILED: %s",
                  json.dumps(all_failures, indent=1, ensure_ascii=False))
        return 1
    LOG.info("validate: all characters PASSED")
    return 0


def _cmd_validate_library(args):
    root = Path(args.root)
    all_failures = _validate_all(root)
    if all_failures:
        LOG.error("library validation FAILED: %s",
                  json.dumps(all_failures, indent=1, ensure_ascii=False))
        return 1
    LOG.info("validate-library: all characters PASSED")
    return 0


def _cmd_overviews(args):
    n = general_overviews(Path(args.root))
    LOG.info("overviews: %d characters assembled", n)
    return 0


def _cmd_deliverables(args):
    root = Path(args.root)
    cfg, _ = load_config(args.character, root)
    deliverables_for(root, args.character, cfg)
    failures = validate_deliverables(root, args.character, cfg)
    if failures:
        for failure in failures:
            LOG.error("FAIL: %s", failure)
        return 1
    LOG.info("deliverables: %s OK", args.character)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="paf",
        description="Pixel Character Art Asset Factory -- deterministic post-processing, "
                    "validation and delivery for pixel-art game characters.")
    parser.add_argument("--root", default=".",
                        help="project directory (default: current directory)")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    # --root must also work after the subcommand; SUPPRESS keeps the
    # top-level value when the flag is absent from the subcommand.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", default=argparse.SUPPRESS,
                        help="project directory (default: current directory)")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", parents=[common],
                       help="scaffold a project (configs/, characters/, out/, logs/)")
    p.add_argument("--name", default=None,
                   help="also write a starter config for this character")
    p.add_argument("--force", action="store_true",
                   help="overwrite an existing starter config")
    p.set_defaults(func=_cmd_init)

    p = sub.add_parser("process", parents=[common],
                       help="process a character (or a single asset)")
    p.add_argument("--character", required=True)
    p.add_argument("--asset", default=None,
                   help="single asset, e.g. walk-front.png")
    p.add_argument("--validate", action="store_true",
                   help="validate after processing")
    p.set_defaults(func=_cmd_process)

    p = sub.add_parser("validate", parents=[common],
                       help="validate a delivered character (or the whole "
                            "library when --character is omitted)")
    p.add_argument("--character", default=None)
    p.set_defaults(func=_cmd_validate)

    p = sub.add_parser("deliverables", parents=[common],
                       help="regenerate overview + GIFs for a character")
    p.add_argument("--character", required=True)
    p.set_defaults(func=_cmd_deliverables)

    p = sub.add_parser("validate-library", parents=[common],
                       help="validate every character in out/")
    p.set_defaults(func=_cmd_validate_library)

    p = sub.add_parser("overviews", parents=[common],
                       help="generate library-wide overviews (all characters)")
    p.set_defaults(func=_cmd_overviews)

    p = sub.add_parser("version", parents=[common],
                       help="print the package version")
    p.set_defaults(func=lambda args: 0)

    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "version":
        print(__version__)
        return 0
    setup_logging(args.root)
    try:
        return args.func(args)
    except (FileNotFoundError, ValueError, ConfigError, ProcessingError,
            ValidationError) as exc:
        LOG.error("ERROR: %s", exc)
        return 2


if __name__ == "__main__":
    sys.exit(main())
