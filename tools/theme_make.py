#!/usr/bin/env python3
"""Ready-made themes for the ZE0 2011 head unit: menu skin + boot animation.

Every theme of ``tools/theme_defs.py`` is drawn by this program; nothing but
the theme's definition is stored.  A theme is

* the pictures of ``skins/green-grid/`` (this project's own drawings) redrawn:
  buttons, list rows, pop-up boxes and scroll buttons get the theme's shape
  and colours, icons and gauges get its colours, and the 800 x 480 background
  and the title/help bars are the theme's own drawing;
* a tint for every other picture of the factory skin
  (``skin_recolour.py --tint``: factory blue -> the theme's main colour,
  factory orange -> its accent);
* a boot animation of 35 frames (400 ms, 33 x 70 ms, 2,290 ms).

Usage::

    python3 tools/theme_make.py list
    python3 tools/theme_make.py build NAME -o DIR        # pictures + boot frames
    python3 tools/theme_make.py apply NAME CARD.img --factory-skn factory.skn
    python3 tools/theme_make.py sheet NAME -o PNG        # quick look without a card
    python3 tools/theme_make.py frames NAME -o PNG       # the boot frames on one sheet
    python3 tools/theme_make.py match NAME SHOT.png ...  # which boot frame a screenshot shows

``apply`` keeps the card's skin in ``factory.skn`` if that file does not exist
yet (so run the first ``apply`` on a card with the factory skin), then writes
the theme's skin and boot animation into the card image.

Needs Pillow (10.1 or newer, for its built-in scalable font) and numpy.
The text colours of the menus are not pictures and cannot be changed: labels
stay white, titles pale blue, selected rows dark orange.  That is why every
theme keeps dark buttons and a pale "selected" fill.
"""
import argparse
import math
import os
import subprocess
import sys
import tempfile

try:
    import numpy as np
    from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
    NEED = ""
except ImportError as _e:                      # the self-test and --help still answer
    np = Image = None
    NEED = "needs Pillow and numpy (%s)" % _e

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
MASTER = os.path.join(REPO, "skins", "green-grid")
W, H = 800, 480
N_FRAMES = 35
DURATIONS = [400] + [70] * 33 + [2290]
OPNG_LIMIT = 4197888
SS = 4          # supersampling of redrawn shapes


# --------------------------------------------------------------------------
# colours
# --------------------------------------------------------------------------

def rgb(c):
    """'#rrggbb' or a tuple -> (r, g, b)."""
    if isinstance(c, str):
        c = c.lstrip("#")
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(int(x) for x in c[:3])


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


WHITE, BLACK = (255, 255, 255), (0, 0, 0)


