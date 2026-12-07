#!/usr/bin/env python3
"""Generate 100% synthetic test fixtures for the `minimal` example.

Draws a simple slime/blob test character with Pillow only -- no external
service, no downloaded art. Run from the repository root:

    python examples/minimal/make_fixtures.py

Outputs (all on a pure magenta #FF00FF background, the keying colour):
    examples/minimal/raw/walk-right.webp  -- 4 frames, 800x200 (cells 200x200)
    examples/minimal/raw/walk-front.webp  -- 4 frames, 800x200 (cells 200x200)
    examples/minimal/raw/card.png         -- portrait + name only, 800x700

The walk cycle is the classic 4-frame loop: step / passing / opposite
step / passing. The blob squashes a little on the passing frames and one
foot lifts on each step frame, so a validator can tell the frames apart.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

MAGENTA = (255, 0, 255)
BODY = (80, 200, 90)          # slime green
BODY_DARK = (50, 150, 65)     # slime shadow green
EYE_WHITE = (255, 255, 255)
PUPIL = (30, 30, 30)
HIGHLIGHT = (190, 240, 190)
FOOT = (30, 105, 45)       # darker green so the feet read against the base

CELL = 200          # each walk frame is 200x200
FRAMES = 4
SHEET_W = CELL * FRAMES
SHEET_H = CELL

HERE = Path(__file__).resolve().parent
RAW = HERE / "raw"


def _feet(draw, cx, ground_y, phase):
    """Two little feet. On step frames one foot is lifted and forward."""
    foot_w, foot_h = 34, 14
    if phase == 0:      # left foot forward, right foot back
        draw.ellipse([cx - 52, ground_y - 26, cx - 18, ground_y - 12], fill=FOOT)
        draw.ellipse([cx + 8, ground_y - 14, cx + 42, ground_y], fill=FOOT)
    elif phase == 2:    # right foot forward, left foot back
        draw.ellipse([cx - 42, ground_y - 14, cx - 8, ground_y], fill=FOOT)
        draw.ellipse([cx + 18, ground_y - 26, cx + 52, ground_y - 12], fill=FOOT)
    else:               # passing frames: both feet on the ground, together
        # Phase 3 is the second passing frame: same body as phase 1, but
        # the feet are planted 20 px forward, so the frame genuinely
        # differs. (A whole-body shift does NOT work: the pipeline centres
        # each frame on its content bbox, which erases a pure translation
        # -- frames 1 and 3 were pixel-identical until this fix.)
        dx = 20 if phase == 3 else 0
        draw.ellipse([cx - 44 + dx, ground_y - 14, cx - 10 + dx, ground_y], fill=FOOT)
        draw.ellipse([cx + 10 + dx, ground_y - 14, cx + 44 + dx, ground_y], fill=FOOT)


def _body(draw, cx, ground_y, squash, facing):
    """Blob body + eyes. `facing` is 'right' (profile) or 'front'."""
    body_w = 130 if squash else 120
    body_h = 88 if squash else 100
    top = ground_y - body_h
    draw.ellipse([cx - body_w // 2, top, cx + body_w // 2, ground_y], fill=BODY)
    # darker base so the blob reads as sitting on the ground
    draw.ellipse([cx - body_w // 2 + 8, ground_y - 26,
                  cx + body_w // 2 - 8, ground_y - 2], fill=BODY_DARK)
    # glossy highlight
    draw.ellipse([cx - body_w // 2 + 16, top + 10,
                  cx - body_w // 2 + 46, top + 34], fill=HIGHLIGHT)
    if facing == "right":
        # one eye, looking right
        draw.ellipse([cx + 2, top + 26, cx + 34, top + 58], fill=EYE_WHITE)
        draw.ellipse([cx + 16, top + 36, cx + 30, top + 50], fill=PUPIL)
        # tiny smile
        draw.arc([cx + 8, top + 58, cx + 44, top + 76], start=15, end=165,
                 fill=PUPIL, width=3)
    else:
        for ex in (cx - 34, cx + 6):
            draw.ellipse([ex, top + 26, ex + 28, top + 54], fill=EYE_WHITE)
            draw.ellipse([ex + 9, top + 35, ex + 21, top + 47], fill=PUPIL)
        draw.arc([cx - 16, top + 58, cx + 16, top + 74], start=15, end=165,
                 fill=PUPIL, width=3)


def draw_frame(facing, phase):
    """One 200x200 walk frame. Phase 0/2 = steps, 1/3 = passing."""
    img = Image.new("RGB", (CELL, CELL), MAGENTA)
    draw = ImageDraw.Draw(img)
    ground_y = 168
    cx = CELL // 2
    squash = phase in (1, 3)
    _body(draw, cx, ground_y, squash, facing)
    # feet after the body so they stay visible below the blob's base
    _feet(draw, cx, ground_y, phase)
    return img


def make_sheet(facing):
    sheet = Image.new("RGB", (SHEET_W, SHEET_H), MAGENTA)
    for i in range(FRAMES):
        sheet.paste(draw_frame(facing, i), (i * CELL, 0))
    return sheet


def make_card():
    """800x700 card: big slime portrait + the name 'Blob' only."""
    img = Image.new("RGB", (800, 700), MAGENTA)
    draw = ImageDraw.Draw(img)
    # portrait: reuse the front-facing body, scaled up 3x
    frame = draw_frame("front", 1).resize((600, 600), Image.NEAREST)
    img.paste(frame, (100, 0))
    try:
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 72)
    except OSError:
        font = ImageFont.load_default()
    text = "Blob"
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    draw.text(((800 - tw) / 2 - bbox[0], 600), text, font=font,
              fill=(255, 255, 255))
    return img


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    for facing in ("right", "front"):
        path = RAW / f"walk-{facing}.webp"
        make_sheet(facing).save(path, "WEBP", lossless=True)
        print(f"wrote {path} ({SHEET_W}x{SHEET_H})")
    card_path = RAW / "card.png"
    make_card().save(card_path)
    print(f"wrote {card_path} (800x700)")


if __name__ == "__main__":
    main()
