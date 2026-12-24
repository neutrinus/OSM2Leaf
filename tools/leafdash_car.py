#!/usr/bin/env python3
"""Play a car for the LEAFDASH screens (tools/leafdash/) on a running emulator.

It sends the car's broadcast frames, answers the body computer requests as
``comfort_bcm.py`` does, and plays three more control units:

* battery controller, ``0x79B`` -> ``0x7BB``: ``21 01``, ``21 02``, ``21 04``
  and ``21 06`` get the answers of a 24 kWh car (lengths and layout: OVMS
  ``vehicle_nissanleaf.cpp``);
* vehicle control module, ``0x797`` -> ``0x79A``, and inverter, ``0x784`` ->
  ``0x78C``: the ``22 xx xx`` reads that the CAR page uses (public list of
  requests for a 2018 car).

Answers go out in ISO-TP frames, as many at a time as the unit's flow control asks for.

The emulator must run with ``-d guest_errors -D LOG`` and a QMP socket, and
needs the machine property ``vcan-rx`` (neutrinus/leaf-hu-emulator).

Usage::

    leafdash_car.py run LOG QMP.SOCK [--seconds N] [--battery ok|silent|refuse]
                        [--commands FILE]
    leafdash_car.py --selftest

``--commands FILE`` takes lines ``key``, ``tap``, ``shot``, ``rx`` and
``quit`` as in ``comfort_bcm.py``, and four more:

* ``set ID HEXDATA`` changes a broadcast frame, for example
  ``set 60D 1800000000000000`` opens both front doors;
* ``ramp KMH SECONDS`` drives off: speed rises evenly from 0 to KMH, holds for
  a second and drops to 0;
* ``reverse on`` / ``reverse off`` moves the reverse signal of the unit (no effect on the screen was seen);
* ``gps KMH`` sets the speed of the emulated GPS receiver.

SPDX-License-Identifier: GPL-3.0-or-later
"""
from __future__ import annotations

import argparse
import os
import re
import struct
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from comfort_bcm import BCM, SMART, Qmp, Units, command, frames  # noqa: E402

LBC, VCM, INV = 0x79B, 0x797, 0x784
ANSWER = {SMART: SMART + 0x10, BCM: BCM + 0x10, LBC: 0x7BB, VCM: 0x79A, INV: 0x78C}
REQUEST = re.compile(rb"guest-tx body=51 30 00 07 (1d|1e|9b|97|84) ((?:[0-9a-f]{2} ?){8})")
SPEED = 0x280

# id -> data, sent once a second: parked, 12.5 degC battery, 21 degC outside,
# 1.5 kW climate, dipped beam, all doors shut, tyres 37/36/36/28 psi
BROADCAST = {
    0x260: "50287D0000000000", SPEED: "0000000000000000", 0x355: "0000000000000000",
    0x421: "0800000000000000", 0x50A: "0010003200000000", 0x50D: "0000800000000000",
    0x510: "0000000C0000007A", 0x5B3: "32A800FF0119C000", 0x5C5: "0400F2A800000000",
    0x60D: "0600100000000000", 0x385: "0000949090700000"}
READS = {                       # (unit, identifier) -> answer bytes
    (VCM, 0x1103): "A3", (VCM, 0x1183): "FF72", (VCM, 0x1261): "0F", (VCM, 0x1262): "03",
    (VCM, 0x1152): "02", (VCM, 0x1234): "02", (VCM, 0x114E): "02", (VCM, 0x1236): "0021",
    (INV, 0x1121): "45"}


def read_data(unit: int, req: bytes) -> bytes:
    value = READS.get((unit, int.from_bytes(req[1:3], "big"))) if req[0] == 0x22 else None
    if value is None:
        return bytes((0x7F, req[0], 0x12))
    return b"\x62" + req[1:3] + bytes.fromhex(value)


def ramp_speed(t: float, top: float, seconds: float) -> float:
    """km/h at t seconds after the start of ``ramp``."""
    if t < 0 or t > seconds + 1:
        return 0.0
    return min(top, top * t / seconds)