class Theme:
    """Colours, shape and drawings of one theme (see theme_defs.py)."""

    def __init__(self, name, title, blurb, primary, accent, panel, shape="round",
                 radius=10, border=2, deco=(), press=None, select=None, ink=None,
                 bar=0.45, bg=None, boot=None, tint=None):
        self.name, self.title, self.blurb = name, title, blurb
        self.primary, self.accent = rgb(primary), rgb(accent)
        self.panel = tuple(rgb(c) for c in panel)                  # button fill, top and bottom
        self.press = tuple(rgb(c) for c in press) if press else (
            mix(self.primary, BLACK, 0.35), mix(self.primary, BLACK, 0.55))
        self.select = tuple(rgb(c) for c in select) if select else (
            mix(self.accent, WHITE, 0.70), mix(self.accent, WHITE, 0.35))
        self.ink = rgb(ink) if ink else mix(self.primary, WHITE, 0.8)
        self.shape, self.radius, self.border, self.deco = shape, radius, border, tuple(deco)
        self.bar = bar
        self.bg_fn, self.boot_fn = bg, boot
        self.tint = tint or (self.primary, self.accent)

    # ---- generic colour map of a green-grid picture --------------------
    def remap(self, im):
        """Green -> the theme's main colour, yellow -> its accent, grey -> its ink."""
        a = np.asarray(im.convert("RGBA")).astype(np.float32)
        c = a[..., :3] / 255.0
        mx, mn = c.max(-1), c.min(-1)
        d = mx - mn
        s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
        r, g, b = c[..., 0], c[..., 1], c[..., 2]
        dd = np.maximum(d, 1e-6)
        hue = np.where(mx == r, ((g - b) / dd) % 6, np.where(mx == g, (b - r) / dd + 2, (r - g) / dd + 4)) * 60
        v = mx
        out = np.empty_like(c)
        xs = [0.0, 0.10, 0.36, 0.60, 1.0]
        ramp = [BLACK, self.panel[0], mix(self.primary, BLACK, 0.6), self.press[0], self.primary]
        acc = np.array(self.accent, np.float32) / 255
        ink = np.array(self.ink, np.float32) / 255
        sm = np.clip(s / 0.8, 0, 1)
        for i in range(3):
            green = np.interp(v, xs, [q[i] / 255 for q in ramp]) * sm + v * (1 - sm)
            yellow = acc[i] * v * sm + v * (1 - sm)
            neutral = ink[i] * v
            out[..., i] = np.where(s <= 0.25, neutral,
                                   np.where((hue >= 75) & (hue < 200), green,
                                            np.where((hue >= 25) & (hue < 75), yellow, c[..., i])))
        res = np.dstack([np.clip(out * 255 + 0.5, 0, 255), a[..., 3]]).astype(np.uint8)
        return Image.fromarray(res, "RGBA")

    def remap1(self, col):
        return self.remap(Image.new("RGBA", (1, 1), tuple(col[:3]) + (255,))).getpixel((0, 0))[:3]

    # ---- state of a button from its green-grid colours -----------------
    def state(self, border, fill):
        """(border colour, fill top, fill bottom) of the theme for a master's colours."""
        def hsv(col):
            c = [x / 255 for x in col[:3]]
            mx, mn = max(c), min(c)
            s = (mx - mn) / mx if mx else 0
            if mx == mn:
                h = 0
            elif mx == c[0]:
                h = ((c[1] - c[2]) / (mx - mn)) % 6
            elif mx == c[1]:
                h = (c[2] - c[0]) / (mx - mn) + 2
            else:
                h = (c[0] - c[1]) / (mx - mn) + 4
            return h * 60, s, mx
        fh, fs, fv = hsv(fill)
        bh, bs, bv = hsv(border)
        if fs > 0.25 and 25 <= fh < 75 and fv > 0.5:            # selected: pale fill, accent frame
            return self.accent, self.select[0], self.select[1]
        if fs > 0.25 and fv > 0.3:                               # pressed
            return self.ink, self.press[0], self.press[1]
        if fs <= 0.25 and fv > 0.3:                              # grey: disabled / light
            g1, g2 = self.remap1(fill), self.remap1(mix(fill, BLACK, 0.12))
            return self.remap1(border), g1, g2
        if bs > 0.25 and 25 <= bh < 75:                          # focus: accent frame
            return self.accent, self.panel[0], self.panel[1]
        if bv > 0.8:
            return self.primary, self.panel[0], self.panel[1]
        # dim frame = a button that cannot be used: its text is a fixed dark blue, so the fill is lighter
        return (mix(self.primary, self.panel[1], 0.5), mix(self.panel[0], self.ink, 0.30),
                mix(self.panel[1], self.ink, 0.24))


# --------------------------------------------------------------------------
# shapes
# --------------------------------------------------------------------------

