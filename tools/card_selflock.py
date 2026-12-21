#!/usr/bin/env python3
"""Make a ZE0 map card self-locking: put MapCardLock.exe in place of PRGUpdate.exe.

The card's own image B (two banks at 0x03E00000 and 0x04800000) runs only in
Software Update mode. With MapCardLock.exe as its updater, the card locks
itself with the PIN of the unit it is in, then leaves update mode
(EXP-2026-12-21-M2.31, task M6.28, tools/mapcard-lock/). Normal mode (NK1 from
the unit flash + image A from the card) does not use image B, so the card is
otherwise unchanged.

Usage:
  card_selflock.py status CARD            # which updater each B bank holds
  card_selflock.py apply CARD --exe EXE   # patch both banks in place
  card_selflock.py --selftest

CARD may be an image file or the SD card's block device; only the two banks
(10 MiB each) are read and written. Bank layout, SUM4 and the module
replacement follow LeafSDTools ci/make-card-image.py (GPL-3.0,
developerfromjokela/leafsdtools 59c83fe), which does the same for its own
card.

SPDX-License-Identifier: GPL-3.0-or-later
"""
import argparse
import hashlib
import struct
import sys

BANKS = (0x03E00000, 0x04800000)
BANK_SIZE = 0xA00000
NB_HEADER = 0x200
PHYSFIRST = 0x88000000
ROM_SIG = b"ECEC"
MARKER = b"MAP CARD LOCK"


def u16(b, o):
    return struct.unpack_from("<H", b, o)[0]


def u32(b, o):
    return struct.unpack_from("<I", b, o)[0]


def align(v, a):
    return (v + a - 1) & ~(a - 1)


def sum2(img, length):
    """QY7 SUM2 (+0x30): low 16 bits of the byte sum, its own two bytes as zero."""
    return (sum(img[:length]) - img[0x30] - img[0x31]) & 0xFFFF


def tagged(img):
    return bytes(img[0x80:0x84]) == b"SUM4"


def write_sums(img, length):
    """SUM4 first when the image carries the tag, then SUM2, which covers it."""
    if tagged(img):
        struct.pack_into("<I", img, 0x84, sum4(img, length))
    struct.pack_into("<H", img, 0x30, sum2(img, length))


def sum4(img, length):
    """QY7 SUM4: 32-bit word sum without the length/checksum fields."""
    total = 0
    for o in range(0, length & ~3, 4):
        if 0x30 <= o < 0x36 or 0x84 <= o < 0x8C:
            continue
        total += u32(img, o)
    return total & 0xFFFFFFFF


def parse_pe(exe):
    pe = u32(exe, 0x3C)
    if exe[pe:pe + 4] != b"PE\0\0":
        raise ValueError("input is not a PE image")
    if u16(exe, pe + 4) != 0x01A6:
        raise ValueError("not an SH-4 executable")
    count, opt_size = u16(exe, pe + 6), u16(exe, pe + 20)
    opt = pe + 24
    if u16(exe, opt) != 0x10B or u16(exe, opt + 68) != 9:
        raise ValueError("expected a Windows CE PE32 executable")
    pe_info = {
        "entry": u32(exe, opt + 16), "vbase": u32(exe, opt + 28),
        "size": u32(exe, opt + 56),
        "imports": struct.unpack_from("<II", exe, opt + 104),
        "resources": struct.unpack_from("<II", exe, opt + 112),
    }
    sections = []
    table = opt + opt_size
    for i in range(count):
        o = table + i * 40
        vsize, rva, psize, raw = struct.unpack_from("<IIII", exe, o + 8)
        flags = u32(exe, o + 36)
        if flags & 0x02000000:      # discardable (.reloc)
            continue
        if raw + psize > len(exe):
            raise ValueError("PE section beyond end of file")
        data = exe[raw:raw + min(psize, vsize)]
        sections.append({"rva": rva, "vsize": vsize, "psize": len(data),
                         "flags": flags, "data": data})
    sections.sort(key=lambda s: s["rva"])
    return pe_info, sections


