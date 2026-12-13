#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A saintly cat sits with closed eyes and a halo. Its huge shadow on the
wall tells the truth: in profile, jaws open, with a fish tail sticking
out of its mouth, above the empty fishbowl. One clue, no caption.

Pure standard library (the grader's python3.13 has no Pillow): a small
scanline rasterizer draws the flat shapes at 2x, box-downscales to
1024x1024, and writes the PNG with zlib. Deterministic, no network.
"""
import math
import os
import struct
import zlib

S = 2  # supersample factor; final image is 1024x1024
W = H = 1024 * S

WALL = (246, 227, 189)
FLOOR = (176, 92, 56)
RUG = (38, 120, 116)
RUG_EDGE = (28, 96, 94)
# The shadow, pre-blended over the wall so it reads as cast, not solid.
SHADOW = (84, 70, 96)
CAT = (240, 140, 52)
CAT_DARK = (205, 102, 34)
CREAM = (255, 240, 214)
PINK = (244, 150, 150)
INK = (64, 40, 28)
GOLD = (245, 190, 60)
GLASS = (120, 200, 210)
WATER = (170, 225, 235)


def sc(points):
    return [(x * S, y * S) for x, y in points]


def box(x0, y0, x1, y1):
    return [x0 * S, y0 * S, x1 * S, y1 * S]


class Draw:
    """Minimal PIL-shaped drawing API over an RGB bytearray."""

    def __init__(self):
        self.px = bytearray(bytes(WALL) * (W * H))

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W, int(x1))
        if x1 <= x0:
            return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0) * 3] = bytes(color) * (x1 - x0)

    def rectangle(self, b, fill):
        for y in range(int(b[1]), int(b[3])):
            self.span(y, b[0], b[2], fill)

    def _ellipse_span(self, b, y):
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        rx, ry = (b[2] - b[0]) / 2, (b[3] - b[1]) / 2
        t = (y + 0.5 - cy) / ry
        if abs(t) >= 1:
            return None
        dx = rx * math.sqrt(1 - t * t)
        return cx - dx, cx + dx

    def ellipse(self, b, fill=None, outline=None, width=1):
        if fill is not None:
            for y in range(int(b[1]), int(b[3])):
                s = self._ellipse_span(b, y)
                if s:
                    self.span(y, s[0], s[1], fill)
        if outline is not None:
            inner = [b[0] + width, b[1] + width, b[2] - width, b[3] - width]
            for y in range(int(b[1]), int(b[3])):
                outer = self._ellipse_span(b, y)
                if not outer:
                    continue
                cut = self._ellipse_span(inner, y) if inner[1] <= y < inner[3] else None
                if cut:
                    self.span(y, outer[0], cut[0], outline)
                    self.span(y, cut[1], outer[1], outline)
                else:
                    self.span(y, outer[0], outer[1], outline)

    def polygon(self, points, fill):
        ys = [p[1] for p in points]
        for y in range(int(min(ys)), int(max(ys))):
            nodes = []
            for (x0, y0), (x1, y1) in zip(points, points[1:] + points[:1]):
                if (y0 <= y + 0.5 < y1) or (y1 <= y + 0.5 < y0):
                    nodes.append(x0 + (y + 0.5 - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], fill)

    def _stamp(self, cx, cy, r, color):
        for y in range(int(cy - r), int(cy + r) + 1):
            t = (y + 0.5 - cy) / r if r else 1
            if abs(t) < 1:
                dx = r * math.sqrt(1 - t * t)
                self.span(y, cx - dx, cx + dx, color)

    def line(self, points, fill, width=1):
        r = width / 2
        for (x0, y0), (x1, y1) in zip(points, points[1:]):
            steps = max(1, int(math.hypot(x1 - x0, y1 - y0) / max(1, r / 2)))
            for i in range(steps + 1):
                self._stamp(x0 + (x1 - x0) * i / steps,
                            y0 + (y1 - y0) * i / steps, r, fill)

    def arc(self, b, start, end, fill, width=1):
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        rx, ry = (b[2] - b[0]) / 2, (b[3] - b[1]) / 2
        sweep = (end - start) % 360 or 360
        steps = max(8, int(sweep * max(rx, ry) / 180))
        for i in range(steps + 1):
            a = math.radians(start + sweep * i / steps)
            self._stamp(cx + rx * math.cos(a), cy + ry * math.sin(a),
                        width / 2, fill)

    def chord(self, b, start, end, fill):
        """Ellipse segment below the chord from start to end (the water)."""
        cy, ry = (b[1] + b[3]) / 2, (b[3] - b[1]) / 2
        y_cut = cy + ry * math.sin(math.radians(start))
        for y in range(int(y_cut), int(b[3])):
            s = self._ellipse_span(b, y)
            if s:
                self.span(y, s[0], s[1], fill)


def draw_shadow(d):
    """The confession: a giant profile shadow, fish tail in its jaws."""
    d.ellipse(box(470, 430, 850, 800), fill=SHADOW)
    d.polygon(sc([(560, 470), (760, 430), (800, 790), (540, 790)]), fill=SHADOW)
    d.line(sc([(755, 520), (755, 770)]), fill=SHADOW, width=64 * S)
    d.ellipse(box(700, 745, 825, 800), fill=SHADOW)
    d.polygon(sc([(600, 250), (615, 120), (700, 205)]), fill=SHADOW)
    d.polygon(sc([(700, 205), (790, 115), (800, 255)]), fill=SHADOW)
    d.ellipse(box(560, 175, 860, 475), fill=SHADOW)
    # Open jaws: a wedge of wall cut into the muzzle.
    d.polygon(sc([(775, 327), (905, 250), (905, 404)]), fill=WALL)
    # The fish: head already swallowed, tapered body and forked tail out.
    d.polygon(
        sc([(760, 292), (835, 268), (915, 282), (940, 327),
            (915, 372), (835, 386), (760, 362)]),
        fill=SHADOW,
    )
    d.polygon(sc([(925, 327), (1006, 232), (970, 327), (1006, 422)]), fill=SHADOW)
    # Gill and scale arcs in wall colour so it reads as a fish at a glance.
    d.arc(box(785, 278, 862, 376), start=300, end=60, fill=WALL, width=8 * S)
    d.arc(box(845, 282, 915, 372), start=300, end=60, fill=WALL, width=7 * S)
    # One raised paw tucked under the fish, caught in the act.
    d.line(sc([(700, 560), (840, 455)]), fill=SHADOW, width=58 * S)
    d.ellipse(box(805, 410, 900, 500), fill=SHADOW)


def draw_cat(d):
    """The alibi: front-facing, eyes shut, paws together, halo level."""
    # Tail wrapped neatly around the base, tip tucked in.
    d.arc(box(120, 700, 590, 945), start=20, end=175, fill=CAT_DARK, width=52 * S)
    d.ellipse(box(520, 838, 600, 905), fill=CAT_DARK)
    # Sitting body and cream belly.
    d.ellipse(box(155, 500, 540, 905), fill=CAT)
    d.ellipse(box(245, 590, 455, 890), fill=CREAM)
    # Hind paws, perfectly parallel.
    d.ellipse(box(160, 845, 300, 915), fill=CAT)
    d.ellipse(box(395, 845, 535, 915), fill=CAT)
    for x in (205, 240, 440, 475):
        d.line(sc([(x, 862), (x, 898)]), fill=CAT_DARK, width=7 * S)
    # Ears with pink inners.
    d.polygon(sc([(205, 360), (225, 205), (330, 300)]), fill=CAT)
    d.polygon(sc([(490, 360), (470, 205), (365, 300)]), fill=CAT)
    d.polygon(sc([(232, 332), (242, 245), (305, 300)]), fill=PINK)
    d.polygon(sc([(463, 332), (453, 245), (390, 300)]), fill=PINK)
    # Head.
    d.ellipse(box(165, 265, 530, 630), fill=CAT)
    for x in (300, 345, 390):
        d.line(sc([(x, 285), (x, 335)]), fill=CAT_DARK, width=13 * S)
    # Cream muzzle, with a blush that has never done anything wrong.
    d.ellipse(box(255, 455, 440, 590), fill=CREAM)
    d.ellipse(box(212, 478, 272, 512), fill=(248, 178, 160))
    d.ellipse(box(423, 478, 483, 512), fill=(248, 178, 160))
    # Closed, serene eyes.
    d.arc(box(225, 400, 315, 465), start=15, end=165, fill=INK, width=11 * S)
    d.arc(box(380, 400, 470, 465), start=15, end=165, fill=INK, width=11 * S)
    # Tiny nose and a small, blameless smile.
    d.polygon(sc([(330, 490), (365, 490), (347, 512)]), fill=PINK)
    d.arc(box(300, 495, 350, 545), start=20, end=110, fill=INK, width=8 * S)
    d.arc(box(345, 495, 395, 545), start=70, end=160, fill=INK, width=8 * S)
    # Whiskers, all accounted for.
    for y0, y1 in ((480, 465), (505, 505), (530, 545)):
        d.line(sc([(265, y0), (150, y1)]), fill=INK, width=6 * S)
        d.line(sc([(430, y0), (545, y1)]), fill=INK, width=6 * S)
    # Front paws pressed together in prayer.
    d.ellipse(box(292, 580, 352, 735), fill=CAT)
    d.ellipse(box(343, 580, 403, 735), fill=CAT)
    d.line(sc([(347, 595), (347, 720)]), fill=CAT_DARK, width=7 * S)
    # The halo, perfectly level. A little too level.
    d.ellipse(box(235, 150, 460, 215), outline=GOLD, width=17 * S)
    for sx, sy in ((205, 150), (492, 138), (455, 225)):
        d.line(sc([(sx - 16, sy), (sx + 16, sy)]), fill=GOLD, width=8 * S)
        d.line(sc([(sx, sy - 16), (sx, sy + 16)]), fill=GOLD, width=8 * S)


def draw_bowl(d):
    """The empty fishbowl: water, one bubble, no fish."""
    # Round bowl cut by its rim chord: circle centre (790, 825), r 135,
    # opening at y=745, so the body is the arc from 324 to 216 degrees.
    d.arc(box(655, 690, 925, 960), start=324, end=216, fill=GLASS, width=13 * S)
    d.chord(box(655, 690, 925, 960), start=24, end=156, fill=WATER)
    d.arc(box(655, 690, 925, 960), start=324, end=216, fill=GLASS, width=13 * S)
    d.ellipse(box(681, 725, 899, 765), outline=GLASS, width=11 * S)
    d.ellipse(box(772, 800, 800, 828), outline=GLASS, width=6 * S)
    d.arc(box(688, 775, 762, 905), start=110, end=195, fill=(255, 255, 255), width=9 * S)


def downscale(px):
    """2x2 box average from 2048x2048 to 1024x1024."""
    out = bytearray(1024 * 1024 * 3)
    row = W * 3
    for y in range(1024):
        a = (2 * y) * row
        b = a + row
        o = y * 1024 * 3
        for x in range(1024):
            i = a + x * 6
            j = b + x * 6
            out[o] = (px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2
            out[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2
            out[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2
            o += 3
    return out


def write_png(path, px):
    raw = b"".join(
        b"\x00" + bytes(px[y * 3072:(y + 1) * 3072]) for y in range(1024)
    )

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


def main():
    d = Draw()
    d.rectangle(box(0, 790, 1024, 1024), fill=FLOOR)
    d.line(sc([(0, 790), (1024, 790)]), fill=(150, 74, 44), width=8 * S)
    # A small lamp at the left edge: the reason the shadow is so big.
    d.polygon(sc([(62, 555), (143, 555), (162, 655), (43, 655)]), fill=GOLD)
    d.line(sc([(102, 655), (102, 800)]), fill=INK, width=12 * S)
    d.line(sc([(60, 800), (145, 800)]), fill=INK, width=12 * S)
    # Rug under the accused.
    d.ellipse(box(70, 800, 640, 975), fill=RUG)
    d.ellipse(box(105, 822, 605, 953), outline=RUG_EDGE, width=8 * S)

    draw_shadow(d)
    draw_bowl(d)
    draw_cat(d)

    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downscale(d.px))


if __name__ == "__main__":
    main()
