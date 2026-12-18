# Rewriting the head-unit software for Linux / Rust: risks and verdict

Status: **assessment** (H152, 2026-12-18). Record:
[`EXP-2026-12-18-H152-rewrite-linux-risks`](../experiments/EXP-2026-12-18-H152-rewrite-linux-risks.md),
claims C-10480–C-10486. The owner's full report is in Polish (a Claude Doc
linked from the EXP); this page is the repository's English summary. Nothing
here was run on hardware.

Question (owner, 2026-12-18): since we hold the whole WinCE kernel and every
binary, can the unit's software be rewritten for another platform (Linux,
own equivalents in Rust) to make it faster and safer?

Builds on, without repeating: `docs/hardware/head-unit.md`,
`docs/hardware/unit-flash.md`, `docs/firmware/*.md`, and the two owner
reports of 2026-12-10 (own open-source navigation; Android Auto on the US 2011
unit).

## Verdict

1. **Full rewrite (Linux instead of CE on the present SH-4 board, every
   application re-implemented): not recommended.** Same CPU, so no speed gain;
   the 2D engine (2DG/DU) has no Linux driver, so rendering would first get
   slower; Rust has no working SH-4 target (C-10484); the SoC is undocumented
   (C-10482); any bug in power handling, vehicle-bus traffic or NOR writes hits
   the only unit in the car. Rough effort: 70–165 person-months (C-10485).
2. **Linux and Rust next to the unit, not instead of it** (variant W5): an
   external ARM computer feeds the reversing-camera input, reads touch from the
   `SCI3:` link, plays audio through AUX/BT; the factory unit keeps serving the
   car. Fully reversible.
3. **Inside the unit: cards and targeted card-side patches** (as now: Poland
   card, consent, EU audio, skins). Reversible by pulling the card because the
   unit flash is not touched.
4. **Linux on the SH-4 only as research** (variant W3): booted from the card by
   a HaRET-style loader running under CE, never written to NOR; emulator first,
   then a **spare** unit on the bench; gates below.

## What "we have it all decompiled" covers

| Have | Missing |
| --- | --- |
| CE ROM A/B/C of the 2011+ cards, parsed (`rom-atlas.md`); the normal-mode kernel from Marek's NOR dump (`unit-flash.md`) | Code of the other processors: audio µC, VCAN sub-µC, display controller, Bluetooth module, GPS receiver (C-10481) |
| Function starts, disassembler, call graph (`pdata.py`, `sh4dis.py`, `callgraph.py`) | `UAT3:` wire grammar in this repo (`can.md` §2); I²C addresses, GPIO roles, debug console pin-out (`head-unit.md`) (C-10482) |
| 24 static subsystem pages (`docs/firmware/`) | Subsystem map of `Navi.exe` (M1.46 open) |
| A full-system emulator (fork `leaf-hu-emulator`) | A hardware spec of 2DG; the fork's model "is an emulator model, not a hardware specification" |

Scale (C-10480): build A (EU 2011) has 149 modules and 22,806,528 code bytes;
61 `*CC.dll` screen modules hold 7,322,112 of them; `Navi.exe` alone is
5,553,664 bytes (about 2.8 million SH-4 instructions). Build B adds 91 modules
and 5,352,960 bytes; the NOR kernel is `0x2CDAE8` bytes.

## Interfaces a replacement must speak

| Link | Peer | Consequence of a bug |
| --- | --- | --- |
| `SCI1:` iNai (DLE/BCC, `anwdrv.md`) | audio µC: AUD, TNR, TMC, ANT, **UPD**, PDT | full volume, no sound, SECURE lock, **bricked µC** through UPD |
| `UAT3:` 230400 (`can.md`) | VCAN sub-µC, the CAN node | **frames on the vehicle bus**; charge/climate timers; antitheft |
| `SCI3:` (`lcddrv.md`, `touch.md`) | display unit | black screen, no touch |
| MCAN (fork `clarion-qy7.md`) | panel keys `PUSH_SW`, `AUDIO_ONOFF` | dead keys |
| `SCI7:` + gyro ADC + speed pulses (`gps.md`, `kepdrv.md`) | GPS receiver, sensors | position drift (dead-reckoning fusion is vendor know-how) |
| `SCI8:` BCSP, firmware download at start (`bt-wire.md`) | CSR Bluetooth module | no phone; needs the vendor's module firmware |
| `VIN1:` + reverse wire (`camera.md`) | reversing camera | **no picture when reversing** |
| ACC-off interrupt 17, backup interrupt 16, 40 s shutdown window (`power.md`) | power supply, µC | **12 V battery drain**, corrupted settings |
| NOR flash (`unit-flash.md`) | IPL, PROD, kernel, settings | **brick**, lost PROD (SD PIN, IMMO) |

## Risk register (summary)

Highest: R1 brick by NOR write, R2 bricked microcontroller through an update
path, R4 12 V drain (unit does not sleep). Full table with likelihood, impact
and mitigation in the owner report. Mitigations that apply to every variant:
never write NOR or a µC in the car; keep the factory card in the car; measure
quiescent current on the bench before every in-car build; no CAN transmit
before gate GE5, and then only frames on the factory list, compared with the
emulator's `can-log`.

Legal (not legal advice): decompilation for interoperability is allowed in the
EU (Directive 2009/24/EC art. 6; PL copyright act art. 75(2)(3)), but the
information may not be used for a program substantially similar in its
expression, so a function-by-function port of decompiled code is a derived
work; a publishable rewrite needs a clean-room split (spec, then code). Vendor
assets (fonts, icons, voices, BT module firmware, µC firmware) cannot ship.

## Variants

| Variant | What | Reversible | Assessment |
| --- | --- | --- | --- |
| W0 | cards + card-side patches | yes (card) | continue |
| W1 | replace only `Navi.exe` with own CE process | yes (card) | later; needs MS SH-4 CE compiler and the M1.46 IPC contract |
| W2 | WinCE compatibility layer on Linux (Wine-like) | depends | no: re-implements CE |
| W3 | Linux on SH-4 booted from card (HaRET-style) | yes, if NOR untouched | research only, gated |
| W4 | full rewrite, Linux in NOR | poor | no |
| W5 | external ARM computer, Linux + Rust, video via camera input | yes | **recommended** |
| W6 | own head unit replacing the AV unit, talks to display and CAN | good | after W5 |

## Gates

- **GA** (M1.46): ≥ 80 % of `Navi.exe` code assigned; HMI ↔ Navi message list.
- **GB** (spare unit opened): SoC identified, working console. Without GB, W3
  and W4 stop.
- **GC/GC2** (W5): readable 800×480 composite picture; picture without reverse
  gear and back to the map without a restart.
- **GD** (W5): touch latency < 150 ms; no CAN transmit.
- **GE1–GE5** (W3): Linux console in the emulator; bench boot and return to CE
  by pulling the card; quiescent current equal to factory; display and touch;
  only then the car, bus read-only.

Stop if: GB fails; no SD driver on the bench in reasonable time; quiescent
current above factory; any CAN frame outside the factory list.
