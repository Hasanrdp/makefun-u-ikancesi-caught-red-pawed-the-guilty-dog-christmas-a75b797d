#!/usr/bin/env python3
"""Caught Red-Pawed: a guilty dog beside the ruined Christmas dinner.

Stdlib-only poster renderer: flat shapes are rasterised at 2x and box-
downsampled to a 1024x1024 PNG written to /output/entry.png.
"""
import hashlib
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for smooth edges


def rgb(hexstr):
    return bytes.fromhex(hexstr)


# Palette: deep-green room, warm wood, cream cloth, cranberry red accents.
WALL = rgb("1e4d43")
WALL_D = rgb("173e35")
FLOOR = rgb("7a4a2b")
FLOOR_D = rgb("5e3820")
RUG = rgb("9e2b2e")
RUG_D = rgb("7e2126")
CREAM = rgb("fff3dc")
CLOTH_SH = rgb("ecd9b8")
WOOD = rgb("8a5a33")
WOOD_D = rgb("65401f")
INK = rgb("2b1c14")
DOG = rgb("e8a94e")
DOG_D = rgb("c9822e")
EAR = rgb("8a5427")
MUZZLE = rgb("fff0d6")
PINK = rgb("e88a9a")
RED = rgb("c1273f")
RED_D = rgb("8f1d2f")
GRAVY = rgb("7a3e1e")
GRAVY_L = rgb("9a5a2e")
BONE = rgb("f7e8c8")
SILVER = rgb("c9d2d8")
SILVER_D = rgb("93a3ad")
GREEN = rgb("2e7d4f")
GREEN_D = rgb("1f5c39")
GOLD = rgb("f2c14e")
ORANGE = rgb("e87e2e")
NIGHT = rgb("20365e")
WHITE = rgb("ffffff")


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.buf[i:i + (x1 - x0 + 1) * 3] = col * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, col)

    def poly(self, pts, col):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if y1 == y2:
                    continue
                if min(y1, y2) <= y < max(y1, y2):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], col)

    def ellipse(self, cx, cy, rx, ry, col):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) >= 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def line(self, p1, p2, width, col):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy) or 1
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                   (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], col)
        self.circle(p1[0], p1[1], width / 2, col)
        self.circle(p2[0], p2[1], width / 2, col)

    def stroke(self, pts, width, col, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a, b, width, col)

    def arc(self, cx, cy, rx, ry, a0, a1, width, col):
        steps = max(8, int(abs(a1 - a0) / 6))
        pts = [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / steps)),
                cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / steps)))
               for i in range(steps + 1)]
        self.stroke(pts, width, col)

    def rellipse(self, cx, cy, rx, ry, deg, col, outline=None, ow=5):
        a = math.radians(deg)
        pts = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            x, y = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + x * math.cos(a) - y * math.sin(a),
                        cy + x * math.sin(a) + y * math.cos(a)))
        self.poly(pts, col)
        if outline:
            self.stroke(pts, ow, outline, close=True)
        return pts

    def blob(self, cx, cy, rx, ry, col, outline=None, ow=5):
        self.ellipse(cx, cy, rx, ry, col)
        if outline:
            self.arc(cx, cy, rx, ry, 0, 360, ow, outline)


