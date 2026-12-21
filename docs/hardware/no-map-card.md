# A car that came without a map card

Some used LEAFs are sold without the navigation SD card. The screen then shows
**NO SD CARD**. This page explains why such a car cannot be fixed with a card
alone, and what does work. The finding is
EXP-2026-12-21-M6.31-no-map-card.

## Why a fresh card is not enough

A ZE0 only runs a map card that is **locked to that exact car** (its CMD42
password). In normal mode:

- No card → **NO SD CARD**.
- A card with no password, or one locked to a different car → **SD UNLOCK NG**.

Neither screen is a menu: you cannot reach Software Update from them. And the
only ways to switch the unit into Software Update mode — the service menu, or
our MapCardLock screen — both run **only after** the unit has already booted
from a card that is locked to it.

That is a chicken-and-egg: **you need a card that boots in the car to make a
card that boots in the car.** The update files on a card (`PRODUCT.INF`, the
`BMF` flag, `STOOL`) are read only by the update kernel, which never runs until
the unit is already in update mode, so a specially-prepared card does **not**
force update mode on its own.

## What actually works

### 1. Borrow a card that still boots in this car (easiest)

Any card already locked to this car works: the original (if it turns up later),
or a card someone locked to it before. Put it in, let the maps come up, then:

- Software Update from the service menu → swap in a self-locking card
  (`self-locking-card.md`), which locks itself to the car.

If the car has genuinely never had any card matched to it, this option is out.

### 2. Read the car's PIN over the service port (hardware)

The unit's PIN is stored in its flash (PROD block 5). With the unit opened and
a serial adapter on its service UART, the boot loader's monitor ("Special Mode
Start (y/n)", with memory read/write/jump commands) can read the 16-byte PIN.
With the PIN you lock a card to the car on a PC or with the Pico tool
(`sd-blocker-pico.md`), and it then boots normally. This needs hardware work
and is not something an owner can do from the dashboard.

A variant: use the same monitor (or a flash programmer) to set the update boot
flag directly, then insert a self-locking card — update mode accepts an
unlocked card, so the card locks itself. Either way the unit must be opened.

## What does not work

- A blank card, a card from another car, or a card carrying `PRODUCT.INF` with
  the update flag: all are refused in normal mode (**SD UNLOCK NG**), and none
  of them reaches update mode.
- There is no key combination or menu available from the NO SD CARD / SD
  UNLOCK NG screen.

## See also

- `self-locking-card.md` — a card that locks itself once it is in update mode.
- `unlock-map-card.md` — taking a lock off a card you own.
- `sd-blocker-pico.md` — writing CMD42 on a PC/Pico when you know the PIN.
- `head-unit.md` — the service port and flash layout.
