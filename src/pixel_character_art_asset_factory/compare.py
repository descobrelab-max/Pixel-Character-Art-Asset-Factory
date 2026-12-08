"""Before/after comparison: one self-contained HTML page comparing two
delivered versions of a character.

The page shows, for every asset named by the character config (walk
directions, scene, card -- plus any other top-level PNG found in either
directory), the cells side by side, before and after, at an enlarged
legible size and again at real scale (half the enlarged size), with a
label per cell. A summary table reports, per file, whether the bytes
changed (SHA-256) and a numeric pixel diff: the mean absolute RGB
difference over the pixels visible in either version, and the share of
visible pixels that changed at all.

The HTML embeds every image as a base64 PNG data URI, so the page is a
single file with no external dependencies and needs no JavaScript.

This module does not depend on the CLI; the ``paf compare`` subcommand
is a thin wrapper around :func:`build_comparison`.
"""

import base64
import hashlib
import html
import io
import logging
from pathlib import Path

import numpy as np
from PIL import Image

from .sheets import split_cells

LOG = logging.getLogger(__name__)

# Enlarged cell width in the page (px); the real-scale cells are
# ``scale_real`` times this wide. 330 px follows the layout used for
# before/after reviews of desk scenes (2x the real-scale cell).
ENLARGED_CELL_WIDTH = 330
DEFAULT_SCALE_REAL = 0.5

BG = "#1b1826"
PANEL = "#262233"
TXT = "#f0ebdc"
MUTED = "#b9b2a4"
GOLD = "#d4af37"
ACC = "#78c8a0"
BAD = "#e88"
OK = "#8fce8f"


