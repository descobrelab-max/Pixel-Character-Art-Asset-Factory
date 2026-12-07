"""Synthetic fixtures drawn with Pillow only: no external art, no network,
no files from any other project.

Two fixtures:

* :func:`draw_walk_sheet` -- a simple humanoid (head + torso + legs +
  arms) whose head and feet never move between frames, only the legs and
  arms swing. Feet always end at ``foot_y``; head top and height are
  constant, so the walk passes the strict stability tolerances.
* :func:`draw_scene_sheet` -- a desk scene (monitor, plant, notebook,
  keyboard, desk) with a seated character whose arms and torso lean
  change per state while the scenery is identical in every state.
"""

from PIL import Image, ImageDraw

MAGENTA = (255, 0, 255)
SKIN = (235, 190, 150)
TORSO_BLUE = (40, 80, 180)
LEGS_DARK = (30, 30, 60)
SLEEVE_DARK = (60, 40, 40)
# Pale birch desk: far in RGB from the dark sleeve (so pose changes read
# clearly in frame diffs) and deliberately NOT matching any character-like
# colour test (skin needs b < 180; gold needs b < 140; leather needs r <= 180).
WOOD = (215, 205, 180)
KEYBOARD_GRAY = (60, 60, 65)
BEZEL = (200, 200, 200)
SCREEN = (20, 20, 20)
CODE_GREEN = (40, 200, 80)
LEAF_GREEN = (40, 160, 60)
POT_GRAY = (70, 70, 70)
PAPER = (240, 230, 200)

# Leg/arm swing per frame (fractions of cell width), classic 4-frame cycle.
LEG_SWING = [-0.08, -0.03, 0.02, 0.07]
ARM_SWING = [0.0, 0.04, -0.02, 0.05]
# Torso lean per scene state (fractions of cell width).
LEAN = [-0.025, 0.0, 0.025, 0.0]


def _walk_frame(cell_w, cell_h, foot_y, phase):
    img = Image.new("RGB", (cell_w, cell_h), MAGENTA)
    d = ImageDraw.Draw(img)
    cx = cell_w // 2
    w, h = cell_w, cell_h
    # Head (identical in every frame).
    d.ellipse([cx - 0.06 * w, 0.08 * h, cx + 0.06 * w, 0.23 * h], fill=SKIN)
    # Torso (identical in every frame).
    d.rectangle([cx - 0.10 * w, 0.23 * h, cx + 0.10 * w, 0.58 * h], fill=TORSO_BLUE)
    d.rectangle([cx - 0.10 * w, 0.55 * h, cx + 0.10 * w, 0.58 * h], fill=LEGS_DARK)
    # Legs: hips fixed, feet swing; feet always end exactly at foot_y.
    # The leg line stops just above the foot rectangle on purpose: a thick
    # line's end cap extends past its endpoint by an angle-dependent
    # amount, which would make the bbox bottom (and hence the foot anchor
    # and the height) vary between frames. The flat-bottomed foot
    # rectangle is always the lowest element, so the anchor is exact.
    swing = LEG_SWING[phase % len(LEG_SWING)] * w
    leg_w = max(3, int(0.05 * w))
    for hip_x, foot_x in ((cx - 0.05 * w, cx - 0.06 * w + swing),
                          (cx + 0.05 * w, cx + 0.06 * w - swing)):
        d.line([hip_x, 0.58 * h, foot_x, foot_y - 0.03 * h], fill=LEGS_DARK, width=leg_w)
        d.rectangle([foot_x - 0.045 * w, foot_y - 0.035 * h,
                     foot_x + 0.045 * w, foot_y], fill=LEGS_DARK)
    # Arms: shoulders fixed, hands swing.
    arm_swing = ARM_SWING[phase % len(ARM_SWING)] * w
    arm_w = max(3, int(0.04 * w))
    for sh_x, hand_x in ((cx - 0.10 * w, cx - 0.14 * w + arm_swing),
                         (cx + 0.10 * w, cx + 0.14 * w - arm_swing)):
        d.line([sh_x, 0.28 * h, hand_x, 0.48 * h], fill=TORSO_BLUE, width=arm_w)
        d.ellipse([hand_x - 0.025 * w, 0.48 * h - 0.025 * w,
                   hand_x + 0.025 * w, 0.48 * h + 0.025 * w], fill=SKIN)
    return img


def draw_walk_sheet(cell_w=800, cell_h=800, frames=4, foot_y=None):
    """A walk sheet: ``frames`` cells of one humanoid mid-stride."""
    if foot_y is None:
        foot_y = int(cell_h * 0.93)
    sheet = Image.new("RGB", (cell_w * frames, cell_h), MAGENTA)
    for i in range(frames):
        sheet.paste(_walk_frame(cell_w, cell_h, foot_y, i), (i * cell_w, 0))
    return sheet


# Scene poses: hand targets per state (fractions of cell width/height).
# Order: working, thinking, alert, celebrating (cycles for other lengths).
_POSES = [
    [(0.30, 0.76), (0.54, 0.76)],   # hands down on the keyboard
    [(0.32, 0.55), (0.50, 0.34)],   # left hand to chest, right to the chin
    [(0.32, 0.44), (0.52, 0.44)],   # hands up at chest height
    [(0.18, 0.12), (0.67, 0.12)],   # arms raised high
]
# Head height per state (fractions of cell height): the character sits
# hunched while working and upright while celebrating, so the head (which
# moves against the transparent background) contributes real frame diffs.
_HEAD_CY = [0.27, 0.21, 0.17, 0.13]


