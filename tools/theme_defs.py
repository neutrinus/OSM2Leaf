#!/usr/bin/env python3
"""The ready-made themes drawn by tools/theme_make.py.

Each theme is a palette, a button shape, a background drawing (800 x 480)
and a boot animation (35 frames).  All drawings are this project's own
(GPL-3.0-or-later) and are made by the code below; there is no picture file.

Boot frames use flat colours and vertical gradients on purpose: the unit's
animation file is run-length coded and may not exceed 4,197,888 bytes.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from theme_make import BLACK, H, W, WHITE, Theme, mix, rgb

S = 2            # supersampling of the drawings
LAST = 34        # index of the last boot frame


# --------------------------------------------------------------------------
# drawing helpers
# --------------------------------------------------------------------------

def grad(stops, w=W, h=H):
    """Vertical gradient from [(position 0..1, colour), ...]."""
    ys = np.linspace(0, 1, h)
    xs = [p for p, _ in stops]
    a = np.stack([np.interp(ys, xs, [rgb(c)[i] for _, c in stops]) for i in range(3)], -1)
    return Image.fromarray(np.broadcast_to(a[:, None, :], (h, w, 3)).astype(np.uint8).copy(), "RGB")


def ease(p, a=0.0, b=1.0):
    """0..1 as p goes from a to b, smooth."""
    t = min(1.0, max(0.0, (p - a) / (b - a)))
    return t * t * (3 - 2 * t)


def lin(p, a=0.0, b=1.0):
    return min(1.0, max(0.0, (p - a) / (b - a)))


def col(c, alpha=255):
    return rgb(c) + (int(alpha),)


class Cv:
    """A canvas drawn at S times the size and scaled down (smooth edges)."""

    def __init__(self, base):
        if not isinstance(base, Image.Image):
            base = Image.new("RGB", (W, H), rgb(base))
        self.im = base.convert("RGB").resize((W * S, H * S), Image.BILINEAR)
        self.d = ImageDraw.Draw(self.im, "RGBA")

    @staticmethod
    def _p(pts):
        return [(x * S, y * S) for x, y in pts]

    def poly(self, pts, fill, alpha=255):
        self.d.polygon(self._p(pts), fill=col(fill, alpha))

    def line(self, pts, fill, width=2, alpha=255):
        self.d.line(self._p(pts), fill=col(fill, alpha), width=max(1, int(round(width * S))), joint="curve")

    def rect(self, x0, y0, x1, y1, fill, alpha=255, radius=0):
        box = [x0 * S, y0 * S, x1 * S, y1 * S]
        if box[2] < box[0] or box[3] < box[1]:
            return
        if radius:
            self.d.rounded_rectangle(box, radius=radius * S, fill=col(fill, alpha))
        else:
            self.d.rectangle(box, fill=col(fill, alpha))

    def frame(self, x0, y0, x1, y1, fill, width=2, radius=0):
        self.d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=radius * S,
                                 outline=col(fill), width=max(1, int(width * S)))

    def circle(self, x, y, r, fill=None, outline=None, width=2, alpha=255):
        if r <= 0:
            return
        self.d.ellipse([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S],
                       fill=col(fill, alpha) if fill is not None else None,
                       outline=col(outline, alpha) if outline is not None else None,
                       width=max(1, int(round(width * S))))

    def ellipse(self, x0, y0, x1, y1, fill, alpha=255):
        self.d.ellipse([x0 * S, y0 * S, x1 * S, y1 * S], fill=col(fill, alpha))

    def arc(self, x, y, r, a0, a1, fill, width=2):
        self.d.arc([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], a0, a1,
                   fill=col(fill), width=max(1, int(round(width * S))))

    def pie(self, x, y, r, a0, a1, fill, alpha=255):
        self.d.pieslice([(x - r) * S, (y - r) * S, (x + r) * S, (y + r) * S], a0, a1, fill=col(fill, alpha))

    def text(self, x, y, s, size, fill, anchor="mm", alpha=255, spacing=0, stroke=0, stroke_fill=BLACK):
        font = ImageFont.load_default(size * S)
        if stroke:
            self.d.text((x * S, y * S), s, font=font, fill=col(fill, alpha), anchor=anchor,
                        stroke_width=int(stroke * S), stroke_fill=col(stroke_fill, alpha))
            return
        if spacing:
            widths = [self.d.textlength(ch, font=font) + spacing * S for ch in s]
            total = sum(widths) - spacing * S
            cx = x * S - (total / 2 if anchor[0] == "m" else 0)
            for ch, wd in zip(s, widths):
                self.d.text((cx, y * S), ch, font=font, fill=col(fill, alpha), anchor="l" + anchor[1])
                cx += wd
        else:
            self.d.text((x * S, y * S), s, font=font, fill=col(fill, alpha), anchor=anchor)

    def out(self):
        return self.im.resize((W, H), Image.LANCZOS)


def glow(im, x, y, r, colour, strength=1.0):
    """Soft round light added to a picture (backgrounds only: costly in a boot frame)."""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    yy, xx = np.mgrid[0:im.height, 0:im.width]
    d = np.sqrt((xx - x) ** 2 + (yy - y) ** 2) / r
    g = np.clip(1 - d, 0, 1) ** 2 * strength
    a += g[..., None] * np.array(rgb(colour), np.float32)
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def vignette(im, strength=0.45):
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    yy, xx = np.mgrid[0:im.height, 0:im.width]
    d = ((xx - im.width / 2) / (im.width / 2)) ** 2 + ((yy - im.height / 2) / (im.height / 2)) ** 2
    a *= (1 - strength * np.clip(d - 0.35, 0, 1))[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")


def calm(im, amount=0.35, colour=BLACK):
    """Lower the contrast of the area the buttons and lists cover."""
    veil = Image.new("L", (W, H), 0)
    ImageDraw.Draw(veil).rounded_rectangle([10, 66, W - 10, 396], radius=30, fill=int(255 * amount))
    veil = veil.filter(ImageFilter.GaussianBlur(30))
    return Image.composite(Image.new("RGB", (W, H), rgb(colour)), im.convert("RGB"), veil)


def ridge(seed, base, amp, n=4, step=8, x0=-10, x1=W + 10, rough=1.0):
    """Points of a hill line from a few sine waves."""
    r = random.Random(seed)
    waves = [(r.uniform(0.004, 0.02) * (k + 1) * rough, r.uniform(0, 6.3), amp / (k + 1)) for k in range(n)]
    return [(x, base - sum(a * math.sin(f * x + ph) for f, ph, a in waves)) for x in range(x0, x1 + step, step)]


def hill(cv, pts, fill, alpha=255, bottom=H + 10):
    cv.poly(pts + [(pts[-1][0], bottom), (pts[0][0], bottom)], fill, alpha)


def stars(cv, seed, n, ymax, colour=WHITE, big=0.15):
    r = random.Random(seed)
    for _ in range(n):
        x, y = r.uniform(0, W), r.uniform(0, ymax)
        rad = 1.3 if r.random() < big else 0.7
        cv.circle(x, y, rad, colour, alpha=r.randint(110, 255))


def star_list(seed, n, ymax):
    r = random.Random(seed)
    return [(r.uniform(0, W), r.uniform(0, ymax), r.random()) for _ in range(n)]


def caption(cv, p, text, colour, y=420, size=22, start=0.72, spacing=6):
    """The closing words of a boot animation: fade in over the last frames."""
    a = lin(p, start, start + 0.14)
    if a > 0:
        cv.text(W / 2, y, text, size, colour, alpha=255 * a, spacing=spacing)


def progress(cv, p, colour, back, y=452, w=220, h=4):
    x0 = W / 2 - w / 2
    cv.rect(x0, y, x0 + w, y + h, back)
    cv.rect(x0, y, x0 + w * lin(p, 0, 0.97), y + h, colour)


def P(i):
    return i / LAST


# --------------------------------------------------------------------------
# 1 aurora
# --------------------------------------------------------------------------

def _aurora_ribbons(cv, grow=1.0, seed=3, cols=("#3dffb0", "#39d4ff", "#b06bff"), step=6, alpha=70):
    r = random.Random(seed)
    for k, c in enumerate(cols):
        ph, base = r.uniform(0, 6), 120 + 45 * k
        xmax = W * grow
        x = -10
        while x < xmax:
            top = base + 38 * math.sin(x * 0.011 + ph) + 16 * math.sin(x * 0.031 + ph * 2)
            ln = 120 + 50 * math.sin(x * 0.02 + k)
            for j in range(4):
                cv.rect(x, top + j * ln / 4, x + step - 1, top + (j + 1) * ln / 4, c, alpha * (4 - j) / 4)
            x += step


def _aurora_flat(cv, grow, sky):
    """Boot version: opaque bands (cheap in the run-length file), drawn back to front."""
    r = random.Random(3)
    specs = [(c, r.uniform(0, 6), 120 + 45 * k, k) for k, c in enumerate(("#3dffb0", "#39d4ff", "#b06bff"))]
    for c, ph, base, k in reversed(specs):
        for j in (3, 2, 1, 0):
            pts_top, pts_bot = [], []
            xmax = int(W * grow)
            for x in range(-10, xmax + 1, 10):
                top = base + 38 * math.sin(x * 0.011 + ph) + 16 * math.sin(x * 0.031 + ph * 2)
                ln = (120 + 50 * math.sin(x * 0.02 + k)) * (j + 1) / 4
                pts_top.append((x, top))
                pts_bot.append((x, top + ln))
            if len(pts_top) > 1:
                shade = mix(sky, c, 0.62 - 0.14 * j)
                cv.poly(pts_top + pts_bot[::-1], shade)


def aurora_bg(th):
    cv = Cv(grad([(0, "#050b1e"), (0.6, "#0a2740"), (1, "#0e3a44")]))
    stars(cv, 1, 140, 330)
    _aurora_ribbons(cv, step=3, alpha=46)
    im = cv.out().filter(ImageFilter.GaussianBlur(2.2))
    cv = Cv(im)
    stars(cv, 2, 60, 300)
    hill(cv, ridge(11, 420, 26, rough=1.6), "#06141c")
    hill(cv, ridge(12, 452, 16, rough=2.2), "#030a0f")
    return calm(cv.out(), 0.3, "#04101a")


def aurora_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#050b1e"), (0.6, "#0a2740"), (1, "#0e3a44")]))
    for x, y, t in star_list(1, 90, 330):
        if t < p * 2.2:
            cv.circle(x, y, 1.2 if t < 0.3 else 0.8, WHITE)
    _aurora_flat(cv, ease(p, 0.05, 0.75), "#0a2740")
    hill(cv, ridge(11, 420, 26, rough=1.6), "#06141c")
    hill(cv, ridge(12, 452, 16, rough=2.2), "#030a0f")
    caption(cv, p, "WELCOME", "#bffbe6", y=440)
    return cv.out()


# --------------------------------------------------------------------------
# 2 sunset
# --------------------------------------------------------------------------

def _palm(cv, x, y, s, colour):
    cv.line([(x, y), (x + 5 * s, y - 36 * s), (x + 14 * s, y - 70 * s), (x + 20 * s, y - 92 * s)], colour, 5 * s)
    tx, ty = x + 20 * s, y - 92 * s
    for ang, ln in ((195, 64), (160, 56), (228, 50), (-15, 64), (22, 56), (-50, 50), (268, 38)):
        a = math.radians(ang)
        ex, ey = tx + math.cos(a) * ln * s, ty + math.sin(a) * ln * s * 0.6 + 20 * s
        mx, my = (tx + ex) / 2, (ty + ey) / 2 - 20 * s
        low = [(tx, ty)] + [(tx + (ex - tx) * t + 0, ty + (ey - ty) * t - 20 * s * math.sin(math.pi * t) * 0.9
                              + 9 * s * math.sin(math.pi * t)) for t in (0.2, 0.4, 0.6, 0.8)] + [(ex, ey)]
        up = [(tx + (ex - tx) * t, ty + (ey - ty) * t - 20 * s * math.sin(math.pi * t) * 1.2) for t in
              (0.8, 0.6, 0.4, 0.2)]
        cv.poly(low + up, colour)
    cv.circle(tx, ty, 5 * s, colour)


def _sun_slits(cv, x, y, r, colour, back_at, n=6):
    cv.circle(x, y, r, colour)
    for k in range(n):
        yy = y + r * (0.12 + 0.86 * k / n)
        hh = 2 + k * 1.7
        cv.rect(x - r - 2, yy, x + r + 2, yy + hh, back_at(yy))


def _sunset_sky():
    return [(0, "#2a1048"), (0.42, "#8a2a6b"), (0.66, "#e8663d"), (0.7, "#f6a04a"), (0.705, "#3a1244"), (1, "#190a26")]


def sunset_bg(th):
    sky = grad(_sunset_sky())
    cv = Cv(sky)
    _sun_slits(cv, 560, 300, 120, "#ffd26a", lambda yy: sky.getpixel((2, int(min(H - 1, yy)))))
    cv.rect(0, 338, W, H, "#3a1244")
    cv.im.paste(grad([(0, "#3a1244"), (1, "#190a26")], W * S, (H - 338) * S), (0, 338 * S))
    for k in range(9):
        yy = 346 + k * k * 1.7
        wd = 130 - k * 9
        cv.rect(560 - wd, yy, 560 + wd, yy + 2 + k * 0.4, "#f6a04a", 150 - k * 12)
    _palm(cv, 70, 420, 1.5, "#12061c")
    _palm(cv, 170, 440, 1.0, "#12061c")
    _palm(cv, 742, 430, 1.2, "#12061c")
    hill(cv, ridge(21, 436, 8), "#12061c")
    return calm(cv.out(), 0.38, "#1c0a28")


def sunset_boot(th, i):
    p = P(i)
    sky = grad(_sunset_sky())
    cv = Cv(sky)
    y = 470 - 190 * ease(p, 0.0, 0.7)
    _sun_slits(cv, 400, y, 110, "#ffd26a", lambda yy: sky.getpixel((2, int(min(H - 1, max(0, yy))))))
    cv.im.paste(grad([(0, "#3a1244"), (1, "#190a26")], W * S, (H - 338) * S), (0, 338 * S))
    for k in range(7):
        yy = 350 + k * k * 2.2
        wd = (120 - k * 10) * ease(p, 0.3, 0.8)
        cv.rect(400 - wd, yy, 400 + wd, yy + 2, "#f6a04a")
    if p > 0.45:
        _palm(cv, 90, 430, 1.5, "#12061c")
    if p > 0.55:
        _palm(cv, 700, 436, 1.25, "#12061c")
    cv.rect(0, 428, W, H, "#12061c")
    caption(cv, p, "ENJOY THE RIDE", "#ffd9a8", y=454, size=20)
    return cv.out()


# --------------------------------------------------------------------------
# 3 ocean
# --------------------------------------------------------------------------

def _waves(cv, phase, layers, y0=300, step=8):
    for k, c in enumerate(layers):
        base = y0 + k * 34
        pts = [(x, base + 9 * math.sin(x * 0.02 + phase * (1 + k * 0.35) + k * 1.7)
                + 4 * math.sin(x * 0.05 - phase + k)) for x in range(-10, W + 20, step)]
        hill(cv, pts, c)


OCEAN_LAYERS = ("#1273a8", "#0d5c8c", "#0a476f", "#073554", "#05263e", "#031a2c")


def _boat(cv, x, y, s=1.0, hull="#f4f1e8", sail="#ffffff"):
    cv.poly([(x - 26 * s, y), (x + 26 * s, y), (x + 17 * s, y + 10 * s), (x - 18 * s, y + 10 * s)], hull)
    cv.line([(x, y), (x, y - 46 * s)], hull, 2 * s)
    cv.poly([(x + 3 * s, y - 44 * s), (x + 3 * s, y - 4 * s), (x + 26 * s, y - 4 * s)], sail)
    cv.poly([(x - 3 * s, y - 36 * s), (x - 3 * s, y - 4 * s), (x - 19 * s, y - 4 * s)], "#ffcc80")


def ocean_bg(th):
    cv = Cv(grad([(0, "#0b2f55"), (0.55, "#1b6f9e"), (0.62, "#3aa0c8"), (1, "#03182a")]))
    im = glow(cv.out(), 610, 120, 260, "#3a7fa8", 0.5)
    cv = Cv(im)
    cv.circle(610, 120, 34, "#ffe9b8")
    for x, y, r_ in ((150, 110, 30), (190, 118, 22), (120, 122, 20), (420, 80, 26), (455, 88, 18)):
        cv.circle(x, y, r_, "#cfe8f5", alpha=60)
    _waves(cv, 0.6, OCEAN_LAYERS, y0=292, step=4)
    _boat(cv, 250, 292, 0.9)
    return calm(cv.out(), 0.32, "#04203a")


def ocean_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#0b2f55"), (0.6, "#1b6f9e"), (1, "#03182a")]))
    cv.circle(610, 250 - 130 * ease(p, 0, 0.6), 34, "#ffe9b8")
    ph = p * 9
    bx = -40 + 480 * p
    by = 300 + 9 * math.sin(bx * 0.02 + ph) - 4
    _waves(cv, ph, OCEAN_LAYERS[:1], y0=300)
    _boat(cv, bx, by, 1.0)
    cv2 = cv
    for k, c in enumerate(OCEAN_LAYERS[1:], 1):
        base = 300 + k * 34
        pts = [(x, base + 9 * math.sin(x * 0.02 + ph * (1 + k * 0.35) + k * 1.7)) for x in range(-10, W + 20, 8)]
        hill(cv2, pts, c)
    caption(cv, p, "SMOOTH SAILING", "#d8f1ff", y=444, size=20)
    return cv.out()


# --------------------------------------------------------------------------
# 4 forest
# --------------------------------------------------------------------------

def _pines(cv, seed, base, colour, size, count, upto=1.0, rise=0.0):
    r = random.Random(seed)
    xs = sorted(r.uniform(-20, W + 20) for _ in range(count))
    for k, x in enumerate(xs):
        hgt = size * r.uniform(0.7, 1.25)
        if k / count > upto:
            continue
        y = base + r.uniform(-8, 8) + rise
        wd = hgt * 0.34
        for t in range(3):
            ty = y - hgt * (0.25 + 0.25 * t)
            cv.poly([(x, ty - hgt * 0.42), (x - wd * (1 - t * 0.22), ty + hgt * 0.1),
                     (x + wd * (1 - t * 0.22), ty + hgt * 0.1)], colour)
        cv.rect(x - 2, y - hgt * 0.2, x + 2, y + 4, colour)
    cv.rect(0, base + rise, W, H, colour)


FOREST = (("#3f6b52", 250, 46, 26), ("#2c5440", 300, 62, 22), ("#1c3d2c", 356, 84, 18), ("#0f271b", 420, 110, 14),
          ("#07160e", 478, 130, 9))


def forest_bg(th):
    cv = Cv(grad([(0, "#16303a"), (0.5, "#4f7f6c"), (0.75, "#9fb58a"), (1, "#3f6b52")]))
    im = glow(cv.out(), 600, 130, 230, "#70805a", 0.55)
    cv = Cv(im)
    cv.circle(600, 130, 38, "#f4eccb")
    for k, (c, base, size, count) in enumerate(FOREST):
        _pines(cv, 40 + k, base, c, size, count)
    return calm(cv.out(), 0.42, "#0a1c12")


def forest_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#16303a"), (0.5, "#4f7f6c"), (0.75, "#9fb58a"), (1, "#3f6b52")]))
    cv.circle(600, 130, 38 * ease(p, 0.0, 0.25), "#f4eccb")
    for k, (c, base, size, count) in enumerate(FOREST):
        t = ease(p, 0.08 + k * 0.13, 0.3 + k * 0.13)
        if t > 0:
            _pines(cv, 40 + k, base, c, size, count, rise=(1 - t) * 260)
    r = random.Random(7)
    for k in range(26):
        x, y, t0 = r.uniform(40, 760), r.uniform(200, 420), r.uniform(0.6, 0.95)
        if p > t0 or (p > 0.55 and (i + k) % 5 == 0):
            cv.circle(x, y, 2.2, "#f2e58a")
    caption(cv, p, "BREATHE IN", "#e6f2c9", y=446)
    return cv.out()


# --------------------------------------------------------------------------
# 5 desert
# --------------------------------------------------------------------------

def _cactus(cv, x, y, s, colour):
    cv.rect(x - 6 * s, y - 70 * s, x + 6 * s, y, colour, radius=6 * s)
    cv.rect(x - 26 * s, y - 44 * s, x - 16 * s, y - 20 * s, colour, radius=5 * s)
    cv.rect(x - 26 * s, y - 28 * s, x, y - 19 * s, colour, radius=4 * s)
    cv.rect(x + 16 * s, y - 56 * s, x + 26 * s, y - 30 * s, colour, radius=5 * s)
    cv.rect(x, y - 39 * s, x + 26 * s, y - 30 * s, colour, radius=4 * s)


DUNES = (("#c9713f", 330, 22), ("#a8532c", 372, 26), ("#7d3a1f", 420, 22), ("#4c2112", 462, 16))


def _desert_sky():
    return [(0, "#3b1f4d"), (0.35, "#b3493f"), (0.6, "#f0a35e"), (0.72, "#f8d49a"), (1, "#c9713f")]


def desert_bg(th):
    cv = Cv(grad(_desert_sky()))
    cv.circle(230, 250, 74, "#fff0c2")
    for k, (c, base, amp) in enumerate(DUNES):
        hill(cv, ridge(50 + k, base, amp, n=2, step=4), c)
    _cactus(cv, 660, 392, 1.25, "#2a1309")
    _cactus(cv, 110, 440, 0.8, "#2a1309")
    return calm(cv.out(), 0.45, "#2c130b")


def desert_boot(th, i):
    p = P(i)
    cv = Cv(grad(_desert_sky()))
    a = math.radians(200 - 80 * ease(p, 0, 0.8))
    cv.circle(400 + 330 * math.cos(a), 470 + 300 * math.sin(a), 60, "#fff0c2")
    for k, (c, base, amp) in enumerate(DUNES):
        hill(cv, ridge(50 + k, base, amp, n=2), c)
    g = ease(p, 0.35, 0.7)
    if g > 0:
        _cactus(cv, 640, 392, 1.25 * g, "#2a1309")
    g = ease(p, 0.5, 0.8)
    if g > 0:
        _cactus(cv, 130, 440, 0.8 * g, "#2a1309")
    caption(cv, p, "OPEN ROAD AHEAD", "#fff0c2", y=450, size=20)
    return cv.out()


# --------------------------------------------------------------------------
# 6 sakura
# --------------------------------------------------------------------------

def _blossom(cv, x, y, r, colour="#ffb7d5", heart="#ffe08a"):
    for k in range(5):
        a = math.radians(k * 72 - 90)
        cv.circle(x + math.cos(a) * r * 0.62, y + math.sin(a) * r * 0.62, r * 0.52, colour)
    cv.circle(x, y, r * 0.3, heart)


def _branch(cv, colour="#2a1220"):
    main = [(820, 40), (700, 70), (600, 62), (500, 100), (420, 96)]
    cv.line(main, colour, 9)
    cv.line([(700, 70), (640, 130), (590, 150)], colour, 6)
    cv.line([(600, 62), (560, 20), (520, 8)], colour, 5)
    cv.line([(500, 100), (470, 150)], colour, 4)


BLOSSOMS = [(700, 70, 15), (640, 130, 13), (590, 150, 15), (600, 62, 14), (560, 22, 12), (520, 10, 11),
            (500, 100, 15), (470, 150, 12), (420, 96, 13), (760, 52, 12), (665, 100, 10), (545, 82, 11),
            (615, 142, 9), (450, 120, 9), (730, 88, 9)]


def _petals(cv, seed, n, t=0.0, colour="#ffb7d5", alpha=255):
    r = random.Random(seed)
    for _ in range(n):
        x, y, sp, ph = r.uniform(0, W), r.uniform(0, H), r.uniform(0.6, 1.5), r.uniform(0, 6.3)
        yy = (y + t * 330 * sp) % (H + 20) - 10
        xx = x + 22 * math.sin(ph + t * 7)
        a = ph + t * 5
        dx, dy = math.cos(a) * 6, math.sin(a) * 6
        cv.poly([(xx - dx, yy - dy), (xx - dy * 0.5, yy + dx * 0.5), (xx + dx, yy + dy), (xx + dy * 0.5, yy - dx * 0.5)],
                colour, alpha)


def sakura_bg(th):
    cv = Cv(grad([(0, "#2a1030"), (0.6, "#5b2148"), (1, "#2a0f24")]))
    im = glow(cv.out(), 190, 150, 250, "#6b3a5a", 0.6)
    cv = Cv(im)
    cv.circle(190, 150, 62, "#ffe9f0")
    _petals(cv, 5, 26, alpha=170)
    _branch(cv)
    for x, y, r_ in BLOSSOMS:
        _blossom(cv, x, y, r_)
    return calm(cv.out(), 0.36, "#200c1e")


def sakura_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#2a1030"), (0.6, "#5b2148"), (1, "#2a0f24")]))
    cv.circle(190, 150, 62, "#ffe9f0")
    _branch(cv)
    for k, (x, y, r_) in enumerate(BLOSSOMS):
        g = ease(p, 0.04 * k, 0.04 * k + 0.25)
        if g > 0:
            _blossom(cv, x, y, r_ * g)
    _petals(cv, 5, 22, t=p)
    caption(cv, p, "HELLO, SPRING", "#ffe9f0", y=440)
    return cv.out()


# --------------------------------------------------------------------------
# 7 deco
# --------------------------------------------------------------------------

def _deco_fan(cv, grow, gold="#d9b25c", dark="#0c0c0c", cx=400, cy=480, r=430, n=18):
    for k in range(n):
        a0 = 180 + 180 * k / n
        if (k + 0.5) / n > grow:
            break
        if k % 2 == 0:
            cv.pie(cx, cy, r, a0, a0 + 180 / n, gold, 54)
        cv.line([(cx, cy), (cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0)))], gold, 1.5)
    for q, rr in enumerate((120, 190, 196, 300, 306, 312)):
        if grow > 0.15 * q:
            cv.arc(cx, cy, rr, 180, 360, gold, 2)
    cv.pie(cx, cy, 112, 180, 360, dark)
    cv.arc(cx, cy, 112, 180, 360, gold, 3)


def deco_bg(th):
    cv = Cv(grad([(0, "#060606"), (1, "#1a1611")]))
    _deco_fan(cv, 1.0)
    for x in (26, 34, W - 26, W - 34):
        cv.line([(x, 70), (x, 396)], "#d9b25c", 1.5)
    return calm(vignette(cv.out(), 0.5), 0.5, "#080808")


def deco_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#060606"), (1, "#1a1611")]))
    _deco_fan(cv, ease(p, 0.0, 0.7), cy=400, r=360)
    cv.rect(0, 400, W, H, "#060606")
    cv.line([(120, 400), (680, 400)], "#d9b25c", 2)
    wd = 240 * ease(p, 0.5, 0.8)
    cv.line([(400 - wd, 462), (400 + wd, 462)], "#d9b25c", 1.5)
    caption(cv, p, "WELCOME ABOARD", "#f6e7b0", y=434, size=22, spacing=10)
    return cv.out()


# --------------------------------------------------------------------------
# 8 carbon
# --------------------------------------------------------------------------

def _carbon_tile():
    t = 8
    a = np.zeros((2 * t, 2 * t, 3), np.float32)
    for y in range(2 * t):
        for x in range(2 * t):
            quad = (x // t + y // t) % 2
            v = 24 + (x % t if quad else y % t) * 3.2
            a[y, x] = (v, v, v * 1.04)
    return a


def _stripes(cv, x0, wd=64, red="#ff3b30", alpha=255):
    for off, w_ in ((0, wd), (wd + 16, 14)):
        cv.poly([(x0 + off + 150, 0), (x0 + off + w_ + 150, 0), (x0 + off + w_ - 150, H), (x0 + off - 150, H)], red,
                alpha)


def carbon_bg(th):
    tile = _carbon_tile()
    a = np.tile(tile, (H // 16 + 1, W // 16 + 1, 1))[:H, :W]
    im = Image.fromarray(a.astype(np.uint8), "RGB")
    cv = Cv(im)
    _stripes(cv, 560, alpha=225)
    return calm(vignette(cv.out(), 0.55), 0.3, "#0b0b0c")


def carbon_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#1c1c1e"), (1, "#0b0b0c")]))
    cx, cy, r_ = 400, 250, 150
    for k in range(41):
        a = math.radians(150 + 240 * k / 40)
        r0 = r_ - (18 if k % 5 == 0 else 9)
        c = "#ff3b30" if k >= 32 else "#e8e8ea"
        cv.line([(cx + r0 * math.cos(a), cy + r0 * math.sin(a)), (cx + r_ * math.cos(a), cy + r_ * math.sin(a))], c,
                3 if k % 5 == 0 else 1.5)
    cv.arc(cx, cy, r_ + 10, 150, 390, "#3a3a3d", 3)
    sweep = ease(p, 0.0, 0.42) - 0.75 * ease(p, 0.42, 0.62) + 0.55 * ease(p, 0.62, 0.8)
    cv.arc(cx, cy, r_ + 10, 150, 150 + 240 * sweep, "#ff3b30", 4)
    a = math.radians(150 + 240 * sweep)
    cv.line([(cx - 22 * math.cos(a), cy - 22 * math.sin(a)), (cx + 128 * math.cos(a), cy + 128 * math.sin(a))],
            "#ff3b30", 5)
    cv.circle(cx, cy, 13, "#e8e8ea")
    cv.circle(cx, cy, 6, "#1c1c1e")
    cv.text(cx, cy + 74, "%d" % round(sweep * 100), 30, "#e8e8ea")
    cv.text(cx, cy + 104, "% POWER", 13, "#8e8e93", spacing=3)
    caption(cv, p, "READY WHEN YOU ARE", "#ffffff", y=440, size=20)
    return cv.out()


# --------------------------------------------------------------------------
# 9 alpine
# --------------------------------------------------------------------------

def _peaks(seed, base, amp, n):
    r = random.Random(seed)
    pts, x = [(-20, base)], -20
    while x < W + 20:
        x += r.uniform(60, 130)
        pts.append((x - r.uniform(25, 50), base - amp * r.uniform(0.55, 1.0)))
        pts.append((x, base - amp * r.uniform(0.05, 0.3)))
    return pts


def _mountain(cv, pts, rock, snow=None, bottom=H + 10):
    hill(cv, pts, rock, bottom=bottom)
    if snow:
        for k in range(1, len(pts) - 1, 2):
            (xl, yl), (x, y), (xr, yr) = pts[k - 1], pts[k], pts[k + 1]
            t = 0.36
            lx, ly = x + (xl - x) * t, y + (yl - y) * t
            rx, ry = x + (xr - x) * t, y + (yr - y) * t
            cv.poly([(x, y), (rx, ry), (x + (rx - x) * 0.45, ry - 7), (x, ry + 6), (x + (lx - x) * 0.5, ly - 8),
                     (lx, ly)], snow)


def _alpine_sky():
    return [(0, "#0c1630"), (0.45, "#2d3f73"), (0.68, "#c77b8a"), (0.78, "#f4b183"), (1, "#27365c")]


def alpine_bg(th):
    cv = Cv(grad(_alpine_sky()))
    stars(cv, 9, 90, 200)
    _mountain(cv, _peaks(91, 380, 190, 6), "#55648f", "#f1f4ff")
    _mountain(cv, _peaks(92, 430, 130, 6), "#2f3d66", "#c9d4f2")
    _mountain(cv, _peaks(93, 480, 90, 6), "#141d38")
    return calm(cv.out(), 0.4, "#0e1830")


def alpine_boot(th, i):
    p = P(i)
    cv = Cv(grad(_alpine_sky()))
    cv.circle(520, 420 - 150 * ease(p, 0.25, 0.9), 46, "#ffe3b0")
    for k, (seed, base, amp, rock, snow) in enumerate(((91, 380, 190, "#55648f", "#f1f4ff"),
                                                       (92, 430, 130, "#2f3d66", "#c9d4f2"),
                                                       (93, 480, 90, "#141d38", None))):
        pts = _peaks(seed, base, amp, 6)
        t = lin(p, k * 0.14, 0.4 + k * 0.14)
        if t >= 1:
            _mountain(cv, pts, rock, snow)
        elif t > 0:
            lim = -20 + (W + 40) * t
            cv.line([q for q in pts if q[0] <= lim], WHITE, 2)
    caption(cv, p, "PEAK FORM", "#ffffff", y=446)
    return cv.out()


# --------------------------------------------------------------------------
# 10 cosmos
# --------------------------------------------------------------------------

def _planet(cv, x, y, r, body="#c59bff", shade="#7a4fd0", ring="#ffd27d"):
    cv.d.ellipse([(x - r * 2.1) * S, (y - r * 0.5) * S, (x + r * 2.1) * S, (y + r * 0.5) * S], outline=col(ring),
                 width=int(5 * S))
    cv.circle(x, y, r, body)
    cv.pie(x, y, r, 300, 120, shade)
    cv.circle(x - r * 0.12, y, r * 0.9, body)
    cv.d.arc([(x - r * 2.1) * S, (y - r * 0.5) * S, (x + r * 2.1) * S, (y + r * 0.5) * S], 0, 180, fill=col(ring),
             width=int(5 * S))


def _rocket(cv, x, y, s=1.0, flame=True, k=0):
    cv.poly([(x, y - 44 * s), (x + 14 * s, y - 16 * s), (x + 14 * s, y + 24 * s), (x - 14 * s, y + 24 * s),
             (x - 14 * s, y - 16 * s)], "#f2f2f7")
    cv.poly([(x, y - 44 * s), (x + 11 * s, y - 22 * s), (x - 11 * s, y - 22 * s)], "#ff5c5c")
    cv.poly([(x - 14 * s, y + 6 * s), (x - 28 * s, y + 30 * s), (x - 14 * s, y + 24 * s)], "#ff5c5c")
    cv.poly([(x + 14 * s, y + 6 * s), (x + 28 * s, y + 30 * s), (x + 14 * s, y + 24 * s)], "#ff5c5c")
    cv.circle(x, y - 4 * s, 7 * s, "#5bd1ff")
    if flame:
        ln = (34 + 12 * (k % 3)) * s
        cv.poly([(x - 10 * s, y + 24 * s), (x + 10 * s, y + 24 * s), (x, y + 24 * s + ln)], "#ffb02e")
        cv.poly([(x - 5 * s, y + 24 * s), (x + 5 * s, y + 24 * s), (x, y + 24 * s + ln * 0.6)], "#fff3b0")


def cosmos_bg(th):
    im = grad([(0, "#070418"), (1, "#1a0f3a")])
    for x, y, r_, c in ((180, 140, 260, "#3a1c6e"), (620, 330, 300, "#132a6b"), (430, 200, 200, "#5a1c5e")):
        im = glow(im, x, y, r_, c, 0.55)
    cv = Cv(im)
    stars(cv, 10, 230, H, big=0.2)
    _planet(cv, 640, 330, 70)
    cv.circle(140, 110, 16, "#ffd9a0")
    cv.circle(134, 106, 16, "#150c30")
    return calm(cv.out(), 0.3, "#0d0820")


def cosmos_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#070418"), (1, "#1a0f3a")]))
    speed = ease(p, 0.0, 0.5) * (1 - ease(p, 0.6, 0.85))
    for x, y, t in star_list(10, 110, H):
        yy = (y + p * 900 * (0.4 + t)) % H
        ln = 1 + 26 * speed * (0.4 + t)
        cv.line([(x, yy), (x, yy + ln)], WHITE, 1.6 if t > 0.7 else 1)
    g = ease(p, 0.55, 0.9)
    if g > 0:
        _planet(cv, 620, 560 - 240 * g, 64)
    ry = 520 - 300 * ease(p, 0.0, 0.5) - 40 * ease(p, 0.5, 1.0)
    _rocket(cv, 300, ry, 1.2, flame=p < 0.88, k=i)
    caption(cv, p, "WE HAVE LIFT-OFF", "#e9dcff", y=446, size=20)
    return cv.out()


# --------------------------------------------------------------------------
# 11 blueprint
# --------------------------------------------------------------------------

CAR = [(150, 330), (150, 300), (170, 286), (250, 270), (310, 222), (360, 206), (470, 204), (540, 228), (590, 262),
       (640, 274), (660, 296), (660, 330)]
CAR_GLASS = [[(268, 268), (318, 228), (392, 220), (392, 268)], [(404, 220), (466, 218), (520, 240), (552, 266),
                                                                 (404, 268)]]


def _blue_grid(cv, line="#2f66b0", fine="#1d4f95"):
    for x in range(0, W, 20):
        cv.line([(x, 0), (x, H)], line if x % 100 == 0 else fine, 1)
    for y in range(0, H, 20):
        cv.line([(0, y), (W, y)], line if y % 100 == 0 else fine, 1)


def _path_part(pts, t):
    """The first share t of a polyline."""
    segs = [math.dist(pts[k], pts[k + 1]) for k in range(len(pts) - 1)]
    left = sum(segs) * t
    out = [pts[0]]
    for k, ln in enumerate(segs):
        if left >= ln:
            out.append(pts[k + 1])
            left -= ln
        else:
            if ln > 0 and left > 0:
                f = left / ln
                out.append((pts[k][0] + (pts[k + 1][0] - pts[k][0]) * f, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * f))
            break
    return out


def _blue_car(cv, t, ink="#e8f2ff", dx=0, dy=0, wd=2.5):
    def mv(pts):
        return [(x + dx, y + dy) for x, y in pts]
    body = _path_part(mv(CAR + [CAR[0]]), lin(t, 0, 0.5))
    if len(body) > 1:
        cv.line(body, ink, wd)
    for k, g in enumerate(CAR_GLASS):
        part = _path_part(mv(g + [g[0]]), lin(t, 0.4 + k * 0.08, 0.62 + k * 0.08))
        if len(part) > 1:
            cv.line(part, ink, wd * 0.7)
    for k, x in enumerate((240, 580)):
        a = lin(t, 0.55 + k * 0.1, 0.8 + k * 0.1)
        if a > 0:
            cv.arc(x + dx, 330 + dy, 38, -90, -90 + 360 * a, ink, wd)
            cv.arc(x + dx, 330 + dy, 20, -90, -90 + 360 * a, ink, wd * 0.6)
    if t > 0.85:
        cv.line(mv([(110, 368), (700, 368)]), ink, 1.2)
        cv.line(mv([(150, 392), (660, 392)]), "#ffd24a", 1.2)
        for x in (150, 660):
            cv.line(mv([(x, 380), (x, 404)]), "#ffd24a", 1.2)
        cv.text(405 + dx, 404 + dy, "4445", 13, "#ffd24a")


def blueprint_bg(th):
    cv = Cv(grad([(0, "#0d3f7f"), (1, "#0a2f63")]))
    _blue_grid(cv)
    _blue_car(cv, 1.0, dy=-18, wd=1.8)
    cv.frame(8, 64, W - 8, 398, "#e8f2ff", 1)
    return calm(cv.out(), 0.5, "#0a2f63")


def blueprint_boot(th, i):
    p = P(i)
    cv = Cv("#0c397a")
    for x in range(0, W, 50):
        cv.line([(x, 0), (x, H)], "#1b4f98", 1)
    for y in range(0, H, 50):
        cv.line([(0, y), (W, y)], "#1b4f98", 1)
    _blue_car(cv, lin(p, 0.02, 0.8), dy=-40)
    cv.frame(14, 14, W - 14, H - 14, "#e8f2ff", 1.5)
    caption(cv, p, "DRAWN FOR THE DAILY DRIVE", "#e8f2ff", y=440, size=18, spacing=4)
    return cv.out()


# --------------------------------------------------------------------------
# 12 pixel
# --------------------------------------------------------------------------

PX = 8


def _px(cv, x, y, c, w=1, h=1):
    cv.rect(x * PX, y * PX, (x + w) * PX - 0.5, (y + h) * PX - 0.5, c)


PIX_SKY = ("#1a1c3d", "#232659", "#2e3275", "#3d3f8f", "#5a4fa3", "#8a5fae", "#c577a8", "#f09a8d")
PIX_CAR = ["...GGGGG....", "..GWWGWWG...", ".GGGGGGGGGG.", "GGGGGGGGGGGY", "GGKKGGGGKKGG", "..KK....KK.."]
PIX_PAL = {"G": "#7be36b", "W": "#c9f3ff", "Y": "#ffe14d", "K": "#14152b"}


def _pix_scene(cv, shift=0):
    bands = len(PIX_SKY)
    for k, c in enumerate(PIX_SKY):
        _px(cv, 0, k * 5, c, 100, 5)
    r = random.Random(12)
    for _ in range(46):
        _px(cv, r.randrange(100), r.randrange(22), "#fff6c9")
    for cx_, cy_ in ((14, 9), (58, 6), (84, 13)):
        cx_ = (cx_ - shift // 3) % 110 - 5
        for dx, dy, w_ in ((1, 0, 5), (0, 1, 8), (2, -1, 3)):
            _px(cv, cx_ + dx, cy_ + dy, "#e9e4ff", w_, 1)
    for x in range(100):                                         # far hills
        hgt = int(6 + 4 * math.sin((x + shift * 0.5) * 0.19) + 2 * math.sin((x + shift * 0.5) * 0.53))
        _px(cv, x, bands * 5 - hgt + 2, "#3b2f73", 1, hgt + 10)
    for x in range(100):                                         # near hills
        hgt = int(4 + 3 * math.sin((x + shift) * 0.31 + 2))
        _px(cv, x, 47 - hgt, "#2a7f4f", 1, hgt + 3)
    _px(cv, 0, 49, "#14152b", 100, 11)
    for x in range(0, 110, 6):
        _px(cv, (x - shift) % 108 - 4, 54, "#ffe14d", 3, 1)


def _pix_car(cv, x, y):
    for r_, row in enumerate(PIX_CAR):
        for c_, ch in enumerate(row):
            if ch != ".":
                _px(cv, x + c_, y + r_, PIX_PAL[ch])


def pixel_bg(th):
    cv = Cv(BLACK)
    _pix_scene(cv)
    _pix_car(cv, 70, 47)
    return calm(cv.out(), 0.42, "#14152b")


def pixel_boot(th, i):
    p = P(i)
    cv = Cv(BLACK)
    _pix_scene(cv, shift=i * 2)
    _pix_car(cv, int(-14 + 60 * ease(p, 0.0, 0.85)), 47 - (1 if i % 4 == 0 else 0))
    n = int(20 * lin(p, 0, 0.8))
    _px(cv, 29, 26, "#14152b", 42, 5)
    for k in range(n):
        _px(cv, 30 + k * 2, 27, "#7be36b", 1, 3)
    if p < 0.8:
        cv.text(W / 2, 190, "LOADING", 22, "#fff6c9", spacing=6)
    else:
        cv.text(W / 2, 190, "PLAYER 1 READY", 22, "#ffe14d", spacing=6)
    return cv.out()


# --------------------------------------------------------------------------
# 13 walnut
# --------------------------------------------------------------------------

def walnut_bg(th):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    warp = 14 * np.sin(xx * 0.008 + 1) + 9 * np.sin(xx * 0.021 + yy * 0.01) + 30 * np.exp(
        -(((xx - 560) / 130) ** 2 + ((yy - 250) / 60) ** 2))
    g = 0.5 + 0.5 * np.sin((yy + warp) * 0.55)
    g2 = 0.5 + 0.5 * np.sin((yy + warp * 1.4) * 0.13 + 2)
    rnd = np.random.default_rng(13).normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    rnd = np.asarray(Image.fromarray(rnd).resize((W, H), Image.BILINEAR))
    v = 0.34 + 0.16 * g + 0.2 * g2 + 0.05 * rnd
    a = np.stack([v * 122, v * 72, v * 40], -1)
    cv = Cv(Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB"))
    cv.frame(14, 68, W - 14, 396, "#d7a86e", 1.5, radius=10)
    cv.frame(20, 74, W - 20, 390, "#8a6234", 1, radius=7)
    return calm(vignette(cv.out(), 0.5), 0.36, "#1c1008")


def _dial(cv, x, y, r, value, brass="#d7a86e", face="#1b120b", label=""):
    cv.circle(x, y, r + 8, brass)
    cv.circle(x, y, r + 4, "#6e4a24")
    cv.circle(x, y, r, face)
    for k in range(11):
        a = math.radians(135 + 27 * k)
        r0 = r - (16 if k % 5 == 0 else 9)
        cv.line([(x + r0 * math.cos(a), y + r0 * math.sin(a)), (x + (r - 3) * math.cos(a), y + (r - 3) * math.sin(a))],
                "#f3e2b8", 2.5 if k % 5 == 0 else 1.2)
    a = math.radians(135 + 270 * value)
    cv.line([(x - 14 * math.cos(a), y - 14 * math.sin(a)), (x + (r - 20) * math.cos(a), y + (r - 20) * math.sin(a))],
            "#e2572b", 4)
    cv.circle(x, y, 9, brass)
    if label:
        cv.text(x, y + r * 0.52, label, 12, "#f3e2b8", spacing=2)


def walnut_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#3a2415"), (1, "#1c1008")]))
    for y in range(18, H, 36):
        cv.rect(0, y, W, y + 2, "#2b1a0e")
    sw = ease(p, 0.0, 0.4) - 0.3 * ease(p, 0.4, 0.7)
    _dial(cv, 250, 220, 120, sw, label="RANGE")
    _dial(cv, 550, 220, 120, ease(p, 0.1, 0.55) - 0.5 * ease(p, 0.55, 0.8), label="CHARGE")
    cv.frame(40, 40, W - 40, H - 40, "#d7a86e", 2, radius=14)
    caption(cv, p, "GOOD TO SEE YOU", "#f3e2b8", y=412, size=22, spacing=8)
    return cv.out()


# --------------------------------------------------------------------------
# 14 vinyl
# --------------------------------------------------------------------------

def _record(cv, x, y, r, angle, label="#ff7a59", fine=True):
    cv.circle(x, y, r, "#0d0709")
    for k, rr in enumerate(range(int(r * 0.42), int(r * 0.97), 6 if fine else 14)):
        cv.circle(x, y, rr, None, outline="#2a1a20" if k % 3 else "#3b262e", width=1)
    for da in (0, 180):
        a0 = angle + da
        cv.pie(x, y, r * 0.95, a0, a0 + 16, "#3a2a30", 150)
    cv.circle(x, y, r * 0.36, label)
    cv.circle(x, y, r * 0.28, None, outline="#ffd9a0", width=1.5)
    a = math.radians(angle)
    cv.line([(x + r * 0.08 * math.cos(a), y + r * 0.08 * math.sin(a)),
             (x + r * 0.33 * math.cos(a), y + r * 0.33 * math.sin(a))], "#ffd9a0", 3)
    cv.circle(x, y, r * 0.045, "#0d0709")


def _eq(cv, x, y, heights, c1="#ff7a59", c2="#ffd9a0", bw=14, gap=6, unit=9):
    for k, hgt in enumerate(heights):
        for j in range(hgt):
            cv.rect(x + k * (bw + gap), y - (j + 1) * unit + 2, x + k * (bw + gap) + bw, y - j * unit,
                    c2 if j >= 7 else c1)


def vinyl_bg(th):
    im = glow(grad([(0, "#3a1022"), (1, "#16070f")]), 640, 250, 420, "#5a1830", 0.6)
    cv = Cv(im)
    _record(cv, 660, 250, 200, 30)
    _eq(cv, 40, 392, [3, 5, 8, 6, 4, 7, 9, 5, 3, 4, 6, 2])
    return calm(cv.out(), 0.4, "#16070f")


def vinyl_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#3a1022"), (1, "#16070f")]))
    _record(cv, 290, 220, 170, i * 23, fine=False)
    sw = ease(p, 0.05, 0.35)
    ax, ay = 560, 70
    a = math.radians(118 - 18 * sw)
    ex, ey = ax + 250 * math.cos(a), ay + 250 * math.sin(a)
    cv.line([(ax, ay), (ex, ey)], "#d9c4a0", 6)
    cv.circle(ax, ay, 20, "#d9c4a0")
    cv.circle(ax, ay, 9, "#3a1022")
    cv.rect(ex - 12, ey - 6, ex + 12, ey + 18, "#ff7a59", radius=3)
    r = random.Random(i // 2)
    lv = ease(p, 0.3, 0.5)
    _eq(cv, 560, 380, [max(1, int(r.randint(2, 10) * lv)) for _ in range(10)])
    caption(cv, p, "DROP THE NEEDLE", "#ffd9a0", y=440)
    return cv.out()


# --------------------------------------------------------------------------
# 15 neon
# --------------------------------------------------------------------------

def _skyline(seed, base, hmin, hmax):
    r = random.Random(seed)
    out, x = [], -10
    while x < W + 10:
        wd = r.randint(34, 78)
        out.append((x, wd, r.randint(hmin, hmax), r.random()))
        x += wd + r.randint(0, 6)
    return out


def _city(cv, blds, base, colour, win=None, lit=1.0, rise=1.0, seed=0):
    r = random.Random(seed)
    for x, wd, hgt, t in blds:
        hh = hgt * rise
        cv.rect(x, base - hh, x + wd, H, colour)
        if t > 0.7:
            cv.rect(x + wd / 2 - 1, base - hh - 22 * rise, x + wd / 2 + 1, base - hh, colour)
        if win:
            for wy in range(int(base - hh) + 8, base - 6, 12):
                for wx in range(int(x) + 6, int(x + wd) - 8, 10):
                    q = r.random()
                    if q < 0.42 * lit:
                        cv.rect(wx, wy, wx + 5, wy + 6, win[int(q * 100) % len(win)])


def _neon_sky():
    return [(0, "#0a0620"), (0.55, "#2a0f52"), (0.78, "#8a1f8c"), (0.86, "#ff4fd8"), (0.9, "#1a0b33"), (1, "#0c0720")]


def neon_bg(th):
    cv = Cv(grad(_neon_sky()))
    stars(cv, 15, 70, 220)
    _city(cv, _skyline(151, 400, 60, 190), 400, "#231046")
    _city(cv, _skyline(152, 420, 40, 130), 420, "#120826", win=("#5ff5ff", "#ff4fd8", "#ffe86b"), seed=3)
    im = cv.out()
    im = glow(im, 400, 400, 420, "#5a1466", 0.5)
    return calm(im, 0.36, "#0c0720")


def neon_boot(th, i):
    p = P(i)
    cv = Cv(grad(_neon_sky()))
    _city(cv, _skyline(151, 400, 60, 190), 400, "#231046", rise=ease(p, 0.0, 0.35))
    _city(cv, _skyline(152, 420, 40, 130), 420, "#120826", win=("#5ff5ff", "#ff4fd8", "#ffe86b"),
          lit=lin(p, 0.3, 0.85), rise=ease(p, 0.12, 0.45), seed=3)
    cv.rect(0, 420, W, H, "#0c0720")
    on = p > 0.5 and i not in (19, 21, 24)
    c = "#5ff5ff" if on else "#22404a"
    cv.frame(250, 86, 550, 150, c, 3, radius=10)
    cv.text(400, 118, "NIGHT DRIVE", 28, c if on else "#22404a", spacing=5)
    caption(cv, p, "THE CITY IS YOURS", "#ffd6f5", y=450, size=20)
    return cv.out()


# --------------------------------------------------------------------------
# 16 frost
# --------------------------------------------------------------------------

def _flake(cv, x, y, r, grow=1.0, colour="#eaf7ff", wd=2.0, alpha=255):
    for k in range(6):
        a = math.radians(k * 60 + 30)
        ex, ey = x + math.cos(a) * r * min(1, grow * 1.6), y + math.sin(a) * r * min(1, grow * 1.6)
        cv.line([(x, y), (ex, ey)], colour, wd, alpha)
        for q, frac in enumerate((0.45, 0.72)):
            if grow < 0.4 + q * 0.3:
                continue
            bx, by = x + math.cos(a) * r * frac, y + math.sin(a) * r * frac
            ln = r * (0.28 - q * 0.1)
            for sgn in (-1, 1):
                b = a + sgn * math.radians(55)
                cv.line([(bx, by), (bx + math.cos(b) * ln, by + math.sin(b) * ln)], colour, wd, alpha)
    cv.circle(x, y, wd * 1.6, colour, alpha=alpha)


def _snow(cv, seed, n, t=0.0, colour=WHITE):
    r = random.Random(seed)
    for _ in range(n):
        x, y, sp, rad = r.uniform(0, W), r.uniform(0, H), r.uniform(0.5, 1.4), r.choice((1.2, 1.8, 2.6))
        cv.circle(x + 14 * math.sin(y * 0.02 + t * 6), (y + t * 300 * sp) % H, rad, colour)


def frost_bg(th):
    cv = Cv(grad([(0, "#16283c"), (0.6, "#3c6384"), (1, "#7fa6c2")]))
    for x, y, r_, a in ((650, 150, 110, 120), (130, 330, 80, 90), (330, 120, 50, 80), (520, 340, 36, 70)):
        _flake(cv, x, y, r_, alpha=a)
    _snow(cv, 16, 110)
    hill(cv, ridge(161, 440, 16, n=2), "#d5e8f5")
    hill(cv, ridge(162, 462, 10, n=2), "#f4fbff")
    return calm(cv.out(), 0.42, "#12202f")


def frost_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#16283c"), (0.6, "#3c6384"), (1, "#7fa6c2")]))
    _snow(cv, 16, 70, t=p)
    _flake(cv, 400, 210, 150, grow=ease(p, 0.0, 0.75), wd=4)
    hill(cv, ridge(161, 440, 16, n=2), "#d5e8f5")
    hill(cv, ridge(162, 462, 10, n=2), "#f4fbff")
    caption(cv, p, "WARM INSIDE", "#16283c", y=452)
    return cv.out()


# --------------------------------------------------------------------------
# 17 botanic
# --------------------------------------------------------------------------

def _leaf(cv, x, y, ln, angle, colour, vein, wd=0.42, alpha=255):
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    n = 14
    for k in range(n + 1):
        t = k / n
        half = wd * ln * math.sin(math.pi * t) ** 0.8 * (1 - 0.35 * t)
        pts.append((t * ln, half))
    for k in range(n, -1, -1):
        t = k / n
        half = wd * ln * math.sin(math.pi * t) ** 0.8 * (1 - 0.35 * t)
        pts.append((t * ln, -half))
    cv.poly([(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in pts], colour, alpha)
    cv.line([(x, y), (x + ln * ca, y + ln * sa)], vein, 2, alpha)
    for k in range(2, 9):
        t = k / 10
        half = wd * ln * math.sin(math.pi * t) ** 0.8 * (1 - 0.35 * t) * 0.8
        for sgn in (-1, 1):
            bx, by = t * ln, 0
            ex, ey = t * ln + ln * 0.1, sgn * half
            cv.line([(x + bx * ca - by * sa, y + bx * sa + by * ca), (x + ex * ca - ey * sa, y + ex * sa + ey * ca)],
                    vein, 1.2, alpha)


LEAVES = [(-20, 500, 300, -52, "#1f6a4c"), (60, 520, 260, -78, "#2f8f66"), (-30, 420, 230, -20, "#17523b"),
          (830, -10, 300, 128, "#1f6a4c"), (760, -30, 250, 100, "#2f8f66"), (840, 80, 230, 160, "#17523b"),
          (820, 500, 240, -128, "#236f52"), (-20, -10, 220, 40, "#236f52")]


def _flower(cv, x, y, r, colour="#ff8f70", heart="#ffe08a"):
    for k in range(6):
        a = math.radians(k * 60)
        cv.circle(x + math.cos(a) * r * 0.6, y + math.sin(a) * r * 0.6, r * 0.45, colour)
    cv.circle(x, y, r * 0.34, heart)


def botanic_bg(th):
    cv = Cv(grad([(0, "#0a2a22"), (1, "#06180f")]))
    for x, y, ln, ang, c in LEAVES:
        _leaf(cv, x, y, ln, ang, c, "#0c3327")
    _flower(cv, 706, 410, 22)
    _flower(cv, 96, 92, 16)
    return calm(cv.out(), 0.3, "#06180f")


def botanic_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#0a2a22"), (1, "#06180f")]))
    for k, (x, y, ln, ang, c) in enumerate(LEAVES):
        g = ease(p, k * 0.07, k * 0.07 + 0.35)
        if g > 0.02:
            _leaf(cv, x, y, ln * g, ang + (1 - g) * 30, c, "#0c3327")
    g = ease(p, 0.55, 0.85)
    if g > 0:
        _flower(cv, 400, 210, 54 * g)
    caption(cv, p, "GROWING GREENER", "#d9f7e8", y=330)
    return cv.out()


# --------------------------------------------------------------------------
# 18 atlas
# --------------------------------------------------------------------------

def _compass(cv, x, y, r, needle=0.0, ink="#e0c08a", red="#d8573a", dark="#2a2016"):
    cv.circle(x, y, r, None, outline=ink, width=2)
    cv.circle(x, y, r * 0.86, None, outline=ink, width=1)
    for k in range(16):
        a = math.radians(k * 22.5)
        ln = r * (0.8 if k % 4 == 0 else 0.5 if k % 2 == 0 else 0.3)
        wd = r * 0.09
        tip = (x + math.sin(a) * ln, y - math.cos(a) * ln)
        l_ = (x + math.cos(a) * wd, y + math.sin(a) * wd)
        r_ = (x - math.cos(a) * wd, y - math.sin(a) * wd)
        cv.poly([tip, l_, (x, y)], ink)
        cv.poly([tip, r_, (x, y)], dark)
        cv.line([tip, l_, (x, y), r_, tip], ink, 1)
    a = math.radians(needle)
    n_ = (x + math.sin(a) * r * 0.74, y - math.cos(a) * r * 0.74)
    s_ = (x - math.sin(a) * r * 0.74, y + math.cos(a) * r * 0.74)
    wd = r * 0.07
    side = (math.cos(a) * wd, math.sin(a) * wd)
    cv.poly([n_, (x + side[0], y + side[1]), (x - side[0], y - side[1])], red)
    cv.poly([s_, (x + side[0], y + side[1]), (x - side[0], y - side[1])], "#f3e7cf")
    cv.circle(x, y, r * 0.07, ink)
    cv.text(x, y - r - 14, "N", int(r * 0.2) + 6, ink)


ROUTE = [(70, 400), (150, 330), (250, 350), (330, 270), (440, 300), (520, 210), (610, 230), (690, 150)]


def _route(cv, t, colour="#ff9d6c"):
    pts = _path_part(ROUTE, t)
    for k in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[k], pts[k + 1]
        ln = math.dist((x0, y0), (x1, y1))
        n = max(1, int(ln / 16))
        for j in range(n):
            f0, f1 = j / n, (j + 0.55) / n
            cv.line([(x0 + (x1 - x0) * f0, y0 + (y1 - y0) * f0), (x0 + (x1 - x0) * f1, y0 + (y1 - y0) * f1)], colour, 3)
    cv.circle(ROUTE[0][0], ROUTE[0][1], 7, colour)
    if t >= 1:
        x, y = ROUTE[-1]
        cv.line([(x - 10, y - 10), (x + 10, y + 10)], "#d8573a", 4)
        cv.line([(x - 10, y + 10), (x + 10, y - 10)], "#d8573a", 4)


def _contours(seed, levels):
    rnd = np.random.default_rng(seed).normal(0, 1, (H // 60 + 2, W // 60 + 2)).astype(np.float32)
    f = np.asarray(Image.fromarray(rnd).resize((W, H), Image.BICUBIC))
    f = (f - f.min()) / (f.max() - f.min())
    band = np.floor(f * levels)
    edge = (band != np.roll(band, 1, 0)) | (band != np.roll(band, 1, 1))
    return edge


def atlas_bg(th):
    base = np.asarray(grad([(0, "#3a2c1c"), (1, "#241a10")])).astype(np.float32)
    edge = _contours(18, 14)
    base[edge] = base[edge] * 0.55 + np.array(rgb("#b89a6a"), np.float32) * 0.45
    cv = Cv(Image.fromarray(base.astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.6)))
    _route(cv, 1.0)
    _compass(cv, 660, 300, 78, needle=-12)
    return calm(vignette(cv.out(), 0.5), 0.4, "#1c140b")


def atlas_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#3a2c1c"), (1, "#241a10")]))
    for y in range(60, H, 60):
        cv.line([(0, y), (W, y)], "#4a3a26", 1)
    for x in range(80, W, 80):
        cv.line([(x, 0), (x, H)], "#4a3a26", 1)
    _route(cv, lin(p, 0.15, 0.8))
    swing = 150 * math.exp(-4.2 * p) * math.cos(p * 22)
    _compass(cv, 610, 320, 96, needle=swing)
    caption(cv, p, "ADVENTURE AWAITS", "#f3e7cf", y=444)
    return cv.out()


# --------------------------------------------------------------------------
# 19 electric
# --------------------------------------------------------------------------

BOLT = [(30, -120), (-50, 20), (0, 20), (-30, 120), (56, -30), (4, -30)]


def _traces(cv, seed, n, colour, node, alpha=255):
    r = random.Random(seed)
    for _ in range(n):
        x, y = r.randrange(0, W, 20), r.randrange(0, H, 20)
        pts = [(x, y)]
        for _k in range(r.randint(2, 4)):
            d = r.choice(((1, 0), (0, 1), (1, 1), (1, -1)))
            ln = r.randrange(40, 160, 20)
            x, y = x + d[0] * ln, y + d[1] * ln
            pts.append((x, y))
        cv.line(pts, colour, 1.5, alpha)
        for q in (pts[0], pts[-1]):
            cv.circle(q[0], q[1], 3.5, None, outline=node, width=1.5, alpha=alpha)


def electric_bg(th):
    im = glow(grad([(0, "#06202b"), (1, "#03121a")]), 640, 250, 330, "#0d4a5c", 0.6)
    cv = Cv(im)
    _traces(cv, 19, 46, "#12566b", "#37e6ff")
    cv.line([(640 + x * 1.25, 250 + y * 1.25) for x, y in BOLT + [BOLT[0]]], "#c8ff4d", 3)
    return calm(cv.out(), 0.3, "#03121a")


def electric_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#06202b"), (1, "#03121a")]))
    x0, y0, x1, y1 = 200, 150, 580, 300
    cv.frame(x0, y0, x1, y1, "#37e6ff", 5, radius=16)
    cv.rect(x1 + 4, 195, x1 + 22, 255, "#37e6ff", radius=5)
    lvl = ease(p, 0.0, 0.78)
    n = int(round(lvl * 10))
    for k in range(n):
        c = "#c8ff4d" if n >= 10 else "#37e6ff"
        cv.rect(x0 + 16 + k * 35.2, y0 + 16, x0 + 16 + k * 35.2 + 28, y1 - 16, c, radius=4)
    if n >= 10 and i % 2 == 0 or p > 0.9:
        cv.poly([(390 + x * 0.5, 225 + y * 0.5) for x, y in BOLT], "#06202b")
    cv.text(W / 2, 348, "%d%%" % round(lvl * 100), 34, "#eaffff")
    caption(cv, p, "FULLY CHARGED", "#c8ff4d", y=430, start=0.8)
    return cv.out()


# --------------------------------------------------------------------------
# 20 confetti
# --------------------------------------------------------------------------

CONF = ("#ffd23f", "#ff7ac8", "#4de1c1", "#6aa8ff", "#ff8a4c", "#b18cff")


def _confetti(cv, seed, n, t=None, alpha=255):
    r = random.Random(seed)
    for k in range(n):
        x, y = r.uniform(0, W), r.uniform(0, H)
        c, kind, s, rot = r.choice(CONF), r.randrange(4), r.uniform(8, 20), r.uniform(0, 6.3)
        if t is not None:                                  # burst from the middle
            ang, dist = r.uniform(0, 6.3), r.uniform(60, 470)
            e = 1 - (1 - min(1, t * r.uniform(0.9, 1.6))) ** 2
            x = 400 + math.cos(ang) * dist * e
            y = 240 + math.sin(ang) * dist * e * 0.62 + 120 * t * t
            rot += t * 9
            if t <= 0:
                continue
        if kind == 0:
            cv.circle(x, y, s * 0.5, c, alpha=alpha)
        elif kind == 1:
            cv.poly([(x + math.cos(rot + q * 2.094) * s * 0.7, y + math.sin(rot + q * 2.094) * s * 0.7)
                     for q in range(3)], c, alpha)
        elif kind == 2:
            dx, dy = math.cos(rot) * s, math.sin(rot) * s
            cv.line([(x - dx, y - dy), (x + dx, y + dy)], c, 4, alpha)
        else:
            cv.circle(x, y, s * 0.55, None, outline=c, width=3, alpha=alpha)


def confetti_bg(th):
    cv = Cv(grad([(0, "#3d1f78"), (1, "#22104a")]))
    _confetti(cv, 20, 90, alpha=215)
    return calm(cv.out(), 0.5, "#22104a")


def confetti_boot(th, i):
    p = P(i)
    cv = Cv(grad([(0, "#3d1f78"), (1, "#22104a")]))
    _confetti(cv, 21, 80, t=lin(p, 0.08, 1.0))
    s = ease(p, 0.0, 0.22)
    if s > 0:
        cv.text(W / 2, 232, "LET'S GO!", int(14 + 60 * s), "#ffffff", stroke=5, stroke_fill="#22104a")
    return cv.out()


# --------------------------------------------------------------------------
# the list
# --------------------------------------------------------------------------

_T = [
    Theme("aurora", "Aurora", "Northern lights over dark hills", "#5ef2c0", "#ffd166", ("#0d3440", "#071c26"),
          shape="round", radius=10, deco=("gloss",), bg=aurora_bg, boot=aurora_boot),
    Theme("sunset", "Sunset", "A striped sun, palms and a warm sea", "#ffa15e", "#ffe066", ("#421a40", "#230e2a"),
          shape="pill", bg=sunset_bg, boot=sunset_boot),
    Theme("ocean", "Ocean", "Rolling waves and a small sailing boat", "#4fc3f7", "#ffcc80", ("#0a3a58", "#052238"),
          shape="round", radius=14, deco=("shade",), bg=ocean_bg, boot=ocean_boot),
    Theme("forest", "Forest", "Misty pine hills at dusk", "#9fdc78", "#f2c14e", ("#173822", "#0b2013"),
          shape="leaf", radius=14, bg=forest_bg, boot=forest_boot),
    Theme("desert", "Desert", "Dunes, a low sun and cacti", "#f5ab66", "#7fe0cc", ("#52291a", "#30160d"),
          shape="bevel", radius=7, bg=desert_bg, boot=desert_boot),
    Theme("sakura", "Sakura", "Cherry blossom and falling petals", "#ff9ec4", "#ffe8a3", ("#43203a", "#261223"),
          shape="round", radius=16, bg=sakura_bg, boot=sakura_boot),
    Theme("deco", "Deco gold", "Black and gold, a 1920s sunburst", "#d9b25c", "#f6e7b0", ("#1b1b1b", "#080808"),
          shape="ticket", radius=7, deco=("double",), bg=deco_bg, boot=deco_boot),
    Theme("carbon", "Carbon", "Carbon weave and red racing stripes", "#ff453a", "#ffd60a", ("#232325", "#0d0d0e"),
          shape="slant", radius=9, deco=("underline",), bg=carbon_bg, boot=carbon_boot),
    Theme("alpine", "Alpine", "Snowy peaks at dawn", "#a8d0ff", "#ffb36b", ("#1e3050", "#101b2e"),
          shape="tab", radius=9, deco=("topline",), bg=alpine_bg, boot=alpine_boot),
    Theme("cosmos", "Cosmos", "Stars, a ringed planet and a rocket", "#b99bff", "#ffd27d", ("#21164a", "#100a26"),
          shape="hex", radius=10, bg=cosmos_bg, boot=cosmos_boot),
    Theme("blueprint", "Blueprint", "A technical drawing of a hatchback", "#d6e9ff", "#ffd24a", ("#12458a", "#0b3168"),
          shape="square", radius=0, deco=("double",), bg=blueprint_bg, boot=blueprint_boot),
    Theme("pixel", "Pixel", "An 8-bit night drive", "#7be36b", "#ffe14d", ("#30346a", "#1c1e44"),
          shape="pixel", radius=8, border=3, bg=pixel_bg, boot=pixel_boot),
    Theme("walnut", "Walnut", "Wood grain and brass dials", "#dcae74", "#f3e2b8", ("#412918", "#25160c"),
          shape="round", radius=6, deco=("gloss", "double"), bg=walnut_bg, boot=walnut_boot),
    Theme("vinyl", "Vinyl", "A spinning record and an equaliser", "#ff7a59", "#ffd9a0", ("#3a1424", "#1c0a12"),
          shape="pill", deco=("shade",), bg=vinyl_bg, boot=vinyl_boot),
    Theme("neon", "Neon city", "A skyline at night in pink and cyan", "#ff5fdc", "#6ff5ff", ("#211248", "#0f0926"),
          shape="cut", radius=9, bg=neon_bg, boot=neon_boot),
    Theme("frost", "Frost", "Snow crystals and a quiet snowfall", "#c4ecff", "#ffe9a8", ("#274760", "#152a3d"),
          shape="bevel", radius=10, deco=("gloss",), bg=frost_bg, boot=frost_boot),
    Theme("botanic", "Botanic", "Big tropical leaves and a coral flower", "#7fdcb0", "#ff9d80", ("#103a2e", "#08221a"),
          shape="leaf", radius=18, bg=botanic_bg, boot=botanic_boot),
    Theme("atlas", "Atlas", "An old map: contour lines and a compass", "#e0c08a", "#ff9d6c", ("#43362a", "#281f15"),
          shape="ticket", radius=6, bg=atlas_bg, boot=atlas_boot),
    Theme("electric", "Electric", "Circuit traces and a charging battery", "#37e6ff", "#c8ff4d", ("#0d3140", "#061b24"),
          shape="bevel", radius=8, deco=("topline",), bg=electric_bg, boot=electric_boot),
    Theme("confetti", "Confetti", "A party in six colours", "#ffd23f", "#ff7ac8", ("#44247e", "#291352"),
          shape="round", radius=18, deco=("shade",), border=3, bg=confetti_bg, boot=confetti_boot),
]
THEMES = {t.name: t for t in _T}
