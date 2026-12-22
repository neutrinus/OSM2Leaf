#!/usr/bin/env python3
"""Show electric economy in kWh/100 km instead of kWh/km (card ROM image A).

Why
---
The 2011 (ZE0) Energy Information screen prints the average economy with
``DriveComputerCC.dll``'s formatter (EU 2011 ``fn 0x02518f58``, property
``ElectricEconomyAvgValue``).  The formatter takes the stored integer ``v``
(``Vehicle.exe`` ``electric_economy_avg``) and computes, in double precision::

    E = C2 / (v * C1)          C1 = 0.01, C2 = 1.0        -> kWh/km
    if unit == 1: E *= 1.6093                             -> kWh/mile
    E = min(E, 99.9); sprintf("%2.1f", E)

The bar graphs (``ElectricEconomyInst`` / ``AvgGraph`` / ``History``) feed the
same ``1 / (v * 0.01)`` into the pixel routine ``fn 0x02518c1c``, whose full
scale is 0.3 kWh/km (``* 3.333``) or 0.5 kWh/mile (``* 1.6093 * 2.0``).  So the
unit on screen is kWh/km, printed with one decimal: ``0.1`` or ``0.2``.

What this tool changes
----------------------
Only the formatter's constant ``C2``: its high word ``0x3ff00000`` (1.0) becomes
``0x40590000`` (100.0); the low word is ``fldi0`` in the code, not memory.
The printed value becomes kWh/100 km (``15.0``), or kWh/100 miles in the mile
setting.  The 99.9 clamp still fits (99.9 kWh/100 km).  The bar heights are
pixels and do not change.  The unit caption is in the skin, not here.

The site is found by the pool shape ``0.01 (double), 0x3ff00000, 1.6093,
99.9, 99.9`` that only this formatter has, and the formatter's
``fdiv FR6,FR4`` (0xf463) must sit right before the pool.  The card stores
image A twice (NB00 0x200000, NB01 0x2000000); both copies are patched and
each copy's ``SUM4`` is fixed (same rule as ze0_consent.py).

Usage::

    econ_unit.py find CARD.img
    econ_unit.py patch CARD.img -o OUT.img     # or --in-place
    econ_unit.py patch CARD.img --in-place --undo
    econ_unit.py verify CARD.img
    econ_unit.py --selftest

No vendor bytes are written into the repository.
"""
from __future__ import annotations

import argparse
import array
import os
import shutil
import struct
import sys

COPIES = (0x200000, 0x2000000)       # NB00 / NB01
NKOK_LEN = 0x00
NKOK_NAME = 0x16
NKOK_TAG = 0x30
NKOK_SUM4 = 0x34
NKOK_HEADER = 0x200

HI_ONE = 0x3FF00000                  # 1.0   -> kWh/km (factory)
HI_HUNDRED = 0x40590000              # 100.0 -> kWh/100 km
FDIV_FR6_FR4 = 0xF463

POOL_HEAD = struct.pack("<d", 0.01)
POOL_TAIL = struct.pack("<ddd", 1.6093, 99.9, 99.9)
# fdiv FR6,FR4 sits this many bytes before the pool in EU 2011
# (0x02519072 vs pool 0x0251912c); other builds may move it, so search a window.
FDIV_WINDOW = 0x100


def u32(d, o):
    return struct.unpack_from("<I", d, o)[0]


def sum4(data, base):
    length = u32(data, base + NKOK_LEN)
    start = base + NKOK_HEADER
    if length % 4 or start + length > len(data):
        raise SystemExit("econ_unit: bad image A length at 0x%x" % base)
    words = array.array("I")
    words.frombytes(bytes(data[start:start + length]))
    if sys.byteorder != "little":
        words.byteswap()
    return sum(words) & 0xFFFFFFFF


def check_header(data, base):
    if bytes(data[base + NKOK_TAG:base + NKOK_TAG + 4]) != b"SUM4":
        raise SystemExit("econ_unit: no SUM4 tag in header at 0x%x" % base)
    return bytes(data[base + NKOK_NAME:base + NKOK_NAME + 13]).split(b"\0")[0].decode(
        "ascii", "replace")


def find_site(data, base):
    """Offset of the C2 high word in the image-A copy at ``base``."""
    start = base + NKOK_HEADER
    end = start + u32(data, base + NKOK_LEN)
    hits = []
    off = start
    while True:
        j = data.find(POOL_HEAD, off, end)
        if j < 0:
            break
        off = j + 1
        c2 = j + 8
        if data[c2 + 4:c2 + 4 + len(POOL_TAIL)] != POOL_TAIL:
            continue
        if u32(data, c2) not in (HI_ONE, HI_HUNDRED):
            continue
        lo = max(start, j - FDIV_WINDOW)
        if struct.pack("<H", FDIV_FR6_FR4) not in bytes(data[lo:j]):
            continue
        hits.append(c2)
    if len(hits) != 1:
        raise SystemExit("econ_unit: %d formatter pools in copy 0x%x; refusing" % (len(hits), base))
    return hits[0]


