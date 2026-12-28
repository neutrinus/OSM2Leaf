#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""vcan_reg.py - which vehicle-CAN frames the ZE0 card firmware registers (M1.68).

The SH-4 is not the CAN node: a sub-CPU is, and the card programs tell it over
a serial link which CAN ids to pass on and which frames to send.  This tool
shows that set from three sides.

``table IMG``
    the registration records in ``Vehicle.exe`` (card image A): one record of
    21 words per frame (kind, CAN id, class, cycle, device index), the list of
    ids handed to the driver, the two diagnostic channel records, and the
    answer/request ids in the id table of ``Consult.exe``.

``ioctls IMG [--nk1 NK1]``
    the ``CAN1:`` control codes (``0x802020xx``) in ``Vehicle.exe`` and
    ``Consult.exe`` with the debug strings whose literals sit beside them;
    with ``--nk1`` also in ``Antitheft.exe`` of the unit kernel, whose strings
    name the stop, read and write codes.

``requests IMG``
    the diagnostic requests ``Vehicle.exe`` builds for the two setting units
    (body control module and Intelligent Key unit): every function whose
    literal pool holds the send routine, the first request byte it stores
    (``10`` start session, ``21`` read, ``3b`` write) and the identifier
    tables it indexes, the answer bits that set the support flag of each item
    (``--support-table``), and the setting names in the debug strings.

``trace LOG [--image IMG]``
    the sub-CPU link trace that neutrinus/leaf-hu-emulator prints with
    ``-d guest_errors`` (lines ``clarion-scpu: trace ... body=..``):
    registered ids (message ``0x41``), the cyclic transmit set-up (``0x54``),
    transmit requests (``0x51``) and frames passed to the guest (``0x65``).
    With ``--image`` the registered set is compared with the static table and
    the last line is ``PASS`` or ``FAIL``.

Addresses come from the image through ``tools/cerom.py``; a compressed section
is decoded with the kernel's own routine (``tools/ce_module.py``).  Nothing is
written, and no vendor byte is embedded here: the self-test builds its own
records.

Usage::

    vcan_reg.py table IMG [--image-start 0x200200] [--words]
    vcan_reg.py ioctls IMG [--image-start 0x200200] [--nk1 NK1]
    vcan_reg.py requests IMG [--image-start 0x200200]
    vcan_reg.py trace LOG [--image IMG] [--image-start 0x200200]
    vcan_reg.py --selftest
