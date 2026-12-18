# Green grid skin (ZE0 player skin, slot 001)

382 replacement images for `\SystemSD2\SkinChange\001\substance.skn` of the
EU 2011 card (factory file SHA-256 `69e101c6…8621`): the 800 x 480 background
(a green perspective grid with a `READY.` prompt and a small
`PASSENGER SEAT EJECTOR: ARMED` caption), cut-corner buttons for the
MENU screen and the list screens, single-colour MENU icons, scroll buttons,
the BACK button, the title line and the charging-station list icons. A file
`NNNN.png` replaces image number `NNNN` (`skin_recolour.py --list`).

```bash
python3 tools/skin_recolour.py CARD.img --save-skn factory.skn      # keep the factory skin
python3 tools/skin_recolour.py CARD.img --from-skn factory.skn --perm green --replace skins/green-grid --write
```

`--perm green` turns the remaining blue factory images green and keeps
orange (selected rows, the country name) orange. Text colours are
not images and stay as they are. Tested in the emulator only (EXP H152). The boot animation is separate:
`tools/opng.py` (EXP H153).

The drawings are this project's own (GPL-3.0-or-later). The icon shapes are
from Bootstrap Icons 1.13.2 (MIT, https://icons.getbootstrap.com). No factory
image is in this folder: sizes and image numbers are the only things taken
from the factory file.
