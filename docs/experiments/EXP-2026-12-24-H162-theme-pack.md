# EXP-2026-12-24-H162: twenty ready-made themes with boot animations

- **Status:** done
- **Date:** 2026-12-24
- **Sample:** EU 2011 card `LEAF_2011-2012_QSD-309-101_navi158_eu.img`,
  SHA-256 `105e2032e480e8ba…76307` (8,057,257,984 B); its player skin
  `substance.skn` SHA-256 `69e101c6…8621` (8,724,512 B); its boot animation
  slot, 1,606,224 B, SHA-256 `f07d89b47484a802…7910`
- **Tools:** `tools/theme_make.py`, `tools/theme_defs.py` (new),
  `tools/skin_recolour.py` (`--tint`, new), `tools/opng.py`,
  `tools/card_mapcode.py`, `tools/ze0_consent.py`, `tools/audio_transplant.py`,
  `tools/unitflash_anon.py`; `python3 3.13.18`, Pillow 13.0.0, numpy 2.5.3;
  emulator neutrinus/leaf-hu-emulator `af18b9f` (`qemu-clarion`,
  `clarion-qy7`)
- **Claims:** none new (see Interpretation)
- **Supersedes:** none
- **Superseded by:** none

## Question

Can a set of themes that are not only green and "terminal" (Marek,
2026-12-24: twenty of them, each with its own boot animation, for readers of
the README to pick from) be generated from definitions, fit the factory skin
file and the boot animation limit, and be drawn by the unit software?

## Hypothesis

The 411 pictures of `skins/green-grid/` name every picture a theme has to
replace; redrawing them from a palette and a button shape, and tinting the
other factory pictures with a map that keeps shades smooth, stays inside the
room of section 3 (4,579,316 B; the factory file uses 4,555,436). Boot frames
with flat colours stay under 4,197,888 B. Falsifier: a theme that does not
fit, a skin the unit does not load, a screen with missing or garbled
pictures, or an animation that does not play.

## Inputs

| Item | Value |
| --- | --- |
| Skin section 3 room | 4,579,316 B (EU 2011) |
| Boot animation limit | 4,197,888 B, 35 frames, 400 + 33 x 70 + 2,290 ms |
| Masters | the 411 pictures of `skins/green-grid/` (own drawings) |
| Themes | 20 entries of `tools/theme_defs.py` |

## Method

1. **Sample and hash.** As above.
2. **Commands.**

   ```bash
   cp eu.img card.img
   python3 tools/unitflash_anon.py build -o nor.bin
   python3 -c "d=bytearray(open('nor.bin','rb').read()); d[0x400000:0x460000]=b'\xff'*0x60000; open('nor.bin','wb').write(d)"
   python3 tools/ze0_consent.py patch card.img --in-place
   python3 tools/card_mapcode.py set --image card.img --from-nk1 nor.bin --in-place
   python3 tools/audio_transplant.py apply card.img us_card_head.img --in-place
   # one boot with a writable flash copy fills the erased settings area; later boots are read-only
   qemu-clarion --headless --no-network nor.bin card.img -M clarion-qy7
   # per theme (NAME = aurora, sunset, ... see `theme_make.py list`):
   python3 tools/theme_make.py apply NAME card.img --factory-skn factory.skn
   qemu-clarion --read-only --headless --no-network nor.bin card.img \
     -M clarion-qy7,gps=on,gps-status=32,gps-lat=51.5074,gps-lon=-0.1278,gps-course=90,gps-rollover=off \
     -rtc base=2026-11-03T12:00:00,clock=vm -qmp unix:hu.sock,server=on,wait=off
   # after the map shows: key n (MENU), screenshot; key z (Zero Emission), screenshot;
   # key n, tap 676 200 (Settings), tap 570 384 (Other), tap 390 240 (Language),
   # tap 520 124 (the language field), screenshot
   # boot animation: a second boot, a screenshot every 1.4 s for 45 s, then
   python3 tools/theme_make.py match NAME s00.png s01.png s02.png s03.png s04.png s05.png s06.png s07.png
   python3 tools/theme_make.py --selftest
   python3 tools/skin_recolour.py --selftest
   ```

3. **Controls.** Positive: the factory card (same patches, factory skin)
   boots to the same map on the same flash; `theme_make.py match NAME` finds
   the theme's frames, in rising order, in the screenshots of its own boot.
   Negative: `theme_make.py match aurora` on a MENU screenshot and `match
   sunset` on an Aurora boot screenshot both answer `no boot frame`;
   `skin_recolour.py` refuses a skin whose pictures do not fit (its
   self-test).
