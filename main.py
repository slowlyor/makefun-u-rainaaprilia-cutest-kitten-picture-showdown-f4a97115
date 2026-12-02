#!/usr/bin/env python3
"""
Cutest Kitten Picture Showdown — a procedurally drawn kitten portrait.

Pure standard library, deterministic, no network. Renders an 800x800 PNG
with a hand-rolled PNG encoder (zlib + struct) and writes it to
/output/entry.png.

The scene: a tiny orange tabby kitten peeking out of a cozy woven basket,
paws on the rim, gazing up at a little butterfly, with a ball of yarn
beside the basket and a soft "meow!" in the corner.
"""

import math
import os
import struct
import zlib

W, H = 800, 800
SS = 2  # supersampling factor, for smooth edges
SW, SH = W * SS, H * SS

fb = [bytearray(SW * 3) for _ in range(SH)]


# ---------------------------------------------------------------- helpers
def _row_fill(y, x0, x1, rgb):
    """Fill supersampled pixels x0..x1 inclusive on row y with rgb."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, x0)
    x1 = min(SW - 1, x1)
    if x1 < x0:
        return
    fb[y][x0 * 3:(x1 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def ellipse(cx, cy, rx, ry, rgb):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0 = max(0, int(cy - ry))
    y1 = min(SH - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
        _row_fill(y, int(cx - dx), int(cx + dx), rgb)


def circle(cx, cy, r, rgb):
    ellipse(cx, cy, r, r, rgb)


def ellipse_alpha(cx, cy, rx, ry, rgb, alpha):
    """Soft translucent ellipse, blended per pixel over the background."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    y0 = max(0, int(cy - ry))
    y1 = min(SH - 1, int(cy + ry))
    inv = 1.0 - alpha
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
        xa = max(0, int(cx - dx))
        xb = min(SW - 1, int(cx + dx))
        row = fb[y]
        for x in range(xa, xb + 1):
            i = x * 3
            row[i] = int(rgb[0] * alpha + row[i] * inv)
            row[i + 1] = int(rgb[1] * alpha + row[i + 1] * inv)
            row[i + 2] = int(rgb[2] * alpha + row[i + 2] * inv)


def poly(points, rgb):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    y0 = max(0, int(min(ys)))
    y1 = min(SH - 1, int(max(ys)))
    n = len(pts)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _row_fill(y, int(xs[i]), int(xs[i + 1]), rgb)


def thick_line(x0, y0, x1, y1, rgb, width):
    steps = int(max(abs(x1 - x0), abs(y1 - y0)) * SS) + 1
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, width / 2.0, rgb)


def curve(points, rgb, width):
    """A smooth-ish curve through points, drawn as short thick segments."""
    for a, b in zip(points, points[1:]):
        thick_line(a[0], a[1], b[0], b[1], rgb, width)


