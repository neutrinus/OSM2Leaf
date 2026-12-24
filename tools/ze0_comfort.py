#!/usr/bin/env python3
"""Show every item of Settings > Comfort, whatever the car reports (QY7).

Why
---
The Comfort page lists the settings that the car's body computer (BCM, CAN
``0x71E``/``0x72E``) and the Intelligent Key unit (``0x71D``/``0x72D``) report
as supported. ``Vehicle.exe`` asks for them at start-up and writes a change
back with ``3B id value``. On the factory program an item the car does not
report is hidden, and with none reported the Comfort button is grey
(EXP-2026-12-24-M1.69-comfort-items).

What this tool changes
----------------------
One function of ``Vehicle.exe`` (EU fn ``0x00035af8``) reads the car's answer
to "which settings do you support" (``3B 00``, ``3B 20``, ``3B 40``). The
patch takes the support bit of every item as 1 (``mov #1,r1`` for
``and r9,r1`` at ``0x00035b42``). A control unit that does not answer still
shows nothing: the function only runs on an answer.

The bit "there is a next group" right after it (``and r9,r3`` at
``0x00035b5c``) is left alone: with that forced too, a control unit that
refuses ``3B 20`` ends the dialogue and the whole Comfort button goes grey
(seen in the emulator). So Light Sensitivity (``37``) and the wiper item
(``47``) stay hidden on a car whose BCM reports nothing above id ``20``.

Both the page and the code that sends a change use these flags. A patch of the
page alone gives dead switches: the program sends nothing for an item that it
holds as unsupported.

An item shown this way may have no effect: the car decides what a write does.
In the emulator a refused write (``7F 3B 12``) leaves the item as it was. Use
the patch for a trial, and ``unpatch`` to go back.

*Light Off Delay* does not appear on an EU card even so: the EU skin has no
row for it (the US skin does). The US skin in turn has no rows for Selective
Door Unlock and Intelligent Key Lock/Unlock.

The code is not compressed in image A. The tool finds the function by its
instructions, patches both copies (NB00 at 0x200000, NB01 at 0x2000000) and
fixes each copy's SUM4.

Usage::

    ze0_comfort.py find CARD.img                # state, no writes
    ze0_comfort.py patch CARD.img --in-place
    ze0_comfort.py verify CARD.img              # PASS when both copies are patched
    ze0_comfort.py unpatch CARD.img --in-place  # factory code back
    ze0_comfort.py --selftest

CARD may be an image file or the SD card's block device. Only image A is read
and written.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ze0_diagmenu import (COPIES, NKOK_HEADER, NKOK_LEN, NKOK_SUM4,  # noqa: E402
                          NKOK_TAG, read_copy, sum4)


def _parser(item_bit: int) -> bytes:
    """EU VA 0x00035b3c..0x00035b62; the same words on the US card."""
    return struct.pack("<19H", 0x611C, 0x410D, 0x6023, item_bit, 0x0814, 0x731C,
                       0x6033, 0x027E, 0x622E, 0x6023, 0x88FF, 0x8FE6, 0x6433,
                       0x8455, 0x6293, 0x6303, 0x2399, 0xA001, 0x2630)


FACTORY = _parser(0x2199)
PATCHED = _parser(0xE101)


def locate(body: bytes):
    """Return ('factory'|'patched', offset in body) or None."""
    hits = []
    for state, needle in (("factory", FACTORY), ("patched", PATCHED)):
        i = body.find(needle)
        while i >= 0:
            hits.append((state, i))
            i = body.find(needle, i + 1)
    if len(hits) > 1:
        raise SystemExit("ze0_comfort: answer parser found %d times in one copy" % len(hits))
    return hits[0] if hits else None


def scan(path: str):
    out = []
    with open(path, "rb") as f:
        for base in COPIES:
            hdr, body = read_copy(f, base)
            stored = struct.unpack_from("<I", hdr, NKOK_SUM4)[0]
            out.append((base, locate(bytes(body)), stored == sum4(bytes(body))))
    return out


def cmd_find(a) -> int:
    for base, hit, good in scan(a.card):
        print("copy 0x%x: parser %s, SUM4 %s" % (
            base, "not found" if hit is None else
            "%s at card 0x%x" % (hit[0], base + NKOK_HEADER + hit[1]),
            "OK" if good else "BAD"))
    return 0


def write_state(a, new: bytes) -> None:
    if not a.in_place:
        raise SystemExit("ze0_comfort: this writes the card; pass --in-place")
    with open(a.card, "r+b") as f:
        plan = []                       # nothing is written until both copies pass
        for base in COPIES:
            hdr, body = read_copy(f, base)
            if struct.unpack_from("<I", hdr, NKOK_SUM4)[0] != sum4(bytes(body)):
                raise SystemExit("ze0_comfort: copy 0x%x has a bad SUM4, not touched" % base)
            hit = locate(bytes(body))
            if hit is None:
                raise SystemExit("ze0_comfort: copy 0x%x has no Comfort answer parser "
                                 "(not a 2011-2012 card?)" % base)
            body[hit[1]:hit[1] + len(new)] = new
            plan.append((base + NKOK_HEADER + hit[1], new))
            plan.append((base + NKOK_SUM4, struct.pack("<I", sum4(bytes(body)))))
        for off, data in plan:
            f.seek(off)
            f.write(data)


def cmd_patch(a) -> int:
    write_state(a, PATCHED)
    return cmd_verify(a)


def cmd_unpatch(a) -> int:
    write_state(a, FACTORY)
    return cmd_find(a)


def cmd_verify(a) -> int:
    ok = True
    for base, hit, good in scan(a.card):
        fine = hit is not None and hit[0] == "patched" and good
        ok &= fine
        print("copy 0x%x: parser %s, SUM4 %s -> %s" % (
            base, "missing" if hit is None else hit[0],
            "OK" if good else "BAD", "OK" if fine else "FAIL"))
    print("verify: %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def selftest() -> int:
    import tempfile

    fails = 0

    def expect(label, got, want):
        nonlocal fails
        fails += got != want
        print("%s %s" % ("ok  " if got == want else "FAIL", label))

    def refused(fn, ns) -> bool:
        try:
            fn(ns)
        except SystemExit:
            return True
        return False

    def build(content) -> bytes:
        card = bytearray(b"\xff" * (COPIES[1] + NKOK_HEADER + len(content)))
        for base in COPIES:
            hdr = bytearray(NKOK_HEADER)
            struct.pack_into("<I", hdr, NKOK_LEN, len(content))
            hdr[NKOK_TAG:NKOK_TAG + 4] = b"SUM4"
            struct.pack_into("<I", hdr, NKOK_SUM4, sum4(bytes(content)))
            card[base:base + NKOK_HEADER] = hdr
            card[base + NKOK_HEADER:base + NKOK_HEADER + len(content)] = content
        return bytes(card)

    expect("one instruction differs",
           [i for i in range(0, len(FACTORY), 2) if FACTORY[i:i + 2] != PATCHED[i:i + 2]],
           [6])
    body = bytearray(b"\x5a" * 0x1000)
    body[0x400:0x400 + len(FACTORY)] = FACTORY
    fd, path = tempfile.mkstemp(suffix=".img")
    os.close(fd)
    try:
        def put(data):
            with open(path, "wb") as f:
                f.write(data)

        def get():
            with open(path, "rb") as f:
                return f.read()

        ns = argparse.Namespace(card=path, in_place=True)
        factory = build(body)
        put(factory)
        expect("factory card fails verify", cmd_verify(ns), 1)
        expect("patch needs --in-place",
               refused(cmd_patch, argparse.Namespace(card=path, in_place=False)), True)
        expect("patch passes verify", cmd_patch(ns), 0)
        diff = {i for i, (x, y) in enumerate(zip(factory, get())) if x != y}
        allowed = {b + NKOK_SUM4 + i for b in COPIES for i in range(4)}
        allowed |= {b + NKOK_HEADER + 0x400 + i for b in COPIES for i in range(len(FACTORY))}
        expect("only the parser and SUM4 change", diff <= allowed, True)
        expect("patch twice is a no-op", cmd_patch(ns), 0)
        cmd_unpatch(ns)
        expect("unpatch restores every byte", get() == factory, True)

        other = build(b"\x5a" * 0x1000)
        put(other)
        expect("card without the parser is refused", refused(cmd_patch, ns), True)
        expect("refused card is untouched", get() == other, True)

        bad = bytearray(factory)
        bad[COPIES[1] + NKOK_HEADER + 0x10] ^= 1
        put(bytes(bad))
        expect("bad SUM4 in copy 2 is refused", refused(cmd_patch, ns), True)
        expect("copy 1 is untouched too", get() == bytes(bad), True)
    finally:
        os.unlink(path)
    print("selftest: %s" % ("PASS" if not fails else "FAIL (%d)" % fails))
    return 0 if not fails else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--selftest", action="store_true", help="run the built-in tests")
    sub = p.add_subparsers(dest="cmd")
    for name in ("find", "patch", "verify", "unpatch"):
        s = sub.add_parser(name)
        s.add_argument("card")
        if name in ("patch", "unpatch"):
            s.add_argument("--in-place", action="store_true", help="write the card (required)")
    a = p.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.cmd is None:
        p.print_help()
        return 2
    return {"find": cmd_find, "patch": cmd_patch, "verify": cmd_verify,
            "unpatch": cmd_unpatch}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
