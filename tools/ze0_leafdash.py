#!/usr/bin/env python3
"""Put LEAFDASH.DLL (diagnostic screens, tools/leafdash/) on a QY7 card.

What it does
------------
* copies the DLL to the root of the card's FAT32 partition (``\\SystemSD\\`` on
  the unit);
* changes image A so that the unit's screen program loads it once after start.

Every screen event in ``ScreenStateCC.dll`` goes through one import thunk
(EU VA ``0x02c98bbc``). Its address word is pointed at a small loader, which
calls ``LoadLibraryW`` on the first event only and then always continues in
the real handler. The loader sits in the handler of a Japanese toll-card
event (EU VA ``0x02b59828``, 164 bytes) that never comes on this unit. When
the DLL is missing the unit works as before. The method is leafmod's
(wbielak-stack/OSM2Leaf, GPL-3.0), moved to firmware X210ECNI.158.

One more instruction is changed, in ``Vehicle.exe`` (EU VA ``0x00048ff2``): the
EU program clears "the car supports Light Off Delay" before it fills the
Comfort page, the US one does not. Without that store the COMFORT page of
LEAFDASH can use the unit's own dialogue for this item.

Only the EU 2011 card (X210ECNI.158) is supported. The factory bytes of the
handler are not stored here, only their SHA-256, so ``unpatch`` needs the
factory image to copy them from. Both copies of image A (0x200000 and
0x2000000) are changed and their SUM4 is fixed.

Usage::

    ze0_leafdash.py find CARD.img
    ze0_leafdash.py patch CARD.img --dll LEAFDASH.DLL --in-place
    ze0_leafdash.py verify CARD.img [--dll LEAFDASH.DLL]
    ze0_leafdash.py unpatch CARD.img --factory ORIGINAL.img --in-place
    ze0_leafdash.py --selftest

CARD may be an image file or the SD card's block device.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ze0_diagmenu import (COPIES, NKOK_HEADER, NKOK_LEN, NKOK_SUM4,  # noqa: E402
                          NKOK_TAG, read_copy, sum4)

IAT = 0x01CDA1E4                # import slot of StateContext::EventHandler
THUNK = 0x02C98BBC              # mov.l @(pool),r0; mov.l @r0,r0; jmp @r0; nop; pool
CAVE = 0x02B59828               # dead handler, 164 bytes with its constants
CAVE_LEN = 0xA4
CAVE_SHA = "ea94ae92c8438e81"
LOADLIB = 0x02B45B8C            # LoadLibraryW thunk
FLAG = 0x01CFCFF0               # zeroed, unused end of ScreenStateCC's last data page
DLL_PATH = "\\SystemSD\\LEAFDASH.DLL"
NAME83 = b"LEAFDASHDLL"
THUNK_CODE = struct.pack("<4H", 0xD001, 0x6002, 0x402B, 0x0009)


def _page_fill(store: int) -> bytes:
    """Vehicle.exe, EU VA 0x00048fec..0x00048ffe."""
    return struct.pack("<9H", 0xE000, 0xD935, 0xE301, store, 0x8491, 0x620C, 0x3230, 0x891B,
                       0x8492)


FILL = {"factory": _page_fill(0x8083), "patched": _page_fill(0x0009)}


def loader() -> bytes:
    auto = CAVE + 4
    path = auto + 0x40
    c = struct.pack("<2H", 0x000B, 0xE000)      # the old handler: return 0
    c += struct.pack(
        "<22H",
        0xD00B, 0x6102, 0x2118, 0x8B0D,         # flag set already? -> real handler
        0xE101, 0x2012,                         # set it before the call: one try per start
        0x4F22, 0x2F46, 0x2F56, 0x7FF0,         # save pr, r4, r5; home area
        0xD407, 0xD008, 0x400B, 0x0009,         # LoadLibraryW(path)
        0x7F10, 0x65F6, 0x64F6, 0x4F26,
        0xD005, 0x6002, 0x402B, 0x0009)         # jump through the import slot
    c += struct.pack("<5I", auto, FLAG, path, LOADLIB, IAT)
    c += (DLL_PATH + "\0").encode("utf-16le")
    assert len(c) <= CAVE_LEN
    return c


SLOT = CAVE + 4 + 0x2C          # holds the loader's address; the thunk reads it


def locate(body: bytes):
    """Return (state, thunk, cave, page fill offsets) or None; state 'factory' or 'patched'.

    A card patched before the page fill was added counts as 'partly'."""
    fills = [(s, body.find(code)) for s, code in FILL.items() if code in body]
    if len(fills) != 1:
        return None
    for state, pool in (("factory", IAT), ("patched", SLOT)):
        i = body.find(THUNK_CODE + struct.pack("<I", pool))
        if i < 0:
            continue
        cave = i - THUNK + CAVE
        if cave < 0:
            return None
        here = body[cave:cave + CAVE_LEN]
        if state == "factory" and hashlib.sha256(here).hexdigest().startswith(CAVE_SHA):
            return state, i, cave, fills[0][1]
        if state == "patched" and here.startswith(loader()):
            return state if fills[0][0] == state else "partly", i, cave, fills[0][1]
    return None


def write_image(card: str, factory: str | None) -> None:
    """Patch both copies, or restore them from the FACTORY image."""
    with open(card, "r+b") as f:
        plan = []                       # nothing is written until both copies pass
        for base in COPIES:
            hdr, body = read_copy(f, base)
            if struct.unpack_from("<I", hdr, NKOK_SUM4)[0] != sum4(bytes(body)):
                raise SystemExit("ze0_leafdash: copy 0x%x has a bad SUM4, not touched" % base)
            hit = locate(bytes(body))
            if hit is None:
                raise SystemExit("ze0_leafdash: copy 0x%x is not firmware X210ECNI.158 "
                                 "(EU 2011 card), not touched" % base)
            _, thunk, cave, fill = hit
            code, pool, page = loader(), SLOT, FILL["patched"]
            if factory:
                with open(factory, "rb") as g:
                    orig = bytes(read_copy(g, base)[1])
                was = locate(orig)
                if was is None or was[0] != "factory":
                    raise SystemExit("ze0_leafdash: %s is not a factory EU 2011 image" % factory)
                code, pool, page = orig[was[2]:was[2] + CAVE_LEN], IAT, FILL["factory"]
            word = struct.pack("<I", pool)
            body[cave:cave + len(code)] = code
            body[thunk + 8:thunk + 12] = word
            body[fill:fill + len(page)] = page
            plan += [(base + NKOK_HEADER + cave, code), (base + NKOK_HEADER + thunk + 8, word),
                     (base + NKOK_HEADER + fill, page),
                     (base + NKOK_SUM4, struct.pack("<I", sum4(bytes(body))))]
        for off, data in plan:
            f.seek(off)
            f.write(data)


# ---- the FAT32 partition: one file in the root directory ----

class Fat32:
    def __init__(self, f):
        self.f = f
        mbr = self._rd(0, 512)
        parts = [struct.unpack_from("<I", mbr, 0x1BE + 16 * i + 8)[0] * 512
                 for i in range(4) if mbr[0x1BE + 16 * i + 4] in (0x0B, 0x0C)]
        if mbr[510:512] != b"\x55\xaa" or not parts:
            raise SystemExit("ze0_leafdash: no FAT32 partition on this card")
        self.part = parts[0]
        bs = self._rd(self.part, 512)
        bps, spc, res, self.nfat = struct.unpack_from("<HBHB", bs, 11)
        self.fsinfo = self.part + struct.unpack_from("<H", bs, 48)[0] * bps
        self.fatlen = struct.unpack_from("<I", bs, 36)[0] * bps
        total = struct.unpack_from("<I", bs, 32)[0]
        self.root = struct.unpack_from("<I", bs, 44)[0]
        self.cs = bps * spc
        self.fat0 = self.part + res * bps
        self.data = self.fat0 + self.nfat * self.fatlen
        self.nclus = min((total * bps - (self.data - self.part)) // self.cs + 2, self.fatlen // 4)
        self.fat = bytearray(self._rd(self.fat0, self.fatlen))

    def _rd(self, off, n):
        self.f.seek(off)
        return self.f.read(n)

    def _get(self, c):
        return struct.unpack_from("<I", self.fat, 4 * c)[0] & 0x0FFFFFFF

    def chain(self, c):
        out = []
        while 2 <= c < 0x0FFFFFF8 and len(out) <= self.nclus:
            out.append(c)
            c = self._get(c)
        return out

    def _off(self, c):
        return self.data + (c - 2) * self.cs

    def entry(self):
        """(offset, first cluster, size) of our file or None, and the first free slot."""
        slot = None
        for c in self.chain(self.root):
            raw = self._rd(self._off(c), self.cs)
            for i in range(0, self.cs, 32):
                if raw[i] in (0x00, 0xE5):
                    if slot is None:
                        slot = self._off(c) + i
                    if raw[i] == 0:
                        return None, slot
                elif raw[i + 11] != 0x0F and raw[i:i + 11] == NAME83:
                    hi, = struct.unpack_from("<H", raw, i + 20)
                    lo, size = struct.unpack_from("<HI", raw, i + 26)
                    return (self._off(c) + i, hi << 16 | lo, size), slot
        return None, slot

    def read(self):
        e, _ = self.entry()
        if e is None:
            return None
        return b"".join(self._rd(self._off(c), self.cs) for c in self.chain(e[1]))[:e[2]]

    def _flush(self, delta):
        for k in range(self.nfat):
            self.f.seek(self.fat0 + k * self.fatlen)
            self.f.write(self.fat)
        info = self._rd(self.fsinfo, 512)
        if info[:4] == b"RRaA":
            free, = struct.unpack_from("<I", info, 488)
            if free != 0xFFFFFFFF:
                self.f.seek(self.fsinfo + 488)
                self.f.write(struct.pack("<I", free + delta))

    def _release(self, first):
        old = self.chain(first)
        for c in old:
            struct.pack_into("<I", self.fat, 4 * c, 0)
        return len(old)

    def put(self, data):
        e, slot = self.entry()
        back = self._release(e[1]) if e else 0
        slot = e[0] if e else slot
        if slot is None:
            raise SystemExit("ze0_leafdash: no free entry in the card's root directory")
        need = (len(data) + self.cs - 1) // self.cs
        free = []
        for c in range(3, self.nclus):
            if self._get(c) == 0:
                free.append(c)
                if len(free) == need:
                    break
        else:
            raise SystemExit("ze0_leafdash: the card is full")
        for i, c in enumerate(free):
            struct.pack_into("<I", self.fat, 4 * c, free[i + 1] if i + 1 < need else 0x0FFFFFFF)
            self.f.seek(self._off(c))
            self.f.write(data[i * self.cs:(i + 1) * self.cs].ljust(self.cs, b"\0"))
        self._flush(back - need)
        day = 0x5D98                    # 2026-12-24
        ent = struct.pack("<11sBBBHHHHHHHI", NAME83, 0x20, 0, 0, 0, day, day, free[0] >> 16,
                          0, day, free[0] & 0xFFFF, len(data))
        self.f.seek(slot)
        self.f.write(ent)

    def delete(self):
        e, _ = self.entry()
        if e:
            self._flush(self._release(e[1]))
            self.f.seek(e[0])
            self.f.write(b"\xe5")


def cmd_find(a) -> int:
    ok = True
    dll = open(a.dll, "rb").read() if getattr(a, "dll", None) else None
    with open(a.card, "rb") as f:
        for base in COPIES:
            hdr, body = read_copy(f, base)
            hit = locate(bytes(body))
            good = struct.unpack_from("<I", hdr, NKOK_SUM4)[0] == sum4(bytes(body))
            ok &= hit is not None and hit[0] == "patched" and good
            print("copy 0x%x: %s, SUM4 %s" % (base, "not X210ECNI.158" if hit is None else hit[0],
                                              "OK" if good else "BAD"))
        data = Fat32(f).read()
    same = data is not None and (dll is None or data == dll)
    print("LEAFDASH.DLL: %s" % ("missing" if data is None else "%d bytes%s" % (
        len(data), "" if same else ", NOT the given file")))
    a.ok = ok and same
    return 0


def cmd_verify(a) -> int:
    cmd_find(a)
    print("verify: %s" % ("PASS" if a.ok else "FAIL"))
    return 0 if a.ok else 1


def need_in_place(a):
    if not a.in_place:
        raise SystemExit("ze0_leafdash: this writes the card; pass --in-place")


def cmd_patch(a) -> int:
    need_in_place(a)
    with open(a.dll, "rb") as f:
        dll = f.read()
    if dll[:2] != b"MZ":
        raise SystemExit("ze0_leafdash: %s is not a DLL" % a.dll)
    write_image(a.card, None)
    with open(a.card, "r+b") as f:
        Fat32(f).put(dll)
    return cmd_verify(a)


def cmd_unpatch(a) -> int:
    need_in_place(a)
    write_image(a.card, a.factory)
    with open(a.card, "r+b") as f:
        Fat32(f).delete()
    return cmd_find(a)


def selftest() -> int:
    import tempfile
    global CAVE_SHA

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

    c = loader()
    word = lambda o: struct.unpack_from("<I", c, o)[0]  # noqa: E731
    # each mov.l @(disp,pc): address = (pc & ~3) + 4 + disp * 4
    for off, want in ((0x04, FLAG), (0x18, CAVE + 0x44), (0x1A, LOADLIB), (0x28, IAT)):
        ins, = struct.unpack_from("<H", c, off)
        expect("constant of loader +0x%02x" % off,
               (ins >> 12, word(((off & ~3) + 4) + (ins & 0xFF) * 4)), (0xD, want))
    expect("slot holds the loader's address", word(SLOT - CAVE), CAVE + 4)

    real, body = CAVE_SHA, bytearray(b"\x5a" * (THUNK - CAVE + 0x200))
    cave = bytes(range(CAVE_LEN))
    body[0x100:0x100 + CAVE_LEN] = cave
    at = 0x100 + THUNK - CAVE
    body[at:at + 12] = THUNK_CODE + struct.pack("<I", IAT)
    body[0x20:0x20 + len(FILL["factory"])] = FILL["factory"]
    CAVE_SHA = hashlib.sha256(cave).hexdigest()

    part = COPIES[1] + NKOK_HEADER + len(body)
    part += -part % 512
    img = bytearray(part + 512 * 200)
    struct.pack_into("<I", img, 0x1BE + 8, part // 512)
    img[0x1BE + 4] = 0x0C
    img[510:512] = b"\x55\xaa"
    struct.pack_into("<HBHB", img, part + 11, 512, 1, 2, 2)
    struct.pack_into("<IIIII", img, part + 32, 200, 1, 0, 2, 1)
    img[part + 512:part + 516] = b"RRaA"
    struct.pack_into("<I", img, part + 512 + 488, 190)
    for k in range(2):
        struct.pack_into("<3I", img, part + 1024 + 512 * k, 0x0FFFFFF8, 0x0FFFFFFF, 0x0FFFFFFF)
    for base in COPIES:
        struct.pack_into("<I", img, base + NKOK_LEN, len(body))
        img[base + NKOK_TAG:base + NKOK_TAG + 4] = b"SUM4"
        struct.pack_into("<I", img, base + NKOK_SUM4, sum4(bytes(body)))
        img[base + NKOK_HEADER:base + NKOK_HEADER + len(body)] = body
    with tempfile.TemporaryDirectory() as tmp:
        card, orig, dll = (os.path.join(tmp, n) for n in ("card", "orig", "dll"))
        for p, data in ((card, img), (orig, img), (dll, b"MZ" + bytes(range(256)) * 8)):
            with open(p, "wb") as f:
                f.write(data)
        ns = argparse.Namespace(card=card, dll=dll, factory=orig, in_place=True)
        expect("factory card fails verify", cmd_verify(ns), 1)
        expect("patch needs --in-place", refused(cmd_patch, argparse.Namespace(
            card=card, dll=dll, in_place=False)), True)
        expect("patch passes verify", cmd_patch(ns), 0)
        expect("patch twice passes", cmd_patch(ns), 0)
        with open(card, "rb") as f:
            fs = Fat32(f)
            used = sum(1 for c in range(3, fs.nclus) if fs._get(c))
            expect("file uses 5 clusters", used, 5)
            expect("free count follows", struct.unpack("<I", fs._rd(fs.fsinfo + 488, 4))[0], 185)
        cmd_unpatch(ns)
        with open(card, "rb") as f:
            now = f.read()
        expect("unpatch restores image A", now[:part] == bytes(img[:part]), True)
        with open(card, "rb") as f:
            expect("unpatch removes the file", Fat32(f).read(), None)
        CAVE_SHA = real
        expect("other firmware is refused", refused(cmd_patch, ns), True)
        with open(card, "rb") as f:
            expect("refused card is untouched", f.read() == now, True)
    print("selftest: %s" % ("PASS" if not fails else "FAIL (%d)" % fails))
    return 0 if not fails else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--selftest", action="store_true", help="run the built-in tests")
    sub = p.add_subparsers(dest="cmd")
    for name in ("find", "patch", "verify", "unpatch"):
        s = sub.add_parser(name)
        s.add_argument("card")
        if name in ("patch", "verify"):
            s.add_argument("--dll", required=name == "patch", help="LEAFDASH.DLL to copy or compare")
        if name == "unpatch":
            s.add_argument("--factory", required=True, help="factory EU 2011 card image")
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
