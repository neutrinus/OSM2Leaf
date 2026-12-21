# Unlocking a map card

A ZE0 map card that has been used in a car is **locked** to that car: it
carries that unit's CMD42 password and no other unit (and no PC card reader)
will read it (EXP-2026-11-06-M2.13b). A card we make self-locks on first use,
so it locks itself to the car it is put in (`self-locking-card.md`). This page
is about taking that lock off again, so the card can be rewritten or used in
another car.

## You are working on a copy, so you cannot lose anything

You write our maps onto **your own** SD card, not onto the card that came
with the car. The original stays untouched in a drawer. So unlocking is safe:
the worst case is that your copy ends up unreadable, and you just write it
again from the image. Nothing you do here can harm the car or the original
card. (Still: only ever put a card you made into the car; keep the original as
your backup.)

## When you need this

- You locked a card to car A, and now want to use that same physical SD card
  for car B, or to write a new map version onto it from a PC. The PC reader
  will refuse the locked card until the password is cleared.
- You are not sure whether a card is locked. Unlocking a card that is already
  unlocked does nothing (the car just reports it could not unlock).

You do **not** need this to use the card in the car it is locked to: there it
works normally.

## Method 1 — from the car's menu (easiest)

This uses the car the card is **currently locked to**. It clears the password
and changes nothing else on the card.

1. Put the locked card in the car and start as usual (the maps come up).
2. **MENU → Settings → Other → Unlock Map SD Card → OK.**
   (On a card without our menu rename, the same item reads *Initialisation of
   Map SD Memory Card*; use it only on a card prepared with
   `tools/ze0_mapcard_unlock.py`, or it will erase the card in slot A instead.)
3. The maps keep working until you switch the car off.
4. Switch off and on. The screen now shows **SD UNLOCK NG** — that is
   expected: the card no longer has this car's password, so this car refuses
   it. The card is now unlocked.
5. Take the card out. It now reads in a PC and can be rewritten or locked to
   another car.

This item only ever sends the SD "clear password" command (CMD42) to the map
card; it never writes to the card (EXP-2026-12-21-M6.30). So even on the wrong
card it cannot corrupt data.

To put this item on a card, see `self-locking-card.md` (it is applied with
`tools/ze0_mapcard_unlock.py` and the texts in `skins/mapcard-unlock/`).

## Method 2 — from Software Update (our card's own screen)

Our self-locking card carries `MapCardLock.exe`, which also offers UNLOCK.
Use this when the card does not have the renamed Settings item.

1. In the car the card is locked to: on the map, press **MAP, MAP, MAP,
   POWER, POWER, MAP** quickly — all six within about 5 seconds, or the
   service menu does not open (EXP-2026-12-21-M6.29). Then
   **Confirmation/Adjustment → Software Update → start.** The car restarts.
2. Leave the card in. Our screen comes up (the card starts update mode
   itself). It shows **LOCK / UNLOCK / EXIT**. A card already locked to this
   car waits for you here and does not re-lock on its own.
3. Press **UNLOCK**. It clears the password and says the card is free.
4. Switch the car off and on.

If the car is not the one the card is locked to, UNLOCK fails (the password
does not match) and the card is unchanged.

## If you have only a PC and a CMD42 writer

If you know the car's PIN (from the unit's service screen via LeafSDTools) you
can clear the password on a PC or with the Pico tool (`sd-blocker-pico.md`,
CLR_PWD). This needs the PIN; the two in-car methods above do not, because the
car reads its own PIN from its flash.

## What unlocking does and does not do

- It removes the SD password only. The map data, the region code and
  everything else on the card stay as they were.
- An unlocked card is refused by any ZE0 unit in normal mode (**SD UNLOCK
  NG**) until it is locked again — to the same car or another one. Locking
  again is automatic on our self-locking card (put it in, it locks on first
  use).
- A card with no password is not "broken": a PC reads it, and any car locks
  it on first use. If you ever see **SD UNLOCK NG** on a card you meant to
  keep using in that car, just unlock is not needed — re-run the self-lock
  (Software Update, LOCK) to lock it again.

## See also

- `self-locking-card.md` — making a card that locks itself.
- `eu-card-on-us-unit.md` — the full card-preparation steps.
- `sd-blocker-pico.md` — CMD42 on a PC/Pico when you know the PIN.
- `no-map-card.md` — a car that came without any map card.
