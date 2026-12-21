# "Unlock Map SD Card" texts (EXP-2026-12-21-M6.30)

Our own texts for the Settings > Other item that `tools/ze0_mapcard_unlock.py`
turns from "Initialisation of Map SD Memory Card" (slot A) into unlocking the
map card in slot B. Same row format as `skins/polish-ui/`.

```bash
python3 tools/aui_translate.py apply substance.skn skins/mapcard-unlock/unlock-en.tsv -o en.skn --slot en
python3 tools/aui_translate.py apply en.skn skins/mapcard-unlock/unlock-pl-in-it-slot.tsv -o out.skn --slot it
```

Apply the Polish file after `skins/polish-ui/pl-in-it-slot.tsv`, which has
its own rows for the same strings. Strings: chunk 10 string 53 (menu row),
chunk 8 strings 47–52 (confirm, progress and result pop-ups).
