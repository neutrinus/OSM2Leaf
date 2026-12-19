# EXP-2026-12-19-H160: replacing the last 2011 elements of the Poland card

Date: 2026-12-19. Requested by the repository owner ("handle points 1-4": 2011 labels on
levels 3-5, the level-6 background, the municipality list in address search, the country
border and unknown background classes).

## Method

1. Sample: osm2clarion fork branch `map-icons` (commits f03dd3b, 2622f60) on the whole-Poland
   area card (EU 2011 base); `bg_osm.py apply` on `LEV3456R.roads.DAT` with all themes
   (17 min, 2 jobs), `icode_rename.py` on the card, `imgpatch.py --allow-resize`, then
   `drstr_refresh.py MAPAL001:LEV3456R.DAT`.
2. Emulator: leaf-hu-emulator, anon flash, start in Wrocław, drive al. Armii Krajowej,
   north-up, zoom out 1/16 mi to 320 mi; Destination > New Address > POLAND > City keyboard
   (STARG, CZYZ, List).
3. Falsifier per point: an old label / old shape / old name still drawn inside Poland.

## Observations

- Unknown background classes 0x1c, 0x28, 0x29 occur only outside Poland (checked
  2026-12-09); nothing to replace.
- Levels 3-5: 3,193 card labels inside the boundary became unreferenced road labels of the
  same length (road labels are addressed by word offset, so nothing may move); 974 OSM
  names and 796 town points added; 98 records got the OSM country outline in place of the
  card's 0x07 line near it.
- Level 6 is one record for the whole card (box lon -20..68, lat 21.3..80, x stored
  relative to x_base 1024). Inside Poland it holds only land/sea (layer 1), country border
  (layer 11, 0x07), 3 lakes (layer 7) and about 130 river pieces (layer 8); no names.
  Redrawn as lakes >= ~90 km2, rivers >= 200 km and the OSM border; card shapes clear of
  the boundary are kept byte for byte (a first try re-encoded them and lost 47 lakes and
  266 river pieces abroad).
- First emulator runs showed nothing at 80 mi and no zoom-out past it: the larger
  LEV3456R.DAT was read with the old size from DRSTR001.DAT. After `drstr_refresh` the
  run draws every level (1/16 mi .. 320 mi), level 5/6 with OSM rivers and borders in
  Poland.
- OSM regions (admin_level 4) end at the shore while the area relation reaches out to sea,
  so the region outline drew a line along the coast at level 5. Fixed in the extract
  (only edges two units share); takes effect on the next full build.
- Address search: ICODE001.DAT (area tree, 8 language frames) and ICADM021.DAT (the city
  keyboard's copy, rows of the same form, each list sorted) renamed in place. ICADM:
  Stargard, Stargard (gmina), Czyżew, Słupia Konecka and half of Kąkolewnica fit and keep
  the order; Bratian, Ryńsk, Nowiny and Powiat Karkonoski would break the sort and are
  left. The card's files hold the new names (checked by reading the raw clusters), but the
  emulator's city list still shows STARGARD SZCZECINSKI (GMINA) and CZYZEW-OSADA. No file
  on the card holds those strings any more. Source of the old names: open.

## Result

Points 1, 2 and 4: PASSED in the emulator. Point 3: names changed in both files, NOT
visible in the unit's city list; where the keyboard reads them from is unknown (next step:
trace the file reads of the city keyboard).

## Not done in place

Redzikowo (name too long for its field and frame slack), the new municipalities Grabówka
and Szczawa, the city county Wałbrzych, abolished Ostrowice: these need new rows, which
the in-place renamer cannot add.

## Addendum (2026-12-19, 11:20): where the city keyboard reads names

- Emulator run with `-trace sdcard_read_block`, reads mapped to files through the FAT
  chains: opening the City keyboard and typing STARG reads only `POINT021.DAT.cmp`
  (1,163 blocks); ICODE001 is read when the country is picked, ICADM021 not at all.
- POINT021 keeps the card's settlements (category 31) and the ADM frame (area names; keys
  = each name whole and by every later word, rows flagged 0x4000 for a later word, keys cut
  to the shortest that stay apart). Rebuilding keys and rows from the names gives the
  factory frame back byte for byte, so `build_point.py` now renames settlements and ADM
  names by `[addr] renames` and rebuilds the index (fork 59f991a).
- Emulator after the new POINT021 (plus `drstr_refresh` of its plain size): STARG lists
  STARGARD (powiat stargardzki), STARGARD (GMINA), STARGARD GUBINSKI. PASSED.
- The ADM frame has no fixed name fields, so a longer name (Redzikowo) would fit there; the
  area tree (ICODE) still cannot take it.

