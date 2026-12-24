#!/usr/bin/env python3
"""The cat clearly did not knock over that mug.

Pure-stdlib programmatic rasterizer: an RGB framebuffer drawn with
shapes/gradients and encoded as PNG with zlib + struct. Deterministic:
no randomness, no time, no network, no embedded image data.

Scene: a calm orange cat sits beside a freshly tipped-over teal mug,
one paw raised mid-"wasn't me", wide innocent eyes slid toward the
coffee spill. A paw-print trail leads from the spill back to the cat,
and an upside-down open book with reading glasses lies dropped beside
it -- clearly it was reading the whole time.
"""

import math
import os
import struct
import zlib

W = H = 1024
OUTPUT_DIR = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")

# Warm palette (R, G, B)
CREAM_TOP = (253, 240, 214)
CREAM_BOT = (246, 214, 168)
FLOOR_TOP = (196, 132, 82)
FLOOR_BOT = (150, 94, 54)
FLOOR_LINE = (128, 78, 44)
RUG = (214, 96, 74)
RUG_RING = (240, 178, 120)
SHADOW = (90, 52, 30)
SUN = (255, 226, 150)
CAT = (244, 141, 52)
CAT_DARK = (205, 102, 34)
CAT_SHADE = (214, 112, 40)
BELLY = (255, 236, 205)
PINK = (244, 140, 150)
NOSE = (226, 92, 104)
EYE_WHITE = (255, 255, 252)
INK = (38, 30, 28)
MUG = (24, 138, 148)
MUG_DARK = (14, 96, 108)
MUG_LIGHT = (86, 196, 200)
COFFEE = (92, 50, 26)
COFFEE_DARK = (62, 32, 16)
COFFEE_SHINE = (205, 150, 100)
BOOK_COVER = (178, 52, 58)
PAGE = (255, 248, 226)
PAGE_LINE = (170, 150, 120)
GLASS = (52, 44, 48)
WHITE = (255, 255, 255)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def set_px(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend_px(self, x, y, color, alpha):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            inv = 1.0 - alpha
            self.px[i] = int(self.px[i] * inv + color[0] * alpha)
            self.px[i + 1] = int(self.px[i + 1] * inv + color[1] * alpha)
            self.px[i + 2] = int(self.px[i + 2] * inv + color[2] * alpha)

    def hline(self, x0, x1, y, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(max(0, y0), min(H, y1 + 1)):
            self.hline(x0, x1, y, color)

    def vgradient(self, y0, y1, top, bottom):
        span = max(1, y1 - y0)
        for y in range(y0, y1 + 1):
            t = (y - y0) / span
            color = tuple(int(top[c] + (bottom[c] - top[c]) * t)
                          for c in range(3))
            self.hline(0, W - 1, y, color)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            dy = (y - cy) / ry
            if abs(dy) > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            x0, x1 = int(cx - dx), int(cx + dx)
            if alpha >= 1.0:
                self.hline(x0, x1, y, color)
            else:
                for x in range(x0, x1 + 1):
                    self.blend_px(x, y, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def ring(self, cx, cy, rx, ry, thickness, color, alpha=1.0):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            for x in range(int(cx - rx), int(cx + rx) + 1):
                d = math.sqrt(((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2)
                if abs(d - 1.0) * min(rx, ry) <= thickness / 2.0:
                    if alpha >= 1.0:
                        self.set_px(x, y, color)
                    else:
                        self.blend_px(x, y, color, alpha)

    def polygon(self, points, color, alpha=1.0):
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(points)
            for i in range(n):
                x0, y0 = points[i]
                x1, y1 = points[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                x0, x1 = int(nodes[i]), int(nodes[i + 1])
                if alpha >= 1.0:
                    self.hline(x0, x1, y, color)
                else:
                    for x in range(x0, x1 + 1):
                        self.blend_px(x, y, color, alpha)

    def thick_line(self, x0, y0, x1, y1, width, color, alpha=1.0):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0)))
        for s in range(steps + 1):
            t = s / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2.0, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 4))
        prev = None
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.thick_line(prev[0], prev[1], p[0], p[1], width,
                                color, alpha)
            prev = p


def soft_shadow(c, cx, cy, rx, ry):
    for i, a in enumerate((0.10, 0.14, 0.18)):
        shrink = 1.0 - i * 0.16
        c.ellipse(cx, cy, rx * shrink, ry * shrink, SHADOW, a)


def draw_background(c):
    c.vgradient(0, 650, CREAM_TOP, CREAM_BOT)
    c.vgradient(651, H - 1, FLOOR_TOP, FLOOR_BOT)
    # Soft diagonal sunlight wash on the wall, upper left.
    c.polygon([(0, 0), (520, 0), (300, 650), (0, 650)], SUN, 0.16)
    # Baseboard + floor plank lines
    c.rect(0, 632, W - 1, 652, (232, 190, 140))
    c.rect(0, 652, W - 1, 660, (160, 104, 62))
    for y in (730, 820, 915):
        c.rect(0, y, W - 1, y + 5, FLOOR_LINE)
    for x, y0 in ((180, 652), (560, 730), (860, 652), (330, 820),
                  (720, 915), (90, 915)):
        c.rect(x, y0, x + 5, y0 + 88, FLOOR_LINE)
    # Rug under the scene
    c.ellipse(512, 845, 470, 150, RUG)
    c.ellipse(512, 845, 420, 126, RUG_RING)
    c.ellipse(512, 845, 372, 104, RUG)
    # Simple framed picture on the wall (warm accent, no text)
    c.rect(742, 92, 940, 268, (150, 94, 54))
    c.rect(758, 108, 924, 252, (255, 244, 214))
    c.circle(858, 158, 34, (250, 190, 80))
    c.polygon([(758, 252), (830, 180), (884, 226), (924, 196),
               (924, 252)], (120, 168, 110))


def draw_book_and_glasses(c):
    """Foreground gag: open book dropped upside down beside the cat,
    reading glasses on top -- it was reading the whole time."""
    soft_shadow(c, 160, 992, 165, 24)
    # Cover peeking around two pages, spine along the top edge so the
    # book reads as upside down; page lines slope the wrong way.
    # Sized/placed so the cat's left floor paw still shows beside it.
    c.polygon([(16, 902), (160, 868), (304, 902), (290, 994),
               (160, 966), (30, 994)], BOOK_COVER)
    c.polygon([(34, 908), (153, 880), (153, 956), (46, 978)], PAGE)
    c.polygon([(167, 880), (286, 908), (274, 978), (167, 956)], PAGE)
    c.thick_line(160, 876, 160, 958, 5, PAGE_LINE)
    for i in range(5):
        y = 906 + i * 15
        c.thick_line(54, y + 8, 138, y - 4, 4, PAGE_LINE)
        c.thick_line(182, y - 4, 266, y + 8, 4, PAGE_LINE)
    # Reading glasses resting on the pages, one lens catching light.
    c.ring(108, 940, 40, 32, 8, GLASS)
    c.ring(212, 940, 40, 32, 8, GLASS)
    c.thick_line(148, 932, 172, 932, 8, GLASS)
    c.thick_line(68, 932, 36, 904, 7, GLASS)
    c.thick_line(252, 932, 286, 906, 7, GLASS)
    c.ellipse(94, 927, 15, 9, WHITE, 0.4)
    c.ellipse(199, 927, 11, 7, WHITE, 0.3)


def draw_spill_and_prints(c):
    # Coffee pool spilling from the mug mouth toward the cat.
    soft_shadow(c, 720, 872, 250, 46)
    blobs = [(800, 838, 150, 52), (690, 862, 150, 48), (580, 884, 110, 38),
             (505, 900, 66, 26), (858, 884, 92, 34), (640, 822, 84, 30)]
    for cx, cy, rx, ry in blobs:
        c.ellipse(cx, cy, rx, ry, COFFEE)
    for cx, cy, r in ((452, 916, 13), (486, 938, 9), (900, 928, 11),
                      (928, 892, 7), (420, 890, 7)):
        c.circle(cx, cy, r, COFFEE)
    # Paw-print trail in the open, leading away from the spill's front
    # edge back toward the cat's front paws.
    prints = [(668, 928, 1.0), (602, 956, 0.95), (668, 982, 0.9),
              (540, 986, 0.88)]
    for cx, cy, s in prints:
        c.ellipse(cx, cy, 17 * s, 13 * s, COFFEE_DARK, 0.9)
        for dx, dy in ((-18, -14), (-6, -20), (7, -20), (19, -13)):
            c.ellipse(cx + dx * s, cy + dy * s, 6.5 * s, 8.5 * s,
                      COFFEE_DARK, 0.9)


def draw_mug(c):
    # Tipped-over mug on its side, mouth facing lower-left toward spill.
    # Handle first (behind body), a fat arc on the right.
    c.arc(918, 742, 58, 74, -1.25, 1.25, 30, MUG_DARK)
    c.arc(918, 742, 58, 74, -1.25, 1.25, 18, MUG)
    # Body: tapered cylinder lying down (top rim left, base right).
    c.polygon([(742, 640), (902, 664), (902, 824), (742, 852)], MUG)
    c.polygon([(742, 640), (902, 664), (902, 716), (742, 700)], MUG_LIGHT)
    c.polygon([(742, 800), (902, 778), (902, 824), (742, 852)], MUG_DARK)
    # Flat base cap on the right (bright face, not a second opening).
    c.ellipse(902, 744, 24, 80, MUG_DARK)
    c.ellipse(902, 744, 16, 66, MUG_LIGHT)
    # Mouth rim + dark coffee still inside, tilted ellipse.
    c.ellipse(742, 746, 44, 108, MUG_LIGHT)
    c.ellipse(742, 746, 34, 94, WHITE)
    c.ellipse(746, 752, 27, 82, COFFEE_DARK)
    c.ellipse(738, 700, 12, 30, COFFEE_SHINE, 0.7)
    # Coffee dribble from mouth into the pool.
    c.polygon([(716, 820), (752, 812), (742, 866), (706, 858)], COFFEE)
    # Polka dots on the mug body for instant "mug" readability.
    for cx, cy in ((812, 724), (858, 762), (800, 786)):
        c.circle(cx, cy, 13, WHITE, 0.9)
    # Glossy streaks on the pool in front of the mug.
    for cx, cy, rx, ry in [(770, 886, 74, 11), (636, 874, 48, 9),
                            (556, 896, 28, 7), (856, 904, 36, 8)]:
        c.ellipse(cx, cy, rx, ry, COFFEE_SHINE, 0.3)
    # Faint steam curls rising from the mug mouth / fresh spill.
    for sx, phase in ((716, 0.0), (792, 1.6)):
        prev = None
        for i in range(25):
            t = i / 24.0
            p = (sx + 15 * math.sin(phase + t * 5.2), 634 - 78 * t)
            if prev is not None:
                c.thick_line(prev[0], prev[1], p[0], p[1], 7,
                             (255, 252, 244), 0.34 * (1.0 - t * 0.6))
            prev = p


def draw_tail(c):
    """Tail curled around the front of the sitting cat, cream tip up."""
    pts = []
    for i in range(49):
        a = 2.95 + (0.30 - 2.95) * i / 48.0  # through the bottom
        pts.append((400 + 252 * math.cos(a), 842 + 106 * math.sin(a)))
    # Dark underlay gives the curl an outline against body and rug.
    for i in range(len(pts) - 1):
        c.thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                     58, CAT_DARK)
    for i in range(len(pts) - 1):
        c.thick_line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                     46, CAT)
    # Tabby stripes drawn across the tail, perpendicular to its path.
    for i in range(7, 44, 7):
        x, y = pts[i]
        x2, y2 = pts[i + 2]
        dx, dy = x2 - x, y2 - y
        norm = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / norm, dx / norm
        c.thick_line(x - nx * 20, y - ny * 20, x + nx * 20, y + ny * 20,
                     13, CAT_DARK, 0.75)
    # Cream tip as the last stretch of the tail itself, flicking up
    # at the right end near the spill.
    tip = pts[-1]
    c.thick_line(tip[0] - 6, tip[1] + 4, tip[0] + 12, tip[1] - 26,
                 48, CAT_DARK)
    c.thick_line(tip[0] - 6, tip[1] + 4, tip[0] + 12, tip[1] - 26,
                 36, BELLY)