# ------------------------------------------------------------- PNG output
def write_png(path):
    # Downsample 2x2 box average into the final 800x800 image.
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        for x in range(W):
            for c in range(3):
                s = 0
                for dy in range(SS):
                    row = fb[(y * SS + dy)]
                    base = (x * SS) * 3 + c
                    s += row[base] + row[base + 3]
                raw.append(s // (SS * SS))
    comp = zlib.compress(bytes(raw), 6)

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", comp)
    png += chunk(b"IEND", b"")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# --------------------------------------------------------------- background
def background():
    top = (255, 240, 216)
    bot = (255, 214, 164)
    for y in range(SH):
        t = y / (SH - 1)
        c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        fb[y][:] = bytes(c) * SW
    # Soft golden bokeh dots, floating like warm dust in sunlight.
    for (x, y, r, a) in [
        (120, 140, 46, 0.20), (690, 120, 34, 0.18), (80, 420, 28, 0.16),
        (730, 330, 52, 0.14), (240, 90, 24, 0.18), (640, 480, 26, 0.12),
    ]:
        ellipse_alpha(x, y, r, r, (255, 250, 235), a)
    # Gentle floor shadow under the basket.
    ellipse_alpha(400, 762, 300, 26, (190, 120, 60), 0.10)


# ------------------------------------------------------------------- basket
def basket():
    # Body: wide trapezoid with a rounded bottom.
    poly([(150, 632), (650, 632), (622, 770), (178, 770)], (176, 122, 69))
    ellipse(400, 766, 222, 26, (176, 122, 69))
    # Weave lines.
    for y in (668, 700, 732):
        thick_line(158 + (y - 632) * 0.18, y, 642 - (y - 632) * 0.18, y,
                   (138, 90, 46), 4)
    for x in (230, 320, 410, 500, 590):
        thick_line(x, 646, x - 8, 758, (150, 100, 52), 3)
    # Rim and dark opening the kitten peeks out of.
    ellipse(400, 636, 256, 34, (201, 143, 86))
    ellipse(400, 634, 230, 25, (96, 60, 30))


def yarn_ball():
    # A pink ball of yarn beside the basket, with a loose strand.
    curve([(168, 726), (210, 700), (260, 690), (330, 668), (380, 652)],
          (214, 110, 140), 3)
    circle(150, 726, 52, (232, 120, 150))
    curve([(112, 700), (130, 726), (150, 748), (176, 762)], (196, 90, 118), 4)
    curve([(110, 742), (140, 716), (168, 694), (192, 690)], (196, 90, 118), 4)
    curve([(128, 762), (150, 730), (172, 706), (196, 700)], (240, 150, 175), 4)


# ------------------------------------------------------------------- kitten
FUR = (245, 165, 74)
FUR_DARK = (214, 122, 40)
FUR_LIGHT = (255, 224, 176)
PINK = (245, 168, 184)
NOSE = (232, 122, 138)


def kitten():
    # Tail curling out of the basket on the right, with tabby bands.
    tail_pts = [(560, 700), (610, 690), (648, 652), (656, 600), (636, 556)]
    n = 26
    for i in range(n + 1):
        t = i / n
        seg = min(int(t * (len(tail_pts) - 1)), len(tail_pts) - 2)
        lt = t * (len(tail_pts) - 1) - seg
        x = tail_pts[seg][0] + (tail_pts[seg + 1][0] - tail_pts[seg][0]) * lt
        y = tail_pts[seg][1] + (tail_pts[seg + 1][1] - tail_pts[seg][1]) * lt
        col = FUR_LIGHT if i == n else (FUR_DARK if (i // 4) % 2 else FUR)
        circle(x, y, 24 - i * 0.35, col)
    # Chest fluff peeking over the rim.
    ellipse(400, 652, 82, 42, FUR_LIGHT)
    ellipse(400, 660, 58, 30, (255, 238, 205))

    # Ears (behind the head).
    poly([(296, 372), (268, 268), (372, 322)], FUR)
    poly([(504, 372), (532, 268), (428, 322)], FUR)
    poly([(308, 352), (292, 292), (352, 326)], PINK)
    poly([(492, 352), (508, 292), (448, 326)], PINK)

    # Head.
    circle(400, 470, 148, FUR)
    # Forehead tabby stripes.
    poly([(372, 330), (388, 330), (384, 372), (372, 372)], FUR_DARK)
    poly([(400, 326), (414, 328), (412, 370), (400, 370)], FUR_DARK)
    poly([(428, 330), (442, 332), (438, 372), (426, 372)], FUR_DARK)
    # Cheek stripes.
    poly([(262, 500), (292, 492), (296, 506), (268, 514)], FUR_DARK)
    poly([(538, 500), (508, 492), (504, 506), (532, 514)], FUR_DARK)
    # Muzzle.
    ellipse(400, 540, 62, 40, FUR_LIGHT)
    # Blush.
    ellipse_alpha(306, 512, 26, 16, (244, 140, 150), 0.45)
    ellipse_alpha(494, 512, 26, 16, (244, 140, 150), 0.45)

    # Big eyes, looking up at the butterfly.
    for cx in (338, 462):
        ellipse(cx, 452, 40, 46, (255, 252, 244))
        circle(cx + 4, 448, 31, (198, 132, 44))
        circle(cx + 8, 440, 17, (43, 27, 18))          # pupil, up-right
        circle(cx - 4, 432, 10, (255, 255, 255))       # sparkle
        circle(cx + 14, 462, 4, (255, 255, 255))       # tiny sparkle

    # Nose, mouth, whiskers.
    poly([(388, 528), (412, 528), (400, 544)], NOSE)
    thick_line(400, 544, 400, 556, (150, 90, 60), 3)
    curve([(400, 556), (388, 566), (376, 562)], (150, 90, 60), 3)
    curve([(400, 556), (412, 566), (424, 562)], (150, 90, 60), 3)
    for (x0, y0, x1, y1) in [
        (330, 528, 252, 512), (332, 544, 256, 544), (332, 558, 260, 574),
        (470, 528, 548, 512), (468, 544, 544, 544), (468, 558, 540, 574),
    ]:
        thick_line(x0, y0, x1, y1, (255, 240, 210), 2)

    # Paws resting on the rim.
    for cx in (330, 470):
        circle(cx, 628, 30, FUR)
        ellipse(cx, 640, 22, 12, FUR_LIGHT)
        thick_line(cx - 8, 622, cx - 8, 640, (214, 122, 40), 2)
        thick_line(cx + 8, 622, cx + 8, 640, (214, 122, 40), 2)


def butterfly():
    # A tiny pink butterfly the kitten is gazing at.
    bx, by = 566, 262
    poly([(bx, by), (bx - 34, by - 26), (bx - 30, by + 8)], (242, 160, 192))
    poly([(bx, by), (bx + 34, by - 26), (bx + 30, by + 8)], (242, 160, 192))
    poly([(bx, by), (bx - 26, by + 10), (bx - 6, by + 30)], (248, 190, 208))
    poly([(bx, by), (bx + 26, by + 10), (bx + 6, by + 30)], (248, 190, 208))
    thick_line(bx, by - 8, bx, by + 12, (90, 60, 50), 3)
    circle(bx - 3, by - 8, 3, (90, 60, 50))
    circle(bx + 3, by - 8, 3, (90, 60, 50))


# ---------------------------------------------------------------------- text
FONT_5X7 = {
    "m": ["10001", "11011", "10101", "10101", "10101", "10101", "10101"],
    "e": ["01110", "10001", "11110", "10000", "10001", "10001", "01110"],
    "o": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "w": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
}


def draw_text(text, x, y, scale, rgb):
    for ci, ch in enumerate(text):
        glyph = FONT_5X7.get(ch)
        if glyph is None:
            continue
        ox = x + ci * 6 * scale
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    for dy in range(scale):
                        _row_fill((y + r * scale + dy) * SS,
                                  (ox + c * scale) * SS,
                                  (ox + (c + 1) * scale - 1) * SS, rgb)


# ---------------------------------------------------------------------- main
def main():
    background()
    yarn_ball()
    basket()
    kitten()
    butterfly()
    draw_text("meow!", 636, 48, 4, (160, 106, 53))
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    size = write_png(out)
    print(f"wrote {out}: {W}x{H}, {size} bytes")


if __name__ == "__main__":
    main()
