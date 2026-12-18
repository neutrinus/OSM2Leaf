#!/usr/bin/env python3
"""Recolour the whole player skin of a ZE0 card image (EXP H151).

The player skin is ``\\SystemSD2\\SkinChange\\001\\substance.skn`` on the TFAT16
tail volume (docs/format/skins.md).  Its images are listed by 28-byte records
in the object tree::

    +0  u24 size (28), u8 type (0 or 128)
    +4  07 01 00 00 (or 07 41 / 07 81)
    +8  u16, u8 format (0x20 PNG, 0x37 zlib RGB565, 0x07/0x17 raw), u8 0
    +12 u16 width, u16 height
    +16 ff ff ff ff (PNG) / 00 ff ff 00 (RGB565)
    +20 u32 0
    +24 u32 file offset of the asset's length word in section 3

This tool permutes the colour channels of every PNG and RGB565 asset, packs
section 3 again, rewrites each record's offset word and keeps the file length,
so the file's cluster chain on the card is written back in place.  A channel
permutation is done on the PNG's filtered bytes (PNG filters work per channel),
so every row keeps its filter and the stream packs to about its old size.

Standard library only.  Vendor data is never committed; the self-test builds
its own skin.
"""
import argparse
import array
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import skn_info  # noqa: E402

TFAT_OFFSET = 0x1C8400400
PNG_SIG = b"\x89PNG\r\n\x1a\n"
DROP = (b"iCCP", b"pHYs", b"tEXt", b"cHRM")   # profiles and comments: room for the rest
FMT_PNG, FMT_RGB565 = 0x20, 0x37


def png_chunks(b):
    o = 8
    while o + 12 <= len(b):
        n, t = struct.unpack_from(">I4s", b, o)
        yield t, b[o + 8:o + 8 + n]
        o += 12 + n


def png_chunk(t, d):
    return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d))


def png_perm(blob, perm):
    """PNG with its channels in the order `perm` (new channel i = old perm[i])."""
    cs = list(png_chunks(blob))
    w, h, depth, ctype, _, _, lace = struct.unpack(">IIBBBBB", cs[0][1])
    if depth != 8 or lace or ctype not in (2, 3, 6):
        return blob
    out = []
    if ctype == 3:
        for t, d in cs:
            if t == b"PLTE":
                p = bytearray(d)
                for i in range(3):
                    p[i::3] = d[perm[i]::3]
                d = bytes(p)
            out.append((t, d))
        return PNG_SIG + b"".join(png_chunk(t, d) for t, d in out)
    bpp = 3 if ctype == 2 else 4
    stride = 1 + w * bpp
    raw = zlib.decompress(b"".join(d for t, d in cs if t == b"IDAT"))
    if len(raw) != stride * h:
        return blob
    new = bytearray(raw)
    for y in range(h):
        base = y * stride + 1
        row = raw[base:base + w * bpp]
        for i in range(3):
            new[base + i:base + w * bpp:bpp] = row[perm[i]::bpp]
    z = zlib.compress(bytes(new), 9)
    done = False
    for t, d in cs:
        if t == b"IDAT":
            if not done:
                out.append((t, z))
                done = True
        elif t not in DROP:
            out.append((t, d))
    return PNG_SIG + b"".join(png_chunk(t, d) for t, d in out)


def rgb565_perm(blob, perm):
    """zlib stream of little-endian RGB565 pixels with its channels permuted."""
    v = array.array("H", zlib.decompress(blob))
    if sys.byteorder == "big":
        v.byteswap()
    out = array.array("H", bytes(2 * len(v)))
    for k, x in enumerate(v):
        c = ((x >> 11 & 31) * 2, x >> 5 & 63, (x & 31) * 2)     # all as 6 bits
        out[k] = (c[perm[0]] >> 1) << 11 | c[perm[1]] << 5 | c[perm[2]] >> 1
    if sys.byteorder == "big":
        out.byteswap()
    return zlib.compress(out.tobytes(), 6)      # level 6 keeps the factory's 78 9c header


def image_records(d, s2):
    """asset offset -> [record offsets] for the 28-byte image records."""
    recs, o = {}, 0x30
    while o + 4 <= s2:
        sz = skn_info.u24(d, o)
        if sz < 4:
            break
        if sz == 28 and d[o + 20:o + 24] == b"\0\0\0\0":
            recs.setdefault(skn_info.u32(d, o + 24), []).append(o)
        o += sz
    return recs


