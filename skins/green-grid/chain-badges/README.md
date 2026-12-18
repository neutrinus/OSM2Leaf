# Chain badges for BICON001

Fourteen 32 x 32 badges for Polish chains (EXP H158): Orlen, BP, Shell, Max Burgers,
McDonald's, Burger King, Lidl, Biedronka, Żabka, Dino, Kaufland, IKEA, GreenWay, InPost.
Each one is this project's own drawing (GPL-3.0-or-later): a tile in the chain's colours
with its name in plain letters, or a small picture (a frog, a ladybird). No chain logo is
copied. `src/make.py OUTDIR` draws them again (needs Pillow); pictures are saved as
32-colour palette PNGs so they fit a factory icon's room.

```bash
python3 tools/bicon_badges.py show BICON001.DAT
python3 tools/bicon_badges.py write BICON001.DAT OUT.DAT 2=skins/green-grid/chain-badges/orlen.png ...
python3 tools/imgpatch.py --image CARD.img --file BICON001/BICON001.DAT --from OUT.DAT
```

Where the unit shows BICON icons (emulator, 2026-12-18): on the map for the five
"Landmark Icons" kinds (charging station, restaurant, service area, hotel, hospital) and in
the map preview of a POI list. Fuel stations and shops are not among those kinds. Which
slot a POI gets is chosen by its brand code through a table in the firmware, so a slot
only shows a badge for POIs written with that slot's brand code (open, EXP H158).
