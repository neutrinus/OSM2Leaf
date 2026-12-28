# LEAFDASH: battery, car, acceleration and Comfort screens for the 2011–2012 unit

A program for the QY7 head unit (card firmware X210ECNI.158, "EU 2011").
It opens from the hidden service menu: **Confirmation/Adjustment ▸ Vehicle
Signals**. Tested in the emulator with a played car
(EXP-2026-12-24-M1.70, M1.71, M1.72); **not yet tried in a car**.

| Tab | Shows | Sends to the car |
| --- | --- | --- |
| BATTERY | SOH and GIDs from broadcast; after READ CELLS: 96 cell voltages, min/avg/max, shunts, SOC, Ah, Hx, pack voltage and current, temperatures | read requests `21 01`, `21 02`, `21 04`, `21 06` on `0x79B`, every 5 s while on |
| CAR | doors, lights, lock, gear, parking brake, tyres, outside and battery temperature, motor power, odometer; after READ CAR: motor temperature, compressor, PTC, 12 V, charger, plug | read requests `22 xx xx` on `0x797` and `0x784`, every 2 s while on |
| LAUNCH | speed, g, 0–60 and 0–100 km/h, best times, trace, GPS speed as a check | nothing |
| COMFORT | Light Off Delay, 8 steps | one write `3B 39 xx` to the BCM per tap on − or + |
| RAW | the last frame of each id the unit receives; SAVE TO CARD | nothing |

Reading stops when the screen closes or a control unit gives no answer. The
first round of each READ and every SAVE adds a line to `LEAFDASH.TXT` on the
card. BACK, any hardware key and gear R close the screen.

## Build

Needs `sh4-linux-gnu-gcc` and the Python package `pyelftools`.

```bash
cd tools/leafdash
python3 mkpe.py -o LEAFDASH.DLL leafdash.c
```

## Put it on a card

Use a spare card, never the only one that starts the car's unit.

```bash
python3 tools/ze0_leafdash.py patch card.img --dll LEAFDASH.DLL --in-place
python3 tools/ze0_leafdash.py verify card.img --dll LEAFDASH.DLL     # PASS
python3 tools/ze0_leafdash.py unpatch card.img --factory ORIGINAL.img --in-place
```

An EU card in a US unit also needs `tools/ze0_diagmenu.py patch`, or the
service menu does not open. Without `LEAFDASH.DLL` on the card the unit works
as before. The plan for the first car trial is in
[`docs/hardware/vehicle-can.md`](../../docs/hardware/vehicle-can.md).

## Files

`leafdash.c` start-up, hooks, tabs, log · `gfx.h` drawing and the display
plane · `candrv.h` client of the unit's CAN driver · `lbc.h` battery ·
`car.h` car view · `launch.h` acceleration run · `comfort.h` Light Off Delay ·
`fonts.h` made by `gen_font.py`.

## Credits

- The way in (import hook, loader in dead code, own display plane, frame
  table in RAM) and `ce.h`, `cecall.S`, `mkpe.py`, `gen_font.py`,
  `coredll-qy7-main.txt` come from **leafmod** by wbielak-stack
  (`wbielak-stack/OSM2Leaf`, GPL-3.0), moved here from firmware .181 to .158.
- Answer layouts: OVMS `vehicle_nissanleaf.cpp` (MIT) and
  `dalathegreat/leaf_can_bus_messages` (GPL-3.0).
- Font: B612, SIL Open Font License 1.1.

Code: GPL-3.0-or-later.