def rom_header(bank):
    """Validate one bank; return (img view, length, romhdr offset)."""
    if len(bank) != BANK_SIZE:
        raise ValueError("bank must be 0x%x bytes" % BANK_SIZE)
    img = memoryview(bank)[NB_HEADER:]
    if bytes(img[0x40:0x44]) != ROM_SIG:
        raise ValueError("ECEC signature missing")
    length = u32(img, 0x32)
    if length != u32(bank, 0) or length > BANK_SIZE - NB_HEADER:
        raise ValueError("length fields disagree")
    if tagged(img):
        # LeafSDTools' own images carry SUM4 and a stale SUM2; factory images only SUM2.
        if length != u32(img, 0x88) or sum4(img, length) != u32(img, 0x84):
            raise ValueError("SUM4 checksum is wrong")
    elif sum2(img, length) != u16(img, 0x30):
        raise ValueError("SUM2 checksum is wrong")
    romhdr = u32(img, 0x44) - PHYSFIRST
    if u32(img, romhdr + 0x0C) - PHYSFIRST != length:
        raise ValueError("ROMHDR physlast does not match the length")
    if u16(img, romhdr + 0x44) != 0x01A6:
        raise ValueError("ROMHDR cpu is not SH-4")
    return img, length, romhdr


def modules(img, romhdr):
    rom = img.tobytes()
    out = []
    toc = romhdr + 0x54
    for i in range(u32(img, romhdr + 0x10)):
        entry = toc + i * 0x20
        no = u32(img, entry + 0x10) - PHYSFIRST
        name = rom[no:rom.index(b"\0", no)].decode("latin1").lower()
        e32 = u32(img, entry + 0x14) - PHYSFIRST
        load = u32(img, entry + 0x1C)
        out.append({"name": name, "entry": entry, "e32": e32, "o32": u32(img, entry + 0x18) - PHYSFIRST,
                    "load": load, "end": load + u32(img, e32 + 0x14), "index": i,
                    "filesize": u32(img, entry + 0x0C)})
    return out


def updater_kind(img, romhdr):
    for m in modules(img, romhdr):
        if m["name"] != "prgupdate.exe":
            continue
        rom = img.tobytes()
        start = u32(img, m["o32"] + 0x0C) - PHYSFIRST     # first section data
        nsec = u16(img, m["e32"])
        end = max(u32(img, m["o32"] + i * 0x18 + 0x0C) - PHYSFIRST + u32(img, m["o32"] + i * 0x18 + 0x08)
                  for i in range(nsec))
        body = rom[start:end]
        kind = "MapCardLock" if MARKER in body else "stock or other"
        return kind, m["filesize"], hashlib.sha256(body).hexdigest()[:16]
    raise ValueError("PRGUpdate.exe not in the ROM TOC")


def patch_bank(bank, exe):
    """Replace PRGUpdate.exe in one bank (bytearray, modified in place)."""
    img, length, romhdr = rom_header(bank)
    mods = modules(img, romhdr)
    target = next((m for m in mods if m["name"] == "prgupdate.exe"), None)
    if target is None:
        raise ValueError("PRGUpdate.exe not in the ROM TOC")
    others = [(m["load"], m["end"]) for m in mods if m is not target]
    max_load = max(m["end"] for m in mods)
    pe, sections = parse_pe(exe)

    # Sections are mapped in place page by page: each starts on 4 KiB.
    cursor = align(length, 0x1000)
    for s in sections:
        if s["psize"]:
            s["offset"] = cursor
            cursor = align(cursor + s["psize"], 0x1000)
        else:
            s["offset"] = None
    o32 = align(cursor, 4)
    e32 = align(o32 + len(sections) * 0x18, 4)
    new_length = align(align(e32 + 0x74, 0x100) + align(max(s["vsize"] for s in sections), 0x1000), 4)
    if NB_HEADER + new_length > len(bank):
        raise ValueError("MapCardLock.exe does not fit in the bank")

    load_va = target["load"]
    if any(a < load_va + pe["size"] and b > load_va for a, b in others):
        load_va = align(max_load, 0x1000)
    img[length:new_length] = b"\0" * (new_length - length)
    for s in sections:
        if s["offset"] is not None:
            img[s["offset"]:s["offset"] + s["psize"]] = s["data"]
    for i, s in enumerate(sections):
        data_off = s["offset"] if s["offset"] is not None else new_length
        struct.pack_into("<IIIIII", img, o32 + i * 0x18, s["vsize"], s["rva"], s["psize"],
                         PHYSFIRST + data_off, pe["vbase"] + s["rva"], s["flags"] & ~0x00F00000)
    e = bytearray(0x74)
    struct.pack_into("<HHII", e, 0, len(sections), 0x010F, pe["entry"], pe["vbase"])
    struct.pack_into("<HH", e, 0x0C, 5, 0)
    struct.pack_into("<III", e, 0x10, 0x10000, pe["size"], 0)
    struct.pack_into("<I", e, 0x20, u32(img, target["e32"] + 0x20))
    struct.pack_into("<II", e, 0x2C, *pe["imports"])
    struct.pack_into("<II", e, 0x34, *pe["resources"])      # FindResource (font)
    struct.pack_into("<H", e, 0x6C, 9)
    img[e32:e32 + 0x74] = e
    struct.pack_into("<I", img, target["entry"] + 0x0C, len(exe))
    struct.pack_into("<III", img, target["entry"] + 0x14, PHYSFIRST + e32, PHYSFIRST + o32, load_va)
    struct.pack_into("<I", img, romhdr + 0x0C, PHYSFIRST + new_length)
    struct.pack_into("<I", img, 0x32, new_length)
    if tagged(img):
        struct.pack_into("<I", img, 0x88, new_length)
    struct.pack_into("<I", bank, 0, new_length)
    write_sums(img, new_length)
    img.release()
    return length, new_length


