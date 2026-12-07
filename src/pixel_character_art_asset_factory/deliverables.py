"""Deliverables: per-character overviews, animated GIF previews, and the
library-wide overviews. Everything is assembled from the final files only
(never from raw art or from an in-memory plan).
"""

import json
import logging
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .config import load_config
from .errors import ValidationError
from .sheets import split_cells

LOG = logging.getLogger(__name__)

BG = (27, 24, 38)
PANEL = (38, 34, 52)
TXT = (240, 235, 220)
GOLD = (212, 175, 55)
ACC = (120, 200, 160)
OVERVIEW_WIDTH = 2600
GIF_THUMB = 200


def load_font(size):
    """Portable bold font: tries common system locations, falls back to PIL default."""
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/local/share/fonts/DejaVuSans-Bold.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/DejaVuSans-Bold.ttf",
        str(Path(__file__).parent / "DejaVuSans-Bold.ttf"),
    ]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except (OSError, IOError):
            continue
    return ImageFont.load_default()


def build_overview(char_dir, cfg, out_path):
    """Build the per-character overview image (card + scene + walk frames).

    One section per delivered asset group, in config order. Returns the
    output path.
    """
    char_dir, out_path = Path(char_dir), Path(out_path)
    name = cfg["name"]
    display = cfg.get("display_name", name)
    walk_frames = sum(d["frames"] for d in cfg["directions"])
    scene_states = len(cfg["scene"]["states"]) if "scene" in cfg else 0
    sections = []
    if "card" in cfg:
        sections.append((f"1. Presentation card -- {cfg['card']['file']} "
                         f"({cfg['card']['size'][0]}x{cfg['card']['size'][1]})",
                         char_dir / cfg["card"]["file"], 700, 620))
    if "scene" in cfg:
        scene = cfg["scene"]
        sections.append((f"2. Scene states -- {scene['file']} "
                         f"({scene['sheet_size'][0]}x{scene['sheet_size'][1]}, "
                         f"{len(scene['states'])}x {scene['cell'][0]}x{scene['cell'][1]}: "
                         f"{', '.join(scene['states'])})",
                         char_dir / scene["file"], 2520, 830))
    for i, direction in enumerate(cfg["directions"]):
        sections.append((f"{3 + i}. Walk: {direction['name']} -- {direction['file']} "
                         f"({direction['sheet_size'][0]}x{direction['sheet_size'][1]}, "
                         f"{direction['frames']}x "
                         f"{direction['cell'][0]}x{direction['cell'][1]})",
                         char_dir / direction["file"], 2520, 640))
    total_elements = walk_frames + scene_states + (1 if "card" in cfg else 0)

    thumbs = []
    height = 130
    for title, path, tw, th in sections:
        im = Image.open(path).convert("RGBA")
        im.thumbnail((tw, th))
        thumbs.append((title, im))
        height += 55 + im.height + 30
    ov = Image.new("RGB", (OVERVIEW_WIDTH, height + 20), BG)
    d = ImageDraw.Draw(ov)
    d.rectangle([0, 0, OVERVIEW_WIDTH, 130], fill=PANEL)
    d.text((40, 30), f"{display.upper()}  ·  {name}",
           font=load_font(52), fill=GOLD)
    d.text((40, 85), f"Character overview ({total_elements} elements: "
                     f"{walk_frames} walk frames + {scene_states} scene states + "
                     f"{1 if 'card' in cfg else 0} card)",
           font=load_font(32), fill=TXT)
    y = 160
    for title, im in thumbs:
        d.text((40, y), title, font=load_font(40), fill=ACC)
        y += 55
        ov.paste(im, (40, y), im if im.mode == "RGBA" else None)
        y += im.height + 30
    ov.save(out_path)
    LOG.info("overview: %s (%s)", out_path, ov.size)
    return out_path


