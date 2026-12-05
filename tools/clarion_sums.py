#!/usr/bin/env python3
"""Check the Clarion QY-72xx image checksums and the HDD_INFO.TXT number rules.

Rules come from the DRIVE2 note by LKA1 (2024-05-19, updated 2026-05-02),
recorded in ``docs/research/drive2-lka1-qy72xx.md`` (task M1.62), and were
checked on our own bytes there.

Image header (offsets from the image start; a card image starts 0x200 bytes
after its card header, a unit-flash image such as NK1 starts at its own +0):

* ``+0x30`` u16 ``SUM2``: low 16 bits of the sum of all image bytes, with
  these two bytes as zero.
* ``+0x32`` u32: image length.
* ``+0x80`` ``SUM4`` tag, ``+0x84`` u32 value, ``+0x88`` u32 size (only some
  images carry it, e.g. NK1): sum of little-endian u32 words over the whole
  image with ``+0x30..+0x35`` and ``+0x84..+0x8B`` as zero.  SUM4 is written
  first, then SUM2 (which covers the SUM4 value).
* Card header (``0x200`` bytes before image A): ``+0x00`` u32 length,
  ``+0x30`` ``SUM4`` tag, ``+0x34`` u32 sum of LE u32 words of the image
  (C-160).

HDD_INFO.TXT (six lines): line 5 is ``YY-NN``; line 6 is the 12-digit
Clarion part number ``470`` + 4 digits + the last two digits of line 2 + ``0``
+ ``NN``; ``YY`` equals characters 3..4 of line 3; the market suffix of line 4
(``EVJPN``/``EVNAM``/``EVEUR``) follows line 1 (``300``/``301``/``302``).

Usage::

    python3 tools/clarion_sums.py image FILE [--at 0x3e00200]
    python3 tools/clarion_sums.py card FILE              # A, B copies, C of a card head
    python3 tools/clarion_sums.py hddinfo FILE|-         # six-line text
    python3 tools/clarion_sums.py --selftest
"""
from __future__ import annotations

import argparse
import struct
import sys

SUM2_OFF, LEN_OFF, SUM4_TAG_OFF, SUM4_OFF, SUM4_SIZE_OFF = 0x30, 0x32, 0x80, 0x84, 0x88
CARD_HDR = 0x200
CARD_IMAGES = {"A": 0x200000, "A2": 0x2000000, "B": 0x3E00000, "B2": 0x4800000, "C": 0x5200000}
MARKET = {"300": "EVJPN", "301": "EVNAM", "302": "EVEUR"}


def _wsum(buf: bytes) -> int:
    n = len(buf) // 4
    return sum(struct.unpack_from("<%dI" % n, buf)) & 0xFFFFFFFF


def sum2(img: bytes) -> int:
    b = bytearray(img)
    b[SUM2_OFF:SUM2_OFF + 2] = b"\0\0"
    return sum(b) & 0xFFFF


def inner_sum4(img: bytes) -> int:
    b = bytearray(img)
    b[SUM2_OFF:SUM2_OFF + 6] = bytes(6)
    b[SUM4_OFF:SUM4_OFF + 8] = bytes(8)
    return _wsum(bytes(b))


def check_image(data: bytes, at: int = 0) -> dict:
    """Check SUM2 and, if tagged, the inner SUM4 of the image at ``at``."""
    s2_stored, length = struct.unpack_from("<HI", data, at + SUM2_OFF)
    img = data[at:at + length]
    out = {"at": at, "label": data[at + 0x20:at + 0x2C].decode("latin-1"),
           "length": length, "complete": len(img) == length,
           "sum2_stored": s2_stored, "sum2": sum2(img), "sum4": None}
    if data[at + SUM4_TAG_OFF:at + SUM4_TAG_OFF + 4] == b"SUM4":
        v, size = struct.unpack_from("<II", data, at + SUM4_OFF)
        out["sum4"] = {"stored": v, "computed": inner_sum4(img), "size": size}
    out["ok"] = (out["complete"] and out["sum2"] == s2_stored and
                 (out["sum4"] is None or out["sum4"]["stored"] == out["sum4"]["computed"]))
    return out


def check_card_header(data: bytes, base: int) -> dict | None:
    """Outer SUM4 in a card header (only image A carries one)."""
    if data[base + 0x30:base + 0x34] != b"SUM4":
        return None
    length, = struct.unpack_from("<I", data, base)
    stored, = struct.unpack_from("<I", data, base + 0x34)
    img = data[base + CARD_HDR:base + CARD_HDR + length]
    return {"length": length, "stored": stored, "computed": _wsum(img),
            "ok": len(img) == length and _wsum(img) == stored}


def check_hddinfo(text: str) -> dict:
    lines = text.replace("\r\n", "\n").rstrip("\n").split("\n")
    lines = [l.replace("—", "-") for l in lines]
    if len(lines) != 6:
        return {"ok": False, "error": "expected 6 lines, got %d" % len(lines)}
    l1, l2, l3, l4, l5, l6 = lines
    yy, _, nn = l5.partition("-")
    rules = {
        "L6 is 12 digits starting 470": len(l6) == 12 and l6.isdigit() and l6.startswith("470"),
        "L6[7:9] == last two digits of L2": l6[7:9] == l2[-2:],
        "L6[9] == '0'": l6[9:10] == "0",
        "L6[10:12] == L5 after '-'": l6[10:12] == nn,
        "L5 before '-' == L3[3:5]": yy == l3[3:5],
        "L4 market matches L1": MARKET.get(l1[4:7]) == l4[-5:],
    }
    return {"ok": all(rules.values()), "rules": rules,
            "part_number": "470-%s-%s" % (l6[3:7], l6[7:9])}