def recolour(d, perm):
    """Return (new skn bytes, stats).  The length does not change."""
    d = bytearray(d)
    secs = skn_info.skn_parse(bytes(d))["sections"]
    s2, s3, s4 = secs["sec2"], secs["sec3"], secs["sec4"]
    recs = image_records(d, s2)
    out, moved = bytearray(), {}
    st = {"png": 0, "rgb565": 0, "kept": 0}
    o = s3 + 8
    while o + 4 <= s4:
        ln = skn_info.u32(d, o)
        if not ln or o + 4 + ln > s4:
            break
        if len(recs.get(o, ())) != 1:
            raise ValueError("asset at %#x has %d image records" % (o, len(recs.get(o, ()))))
        blob = bytes(d[o + 4:o + 4 + ln])
        fmt = d[recs[o][0] + 10]
        if blob[:8] == PNG_SIG:
            new = png_perm(blob, perm)
            st["png"] += 1
        elif fmt == FMT_RGB565 and blob[:1] == b"\x78":
            new = rgb565_perm(blob, perm)
            st["rgb565"] += 1
        else:
            new = blob
            st["kept"] += 1
        moved[o] = s3 + 8 + len(out)
        out += struct.pack("<I", len(new)) + new + bytes(-len(new) % 4)
        o = (o + 4 + ln + 3) & ~3
    room = s4 - (s3 + 8)
    if len(out) > room:
        raise ValueError("the images need %d bytes, section 3 has %d" % (len(out), room))
    d[s3 + 8:s4] = out + bytes(room - len(out))
    for old, new in moved.items():
        struct.pack_into("<I", d, recs[old][0] + 24, new)
    st["bytes"], st["room"] = len(out), room
    return bytes(d), st


def card_skn(image):
    fat = skn_info.Fat16(image, TFAT_OFFSET)
    try:
        e = [x for x in skn_info.tfat_walk(fat) if x["path"].lower().endswith("/001/substance.skn")][0]
        chain = fat.chain(e["clus"])
        return fat.read(e["clus"])[:e["size"]], chain, fat.data_off, fat.clus
    finally:
        fat.close()


def write_back(image, new, chain, data_off, clus):
    with open(image, "r+b") as f:
        for i, c in enumerate(chain):
            part = new[i * clus:(i + 1) * clus]
            if part:
                f.seek(data_off + (c - 2) * clus)
                f.write(part)


# --------------------------------------------------------------------------
# Self-test (synthetic skin; no vendor data)
# --------------------------------------------------------------------------

def _png(w, h, rgba):
    raw = b"".join(b"\0" + bytes(rgba) * w for _ in range(h))
    return (PNG_SIG + png_chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + png_chunk(b"tEXt", b"k\0v") + png_chunk(b"IDAT", zlib.compress(raw, 9)) + png_chunk(b"IEND", b""))


def _skn(assets):
    """assets: [(format, w, h, bytes)] -> a small .skn with one record each."""
    head = struct.pack("<II", skn_info.SECTION_BASE, skn_info.FIXED_WORD) + bytes(0x28)
    tree_len = 28 * len(assets)
    s2 = 0x30 + tree_len
    s3 = (s2 + 8 + 3) & ~3
    body, offs = bytearray(), []
    for _, _, _, b in assets:
        offs.append(s3 + 8 + len(body))
        body += struct.pack("<I", len(b)) + b + bytes(-len(b) % 4)
    body += bytes(64)                      # spare room, as the factory file has
    tree = b"".join(struct.pack("<I", 28) + b"\x07\x01\0\0" + bytes([0, 1, fmt, 0]) + struct.pack("<HH", w, h)
                    + b"\xff\xff\xff\xff" + bytes(4) + struct.pack("<I", off)
                    for (fmt, w, h, _), off in zip(assets, offs))
    d = (head + tree + struct.pack("<II", skn_info.SECTION_TAG | 2, 0) + bytes(s3 - s2 - 8)
         + struct.pack("<II", skn_info.SECTION_TAG | 3, len(body)) + body
         + struct.pack("<I", skn_info.SECTION_TAG | 4) + b"XxX-yYyY-Zz".ljust(16, b"\0") + b"SKINSK10TEST.000")
    return d