def _sha256(path):
    """SHA-256 hex digest of a file's bytes."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _pixel_diff(before_path, after_path):
    """Numeric diff between two images.

    Returns ``{"mean_rgb_diff": float | None, "changed_pct": float | None,
    "note": str | None}``. Pixels are compared only where either version
    is visible (alpha > 0); fully transparent pixels in both versions do
    not count. ``mean_rgb_diff`` is the mean absolute per-channel RGB
    difference over visible pixels; ``changed_pct`` is the share of
    visible pixels whose RGB differs at all. Both are ``None`` when the
    images have different sizes (no pixel-wise comparison is possible).
    """
    a = np.asarray(Image.open(before_path).convert("RGBA")).astype(np.int16)
    b = np.asarray(Image.open(after_path).convert("RGBA")).astype(np.int16)
    if a.shape != b.shape:
        return {"mean_rgb_diff": None, "changed_pct": None,
                "note": f"sizes differ: {a.shape[1]}x{a.shape[0]} vs "
                        f"{b.shape[1]}x{b.shape[0]}"}
    visible = (a[..., 3] > 0) | (b[..., 3] > 0)
    n_visible = int(visible.sum())
    if n_visible == 0:
        return {"mean_rgb_diff": 0.0, "changed_pct": 0.0, "note": None}
    diff = np.abs(a[..., :3] - b[..., :3])  # (h, w, 3), int16
    mean_diff = float(diff[visible].mean())
    changed = (diff[..., 0] > 0) | (diff[..., 1] > 0) | (diff[..., 2] > 0)
    changed_pct = float(changed[visible].mean() * 100.0)
    return {"mean_rgb_diff": mean_diff, "changed_pct": changed_pct, "note": None}


def _asset_entries(cfg, before_dir, after_dir):
    """Ordered asset entries from the config, then any other top-level PNG.

    Each entry is ``{"file": str, "kind": str, "label": str,
    "cell": (w, h) | None, "cell_labels": [str] | None}``. ``kind`` is
    one of ``"walk"``, ``"scene"``, ``"card"`` or ``"extra"``; ``cell``
    is set for sheets split into cells (walk directions, scene), and
    ``cell_labels`` names each cell (frame numbers, scene states).
    """
    entries = []
    for direction in cfg.get("directions", []):
        frames = direction["frames"]
        entries.append({
            "file": direction["file"],
            "kind": "walk",
            "label": f"Walk: {direction['name']}",
            "cell": tuple(direction["cell"]),
            "cell_labels": [f"frame {i + 1}" for i in range(frames)],
        })
    if "scene" in cfg:
        scene = cfg["scene"]
        entries.append({
            "file": scene["file"],
            "kind": "scene",
            "label": f"Scene: {scene.get('name', 'scene')}",
            "cell": tuple(scene["cell"]),
            "cell_labels": list(scene["states"]),
        })
    if "card" in cfg:
        entries.append({
            "file": cfg["card"]["file"],
            "kind": "card",
            "label": "Card",
            "cell": None,
            "cell_labels": None,
        })
    known = {e["file"] for e in entries}
    extra = sorted(({p.name for p in before_dir.iterdir()
                     if p.is_file() and p.suffix.lower() == ".png"}
                    | {p.name for p in after_dir.iterdir()
                       if p.is_file() and p.suffix.lower() == ".png"})
                   - known)
    for name in extra:
        entries.append({"file": name, "kind": "extra", "label": f"Extra: {name}",
                        "cell": None, "cell_labels": None})
    return entries


def _cells_of(path, entry):
    """Cells of one asset image: split a sheet, or the whole image."""
    im = Image.open(path).convert("RGBA")
    if entry["cell"] is None:
        return [im]
    cell_w, cell_h = entry["cell"]
    if im.width % cell_w == 0 and im.height == cell_h:
        cells = split_cells(im, cell_w, cell_h)
        if len(cells) == len(entry["cell_labels"]):
            return cells
    return [im]


def _data_uri(cell, width):
    """One cell resized to ``width`` px (NEAREST, keeps pixel-art edges
    crisp) and embedded as a base64 PNG data URI."""
    h = max(1, round(cell.height * width / cell.width))
    resized = cell.resize((width, h), Image.NEAREST) if cell.width != width else cell
    buf = io.BytesIO()
    resized.save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _cell_figure(uri, width, caption):
    """One labelled cell figure."""
    return (f'<figure><img src="{uri}" width="{width}" alt="{html.escape(caption)}">'
            f"<figcaption>{html.escape(caption)}</figcaption></figure>")


def _fmt(value, suffix=""):
    """Format a diff number, or an em dash when it does not apply."""
    return f"{value:.2f}{suffix}" if value is not None else "—"


def build_comparison(before_dir, after_dir, character, cfg, output_path,
                     scale_real=DEFAULT_SCALE_REAL,
                     enlarged_cell_width=ENLARGED_CELL_WIDTH):
    """Compare two delivered versions of a character; write a self-contained
    HTML page.

    ``before_dir`` / ``after_dir`` are directories holding the final
    assets of one character (e.g. ``out/<name>`` of two versions, or any
    two directories with the same files). ``character`` is the character
    name; ``cfg`` is its config dict (directions, scene and card name
    the assets and their cells). ``output_path`` is the HTML file to
    write (parent directories are created). ``scale_real`` is the
    real-scale factor relative to the enlarged cells (default 0.5);
    ``enlarged_cell_width`` is the enlarged cell width in px (default
    330).

    Files present on only one side are shown with an "only in before" /
    "only in after" label instead of breaking the page.

    Returns a summary dict::

        {
          "character": str, "output_path": str,
          "files": {filename: {"status": "identical" | "changed" |
                                "only-in-before" | "only-in-after",
                               "mean_rgb_diff": float | None,
                               "changed_pct": float | None,
                               "note": str | None}},
          "changed": int, "identical": int, "only_in_before": int,
          "only_in_after": int, "total": int,
        }

    Raises :class:`FileNotFoundError` when either directory is missing.
    """
    before_dir, after_dir, output_path = Path(before_dir), Path(after_dir), Path(output_path)
    if not before_dir.is_dir():
        raise FileNotFoundError(f"before directory not found: {before_dir}")
    if not after_dir.is_dir():
        raise FileNotFoundError(f"after directory not found: {after_dir}")
    display = cfg.get("display_name", character)
    real_width = max(1, round(enlarged_cell_width * scale_real))

    files = {}
    sections = []
    for entry in _asset_entries(cfg, before_dir, after_dir):
        fname = entry["file"]
        before_path = before_dir / fname
        after_path = after_dir / fname
        has_before, has_after = before_path.is_file(), after_path.is_file()
        if has_before and has_after:
            changed = _sha256(before_path) != _sha256(after_path)
            diff = _pixel_diff(before_path, after_path) if changed else {
                "mean_rgb_diff": 0.0, "changed_pct": 0.0, "note": None}
            status = "changed" if changed else "identical"
        elif has_before:
            diff = {"mean_rgb_diff": None, "changed_pct": None, "note": None}
            status = "only-in-before"
        else:
            diff = {"mean_rgb_diff": None, "changed_pct": None, "note": None}
            status = "only-in-after"
        files[fname] = {"status": status,
                        "mean_rgb_diff": diff["mean_rgb_diff"],
                        "changed_pct": diff["changed_pct"],
                        "note": diff["note"]}

        labels = entry["cell_labels"] or [entry["label"]]
        before_cells = _cells_of(before_path, entry) if has_before else []
        after_cells = _cells_of(after_path, entry) if has_after else []
        n_cells = max(len(before_cells), len(after_cells), 1)
        before_cells = (before_cells + [None] * n_cells)[:n_cells]
        after_cells = (after_cells + [None] * n_cells)[:n_cells]
        cell_labels = (labels + [f"cell {i + 1}" for i in range(len(labels), n_cells)])[:n_cells]

        status_class = {"changed": "bad", "identical": "ok"}.get(status, "warn")
        detail = (f"mean RGB diff {_fmt(diff['mean_rgb_diff'])} · "
                  f"{_fmt(diff['changed_pct'], '%')} of visible pixels changed"
                  if status in ("changed", "identical") else status.replace("-", " "))
        if diff["note"]:
            detail += f" · {html.escape(diff['note'])}"
        section = [f'<h2>{html.escape(entry["label"])} — '
                   f'<code>{html.escape(fname)}</code> '
                   f'<span class="{status_class}">{status}</span></h2>',
                   f"<p>{detail}</p>"]
        for scale_label, width in (("Enlarged", enlarged_cell_width),
                                   (f"Real scale ({scale_real:.0%})", real_width)):
            section.append(f"<h3>{scale_label} — {enlarged_cell_width if width == enlarged_cell_width else width} px per cell</h3>")
            for side, cells in (("Before", before_cells), ("After", after_cells)):
                if all(c is None for c in cells):
                    section.append(f'<p class="missing">No {side.lower()} version '
                                   f"(file only in the other version).</p>")
                    continue
                parts = [f'<div class="row"><div class="side">{side}</div>']
                for cell, label in zip(cells, cell_labels):
                    if cell is None:
                        parts.append('<figure class="missing-cell">'
                                     f"<figcaption>missing — {html.escape(label)}</figcaption></figure>")
                    else:
                        parts.append(_cell_figure(_data_uri(cell, width), width,
                                                  f"{side} — {label}"))
                parts.append("</div>")
                section.append("".join(parts))
        sections.append("".join(section))

    changed = sum(1 for f in files.values() if f["status"] == "changed")
    identical = sum(1 for f in files.values() if f["status"] == "identical")
    only_before = sum(1 for f in files.values() if f["status"] == "only-in-before")
    only_after = sum(1 for f in files.values() if f["status"] == "only-in-after")
    summary = {
        "character": character,
        "output_path": str(output_path),
        "files": files,
        "changed": changed,
        "identical": identical,
        "only_in_before": only_before,
        "only_in_after": only_after,
        "total": len(files),
    }

    rows = "".join(
        f"<tr><td><code>{html.escape(name)}</code></td>"
        f"<td>{info['status']}</td>"
        f"<td>{_fmt(info['mean_rgb_diff'])}</td>"
        f"<td>{_fmt(info['changed_pct'], '%')}</td>"
        f"<td>{html.escape(info['note'] or '')}</td></tr>"
        for name, info in files.items())
    doc = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>Before / after — {html.escape(display)} ({html.escape(character)})</title>
<style>
body{{background:{BG};color:{TXT};font-family:sans-serif;margin:0;padding:24px;max-width:1600px}}
h1{{font-size:22px}} h2{{font-size:18px;margin-top:36px;border-bottom:1px solid #444;padding-bottom:6px}}
h3{{font-size:15px;margin:18px 0 6px;color:{GOLD}}}
p,li{{font-size:14px;line-height:1.5}}
figure{{margin:8px 8px 8px 0;display:inline-block;vertical-align:top}}
figcaption{{font-size:12px;color:{MUTED};margin-top:4px}}
img{{image-rendering:pixelated}}
.row{{display:flex;flex-wrap:wrap;align-items:flex-start;gap:8px}}
.side{{width:64px;font-weight:bold;color:{ACC};padding-top:8px;flex:none}}
.missing,.missing-cell{{color:{MUTED};font-style:italic}}
.ok{{color:{OK}}} .bad{{color:{BAD}}} .warn{{color:{GOLD}}}
table{{border-collapse:collapse;font-size:13px}} td,th{{border:1px solid #555;padding:5px 9px;text-align:left}}
code{{color:{ACC}}}
</style></head><body>
<h1>Before / after — {html.escape(display)} ({html.escape(character)})</h1>
<p>Before: <code>{html.escape(before_dir.name)}</code> · After: <code>{html.escape(after_dir.name)}</code></p>
<p>{changed} changed · {identical} identical · {only_before} only in before · {only_after} only in after · {len(files)} files total.</p>
<h2>Summary</h2>
<table><tr><th>File</th><th>Status</th><th>Mean RGB diff</th><th>Pixels changed</th><th>Note</th></tr>
{rows}</table>
{''.join(sections)}
</body></html>
"""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(doc, encoding="utf-8")
    LOG.info("comparison: %s (%d changed / %d files)", output_path, changed, len(files))
    return summary
