#!/usr/bin/env python3
"""Map icons inside Navi.exe (CE ROM image A): list, recolour in place (EXP H154).

The POI category icons drawn on the map (parking, fuel, food, shop, hotel,
the EV charger ...) are not PNG and not in the skin: they are raw records in
``Navi.exe`` sec0, 16-byte header then big-endian RGB555 pixels::

    +0  u32 0
    +4  u32 0x00000065          (BE; the record type)
    +8  u16 a, u16 b            (BE; for the 22 x 24 map set the stride is b)
    +12 a*b big-endian RGB555 pixels, then 4 bytes

0x7c00 (pure red) is the colour key around the glyph.  Found by dumping the
emulator's RAM, finding the icon rows in the 2DG display list and searching
the card for the same rows (EXP H154).

Image A is stored twice (0x200000 and 0x2000000) with a SUM4 word each
(``tools/rom_png.py``, ``tools/ze0_consent.py``); this tool writes both and
fixes both sums.  Pixels are changed in place, so nothing moves.

Usage:
  navi_icons.py CARD.img list
  navi_icons.py CARD.img green [--write]
  navi_icons.py --selftest

``green``: the 22 x 24 map POI set: grey glyph -> theme green (#3cff78 for
white), key left alone; every other record: blue -> green
(green = max(g, b), blue = min(g, b)) as ``skin_recolour.py --perm green``.
Red warning signs and the key stay red.

Stdlib only.
"""
import argparse
import os
import re
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rom_png as P  # noqa: E402

SIG = re.compile(rb"\x00\x00\x00\x00\x00\x00\x00\x65")
KEY = 0x7C00
MAP_SET = (22, 24)


def records(data, base):
    """[(offset in the copy, a, b)] of the icon records of one image-A copy."""
    n = P.u32(data, base + P.NKOK_LEN)
    lo, hi = base + 0x200, base + 0x200 + n
    out = []
    for m in SIG.finditer(data, lo, hi):
        a, b = struct.unpack_from(">HH", data, m.end())
        if 4 <= a <= 200 and 4 <= b <= 200 and m.end() + 4 + 2 * a * b <= hi:
            out.append((m.start() - base, a, b))
    # keep only records that chain (next record right after this one's pixels + 4 bytes)
    keep = []
    for i, (o, a, b) in enumerate(out):
        end = o + 16 + 2 * a * b
        prev_ok = i and out[i - 1][0] + 16 + 2 * out[i - 1][1] * out[i - 1][2] == o
        next_ok = i + 1 < len(out) and out[i + 1][0] == end
        if prev_ok or next_ok:
            keep.append((o, a, b))
    return keep


def _tint(lum):
    return (lum * 60 // 255) << 10 | lum << 5 | (lum * 120 // 255)


def _glyph(v):
    """Grey glyph -> theme green, 1.5 x brighter (the factory glyphs are mid grey); key kept.

    A pixel that already has the theme tint is left alone, so a second run changes nothing."""
    if v == KEY:
        return v
    r, g, b = v >> 10 & 31, v >> 5 & 31, v & 31
    if v == _tint(g) and (g or not (r or b)):
        return v
    return _tint(min(31, max(r, g, b) * 3 // 2))


def _gmax(v):
    r, g, b = v >> 10 & 31, v >> 5 & 31, v & 31
    return (v & 0x8000) | r << 10 | max(g, b) << 5 | min(g, b)


def recolour(data, table):
    done = 0
    for o, a, b in table:
        fn = _glyph if (a, b) == MAP_SET else _gmax
        p = P.COPIES[0] + o + 12
        px = struct.unpack_from(">%dH" % (a * b), data, p)
        new = struct.pack(">%dH" % (a * b), *map(fn, px))
        for c in P.COPIES:
            data[c + o + 12:c + o + 12 + 2 * a * b] = new
        done += 1
    for c in P.COPIES:
        struct.pack_into("<I", data, c + P.NKOK_SUM4, P.sum4(data, c))
    return done


def check(data):
    for c in P.COPIES:
        if data[c + P.NKOK_TAG:c + P.NKOK_TAG + 4] != b"SUM4":
            raise SystemExit("navi_icons: no SUM4 tag at 0x%x" % c)
        if P.sum4(data, c) != P.u32(data, c + P.NKOK_SUM4):
            raise SystemExit("navi_icons: SUM4 of copy 0x%x does not match" % c)
    a, b = (records(data, c) for c in P.COPIES)
    if a != b:
        raise SystemExit("navi_icons: the two copies hold different icon tables")
    return a


def selftest():
    bad = 0

    def ok(name, cond):
        nonlocal bad
        print(("ok   " if cond else "FAIL ") + name)
        bad += 0 if cond else 1
    size = 0x4000
    data = bytearray(P.COPIES[1] + 0x200 + size)
    white, blue = 0x7FFF, 0x001F
    body = bytearray(size)
    o = 64
    for a, b, colour in ((22, 24, white), (4, 4, blue)):
        body[o:o + 12] = b"\0\0\0\0\0\0\0\x65" + struct.pack(">HH", a, b)
        body[o + 12:o + 12 + 2 * a * b] = struct.pack(">%dH" % (a * b), *([KEY] + [colour] * (a * b - 1)))
        o += 16 + 2 * a * b
    for c in P.COPIES:
        data[c + 0x200:c + 0x200 + size] = body
        struct.pack_into("<I", data, c + P.NKOK_LEN, size)
        data[c + P.NKOK_TAG:c + P.NKOK_TAG + 4] = b"SUM4"
        struct.pack_into("<I", data, c + P.NKOK_SUM4, P.sum4(data, c))
    t = check(data)
    ok("two records", [(a, b) for _, a, b in t] == [(22, 24), (4, 4)])
    ok("recoloured", recolour(data, t) == 2)
    t2 = check(data)
    ok("SUM4 fixed, table kept", t2 == t)
    px = struct.unpack_from(">2H", data, P.COPIES[0] + t[0][0] + 12)
    ok("key kept, white glyph -> theme green", px == (KEY, 7 << 10 | 31 << 5 | 14))
    recolour(data, t2)
    px2 = struct.unpack_from(">2H", data, P.COPIES[0] + t[0][0] + 12)
    ok("a second run changes nothing", px2 == px)
    px = struct.unpack_from(">H", data, P.COPIES[1] + t[1][0] + 14)[0]
    ok("blue -> green", px == 31 << 5)
    print("selftest:", "PASS" if not bad else "FAIL")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("image", nargs="?")
    ap.add_argument("cmd", nargs="?", choices=("list", "green"))
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.image or not a.cmd:
        ap.error("CARD and a command are needed")
    data = P.load(a.image)
    table = check(data)
    if a.cmd == "list":
        for i, (o, w, h) in enumerate(table):
            print("%03d  0x%07x  %dx%d" % (i, o, w, h))
        print("%d records" % len(table))
        return 0
    done = recolour(data, table)
    print("recoloured %d icon records" % done)
    if a.write:
        with open(a.image, "r+b") as f:
            for c in P.COPIES:
                n = P.u32(data, c + P.NKOK_LEN)
                f.seek(c)
                f.write(data[c:c + 0x200 + n])
        print("written: both copies, SUM4 fixed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
