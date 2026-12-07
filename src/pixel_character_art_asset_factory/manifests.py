"""Manifests: ``manifest.json`` and ``validation.json``.

Both files are written **from the files actually delivered** (never from
an in-memory plan), in two passes where needed: validation runs, then the
manifest is written from the validation report, then validation runs again
so the manifest itself is checked against the files on disk.
"""

import json
from pathlib import Path


def write_manifest(root, name, cfg, report):
    """Write ``<root>/out/<name>/manifest.json`` from a validation report."""
    final_dir = Path(root) / "out" / name
    walk_frames = sum(d["frames"] for d in cfg["directions"])
    scene_states = len(cfg["scene"]["states"]) if "scene" in cfg else 0
    has_card = 1 if "card" in cfg else 0
    manifest = {
        "character": name,
        "display_name": cfg.get("display_name", name),
        "standard": {
            "keying": cfg["keying"],
            "directions": [
                {k: d[k] for k in ("name", "file", "cell", "sheet_size", "frames")
                 if k in d}
                | ({"mirror_of": d["mirror_of"]} if "mirror_of" in d else {})
                for d in cfg["directions"]
            ],
            "foot_anchor_y": cfg.get("foot_anchor_y"),
            "anim_duration_ms": cfg.get("anim_duration_ms", 180),
            "walk_stability": cfg.get("walk_stability"),
            "card": cfg.get("card"),
            "scene": (
                {k: cfg["scene"][k]
                 for k in ("profile", "name", "file", "states", "cell", "sheet_size")}
                | {"geometry": cfg["scene"]["geometry"]}
                if "scene" in cfg else None
            ),
        },
        "assets": {k: v for k, v in report.items()
                   if k.endswith(".png") or k.endswith(".webp")},
        "scene_fixed_regions": report.get("scene_fixed_regions"),
        "element_count": {
            "walk_frames": walk_frames,
            "scene_states": scene_states,
            "card": has_card,
            "total": walk_frames + scene_states + has_card,
        },
    }
    path = final_dir / "manifest.json"
    final_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    return manifest


def write_validation_json(root, name, report, failures):
    """Write ``<root>/out/<name>/validation.json`` from the actual files.

    Written on every validate/process run, pass or fail, so the file on
    disk always reflects the current state of the delivered files.
    """
    final_dir = Path(root) / "out" / name
    payload = {"character": name, "passed": not failures,
               "failures": failures, "report": report}
    path = final_dir / "validation.json"
    final_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    return payload
