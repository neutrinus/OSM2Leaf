# Heated door mirrors retrofit on a US 2011 LEAF (ZE0)

Side topic, unrelated to the map and emulator work. Owner's car: US 2011
LEAF with door mirrors swapped for the heated-glass version. Goal: the
mirrors defrost together with the cabin when the climate timer / remote
climate (OpenCARWINGS) pre-heats the car in winter.

Source: the owner's copy of the 2011 factory service manual (revision
2010 November), sections DEF, MIR, HAC, EVC. The manual is not in the
repo; this page is our own summary. Nothing here has been measured on the
car yet. Items marked **verify** must be checked with a meter first.

## What the 2011 US car has

- **No mirror heater circuit at all.** The DEF section covers the rear
  window only; the word "mirror" does not occur in it. The door mirror
  connectors (D29 driver, D8 passenger, 8-way) use three cavities: 1, 7, 8
  (the two motors and their common). No heater wires in the door harness,
  no mirror heater fuse or relay.
- **Rear window defogger.** Relay inside IPDM E/R, fed by two 15 A fuses
  (#41, #42). Output = IPDM connector E12 terminal 14, red wire, then
  E105/M77 pin 10, M69/B6 pin 1, B19/D72 pin 4, D74/D102 pin 2, condenser,
  glass. Control: switch on the A/C auto amp (M50 terminal 15) to BCM
  (terminal 15), BCM to IPDM over CAN. BCM runs a timer of about 15 min.
- **The rear defogger does not run during pre-climate.** The BCM timer
  works only with the power switch ON and is cancelled when the power
  switch goes OFF. Timer A/C and remote A/C run with the power switch OFF.
  So even a car with factory mirror heaters wired to the defogger relay
  (the usual Nissan arrangement; not confirmed for the 2012+ LEAF from
  this manual) would not heat mirrors during pre-climate.

## A signal that is live during pre-climate

The **A/C relay** (engine room, connector E52) exists for exactly this: it
powers the A/C system when the power switch is OFF. VCM drives its coil
(E52 terminal 2, VCM E61 terminal 5).

Relay activation matrix from EVC:

| State | A/C relay |
|---|---|
| Power ON / READY | ON |
| Power OFF, normal or quick charge | OFF |
| Power OFF, 12 V battery top-up | OFF |
| Power OFF, timer A/C | ON |
| Power OFF, remote A/C | ON |

Relay contacts: 3-5 and 6-7, both fed from fuse #32 (20 A). Terminal 5
(violet) feeds the under-hood loads (heater pump, PTC heater, compressor
control). Terminal 7 (**white**) goes through E105/M77 **pin 93** into the
cabin and feeds the mode door motor and the air mix door motor (M55
terminal 2). That white wire behind the dashboard is the tap point.

During pre-climate the EV system is started (M/C relay ON) so the DC/DC
converter carries the 12 V load; the mirrors do not drain the 12 V battery.

## Proposed circuit

```
BATTERY +  --[10 A fuse]-- K1 30
                           K1 87 --+-- left mirror heater  -- ground
                                   +-- right mirror heater -- ground

K1 86 <--|<|-- D1 -- rear defogger output (red, IPDM E12/14 line)
K1 86 <--|<|-- D2 -- thermostat (closes below about +5 C) -- K2 87a
K1 85 -- ground

K2 30  -- [2 A fuse] -- A/C relay output (white, M77 pin 93 line)
K2 86  -- power switch ON feed (ignition fuse, e.g. add-a-fuse)
K2 85  -- ground
```

- K1: mirror heater relay (30 A automotive, with suppression diode).
- K2: changeover relay, energised with the power switch ON. Its normally
  closed contact passes the A/C relay signal only when the power switch is
  OFF, which leaves exactly timer A/C and remote A/C.
- D1, D2 (1N4007 or similar): stop the two sources from back-feeding each
  other.
- Thermostat: bimetal switch or module on the outside air side, so the
  mirrors do not heat during summer pre-cooling.

Behaviour: mirrors heat (a) whenever the rear window defogger is on, as
in factory-equipped cars, and (b) during timer or remote climate when it
is cold outside.

Simpler variant: drop K2 and D1. The mirrors then heat whenever the car
is ON or pre-conditioning and it is cold. One relay less, but the mats
stay on for the whole drive.

Optional: a 15 to 20 min delay-off timer module in branch (b), because
timer A/C may run up to 2 h.

## Harness to add

Everything stays between the two front doors and the dashboard. Nothing
is added in the motor room or towards the rear.

| Segment | Exists on the 2011 US car? | To add |
|---|---|---|
| Mirror connector (D29 / D8, 8-way) | yes, cavities 1, 7, 8 only | 2 terminals per mirror for the heater |
| Inside each door, mirror to door connector | no heater wires | 2 wires per door, about 1 m (feed and ground) |
| Door to body connector (driver M11/D22, passenger M10/D2) | yes, many empty cavities (for example 5, 6, 16 to 23 are unused on both halves) | 2 terminals in each half, or pass the wires through the rubber boot beside it |
| A-pillar to relay location under the dash | no | about 1 m (driver) and 2 m (passenger), 2 wires each |
| Rear defogger tap | red wire present at E105/M77 pin 10 and M69/B6 pin 1 | one thin wire |
| Pre-climate tap | white wire present at M77 pin 93 and at the air mix door motor M55 terminal 2 ("ignition power supply") | one thin wire |
| Power switch ON feed, battery feed | present at fuse block J/B | two fuse taps |

Total: about 10 to 12 m of wire, 8 connector terminals if the door
connectors are used, 2 relays. No factory harness has to be replaced.
Running the heater ground back to the body (not to the door shell) avoids
relying on the hinges. Terminal families for the empty cavities are not
named in the manual. **verify** on the car.

## Parts

- 2 relays (one 5-pin changeover), sockets, 2 diodes.
- Fuse holders: 10 A (load), 2 A (signal tap).
- Thermostat switch, about +5 C closing.
- About 2 x 4 m of 1.0 to 1.5 mm2 wire to the mirrors, 0.5 mm2 for signals.
- Terminals for the two free heater cavities of the mirror connector, or
  a pigtail from a donor door harness. **verify** which cavities the
  heater uses on the fitted mirrors (measure the mat: a few ohms).

## Checks before cutting anything

1. With the power switch OFF, start remote climate and measure the white
   wire at the air mix door motor (M55 terminal 2): expect 12 V. With the
   car off and climate idle: 0 V. **verify**
2. Measure each mirror heater's resistance and current. Size the fuse to
   about 1.5 times the total.
3. Confirm the red wire at M69/B6 pin 1 follows the rear defogger button.

## Risks

- The high voltage system starts by itself when timer A/C or timer charge
  is set. Clear timers and disconnect the 12 V battery before working.
- The white wire is a VCM-controlled supply for the A/C system. Take coil
  current only, fuse the tap, use relays with suppression, so a fault in
  the add-on cannot blow fuse #32 and disable heating.
- Wires through the door boot flex on every door opening: use flexible
  wire and follow the factory harness. Stay away from yellow SRS wiring.
- Without a timer or thermostat the mats can stay on for 2 h; mirror
  heaters are designed for about 15 min cycles.
- Wire colours and pins are from the 2011 US manual; other years differ.