def read_bank(f, off):
    f.seek(off)
    b = bytearray(f.read(BANK_SIZE))
    if len(b) != BANK_SIZE:
        raise ValueError("card ends inside bank 0x%x" % off)
    return b


def cmd_status(card):
    with open(card, "rb") as f:
        for off in BANKS:
            bank = read_bank(f, off)
            img, length, romhdr = rom_header(bank)
            kind, size, digest = updater_kind(img, romhdr)
            print("bank 0x%08x: length 0x%x sums ok, PRGUpdate.exe = %s (%d B, body sha256 %s)"
                  % (off, length, kind, size, digest))
            img.release()
    return 0


def cmd_apply(card, exe_path):
    exe = open(exe_path, "rb").read()
    if MARKER not in exe:
        raise SystemExit("%s does not look like MapCardLock.exe (no marker)" % exe_path)
    with open(card, "r+b") as f:
        banks = []
        for off in BANKS:
            bank = read_bank(f, off)
            img, _, romhdr = rom_header(bank)
            kind = updater_kind(img, romhdr)[0]
            img.release()
            if kind == "MapCardLock":
                raise SystemExit("bank 0x%x already holds MapCardLock; start from a card with the stock updater" % off)
            banks.append(bank)
        for off, bank in zip(BANKS, banks):     # validate both before writing either
            old, new = patch_bank(bank, exe)
            img, _, romhdr = rom_header(bank)  # re-validates SUM4
            img.release()
            print("bank 0x%08x: length 0x%x -> 0x%x, SUM2 0x%04x" % (off, old, new, u16(bank, NB_HEADER + 0x30)))
        for off, bank in zip(BANKS, banks):
            f.seek(off)
            f.write(bank)
    return 0


# --- selftest: a synthetic bank and PE, no vendor bytes --------------------

