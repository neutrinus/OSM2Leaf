#!/usr/bin/env python3
"""Play the BCM and the Intelligent Key unit for Settings > Comfort (emulator).

``Vehicle.exe`` asks two control units which vehicle settings they support,
reads them and writes changes (EXP-2026-12-24-M1.69-comfort-items). In
leaf-hu-emulator nobody answers, so the page stays grey. This script follows
the emulator's trace (``-d guest_errors -D qemu.log``) for the requests on
``0x71D`` and ``0x71E`` and answers on ``0x72D`` and ``0x72E`` through the
machine property ``vcan-rx``. It also sends ``0x50A`` once a second with bit 4
of byte 1 set, the bit that lets the firmware start the dialogue.

Usage (start it any time after the emulator)::

    comfort_bcm.py run qemu.log qmp.sock --seconds 600
    comfort_bcm.py run qemu.log qmp.sock --support 10,37,47,1F
    comfort_bcm.py run qemu.log qmp.sock --support 10 --refuse-next-groups
    comfort_bcm.py --selftest

A QMP socket serves one client at a time, so keys, taps and screenshots go
through this script too: append lines to ``--commands FILE``: ``key n``,
``tap X Y`` (800x480 screen), ``shot FILE.png``, ``rx 50A#0010000000000000``,
``quit``. Emulator only; nothing here talks to a car.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import time

SMART, BCM = 0x71D, 0x71E
IDS = {SMART: (0x06, 0x12, 0x1F), BCM: (0x02, 0x10, 0x1F, 0x37, 0x39, 0x47)}
RESET = 0x1F
# (unit, id) -> (byte of the answer to 21 xx counted from 61, high bit, width)
FIELDS = {(SMART, 0x06): (2, 2, 1), (SMART, 0x12): (5, 4, 1), (BCM, 0x02): (2, 7, 1),
          (BCM, 0x10): (2, 3, 1), (BCM, 0x37): (10, 3, 2), (BCM, 0x39): (11, 7, 3),
          (BCM, 0x47): (15, 6, 1)}
REQUEST = re.compile(rb"guest-tx body=51 30 00 07 (1[de]) ((?:[0-9a-f]{2} ?){8})")


def bitmap(ids, base: int) -> bytes:
    """Four bytes: ids base+1..base+31, and in the last bit "a next group exists"."""
    out = bytearray(4)
    for i in ids:
        n = i - base - 1
        if 0 <= n < 31:
            out[n // 8] |= 0x80 >> (n % 8)
        elif n >= 31:
            out[3] |= 1
    return bytes(out)


class Units:
    """The two control units: request payload in, answer payload out."""

    def __init__(self, support=None, refuse_next_groups=False):
        self.ids = {u: [i for i in ids if support is None or i in support]
                    for u, ids in IDS.items()}
        self.refuse = refuse_next_groups
        self.state = {u: bytearray(16) for u in IDS}
        self.writes = []

    def answer(self, unit: int, req: bytes) -> bytes:
        sid = req[0]
        if sid == 0x10:
            return bytes((0x50, req[1]))
        if sid == 0x21:
            self.state[unit][0:2] = bytes((0x61, req[1]))
            return bytes(self.state[unit])
        if sid == 0x3B and len(req) == 2:
            if req[1] and self.refuse:
                return b"\x7f\x3b\x12"
            return bytes((0x7B, req[1])) + bitmap(self.ids[unit], req[1])
        if sid == 0x3B:
            ident, value = req[1], req[2]
            if ident not in self.ids[unit]:
                return b"\x7f\x3b\x12"
            self.writes.append((unit, ident, value))
            if ident == RESET:
                self.state[unit][2:] = bytes(14)
            else:
                byte, high, width = FIELDS[unit, ident]
                mask, low = (1 << width) - 1, high - width + 1
                old = self.state[unit][byte] & ~(mask << low)
                self.state[unit][byte] = old | (value & mask) << low
            return bytes((0x7B, ident))
        return bytes((0x7F, sid, 0x11))


def frames(payload: bytes):
    """ISO-TP: one single frame, or a first frame and its consecutive frames."""
    if len(payload) <= 7:
        parts = [bytes((len(payload),)) + payload]
    else:
        parts = [bytes((0x10 | len(payload) >> 8, len(payload) & 0xFF)) + payload[:6]]
        for n, i in enumerate(range(6, len(payload), 7), 1):
            parts.append(bytes((0x20 | n & 15,)) + payload[i:i + 7])
    return [p.ljust(8, b"\xff") for p in parts]


class Qmp:
    def __init__(self, path: str):
        s = socket.socket(socket.AF_UNIX)
        s.connect(path)
        self.f = s.makefile("rw")
        self.f.readline()
        self("qmp_capabilities")

    def __call__(self, command: str, **args):
        self.f.write(json.dumps({"execute": command, "arguments": args}) + "\n")
        self.f.flush()
        while True:
            reply = json.loads(self.f.readline())
            if "return" in reply or "error" in reply:
                return reply

    def rx(self, frame: str):
        return self("qom-set", path="/machine", property="vcan-rx", value=frame)

    def tap(self, x: int, y: int):
        def btn(down):
            return {"type": "btn", "data": {"button": "left", "down": down}}
        pos = [{"type": "abs", "data": {"axis": a, "value": v * 32767 // top}}
               for a, v, top in (("x", x, 799), ("y", y, 479))]
        self("input-send-event", events=pos + [btn(True)])
        time.sleep(0.15)
        return self("input-send-event", events=[btn(False)])


def command(qmp: Qmp, line: str) -> None:
    word, *rest = line.split()
    if word == "key":
        reply = qmp("send-key", keys=[{"type": "qcode", "data": rest[0]}], **{"hold-time": 100})
    elif word == "tap":
        reply = qmp.tap(int(rest[0]), int(rest[1]))
    elif word == "shot":
        reply = qmp("screendump", filename=os.path.abspath(rest[0]), format="png")
    elif word == "rx":
        reply = qmp.rx(rest[0])
    elif word == "quit":
        raise SystemExit(0)
    else:
        reply = "unknown command"
    print("cmd %s: %s" % (line.strip(), reply), flush=True)


def cmd_run(a) -> int:
    support = None if a.support is None else {int(x, 16) for x in a.support.split(",") if x}
    units, qmp, pending = Units(support, a.refuse_next_groups), Qmp(a.qmp), {}
    if a.commands:
        open(a.commands, "a").close()
    log = open(a.log, "rb")
    log.seek(0, 2)
    cmds = open(a.commands) if a.commands else None
    end, buf, cyclic = time.time() + a.seconds, b"", 0.0

    def send(unit, frame):
        print("  %03x %s" % (unit + 0x10, frame.hex(" ")), flush=True)
        qmp.rx("%03X#%s" % (unit + 0x10, frame.hex()))

    while time.time() < end:
        for line in cmds or ():
            if line.strip():
                command(qmp, line)
        if time.time() >= cyclic:
            qmp.rx("50A#0010000000000000")
            cyclic = time.time() + 1
        chunk = log.read(1 << 20)
        if not chunk:
            time.sleep(0.02)
            continue
        *lines, buf = (buf + chunk).split(b"\n")
        for m in filter(None, map(REQUEST.search, lines)):
            unit, data = 0x700 | int(m[1], 16), bytes.fromhex(m[2].decode())
            print("%03x   %s" % (unit, data.hex(" ")), flush=True)
            if data[0] >> 4 == 3:                       # flow control
                for frame in pending.pop(unit, ()):
                    send(unit, frame)
                    time.sleep(0.03)
            elif data[0] >> 4 == 0:
                before = len(units.writes)
                first, *more = frames(units.answer(unit, data[1:1 + data[0]]))
                for w in units.writes[before:]:
                    print("WRITE %03x id %02x value %02x" % w, flush=True)
                pending[unit] = more
                send(unit, first)
    return 0


def selftest() -> int:
    fails = 0

    def expect(label, got, want):
        nonlocal fails
        fails += got != want
        print("%s %s" % ("ok  " if got == want else "FAIL", label))

    # byte and bit of each support flag, as fn 0x00035af8 reads them (M1.68 O8)
    rows = {(SMART, 0x06): (2, 2), (SMART, 0x12): (4, 6), (SMART, 0x1F): (5, 1),
            (BCM, 0x02): (2, 6), (BCM, 0x10): (3, 0), (BCM, 0x1F): (5, 1),
            (BCM, 0x37): (4, 1), (BCM, 0x39): (5, 7), (BCM, 0x47): (2, 1)}
    for (unit, ident), (byte, bit) in rows.items():
        got = Units({ident}).answer(unit, bytes((0x3B, ident & 0xE0)))
        expect("support bit of %03x id %02x" % (unit, ident), got[byte] >> bit & 1, 1)
    u = Units()
    expect("next group announced", u.answer(BCM, b"\x3b\x00")[5] & 1, 1)
    expect("no next group for SMART", u.answer(SMART, b"\x3b\x00")[5] & 1, 0)
    u.answer(BCM, b"\x3b\x37\x02")
    expect("written value is read back", u.answer(BCM, b"\x21\x01")[10], 2 << 2)
    u.answer(BCM, b"\x3b\x1f\x00")
    expect("reset clears it", u.answer(BCM, b"\x21\x01")[10], 0)
    expect("unknown id refused", Units({0x10}).answer(BCM, b"\x3b\x02\x01"), b"\x7f\x3b\x12")
    expect("refused id is not a write", Units({0x10}).writes, [])
    expect("next group refused on request",
           Units({0x10}, True).answer(BCM, b"\x3b\x20"), b"\x7f\x3b\x12")
    parts = frames(bytes(range(16)))
    expect("16 bytes take three frames", [p[0] for p in parts], [0x10, 0x21, 0x22])
    expect("every frame has 8 bytes", {len(p) for p in parts}, {8})
    m = REQUEST.search(b"x guest-tx body=51 30 00 07 1e 02 21 01 ff ff ff ff ff y")
    expect("trace line parsed", m and (m[1], m[2].strip()), (b"1e", b"02 21 01 ff ff ff ff ff"))
    print("selftest: %s" % ("PASS" if not fails else "FAIL (%d)" % fails))
    return 0 if not fails else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--selftest", action="store_true", help="run the built-in tests")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("run", help="answer a running emulator")
    s.add_argument("log", help="the file given to -D")
    s.add_argument("qmp", help="the emulator's QMP socket")
    s.add_argument("--seconds", type=float, default=600)
    s.add_argument("--support", help="hex ids the car reports; default all nine")
    s.add_argument("--refuse-next-groups", action="store_true",
                   help="answer 3B 20 and 3B 40 with 7F 3B 12")
    s.add_argument("--commands", help="file to read keys, taps and screenshots from")
    a = p.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.cmd == "run":
        return cmd_run(a)
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
