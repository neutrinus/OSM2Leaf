# Self-locking map card (MapCardLock)

A ZE0 map card only boots in the unit whose PIN it is locked with (CMD42,
EXP-2026-11-06-M2.13b, EXP-2026-11-22-M2.25). To give a card to another car
without knowing that unit's PIN, and without a CMD42 writer (Pico,
`sd-blocker-pico.md`), the card carries a small program that locks it with the
PIN of whatever unit it is in (EXP-2026-12-21-M2.31, task M6.28).

**Status: built and checked offline, not yet run on a unit or in the
emulator.** Test on your own car with a spare card first.

## How it works

- The card has its own image B (two banks, `0x03E00000` and `0x04800000`).
  The unit runs image B only in Software Update mode. Normal mode runs NK1
  from the unit flash and image A from the card, so changing B does not
  change how the card works day to day.
- `card_selflock.py` replaces `PRGUpdate.exe` in both B banks with
  `MapCardLock.exe` and rewrites the bank lengths and `SUM2`.
- In update mode `MapCardLock.exe` reads the 16-byte password from the unit's
  PROD block (`FMD1:` block 5 `+0x100`), and:
  - **LOCK** (also chosen after 10 s without a touch): checks whether the card
    already has this unit's password (CMD42 LOCK then UNLOCK); if not, sends
    SET_PWD to `DSK1:` (the map slot it booted from) and checks again.
    Stock `PRGUpdate.exe` does the same SET_PWD (`fn 0x183c0`), but only on a
    unit without a PIN.
  - **UNLOCK**: CLR_PWD with this unit's password. Works only in the car the
    card is locked to. The card is then free for another car (or another use).
  - **EXIT**: no change.

  Then it always calls `COMMONDLL!CApi_SetBootMode(0)` and asks for an
  ignition cycle, so the unit never stays in update mode. The password is
  never shown, logged or written to the card.

## Build

```bash
tools/mapcard-lock/build.sh        # needs docker; prints the SHA-256
python3 tools/card_selflock.py status CARD
python3 tools/card_selflock.py apply CARD --exe tools/mapcard-lock/build/sh4/MapCardLock.exe
python3 tools/clarion_sums.py card CARD     # B and B2: SUM2 OK
```

`CARD` is the finished card image (after the map, region and consent steps)
or the SD card device itself. Apply it as the **last step of every card for a
car** (Marek, 2026-12-21: on by default). Only the two banks change.

## In the car (first use)

1. With the car's current, working card in slot B: on the map, MAP ×3,
   POWER ×2, MAP → Confirmation/Adjustment → Software Update → start. The unit
   restarts. Press the six keys quickly: all of them must fit in
   about 5 s, or the menu does not open (EXP-2026-12-21-M6.29).
2. At the YES/NO prompt, take the old card out and put the new card in slot B.
3. Ignition off and on. MAP CARD LOCK appears and locks the card after 10 s.
4. Ignition off and on again: the maps start.

If step 3 shows FAIL, put the old card back; nothing in the unit has changed.

## Unlocking later

A step-by-step guide for owners is in `unlock-map-card.md`.

Easiest: Settings > Other > **Unlock Map SD Card** > OK. This is the
factory item "Initialisation of Map SD Memory Card" with its code pointed at
the map card: it clears the card's password with the car's own PIN and
writes nothing else (`tools/ze0_mapcard_unlock.py patch CARD --in-place`, texts
`skins/mapcard-unlock/`, EXP-2026-12-21-M6.30-unlock-from-settings). The maps
keep running until the car is switched off; at the next start the unit shows
"SD UNLOCK NG" and the card is free for another car or for rewriting.

Other way: enter Software Update from the service menu while the locked card
is in the car (the card itself starts update mode), press UNLOCK, cycle the
ignition. On a card that is already locked to this car MapCardLock waits up
to 120 s for a button and then exits with no change; only a card with no
password locks itself after 10 s.

An EU-based card in a US unit shows the service menu only if it was
prepared with `tools/ze0_diagmenu.py patch` (docs/hardware/eu-card-on-us-unit.md
step 3b); without it the key sequence leaves the map on screen.

## Open

- L4 run in `leaf-hu-emulator` needs a flash with the update flag set (a full
  dump through the real IPL); the built-in loader does not take the updater
  path.
- L5 on Marek's car with a spare card.
- Whether the service menu opens on our custom cards (Marek, 2026-12-21: it
  never did for him), which UNLOCK depends on.