def _fmt_image(r: dict) -> str:
    s = "0x%07x %-12s len 0x%x SUM2 %04x/%04x" % (
        r["at"], r["label"], r["length"], r["sum2_stored"], r["sum2"])
    if r["sum4"]:
        s += " SUM4 %08x/%08x" % (r["sum4"]["stored"], r["sum4"]["computed"])
    return s + (" OK" if r["ok"] else " FAIL")


def _synthetic(length: int = 0x400, with_sum4: bool = True) -> bytearray:
    b = bytearray((i * 7 + 3) & 0xFF for i in range(length))
    b[0x20:0x2C] = b"X110TEST.001"
    struct.pack_into("<HI", b, SUM2_OFF, 0, length)
    if with_sum4:
        b[SUM4_TAG_OFF:SUM4_TAG_OFF + 4] = b"SUM4"
        struct.pack_into("<II", b, SUM4_OFF, 0, length)
        struct.pack_into("<I", b, SUM4_OFF, inner_sum4(bytes(b)))
    struct.pack_into("<H", b, SUM2_OFF, sum2(bytes(b)))
    return b


def selftest() -> int:
    fails = []
    img = _synthetic()
    if not check_image(bytes(img))["ok"]:
        fails.append("synthetic image with SUM4 does not verify")
    bad = bytearray(img)
    bad[0x200] ^= 1
    if check_image(bytes(bad))["ok"]:
        fails.append("flipped byte still verifies")
    # The SUM4 exclusion is real: a change inside +0x30..+0x35 alone keeps SUM4.
    if inner_sum4(bytes(img)) != inner_sum4(bytes(img[:0x34] + b"\xff\xff" + img[0x36:])):
        fails.append("SUM4 is not blind to +0x34..+0x35")
    if not check_image(bytes(_synthetic(with_sum4=False)))["ok"]:
        fails.append("image without SUM4 does not verify")
    card = bytearray(CARD_HDR) + img
    struct.pack_into("<I", card, 0, len(img))
    card[0x30:0x34] = b"SUM4"
    struct.pack_into("<I", card, 0x34, _wsum(bytes(img)))
    if not (check_card_header(bytes(card), 0) or {}).get("ok"):
        fails.append("card header SUM4 does not verify")
    # HDD_INFO: the factory EU 2011 lines (C-005) and the US 2011 lines (C-070).
    eu = "QSD-302-100\r\nQSD-309-101\r\n02-110100-00\r\nSDC08-EVEUR\r\n11-05\r\n470323501005"
    us = "QSD-301-100\r\nQSD-301-103\r\n02-100100-00\r\nSDC08-EVNAM\r\n10-30\r\n470282203030"
    for t in (eu, us):
        if not check_hddinfo(t)["ok"]:
            fails.append("HDD_INFO sample fails: %s" % t.split()[1])
    if check_hddinfo(eu.replace("11-05", "11-06"))["ok"]:
        fails.append("HDD_INFO with changed L5 still passes")
    if check_hddinfo(eu)["part_number"] != "470-3235-01":
        fails.append("part number split wrong")
    for f in fails:
        print("FAIL:", f)
    print("selftest: %d failed" % len(fails) if fails else "selftest: OK (8 checks)")
    return 1 if fails else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--selftest", action="store_true")
    sub = p.add_subparsers(dest="cmd")
    a = sub.add_parser("image")
    a.add_argument("file")
    a.add_argument("--at", type=lambda s: int(s, 0), default=0)
    c = sub.add_parser("card")
    c.add_argument("file")
    h = sub.add_parser("hddinfo")
    h.add_argument("file")
    args = p.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.cmd == "image":
        data = open(args.file, "rb").read()
        r = check_image(data, args.at)
        print(_fmt_image(r))
        return 0 if r["ok"] else 1
    if args.cmd == "card":
        data = open(args.file, "rb").read()
        ok = True
        for name, base in CARD_IMAGES.items():
            if base + CARD_HDR + 0x40 > len(data):
                print("%-2s 0x%07x beyond file" % (name, base))
                continue
            hdr = check_card_header(data, base)
            if hdr:
                print("%-2s 0x%07x card-header SUM4 %08x/%08x %s" % (
                    name, base, hdr["stored"], hdr["computed"], "OK" if hdr["ok"] else "FAIL"))
                ok &= hdr["ok"]
            if data[base + CARD_HDR + 0x20:base + CARD_HDR + 0x22].isalpha():
                r = check_image(data, base + CARD_HDR)
                print("%-2s %s" % (name, _fmt_image(r)))
                ok &= r["ok"]
            elif not hdr:
                print("%-2s 0x%07x no labelled image header" % (name, base))
        return 0 if ok else 1
    if args.cmd == "hddinfo":
        raw = sys.stdin.buffer.read() if args.file == "-" else open(args.file, "rb").read()
        r = check_hddinfo(raw.decode("ascii", "replace").split("\0")[0])  # the 0x06000000 copy is NUL-padded
        if "error" in r:
            print("FAIL:", r["error"])
            return 1
        for k, v in r["rules"].items():
            print("%-36s %s" % (k, "ok" if v else "FAIL"))
        print("part number", r["part_number"], "OK" if r["ok"] else "FAIL")
        return 0 if r["ok"] else 1
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