"""
from __future__ import annotations

import argparse
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

IMAGE_START_A = 0x200200
REC_WORDS = 21                  # one registration record, 0x54 bytes
KIND_NAMES = {1: "cyclic-tx", 2: "rx"}
IOCTL_LO, IOCTL_HI = 0x80202000, 0x802020FF
IOCTL_WRITE = 0x80202018
SERVICE_BYTES = (0x10, 0x21, 0x3B)   # start session, read / write by local identifier
TRACE_RE = re.compile(r"clarion-scpu: trace virtual-ms=(\d+) dir=(\S+) body=(.*)")


# --------------------------------------------------------------------------
# Static tables
# --------------------------------------------------------------------------

def words_of(blob):
    n = len(blob) // 4
    return struct.unpack_from("<%dI" % n, blob)


def find_id_list(words):
    """(word index, [ids]) of the longest run of (id, 0) pairs, id 0x100..0x7ff."""
    best = (None, [])
    i, n = 0, len(words)
    while i + 1 < n:
        j, ids = i, []
        while j + 1 < n and 0x100 <= words[j] <= 0x7FF and words[j + 1] == 0:
            ids.append(words[j])
            j += 2
        if len(ids) > len(best[1]):
            best = (i, ids)
        i = j + 1 if ids else i + 1
    return best


def find_records(words, idset, is_string_ptr):
    """Registration records: kind 1/2, an id from the list, a string pointer."""
    out, i, n = [], 0, len(words)
    while i + REC_WORDS <= n:
        rec = words[i:i + REC_WORDS]
        if (rec[0] in KIND_NAMES and rec[1] in idset and rec[2] in (0, 1)
                and any(is_string_ptr(w) for w in rec[13:19])):
            out.append((i, rec))
            i += REC_WORDS
        else:
            i += 1
    return out


def decode_record(rec):
    kind, can_id = rec[0], rec[1]
    cls_word = rec[6]
    info = {"kind": KIND_NAMES[kind], "id": can_id, "class": cls_word & 0xFF,
            "cycle": None, "tail": None}
    if kind == 2:
        info["device"] = rec[7]
        if info["class"] == 2:
            info["cycle"] = (cls_word >> 8) & 0xFF
        elif info["class"] == 3:
            info["tail"] = ((cls_word >> 16) & 0xFF, (cls_word >> 24) & 0xFF)
    else:
        info["device"] = rec[8]
        info["cycle"] = (cls_word >> 8) & 0xFF
    return info


def find_channels(words, idset):
    """Diagnostic channel records: (tx id, rx id) with rx registered, tx not."""
    out = []
    for i in range(len(words) - 6):
        tx, rx = words[i], words[i + 1]
        if (0x700 <= tx <= 0x7FF and rx in idset and tx not in idset
                and 0x700 <= rx <= 0x7FF and all(w < 0x10000 for w in words[i + 2:i + 7])):
            out.append((i, tx, rx, words[i + 2:i + 7]))
    return out


def find_diag_pair(words):
    """[X, X, Y, Y], X and Y diagnostic ids (the Consult.exe table): (index, X, Y)."""
    for i in range(len(words) - 3):
        a, b, c, d = words[i:i + 4]
        if a == b and c == d and a != c and all(0x700 <= w <= 0x7FF for w in (a, c)):
            return i, a, c
    return None


def load_sections(img, image_start, module):
    import ce_module
    image = ce_module.load_image(img)
    return ce_module.module_sections(image, image_start, module)


def static_view(img, image_start):
    """Everything ``table`` prints, as a dict (also used by ``trace --image``)."""
    secs = load_sections(img, image_start, "Vehicle.exe")
    spans = [(va, va + vsize) for (_i, va, vsize, _p, _c, _e, _il, _b) in secs]
    code_lo, code_hi = spans[0]

    def is_string_ptr(w):
        return code_lo <= w < code_hi

    view = {"records": [], "list": [], "channels": [], "diag": None}
    for (_idx, va, _vsize, _psize, _comp, ex, init_len, blob) in secs:
        if ex or blob is None:
            continue
        words = words_of(blob[:init_len])
        at, ids = find_id_list(words)
        if len(ids) < 8:
            continue
        idset = set(ids)
        view["list"] = (va + 4 * at, ids)
        for i, rec in find_records(words, idset, is_string_ptr):
            view["records"].append((va + 4 * i, decode_record(rec), rec))
        for i, tx, rx, rest in find_channels(words, idset):
            view["channels"].append((va + 4 * i, tx, rx, rest))
        break
    for (_idx, va, _vsize, _psize, _comp, ex, init_len, blob) in load_sections(
            img, image_start, "Consult.exe"):
        if not ex or blob is None:
            continue
        hit = find_diag_pair(words_of(blob[:init_len]))
        if hit:
            view["diag"] = (va + 4 * hit[0], hit[1], hit[2])
    return view


def static_rx_ids(view):
    ids = {info["id"] for (_va, info, _rec) in view["records"] if info["kind"] == "rx"}
    ids |= {rx for (_va, _tx, rx, _rest) in view["channels"]}
    if view["diag"]:
        ids.add(view["diag"][2])
    return ids


def cmd_table(args):
    view = static_view(args.image, args.image_start)
    if not view["records"]:
        raise SystemExit("vcan_reg: no registration records found in Vehicle.exe")
    print("Vehicle.exe registration records (21 words each):")
    print("  %-10s %-9s %-5s %-5s %-5s %-6s %s" % ("VA", "kind", "id", "class", "cycle",
                                               "tail", "device"))
    for va, info, rec in view["records"]:
        tail = "%02x %02x" % info["tail"] if info["tail"] else "-"
        cycle = "%d" % info["cycle"] if info["cycle"] is not None else "-"
        print("  0x%08x %-9s 0x%03x %-5d %-5s %-6s %d" % (va, info["kind"], info["id"],
                                                        info["class"], cycle, tail,
                                                        info["device"]))
        if args.words:
            print("      " + " ".join("%x" % w for w in rec))
    rx = [i for (_v, i, _r) in view["records"] if i["kind"] == "rx"]
    tx = [i for (_v, i, _r) in view["records"] if i["kind"] == "cyclic-tx"]
    print("  receive records: %d, cyclic transmit records: %d" % (len(rx), len(tx)))
    print("Diagnostic channel records (transmit id, receive id, next five words):")
    for va, txid, rxid, rest in view["channels"]:
        print("  0x%08x tx 0x%03x rx 0x%03x  %s" % (va, txid, rxid,
                                                 " ".join("%x" % w for w in rest)))
    va, ids = view["list"]
    print("Id list at 0x%08x (%d ids): %s" % (va, len(ids), " ".join("%03x" % i for i in ids)))
    if view["diag"]:
        va, ans, req = view["diag"]
        print("Consult.exe id table 0x%08x: answer id 0x%03x, request id 0x%03x"
              % (va, ans, req))
    allrx = sorted(static_rx_ids(view))
    print("All receive ids (%d): %s" % (len(allrx), " ".join("%03x" % i for i in allrx)))
    return 0


# --------------------------------------------------------------------------
# CAN1: control codes
# --------------------------------------------------------------------------

def string_at(secs, va):
    for (_idx, base, _vsize, _psize, _comp, _ex, init_len, blob) in secs:
        if blob is None or not base <= va < base + init_len:
            continue
        raw = blob[va - base:va - base + 240]
        if len(raw) >= 2 and raw[1] == 0 and 0x20 <= raw[0] < 0x7F:
            chars = []
            for k in range(0, len(raw) - 1, 2):
                c = raw[k] | raw[k + 1] << 8
                if not 0x20 <= c < 0x7F:
                    break
                chars.append(chr(c))
            text = "".join(chars)
        else:
            end = 0
            while end < len(raw) and 0x20 <= raw[end] < 0x7F:
                end += 1
            text = raw[:end].decode("ascii")
        return text.strip() if len(text) >= 6 else None
    return None


def ioctl_sites(secs, window=0x60):
    """[(code, literal VA, [strings beside it])] for the executable sections."""
    out = []
    for (_idx, base, _vsize, _psize, _comp, ex, init_len, blob) in secs:
        if not ex or blob is None:
            continue
        words = words_of(blob[:init_len])
        for i, w in enumerate(words):
            if not IOCTL_LO <= w <= IOCTL_HI:
                continue
            near = []
            for j in range(max(0, i - window // 4), min(len(words), i + window // 4)):
                text = string_at(secs, words[j])
                if text and text not in near:
                    near.append(text)
            out.append((w, base + 4 * i, near))
    return out


def print_sites(module, secs):
    sites = ioctl_sites(secs)
    print("%s: %d literals, %d codes" % (module, len(sites),
                                       len({c for (c, _v, _n) in sites})))
    for code, va, near in sites:
        print("  0x%08x at 0x%08x" % (code, va))
        for text in near:
            if "IOCTL" in text or "send" in text or "Rcv" in text or "RCV" in text \
                    or "CAN1" in text:
                print("      %s" % text[:76])


def cmd_ioctls(args):
    for module in ("Vehicle.exe", "Consult.exe"):
        print_sites(module, load_sections(args.image, args.image_start, module))
    if args.nk1:
        print_sites("Antitheft.exe (unit kernel)", load_sections(args.nk1, 0, "Antitheft.exe"))
    return 0


# --------------------------------------------------------------------------
# Diagnostic requests of Vehicle.exe (vehicle settings)
# --------------------------------------------------------------------------

def halfwords_of(blob):
    n = len(blob) // 2
    return struct.unpack_from("<%dH" % n, blob)


def service_bytes(halves):
    """Request bytes stored by ``mov #imm,Rm`` + ``mov.b Rm,@Rn`` (within two steps)."""
    out = []
    for i, h in enumerate(halves):
        if h & 0xF000 != 0xE000 or (h & 0xFF) not in SERVICE_BYTES:
            continue
        reg = (h >> 8) & 0xF
        for nxt in halves[i + 1:i + 3]:
            if nxt & 0xF00F == 0x2000 and (nxt >> 4) & 0xF == reg:
                if h & 0xFF not in out:
                    out.append(h & 0xFF)
                break
    return out