def draw_cat(c):
    soft_shadow(c, 390, 918, 270, 52)

    # Sitting body: big pear shape + cream belly.
    c.ellipse(390, 690, 205, 245, CAT)
    # Faint flank shading just inside the silhouette.
    c.arc(390, 690, 190, 230, -0.7, 0.8, 20, CAT_SHADE, 0.35)
    c.arc(390, 690, 190, 230, math.pi - 0.8, math.pi + 0.7, 20,
          CAT_SHADE, 0.28)
    c.ellipse(390, 735, 128, 178, BELLY)
    # Haunches.
    c.ellipse(218, 838, 92, 84, CAT)
    c.ellipse(562, 838, 92, 84, CAT)
    # Body stripes: short diagonal slashes on the left flank (the
    # right flank is covered by the raised arm).
    for sx, sy in ((228, 632), (218, 700), (222, 762)):
        c.thick_line(sx - 8, sy - 26, sx + 22, sy + 20, 13, CAT_DARK, 0.6)
    # Front legs.
    c.thick_line(322, 780, 318, 908, 62, CAT)
    c.thick_line(458, 780, 462, 908, 62, CAT)

    # Tail curled in front, then floor paws resting over it.
    draw_tail(c)
    c.ellipse(318, 918, 52, 30, BELLY)
    c.ellipse(462, 918, 52, 30, BELLY)
    for px in (318, 462):
        for dx in (-20, 0, 20):
            c.thick_line(px + dx, 902, px + dx, 924, 5, CAT_DARK, 0.7)

    # Raised right paw, mid "wasn't me": arm up beside the head.
    c.thick_line(548, 640, 612, 512, 66, CAT)
    c.ellipse(622, 478, 56, 64, CAT)
    c.ellipse(622, 492, 37, 43, BELLY)
    for dx, dy in ((-32, -46), (-11, -58), (12, -58), (34, -44)):
        c.circle(622 + dx, 478 + dy, 16, CAT)
        c.circle(622 + dx, 478 + dy, 9, PINK)
    c.ellipse(622, 498, 21, 17, PINK)
    # The only evidence: a coffee smudge on the raised paw.
    c.ellipse(640, 516, 15, 9, COFFEE, 0.85)
    c.circle(654, 502, 6, COFFEE, 0.85)

    # Ears with pink inners.
    c.polygon([(252, 300), (272, 138), (392, 228)], CAT)
    c.polygon([(528, 300), (508, 138), (388, 228)], CAT)
    c.polygon([(282, 272), (292, 182), (362, 232)], PINK)
    c.polygon([(498, 272), (488, 182), (418, 232)], PINK)

    # Head.
    c.ellipse(390, 392, 192, 172, CAT)
    c.ellipse(390, 478, 118, 82, BELLY)  # muzzle / chin cream
    # Forehead tabby stripes (kept clear of the brows).
    for dx in (-64, 0, 64):
        c.thick_line(390 + dx, 234, 390 + dx, 284, 15, CAT_DARK, 0.75)
    # Cheek stripes.
    for sx, flip in ((232, 1), (548, -1)):
        c.thick_line(sx, 420, sx + 52 * flip, 436, 12, CAT_DARK, 0.6)
        c.thick_line(sx, 466, sx + 48 * flip, 474, 12, CAT_DARK, 0.6)

    # Deadpan wide innocent eyes, pupils slid toward the mug (right),
    # flat upper lids for the deadpan half of the expression.
    for ex in (318, 462):
        c.ellipse(ex, 392, 47, 58, EYE_WHITE)
        c.ring(ex, 392, 47, 58, 6, CAT_DARK)
        c.circle(ex + 17, 400, 21, INK)
        c.circle(ex + 24, 392, 7, WHITE)
        c.arc(ex, 386, 47, 56, math.pi * 1.18, math.pi * 1.82, 11, CAT)
        c.arc(ex, 388, 47, 56, math.pi * 1.2, math.pi * 1.8, 5, CAT_DARK)
    # Raised innocent brows.
    c.arc(318, 326, 42, 24, math.pi * 1.14, math.pi * 1.86, 10, CAT_DARK)
    c.arc(462, 326, 42, 24, math.pi * 1.14, math.pi * 1.86, 10, CAT_DARK)

    # Nose + tiny flat "who, me?" mouth.
    c.polygon([(372, 462), (408, 462), (390, 484)], NOSE)
    c.arc(374, 488, 17, 11, 0.2, math.pi * 0.9, 6, INK)
    c.arc(406, 488, 17, 11, math.pi * 0.1, math.pi * 0.8, 6, INK)
    # Whiskers (right set stops short of the raised paw).
    for dy, tilt in ((-16, -26), (2, 0), (20, 26)):
        c.thick_line(292, 468 + dy, 164, 468 + dy + tilt, 5, WHITE, 0.9)
    for dy, tilt in ((-16, -22), (2, 0), (20, 22)):
        c.thick_line(488, 468 + dy, 580, 468 + dy + tilt, 5, WHITE, 0.9)


def render():
    c = Canvas()
    draw_background(c)
    draw_spill_and_prints(c)
    draw_mug(c)
    draw_cat(c)
    draw_book_and_glasses(c)  # foreground gag prop, beside the cat
    return c


def encode_png(c):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += c.px[y * stride:(y + 1) * stride]

    def chunk(kind, data):
        body = kind + data
        return (struct.pack(">I", len(data)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    data = encode_png(render())
    with open(os.path.join(OUTPUT_DIR, "entry.png"), "wb") as f:
        f.write(data)


if __name__ == "__main__":
    main()
