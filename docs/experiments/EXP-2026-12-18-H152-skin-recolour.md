# EXP-2026-12-18-H152: a recoloured player skin drawn by the unit software in the emulator

- **Status:** done
- **Date:** 2026-12-18
- **Sample:** `substance.skn` of the EU 2011 card
  (`LEAF_2011-2012_QSD-309-101_navi158_eu.img`, card SHA-256 `105e2032…76307`),
  8,724,512 B, SHA-256
  `69e101c68796d6e35f1cc507dc0d1c8f22ff77d5b7bb6d67ee3d838578d58621`. The
  recoloured file has SHA-256
  `30e143859a01be1f2b12d26c2fd5494df3dfd18d972c915652f33fe9678b4661` with the
  interpreter below (the bytes depend on the zlib build; the pixels do not).
- **Tools:** `python3 3.13.18`; `python3 tools/zlibinfo.py` prints `zlib 1.3,
  runtime 1.3 (stock, not the pinned reference 1.3.1)`, no byte-identical
  recompression is claimed; `tools/skin_recolour.py` (new),
  `tools/skn_info.py`; fork `neutrinus/leaf-hu-emulator` (`qemu-clarion`,
  machine `clarion-qy7`) with the owner's unit flash.
- **Claims:** none new (the format facts are in `docs/format/skins.md`)
- **Supersedes:** none
- **Superseded by:** none

## Question

Does the unit software draw a `substance.skn` whose images were all changed
and whose section 3 was packed again, and how does the object tree name an
image?

## Hypothesis

The object tree names each image by the file offset of its length word, so a
skin whose images changed size loads when those words are rewritten.
**Falsifier:** the emulator shows the factory colours, stops at the skin load
(`Only SKN file format is supported`), or draws broken images.

## Inputs

| Item | Value |
| --- | --- |
| Image / file | whole-Poland card built on the EU 2011 image (EXP H150), patched with `card_mapcode.py`, `ze0_consent.py`, `audio_transplant.py` |
| SHA-256 | skin file as above |
| Offset(s) / VA(s) | TFAT16 volume at card offset `0x1C8400400`; object tree `0x30..0x3f3058`; section 3 at `0x3f4000`; section 4 at `0x851ffc` |
| Repo tool | `tools/skin_recolour.py` |

## Method

1. **Sample and hash.** As above.
2. **Commands.**

   ```bash
   python3 tools/skin_recolour.py --selftest
   python3 tools/skin_recolour.py CARD.img --save-skn factory.skn --perm rbg --write
   python3 tools/skn_info.py tfat CARD.img
   ```

   then the card is booted in `qemu-clarion` and the MENU, Destination and
   Charging Station screens are captured over QMP.
3. **Controls.** *Positive*: the same card before the change shows the blue
   factory skin on the same screens (EXP H150, 2026-12-17). *Negative*: the
   self-test refuses an asset that no record names and a skin whose images do
   not fit section 3; a first card with only 1,698 of 3,004 PNG changed showed
   exactly those parts changed (BACK button, accents) and the rest blue.
4. **Scope.** One skin file (EU 2011), one transform (channel order `rbg`),
   three screens plus the map. Not covered: text colours (not images), a file
   that grows past its 267 clusters, slots `002`..`004`, the car.
5. **Falsifier.** As in the hypothesis.

## Observations

- Image records. Of 36,849 records in the object tree, 3,120 are 28 bytes
  long with a zero word at `+20`; the word at `+24` is the file offset of one
  asset's length word, and every one of the 3,120 assets of section 3 is named
  by exactly one such record (3,104 of record type 0, 16 of type 128). Other
  words in the tree that equal an asset offset (457) sit unaligned inside
  large records and are coincidences. Fields: `+8` u16, u8 format, u8 0;
  `+12` u16 width, u16 height (equal to the PNG's own size on the 3,004 PNG).
- Formats. `0x20` PNG (3,004); `0x37` a zlib stream of width x height
  little-endian RGB565 pixels (109; the first is the 800 x 480 background);
  `0x07`/`0x17` raw (7, left alone).
- Sizes. The factory PNG streams are zlib level 9: packing the same filtered
  bytes again gives 3,992,479 B against 3,992,670 B. A channel permutation of
  the filtered bytes gives 3,989,688 B. With the 13 `iCCP`, 13 `pHYs`, 13
  `cHRM` and 3 `tEXt` chunks dropped, the recoloured section 3 uses 4,437,856
  of 4,579,316 B, so the file keeps its length and its cluster chain.
- Emulator. `AUI SKN: Load Time = 302 ms, Skins = 36905` as with the factory
  file. MENU, Destination, the charging station list and the map buttons are
  green where they were blue, the selected row is pink where it was orange,
  icons have their channels swapped; no broken image. Text colours (title,
  `UNITED KINGDOM`, the greyed `History`) did not change.

## Interpretation

The hypothesis holds at L4: the skin runtime takes a repacked skin, and an
image is named by offset, so images may change size as long as section 3 does
not grow. Text colours live in the object tree and are a separate decode. A
skin larger than the file needs the TFAT chain extended (both FAT copies and
the directory entry) and the section-4 tag and trailer moved; not tried.
Skin slots `002`..`004` and who calls `CApi_SetSkinID` remain open.