def state(data):
    out = []
    for base in COPIES:
        name = check_header(data, base)
        site = find_site(data, base)
        val = u32(data, site)
        ok = sum4(data, base) == u32(data, base + NKOK_SUM4)
        out.append(dict(base=base, name=name, site=site, value=val, sum_ok=ok))
    return out


def label(v):
    return {HI_ONE: "kWh/km (factory)", HI_HUNDRED: "kWh/100 km"}.get(v, "0x%08x" % v)


def cmd_find(path):
    with open(path, "rb") as f:
        data = f.read(COPIES[1] + 0x2000000)
    for s in state(data):
        print("copy 0x%07x %-13s C2 at 0x%08x = %s  SUM4 %s"
              % (s["base"], s["name"], s["site"], label(s["value"]), "ok" if s["sum_ok"] else "BAD"))


def patch_buf(data, undo=False):
    new = HI_ONE if undo else HI_HUNDRED
    for base in COPIES:
        check_header(data, base)
        site = find_site(data, base)
        struct.pack_into("<I", data, site, new)
        struct.pack_into("<I", data, base + NKOK_SUM4, sum4(data, base))


def cmd_patch(path, out, in_place, undo):
    if not in_place:
        if not out:
            raise SystemExit("econ_unit: give -o OUT or --in-place")
        shutil.copyfile(path, out)
        path = out
    size = COPIES[1] + 0x2000000
    with open(path, "r+b") as f:
        data = bytearray(f.read(size))
        patch_buf(data, undo)
        f.seek(0)
        f.write(data)
    cmd_find(path)


def cmd_verify(path):
    with open(path, "rb") as f:
        data = f.read(COPIES[1] + 0x2000000)
    st = state(data)
    good = all(s["value"] == HI_HUNDRED and s["sum_ok"] for s in st)
    cmd_find(path)
    print("PASS" if good else "FAIL")
    return 0 if good else 1


def selftest():
    # Synthetic card: two image-A copies with a fake formatter tail.
    size = COPIES[1] + 0x1000
    data = bytearray(size)
    body = bytearray(0x400)
    struct.pack_into("<H", body, 0x100, FDIV_FR6_FR4)
    body[0x180:0x188] = POOL_HEAD
    struct.pack_into("<I", body, 0x188, HI_ONE)
    body[0x18c:0x18c + len(POOL_TAIL)] = POOL_TAIL
    for base in COPIES:
        struct.pack_into("<I", data, base + NKOK_LEN, len(body))
        data[base + NKOK_NAME:base + NKOK_NAME + 12] = b"X210ECNI.158"
        data[base + NKOK_TAG:base + NKOK_TAG + 4] = b"SUM4"
        data[base + NKOK_HEADER:base + NKOK_HEADER + len(body)] = body
        struct.pack_into("<I", data, base + NKOK_SUM4, sum4(data, base))
    assert all(s["value"] == HI_ONE and s["sum_ok"] for s in state(data))
    patch_buf(data)
    st = state(data)
    assert all(s["value"] == HI_HUNDRED and s["sum_ok"] for s in st), st
    assert struct.unpack("<d", struct.pack("<II", 0, u32(data, st[0]["site"])))[0] == 100.0
    patch_buf(data, undo=True)
    assert all(s["value"] == HI_ONE and s["sum_ok"] for s in state(data))
    # A missing fdiv must refuse.
    bad = bytearray(data)
    struct.pack_into("<H", bad, COPIES[0] + NKOK_HEADER + 0x100, 0)
    try:
        find_site(bad, COPIES[0])
    except SystemExit:
        pass
    else:
        raise AssertionError("site without fdiv accepted")
    print("selftest ok")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("find")
    p.add_argument("card")
    p = sub.add_parser("patch")
    p.add_argument("card")
    p.add_argument("-o", "--out")
    p.add_argument("--in-place", action="store_true")
    p.add_argument("--undo", action="store_true", help="put the factory kWh/km constant back")
    p = sub.add_parser("verify")
    p.add_argument("card")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.cmd == "find":
        cmd_find(a.card)
    elif a.cmd == "patch":
        cmd_patch(a.card, a.out, a.in_place, a.undo)
    elif a.cmd == "verify":
        return cmd_verify(a.card)
    else:
        ap.print_help()
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
