# Which CAN the ZE0 head unit reaches, and what could be added

Owner-facing summary of M1.68 (2026-12-24). Status words as in the firmware
pages; evidence in
[`EXP-2026-12-24-M1.68`](../experiments/EXP-2026-12-24-M1.68-vehicle-can-access.md),
details in [`can.md`](../firmware/can.md) and
[`vehicle.md`](../firmware/vehicle.md). Nothing here was tried in a car.

## The buses

| Bus | Control units (service manual, 2010 November) | OBD connector | Head unit |
| --- | --- | --- | --- |
| Car CAN ("CAN communication circuit") | VCM, ABS, brake booster, IPDM E/R, parking brake, air bag, head unit, power steering, meter, steering angle, BCM | pins 6 and 14 | wired: connector M84 pins 26 (H) and 25 (L) |
| EV CAN ("EV system CAN circuit") | VCM, inverter, shifter, A/C auto amp., TCU, on-board charger, battery controller (LBC) | pins 13 and 12 | not wired |
| AV CAN | head unit and its AV partners | none | wired: M84 pins 21–24 |

VCM is the gateway between car CAN and EV CAN. An ELM327-type adapter with
LeafSpy normally talks on pins 6 and 14, which is the bus the head unit is on.

## What is already received

- `0x5B3`: battery capacity, health and temperature fields.
- `0x5C0`: battery history (cell voltage, temperature, integrated current).
- `0x5EB`: charging history; `0x260`, `0x510`: motor, climate and other power.
- `0x280`, `0x5C5`: speed and odometer; `0x60D`, `0x35D`, `0x625`: body states.

A page built from these needs no transmission. Single cell voltages are not
among them; they need a request to the battery controller.

## What needs a request

The battery controller answers `02 21 01`, `02 21 02`, `02 21 04` on
`0x79B` → `0x7BB` for OBD tools (dalathegreat, HYPOTHESIS here). The firmware
can send any id it names (`IOCTL_CAN_WRITE`), and it already sends requests
to the BCM. **Open:** whether the real sub-microcontroller passes `0x7BB`,
and whether VCM answers the head unit as it answers the OBD connector. One
read at standstill decides both.

## Candidates

| Idea | Needs | Main risk |
| --- | --- | --- |
| Battery page from received frames | done for the emulator: LEAFDASH, see below | scale factors need a comparison with LeafSpy |
| Cell voltages and full LBC data | the car test above | sub-microcontroller or gateway refuses |
| Read fault codes of all control units | the car test above | read only; clearing codes is a separate decision |
| CAN logger to the card | own card program | card writes; which ids exist |
| More Comfort items | `tools/ze0_comfort.py` on a spare card, see below | the BCM decides what it supports |

Rules for a first test: standstill, read services only, one request, no
writes, a spare card.

## The LEAFDASH screens (M1.70–M1.72)

[`tools/leafdash/`](../../tools/leafdash/README.md) is a card program with
five pages, opened in the hidden service menu under Confirmation/Adjustment ▸
Vehicle Signals: battery with 96 cells, car view, acceleration, Light Off
Delay, raw frames. It passed the emulator with a played car
([battery](../experiments/EXP-2026-12-24-M1.70-battery-screen.md),
[car](../experiments/EXP-2026-12-24-M1.71-car-view.md),
[launch](../experiments/EXP-2026-12-24-M1.72-launch-view.md)). **It has not
been in a car.**

![battery page](img/leafdash-battery.png)
![car page](img/leafdash-car.png)
![launch page](img/leafdash-launch.png)

No public source gives the temperature of the charger or of the charge
socket, so the car page has no tile for them (C-10753).

### First trial in the car

Standstill, spare card, parking brake on, car in READY, LeafSpy unplugged (two
testers at once would mix their answers).

1. Card: `ze0_leafdash.py patch` and `verify` (PASS), see the README. Start the
   unit; the map must come up as usual. If it does not, put the old card back.
2. Service menu ▸ Confirmation/Adjustment ▸ Vehicle Signals. Our screen opens.
   Put the car in R once: the screen must give way to the camera picture. If it
   does not, press BACK and do not use the card while driving.
3. RAW ▸ SAVE TO CARD. Then open one door, SAVE, close it; the same for side
   lamps, high beam and lock. This checks the meanings of the car page.
4. BATTERY ▸ READ CELLS once. Bars: OQ-45 is answered with yes. "No answer":
   the sub-microcontroller or the gateway stops us. Any warning light in the
   instrument cluster: STOP READING, BACK, note the time.
5. CAR ▸ READ CAR once; note which tiles stay empty.
6. LEAFDASH.TXT on the card holds the results. Compare SOH, Ah and cell
   voltages with LeafSpy afterwards.
7. COMFORT writes to the BCM. Try it last, one step up and one step back.

## Comfort: what your car offers

1. **Factory card first.** Open Settings ▸ Comfort with the car on and note
   the rows. The car reports what it supports, and the unit shows only that.
   A US card has no rows for Selective Door Unlock and Intelligent Key
   Lock/Unlock, an EU card has none for Light Off Delay.
2. **Trial of the missing rows**, on a spare card, at standstill:

   ```bash
   python3 tools/ze0_comfort.py patch card.img --in-place
   python3 tools/ze0_comfort.py verify card.img            # PASS
   ```

   Note the present values, then tap one new row once. If it changes, test
   what it does at the car and set it back if you do not want it. If it does
   not change, the car refused; its other rows then do nothing until the unit
   restarts. If the page changes nothing for you, go back with `unpatch`.

`tools/ze0_comfort.py` passed the emulator with a played BCM (reported, unreported, refused
and silent cases); it has not been in a car.