# Tiny stroke font (unit box 4 wide, 6 tall) for the caption only.
GLYPHS = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.8, 4), (3.2, 4)]],
    "C": [[(4, 1), (2.5, 0), (1, 0.7), (0, 2), (0, 4), (1, 5.3), (2.5, 6), (4, 5)]],
    "D": [[(0, 0), (0, 6)], [(0, 0), (2.5, 0.5), (4, 2), (4, 4), (2.5, 5.5), (0, 6)]],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3, 3)]],
    "G": [[(4, 1), (2.5, 0), (1, 0.7), (0, 2), (0, 4), (1, 5.3), (2.5, 6), (4, 5), (4, 3.2), (2.4, 3.2)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(2, 0), (2, 6)], [(0.7, 0), (3.3, 0)], [(0.7, 6), (3.3, 6)]],
    "J": [[(4, 0), (4, 4.5), (3, 6), (1, 6), (0, 4.8)]],
    "K": [[(0, 0), (0, 6)], [(4, 0), (0.4, 3.2)], [(1.2, 2.6), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [[(2, 0), (3.6, 0.8), (4, 3), (3.6, 5.2), (2, 6), (0.4, 5.2), (0, 3), (0.4, 0.8), (2, 0)]],
    "S": [[(4, 1), (2.5, 0), (0.8, 0.8), (0.5, 2.2), (2, 3), (3.6, 3.8), (3.5, 5.2), (2, 6), (0, 5)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 4.5), (1, 6), (3, 6), (4, 4.5), (4, 0)]],
    "W": [[(0, 0), (0.8, 6), (2, 2.5), (3.2, 6), (4, 0)]],
    " ": [],
}


def draw_text(c, text, cx, cy, height, col):
    advance = height * 0.70
    total = advance * len(text) - height * 0.14
    x = cx - total / 2
    sx, sy = height * 0.14, height / 6
    for ch in text:
        if ch == ".":
            c.circle(x + 2 * sx, cy + height / 2 - 3, height * 0.09, col)
        for stroke in GLYPHS.get(ch, []):
            pts = [(x + gx * sx, cy - height / 2 + gy * sy) for gx, gy in stroke]
            c.stroke(pts, height * 0.16, col)
        x += advance


def paw_print(c, cx, cy, s, col, deg=0):
    a = math.radians(deg)
    def rot(dx, dy):
        return (cx + dx * math.cos(a) - dy * math.sin(a),
                cy + dx * math.sin(a) + dy * math.cos(a))
    x, y = rot(0, 6 * s)
    c.rellipse(x, y, 13 * s, 10 * s, deg, col)
    for dx, dy in [(-15, -6), (-5, -12), (6, -12), (15, -6)]:
        x, y = rot(dx * s, dy * s)
        c.rellipse(x, y, 5.5 * s, 7.5 * s, deg + dx, col)


def splat(c, cx, cy, r, col):
    for dx, dy, rr in [(0, 0, 1.0), (-0.9, 0.3, 0.45), (0.9, 0.2, 0.5),
                       (0.3, -0.8, 0.4), (-0.4, 0.8, 0.35), (1.5, 0.7, 0.22),
                       (-1.6, -0.4, 0.2)]:
        c.circle(cx + dx * r, cy + dy * r, rr * r, col)


def sparkle(c, cx, cy, r, col):
    c.poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
            (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
            (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
            (cx - r * 0.22, cy - r * 0.22)], col)