def shape_mask(w, h, style, ext):
    """Mask (mode L, SS times larger) of a button shape; `ext` = corner extent in px."""
    ws, hs, e = w * SS, h * SS, max(0, ext) * SS
    e = min(e, hs // 2)
    m = Image.new("L", (ws, hs), 0)
    d = ImageDraw.Draw(m)
    x1, y1 = ws - 1, hs - 1
    if style == "square" or e == 0:
        d.rectangle([0, 0, x1, y1], fill=255)
    elif style in ("round", "pill"):
        d.rounded_rectangle([0, 0, x1, y1], radius=e, fill=255)
    elif style == "leaf":
        d.rounded_rectangle([0, 0, x1, y1], radius=e, fill=255, corners=(True, False, True, False))
    elif style == "tab":
        d.rounded_rectangle([0, 0, x1, y1], radius=e, fill=255, corners=(True, True, False, False))
    elif style == "cut":
        d.polygon([(e, 0), (x1, 0), (x1, y1 - e), (x1 - e, y1), (0, y1), (0, e)], fill=255)
    elif style == "bevel":
        d.polygon([(e, 0), (x1 - e, 0), (x1, e), (x1, y1 - e), (x1 - e, y1), (e, y1), (0, y1 - e), (0, e)],
                  fill=255)
    elif style == "slant":
        d.polygon([(e, 0), (x1, 0), (x1 - e, y1), (0, y1)], fill=255)
    elif style == "hex":
        d.polygon([(e, 0), (x1 - e, 0), (x1, hs // 2), (x1 - e, y1), (e, y1), (0, hs // 2)], fill=255)
    elif style == "ticket":
        d.rectangle([0, 0, x1, y1], fill=255)
        for cx, cy in ((0, 0), (x1, 0), (0, y1), (x1, y1)):
            d.ellipse([cx - e, cy - e, cx + e, cy + e], fill=0)
    elif style == "pixel":
        d.rectangle([0, 0, x1, y1], fill=255)
        p = max(SS, e // 2)
        for sx, sy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            for bw_, bh_ in ((2 * p, p), (p, 2 * p)):
                xa = 0 if not sx else ws - bw_
                ya = 0 if not sy else hs - bh_
                d.rectangle([xa, ya, xa + bw_ - 1, ya + bh_ - 1], fill=0)
    else:
        raise ValueError("shape %r" % style)
    return m


def erode(mask, px):
    """The mask shrunk by px pixels (a square brush; the picture's edge counts as outside)."""
    n = int(round(px * SS))
    if n <= 0:
        return mask
    a = np.pad(np.asarray(mask), n, constant_values=0)
    out = a.copy()
    for k in range(1, n + 1):                       # rows, then columns
        out[:, k:] = np.minimum(out[:, k:], a[:, :-k])
        out[:, :-k] = np.minimum(out[:, :-k], a[:, k:])
    a = out.copy()
    for k in range(1, n + 1):
        out[k:, :] = np.minimum(out[k:, :], a[:-k, :])
        out[:-k, :] = np.minimum(out[:-k, :], a[k:, :])
    return Image.fromarray(out[n:-n, n:-n], "L")


def vgrad_img(w, h, top, bottom):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    a = np.array(rgb(top), np.float32) * (1 - t) + np.array(rgb(bottom), np.float32) * t
    return Image.fromarray(np.broadcast_to(a, (h, w, 3)).astype(np.uint8).copy(), "RGB")


def draw_shape(th, w, h, border, top, bottom, ext, style=None, bw=None, deco=None):
    """A button of the theme's shape, w x h, RGBA."""
    style = style or th.shape
    bw = th.border if bw is None else bw
    deco = th.deco if deco is None else deco
    outer = shape_mask(w, h, style, ext)
    inner = erode(outer, bw)
    ws, hs = outer.size
    col = vgrad_img(ws, hs, top, bottom)
    if "gloss" in deco:                      # a soft highlight that fades out towards the middle
        t = np.clip(1 - np.arange(hs, dtype=np.float32) / (hs * 0.5), 0, 1) * 46
        g = Image.fromarray(np.broadcast_to(t[:, None], (hs, ws)).astype(np.uint8).copy(), "L")
        col = Image.composite(Image.new("RGB", (ws, hs), WHITE), col, g)
    if "shade" in deco:                      # darker lower edge, a soft 3D feel
        g = Image.new("L", (ws, hs), 0)
        ImageDraw.Draw(g).rectangle([0, int(hs * 0.82), ws, hs], fill=60)
        col = Image.composite(Image.new("RGB", (ws, hs), BLACK), col, g)
    if "underline" in deco:
        ImageDraw.Draw(col).rectangle([0, hs - (bw + 3) * SS, ws, hs], fill=tuple(border))
    if "topline" in deco:
        ImageDraw.Draw(col).rectangle([0, 0, ws, (bw + 2) * SS], fill=tuple(border))
    bcol = Image.new("RGB", (ws, hs), tuple(border))
    if "double" in deco:                     # a second thin frame inside
        ring = ImageChops.subtract(erode(outer, bw + 2), erode(outer, bw + 3))
        col = Image.composite(Image.new("RGB", (ws, hs), mix(border, top, 0.25)), col, ring)
    pic = Image.composite(col, bcol, inner)
    out = pic.resize((w, h), Image.LANCZOS).convert("RGBA")
    out.putalpha(outer.resize((w, h), Image.LANCZOS))
    return out


# --------------------------------------------------------------------------
# the skin pictures
# --------------------------------------------------------------------------

SINGLE_GLYPH = {(55, 56), (55, 57), (117, 51)}                # scroll buttons, BACK
SINGLE_PLAIN = {(64, 48), (64, 89)}                           # map ZOOM, compass panel
ICONS = {(32, 32), (42, 42), (96, 60), (144, 104), (148, 65), (113, 66), (140, 82), (168, 184)}
BARS = {790: 0, 725: 405, 726: 428}                           # picture -> y on the screen


def masters():
    out = {}
    for f in sorted(os.listdir(MASTER)):
        if f.endswith(".png") and f[:4].isdigit():
            out[int(f[:4])] = Image.open(os.path.join(MASTER, f))
    return out


def bbox_alpha(im):
    return im.getchannel("A").point(lambda x: 255 if x > 8 else 0).getbbox()


def master_colours(im, box, col_x):
    """(border, fill) colours of a master picture: sampled on the column col_x."""
    x0, y0, x1, y1 = box
    px = im.load()
    border = px[col_x, y0][:3]
    fill = px[col_x, (y0 + y1) // 2][:3]
    return border, fill


def redraw_triple(th, ims):
    """Left, middle and right slice of one button state, redrawn."""
    widths = [i.width for i in ims]
    h = ims[0].height
    comp = Image.new("RGBA", (sum(widths), h), (0, 0, 0, 0))
    x = 0
    for i in ims:
        comp.paste(i.convert("RGBA"), (x, 0))
        x += i.width
    box = bbox_alpha(comp)
    if not box:
        return [i.convert("RGBA") for i in ims]
    mid = widths[0] + widths[1] // 2
    border, fill = master_colours(comp, box, mid)
    b, top, bottom = th.state(border, fill)
    bw_, bh_ = box[2] - box[0], box[3] - box[1]
    left_room = widths[0] - box[0]
    right_room = box[2] - widths[0] - widths[1]
    ext = max(0, min(th.radius if th.shape != "pill" else 999, left_room - 1, right_room - 1, bh_ // 2))
    new = Image.new("RGBA", comp.size, (0, 0, 0, 0))
    new.paste(draw_shape(th, bw_, bh_, b, top, bottom, ext), box[:2])
    colm = new.crop((mid, 0, mid + 1, h))
    for xx in range(widths[0], widths[0] + widths[1]):
        new.paste(colm, (xx, 0))
    out, x = [], 0
    for wd in widths:
        out.append(new.crop((x, 0, x + wd, h)))
        x += wd
    return out


def redraw_single(th, im, glyph):
    im = im.convert("RGBA")
    box = bbox_alpha(im)
    w, h = box[2] - box[0], box[3] - box[1]
    border, fill = master_colours(im, box, box[0] + w // 2 if not glyph else box[0] + w - 14)
    if glyph:                                    # the chevron/arrow may sit on the centre column
        fill = im.getpixel((box[0] + w - 14, box[1] + h // 2))[:3]
    b, top, bottom = th.state(border, fill)
    ext = min(th.radius if th.shape != "pill" else 999, h // 2, 16)
    new = Image.new("RGBA", im.size, (0, 0, 0, 0))
    new.paste(draw_shape(th, w, h, b, top, bottom, ext), box[:2])
    if glyph:
        a = np.asarray(im).astype(np.int32)
        inset = 7
        reg = a[box[1] + inset:box[3] - inset, box[0] + inset:box[2] - inset, :3]
        med = np.median(reg, axis=1, keepdims=True)
        dist = np.abs(reg - med).sum(-1)
        m = np.clip(dist / 90.0, 0, 1)
        rh, rw = m.shape
        yy, xx = np.mgrid[0:rh, 0:rw]
        c = 9                                    # the master's cut corners are not a glyph
        m[(xx + yy < c) | ((rw - 1 - xx) + (rh - 1 - yy) < c)] = 0
        mask = Image.new("L", im.size, 0)
        mask.paste(Image.fromarray((m * 255).astype(np.uint8), "L"), (box[0] + inset, box[1] + inset))
        # glyph colour: light on dark fills, dark on pale ones
        lum = sum(top) / 3
        gcol = b if lum < 150 else mix(th.panel[1], BLACK, 0.2)
        new = Image.composite(Image.new("RGBA", im.size, tuple(gcol) + (255,)), new,
                              ImageChops.multiply(mask, new.getchannel("A")))
    return new


def panel_box(th, im):
    """Pop-up message box."""
    im = im.convert("RGBA")
    w, h = im.size
    ext = min(max(th.radius, 6) * 2 if th.shape not in ("square",) else 0, 28)
    style = th.shape if th.shape not in ("pill", "slant", "hex") else "round"
    box = draw_shape(th, w, h, th.primary, mix(th.panel[0], BLACK, 0.25), th.panel[1], ext, style=style,
                     deco=tuple(x for x in th.deco if x in ("double",)))
    d = ImageDraw.Draw(box)
    d.rectangle([ext + 14, 0, ext + 78, th.border], fill=tuple(th.accent) + (255,))
    return box


BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def dither5(im):
    """Ordered dither to 5 bits per colour: the background is stored as ARGB1555."""
    a = np.asarray(im.convert("RGB")).astype(np.float32)
    thr = np.tile(np.array(BAYER, np.float32), (a.shape[0] // 4 + 1, a.shape[1] // 4 + 1))[:a.shape[0], :a.shape[1], None] / 2.0
    q = np.floor((a * (248.0 / 255.0) + thr) / 8.0) * 8.0
    return Image.fromarray(np.clip(q, 0, 248).astype(np.uint8), "RGB")


def skin_pictures(th, bg=None):
    """{number: RGBA/RGB image} of the theme."""
    src = masters()
    bg = bg or th.bg_fn(th).convert("RGB")
    out = {}
    nums = sorted(src)
    used = set()
    for n in nums:
        im = src[n]
        size = im.size
        if n == 381:
            out[n] = dither5(bg)
        elif n in BARS:
            y = BARS[n]
            crop = bg.crop((0, y, W, y + size[1]))
            dark = Image.blend(crop, Image.new("RGB", crop.size, mix(th.panel[1], BLACK, 0.5)), 1 - th.bar)
            dark = dark.filter(ImageFilter.GaussianBlur(3))
            d = ImageDraw.Draw(dark)
            edge = mix(th.primary, BLACK, 0.45)
            if n == 790:
                d.line([(0, size[1] - 1), (W, size[1] - 1)], fill=edge)
            else:
                d.line([(0, 0), (W, 0)], fill=edge)
            out[n] = dark.convert("RGBA")
        elif n == 791:                                         # title line
            line = Image.new("RGBA", size, (0, 0, 0, 0))
            d = ImageDraw.Draw(line)
            d.rectangle([0, 6, 150, 8], fill=tuple(th.accent) + (255,))
            for x in range(160, W):
                a = int(255 * (1 - (x - 160) / (W - 160)) ** 1.5)
                d.line([(x, 7), (x, 8)], fill=tuple(th.primary) + (a,))
            out[n] = line
        elif size[0] >= 600:
            out[n] = panel_box(th, im)
        elif size in SINGLE_GLYPH:
            out[n] = redraw_single(th, im, True)
        elif size in SINGLE_PLAIN:
            out[n] = redraw_single(th, im, False)
        elif size in ICONS:
            out[n] = th.remap(im)
    rest = [n for n in nums if n not in out]
    i = 0
    while i < len(rest):
        n = rest[i]
        if i + 2 < len(rest) and rest[i + 1] == n + 1 and rest[i + 2] == n + 2 \
                and src[n].height == src[n + 1].height == src[n + 2].height:
            for k, im in enumerate(redraw_triple(th, [src[n], src[n + 1], src[n + 2]])):
                out[n + k] = im
            i += 3
        else:
            out[n] = th.remap(src[n])
            used.add(n)
            i += 1
    return out


# --------------------------------------------------------------------------
# boot animation
# --------------------------------------------------------------------------

def rle_bytes(a565):
    """Size of one frame in the OPNG run-length coding (numpy estimate)."""
    flat = a565.ravel()
    edge = np.flatnonzero(np.diff(flat)) + 1
    starts = np.concatenate(([0], edge))
    lens = np.diff(np.concatenate((starts, [flat.size])))
    singles = int((lens == 1).sum())
    runs = lens[lens > 1]
    return singles * 2 + int(np.ceil(runs / 1023).sum()) * 4


def to565(im):
    a = np.asarray(im.convert("RGB")).astype(np.uint16)
    return (a[..., 0] >> 3 << 11) | (a[..., 1] >> 2 << 5) | (a[..., 2] >> 3)


def posterize(im, bits):
    if bits >= 8:
        return im
    a = np.asarray(im.convert("RGB"))
    sh = 8 - bits
    q = (a >> sh).astype(np.float32) * (255.0 / ((1 << bits) - 1))
    return Image.fromarray(q.astype(np.uint8), "RGB")


def boot_frames(th):
    """35 RGB frames that fit the unit's limit (colours are reduced until they do)."""
    raw = [th.boot_fn(th, i).convert("RGB") for i in range(N_FRAMES)]
    for bits in (8, 6, 5, 4, 3):
        frames = [posterize(f, bits) for f in raw]
        size = 0x50 + sum(16 + rle_bytes(to565(f)) for f in frames)
        if size <= OPNG_LIMIT - 200000:
            return frames, size, bits
    raise SystemExit("%s: boot animation does not fit (%d B)" % (th.name, size))


def opng_file(frames, like):
    sys.path.insert(0, HERE)
    import opng
    packed = []
    for f, d in zip(frames, DURATIONS):
        a = to565(f)
        packed.append((opng.frame_pack(a.ravel().tolist()), d))
    return opng.build(like, packed)


# --------------------------------------------------------------------------
# commands
# --------------------------------------------------------------------------

def themes():
    sys.path.insert(0, HERE)
    import theme_defs
    return theme_defs.THEMES


def get(name):
    ths = themes()
    if name not in ths:
        raise SystemExit("no theme %r; try: %s" % (name, " ".join(ths)))
    return ths[name]


def write_build(th, out, like=None, boot=True):
    os.makedirs(out, exist_ok=True)
    pics = skin_pictures(th)
    for n, im in pics.items():
        im.save(os.path.join(out, "%04d.png" % n))
    texts = os.path.join(MASTER, "texts.tsv")
    if os.path.exists(texts):
        with open(texts, "rb") as f, open(os.path.join(out, "texts.tsv"), "wb") as g:
            g.write(f.read())
    info = "%s: %d pictures" % (th.name, len(pics))
    if boot:
        frames, size, bits = boot_frames(th)
        fd = os.path.join(out, "boot", "frames")
        os.makedirs(fd, exist_ok=True)
        for i, f in enumerate(frames):
            f.save(os.path.join(fd, "f%02d.png" % i))
        info += ", boot animation about %d B (%d bits per colour)" % (size, bits)
        if like:
            data = opng_file(frames, like)
            if len(data) > OPNG_LIMIT:
                raise SystemExit("boot animation is %d B, the unit loads %d" % (len(data), OPNG_LIMIT))
            with open(os.path.join(out, "boot", "OIXXEVNI.001"), "wb") as f:
                f.write(data)
    print(info)
    return pics


def hexs(c):
    return "%02x%02x%02x" % tuple(c)


def cmd_list(args):
    for name, th in themes().items():
        print("%-14s %s. %s" % (name, th.title, th.blurb))


def cmd_build(args):
    like = open(args.like, "rb").read() if args.like else None
    for name in (list(themes()) if args.name == "all" else [args.name]):
        out = os.path.join(args.output, name) if args.name == "all" else args.output
        write_build(get(name), out, like, boot=not args.no_boot)


def cmd_apply(args):
    th = get(args.name)
    sys.path.insert(0, HERE)
    import opng
    py = sys.executable
    recolour = os.path.join(HERE, "skin_recolour.py")
    if not os.path.exists(args.factory_skn):
        subprocess.check_call([py, recolour, args.image, "--save-skn", args.factory_skn])
        print("kept the card's skin in", args.factory_skn)
    like = opng.raw_read(args.image)
    if args.factory_anim and not os.path.exists(args.factory_anim):
        with open(args.factory_anim, "wb") as f:
            f.write(like)
        print("kept the card's boot animation in", args.factory_anim)
    with tempfile.TemporaryDirectory() as tmp:
        write_build(th, tmp, like, boot=not args.no_boot)
        cmd = [py, recolour, args.image, "--from-skn", args.factory_skn,
               "--tint", "%s,%s" % (hexs(th.tint[0]), hexs(th.tint[1])), "--replace", tmp, "--write"]
        if args.no_texts:
            cmd.append("--no-texts")
        subprocess.check_call(cmd)
        if not args.no_boot:
            subprocess.check_call([py, os.path.join(HERE, "opng.py"), "card", args.image,
                                   "--write", os.path.join(tmp, "boot", "OIXXEVNI.001")])
    print("theme %s written to %s" % (th.name, args.image))


def mock_menu(th, pics):
    """A rough MENU screen from the pictures (layout by eye; the emulator is the real check)."""
    scr = pics[381].convert("RGBA").copy()
    scr.alpha_composite(pics[790], (0, 0))
    scr.alpha_composite(pics[791], (0, 50))

    def button(first, x, y, width):
        l, m, r = pics[first], pics[first + 1], pics[first + 2]
        scr.alpha_composite(l, (x, y))
        mw = width - l.width - r.width
        scr.alpha_composite(m.resize((mw, m.height)), (x + l.width, y))
        scr.alpha_composite(r, (x + l.width + mw, y))
    xs = [24, 216, 408, 600]
    for k, x in enumerate(xs):
        button(2629 if k else 2635, x, 80, 178)
        ic = pics[2660 + k]
        scr.alpha_composite(ic, (x + 17, 100))
    button(2644, 24, 290, 370)
    button(2650, 408, 290, 370)
    button(57, 24, 400, 250)
    button(72, 290, 400, 250)
    scr.alpha_composite(pics[793], (660, 410))
    scr.alpha_composite(pics[79], (560, 402))
    return scr.convert("RGB")


def cmd_sheet(args):
    names = list(themes()) if args.name == "all" else [args.name]
    cols = 4 if len(names) > 3 else len(names)
    rows = (len(names) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * W, rows * H), BLACK)
    for k, name in enumerate(names):
        th = get(name)
        scr = mock_menu(th, skin_pictures(th))
        ImageDraw.Draw(scr).text((20, 14), th.title, fill=(200, 220, 255), font=ImageFont.load_default(26))
        sheet.paste(scr, ((k % cols) * W, (k // cols) * H))
    sheet.save(args.output)
    print("wrote", args.output)


def cmd_frames(args):
    """Contact sheet of a theme's boot frames (every 3rd)."""
    th = get(args.name)
    frames, size, bits = boot_frames(th)
    pick = list(range(0, N_FRAMES, 3))[:11] + [N_FRAMES - 1]
    sheet = Image.new("RGB", (4 * 400, 3 * 240))
    for k, i in enumerate(pick):
        sheet.paste(frames[i].resize((400, 240)), ((k % 4) * 400, (k // 4) * 240))
    sheet.save(args.output)
    print("%s: about %d B, %d bits; wrote %s" % (th.name, size, bits, args.output))


def cmd_match(args):
    """Which boot frame does each screenshot show?  (mean difference per channel at 200 x 120)"""
    th = get(args.name)
    frames, _, _ = boot_frames(th)
    small = [np.asarray(f.resize((200, 120))).astype(np.int16) for f in frames]
    seen = set()
    for path in args.shots:
        a = np.asarray(Image.open(path).convert("RGB").resize((200, 120))).astype(np.int16)
        errs = [float(np.abs(a - x).mean()) for x in small]
        i = max(k for k, e in enumerate(errs) if e <= min(errs) + 0.01)   # equal frames: the last one
        hit = errs[i] < args.limit and a.max() > 24
        if hit:
            seen.add(i)
        print("%s: %s" % (path, "frame %02d (difference %.2f)" % (i, errs[i]) if hit else "no boot frame"))
    print("%s: %d different frames seen, the last one is f%02d" % (th.name, len(seen), max(seen) if seen else -1))
    return 0 if seen else 1


def selftest():
    """Draws one theme and checks what the card tools rely on."""
    if NEED:
        print("selftest: SKIP,", NEED)
        return 0
    ok = True

    def check(name, cond):
        nonlocal ok
        print("  %-66s %s" % (name, "PASS" if cond else "FAIL"))
        ok = ok and bool(cond)
    ths = themes()
    check("20 themes, each with a background and a boot animation",
          len(ths) == 20 and all(t.bg_fn and t.boot_fn for t in ths.values()))
    th = ths["aurora"]
    src = masters()
    pics = skin_pictures(th)
    check("a picture for every green-grid picture, same sizes",
          set(pics) == set(src) and all(pics[n].size == src[n].size for n in src))
    check("every picture but the background has an alpha channel",
          all(im.mode == "RGBA" for n, im in pics.items() if n != 381))
    bg = np.asarray(pics[381])
    check("the background is 800 x 480 and already 5 bits per colour", bg.shape == (H, W, 3) and not (bg & 7).any())
    mid = np.asarray(pics[2630])
    check("the stretched middle slice of a button is the same in every column", (mid == mid[:, :1]).all())
    l, r, m_ = (np.asarray(pics[n]).astype(int) for n in (2629, 2631, 2630))
    check("left and right slices meet the middle slice (within 4 of 255)",
          np.abs(l[:, -1] - m_[:, 0]).max() <= 4 and np.abs(r[:, 0] - m_[:, -1]).max() <= 4)
    a = np.asarray(draw_shape(th, 60, 40, (255, 0, 0), (0, 0, 60), (0, 0, 20), 8))
    check("a redrawn button: red frame at the edge, blue fill inside, clear corner",
          a[20, 0, 0] > 200 and a[20, 30, 2] > 15 and a[20, 30, 0] < 30 and a[0, 0, 3] < 40)
    check("tint remap: green master colour becomes the theme's main colour",
          max(abs(x - y) for x, y in zip(th.remap1((60, 255, 120)), th.primary)) < 12)
    flat = np.zeros((H, W), np.uint16)
    flat[:, 400:] = 0x1234
    check("run-length size estimate of a two-colour frame", rle_bytes(flat) == H * 2 * 4)
    frames, size, bits = boot_frames(th)
    check("35 boot frames of 800 x 480 under the unit's limit",
          len(frames) == N_FRAMES and all(f.size == (W, H) for f in frames) and size < OPNG_LIMIT)
    sys.path.insert(0, HERE)
    import opng
    px = to565(frames[-1]).ravel().tolist()
    back = opng.frame_pixels(opng.frame_pack(px))
    check("a packed frame unpacks to the same picture (single pixels lose the lowest green bit)",
          len(back) == len(px) and all((x & ~0x20) == (y & ~0x20) for x, y in zip(px, back)))
    check("the size estimate is close to the packed size", abs(len(opng.frame_pack(px)) - rle_bytes(to565(frames[-1]))) < 4096)
    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None):
    if argv is None and "--selftest" in sys.argv[1:] or argv and "--selftest" in argv:
        return selftest()
    if NEED:
        raise SystemExit("theme_make.py " + NEED)
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0], epilog="--selftest runs the self-test")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list", help="names of the themes").set_defaults(fn=cmd_list)
    p = sub.add_parser("build", help="write a theme's pictures and boot frames into a folder")
    p.add_argument("name", help="theme name, or 'all'")
    p.add_argument("-o", "--output", required=True)
    p.add_argument("--like", help="a factory boot animation file: also write boot/OIXXEVNI.001")
    p.add_argument("--no-boot", action="store_true")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("apply", help="write a theme into a card image")
    p.add_argument("name")
    p.add_argument("image", help="card image (a copy of your card)")
    p.add_argument("--factory-skn", required=True,
                   help="the factory skin: read if the file exists, else saved from the card first")
    p.add_argument("--factory-anim", help="keep the card's boot animation here if the file does not exist")
    p.add_argument("--no-boot", action="store_true", help="leave the boot animation alone")
    p.add_argument("--no-texts", action="store_true", help="do not write the kWh/100 km labels")
    p.set_defaults(fn=cmd_apply)
    p = sub.add_parser("sheet", help="rough MENU mock-up, no card needed")
    p.add_argument("name", help="theme name, or 'all'")
    p.add_argument("-o", "--output", required=True)
    p.set_defaults(fn=cmd_sheet)
    p = sub.add_parser("match", help="tell which boot frame each emulator screenshot shows")
    p.add_argument("name")
    p.add_argument("shots", nargs="+")
    p.add_argument("--limit", type=float, default=6.0)
    p.set_defaults(fn=cmd_match)
    p = sub.add_parser("frames", help="contact sheet of the boot frames")
    p.add_argument("name")
    p.add_argument("-o", "--output", required=True)
    p.set_defaults(fn=cmd_frames)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
