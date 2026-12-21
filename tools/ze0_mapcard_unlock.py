#!/usr/bin/env python3
"""Turn Settings > Other > "Initialise SD card" into "unlock this map card".

Why
---
A card that locked itself to a car (tools/card_selflock.py, M6.28) keeps that
car's CMD42 password. To use it elsewhere the owner needs a way to clear the
password from inside the car. The factory menu item "Initialise SD card"
(EXP-2026-11-24-M2.29) already does almost that, but for the card in the sub
slot A (``DSK8:``): ``Navi.exe fn 0x004beae0`` checks the slot-A card
(``fn 0x004dd270`` -> ``fn 0x004dd028``, UNLOCK), then ``fn 0x004dd68c`` sends
CLR_PWD with the unit's own password (``fn 0x004e7ec8``, PROD ``+0x100``),
zeroes the card and writes a new ``Part00``.

What this tool changes (EU 2011 Navi.exe, both copies of image A)
------------------------------------------------------------------
1. ``L"DSK8:"`` at VA ``0x001ce518`` -> ``L"DSK1:"`` (the map card, slot B).
   Every user of that string in Navi.exe belongs to this one feature
   (fn 0x004dd458, 0x004e71f4, 0x004e7940, 0x004e7dd8, 0x004e7ec8).
2. ``0x004beafa`` ``jsr @r3`` (the slot-A check) -> ``mov #0,r0``: the check
   reports "card OK" without touching any card.
3. ``0x004dd696`` ``tst r2,r2`` (flag set by that check) -> ``clrt``.
4. ``0x004dd6aa`` the zero-fill/format calls after CLR_PWD are skipped with
   ``bra 0x004dd6d0`` (+``nop``), which returns success when CLR_PWD worked.

The map card is never written, only its password is cleared. The menu's own
texts ("Initialise", "slot A") are not changed here; see the skin texts.

Usage::

    ze0_mapcard_unlock.py status CARD
    ze0_mapcard_unlock.py patch CARD --in-place
    ze0_mapcard_unlock.py --selftest

SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import array
import struct
import sys

COPIES = (0x200000, 0x2000000)   # image A, NB00 / NB01
NKOK_HEADER = 0x200
NKOK_TAG = 0x30
NKOK_SUM4 = 0x34

# Navi.exe .text of the EU 2011 card: realaddr 0x11000 at card 0x00c8f200
# (NB00). Offsets below are relative to the image A copy base.
TEXT_VA = 0x11000
TEXT_OFF = 0x00c8f200 - COPIES[0]

# (VA, factory bytes, patched bytes, what)
PATCHES = (
    (0x001ce518, "DSK8:\0".encode("utf-16le"), "DSK1:\0".encode("utf-16le"),
     "device name DSK8: -> DSK1:"),
    (0x004beafa, bytes.fromhex("0b43"), bytes.fromhex("00e0"),
     "skip slot-A check (jsr -> mov #0,r0)"),
    (0x004dd696, bytes.fromhex("2822"), bytes.fromhex("0800"),
     "ignore slot-A flag (tst -> clrt)"),
    (0x004dd6aa, bytes.fromhex("10d30b43"), bytes.fromhex("11a00900"),
     "skip zero-fill and format (bra 0x004dd6d0; nop)"),
)


def off(va: int) -> int:
    return TEXT_OFF + (va - TEXT_VA)


def sum4(body: bytes) -> int:
    words = array.array("I")
    words.frombytes(body)
    if sys.byteorder != "little":
        words.byteswap()
    return sum(words) & 0xFFFFFFFF


def read_copy(f, base):
    f.seek(base)
    hdr = f.read(NKOK_HEADER)
    if len(hdr) < NKOK_HEADER or hdr[NKOK_TAG:NKOK_TAG + 4] != b"SUM4":
        raise SystemExit("ze0_mapcard_unlock: no SUM4 image A header at 0x%x" % base)
    length = struct.unpack_from("<I", hdr, 0)[0]
    return hdr, bytearray(f.read(length))


def states(body: bytes):
    out = []
    for va, old, new, what in PATCHES:
        o = off(va) - NKOK_HEADER
        cur = bytes(body[o:o + len(old)])
        out.append((va, what, "factory" if cur == old else "patched" if cur == new else "unknown"))
    return out


def cmd_status(a) -> int:
    ok = True
    with open(a.card, "rb") as f:
        for base in COPIES:
            hdr, body = read_copy(f, base)
            good_sum = struct.unpack_from("<I", hdr, NKOK_SUM4)[0] == sum4(bytes(body))
            print("copy 0x%x: SUM4 %s" % (base, "OK" if good_sum else "BAD"))
            for va, what, st in states(body):
                print("  0x%08x %-8s %s" % (va, st, what))
                ok &= st == "patched"
            ok &= good_sum
    print("status: %s" % ("PATCHED" if ok else "NOT PATCHED"))
    return 0 if ok else 1


def cmd_patch(a) -> int:
    if not a.in_place:
        raise SystemExit("ze0_mapcard_unlock: patch writes the card; pass --in-place")
    with open(a.card, "r+b") as f:
        for base in COPIES:
            hdr, body = read_copy(f, base)
            st = states(body)
            if any(s == "unknown" for _, _, s in st):
                raise SystemExit("ze0_mapcard_unlock: copy 0x%x is not the EU 2011 Navi.exe "
                                 "this tool knows; nothing written" % base)
            for va, old, new, _ in PATCHES:
                o = off(va) - NKOK_HEADER
                body[o:o + len(new)] = new
                f.seek(base + off(va))
                f.write(new)
            total = sum4(bytes(body))
            f.seek(base + NKOK_SUM4)
            f.write(struct.pack("<I", total))
            print("copy 0x%x: patched, SUM4 0x%08x" % (base, total))
    return cmd_status(a)


def selftest() -> int:
    import os
    import tempfile

    fails = 0

    def check(label, got, want):
        nonlocal fails
        fails += got != want
        print("%s %s" % ("ok  " if got == want else "FAIL", label))

    length = max(off(va) + len(old) for va, old, _, _ in PATCHES) - NKOK_HEADER + 64
    length += -length % 4
    body = bytearray(os.urandom(length))
    for va, old, _, _ in PATCHES:
        o = off(va) - NKOK_HEADER
        body[o:o + len(old)] = old
    card = bytearray(COPIES[1] + NKOK_HEADER + length)
    for base in COPIES:
        struct.pack_into("<I", card, base, length)
        card[base + NKOK_TAG:base + NKOK_TAG + 4] = b"SUM4"
        struct.pack_into("<I", card, base + NKOK_SUM4, sum4(bytes(body)))
        card[base + NKOK_HEADER:base + NKOK_HEADER + length] = body
    fd, path = tempfile.mkstemp(suffix=".img")
    os.close(fd)
    try:
        open(path, "wb").write(card)
        ns = argparse.Namespace(card=path, in_place=True)
        check("factory card is not patched", cmd_status(ns), 1)
        check("patch gives PATCHED", cmd_patch(ns), 0)
        check("patch twice still PATCHED", cmd_patch(ns), 0)
        data = open(path, "rb").read()
        check("DSK1: written in copy 2",
              data[COPIES[1] + off(0x001ce518):COPIES[1] + off(0x001ce518) + 12],
              "DSK1:\0".encode("utf-16le"))
        with open(path, "r+b") as f:
            f.seek(COPIES[0] + off(0x004beafa))
            f.write(b"\xff\xff")
        try:
            cmd_patch(ns)
            check("unknown bytes refused", False, True)
        except SystemExit:
            check("unknown bytes refused", True, True)
    finally:
        os.unlink(path)
    print("selftest: %s" % ("PASS" if not fails else "FAIL (%d)" % fails))
    return 0 if not fails else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--selftest", action="store_true", help="run the built-in tests")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("status")
    s.add_argument("card")
    s = sub.add_parser("patch")
    s.add_argument("card")
    s.add_argument("--in-place", action="store_true", help="write the card (required)")
    a = p.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.cmd == "status":
        return cmd_status(a)
    if a.cmd == "patch":
        return cmd_patch(a)
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