def draw(c):
    s = SS
    # --- room -------------------------------------------------------------
    c.rect(0, 0, W * s, 660 * s, WALL)
    for x in range(0, W, 128):  # wall panelling
        c.rect(x * s, 0, (x + 6) * s, 660 * s, WALL_D)
    c.rect(0, 648 * s, W * s, 664 * s, CREAM)          # baseboard
    c.rect(0, 664 * s, W * s, H * s, FLOOR)
    for i in range(7):                                  # floor boards
        y = (692 + i * 52) * s
        c.line((0, y), (W * s, y - 30 * s), 4 * s, FLOOR_D)
    c.ellipse(500 * s, 905 * s, 470 * s, 105 * s, RUG_D)   # rug
    c.ellipse(500 * s, 900 * s, 455 * s, 98 * s, RUG)
    c.arc(500 * s, 900 * s, 420 * s, 84 * s, 0, 360, 5 * s, CREAM)

    # garland swags with lights across the top
    for gx in (170, 512, 854):
        c.arc(gx * s, -120 * s, 210 * s, 235 * s, 25, 155, 26 * s, GREEN_D)
        c.arc(gx * s, -120 * s, 210 * s, 235 * s, 25, 155, 15 * s, GREEN)
        for i, ang in enumerate(range(35, 150, 14)):
            lx = gx + 210 * math.cos(math.radians(ang))
            ly = -120 + 235 * math.sin(math.radians(ang))
            c.circle(lx * s, (ly + 14) * s, 10 * s, [GOLD, RED, rgb("7fd4c1")][i % 3])
            c.circle((lx - 3) * s, (ly + 10) * s, 3.5 * s, WHITE)

    # wreath on the wall, bow knocked crooked
    c.arc(300 * s, 250 * s, 82 * s, 82 * s, 0, 360, 40 * s, GREEN_D)
    c.arc(300 * s, 250 * s, 82 * s, 82 * s, 0, 360, 26 * s, GREEN)
    for ang in range(0, 360, 30):
        c.circle((300 + 82 * math.cos(math.radians(ang))) * s,
                 (250 + 82 * math.sin(math.radians(ang))) * s, 8 * s, RED)
    c.poly([(300 * s, 338 * s), (258 * s, 312 * s), (262 * s, 356 * s)], RED)
    c.poly([(300 * s, 338 * s), (344 * s, 366 * s), (336 * s, 322 * s)], RED_D)
    c.circle(300 * s, 338 * s, 12 * s, RED_D)

    # --- ruined table (left) ---------------------------------------------
    c.ellipse(360 * s, 800 * s, 330 * s, 52 * s, FLOOR_D)      # shadow
    # table legs + dragged cloth
    c.rect(120 * s, 620 * s, 148 * s, 800 * s, WOOD_D)
    c.rect(586 * s, 590 * s, 614 * s, 782 * s, WOOD_D)
    cloth = [(56, 566), (596, 492), (664, 584), (648, 716), (566, 684),
             (478, 722), (392, 690), (300, 726), (212, 694), (120, 720),
             (92, 640)]
    c.poly([(x * s, y * s) for x, y in cloth], CREAM)
    c.stroke([(x * s, y * s) for x, y in cloth], 6 * s, INK, close=True)
    c.poly([(56 * s, 566 * s), (596 * s, 492 * s), (664 * s, 584 * s),
            (140 * s, 664 * s)], CLOTH_SH)                       # table top
    c.stroke([(70 * s, 600 * s), (620 * s, 530 * s)], 10 * s, RED)  # cloth stripe, dragged askew
    splat(c, 520 * s, 600 * s, 26 * s, RED)                      # cranberry on cloth
    splat(c, 180 * s, 640 * s, 18 * s, RED)

    # platter with the turkey skeleton
    c.ellipse(330 * s, 562 * s, 205 * s, 58 * s, SILVER_D)
    c.ellipse(330 * s, 554 * s, 205 * s, 58 * s, SILVER)
    c.ellipse(330 * s, 554 * s, 168 * s, 44 * s, rgb("dde6ec"))
    c.blob(330 * s, 548 * s, 104 * s, 28 * s, rgb("a8642f"))     # last scraps of meat
    for i in range(6):                                           # ribs along the spine
        cx = 252 + i * 31
        ry = 66 - abs(i - 2.5) * 9
        c.arc(cx * s, 552 * s, 27 * s, ry * s, 180, 360, 11 * s, INK)
        c.arc(cx * s, 552 * s, 27 * s, ry * s, 180, 360, 7 * s, BONE)
    c.line((218 * s, 552 * s), (442 * s, 552 * s), 15 * s, INK)   # spine
    c.line((218 * s, 552 * s), (442 * s, 552 * s), 9 * s, BONE)
    for dx, dy in [(-142, -84), (142, -84)]:                     # drumstick bones up
        c.line(((330 + dx * 0.5) * s, 540 * s), ((330 + dx) * s, (552 + dy) * s), 21 * s, INK)
        c.line(((330 + dx * 0.5) * s, 540 * s), ((330 + dx) * s, (552 + dy) * s), 14 * s, BONE)
        c.blob((330 + dx - 12) * s, (552 + dy) * s, 19 * s, 19 * s, BONE, INK, 5 * s)
        c.blob((330 + dx + 13) * s, (552 + dy + 5) * s, 17 * s, 17 * s, BONE, INK, 5 * s)
    # overturned gravy boat + puddle running off the cloth
    c.rellipse(540 * s, 596 * s, 52 * s, 30 * s, 38, SILVER, INK, 5 * s)
    c.ellipse(540 * s, 584 * s, 30 * s, 13 * s, GRAVY)
    c.poly([(596 * s, 556 * s), (656 * s, 600 * s), (640 * s, 700 * s),
            (596 * s, 664 * s)], GRAVY)
    c.ellipse(618 * s, 712 * s, 74 * s, 26 * s, GRAVY)
    c.ellipse(600 * s, 704 * s, 40 * s, 14 * s, GRAVY_L)
    # scattered peas, carrots, broken plate, fallen candle, cracker
    for px, py in [(150, 596), (196, 622), (470, 574), (512, 636), (250, 660),
                   (420, 668), (120, 700), (300, 742), (452, 756)]:
        c.circle(px * s, py * s, 11 * s, GREEN)
        c.circle((px - 3) * s, (py - 3) * s, 3.5 * s, rgb("8fd49a"))
    for px, py, a in [(226, 588, 30), (486, 612, -24), (356, 700, 64)]:
        c.rellipse(px * s, py * s, 26 * s, 11 * s, a, ORANGE, INK, 4 * s)
    # cracked plate flat on the floor, red rim, crack zigzag
    c.blob(196 * s, 796 * s, 84 * s, 30 * s, WHITE, INK, 6 * s)
    c.arc(196 * s, 796 * s, 66 * s, 21 * s, 0, 360, 6 * s, RED)
    c.stroke([(140 * s, 788 * s), (182 * s, 800 * s), (214 * s, 786 * s),
              (252 * s, 798 * s)], 5 * s, INK)
    # gravy paw-print trail: table -> dog (the evidence), cream-rimmed
    # so the prints read against the red rug, clear of the tail
    for px, py, a in [(402, 764, 64), (356, 884, 92), (428, 912, 68)]:
        paw_print(c, px * s, py * s, 1.3 * s, CREAM, a)
        paw_print(c, px * s, py * s, 1.12 * s, GRAVY, a)

    # --- the dog (right, foreground) --------------------------------------
    c.ellipse(756 * s, 892 * s, 215 * s, 44 * s, RUG_D)          # shadow
    # drumstick hidden behind his back, peeking out on the left
    c.line((540 * s, 716 * s), (462 * s, 664 * s), 25 * s, INK)
    c.line((540 * s, 716 * s), (462 * s, 664 * s), 17 * s, BONE)
    c.blob(454 * s, 656 * s, 20 * s, 20 * s, BONE, INK, 5 * s)
    c.blob(478 * s, 646 * s, 18 * s, 18 * s, BONE, INK, 5 * s)
    c.rellipse(502 * s, 748 * s, 68 * s, 50 * s, -28, rgb("a8642f"), INK, 6 * s)
    c.rellipse(484 * s, 732 * s, 34 * s, 20 * s, -28, rgb("c07f3e"))
    # tail thumping, gravy on the tip
    c.arc(566 * s, 812 * s, 96 * s, 62 * s, 96, 232, 44 * s, DOG_D)
    c.circle(492 * s, 772 * s, 27 * s, DOG)
    splat(c, 486 * s, 762 * s, 13 * s, GRAVY)
    # body + haunches
    c.blob(756 * s, 706 * s, 188 * s, 198 * s, DOG, INK, 7 * s)
    c.rellipse(612 * s, 822 * s, 74 * s, 58 * s, 24, DOG, INK, 6 * s)
    c.rellipse(902 * s, 822 * s, 74 * s, 58 * s, -24, DOG, INK, 6 * s)
    c.ellipse(756 * s, 742 * s, 112 * s, 138 * s, MUZZLE)        # belly
    # front legs + paws (one cranberry-red)
    c.rellipse(682 * s, 812 * s, 40 * s, 84 * s, 6, DOG, INK, 6 * s)
    c.rellipse(832 * s, 812 * s, 40 * s, 84 * s, -6, DOG, INK, 6 * s)
    c.blob(676 * s, 892 * s, 56 * s, 30 * s, MUZZLE, INK, 6 * s)
    c.blob(840 * s, 892 * s, 56 * s, 30 * s, MUZZLE, INK, 6 * s)
    for px in (652, 676, 700, 816, 840, 864):
        c.line((px * s, 876 * s), (px * s, 896 * s), 5 * s, INK)
    splat(c, 664 * s, 884 * s, 17 * s, RED)                      # red paw, floor edition

    # napkin bib he tucked in himself, gravy-stained, fork still in it
    bib = [(664, 566), (848, 566), (822, 742), (756, 776), (690, 742)]
    c.poly([(x * s, y * s) for x, y in bib], WHITE)
    c.stroke([(x * s, y * s) for x, y in bib], 6 * s, INK, close=True)
    c.stroke([(678 * s, 592 * s), (834 * s, 592 * s)], 9 * s, RED)
    splat(c, 724 * s, 668 * s, 20 * s, GRAVY)
    splat(c, 792 * s, 716 * s, 14 * s, RED)
    c.line((800 * s, 616 * s), (776 * s, 700 * s), 11 * s, SILVER_D)   # fork handle
    for i in range(3):
        c.line(((788 + i * 13) * s, 592 * s), ((796 + i * 12) * s, 622 * s), 7 * s, SILVER_D)

    # head
    c.rellipse(596 * s, 430 * s, 62 * s, 128 * s, 18, EAR, INK, 6 * s)   # left ear down
    c.rellipse(916 * s, 402 * s, 58 * s, 112 * s, -34, EAR, INK, 6 * s)  # right ear flipped
    c.rellipse(930 * s, 378 * s, 34 * s, 74 * s, -34, PINK)
    c.blob(756 * s, 414 * s, 168 * s, 158 * s, DOG, INK, 7 * s)
    c.ellipse(756 * s, 332 * s, 120 * s, 62 * s, rgb("f4bc72"))  # forehead light
    # paper crown, tilted, from a cracker he also opened
    crown = [(648, 292), (662, 206), (712, 262), (756, 192), (800, 262),
             (852, 212), (862, 300), (756, 326)]
    c.poly([(x * s, y * s) for x, y in crown], GOLD)
    c.stroke([(x * s, y * s) for x, y in crown], 6 * s, INK, close=True)
    for px, py in [(700, 286), (756, 296), (814, 288)]:
        c.circle(px * s, py * s, 11 * s, RED)
    # eyes: huge, pupils slid far away from the table
    for ex in (682, 828):
        c.blob(ex * s, 404 * s, 42 * s, 48 * s, WHITE, INK, 6 * s)
        c.circle((ex - 20) * s, 392 * s, 17 * s, INK)
        c.circle((ex - 26) * s, 384 * s, 6 * s, WHITE)
    c.arc(682 * s, 348 * s, 46 * s, 26 * s, 196, 330, 11 * s, INK)   # brow up
    c.arc(828 * s, 356 * s, 46 * s, 26 * s, 210, 344, 11 * s, INK)   # brow higher
    # muzzle, gravy moustache, wavy innocent mouth, rosemary in teeth
    c.blob(756 * s, 502 * s, 104 * s, 72 * s, MUZZLE, INK, 6 * s)
    c.rellipse(756 * s, 466 * s, 42 * s, 30 * s, 0, INK)
    c.circle(740 * s, 456 * s, 11 * s, rgb("6b4a3f"))
    c.arc(712 * s, 500 * s, 44 * s, 26 * s, 18, 128, 17 * s, GRAVY)  # gravy moustache
    c.arc(800 * s, 500 * s, 44 * s, 26 * s, 52, 162, 17 * s, GRAVY)
    mouth = [(700 + i * 14, 540 + (10 if i % 2 else -4)) for i in range(9)]
    c.stroke([(x * s, y * s) for x, y in mouth], 8 * s, INK)
    c.line((812 * s, 536 * s), (866 * s, 566 * s), 7 * s, GREEN_D)   # rosemary sprig
    for i in range(5):
        bx, by = 824 + i * 10, 542 + i * 6
        c.line((bx * s, by * s), ((bx + 4) * s, (by - 20) * s), 5 * s, GREEN)
        c.line((bx * s, by * s), ((bx + 16) * s, (by + 12) * s), 5 * s, GREEN)
    splat(c, 636 * s, 486 * s, 15 * s, RED)                      # cranberry on cheek
    c.circle(640 * s, 560 * s, 9 * s, GRAVY)                     # drip on chin

    # raised paw, palm out: "stop" -- cranberry pads facing the viewer,
    # drawn last so it sits in front of the ear, clear of the face
    c.line((876 * s, 716 * s), (940 * s, 612 * s), 78 * s, INK)
    c.line((876 * s, 716 * s), (940 * s, 612 * s), 64 * s, DOG)
    c.blob(944 * s, 548 * s, 58 * s, 70 * s, MUZZLE, INK, 7 * s)
    c.rellipse(944 * s, 572 * s, 29 * s, 23 * s, 0, RED)         # big pad
    for px, py in [(900, 512), (930, 494), (962, 494), (988, 516)]:
        c.rellipse(px * s, py * s, 14 * s, 18 * s, 0, RED)       # toe beans
    splat(c, 908 * s, 600 * s, 11 * s, RED)

    # his place setting on the floor: plate licked clean, sparkling
    c.ellipse(756 * s, 928 * s, 168 * s, 34 * s, RED_D)
    c.ellipse(756 * s, 924 * s, 150 * s, 30 * s, WHITE)
    c.ellipse(756 * s, 924 * s, 108 * s, 20 * s, SILVER)
    sparkle(c, 640 * s, 918 * s, 20 * s, GOLD)
    sparkle(c, 876 * s, 920 * s, 15 * s, GOLD)

    # caption banner
    banner = [(52, 952), (972, 952), (972, 1008), (52, 1008)]
    c.poly([(x * s, y * s) for x, y in banner], CREAM)
    c.stroke([(x * s, y * s) for x, y in banner], 6 * s, INK, close=True)
    paw_print(c, 92 * s, 980 * s, 1.0 * s, RED, -18)
    paw_print(c, 934 * s, 980 * s, 1.0 * s, RED, 18)
    draw_text(c, "I WAS JUST CHECKING IT WAS DONE.", 512 * s, 980 * s, 35 * s, WALL_D)


