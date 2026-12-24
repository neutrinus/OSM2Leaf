# OSM2Leaf

Tools and guides for the navigation unit of the **Nissan Leaf**, a Clarion
head unit running Windows CE. The three features below are written for the
**ZE0 (2011–2012)** car and its QY7 unit, which is where everything here was
tested. On the facelift car (**AZE0, 2013–2017**, a QY8 unit with a 2014 or
2017 map card) most of them are unnecessary or need porting, but OSM maps do
build: see
[Does any of this work on a facelift Leaf?](#does-any-of-this-work-on-a-facelift-leaf).
Everything works on a copy of the unit's SD card image; the unit itself is
touched only where a guide says so.

Three things you can do with this repository today:

| | What you get | Tested |
| --- | --- | --- |
| [1. EU maps on a US Leaf](#1-eu-maps-on-a-us-leaf) | A US 2011–2012 unit boots an EU map card: European map, routes, GPS position, FM radio | **in a car** (US unit in Wrocław, 2026-11-24; radio 2026-12-21) |
| [2. Your own theme](#2-your-own-theme) | New menu skin, boot animation, map icons, car mark (a ready green "terminal" theme and [twenty more to pick from](skins/themes/README.md) are included) | **in a car** (2026-12-21) |
| [3. Polish instead of Italian](#3-polish-instead-of-italian) | Polish menus, country names and guidance voice in the Italian language slot | **in a car** (2026-12-21): menus and the Polish voice |
| [OSM maps of Poland](#other-things-in-this-repository) | Today's roads, addresses, POI, chargers, cameras and background of Poland from OpenStreetMap, built with osm2clarion | **in a car** (2026-12-21) |

**All of it together works in a car** (2026-12-21, Marek's US QY7200ND): the
Poland OSM card from osm2clarion, the green theme, the Polish menus,
Polish letters on the map and the Polish guidance voice, FM radio (odd tenths
only, see feature 1) and the service menu.

![The green grid theme: boot animation, then the unit's main MENU](docs/img/readme/boot-to-menu.gif)

*The ready-made green grid theme (`skins/green-grid/`): its boot animation
(the 35 frames of `skins/green-grid/boot/frames/` with the factory timing,
5 s), then the unit's main MENU as drawn by the emulator.*

"Emulator" means a full boot of the patched card in
[leaf-hu-emulator](https://github.com/neutrinus/leaf-hu-emulator) with a real
unit's flash: the screens and the voice were checked there, not yet in a car.

## Before you start

**What you need for all three:**

- A copy of your map card as an image file (`dd if=/dev/sdX of=card.img
  bs=4M`). Keep the original card and the original image untouched; every
  command below works on a copy.
- Python 3 and a clone of this repository. Most tools are standard library
  only; the theme tools need Pillow (the ready-made themes also numpy), the Polish voice needs `piper-tts`.
- A way to copy single files out of the card image: mtools, with the map
  partition at byte offset `104858624` (`0x06400400`):
  `mcopy -i card.img@@104858624 ::/SPEECH/BE/GID/SBE00000.GID .`
  (or `mount -o loop,ro,offset=104858624 card.img /mnt/card`).
  Files go back with `tools/imgpatch.py`, which never rebuilds the FAT.
- **The unit's SD PIN** and a way to lock the card with it before it goes
  into the car: LeafSDTools or the
  [Raspberry Pi Pico locker](docs/hardware/sd-blocker-pico.md). The unit does
  not read an unlocked card. Your PIN is personal: never post it or commit it.

**Safety:**

- Back up the unit before any step that writes its flash: in
  [LeafSDTools](https://github.com/developerfromjokela/leafsdtools) run
  `Read NAND` and `SRAM` → `DUMP TO SD`, copy `nand_….bin`, `sram_….bin`,
  `vflash_….bin` to your PC and keep them. They hold the PIN, the serial
  number and personal data: do not share them.
- Only feature 1 writes the unit (one `SRAM` reset, plus an optional
  firmware patch). Features 2 and 3 change only the card.
- To undo a card change, write your original image back. Keep it.
- A malformed card can stop the navigation from starting until a good card
  goes back in. Nothing here is warranted to work in your car.

**Order when you combine them:** do feature 1 first (its steps were tested in
that order), then 2 and 3 on the same image, and the radio step of feature 1
(`rbds_eu_skin.py`) last, after every skin write. When 2 and 3 both change the
skin, write it once (see [Theme and Polish together](#theme-and-polish-together)).

## 1. EU maps on a US Leaf

**What it does.** A US unit refuses an EU 2011 card twice: the card's
application build name and its map code differ from the unit's. The tools
give the EU card your unit's values, skip the consent screen, make the
hidden service menu open, transplant the US audio program so the equalizer
works, and put the US radio control under the EU radio screen so FM plays. After a one-time `SRAM` reset
the EU map runs; after a few kilometres of driving the car shows its real
position in Europe.

**Status.** Works in a car (Marek's US QY7200ND, EU 2011 card, Wrocław,
2026-11-24): map, routes, position after a short drive, clock, equalizer,
key beeps, Bluetooth. FM radio works since 2026-12-21 (car test 3,
[M1.67](docs/experiments/EXP-2026-12-21-M1.67-rbds-under-eu-skin.md)):
radio screen "FM", frequency, presets, station name (RDS PS). The hidden
service menu opens as well, and only with the `ze0_diagmenu.py` patch of
step b ([M6.29](docs/experiments/EXP-2026-12-21-M6.29-service-menu-eu-card.md)):
an unpatched EU card leaves the map on screen.

**Limits:** only odd tenths tune (the US tuner raster, fixed in the unit),
the TUNE·SEEK buttons and the RDS menu entries (PTY, AF, REG, TA) do nothing,
PTY stays empty, AM is untested. One unit has been tested; the guide reads
the values from your own unit, so another NK1 build should work the same way.

**You need:** the EU 2011 card image (or a card built from it, such as the
Poland OSM card from the
[osm2clarion fork](https://github.com/neutrinus/osm2clarion)), the first
100 MiB of the US 2011 card for the audio and radio steps
(`python3 tools/fetch_image.py --list`), LeafSDTools, your NAND dump.

**Steps** (full guide with every check:
[docs/hardware/eu-card-on-us-unit.md](docs/hardware/eu-card-on-us-unit.md)):

```bash
cp eu_card.img card.img                                   # work on a copy

# read your unit's values (from your own NAND dump) and the card's
python3 tools/card_mapcode.py unit --nk1 nand_XXXXXXXX_XXXXXXXX.bin
python3 tools/card_mapcode.py show --image card.img

# a) skip the "Touch OK to accept" screen (optional)
python3 tools/ze0_consent.py patch card.img --in-place
python3 tools/ze0_consent.py verify card.img              # PASS

# b) service menu: the EU DiagnosisCC.dll imports a function the US kernel
#    lacks; open the menu with MAP x3, POWER x2, MAP within ~6 s
python3 tools/ze0_diagmenu.py patch card.img --in-place
python3 tools/ze0_diagmenu.py verify card.img             # PASS

# c) US Audio.exe into the EU card (equalizer, beeps); after a)
python3 tools/audio_transplant.py plan  card.img us_card_head.img
python3 tools/audio_transplant.py apply card.img us_card_head.img --in-place

# d) FM radio: US radio control under the EU skin; after c) and after any
#    skin tool (features 2 and 3), never with audio_rds_launch/rdscc_as_rbds
python3 tools/rbds_eu_skin.py plan  card.img us_card_head.img
python3 tools/rbds_eu_skin.py apply card.img us_card_head.img
python3 tools/rbds_eu_skin.py show  card.img              # patched

# e) your unit's map code and build name on the card
python3 tools/card_mapcode.py set --image card.img --from-nk1 nand_XXXXXXXX_XXXXXXXX.bin --dry-run
python3 tools/card_mapcode.py set --image card.img --from-nk1 nand_XXXXXXXX_XXXXXXXX.bin --in-place
```

Then on the unit:

1. *(optional, fixes the clock)* GPS week-rollover fix with
   [LeafSDTools Companion](https://github.com/developerfromjokela/leafsdtools_companion),
   written with LeafSDTools `Write NAND` → `ALL OS`. Never use
   `ALL+EEPROM`.
2. **Erase area 0 of `SRAM`, after step 1** (`ALL OS` rewrites `SRAM` too):
   set the first `0x60000` bytes of `sram_….bin` on the LeafSDTools card to
   `FF` and run `SRAM` → `RESTORE SRAM`
   ([exact commands](docs/hardware/eu-card-on-us-unit.md#reset-area-0-of-the-units-sram)).
   Without it the EU card crashed the navigation or drew no map.
3. Write `card.img` to an SD card, lock it with your PIN, start the car, and
   drive a few km above 10 km/h with open sky. The map starts in London and
   jumps to your position once.

**Undo:** put the original US card back; `RESTORE SRAM` with your backup
restores area 0. More on what differs between US and EU units:
[docs/research/us-eu-region.md](docs/research/us-eu-region.md).

## 2. Your own theme

**What it does.** Changes how the unit looks, all on the card:

| Part | Tool | Ready-made in `skins/green-grid/` |
| --- | --- | --- |
| Menu skin: background, buttons, icons (`substance.skn`) | `tools/skin_recolour.py` | 411 pictures: green grid, cut-corner buttons |
| Boot animation (35 frames, 5 s) | `tools/opng.py` | `boot/OIXXEVNI.001`, a boot-log animation |
| Map POI icons | `tools/navi_icons.py` | `map-icons/` (Bootstrap Icons shapes) |
| Car position mark and lane arrows | `tools/rom_png.py` | `car-leaf/` (a Leaf seen from above), `car-leaf-blue/`; any paint with `car-leaf/src/gen2.py --paint` |
| Fuel/shop chain badges on the map | `tools/bicon_badges.py` | `chain-badges/` (Polish chains, own drawings, no logos) |

Not changeable yet: text colours and fonts of the menus (they are in the
skin's object tree, not in pictures), and the key beeps (made by the audio
microcontroller).

**Status.** Every part was booted and checked in the emulator (EXP
[H152](docs/experiments/EXP-2026-12-18-H152-skin-recolour.md),
[H153](docs/experiments/EXP-2026-12-18-H153-opening-animation.md),
[H154](docs/experiments/EXP-2026-12-18-H154-map-icons-arrows.md),
[H157](docs/experiments/EXP-2026-12-18-H157-safety-cameras-leaf-mark.md)),
and the theme works in a car (2026-12-21, together with the Poland OSM card
and the Polish menus).

**You need:** a card image (EU or US 2011), Python 3 with Pillow.

**Steps** — the green theme in one go:

```bash
# keep the factory parts first: they are your way back
python3 tools/skin_recolour.py card.img --save-skn factory.skn
python3 tools/opng.py card card.img --save factory-anim.001
cp card.img card-before-theme.img        # map icons and car mark have no other undo

# menu skin: green grid pictures, remaining blue pictures turned green
python3 tools/skin_recolour.py card.img --from-skn factory.skn --perm green \
    --replace skins/green-grid --write

# boot animation
python3 tools/opng.py card card.img --write skins/green-grid/boot/OIXXEVNI.001

# map icons and arrows green, own POI icons, a Leaf as the car mark
python3 tools/rom_png.py card.img green --write
python3 tools/navi_icons.py card.img green --write
python3 tools/navi_icons.py card.img replace skins/green-grid/map-icons --write
python3 tools/rom_png.py card.img replace skins/green-grid/car-leaf --write
```

### Twenty more ready-made themes

Not everyone wants a green terminal. `tools/theme_make.py` draws twenty more
themes, each with its own background, button shape, colours and a matching
boot animation: Aurora, Sunset, Ocean, Forest, Desert, Sakura, Deco gold,
Carbon, Alpine, Cosmos, Blueprint, Pixel, Walnut, Vinyl, Neon city, Frost,
Botanic, Atlas, Electric and Confetti.
**[The gallery](skins/themes/README.md)** shows the boot animation and three
screens of each.

[![The MENU screen of the twenty themes](docs/img/readme/themes.png)](skins/themes/README.md)

```bash
python3 tools/theme_make.py list
python3 tools/theme_make.py apply sunset card.img \
    --factory-skn factory.skn --factory-anim factory-anim.001
```

`apply` keeps the card's skin and boot animation in the two files first (if
they do not exist yet) and then writes the theme; run it again with another
name to switch. It needs Pillow 10.1 or newer and numpy. All twenty were
booted in the emulator on an EU 2011 card
([EXP H162](docs/experiments/EXP-2026-12-24-H162-theme-pack.md)); none has
been in a car yet. They change the menu skin and the boot animation, not the
map icons or the car mark.

**Your own pictures:** `skin_recolour.py card.img --list` prints every
picture's number, size and format; draw `NNNN.png` files of exactly that size
into a folder and pass it to `--replace`. A wrong size stops the tool before
anything is written. New pictures must fit the room of the factory file (the
tool prints how much is used). Boot frames: `opng.py frames` to get the 35
factory frames, `opng.py build --like … --frames DIR` to pack yours (at most
4,197,888 bytes; flat colours pack best). Full guide:
[docs/hardware/custom-skin-and-boot-animation.md](docs/hardware/custom-skin-and-boot-animation.md),
format: [docs/format/skins.md](docs/format/skins.md).

**Undo:** `skin_recolour.py card.img --from-skn factory.skn --perm rgb
--write` and `opng.py card card.img --write factory-anim.001`; for the map
icons and car mark, go back to `card-before-theme.img`.

## 3. Polish instead of Italian

**What it does.** The EU 2011 card has seven menu languages (PT ES IT NL DE
FR EN). This replaces the Italian one with Polish, so choosing the sixth row
of the language list (it now reads "Polski") gives:

- Polish menus, service screens and the Back button (1,647 texts, all Polish
  letters drawn), `skins/polish-ui/pl-in-it-slot.tsv`;
- Polish country names in the destination search,
  `skins/polish-ui/countries-pl.tsv` (Latin-1 only, so `WLOCHY`, not
  `WŁOCHY`);
- guidance voice under that setting: **English** (the unit's own English
  recordings moved into the Italian slot) or **Polish** (generated with the
  Piper `pl_PL` voice from `skins/polish-ui/voice-pl.tsv`).

![Polish Settings screen in the green grid theme](docs/img/readme/polish-settings.png)

![Polish route screen and guidance on the Poland OSM card](docs/img/readme/polish-route-gdansk.png)

*Polish menus with the green theme in the emulator; the route screen uses
the Poland OSM card from the osm2clarion fork.*

Left as they were: diagnostics, texts the Italian block shares with Spanish
or Dutch, TMC traffic messages. Voice recognition still expects English
commands.

**Status.** Menus, country names and both voices checked in the emulator
with a US unit's flash (EXP
[H155](docs/experiments/EXP-2026-12-18-H155-polish-ui-english-voice.md),
[H156](docs/experiments/EXP-2026-12-18-H156-polish-guidance-voice.md),
[H160](docs/experiments/EXP-2026-12-19-H160-old-elements-poland.md)).
The Polish menus, Polish letters on the map and the Polish voice work in a
car (2026-12-21); the English voice in the Italian slot is checked in the
emulator only. The language switch takes about 50 s.

**You need:** an EU 2011 card image (the texts are mapped to the EU skin's seven language blocks; the US card was not tried), Python 3;
for the Polish voice also Python 3.10+, `piper-tts` and a Piper `pl_PL` voice.

**Steps.**

Menus (writes the skin; if you also want the theme, see the next section):

```bash
python3 tools/skin_recolour.py card.img --save-skn factory.skn
python3 tools/aui_translate.py apply factory.skn skins/polish-ui/pl-in-it-slot.tsv -o pl.skn
python3 tools/skin_recolour.py card.img --from-skn pl.skn --perm rgb --write
```

Country names:

```bash
P=card.img@@104858624
mcopy -i $P ::/REFER001/ICODE001.DAT.cmp ::/REFER001/ICODE001.DAT.ind .
python3 tools/icode_names.py set ICODE001.DAT.cmp ICODE001.DAT.ind --lang 7 \
    --names skins/polish-ui/countries-pl.tsv -o ICODE_PL
python3 tools/imgpatch.py --image card.img --file REFER001/ICODE001.DAT.cmp --from ICODE_PL.cmp --allow-resize
python3 tools/imgpatch.py --image card.img --file REFER001/ICODE001.DAT.ind --from ICODE_PL.ind --allow-resize
```

English voice in the Italian slot (needed for both voice variants: the TTS
and voice-recognition archives stay English):

```bash
mcopy -i $P ::/SPEECH/BE/GID/SBE00000.GID ::/SPEECH/BE/TTS/TBE00000.TTS ::/SPEECH/BE/VR/VBE00000.AGM .
python3 tools/speech_swap.py rename SBE00000.GID --src BE --dst IT -o SIT00000.GID
python3 tools/speech_swap.py rename TBE00000.TTS --src BE --dst IT -o TIT00000.TTS
python3 tools/speech_swap.py rename VBE00000.AGM --src BE --dst IT -o VIT00000.AGM
for f in GID/SIT00000.GID TTS/TIT00000.TTS VR/VIT00000.AGM; do
  python3 tools/imgpatch.py --image card.img --file SPEECH/IT/$f --from $(basename $f) --allow-resize
done
```

Polish voice instead (replaces `SIT00000.GID` from the step above; about 30 s
of synthesis):

```bash
python3 -m venv ~/voice-venv && ~/voice-venv/bin/pip install piper-tts
curl -LO https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/vits-piper-pl_PL-gosia-medium.tar.bz2
tar xjf vits-piper-pl_PL-gosia-medium.tar.bz2
V=vits-piper-pl_PL-gosia-medium/pl_PL-gosia-medium.onnx
~/voice-venv/bin/python tools/gid_voice.py synth --tsv skins/polish-ui/voice-pl.tsv --model "$V" -o wavs --length-scale 0.95
python3 tools/gid_voice.py build SBE00000.GID --tsv skins/polish-ui/voice-pl.tsv --wav-dir wavs -o SIT00000.GID --rename IT
python3 tools/gid_voice.py render SIT00000.GID 50 632 1490 343 1461 4061 -o sample.wav   # listen first
python3 tools/imgpatch.py --image card.img --file SPEECH/IT/GID/SIT00000.GID --from SIT00000.GID --allow-resize
```

`voice-pl.tsv` has a few joke lines (e.g. "Nie testuj na produkcji." after
"Przejazd kolejowy", "Uśmiech do kamery." after "Fotoradar"). Edit the Polish
column to your taste before `synth`; each row must read well alone and inside
the unit's sentences (`gid_voice.py phrases` lists them). Details:
[skins/polish-ui/README.md](skins/polish-ui/README.md).

Polish letters in map labels (only for an OSM card whose labels use them,
such as the Poland card from the osm2clarion fork, which can also do this
itself with `[build] map_letters = "pl"`):

```bash
python3 tools/map_font.py card.img write            # dry run
python3 tools/map_font.py card.img write --write
```

On the unit: Settings → Other → Language → Select language → sixth row.

**Undo:** write the factory skin back
(`skin_recolour.py card.img --from-skn factory.skn --perm rgb --write`) and
put the original `ICODE001` and `SPEECH/IT` files back with `imgpatch.py`, or
use your original image.

## Theme and Polish together

The theme and the Polish menus live in the same skin file. Translate first,
then recolour and replace pictures in one write:

```bash
python3 tools/skin_recolour.py card.img --save-skn factory.skn
python3 tools/aui_translate.py apply factory.skn skins/polish-ui/pl-in-it-slot.tsv -o pl.skn
python3 tools/skin_recolour.py card.img --from-skn pl.skn --perm green \
    --replace skins/green-grid --write
```

Then the rest of sections 2 and 3 as above (boot animation, icons, country
names, voice). Try the finished image in the emulator before the car if you
can (next section).

## Other things in this repository

- **OSM maps of Poland** (or other countries): built with
  [albertbm/osm2clarion](https://github.com/albertbm/osm2clarion) and its
  `profiles/poland.toml`; the Poland work (area tree from OSM, Polish letters
  on the map and in the lists, background, border, cameras, chargers, map
  icons) is merged there. The fork
  [neutrinus/osm2clarion](https://github.com/neutrinus/osm2clarion) adds only
  what needs this repository's card patches: chain badges and fuel stations
  on the map (`skins/green-grid/chain-badges/`, `tools/landmark_kinds.py`), and
  the Polish names for the Italian slot. The card works in a car (2026-12-21).
  The same tools also update a country on a 2014 or 2017 QY8 card
  (`format = "x08-03"`); what was tried is in
  [Does any of this work on a facelift Leaf?](#does-any-of-this-work-on-a-facelift-leaf).
  The generator that lived here was removed on 2026-11-25.
- **Emulator**: [neutrinus/leaf-hu-emulator](https://github.com/neutrinus/leaf-hu-emulator)
  (machine `clarion-qy7`) boots a card image with a unit flash, takes
  screenshots, taps the screen and records the voice. How to run a card:
  [docs/emulator/README.md](docs/emulator/README.md). An anonymous unit flash
  image built from firmware defaults: `tools/unitflash_anon.py`,
  `firmware/unit-flash/`.
- **Reverse engineering of the unit**: card format, firmware, hardware,
  SD lock (PIN), region checks. Start at the
  [research overview](docs/README.md) (verified findings, analysis tools,
  full documentation index), [docs/format/](docs/format/),
  [docs/firmware/](docs/firmware/), [docs/hardware/](docs/hardware/), and the
  [claims ledger](docs/research/claims.md) for what is fact and what is a
  hypothesis. Every experiment is in
  [docs/experiments/](docs/experiments/README.md).
- **Contributing**: [AGENTS.md](AGENTS.md) (working rules and where each
  kind of work lives); [TODO.md](TODO.md) keeps open questions and task
  history.

## Does any of this work on a facelift Leaf?

Further QY8 work continues in the fork
[drrcastro/OSM2Leaf](https://github.com/drrcastro/OSM2Leaf); this section is
what was checked here.

The facelift car (AZE0, 2013-2017) carries a Clarion **QY8** unit with a 2014
or 2017 European map card (`GEURX-...`), not the QY7 of 2011-2012. Checked on
2026-12-22 in the emulator with a QY8202NA unit (firmware `G214ELNI.062`) and
its Europe 2014 card (`GEURX-30-100-100`, DATA VERSION `14/11/17/01`):

| | On a QY8 unit |
| --- | --- |
| [1. EU maps on a US Leaf](#1-eu-maps-on-a-us-leaf) | No equivalent here. Every step patches the 2011 kernel of a ZE0 unit: the map code and application name, the consent screen, `DiagnosisCC.dll`, the audio program and the radio control. A US QY8 unit is another firmware and was not looked at. |
| [2. Your own theme](#2-your-own-theme) | Not portable as it stands. The QY8 skin is `ObjSubstance.skn` inside the ROM images in the first 455 MB of the card, not a file on a TFAT16 volume as on the 2011 card (the QY8 card's tail volume is an empty exFAT), so `skin_recolour.py` would have to unpack and repack a ROM file first. The opening animation is a plain file on the card (`/OPNG/MKR_OPNG/02/OIXXXVNI.004`) and looks easy to replace. |
| [3. Polish instead of Italian](#3-polish-instead-of-italian) | Not needed. Polish is a factory language: Settings > Language lists `Polski`, the menus then read "Wybierz jezyk" with their own letters, and the card carries `SPEECH/PL` with the Polish guidance voice. |
| [OSM maps](#other-things-in-this-repository) | Works. See below. |

**OSM maps on a QY8 card.** osm2clarion reads these cards (`tools/cardinfo.py`,
`build.py init`) and updates a country on them in area mode, with `format =
"x08-03"` in the profile. A test on 2026-12-22 took the Poland profile, switched
the format and rebuilt one tile (`B48R058R`, Lower Silesia) from an OSM extract
on the stock Europe 2014 card: 106,600 ways, levels 1 to 5, turn restrictions,
ramps and road labels, then `drive_check` and `card_check` pass. The card boots
in the emulator and draws Wroclaw with its street names, Polish letters
included, because a QY8 card is UTF-8 and needs none of the font-slot work the
QY7 card does.

What is not there yet:

- `card_verify.py` fails on `mmain`: two bytes of the `MMAIN001.DAT` header sums
  are not rewritten for a QY8 card (3,161 `HOUSE001` files it does not count).
  The unit boots and draws the map anyway.
- POI search is not rebuilt on QY8; the card keeps its own.
- osm2clarion itself calls a country update on QY8 untested, and so is this:
  nothing of it has been in a car.

## Community sources

- LeafSDTools: <https://github.com/developerfromjokela/leafsdtools>
  ([wiki: updating map data](https://github.com/developerfromjokela/leafsdtools/wiki/Updating-Map-Data)),
  LeafSDTools Companion: <https://github.com/developerfromjokela/leafsdtools_companion>
- Map image mirror: <https://files.viaaq.eu/sd-images/>
- More: [docs/research/sources.md](docs/research/sources.md)

## Data handling and licensing

- **Code:** GPL-3.0-or-later, see [`LICENSE`](LICENSE). The drawings in
  `skins/` are this project's own (GPL-3.0-or-later; icon shapes from
  Bootstrap Icons, MIT).
- **OSM-derived data:** ODbL-1.0, © OpenStreetMap contributors.
- **Vendor data:** no Nissan/Clarion/Hitachi image, file, picture, text or
  recording is in this repository. Every tool reads them from your own card
  at run time. Do not redistribute proprietary map data, and never publish
  your unit's dumps or PIN.
- Reverse engineering here is done for interoperability. See
  [`docs/legal.md`](docs/legal.md).