class Battery:
    """Battery controller with 96 cell pairs, #40 weak and #77 strong."""

    def __init__(self, mode="ok"):
        self.mode = mode
        self.cells = [3905 + (i * 7) % 11 for i in range(96)]
        self.cells[39], self.cells[76] = 3871, 3931
        self.balancing = {10, 11, 50, 77}           # cell numbers from 1

    def answer(self, req: bytes):
        if self.mode == "silent":
            return None
        if self.mode == "refuse" or req[0] != 0x21:
            return bytes((0x7F, req[0], 0x12))
        total = sum(self.cells)
        if req[1] == 1:
            body = bytearray(39)
            struct.pack_into(">i", body, 0, -int(12.5 * 1024))
            struct.pack_into(">HH", body, 18, total // 10, 0x2E4B)
            struct.pack_into(">HIIH", body, 26, 7850, 643200, 512300, 0x8000)
            body[38] = 1
        elif req[1] == 2:
            body = struct.pack(">96HHH", *self.cells, total // 10, total // 10 - 20)
        elif req[1] == 4:
            body = bytes.fromhex("0213 12 0208 13 ffffff 020d 12 1200".replace(" ", ""))
        elif req[1] == 6:
            body = bytearray(24)
            for n in self.balancing:                # 8, 4, 2, 1 = first to fourth cell
                body[(n - 1) // 4] |= 8 >> (n - 1) % 4
        else:
            return bytes((0x7F, 0x21, 0x12))
        return bytes((0x61, req[1])) + bytes(body)


def cmd_run(a) -> int:
    units, battery, qmp, pending = Units(), Battery(a.battery), Qmp(a.qmp), {}
    if a.commands:
        open(a.commands, "a").close()
    log = open(a.log, "rb")
    log.seek(0, 2)
    cmds = open(a.commands) if a.commands else None
    cast = dict(BROADCAST)
    end, buf, cyclic, ramp = time.time() + a.seconds, b"", 0.0, None
    tick = 0.0

    def send(unit, frame):
        print("  %03x %s" % (ANSWER[unit], frame.hex(" ")), flush=True)
        qmp.rx("%03X#%s" % (ANSWER[unit], frame.hex()))

    while time.time() < end:
        for line in cmds or ():
            if line.startswith("set "):
                _, ident, data = line.split()
                cast[int(ident, 16)] = data
                cyclic = 0
            elif line.startswith("ramp "):
                ramp = time.time(), *map(float, line.split()[1:])
            elif line.startswith("reverse "):
                print(qmp("qom-set", path="/machine", property="reverse",
                          value=line.split()[1] == "on"), flush=True)
            elif line.startswith("gps "):
                print(qmp("qom-set", path="/machine", property="gps-speed-kmh",
                          value=float(line.split()[1])), flush=True)
            elif line.strip():
                command(qmp, line)
        if time.time() >= cyclic:
            for ident, data in cast.items():
                if ident == SPEED and ramp:
                    continue
                qmp.rx("%03X#%s" % (ident, data))
            cyclic = time.time() + 1
        if ramp and time.time() >= tick:            # 50 frames a second, as in the car
            tick = time.time() + 0.02
            v = ramp_speed(time.time() - ramp[0], *ramp[1:])
            qmp.rx("%03X#00000000%04X0000" % (SPEED, round(v * 100)))
            print("speed %.2f" % v, flush=True)
            if time.time() - ramp[0] > ramp[2] + 1:
                ramp = None
        chunk = log.read(1 << 20)
        if not chunk:
            time.sleep(0.02)
            continue
        *lines, buf = (buf + chunk).split(b"\n")
        for m in filter(None, map(REQUEST.search, lines)):
            unit, data = 0x700 | int(m[1], 16), bytes.fromhex(m[2].decode())
            print("%03x   %s" % (unit, data.hex(" ")), flush=True)
            if data[0] >> 4 == 3:                       # flow control
                left = pending.get(unit, [])
                block = data[1] or len(left)            # the unit's driver asks for one at a time
                for frame in left[:block]:
                    send(unit, frame)
                    time.sleep(0.01)
                pending[unit] = left[block:]
            elif data[0] >> 4 == 0:
                req = data[1:1 + data[0]]
                reply = (battery.answer(req) if unit == LBC else units.answer(unit, req)
                         if unit in (SMART, BCM) else read_data(unit, req))
                if reply:
                    first, *pending[unit] = frames(reply)
                    send(unit, first)
    return 0


def selftest() -> int:
    fails = 0

    def expect(label, got, want):
        nonlocal fails
        fails += got != want
        print("%s %s" % ("ok  " if got == want else "FAIL", label))

    b = Battery()
    size = {g: len(b.answer(bytes((0x21, g)))) - 2 for g in (1, 2, 4, 6)}
    expect("answer lengths of a 24 kWh car", size, {1: 39, 2: 196, 4: 14, 6: 24})
    one, two = b.answer(b"\x21\x01")[2:], b.answer(b"\x21\x02")[2:]
    expect("charge at byte 28", int.from_bytes(one[28:32], "big"), 643200)
    expect("capacity at byte 32", int.from_bytes(one[32:36], "big"), 512300)
    expect("pack voltage equals the cells", int.from_bytes(one[18:20], "big"), sum(b.cells) // 10)
    expect("cell 40 is the weak one", int.from_bytes(two[78:80], "big"), 3871)
    expect("cell 10 balances", b.answer(b"\x21\x06")[2 + 2], 0b0110)
    expect("196 bytes take 29 frames", len(frames(b.answer(b"\x21\x02"))), 29)
    expect("a silent battery says nothing", Battery("silent").answer(b"\x21\x01"), None)
    expect("a refusal", Battery("refuse").answer(b"\x21\x01"), b"\x7f\x21\x12")
    expect("12 V battery answer", read_data(VCM, b"\x22\x11\x03"), b"\x62\x11\x03\xa3")
    expect("unknown read is refused", read_data(INV, b"\x22\x11\x03"), b"\x7f\x22\x12")
    expect("ramp 0-100 in 10 s passes 60 at 6 s", ramp_speed(6, 100, 10), 60.0)
    expect("ramp ends at 0", ramp_speed(11.5, 100, 10), 0.0)
    m = REQUEST.search(b"x guest-tx body=51 30 00 07 9b 02 21 02 00 00 00 00 00 y")
    expect("trace line parsed", m and m[1], b"9b")
    print("selftest: %s" % ("PASS" if not fails else "FAIL (%d)" % fails))
    return 0 if not fails else 1


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--selftest", action="store_true", help="run the built-in tests")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("run", help="play the car for a running emulator")
    s.add_argument("log", help="the file given to -D")
    s.add_argument("qmp", help="the emulator's QMP socket")
    s.add_argument("--seconds", type=float, default=600)
    s.add_argument("--battery", choices=("ok", "silent", "refuse"), default="ok")
    s.add_argument("--commands", help="file to read keys, taps, screenshots and frames from")
    a = p.parse_args(argv)
    if a.selftest:
        return selftest()
    if a.cmd == "run":
        return cmd_run(a)
    p.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