def selftest():
    ok = True

    def check(name, cond):
        nonlocal ok
        print("  %-58s %s" % (name, "PASS" if cond else "FAIL"))
        ok = ok and cond

    blue = _png(5, 3, (10, 20, 200, 255))
    buf = zlib.compress(struct.pack("<4H", 0x001F, 0x07E0, 0xF800, 0x0003), 6)
    raw7 = b"\x12\x34" * 6
    d = _skn([(FMT_PNG, 5, 3, blue), (FMT_RGB565, 2, 2, buf), (0x07, 3, 2, raw7)])
    new, st = recolour(d, (0, 2, 1))        # new green = old blue
    check("file length unchanged", len(new) == len(d))
    check("counts: 1 PNG, 1 RGB565, 1 kept", (st["png"], st["rgb565"], st["kept"]) == (1, 1, 1))
    secs = skn_info.skn_parse(new)["sections"]
    recs = image_records(new, secs["sec2"])
    blobs = []
    for off in sorted(recs):
        ln = skn_info.u32(new, off)
        blobs.append(new[off + 4:off + 4 + ln])
    check("every record points at an asset", len(blobs) == 3 and blobs[0][:8] == PNG_SIG)
    px = zlib.decompress(b"".join(c for t, c in png_chunks(blobs[0]) if t == b"IDAT"))
    check("PNG pixel (10,20,200) became (10,200,20), alpha kept", px[1:5] == bytes((10, 200, 20, 255)))
    check("comment chunk dropped", all(t != b"tEXt" for t, _ in png_chunks(blobs[0])))
    check("RGB565 blue became green", struct.unpack("<4H", zlib.decompress(blobs[1]))[:3] == (0x07C0, 0x001F, 0xF800))
    check("RGB565 stream keeps the 78 9c header", blobs[1][:2] == b"\x78\x9c")
    check("raw asset untouched", blobs[2] == raw7)
    check("trailer untouched", new[-32:] == d[-32:])
    again, _ = recolour(new, (0, 2, 1))
    back = image_records(again, secs["sec2"])
    off = sorted(back)[0]
    px2 = zlib.decompress(b"".join(c for t, c in png_chunks(again[off + 4:off + 4 + skn_info.u32(again, off)]) if t == b"IDAT"))
    check("the swap twice gives the first pixels back", px2[1:5] == bytes((10, 20, 200, 255)))
    # negative controls
    bad = bytearray(d)
    struct.pack_into("<I", bad, 0x30 + 24, 0x7777)
    try:
        recolour(bytes(bad), (0, 2, 1))
        check("an asset no record names is refused", False)
    except ValueError:
        check("an asset no record names is refused", True)
    red, _ = recolour(d, (2, 1, 0))
    off = sorted(image_records(red, secs["sec2"]))[0]
    px3 = zlib.decompress(b"".join(c for t, c in png_chunks(red[off + 4:off + 4 + skn_info.u32(red, off)]) if t == b"IDAT"))
    check("permutation bgr: (10,20,200) became (200,20,10)", px3[1:5] == bytes((200, 20, 10, 255)))
    global png_perm
    keep = png_perm
    png_perm = lambda b, perm: b + bytes(200)      # an image that grows past the spare room
    try:
        recolour(d, (0, 2, 1))
        check("a skin whose images do not fit is refused", False)
    except ValueError:
        check("a skin whose images do not fit is refused", True)
    finally:
        png_perm = keep
    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("image", nargs="?", help="card image")
    ap.add_argument("--perm", default="rbg", help="channel order of the new image, e.g. rbg: new green = old blue")
    ap.add_argument("--from-skn", help="start from this .skn (a factory copy) instead of the card's")
    ap.add_argument("--save-skn", help="write the card's current .skn here before anything else")
    ap.add_argument("--write", action="store_true", help="write the recoloured skin into the image")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not a.image or sorted(a.perm) != ["b", "g", "r"]:
        ap.error("need an image and a --perm made of r, g and b")
    cur, chain, data_off, clus = card_skn(a.image)
    if a.save_skn:
        with open(a.save_skn, "wb") as f:
            f.write(cur)
    src = cur
    if a.from_skn:
        with open(a.from_skn, "rb") as f:
            src = f.read()
        if len(src) != len(cur):
            raise SystemExit("%s is %d bytes, the card's skin is %d" % (a.from_skn, len(src), len(cur)))
    new, st = recolour(src, tuple("rgb".index(c) for c in a.perm))
    chk = skn_info.skn_parse(new)["assets"]
    print("recoloured: %d PNG, %d RGB565, %d kept; section 3 uses %d of %d bytes" %
          (st["png"], st["rgb565"], st["kept"], st["bytes"], st["room"]))
    print("check: %d assets, %d complete PNG, %d zlib streams" % (chk["count"], chk["png_complete"], chk["zlib_ok"]))
    if a.write:
        write_back(a.image, new, chain, data_off, clus)
        print("written: %d clusters" % len(chain))
    return 0


if __name__ == "__main__":
    sys.exit(main())
