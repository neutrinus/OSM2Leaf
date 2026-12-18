# EXP-2026-12-18-H155: Polish UI in the Italian slot, English voice in the Italian slot

Status: done (emulator, L4). Car test: not done.

## Question

Marek (2026-12-18): "Możemy zamiast włoskiego zrobić Polski?" and "zrób
Polski jako włoski i włoskie audio podmień angielskim". Can the EU 2011-2012
card show a Polish menu when the unit is set to Italian, and speak English
guidance in that setting?

## Method

1. Card: the Poland test card with the green grid skin (H152), ephemeral,
   not committed. Factory skin `substance.skn` SHA-256
   `69e101c68796d6e35f1cc507dc0d1c8f22ff77d5b7bb6d67ee3d838578d58621`.
2. String chunks (extends M1.49): 16 chunks from file offset 0x754b4 to
   0x1211b4, header `u32 size, u32 0x802, u32 0, u32 2, u16 id, u16 7,
   u32 8`, then frames `[u32 byte_length][UTF-16LE][pad 4]`; 25,031 frames.
   Each chunk holds 7 language blocks in the order PT ES IT NL DE FR EN with
   unequal frame counts. The Italian frames were found per chunk by a
   trigram language classifier and the language-selector labels; English
   frames were aligned to them (partial, the blocks are not 1:1) so the
   translation could follow the English meaning where Italian was unclear.
3. Translation: 1,139 distinct Italian strings -> our own Polish, 1,514
   frames (`skins/polish-ui/pl-in-it-slot.tsv`, keyed by chunk and frame, no
   vendor text). Diagnostics screens and strings shared with ES/NL left as
   they are. Voice-recognition prompts keep the English commands ("Dial",
   "Yes"), because recognition follows the English voice files.
4. Writers:
   - exact slot: `tools/aui_translate.py apply` (text padded with spaces to
     the old character count; frame byte length unchanged);
   - re-serialised: longer texts, chunk size kept by trimming the longest
     Portuguese frame (scratch `chunkpool.py`).
5. Voice: Speech.exe opens `\SystemSD\SPEECH\<ll>\GID\S<ll>00000.GID`,
   `TTS\T<ll>00000.TTS`, `VR\V<ll>00000.AGM` by the language setting. The BE
   (English) archives were copied under the IT names with the member names
   in the archive table renamed `?BE*` -> `?IT*` (`tools/speech_swap.py`),
   written with `imgpatch.py --allow-resize`.
6. Emulator: neutrinus/leaf-hu-emulator `clarion-qy7`, Marek's flash,
   scratch `pltest.sh`/`pltest2.sh`: boot, MAP, MENU, Settings > Other >
   Language > Select language > row 6, wait 50 s, then screenshots of
   Settings (Navigation, Audio, Volume, Display, Other, Phone), Info,
   Destination, Route, Zero Emission menu, Energy information, map.

## Controls

- Positive: run pl1/pl3 with five exact-slot strings (Impostazioni,
  Destinazione, Informazioni, Energia utilizzata, Italiano) boots and shows
  them in Polish after the switch.
- Negative: the factory skin on the same card (H152 runs).

## Observations

| Run | Skin strings | Voice | Result |
| --- | --- | --- | --- |
| pl1 | 5 exact slot | factory | Polish titles, `Zużyta energia` drawn with ż |
| pl2 | full, re-serialised | BE->IT written while running | black screen, stuck at `SRT_COLD_I_AGREE` |
| pl3 | 5 exact slot | BE->IT | boots, Polish titles, normal UI |
| pl4 | full, re-serialised | BE->IT | black screen, stuck at `SRT_COLD_I_AGREE` |
| pl5 | full exact slot, odd-length frames grown by one char into the pad | BE->IT | restart loop: map reached 7 times, tick counter resets each time |
| pl6 | full exact slot, byte length unchanged, 73 texts cut | BE->IT | stable; menus Polish |
| pl7 | as pl6 with ~200 shortened texts, 0 cut | BE->IT | stable; 12 screens Polish, ą ć ę ł ń ó ś ź ż drawn |

- The language must be switched before the screens show Polish; the switch
  takes about 50 s in the emulator.
- Texts not in the skin stay as they were: country names in Destination
  (`REGNO UNITO`, from the map data), the green-grid images.
- Guidance speech not heard: the emulator has no SSI audio (next task).

## Interpretation

- A frame's byte length is fixed: any text longer than the one it replaces
  breaks the UI, even when the 4-byte pad has room (pl5) or the chunk size is
  kept (pl2, pl4). Something outside the chunk holds the text lengths or
  offsets; not found. `aui_translate.py` therefore refuses longer texts.
- Polish fits in the Italian lengths with abbreviations (about 200 of 1,514
  frames needed a shorter form).
- English guidance in the Italian slot boots and does not disturb the UI;
  whether it speaks correctly is not yet tested (no audio in the emulator,
  no car test).

## Reproduce

```bash
python3 tools/aui_translate.py apply substance.skn skins/polish-ui/pl-in-it-slot.tsv -o pl.skn
python3 tools/skin_recolour.py CARD --from-skn pl.skn --perm green --replace skins/green-grid --write
python3 tools/speech_swap.py rename TBE00000.TTS --src BE --dst IT -o TIT00000.TTS   # and S*.GID, V*.AGM
python3 tools/imgpatch.py --image CARD --file SPEECH/IT/TTS/TIT00000.TTS --from TIT00000.TTS --allow-resize
```