def render():
    c = Canvas(W * SS, H * SS)
    draw(c)
    # box-downsample SS x SS -> 1 pixel
    src, out = c.buf, bytearray(W * H * 3)
    stride = W * SS * 3
    for y in range(H):
        r0 = (y * SS) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i = x * SS * 3
            j = o + x * 3
            out[j] = (src[r0 + i] + src[r0 + i + 3] + src[r1 + i] + src[r1 + i + 3]) >> 2
            out[j + 1] = (src[r0 + i + 1] + src[r0 + i + 4] + src[r1 + i + 1] + src[r1 + i + 4]) >> 2
            out[j + 2] = (src[r0 + i + 2] + src[r0 + i + 5] + src[r1 + i + 2] + src[r1 + i + 5]) >> 2
    raw = b"".join(b"\x00" + bytes(out[y * W * 3:(y + 1) * W * 3]) for y in range(H))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    return png


EXPECTED_BYTES = 68438
EXPECTED_SHA256 = "54c8f0e443c8d3e232e3b4b35b71d3dac9f904b9c12b70dde66546dee2014419"


def main():
    png = render()
    assert len(png) == EXPECTED_BYTES, len(png)
    assert hashlib.sha256(png).hexdigest() == EXPECTED_SHA256
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    with open(out, "wb") as fh:
        fh.write(png)
    print(out, len(png), hashlib.sha256(png).hexdigest())


if __name__ == "__main__":
    main()