def table_bytes(blob, off, cap=18):
    """Bytes of a constant table: up to ``cap``, cut where printable text starts."""
    end = min(len(blob), off + cap)
    for j in range(off, end):
        run = blob[j:j + 6]
        if len(run) == 6 and all(0x20 <= c < 0x7F for c in run):
            end = j
            break
    return blob[off:end]


def request_builders(blob, base, send_va, fn_bounds, is_table):
    """[(function start, [first request bytes], [table VAs])], one per function
    whose literal pool holds ``send_va``."""
    words, halves = words_of(blob), halfwords_of(blob)
    out, seen = [], set()
    for i, w in enumerate(words):
        if w != send_va:
            continue
        bounds = fn_bounds(base + 4 * i)
        if not bounds or bounds[0] in seen:
            continue
        seen.add(bounds[0])
        lo, hi = (bounds[0] - base) // 2, min(len(halves), (bounds[1] - base + 1) // 2)
        tables = []
        for k in range((bounds[0] - base + 3) // 4, min(len(words), (bounds[1] - base) // 4)):
            if is_table(words[k]) and words[k] not in tables:
                tables.append(words[k])
        out.append((bounds[0], service_bytes(halves[lo:hi]), sorted(tables)))
    return out


def request_view(image, image_start):
    import ce_module
    import pdata
    secs = ce_module.module_sections(image, image_start, "Vehicle.exe")
    records = pdata.table_or_none(image, image_start, "Vehicle.exe")
    if not records:
        raise SystemExit("vcan_reg: Vehicle.exe has no function table")
    code = next(s for s in secs if s[5] and s[7] is not None)
    base, blob = code[1], code[7][:code[6]]
    first_fn = records[0][0]

    def fn_bounds(va):
        best = None
        for begin, _prolog, length in records:
            if begin <= va:
                best = (begin, begin + length)
            else:
                break
        if best and va >= best[1]:      # a pool after the last instruction
            nxt = [b for (b, _p, _l) in records if b > va]
            best = (best[0], min(nxt) if nxt else base + len(blob))
        return best

    def is_table(w):
        return base <= w < first_fn and string_at(secs, w) is None

    site = next((va for (c, va, near) in ioctl_sites(secs)
                 if c == IOCTL_WRITE and any("MGR_Diag" in t for t in near)), None)
    if site is None:
        raise SystemExit("vcan_reg: no write control code beside the 'MGR_Diag' strings")
    send = fn_bounds(site)[0]
    builders = request_builders(blob, base, send, fn_bounds, is_table)
    names, at = [], blob.find(b"SmartCnct=")
    if at >= 0:
        for m in re.finditer(rb"[\x20-\x7e]{6,}", blob[max(0, at - 0x20):at + 0x200]):
            names.append(m.group().decode("ascii").strip())
    names = [t for t in names if any(k in t for k in ("Cnct", "isFunc", "SetVal", "["))]
    vas = sorted({t for (_f, _s, ts) in builders for t in ts})
    tables = {}
    for n, t in enumerate(vas):
        cap = min(18, vas[n + 1] - t) if n + 1 < len(vas) else 18
        tables[t] = table_bytes(blob, t - base, cap)
    return {"send": send, "site": site, "builders": builders, "names": names,
            "tables": tables}


FLAG_NAMES = ("Selective Door Unlock (SMART)", "Intelligent Key Lock/Unlock", "IT-Reset (SMART)",
              "Selective Door Unlock (BCM)", "Auto Interior Illumination", "IT-Reset (BCM)",
              "Light Sensitivity", "Light Off Delay", "Speed Sensing Wiper")
SUPPORT_WORDS = 7               # flag index, answer id, byte, shift, three more
SUPPORT_ROWS = 9                # rows per control unit


def support_rows(words):
    """[[(flag, id, byte, shift, rest)], ...] for the two units; -1 ends a unit."""
    units = []
    for unit in range(2):
        rows = []
        for r in range(SUPPORT_ROWS):
            at = (unit * SUPPORT_ROWS + r) * SUPPORT_WORDS
            row = words[at:at + SUPPORT_WORDS]
            if len(row) < SUPPORT_WORDS or row[0] == 0xFFFFFFFF:
                break
            rows.append((row[0], row[1], row[2], row[3], row[4:]))
        units.append(rows)
    return units


def bitmap_id(base_id, byte, shift):
    """Identifier a bit of a supported-identifier bitmap stands for: the four
    bytes after ``7B base`` cover base+1..base+32, highest bit first."""
    return base_id + (byte - 2) * 8 + (8 - shift)


def cmd_requests(args):
    import ce_module
    view = request_view(ce_module.load_image(args.image), args.image_start)
    print("Vehicle.exe send routine fn 0x%08x (control code 0x%08x at 0x%08x)"
          % (view["send"], IOCTL_WRITE, view["site"]))
    print("Functions whose pool holds it (first request byte, tables they index):")
    for fn, first, tables in view["builders"]:
        print("  fn 0x%08x  first byte %s" % (fn, " ".join("%02x" % b for b in first) or "-"))
        for t in tables:
            print("      table 0x%08x: %s" % (t, " ".join("%02x" % b for b in view["tables"][t])))
    print("Support flags taken from the answer (table 0x%08x, EU 2011 .158):" % args.support_table)
    secs = ce_module.module_sections(ce_module.load_image(args.image), args.image_start,
                                     "Vehicle.exe")
    code = next(s for s in secs if s[5] and s[7] is not None)
    off = args.support_table - code[1]
    for unit, rows in enumerate(support_rows(words_of(code[7][off:off + 2 * 9 * 28]))):
        for flag, ident, byte, shift, rest in rows:
            name = FLAG_NAMES[flag] if flag < len(FLAG_NAMES) else "?"
            print("  unit %d  answer 7b %02x, byte %d bit %d = identifier %02x -> flag %d %s"
                  % (unit, ident, byte, shift, bitmap_id(ident, byte, shift), flag, name))
    print("Debug strings beside the connection flags:")
    for text in view["names"]:
        print("  %s" % text)
    return 0


# --------------------------------------------------------------------------
# Emulator trace
# --------------------------------------------------------------------------

def parse_trace(lines):
    """Registered ids, cyclic set-up, transmit requests and received frames."""
    res = {"reg": {}, "cyclic": [], "tx": [], "rx": {}, "lines": 0}
    for line in lines:
        m = TRACE_RE.search(line)
        if not m:
            continue
        res["lines"] += 1
        ms, direction, body = int(m.group(1)), m.group(2), m.group(3).split()
        if not body:
            continue
        try:
            code = int(body[0], 16)
        except ValueError:
            continue

        def b(k):
            return int(body[k], 16)

        if direction == "guest-tx" and code == 0x41 and len(body) >= 7:
            can_id = b(5) << 8 | b(6)
            entry = res["reg"].setdefault(can_id, {"class": b(1) - 0x30, "flag": b(2) - 0x30,
                                                   "cycle": b(4), "tail": " ".join(body[-2:]),
                                                   "ms": ms, "count": 0})
            entry["count"] += 1
        elif direction == "guest-tx" and code == 0x54 and len(body) >= 5 and not res["cyclic"]:
            k = 5
            while k + 14 <= len(body):
                res["cyclic"].append({"id": b(k) << 8 | b(k + 1), "len": b(k + 2),
                                      "data": " ".join(body[k + 3:k + 11]),
                                      "params": " ".join(body[k + 11:k + 14])})
                k += 14
        elif direction == "guest-tx" and code == 0x51 and len(body) >= 5:
            res["tx"].append({"ms": ms, "id": b(3) << 8 | b(4), "tag": " ".join(body[1:3]),
                              "data": " ".join(body[5:])})
        elif direction == "sub-tx" and code == 0x65 and len(body) >= 5:
            can_id = b(1) << 8 | b(2)
            res["rx"][can_id] = res["rx"].get(can_id, 0) + 1
    return res


def cmd_trace(args):
    with open(args.log, errors="replace") as fh:
        res = parse_trace(fh)
    if not res["lines"]:
        raise SystemExit("vcan_reg: no 'clarion-scpu: trace' lines in %s" % args.log)
    print("Registered receive ids (message 0x41): %d" % len(res["reg"]))
    print("  %-5s %-5s %-4s %-5s %-5s %s" % ("id", "class", "flag", "cycle", "tail", "first ms"))
    for can_id in sorted(res["reg"]):
        e = res["reg"][can_id]
        print("  0x%03x %-5d %-4d %-5d %-5s %d" % (can_id, e["class"], e["flag"], e["cycle"],
                                                 e["tail"], e["ms"]))
    print("Cyclic transmit set-up (message 0x54): %d frames" % len(res["cyclic"]))
    for c in res["cyclic"]:
        print("  0x%03x len %d data %s params %s" % (c["id"], c["len"], c["data"], c["params"]))
    print("Transmit requests (message 0x51): %d" % len(res["tx"]))
    for t in res["tx"]:
        print("  %8d ms  0x%03x  [%s]  %s" % (t["ms"], t["id"], t["tag"], t["data"]))
    print("Frames passed to the guest (message 0x65): %s"
          % (", ".join("0x%03x x%d" % (i, n) for i, n in sorted(res["rx"].items())) or "none"))
    if not args.image:
        return 0
    view = static_view(args.image, args.image_start)
    want, got = static_rx_ids(view), set(res["reg"])
    want_tx = {i["id"] for (_v, i, _r) in view["records"] if i["kind"] == "cyclic-tx"}
    got_tx = {c["id"] for c in res["cyclic"]}
    print("Static table: %d receive ids, %d cyclic transmit ids" % (len(want), len(want_tx)))
    ok = want == got and want_tx == got_tx
    if not ok:
        print("  only in table: %s" % " ".join("%03x" % i for i in sorted(want - got)))
        print("  only in trace: %s" % " ".join("%03x" % i for i in sorted(got - want)))
        print("  cyclic only in table: %s" % " ".join("%03x" % i for i in sorted(want_tx - got_tx)))
        print("  cyclic only in trace: %s" % " ".join("%03x" % i for i in sorted(got_tx - want_tx)))
    print("%s: trace %s the static table" % ("PASS" if ok else "FAIL",
                                            "matches" if ok else "differs from"))
    return 0 if ok else 1


# --------------------------------------------------------------------------
# Self-test (synthetic records only)
# --------------------------------------------------------------------------

def _synthetic_data(code_base):
    def rx(can_id, cls_word, dev):
        return [2, can_id, 0, 1, 4, 10, cls_word, dev, 0, 0, 0x40, 0, 0, 0,
                code_base + 0x100, 0, 0, code_base + 0x120, 0, 0, 0]

    def tx(can_id, dev):
        return [1, can_id, 1, 0, 0, 0, 0x502, 0, dev, 0x21, 0, 0, 0, 0, 0,
                code_base + 0x140, code_base + 0x160, 0, 0, 0, 0]

    words = [0x11111111, 7]
    words += rx(0x123, 0x0A02, 2) + rx(0x456, 0x03050003, 3) + [0]
    words += tx(0x5A0, 9)
    words += rx(0x234, 1, 4)
    words += [0x71D, 0x72D, 0xA00, 0xC8, 0x3E8, 0x82, 0x14, 0x80]
    words += [0, 0x58, 0x999, 1]
    for can_id in (0x123, 0x234, 0x345, 0x456, 0x567, 0x678, 0x72D, 0x5A0):
        words += [can_id, 0]
    words += [0, 0, 2]
    return words


def selftest():
    fails, checks = [], [0]

    def ok(label, got, want):
        checks[0] += 1
        if got != want:
            fails.append("%s: got %r, want %r" % (label, got, want))

    code_base = 0x11000
    words = _synthetic_data(code_base)
    at, ids = find_id_list(words)
    ok("id list", ids, [0x123, 0x234, 0x345, 0x456, 0x567, 0x678, 0x72D, 0x5A0])
    ok("id list start", words[at], 0x123)
    recs = find_records(words, set(ids), lambda w: code_base <= w < code_base + 0x1000)
    infos = [decode_record(r) for (_i, r) in recs]
    ok("record ids", [i["id"] for i in infos], [0x123, 0x456, 0x5A0, 0x234])
    ok("record kinds", [i["kind"] for i in infos], ["rx", "rx", "cyclic-tx", "rx"])
    ok("class 2 cycle", (infos[0]["class"], infos[0]["cycle"]), (2, 10))
    ok("class 3 tail", (infos[1]["class"], infos[1]["tail"]), (3, (5, 3)))
    ok("devices", [i["device"] for i in infos], [2, 3, 9, 4])
    # negative: a record whose pointers are not string pointers is not a record
    ok("no pointers", find_records(words, set(ids), lambda w: False), [])
    chans = find_channels(words, set(ids))
    ok("channel", [(c[1], c[2]) for c in chans], [(0x71D, 0x72D)])
    ok("diag pair", find_diag_pair([5, 0x767, 0x767, 0x747, 0x747, 9])[1:], (0x767, 0x747))
    ok("no diag pair", find_diag_pair([0x767, 0x767, 0x767, 0x767]), None)

    # control codes beside their strings
    text = b"MGR / IOCTL_CAN_STARTDEV error!\0"
    pool = struct.pack("<4I", 0x8020200C, code_base + 0x40, 0, 0x80202099)
    blob = pool + b"\0" * (0x40 - len(pool)) + text
    blob += b"\0" * (-len(blob) % 4)
    secs = [(0, code_base, len(blob), len(blob), False, True, len(blob), blob)]
    sites = ioctl_sites(secs)
    ok("ioctl codes", [s[0] for s in sites], [0x8020200C, 0x80202099])
    ok("ioctl string", sites[0][2], ["MGR / IOCTL_CAN_STARTDEV error!"])

    # request builders: the stored first byte and the table a function indexes
    ok("service bytes", service_bytes([0xE210, 0x2820, 0xE33B, 0xD21E, 0x2830]), [0x10, 0x3B])
    ok("no store", service_bytes([0xE210, 0x0009, 0x0009, 0x2820]), [])
    ok("other register", service_bytes([0xE221, 0x2830]), [])
    ok("not a service byte", service_bytes([0xE222, 0x2820]), [])
    ok("table cut at text", table_bytes(b"\x07\x01\x00\x00sts1=%d", 0), b"\x07\x01\x00\x00")
    ok("table cap", len(table_bytes(b"\xff" * 40, 0)), 18)
    send_va = code_base + 0x80
    fn = struct.pack("<8H", 0xE221, 0x2820, 0x0009, 0x000B, 0x0009, 0x0009, 0x0009, 0x0009)
    rb = b"\x07\x01\x00\x00" + b"\0" * 0x3C + fn + struct.pack("<2I", send_va, code_base)
    rb += b"\0" * (0x80 - len(rb)) + struct.pack("<2H", 0x000B, 0x0009)
    got = request_builders(rb, code_base, send_va,
                           lambda va: (code_base + 0x40, code_base + 0x58),
                           lambda w: w == code_base)
    ok("request builder", got, [(code_base + 0x40, [0x21], [code_base])])
    ok("no builder", request_builders(rb, code_base, send_va + 4, lambda va: None,
                                      lambda w: False), [])

    end = [0xFFFFFFFF] + [0] * 6
    rows = support_rows([3, 1, 2, 5, 0, 0, 0] + end + [0] * 49 + [0, 7, 4, 1, 9, 9, 9] + end)
    ok("support rows", rows, [[(3, 1, 2, 5, [0, 0, 0])], [(0, 7, 4, 1, [9, 9, 9])]])
    ok("bitmap id", [bitmap_id(0, 2, 7), bitmap_id(0x20, 4, 1), bitmap_id(0x40, 5, 0)],
       [0x01, 0x37, 0x60])
    ok("support empty", support_rows(end * 18), [[], []])

    # trace
    lines = [
        "clarion-scpu: trace virtual-ms=10 dir=guest-tx body=23",
        "clarion-scpu: trace virtual-ms=11 dir=guest-tx body=54 31 00 05 02 05 a0 07 "
        "01 02 03 04 05 06 07 00 04 01 02 05 a1 08 11 12 13 14 15 16 17 18 06 01 02",
        "clarion-scpu: trace virtual-ms=12 dir=guest-tx body=41 32 31 00 0a 01 23 "
        "ff ff ff ff ff ff ff ff 00 00",
        "clarion-scpu: trace virtual-ms=13 dir=guest-tx body=41 33 31 00 00 04 56 "
        "ff ff ff ff ff ff ff ff 05 03",
        "clarion-scpu: trace virtual-ms=14 dir=guest-tx body=41 33 31 00 00 04 56 "
        "ff ff ff ff ff ff ff ff 05 03",
        "clarion-scpu: trace virtual-ms=20 dir=sub-tx body=65 07 47 01 08 02 xx xx xx xx xx ff ff",
        "clarion-scpu: trace virtual-ms=21 dir=guest-tx body=51 30 00 07 67 02 50 c0 ff ff ff ff ff",
        "clarion-scpu: trace virtual-ms=22 dir=sub-tx body=51 30 00",
        "unrelated line",
    ]
    res = parse_trace(lines)
    ok("trace ids", sorted(res["reg"]), [0x123, 0x456])
    ok("trace class", (res["reg"][0x123]["class"], res["reg"][0x123]["cycle"]), (2, 10))
    ok("trace tail", res["reg"][0x456]["tail"], "05 03")
    ok("trace repeat", res["reg"][0x456]["count"], 2)
    ok("trace cyclic", [(c["id"], c["len"]) for c in res["cyclic"]], [(0x5A0, 7), (0x5A1, 8)])
    ok("trace cyclic params", res["cyclic"][0]["params"], "04 01 02")
    ok("trace tx", [(t["id"], t["data"]) for t in res["tx"]],
       [(0x767, "02 50 c0 ff ff ff ff ff")])
    ok("trace rx", res["rx"], {0x747: 1})
    ok("trace lines", res["lines"], 8)

    if fails:
        for f in fails:
            print("FAIL " + f)
        return 1
    print("vcan_reg selftest: %d/%d OK" % (checks[0], checks[0]))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true")
    sub = ap.add_subparsers(dest="cmd")
    for name in ("table", "ioctls", "requests"):
        sp = sub.add_parser(name)
        sp.add_argument("image")
        sp.add_argument("--image-start", type=lambda s: int(s, 0), default=IMAGE_START_A)
        if name == "table":
            sp.add_argument("--words", action="store_true", help="print the raw record words")
        if name == "requests":
            sp.add_argument("--support-table", type=lambda s: int(s, 0), default=0x13D80,
                            help="VA of the answer-bit table read by fn 0x00035af8")
        if name == "ioctls":
            sp.add_argument("--nk1", help="unit kernel image (NK1): also scan Antitheft.exe")
    sp = sub.add_parser("trace")
    sp.add_argument("log")
    sp.add_argument("--image")
    sp.add_argument("--image-start", type=lambda s: int(s, 0), default=IMAGE_START_A)
    args = ap.parse_args(argv)
    if args.selftest:
        return selftest()
    if args.cmd == "table":
        return cmd_table(args)
    if args.cmd == "ioctls":
        return cmd_ioctls(args)
    if args.cmd == "requests":
        return cmd_requests(args)
    if args.cmd == "trace":
        return cmd_trace(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