def _fake_pe(marker=MARKER):
    exe = bytearray(0x600)
    exe[0:2] = b"MZ"
    struct.pack_into("<I", exe, 0x3C, 0x80)
    exe[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HH", exe, 0x84, 0x01A6, 2)
    struct.pack_into("<H", exe, 0x94, 0xE0)
    opt = 0x98
    struct.pack_into("<H", exe, opt, 0x10B)
    struct.pack_into("<I", exe, opt + 16, 0x1000)
    struct.pack_into("<I", exe, opt + 28, 0x10000)
    struct.pack_into("<I", exe, opt + 56, 0x3000)
    struct.pack_into("<H", exe, opt + 68, 9)
    sec = opt + 0xE0
    for i, (name, rva, flags) in enumerate(((b".text", 0x1000, 0x60000020), (b".data", 0x2000, 0xC0000040))):
        o = sec + i * 40
        exe[o:o + 8] = name.ljust(8, b"\0")
        struct.pack_into("<IIII", exe, o + 8, 0x100, rva, 0x100, 0x400 + i * 0x100)
        struct.pack_into("<I", exe, o + 36, flags)
    exe[0x400:0x400 + len(marker)] = marker
    return bytes(exe)


def _fake_bank(with_sum4=False):
    bank = bytearray(b"\xff" * BANK_SIZE)
    img = memoryview(bank)[NB_HEADER:]
    length = 0x3000
    img[:length] = b"\0" * length
    img[0x40:0x44] = ROM_SIG
    romhdr = 0x100
    struct.pack_into("<I", img, 0x44, PHYSFIRST + romhdr)
    if with_sum4:
        img[0x80:0x84] = b"SUM4"
    struct.pack_into("<II", img, romhdr + 0x08, PHYSFIRST, PHYSFIRST + length)
    struct.pack_into("<I", img, romhdr + 0x10, 2)
    struct.pack_into("<H", img, romhdr + 0x44, 0x01A6)
    toc = romhdr + 0x54
    for i, (name, load) in enumerate(((b"nk.exe", 0x88000000), (b"PRGUpdate.exe", 0x00010000))):
        entry = toc + i * 0x20
        no = 0x800 + i * 0x20
        img[no:no + len(name)] = name
        e32, o32 = 0x900 + i * 0x80, 0xA00 + i * 0x80
        struct.pack_into("<H", img, e32, 1)
        struct.pack_into("<I", img, e32 + 0x14, 0x2000)
        struct.pack_into("<IIIIII", img, o32, 0x100, 0x1000, 0x100, PHYSFIRST + 0x1000 + i * 0x100, 0, 0)
        struct.pack_into("<I", img, entry + 0x0C, 0x200)
        struct.pack_into("<IIII", img, entry + 0x10, PHYSFIRST + no, PHYSFIRST + e32, PHYSFIRST + o32, load)
    img[0x1100:0x1108] = b"STOCKUPD"
    struct.pack_into("<I", img, 0x32, length)
    if with_sum4:
        struct.pack_into("<I", img, 0x88, length)
    struct.pack_into("<I", bank, 0, length)
    write_sums(img, length)
    img.release()
    return bank


def selftest():
    import os, tempfile
    fails = []

    def check(name, cond):
        print("  %-52s %s" % (name, "ok" if cond else "FAIL"))
        if not cond:
            fails.append(name)

    bank = _fake_bank()
    img, length, romhdr = rom_header(bank)
    check("synthetic bank validates", length == 0x3000)
    check("stock updater recognised", updater_kind(img, romhdr)[0] == "stock or other")
    img.release()
    old, new = patch_bank(bank, _fake_pe())
    img, length, romhdr = rom_header(bank)
    check("patched bank re-validates (SUM4, lengths)", length == new and new > old)
    check("patched updater carries the marker", updater_kind(img, romhdr)[0] == "MapCardLock")
    m = [x for x in modules(img, romhdr) if x["name"] == "prgupdate.exe"][0]
    check("load VA kept (no overlap)", m["load"] == 0x00010000)
    check("SUM2 rewritten (factory-style, no SUM4 tag)", sum2(img, length) == u16(img, 0x30) and not tagged(img))
    check("sections page aligned", all((u32(img, m["o32"] + i * 0x18 + 0x0C) - PHYSFIRST) % 0x1000 == 0
                                       for i in range(u16(img, m["e32"]))))
    img.release()
    tb = _fake_bank(with_sum4=True)
    patch_bank(tb, _fake_pe())
    ti, tl, _ = rom_header(tb)
    check("SUM4-tagged bank: SUM4 and SUM2 both rewritten", sum4(ti, tl) == u32(ti, 0x84) and sum2(ti, tl) == u16(ti, 0x30))
    ti.release()
    bad = bytearray(bank)
    bad[NB_HEADER + 0x1000] ^= 1
    try:
        rom_header(bad)
        check("corrupted bank refused", False)
    except ValueError:
        check("corrupted bank refused", True)
    try:
        parse_pe(_fake_pe()[:0x80] + b"XX" + _fake_pe()[0x82:])
        check("non-PE refused", False)
    except ValueError:
        check("non-PE refused", True)

    with tempfile.TemporaryDirectory() as d:
        card = os.path.join(d, "card.img")
        exe = os.path.join(d, "MapCardLock.exe")
        with open(card, "wb") as f:
            f.truncate(BANKS[1] + BANK_SIZE + 0x1000)
            for off in BANKS:
                f.seek(off)
                f.write(_fake_bank())
            f.seek(0x100)
            f.write(b"MBR-UNTOUCHED")
        open(exe, "wb").write(_fake_pe())
        cmd_apply(card, exe)
        with open(card, "rb") as f:
            raw = f.read()
        check("apply touches only the banks", raw[0x100:0x10d] == b"MBR-UNTOUCHED")
        with open(card, "rb") as f:
            kinds = []
            for off in BANKS:
                b = read_bank(f, off)
                i2, _, r2 = rom_header(b)
                kinds.append(updater_kind(i2, r2)[0])
                i2.release()
        check("both banks hold MapCardLock", kinds == ["MapCardLock"] * 2)
        try:
            cmd_apply(card, exe)
            check("second apply refused", False)
        except SystemExit:
            check("second apply refused", True)
    print("card_selflock selftest: %d failed" % len(fails))
    return 1 if fails else 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--selftest", action="store_true", help="run the synthetic checks and exit")
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("status")
    s.add_argument("card")
    a = sub.add_parser("apply")
    a.add_argument("card")
    a.add_argument("--exe", required=True, help="tools/mapcard-lock/build/sh4/MapCardLock.exe")
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if not args.cmd:
        ap.error("a command is required")
    try:
        if args.cmd == "status":
            return cmd_status(args.card)
        return cmd_apply(args.card, args.exe)
    except ValueError as e:
        print("card_selflock: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