## Addendum (2026-12-19, 11:50): Redzikowo

- ICODE001.DAT: gmina Słupsk's chain (10 rows, 236 bytes) does not fit in the 174 bytes of
  slack after its frame. The renamer now moves the frames after it down by whole 0x800
  sectors and rewrites their start in the frame table (rows address their frame
  relatively; no other slot points past the table). Poland 2011: 7 of 8 frames moved by
  0x800, file 111,378,432 → 111,392,768 bytes; every frame's tree walks back with the same
  508,617 rows, only names under the renamed rows differ (fork 3793794).
- POINT021: the gmina's ADM name renamed when its county (from ICODE's local-language
  frame through the ladder) is POWIAT SLUPSKI; the city Słupsk keeps its name.
- Card: ICODE001 and POINT021 written, DRSTR plain sizes refreshed. Emulator: the country
  pick reads the moved ICODE without trouble; City keyboard REDZIK lists REDZIKOWO
  (one entry) and selects it. PASSED.

## Addendum (2026-12-19, 16:00): new rows and moved units in the area tree

Owner asked not to drop names to make room ("build the structure so all of them fit"),
and to be able to build such structures for countries with more units.

- Area frame layout (ICODE001 and ICADMnnn, kind 1): lists in depth-first preorder, each
  4-byte aligned; a list's last terminator holds the back-link to the list holding its
  parent row (top list: ffffffff). Some lists carry a nameless 6-halfword entry between
  their rows and the last terminator (rlen 6, nlen 0, roff, cnt, idx = row count) that
  points at a list of its own: UNITED KINGDOM's county list ends with one (the list right
  after WORCESTERSHIRE's subtree). Parsed with those entries, all 8 ICODE and 8 ICADM021
  frames write back byte for byte and no frame has unreferenced bytes left.
- How Navi loads a country's tree at startup (Navi.exe fn 0x3f2168 completion → 0x3f1214
  walker, 0x3f1018/0x3f0e94 request builder): it reads one county subtree per request,
  from the row's list up to the smallest roff of the other rows (and nameless entries)
  that is greater, else to the country's end (next country row, else the frame's `tot`
  from the frame table). The walker copies lists in file order and checks only u16
  sizes; it never follows a list outside what was read. So lists must be in preorder,
  and every pointer (rows and nameless entries) must be rewritten when the tree moves.
- Crash seen before the fix (emulator, gdb on Navi): adding the city county WALBRZYCH
  under WOJ. DOLNOSLASKIE grew every frame; the stale nameless entry still pointed at the
  old offset, so WORCESTERSHIRE's read was 0x150 bytes short and the walker ran into
  stale buffer bytes (access violation at 0x3f11da, size 0xfffd). Gmina-only moves had
  grown the frames less and happened to stay inside the read.
- Tools (fork osm2clarion `map-icons` 7b51b69): `tools/addr/icode_tree.py` (tree model,
  serializer, edit_frames), `icode_moves.py` (append rows, copy subtrees, moves.json
  remap), builds `--icode` for addr/inter/point/ev/frway, profile `[[addr.moves]]`.
  New rows are appended at the end of their parent list (no existing ladder changes).
- Emulator (card with all moves + renames, POINT021 rebuilt on the remap): boots normally
  (Navi starts once, voice ready). City keyboard: GRABOWKA (POWIAT BIALOSTOCKI, WOJ.
  PODLASKIE), ZASCIANKI (GRABOWKA, POWIAT BIALOSTOCKI), SZCZAWA (POWIAT LIMANOWSKI),
  WALBRZYCH (WOJ. DOLNOSLASKIE), OSTROWICE (DRAWSKO POMORSKIE, POWIAT DRAWSKI),
  REDZIKOWO (POWIAT SLUPSKI) and SLUPSK (WOJ. POMORSKIE). PASSED.
- ADDRE021 rebuilt on the new tree (`--icode`; the addr step peaked near 14 GB and needed a
  4 GB swap file in the 16 GB sandbox): 36,566,528 bytes. Streets of moved villages carry
  the new ladders (ZASCIANKI 20/9/3/15/1 under gmina Grabowka, SZCZAWA 20/5/8/12/0, BORNE
  20/15/3/1/13 under Drawsko Pomorskie). Emulator: city ZASCIANKI (GRABOWKA, POWIAT
  BIALOSTOCKI), street AKAC lists AKACJOWA and AKWAMARYNOWA (ZASCIANKI, GRABOWKA); the
  destination preview shows Akacjowa by road 65. PASSED.
- Leftover: one street record (1 address) named SZCZAWA still sits on the old village row
  under Kamienica (20/5/8/2/1); not chased.
