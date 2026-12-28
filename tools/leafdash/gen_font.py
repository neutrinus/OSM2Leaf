#!/usr/bin/env python3
"""gen_font.py -> fonts.h : czcionki bitmapowe (alfa 4 bity) dla ekranu nawigacji, z TTF B612."""
import os
from PIL import Image, ImageDraw, ImageFont
T = os.environ.get('B612_TTF', 'b612/fonts/ttf/')     # directory with the B612 .ttf files
PL = '°≈·−—ąćęłńóśźżĄĆĘŁŃÓŚŹŻ'
ASCII = ''.join(chr(c) for c in range(32, 127))
FONTS = [  # nazwa, plik, rozmiar px, znaki
    ('f13', 'B612-Regular.ttf', 13, ASCII + PL),
    ('f15', 'B612-Regular.ttf', 15, ASCII + PL),
    ('f20m', 'B612Mono-Regular.ttf', 20, ASCII + PL),
    ('f22b', 'B612-Bold.ttf', 22, ASCII + PL),
    ('f26m', 'B612Mono-Regular.ttf', 26, ASCII + PL),
    ('f30m', 'B612Mono-Regular.ttf', 30, ASCII + PL),
    ('f100', 'B612Mono-Bold.ttf', 100, '0123456789-'),
    ('f48m', 'B612Mono-Regular.ttf', 48, '%'),
]
out = ['/* made by gen_font.py, do not edit */', '#pragma once',
       'typedef struct { unsigned short cp; unsigned char w, h; signed char xo, yo; unsigned char adv; unsigned int off; } glyph_t;',
       'typedef struct { const glyph_t *g; int n; const unsigned char *data; int ascent, height; } font_t;']
from fontTools.ttLib import TTFont
COMPOSE = {'ą': ('a', 'og'), 'ę': ('e', 'og'), 'Ą': ('A', 'og'), 'Ę': ('E', 'og'),
           'ć': ('c', 'ac'), 'ń': ('n', 'ac'), 'ś': ('s', 'ac'), 'ź': ('z', 'ac'),
           'Ć': ('C', 'ac'), 'Ń': ('N', 'ac'), 'Ś': ('S', 'ac'), 'Ź': ('Z', 'ac'),
           'ż': ('z', 'dot'), 'Ż': ('Z', 'dot'), 'ł': ('l', 'st'), 'Ł': ('L', 'st')}
def inkbox(font, ch, size):
    im = Image.new('L', (size * 3, size * 3), 0)
    ImageDraw.Draw(im).text((size, size), ch, font=font, fill=255)
    b = im.getbbox()
    return (b[0] - size, b[1] - size, b[2] - size, b[3] - size)
def render(font, ch, cmap, size):
    # obraz L na płótnie, origin (pad,pad) = lewy górny róg linii; zwraca (img, adv)
    pad = size
    im = Image.new('L', (size * 3, size * 3), 0); d = ImageDraw.Draw(im)
    if ord(ch) in cmap or ch not in COMPOSE:
        d.text((pad, pad), ch, font=font, fill=255)
        return im, int(round(font.getlength(ch))), pad
    base, kind = COMPOSE[ch]
    d.text((pad, pad), base, font=font, fill=255)
    bb = inkbox(font, base, size); bx0, by0, bx1, by1 = bb
    adv = int(round(font.getlength(base)))
    if kind in ('ac', 'dot'):
        acc = '\u00b4' if kind == 'ac' else '\u02d9'
        ab = inkbox(font, acc, size); aw, ah = ab[2] - ab[0], ab[3] - ab[1]
        gap = max(1, size // 14)
        ax = (bx0 + bx1) / 2 - aw / 2 - ab[0]
        ay = by0 - gap - ah - ab[1]
        if base.isupper(): ay = by0 - gap - ah - ab[1]
        d.text((pad + ax, pad + ay), acc, font=font, fill=255)
    elif kind == 'og':
        acc = '\u02db'; ab = inkbox(font, acc, size); aw, ah = ab[2] - ab[0], ab[3] - ab[1]
        ax = bx1 - aw * 0.9 - ab[0]
        ay = by1 - ah * 0.25 - ab[1]
        d.text((pad + ax, pad + ay), acc, font=font, fill=255)
    elif kind == 'st':
        t = max(1, round(size * 0.075)); cx = (bx0 + bx1) / 2 if base == 'l' else bx0 + (bx1 - bx0) * 0.25
        cy = (by0 + by1) / 2 + (size * 0.05 if base == 'L' else 0)
        L = size * 0.22
        d.line([(pad + cx - L, pad + cy + L * 0.45), (pad + cx + L, pad + cy - L * 0.45)], fill=255, width=t)
    return im, adv, pad

for name, f, size, chars in FONTS:
    font = ImageFont.truetype(T + f, size)
    cmap = TTFont(T + f).getBestCmap()
    asc, desc = font.getmetrics()
    data = bytearray(); glyphs = []
    for ch in sorted(set(chars), key=ord):
        big, adv, pad = render(font, ch, cmap, size)
        bbox = big.getbbox()
        if not bbox:
            glyphs.append((ord(ch), 0, 0, 0, 0, adv, len(data))); continue
        im = big.crop(bbox)
        w, h = im.size
        bbox = (bbox[0] - pad, bbox[1] - pad)
        px = im.tobytes()
        off = len(data)
        nib = [p >> 4 for p in px]
        if len(nib) % 2: nib.append(0)
        for i in range(0, len(nib), 2): data.append(nib[i] | (nib[i + 1] << 4))
        glyphs.append((ord(ch), w, h, bbox[0], bbox[1], adv, off))
    out.append('static const unsigned char %s_data[%d] = {%s};' % (name, len(data), ','.join(str(b) for b in data)))
    out.append('static const glyph_t %s_g[%d] = {%s};' % (name, len(glyphs), ','.join('{%d,%d,%d,%d,%d,%d,%d}' % g for g in glyphs)))
    out.append('static const font_t %s = { %s_g, %d, %s_data, %d, %d };' % (name, name, len(glyphs), name, asc, asc + desc))
    print(name, len(glyphs), len(data))
open('fonts.h', 'w').write('\n'.join(out) + '\n')