def _scene_state(cell_w, cell_h, geometry, state_index):
    img = Image.new("RGB", (cell_w, cell_h), MAGENTA)
    d = ImageDraw.Draw(img)
    g = geometry
    w, h = cell_w, cell_h
    desk_y = g["desk_line_y"]
    split_y = g["zone_split_y"]
    # Desk front + desktop (warm wood).
    d.rectangle([0, desk_y, w, h], fill=WOOD)
    d.rectangle([0, split_y, w, desk_y], fill=WOOD)
    # Keyboard.
    kx0, kx1 = g["keyboard_x"]
    d.rectangle([kx0, desk_y - 60, kx1, desk_y - 10], fill=KEYBOARD_GRAY)
    for x in range(kx0 + 10, kx1 - 10, 30):
        d.rectangle([x, desk_y - 55, x + 18, desk_y - 15], fill=(90, 90, 95))
    # Monitor: bezel + dark screen with green code lines.
    mx, my = g["monitor"]
    d.rectangle([mx, my, mx + 190, my + 220], fill=BEZEL)
    d.rectangle([mx + 15, my + 15, mx + 175, my + 205], fill=SCREEN)
    for i, y in enumerate(range(my + 30, my + 190, 25)):
        d.rectangle([mx + 30, y, mx + 30 + (90 if i % 2 else 140), y + 8],
                    fill=CODE_GREEN)
    # Plant: green leaves + gray pot, inside plant_rect.
    px0, py0, px1, py1 = g["plant_rect"]
    for cx, cy, r in ((px0 + 25, py0 + 25, 22), (px0 + 55, py0 + 15, 26),
                      (px0 + 75, py0 + 35, 20)):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=LEAF_GREEN)
    d.rectangle([px0 + 25, py1 - 105, px0 + 75, py1], fill=POT_GRAY)
    # Notebook: light paper.
    nx, ny = g["notebook"]
    d.rectangle([nx, ny, nx + 180, ny + 50], fill=PAPER)
    d.rectangle([nx, ny, nx + 180, ny + 12], fill=(180, 140, 90))
    # Character (seated): head + torso + arms, lean + pose per state.
    # The head rides higher as the character straightens up (working is
    # hunched, celebrating is upright); the torso top follows the head.
    lean = LEAN[state_index % len(LEAN)] * w
    head_cx = 0.42 * w + lean
    head_cy = _HEAD_CY[state_index % len(_HEAD_CY)] * h
    head_r = 0.068 * w
    d.ellipse([head_cx - head_r, head_cy - head_r,
               head_cx + head_r, head_cy + head_r], fill=SKIN)
    d.rectangle([0.28 * w + lean, head_cy + head_r, 0.55 * w + lean, 0.72 * h],
                fill=SLEEVE_DARK)
    pose = _POSES[state_index % len(_POSES)]
    arm_w = max(3, int(0.07 * w))
    for sh_fx, (hand_fx, hand_fy) in zip((0.30, 0.52), pose):
        d.line([sh_fx * w + lean, 0.32 * h, hand_fx * w, hand_fy * h],
               fill=SLEEVE_DARK, width=arm_w)
        hr = 0.027 * w
        d.ellipse([hand_fx * w - hr, hand_fy * h - hr,
                   hand_fx * w + hr, hand_fy * h + hr], fill=SKIN)
    return img


def draw_scene_sheet(geometry, cell_w=660, cell_h=864, states=4):
    """A scene sheet: ``states`` cells of the same desk, poses differ."""
    sheet = Image.new("RGB", (cell_w * states, cell_h), MAGENTA)
    for i in range(states):
        sheet.paste(_scene_state(cell_w, cell_h, geometry, i), (i * cell_w, 0))
    return sheet


def draw_card(card_w=800, card_h=700, name="Test"):
    """A card: portrait + name only (copied through unchanged)."""
    img = Image.new("RGB", (card_w, card_h), (40, 40, 80))
    d = ImageDraw.Draw(img)
    frame = _walk_frame(200, 200, 186, 1).resize((400, 400), Image.NEAREST)
    img.paste(frame, ((card_w - 400) // 2, 20))
    d.text((card_w // 2 - 20, card_h - 90), name, fill=(255, 255, 255))
    return img


def example_geometry():
    """The schema's example scene geometry (matches the task's example)."""
    return {
        "desk_line_y": 700,
        "monitor": [430, 380],
        "monitor_stable_x": 530,
        "plant": [100, 600],
        "plant_rect": [0, 570, 100, 765],
        "notebook": [460, 650],
        "torso_x_max": 520,
        "hands_x": [100, 450],
        "keyboard_x": [110, 460],
        "zone_split_y": 600,
        "object_rects": [[0, 570, 100, 765]],
        "fixed_rects": [],
        "desk_only_rects": [],
    }


def example_config(name="test-knight"):
    """A full example config: 4 directions (left mirrors right) + card + scene."""
    return {
        "version": 1,
        "name": name,
        "display_name": "Test Knight",
        "keying": {"color": [255, 0, 255], "tolerance": [40, 120]},
        "directions": [
            {"name": "right", "file": "walk-right.png",
             "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4},
            {"name": "left", "file": "walk-left.png", "mirror_of": "right",
             "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4},
            {"name": "front", "file": "walk-front.png",
             "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4},
            {"name": "back", "file": "walk-back.png",
             "cell": [800, 800], "sheet_size": [3200, 800], "frames": 4},
        ],
        "foot_anchor_y": 744,
        "anim_duration_ms": 180,
        "walk_stability": {"head_top_spread": 2, "foot_y_spread": 1,
                           "height_spread": 2},
        "card": {"file": "card.png", "size": [800, 700]},
        "scene": {
            "profile": "desk-scene",
            "name": "desk",
            "file": "desk.png",
            "states": ["working", "thinking", "alert", "celebrating"],
            "cell": [660, 864],
            "sheet_size": [2640, 864],
            "geometry": example_geometry(),
        },
    }
