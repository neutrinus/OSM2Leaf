# DRIVE2 note "Clarion QY-7204+, digging deep" (LKA1) — full content and what it means for us

> **Source.** DRIVE2 logbook entry «Штатная магнитола Clarion QY-7204+.
> Копаем в глубину.» by **LKA1** (Nissan Leaf 1G 2011, Kurgan), first
> published **2024-05-19**, title says *updated 2026-05-02*, with dated
> additions 2025-08-08, 2025-10-26 and 2026-05-29. The author says most of the
> digging was done by people on 4PDA and by "a colleague from Finland" (the
> LeafSDTools author). Read from a PDF print of the page that Marek uploaded on
> **2026-12-05**; the post's own URL is not in the print. Its continuation is
> <https://www.drive2.ru/l/677686466754652762/>. Screenshots of the post
> (block diagram, NAND mapping pictures, BinMody, SUM4XB) are not reproduced:
> only their captions are in the print.
>
> **Status.** Everything below is **community report (HEARSAY)** unless the
> "Us" column says otherwise. Task **M1.62**, experiment
> [`EXP-2026-12-05-M1.62-drive2-qy72xx-check`](../experiments/EXP-2026-12-05-M1.62-drive2-qy72xx-check.md),
> claims C-10370–C-10379. The checks that could be run on our own bytes are
> in `tools/clarion_sums.py`.

Legend for the "Us" column: **confirmed** = the repo already has this as a
verified claim; **verified now** = checked on our bytes in M1.62; **consistent**
= agrees with repo facts but not separately tested; **new** = not in the repo
before; **differs** = disagrees with, or refines, a repo fact.

## 1. Models, OS, two kinds of RAM image

| Note says | Us |
| --- | --- |
| Market is in the model number: **QY-72x0 USA, QY-72x1 Europe, QY-72x4 Japan**. The block diagram shown is a US QY-7200; JP has DTV (digital TV) and no XM, US has XM. | consistent: Marek's unit is `QY7200ND` (PROD `+0x040`, [`unit-flash.md`](../hardware/unit-flash.md)), a US unit. The x0/x1/x4 rule is new. |
| Windows CE **5.0**; the ZE1 head unit is also WinCE. | confirmed (firmware docs, `cerom.py`). |
| CE boots from RAM images (`.nb0`), not files. The working firmware is "multi-XIP": a small RAM image in the loader (NAND) plus a big one on the card. The small image **on the card** is the updater (module names contain `*update*`), entered by grounding the test bit on the back or via Service menu → Software update. By default the unit boots the small image in NAND. | confirmed: NK1 `X110NBNI.147` in unit flash + image A on the card; image B `UP10XXXX.500` is the update kernel (C-526, C-707, [`unit-flash.md`](../hardware/unit-flash.md)). |

## 2. Getting the images

- The **HaNavi** updater writes a backup of the NAND (loaders and NK1) at its
  first boot, when it creates the `.dat` licence file. Since 2026-05-29
  LeafSDTools can make the backup too, and write it back.
- Writing **someone else's backup** changes the navigation version of the
  unit: the author moved a test unit from navi 186 to navi 214 this way.
  Simpler: patch the navi version on the card at **`0x0020001F`** to the
  unit's version; "does not work with every navi". — **confirmed** (C-073,
  C-076; the card_mapcode/NK2-name work of M8.C1r/M1.57 is the same lever).
- The **PROD section (serial + PIN) cannot be changed that way**. A method was
  found; now one card works in both of the author's units without unlocking or
  changing the PIN. The PIN can be read in the backup without the debug port.
  — **consistent** with M2.25 (PIN bytes in PROD `+0x060` and `+0x100`) and
  with LeafSDTools Write NAND (M6.26: `ALL OS` skips PROD).
- The NAND stores the **phone book from `0x640B90`** (the author found his own
  contacts there). — **consistent/new**: `0x640B90` is inside VFlash
  (`0x500000`–`0x7DFFFF`), where M6.19 saw names and phone numbers; the start
  address is new. Personal data: never commit it.
