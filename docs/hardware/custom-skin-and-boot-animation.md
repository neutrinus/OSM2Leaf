# Own skin and boot animation on the card

How to give the 2011 unit (Clarion QY7, EU or US card) a new look: the
player skin (backgrounds, buttons, icons) and the opening animation shown
while it starts. Both live on the SD card; nothing in the unit is changed.
Tested in the emulator (EXP-2026-12-18-H152, EXP-2026-12-18-H153), not yet in
a car.

What can be changed and what cannot:

| Part | Where | Changeable |
| --- | --- | --- |
| Menu pictures: background, buttons, icons | `\SystemSD2\SkinChange\001\substance.skn` (TFAT volume at card offset `0x1C8400400`) | yes, `tools/skin_recolour.py` |
| Opening animation | raw slot at card offset `0x5c00000` (the FAT file `OPNG/.../OIXXEVNI.001` is a copy the unit does not read) | yes, `tools/opng.py card` |
| Text colours and fonts | object tree of the skin, not pictures | not yet |
| Key beeps | made by the audio microcontroller, no sample on the card | no |
| Guidance voice | vendor archives, codec unknown | no |
| Map POI icons (parking, food, EV plug ...) | raw RGB555 records in `Navi.exe` (CE image A) | colours, `tools/navi_icons.py` |
| Car position arrow, lane arrows | PNG in CE image A | colours, `tools/rom_png.py` |

Work on a **copy** of your card image (`dd` it off the card, see
[`eu-card-on-us-unit.md`](eu-card-on-us-unit.md)), keep the factory parts as
shown below, try the result in the emulator
([`../emulator/README.md`](../emulator/README.md)), then write the image back
to the card and lock it with the unit's PIN (step 8 of that page).

## 1. Skin

### Ready-made: green grid

`skins/green-grid/` holds 382 drawn pictures and `texts.tsv` (see its
README). `--replace skins/green-grid` writes both: the pictures and the
texts (the Energy Information axis in kWh/100 km, below).

```bash
python3 tools/skin_recolour.py CARD.img --save-skn factory.skn     # keep the factory skin first
python3 tools/skin_recolour.py CARD.img --from-skn factory.skn --perm green \
    --replace skins/green-grid --write
```

`--perm green` turns every remaining blue picture green and keeps orange;
`--perm rgb` keeps the factory colours; `--perm rbg` (or any order of r, g,
b) swaps channels.

### Ready-made: twenty more themes

`tools/theme_make.py` draws twenty themes (gallery with previews:
[`skins/themes/README.md`](../../skins/themes/README.md)). One command writes
a theme's skin and its boot animation:

```bash
python3 tools/theme_make.py list
python3 tools/theme_make.py apply sunset CARD.img --factory-skn factory.skn --factory-anim factory-anim.001
```

`--factory-skn` is read if the file exists and saved from the card if not;
`--factory-anim` likewise for the boot animation; `--no-boot` leaves the
animation alone. A theme is made of three things:

- the pictures of `skins/green-grid/` redrawn (`theme_make.py build NAME -o
  DIR` writes them and the 35 boot frames into a folder): buttons, list rows,
  pop-up boxes and scroll buttons in the theme's shape and colours, icons and
  gauges in its colours, its own background (dithered to the 5 bits per
  colour the unit stores) and title/help bars;
- a tint for every other factory picture: `skin_recolour.py --tint
  RRGGBB,RRGGBB` turns the factory blue into the first colour and the factory
  orange into the second (greys stay; shades stay smooth, so the pictures
  pack to about their old size);
- the boot animation, drawn with flat colours so that it stays under the
  unit's limit (the tool reduces the colours further if a theme needs it).

To make your own theme, copy one `Theme(...)` entry and its two drawing
functions in `tools/theme_defs.py`, and look at it without a card with
`theme_make.py sheet NAME -o x.png` and `theme_make.py frames NAME -o y.png`.
Needs Pillow 10.1 or newer and numpy. Emulator only so far (EXP H162).

### Your own pictures

1. List the pictures and their sizes:
   `python3 tools/skin_recolour.py CARD.img --list > images.txt`
   (number, width x height, format, size). Format `0x20` is PNG, `0x37` is an
   ARGB1555 picture (the 800 x 480 background is number 381 on the EU 2011
   card); the tool converts your PNG to it (5 bits per colour; a pixel with
   alpha below 128 becomes transparent where the factory picture has
   transparency).
2. Find what a screen uses: `docs/format/skins.md` lists the MENU, list,
   BACK and background numbers; a button is three pictures in a row (left,
   middle that is stretched, right), one triple per state (normal, pressed,
   selected, disabled).
3. Draw `NNNN.png` files of exactly the listed width and height (8-bit RGB or
   RGBA, not interlaced) into a folder; transparency is kept. A format `0x20`
   picture must go onto the card as RGBA: the firmware reads an RGB PNG as if
   it had an alpha channel and never fills it, so the head unit shows random
   coloured dots and pieces of earlier screens through it (the emulator shows
   it black). The tool turns an RGB PNG into an opaque RGBA one by itself
   (`made RGBA: N ...`).