def _gif_frames(sheet, frames, cell_w, cell_h):
    """Frames of one walk sheet as 200x200 palette images on a dark background."""
    out = []
    for i in range(frames):
        cell = sheet.crop((i * cell_w, 0, (i + 1) * cell_w, cell_h)).copy()
        cell.thumbnail((GIF_THUMB, GIF_THUMB))
        bg = Image.new("RGBA", (GIF_THUMB, GIF_THUMB), (27, 24, 38, 255))
        bg.alpha_composite(cell, ((GIF_THUMB - cell.width) // 2,
                                 (GIF_THUMB - cell.height) // 2))
        out.append(bg.convert("P", palette=Image.ADAPTIVE))
    return out


def build_gifs(char_dir, out_dir, cfg):
    """Build per-direction GIFs plus one consolidated preview (all directions).

    Returns the list of GIF paths written.
    """
    char_dir, out_dir = Path(char_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    duration = cfg.get("anim_duration_ms", 180)
    written = []
    sheets = {}
    for direction in cfg["directions"]:
        sheet = Image.open(char_dir / direction["file"]).convert("RGBA")
        sheets[direction["name"]] = (sheet, direction)
        frames = _gif_frames(sheet, direction["frames"],
                             direction["cell"][0], direction["cell"][1])
        out = out_dir / f"preview-{Path(direction['file']).stem}.gif"
        frames[0].save(out, save_all=True, append_images=frames[1:],
                       duration=duration, loop=0)
        written.append(out)
        LOG.info("gif: %s", out)
    # Consolidated: all directions side by side, one frame per step.
    max_frames = max(d["frames"] for d in cfg["directions"])
    frames = []
    for i in range(max_frames):
        canvas = Image.new("RGBA", (GIF_THUMB * len(cfg["directions"]), GIF_THUMB),
                           (27, 24, 38, 255))
        for j, direction in enumerate(cfg["directions"]):
            sheet, _ = sheets[direction["name"]]
            idx = min(i, direction["frames"] - 1)
            cell = sheet.crop((idx * direction["cell"][0], 0,
                               (idx + 1) * direction["cell"][0],
                               direction["cell"][1])).copy()
            cell.thumbnail((GIF_THUMB - 10, GIF_THUMB - 10))
            canvas.alpha_composite(cell, (j * GIF_THUMB + 5, 5))
        frames.append(canvas.convert("P", palette=Image.ADAPTIVE))
    out = out_dir / "preview-consolidated.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:],
                   duration=duration, loop=0)
    written.append(out)
    LOG.info("gif: %s", out)
    return written


def check_gif(path, expected_frames=4):
    """GIF integrity: opens, has the expected frame count, loops."""
    im = Image.open(path)
    n = 0
    try:
        while True:
            im.seek(n)
            n += 1
    except EOFError:
        pass
    return {"frames": n, "ok": n == expected_frames and im.info.get("loop", 0) == 0}


def validate_deliverables(root, name, cfg=None):
    """Overview + GIF integrity checks. Returns a list of failures."""
    root = Path(root)
    if cfg is None:
        cfg, _ = load_config(name, root)
    failures = []
    previews = root / "out" / name / "previews"
    ov = previews / "overview.png"
    if not ov.exists():
        return ["overview.png missing"]
    im = Image.open(ov)
    if im.size[0] < 2000 or im.size[1] < 500:
        failures.append(f"overview.png too small: {im.size}")
    for direction in cfg["directions"]:
        fn = f"preview-{Path(direction['file']).stem}.gif"
        p = previews / fn
        if not p.exists():
            failures.append(f"{fn} missing")
            continue
        chk = check_gif(p, direction["frames"])
        if not chk["ok"]:
            failures.append(f"{fn}: integrity failed {chk}")
    consolidated = previews / "preview-consolidated.gif"
    if not consolidated.exists():
        failures.append("preview-consolidated.gif missing")
    else:
        chk = check_gif(consolidated, max(d["frames"] for d in cfg["directions"]))
        if not chk["ok"]:
            failures.append(f"preview-consolidated.gif: integrity failed {chk}")
    return failures


def _standing_direction(cfg):
    """Direction used for the standing section: 'front' if present, else first."""
    for direction in cfg["directions"]:
        if direction["name"] == "front":
            return direction
    return cfg["directions"][0]


def general_overviews(root):
    """Library-wide overviews, built from final files only.

    ``overview-all.png``: a grid of cards (same presentation scale) plus
    one standing section (frame 1 of the front/first direction of every
    character at the same scale, feet aligned on a common baseline).
    ``overview-animations.png``: one row per character with its card,
    scene states and walk frames.

    Returns the number of characters assembled. Raises
    :class:`ValidationError` when the library is empty.
    """
    root = Path(root)
    out_dir = root / "out"
    chars = sorted(p.name for p in out_dir.iterdir()
                   if p.is_dir() and (p / "manifest.json").exists()) if out_dir.is_dir() else []
    LOG.info("general overviews: %d characters found", len(chars))
    if not chars:
        raise ValidationError("no characters in out/ -- nothing to assemble")

    # ---- overview-all: card grid + standing section
    cols = 4
    cell_w, cell_h = 500, 500
    rows = (len(chars) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * cell_w, rows * cell_h + 120), BG)
    d = ImageDraw.Draw(sheet)
    d.text((30, 30), f"Overview -- {len(chars)} characters (same presentation scale)",
           font=load_font(48), fill=GOLD)
    for idx, name in enumerate(chars):
        card_path = out_dir / name / "card.png"
        # The card filename comes from the config; fall back to card.png.
        cfg, _ = load_config(name, root)
        if "card" in cfg:
            card_path = out_dir / name / cfg["card"]["file"]
        if not card_path.exists():
            continue
        card = Image.open(card_path).convert("RGBA")
        card.thumbnail((cell_w - 20, cell_h - 80))
        x, y = (idx % cols) * cell_w + 10, 120 + (idx // cols) * cell_h + 10
        sheet.paste(card, (x, y), card)
        d.text((x, y + card.height + 5), name, font=load_font(32), fill=TXT)

    stand_rows = (len(chars) + cols - 1) // cols
    stand_h = stand_rows * 560
    stand = Image.new("RGBA", (cols * cell_w, stand_h + 100), (27, 24, 38, 255))
    ds = ImageDraw.Draw(stand)
    ds.text((30, 20), "Characters standing -- same scale (frame 1, front/first direction), "
                      "feet aligned",
            font=load_font(40), fill=GOLD)
    for idx, name in enumerate(chars):
        cfg, _ = load_config(name, root)
        direction = _standing_direction(cfg)
        sheet_path = out_dir / name / direction["file"]
        if not sheet_path.exists():
            continue
        front = Image.open(sheet_path).convert("RGBA")
        cw, ch = direction["cell"]
        cell = front.crop((0, 0, cw, ch)).resize((cw // 2, ch // 2), Image.NEAREST)
        foot = cfg.get("foot_anchor_y")
        try:
            manifest = json.loads((out_dir / name / "manifest.json").read_text(encoding="utf-8"))
            foot = int(manifest["assets"][direction["file"]].get("foot_anchor_y") or foot or ch)
        except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError):
            foot = foot if isinstance(foot, int) else ch
        row = idx // cols
        baseline = 90 + row * 560 + 400
        x = (idx % cols) * cell_w + 50
        y = baseline - int(foot * 0.5)
        stand.alpha_composite(cell, (x, y))
        ds.text((x + 100, baseline + 10), name, font=load_font(32), fill=TXT)
    combined = Image.new("RGB", (sheet.width, sheet.height + stand.height), BG)
    combined.paste(sheet, (0, 0))
    combined.paste(stand.convert("RGB"), (0, sheet.height))
    combined.save(out_dir / "overview-all.png")
    LOG.info("overview-all.png: %s (%d characters)", combined.size, len(chars))

    # ---- overview-animations: one row per character, all its elements
    row_h, label_w = 200, 260
    configs = {n: load_config(n, root)[0] for n in chars}
    max_scene = max((len(c["scene"]["states"]) if "scene" in c else 0)
                    for c in configs.values())
    max_walk = max(sum(dd["frames"] for dd in c["directions"])
                   for c in configs.values())
    total_w = label_w + 200 + max_scene * 200 + max_walk * 100
    anim = Image.new("RGB", (total_w, len(chars) * row_h + 100), BG)
    d = ImageDraw.Draw(anim)
    total_elements = 0
    for idx, name in enumerate(chars):
        cfg = configs[name]
        elements = (1 if "card" in cfg else 0) \
            + (len(cfg["scene"]["states"]) if "scene" in cfg else 0) \
            + sum(dd["frames"] for dd in cfg["directions"])
        total_elements += elements
        y = 100 + idx * row_h
        d.text((20, y + 80), name, font=load_font(30), fill=TXT)
        x = label_w
        if "card" in cfg:
            card = Image.open(out_dir / name / cfg["card"]["file"]).convert("RGBA")
            card.thumbnail((180, 180))
            anim.paste(card, (x, y + 10), card)
        x += 200
        if "scene" in cfg:
            scene = cfg["scene"]
            mesa = Image.open(out_dir / name / scene["file"]).convert("RGBA")
            for i in range(len(scene["states"])):
                cell = mesa.crop((i * scene["cell"][0], 0,
                                  (i + 1) * scene["cell"][0], scene["cell"][1]))
                cell.thumbnail((180, 180))
                anim.paste(cell, (x, y + 10), cell)
                x += 200
        for direction in cfg["directions"]:
            sheet_w = Image.open(out_dir / name / direction["file"]).convert("RGBA")
            for i in range(direction["frames"]):
                cell = sheet_w.crop((i * direction["cell"][0], 0,
                                     (i + 1) * direction["cell"][0],
                                     direction["cell"][1]))
                cell.thumbnail((90, 90))
                anim.paste(cell, (x, y + 55), cell)
                x += 100
    d.text((30, 30), f"Overview animations -- {len(chars)} characters x elements "
                     f"= {total_elements}", font=load_font(44), fill=GOLD)
    anim.save(out_dir / "overview-animations.png")
    LOG.info("overview-animations.png: %s (%d elements)", anim.size, total_elements)
    return len(chars)
