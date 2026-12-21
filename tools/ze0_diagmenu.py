#!/usr/bin/env python3
"""Make the service menu (System Diagnostic Menu) work with an EU card in a US unit.

Why
---
The hidden menu (MAP x3, audio POWER x2, MAP) is drawn by the AUI control
``DiagnosisCC.dll`` from the card's image A. The EU 2011 build of that DLL
imports ``SYS_INF.dll!SYS_DiagConnectTblClear``. ``SYS_INF.dll`` is not on the
card: it lives in the unit's kernel NK1, and the US NK1 (``QY7200ND``,
``X110NBNI.147``) has no such export (its SYS_INF exports 17 names, the
``SYS_DiagLog*`` family but no ``SYS_DiagConnectTblClear``). The import fails,
AuiApp logs ``Failed initialize control`` at start-up, and later the key
sequence switches the screen state to ``SLF_SYSTEM_DIAGNOSTIC_MENU`` with no
control to draw it: the map stays on screen and touches scroll the map. This
is the only import of the whole EU image A that the US NK1 cannot resolve
(EXP-2026-12-21-M6.29-service-menu-eu-card).

What this tool changes
----------------------
It renames that one import to ``SYS_DiagLogisNow``, an export the US NK1 has.
The only caller (DiagnosisCC fn ``0x0321e7b0``) calls it with no arguments
and drops the result; ``SYS_DiagLogisNow`` only range-checks its argument and
reads one byte, so the call becomes a harmless read and the connection table
is simply not cleared there (the US DiagnosisCC never calls it at all). The
name string is in the uncompressed image A, once per copy (NB00 at 0x200000,
NB01 at 0x2000000). The tool patches both copies and fixes each copy's SUM4.

Usage::

    ze0_diagmenu.py find CARD.img           # where the import is, no writes
    ze0_diagmenu.py patch CARD.img --in-place
    ze0_diagmenu.py verify CARD.img         # PASS when both copies are patched
    ze0_diagmenu.py --selftest

CARD may be an image file or the SD card's block device. Only image A is read
and written. No vendor bytes are stored in the repository.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import array
import struct
import sys

COPIES = (0x200000, 0x2000000)   # image A, NB00 / NB01
NKOK_LEN = 0x00
NKOK_TAG = 0x30
NKOK_SUM4 = 0x34
NKOK_HEADER = 0x200

OLD = b"SYS_DiagConnectTblClear\x00"
NEW = b"SYS_DiagLogisNow".ljust(len(OLD), b"\x00")


def sum4(body: bytes) -> int:
    """LE-u32 sum of the image body (the bytes after the 512-byte header)."""
    if len(body) % 4:
        raise SystemExit("ze0_diagmenu: image A length is not a multiple of 4")
    words = array.array("I")
    words.frombytes(body)
    if sys.byteorder != "little":
        words.byteswap()
    return sum(words) & 0xFFFFFFFF


def read_copy(f, base: int):
    f.seek(base)
    hdr = f.read(NKOK_HEADER)
    if len(hdr) < NKOK_HEADER or hdr[NKOK_TAG:NKOK_TAG + 4] != b"SUM4":
        raise SystemExit("ze0_diagmenu: no SUM4 image A header at 0x%x" % base)
    length = struct.unpack_from("<I", hdr, NKOK_LEN)[0]
    body = f.read(length)
    if len(body) != length:
        raise SystemExit("ze0_diagmenu: image A at 0x%x runs past the card end" % base)
    return hdr, bytearray(body)


def locate(body: bytes):
    """Return ('old'|'new', offset in body) of the import name, or None."""
    hits = []
    for state, needle in (("old", OLD), ("new", NEW)):
        start = 0
        while True:
            i = body.find(needle, start)
            if i < 0:
                break
            # an import-by-name entry: u16 hint right before the name
            if i >= 2:
                hits.append((state, i))
            start = i + 1
    if not hits:
        return None
    if len(hits) > 1:
        raise SystemExit("ze0_diagmenu: import name found %d times in one copy" % len(hits))
    return hits[0]


def scan(path: str):
    out = []
    with open(path, "rb") as f:
        for base in COPIES:
            hdr, body = read_copy(f, base)
            stored = struct.unpack_from("<I", hdr, NKOK_SUM4)[0]
            out.append((base, locate(body), stored, sum4(bytes(body))))
    return out


def cmd_find(a) -> int:
    for base, hit, stored, computed in scan(a.card):
        where = "not found" if hit is None else "%s at card 0x%x" % (
            hit[0], base + NKOK_HEADER + hit[1])
        print("copy 0x%x: import %s, SUM4 stored=0x%08x computed=0x%08x" % (
            base, where, stored, computed))
    return 0


def cmd_patch(a) -> int:
    if not a.in_place:
        raise SystemExit("ze0_diagmenu: patch writes the card; pass --in-place")
    with open(a.card, "r+b") as f:
        for base in COPIES:
            hdr, body = read_copy(f, base)
            hit = locate(body)
            if hit is None:
                raise SystemExit("ze0_diagmenu: copy 0x%x has no SYS_DiagConnectTblClear "
                                 "import (not an EU 2011 card?)" % base)
            state, off = hit
            if state == "old":
                body[off:off + len(OLD)] = NEW
                f.seek(base + NKOK_HEADER + off)
                f.write(NEW)
            total = sum4(bytes(body))
            f.seek(base + NKOK_SUM4)
            f.write(struct.pack("<I", total))
            print("copy 0x%x: import %s, SUM4 0x%08x" % (
                base, "patched" if state == "old" else "already patched", total))
    return cmd_verify(a)


def cmd_verify(a) -> int:
    ok = True
    for base, hit, stored, computed in scan(a.card):
        good = hit is not None and hit[0] == "new" and stored == computed
        ok &= good
        print("copy 0x%x: import %s, SUM4 %s -> %s" % (
            base, "missing" if hit is None else hit[0],
            "OK" if stored == computed else "BAD", "OK" if good else "FAIL"))
    print("verify: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def selftest() -> int:
    import os
    import tempfile

    fails = 0

    def check(label, got, want):
        nonlocal fails
        good = got == want
        fails += not good
        print("%s %s" % ("ok  " if good else "FAIL", label))

    body = bytearray(os.urandom(0x1000))
    body[0x800:0x802] = b"\x01\x00"
    body[0x802:0x802 + len(OLD)] = OLD
    card = bytearray(b"\xff" * (COPIES[1] + NKOK_HEADER + len(body)))
    for base in COPIES:
        hdr = bytearray(NKOK_HEADER)
        struct.pack_into("<I", hdr, NKOK_LEN, len(body))
        hdr[NKOK_TAG:NKOK_TAG + 4] = b"SUM4"
        struct.pack_into("<I", hdr, NKOK_SUM4, sum4(bytes(body)))
        card[base:base + NKOK_HEADER] = hdr
        card[base + NKOK_HEADER:base + NKOK_HEADER + len(body)] = body
    fd, path = tempfile.mkstemp(suffix=".img")
    os.close(fd)
    try:
        with open(path, "wb") as f:
            f.write(card)
        ns = argparse.Namespace(card=path, in_place=True)
        check("unpatched card fails verify", cmd_verify(ns), 1)
        check("patch passes verify", cmd_patch(ns), 0)
        data = open(path, "rb").read()
        for base in COPIES:
            off = base + NKOK_HEADER + 0x802
            check("copy 0x%x holds the new name" % base, data[off:off + len(NEW)], NEW)
            check("copy 0x%x hint kept" % base, data[off - 2:off], b"\x01\x00")
        check("patch twice is a no-op", cmd_patch(ns), 0)
        check("card size unchanged", os.path.getsize(path), len(card))
        with open(path, "r+b") as f:
            f.seek(COPIES[1] + NKOK_HEADER + 0x10)
            f.write(b"\x00\x00\x00\x01")
        check("bad SUM4 fails verify", cmd_verify(ns), 1)
    finally:
        os.unlink(path)
    print("selftest: %s" % ("PASS" if not fails else "FAIL (%d)" % fails))
    return 0 if not fails else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--selftest", action="store_true", help="run the built-in tests")
    sub = p.add_subparsers(dest="cmd")
    for name in ("find", "patch", "verify"):
        s = sub.add_parser(name)
        s.add_argument("card")
        if name == "patch":
            s.add_argument("--in-place", action="store_true",
                           help="write the card (required)")
    a = p.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.cmd == "find":
        return cmd_find(a)
    if a.cmd == "patch":
        return cmd_patch(a)
    if a.cmd == "verify":
        return cmd_verify(a)
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