4. Put them in: `python3 tools/skin_recolour.py CARD.img --from-skn
   factory.skn --perm rgb --replace MYFOLDER --write`. A picture of the wrong
   size, or a number that does not exist, stops the tool before anything is
   written.

Limit: the new pictures must fit the room the factory file has (the tool
prints `section 3 uses X of Y bytes`; Y is 4,579,316 B on the EU 2011 card).

### Texts in your skin (`texts.tsv`)

The menu texts are in the same file (`docs/format/skins.md`, "Menu
texts"). Put a `texts.tsv` next to your pictures and `--replace MYFOLDER`
writes it too (`--texts FILE` names another file, `--no-texts` skips it).
Rows are `chunk<TAB>string<TAB>text<TAB>blocks`; `blocks` is `all` or slot
names like `en,it` (the default is the Italian slot, where the Polish menus
live). Show what a string holds now with
`python3 tools/aui_translate.py show factory.skn CHUNK STRING N --slot en`.
Each chunk keeps its size: a longer text has to fit in what the chunk's
other texts give up, and the tool refuses a chunk that would grow.

### Energy Information in kWh/100 km

The factory Energy Information screen (Zero Emission menu > Energy
Information, buttons Energy Economy and History) labels its bars `0 / 0.1 /
0.2 / 0.3 kWh/km` (`0 / 0.25 / 0.5 kWh/miles` with a mile language). The
labels are texts of chunk 1, the same in all seven language blocks:

| Chunk/string | Factory | kWh/100 km |
| --- | --- | --- |
| 1/55 | `kWh/km` | `kWh/100km` |
| 1/78, 1/79, 1/80 | `0.1`, `0.2`, `0.3` | `10`, `20`, `30` |
| 1/77 | `kWh/miles` | `kWh/100mi` |
| 1/81, 1/82 | `0.25`, `0.5` | `25`, `50` |

Copy these seven rows (with `all`) from `skins/green-grid/texts.tsv` into
your own `texts.tsv`. The bars need no change: `DriveComputerCC.dll` draws
them with full scale 0.3 kWh/km (0.5 kWh/mile), which is the top label
either way. The factory chunk 1 has no free byte, so the unit has no space
(`kWh/100km` is exactly as long as what it replaces, because `0.25` to `25`
gives back 4 bytes); with the Polish set applied there is room for a space.
The drive computer's number formatter (`tools/econ_unit.py`) is a separate,
optional ROM patch: these screens do not call it (EXP H161).

### Back to factory

```bash
python3 tools/skin_recolour.py CARD.img --from-skn factory.skn --perm rgb --write
```

## 2. Boot animation

The animation is 35 pictures of 800 x 480 shown for 400 ms, 33 x 70 ms and
2,290 ms (5 s in all).

Ready-made: the green grid skin comes with a boot log animation,
`skins/green-grid/boot/OIXXEVNI.001` (frames in `skins/green-grid/boot/frames/`):

```bash
python3 tools/opng.py card CARD.img --save factory-anim.001      # keep the factory animation
python3 tools/opng.py card CARD.img --write skins/green-grid/boot/OIXXEVNI.001
```

Own pictures:

```bash
python3 tools/opng.py card CARD.img --save factory-anim.001      # keep the factory animation
python3 tools/opng.py frames factory-anim.001 -o frames/          # f00.png .. f34.png, to look at or edit
# draw your own f00.png .. f34.png (800 x 480) into myframes/
python3 tools/opng.py build --like factory-anim.001 --frames myframes/ -o mine.001
python3 tools/opng.py card CARD.img --write mine.001
```

`build --durations 400,70,...` sets other times (one per picture); only the
factory count and times were tested.

Size: the unit loads at most 4,197,888 B. The pictures are run-length coded,
so flat colours are cheap and smooth gradients or anti-aliased text are not:
the factory logo animation is 1.6 MB, a 35-frame boot log in six flat colours
is 2.3 MB, the same with anti-aliased text 2.9 MB. A single pixel loses its
lowest green bit (the format uses it as a flag); runs keep it.

Back to factory: `python3 tools/opng.py card CARD.img --write factory-anim.001`.

## 3. Map icons and arrows (green theme)

The POI icons on the map and the car / lane arrows are not in the skin: they
sit in the firmware image A on the card (stored twice, each copy with a
checksum). The two tools change their colours in place, write both copies
and fix both checksums; nothing moves (EXP-2026-12-18-H154).

```bash
python3 tools/rom_png.py CARD.img green --write      # car arrow (2D and 3D view) red -> green, lane arrows white -> green
python3 tools/navi_icons.py CARD.img green --write   # map POI glyphs grey -> green, blue icons -> green
python3 tools/navi_icons.py CARD.img replace skins/green-grid/map-icons --write   # then: own Bootstrap POI icons
```

Both are safe to run twice. Keep a copy of the card image from before: the
only way back is that copy (or `dd` of the two image-A regions,
`0x200000` and `0x2000000`, from it).

## 4. Check before the car

- Emulator: the skin loads with `AUI SKN: Load Time = … Skins = 36905` in the
  debug log; the animation shows before `Please wait...`.
- The image still passes the usual card checks; the skin and the animation do
  not touch the map files.