- Tools (Windows GUI, in the author's "Tools" folder): **Sorcery2.exe**
  ("decompile dump" → `NB00.nb0`…`NB0X.nb0` next to the image), **BinMody.exe**
  (Extract all; Files tab: *Replace file (in-place!)* or *Add File*). Files
  with attribute **C** are compressed and must be re-compressed on replace;
  **`wince.nls` must not be compressed**. Our equivalents: `tools/cerom.py`,
  `tools/nk_decomp.py`, `tools/audio_transplant.py`.

## 3. Card layout (Japanese card `ze0_2011_japan.img`; EU differs a little)

| Card offset | Note says | Us |
| --- | --- | --- |
| `0x00200000` | **NB00**, working RAM image, `ECEC`, 0x200 header, first DWORD = length (~26 MB). The final system that loads after NB04. | confirmed: image A, card header + `SUM4` at `+0x30` (C-060, C-160). |
| `0x02000000` | **NB01**, copy of NB00 | confirmed (A2). |
| `0x03E00000` | **NB02**, small `ECEC` image (~7 MB), updater | confirmed: image B `UP10XXXX.500`. |
| `0x04800000` | **NB03**, copy of NB02 | confirmed (B2). |
| — | (not mentioned) | image C `PM10XXNI.021`, test mode, at `0x05200000`. |
| `0x05C00000` | boot animation, signature `BASS` (format unknown to the author; maybe "Bionic Bass Boot Animation") | confirmed: `BASSB` at `0x5C00000` on EU 2011 (M1.62 O3). Format still unknown. |
| `0x06000000` | map versions | confirmed: copy of `HDD_INFO.TXT` (C-074). |
| first ~100 MB | firmware "and something else" | confirmed (firmware in the first ~100 MB). |

In the **loader** (NAND) the working image **NB04 is at `0x40000`** with the
same checksums as the small card image. — **confirmed**: NK1 at flash
`0x040000`.

## 4. Checksums

The note describes three sums. All three now verify on our bytes
(`tools/clarion_sums.py`, M1.62):

1. **Card-header SUM4** (big image NB00). After the `SUM4` tag in the 0x200
   header: plain sum of DWORDs of everything after the header. First DWORD =
   length after the header. Example (JP): start `0x200000`, length
   `0x19558DC`, data from `0x200200`, end `0x1B55ADC`. — **confirmed** (C-160);
   verified again on EU and US 2011 (A and A2).
2. **Byte sum at image `+0x30`** (card `0x230`; "SUM2" in LeafSDTools). JP
   small image: `AB D1 2C 89 6D 00` = sum `0xD1AB`, length `0x6D892C`; US:
   `AA 12 A4 18 6E 00`. Low WORD of the byte sum of the image with these two
   bytes zero, little-endian. `sumALL.exe 04800000.bin 200` prints
   `BYTE sum =2441D1AB`. — **confirmed** ([`unit-flash.md`](../hardware/unit-flash.md),
   7/7); verified again on B, B2, C of EU and US 2011 and NK1. US length
   `0x6E18A4` matches our US image B exactly.
3. **Image-internal SUM4** (NB04 in the loader; also QY-8xxx). In NB04 the
   byte sum is at `+0x30` (`B6 81`), then `SUM4`. Found by brute force: the
   word sum skips the **6 bytes at `+0x30`** (byte sum + length). Order of
   work: `SUM4XB.exe` recomputes SUM4, then zero `+0x30`, recompute the byte
   sum, write its low WORD little-endian. In QY-8xxx those 8 bytes hold `TOC2`
   and an offset, yet the first 6 are still skipped — "the code was kept from
   the older firmware". — **verified now, refines the repo**:
   [`unit-flash.md`](../hardware/unit-flash.md) said "rule not derived here".
   On the committed NK1 the SUM4 at `+0x84` is the LE u32 word sum of the
   whole image with `+0x30..+0x35` **and the SUM4 value/size `+0x84..+0x8B`**
   as zero (C-10370). EU/US 2011 card images B and C carry no image-internal
   SUM4 (C-10371).

## 5. Registry (HVEdit), PRGUpdate replacement, reassembly

- Edit the registry with **HVEdit** (Admsofft HVEdit 2.0.112, AnDim/XDA):
  `HVEdit.exe default.hv` → `default.hvm` (Unicode text), back with
  `hvm2hv.cmd`. HVEdit and mRegEdit **reverse the order of entries**; the
  batch files restore it, `flip.bat` repairs a reversed file. **Order matters**:
  drivers without declared dependencies load in sequence, and a wrong order
  failed for the author. — **new and relevant**: any hive writer of ours must
  keep entry order (compare `tools/cehive.py`).
- If the hive does not fit in replace mode, delete junk: all keys under
  `HKLM\Drivers\PCCARD\PCMCIA\PNP\` (external modems) and under
  `HKLM\Drivers\PCMCIA` except `Modem` and `Serial` (unsure about those two).
- **Replacing `PRGUpdate.exe`** with BinMody: delete the module on the
  *Modules* tab; on *physMap* clear the warning on the garbage block at
  **`0x885F17B8`** (just before PRGUpdate's piece; BinMody never uses blocks
  with warnings); add the new module with *hidden* + *system*. Then fix sums
  (`SUM4XAN`). The custom `PRGUpdate.exe` only starts in update mode (service
  menu or test bits per the HaNavi manual) and has no screen output: the
  backlight blinks once when done; swap back to the normal card and reboot.
- **Reassembly**: put the edited `NBxx` back with `dd` (Linux) or
  `InsertFile.exe <orig_file> <offset_hex> <insert_part>` (Windows, < 4 GB) at
  exactly the same place and length; both copies (the example writes to
  `0x3E00200` and `0x4800200`, i.e. the image B slots although the file is
  called `NB00_repak.nb0`). Then fix the checksums. — **consistent** with
  `tools/audio_transplant.py` (both copies + SUM4).

## 6. PROD block and NAND addressing

| Note says | Us |
| --- | --- |
| `AppLaunch.dll` calls `CApi_GetModelArea` and compares with `0x10` ("Launcher: Get Area info from Env Variable"): `10` world-wide or Japan (more checks follow), `20` USA, `30` Euro, `40` Russia, `50` China. | confirmed: area byte = Target ID byte 1, PROD `+0x021` (flash `0xA021`), same codes (C-780, [`unit-flash.md`](../hardware/unit-flash.md)). The older reading "`0xA022`" (C-078) was retracted. |
| PROD at **`0xA000`, size `0x2D2`**, last two bytes = byte sum. | confirmed: 722 B, u16 sum at `+0x2D0` of `+0x000..+0x2CF`. |
| `PRGUpdate.exe` reads/writes PROD as block **5** (5 × `0x2000` = `0xA000`); the write function is `WriteProductTestData`, it first calls `FlashBlockErase`; it is called from `SecurityCheck`, which compares with the string **`Clarion95321`**. | consistent: `Clarion95321` in PRGUpdate sec0 with SecurityCheck/ProductTestData context (C-2001, C-2003). Function names new. |
| Flash functions take a **block number** (and a length); with 8 KB blocks, block 5 = `0xA000`, but "this does not fit other blocks". | **resolved by us**: blocks 0–7 are 8 KiB, blocks ≥ 8 are 64 KiB, start `(n−7)×0x10000` (C-5193, C-5204). |
| `commondll` reads block **`0x42`** and checks for **`VEUP`**; a block with that signature is at **`0x3B0000`**. | confirmed: `VEUP` record at `0x3B0000` = block `0x42` (M6.19). |
| **NK1 END MARK** is written to block **`0x38`**. | **new, mapped**: block `0x38` = flash `0x310000`, inside the "bytes after the end of the kernel image, content unknown" range `0x30DAE8`–`0x31FFFF` of [`unit-flash.md`](../hardware/unit-flash.md) (C-10374, hypothesis). |
| Error **"NK1 START MARK Error"**: the start is checked for `00090009`; `09 00 09 00` is the usual SH-4 `.nb0` start, two `nop`s. | consistent: images start with `nop nop mov.l nop jmp nop` ([`unit-flash.md`](../hardware/unit-flash.md)). |
| Pictures "assumed NAND mapping QY-72xx / QY-8xxx". | not in the print; ours is in [`unit-flash.md`](../hardware/unit-flash.md). |
| Comment (author, ~2026-09): EU units are tied to their car; the binding is coded in PROD. A second-hand unit only works after writing your old unit's backup into it and using your card (LeafSDTools); the model must match. | consistent with C-082 (SECURE = CAN/VIN, PROD `A0A0–A0A3` = IMMO code at `+0x0A0`). |

## 7. Skin

- `substance.skn` is a separate file on its own FAT partition after the map
  partition. JP: `fdisk` shows partition 1 sectors `204802`–`14950401`, so the
  skin volume starts at sector `14950402` × 512 = **`7654605824`** =
  `0x1C8400400`: `mount -o loop,offset=7654605824 -t vfat`, path
  `__TFAT_HIDDEN_ROOT_DIR__/SkinChange/001/substance.skn`. — **confirmed and
  now extended to JP**: the same offset `0x1C8400400` as on all four of our
  images (C-166, [`skins.md`](../format/skins.md)).
- QY-8xxx (added 2025-10-26): hidden **exFAT** partition at offset
  `15321793024` holds the skin, voice messages and all CARWINGS data.
- `substance.skn` is **binary XML**; `unSKN181.exe` (and newer) unpacks images
  and text and can repack images; text only by hex edit following its log. A
  Russian-translated skin exists.
- Reference to the external skin `\SystemSD2\SkinChange\001\Substance.skn` is
  in `ReleaseMain.skn` (big image); `ReleaseMain.skn` is referenced from
  `commondll.dll` (small image) and from `user.hv`
  `[HKCU\Software\Microsoft\Automotive\AuiApp] "SkinPath"="\\windows\\ReleaseMain.skn"`.
  — **confirmed** (C-6503, [`skins.md`](../format/skins.md)).

## 8. Audio microcontroller and tuners

- Putting a US or EU skin on a JP unit makes music work badly or not at all.
  Markets have different radio/TV tuners **and different audio
  microcontrollers** (`AUDIO_CPU` on the diagram), a UART hub that lets the
  SH7722 drive all tuners and the CD drive over one UART: **JP `70F3355`, US
  `70F3356`, EU `70F3357`**, with different flash and RAM sizes.
- EU and US units can be **reflashed to JP** firmware; the other way does not
  work because the **EU firmware does not fit the JP chip**. A JP unit can only
  become EU after replacing `70F3355` with a bigger part
  (`70F3357`/`70F3358`/`70F3367`/`70F3368`) and moving resistors per the
  service manual.
- **The FM band up to 108 MHz is set by this microcontroller**; it appeared on
  a JP unit after flashing patched firmware (JP band ends at 90 MHz).
- Wish: someone repacks the EU audio firmware to fit `70F3355`; then the EU
  loader and EU card could run unmodified on a JP unit (EU languages and time
  zones are already there).

Us: **consistent** with C-079 and [`us-eu-region.md`](us-eu-region.md), and
with M1.60's finding that the FM raster is in neither the card nor NK1 code.
What is **new**: band limits live in the microcontroller firmware, which can
be reflashed from the card's updater path. Whether EU firmware fits the US
`70F3356` is not stated (only "EU/US → JP works, EU → JP does not").

## 9. Map data on the card

`DIFFERENT MAP CODE` is cured by restoring line 1 of
`/VER_INFO/HDD_INFO.TXT` (confirmed: C-2081 compares 11 bytes of line 1 with
the unit kernel's `+0x60`). Samples from the note (all six lines):

| Market | L1 | L2 | L3 | L4 | L5 | L6 |
| --- | --- | --- | --- | --- | --- | --- |
| JP | QSD-300-100 | QSD-347-100 | 02-130410-00 | SDC08-EVJPN | 13-30 | 470459700030 |
| JP | QSD-300-100 | QSD-307-103 | 02-110100-00 | SDC08-EVJPN | 11-11 | 470318503011 |
| JP | QSD-300-100 | QSD-366-100 | 02-140520-00 | SDC08-EVJPN | 14-63 | 470547800063 |
| JP (same card) | QSD-300-100 | QSD-365-100 | 02-140520-00 | SDC08-EVJPN | 14-61 | 470547800061 |
| JP | QSD-300-100 | QSD-361-100 | 02-140510-00 | SDC08-EVJPN | 14-34 | 470533500034 |
| JP (same card) | QSD-300-100 | QSD-360-100 | 02-140510-00 | SDC08-EVJPN | 14-30 | 470533500030 |
| US | QSD-301-100 | QSD-301-103 | 02-100100-00 | SDC08-EVNAM | 10-30 | 470282203030 |
| EU | QSD-302-100 | QSD-322-100 | 02-120100-00 | SDC08-EVEUR | 12-05 | 470385400005 |
| EU | QSD-302-100 | QSD-309-101 | 02-110100-00 | SDC08-EVEUR | 11-05 | 470323501005 |
| EU (HaNavi) | QSD-302-100 | QSD-357-101 | 02-140300-00 | SDC16-EVEUR | 14-06 | 470516001006 |

(The JP 2013 card also carries a `QSD-345-100` record. The print writes
`13—30` with a dash; the file has `-`.) The author: L1 looks like the original
map version, L2 the version it was officially updated to; the last two digits
of L6 equal the last two of L5; the first two of L5 equal the second pair of
L3; `SDC08`/`SDC16` look like 8/16 GB cards. EU/US maps on a JP unit: no blue
error screen any more, but a long navi start and an empty map.

**Verified now (C-10372)**: line 6 is a Clarion part number
`470-XXXX-YY` followed by `0NN`, where `YY` = the last two digits of line 2
and `NN` = line 5 after the dash; line 5 before the dash = line 3 characters
3–4; the L4 suffix follows L1 (`300` JPN, `301` NAM, `302` EUR). Holds for all
10 rows above and for the `0x06000000` copies on our EU and US 2011 cards
(`tools/clarion_sums.py hddinfo`). Our firmware checks only L1 and L3
positions 5–7 (C-2081, C-2083); whether anything checks L5/L6 is open.

Files and directories (EU vs JP):

- `MMAIN001.DAT` (main map file), `DRSTR.DAT`, `CMP.LST` (two indexes). On JP
  cards `MMAIN001.DAT` is ~1 GB with many zlib fields and **no `/MAPAL00x`**;
  on EU cards it is 4 KB (format description only) and the data is in
  `/MAPAL00x`. — EU part **confirmed**; the JP single-file layout is **new**.
- `XPICT001.PNG`: archive of PNG pictures (arrows, icons, flags).
  `AMFRQ001.DAT` / `FMFRQ001.DAT`: binary AM/FM station-name lists — **new**
  (not on our EU/US cards' inventories as far as the repo records).
- `/BICON001` icons (POI, markers). `/REFER001`, `/REFER002`:
  `ADDRExxx.DAT.cmp/.ind`, `ICADM001.DAT`, `IMTBL001.DAT`, `INDEX001.DAT`,
  `POINT001.DAT.cmp/.ind`, `ROADT001.DAT.cmp/.ind`, `COORD001.DAT`; `.cmp`
  starts `78 9C` (zlib). — **confirmed and much deeper** in
  [`docs/format/`](../format/) (`.cmp` is chunked, `.ind` indexed).
- `/SPEECH/<lang>/`: EU `/GID/SBE00000.GID` mixes formats: offset tables, then
  system sounds, then voice. Voice plays with
  `ffplay -ar 24000 -ac 1 -acodec adpcm_ima_oki -f s16le -i 0x7eab4.raw`
  (also `0x7ed7e8.raw`), i.e. **OKI IMA ADPCM, 24 kHz, mono**; beeps with
  `ffplay -f s16le -ar 16000 -ac 1 -i 0xbb3ce0.raw` (**16-bit PCM 16 kHz**).
  JP `SJP00000.GID` (sounds from ~`0x9078`, voice from ~`0x79818`) and
  `SOUND001.DAT` (sections with headers like `98064a_0`, `11121a_0`) are in an
  unknown codec (g723/g729 give "chirping"). — **new**: our
  [`sounds.md`](../format/sounds.md) has "codec unknown" for GID (C-10378).
- `/TTS/TJP00000.TTS` speech engine data (JP: ANORTTS); `/VR/VJP00000.AGM`
  voice recognition. — confirmed (SVOX on EU, M4.60).
- `/TFTBL001` time/distance tables for routing; `/UPDATE` updates of maps,
  skin, OS; `/VER_INFO` version info.

## 10. Debug mode (`TEST_B1`, pin K24) and `debugshell.dll` (added 2025-08-08)

- With **`TEST_B1` (connector pin K24) grounded** the unit boots to the normal
  Automotive UI, but on EU units **SECURE is off** (no CAN check that it sits
  in its own car) and the unit **answers on the debug port**. — `TEST_B1` and
  SECURE confirmed as reports (C-082); the pin **K24** is new.
- Debug-port log:

  ```text
  **** Bootloader *****
  IPL : IP10XENI.017
  Built Dec 14 2010 17:20:47
  DSW = 0005
  NORMAL(RESERVE)>>
  SVR_DISC: [7479] DiscInfo Public LV1.
  SVR_DISC: [8528] DiscInfo Public FREE(HMI).
  >>
  ERROR. Invalid code.
  >>1
  ERROR. Illegal command format.
  ```

  — **confirmed**: `IP10XENI.017` built Dec 14 2010 is our flash IPL
  ([`unit-flash.md`](../hardware/unit-flash.md)); `SVR_DISC: [%d] DiscInfo
  Public …` is the line our `sci6` socket received in M8.H65 (O6);
  `DSW = 0005` gives a real switch value for the boot mode table.
- Any non-digit after `>>` gets **"ERROR. Invalid code."** at once (no Enter
  needed); digits + Enter get **"ERROR. Illegal command format."**. The
  Finnish colleague found the command list inside **`debugshell.dll`**;
  commands **with parameters** give sensible answers (including telemetry);
  there is a short help. **Command 21 with parameter 3 may run an `.exe` from
  the SD card.**

Us: M8.H65 found `DebugShell.dll` on `SCI6:` with 13 built-in names
(`showid`, `version`, `mdump`, …), registered client IDs 1..99
(`IOCTL_DSD_REGISTER_ID`) and "no help command"; our injected names got no
reply in QEMU. The note suggests the console takes **numbers**: the likely
format is `<registered id> <command> [args]`, so `21 3 …` would be a command
of the module registered as id 21 (C-10376, hypothesis). This is the most
direct lead to running our own code on the unit.

## 11. What this means for us

1. **FM radio on the EU card in Marek's US unit (M1.58–M1.61).** The note
   confirms M1.60's conclusion: the band and raster live in the audio
   microcontroller (`70F3356` in a US unit), not in the card or NK1. A US unit
   with EU `Audio.exe` therefore still tunes the US raster (87.9–107.9 MHz,
   200 kHz odd), and RDS depends on what the US micom firmware serves. Getting
   EU FM behaviour means **reflashing the micom with EU firmware**, which only
   works if it fits `70F3356` (unknown; it does not fit the smaller JP
   `70F3355`). Proposed task M1.63 finds the micom firmware images and their
   sizes on our cards before anyone tries a flash.
2. **Debug port of the unit (M1.39/M1.40, M6.12, M8.H65/M8.H66).** Pin
   **K24 = `TEST_B1`**, the console answers with `TEST_B1` grounded, `DSW =
   0005`, input is numeric. A "run an `.exe` from SD" command (21/3) would be
   an L5 code-execution path without touching NAND: proposed task M1.64.
3. **Checksums.** The image-internal SUM4 rule is now derived and verified on
   NK1 (C-10370), so our tools no longer depend on LeafSDTools for it;
   `tools/clarion_sums.py` checks all three sums.
4. **`HDD_INFO.TXT` sums.** Lines 5/6 follow a fixed rule (C-10372): any card
   we generate must keep it, and `hddinfo_variants.py` variants that break it
   are a cheap extra test. Whether the firmware checks it is task M2.30.
5. **Voices (`GID`).** OKI IMA ADPCM at 24 kHz is the first concrete codec
   lead for guidance prompts — the step that decides whether a Polish voice
   (EU 2014 `SPL00000.GID`, M4.57) can be moved or made. Task M4.100.
6. **PROD/PIN (M2.25).** The note agrees: PIN and serial sit in PROD, are not
   derived from the VIN, are readable from a NAND backup, and EU units bind to
   the car through PROD. Nothing new to change in M2.25; the community has the
   same model (the seller does not need the PIN).
7. **NK1 END MARK** (block `0x38` = `0x310000`) explains the unknown bytes
   after the kernel in flash: task M6.27.
8. **Registry order.** Any hive edit (e.g. `default.hv`) must keep entry
   order; check `tools/cehive.py` before writing hives.
9. **Japanese cards** keep everything in one ~1 GB `MMAIN001.DAT`, no
   `MAPAL`: a second container format of the same family. Low priority for us
   (ZE0 EU/US only), but it is the JP reader path in the same `Navi.exe`
   family.

## 12. Proposed board tasks

Added to `TODO.md` as `open` (no claims taken): **M1.63** audio micom
firmware images and sizes; **M1.64** DebugShell numeric command protocol and
id 21 / command 3; **M2.30** does any firmware check `HDD_INFO` lines 5–6;
**M4.100** GID voice codec (OKI IMA ADPCM 24 kHz); **M6.27** NK1 END MARK and
the bytes after NK1 in flash.