4. **Scope.** EU 2011 card on the anonymous US unit flash, English (mile),
   emulator only. Screens looked at for all 20 themes: map, MENU, Zero
   Emission menu, Destination, Settings > Other > Language list. Not looked
   at: keyboards, pop-up boxes, Energy Information gauges, the audio
   screens, a US 2011 card, a car.
5. **Falsifier.** As in the hypothesis.

## Observations

- Without the erased settings area (`0x400000`–`0x45FFFF`) in the anonymous
  flash the EU card reaches the map but takes neither keys nor touch; with
  it, and with `--read-only`, the unit restarts once after the first map
  (most likely because it cannot store its new settings). One boot with a writable flash copy
  removes the restart (152 s from start to the last screenshot per theme).
- Every theme: `AUI SKN: … Skins = 36905` once, map state
  `MAP_MAPOPERATION_NORMAL_MAP`, the four screens drawn with the theme's
  pictures. Previews: `skins/themes/NAME/`.
- Sizes and boot check (frames seen = different boot frames among about 30
  screenshots of the first 45 s; `f34` is the last frame):

| Theme | Skin section 3 used (of 4,579,316) | Boot animation file (B) | Boot frames seen |
| --- | --- | --- | --- |
| `aurora` | 4,393,368 | 1,475,228 | 11, last f34 |
| `sunset` | 4,487,780 | 473,952 | 7, last f34 |
| `ocean` | 4,411,796 | 668,196 | 12, last f34 |
| `forest` | 4,315,380 | 1,460,396 | 11, last f34 |
| `desert` | 4,303,736 | 760,332 | 7, last f34 |
| `sakura` | 4,416,200 | 859,012 | 12, last f34 |
| `deco` | 4,504,024 | 2,798,960 | 10, last f34 |
| `carbon` | 4,490,104 | 978,544 | 10, last f34 |
| `alpine` | 4,220,736 | 1,463,508 | 11, last f34 |
| `cosmos` | 4,498,184 | 1,202,904 | 11, last f34 |
| `blueprint` | 4,072,956 | 2,707,056 | 10, last f34 |
| `pixel` | 4,285,284 | 1,471,992 | 12, last f34 |
| `walnut` | 4,527,876 | 2,165,884 | 11, last f34 |
| `vinyl` | 4,518,424 | 2,729,152 | 12, last f34 |
| `neon` | 4,262,308 | 1,713,468 | 11, last f34 |
| `frost` | 4,243,428 | 1,210,300 | 12, last f34 |
| `botanic` | 4,320,128 | 1,398,884 | 10, last f34 |
| `atlas` | 4,420,612 | 2,502,596 | 12, last f34 |
| `electric` | 4,297,524 | 1,195,460 | 11, last f34 |
| `confetti` | 4,482,012 | 1,503,928 | 12, last f34 |

- All 20 animations kept 8 bits per colour (no colour reduction was needed).
  A first Aurora animation with translucent ribbons came to 3.8 MB only
  after the tool cut it to 4 bits per colour, and looked banded in the
  emulator; it was redrawn with opaque bands (1.5 MB).
- The background is stored as ARGB1555: a smooth gradient showed bands and
  blotches on the Language screen until the generator dithered it to 5 bits
  per colour (ordered 4 x 4); the dithered background costs about 31 kB
  more in section 3.
- A button the unit shows as not available (frame dimmer than normal) has a
  fixed dark blue label: on the dark fill it could not be read (`History`,
  `Bluetooth`), so the themes give that state a lighter fill.

## Interpretation

- **OBSERVED (L4):** the unit software loads and draws all 20 generated
  skins and plays all 20 boot animations to their last frame.
- **OBSERVED:** `--tint` (white share plus the two neighbouring pure hues,
  each hue given a new colour) keeps the 2,594 tinted factory PNG near their
  old size: with 411 pictures replaced, section 3 uses 4.07–4.53 MB.
- **HYPOTHESIS:** the themes behave the same in a car as the green grid
  theme does (same picture numbers, all PNG are RGBA); not tested.
- No new claim: picture formats and the animation coding are C-rows of H152
  and H153.

## Conclusion

Twenty themes are ready to pick from (`skins/themes/README.md`), written
with one command. Emulator only.

## Follow-up

- A car test of one theme.
- Screens not looked at (keyboards, pop-up boxes, gauges).
- US 2011 card: `theme_make.py` was not run on it.
