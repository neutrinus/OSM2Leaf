# Energy Information in kWh/100 km

The 2011 (ZE0) Energy Information screen (Zero Emission menu) draws its
consumption bars against an axis labelled `0 / 0.1 / 0.2 / 0.3 kWh/km`
(`0 / 0.25 / 0.5 kWh/miles` in the mile setting). The labels are UI texts of
the player skin `substance.skn`, chunk 1, the same in all seven language
blocks. `labels.tsv` rewrites them for every block:

| String | Factory | New |
| --- | --- | --- |
| 1/55 | `kWh/km` | `kWh/100km` |
| 1/78, 1/79, 1/80 | `0.1`, `0.2`, `0.3` | `10`, `20`, `30` |
| 1/77 | `kWh/miles` | `kWh/100mi` |
| 1/81, 1/82 | `0.25`, `0.5` | `25`, `50` |

The bars do not change: their height is computed in `DriveComputerCC.dll`
(full scale 0.3 kWh/km = 30 kWh/100 km, or 0.5 kWh/mile = 50 kWh/100 mi), so
only the labels need to change. The factory chunk 1 has no free bytes;
`kWh/100km` without a space is exactly as long as the texts it replaces
(`0.25` → `25` gives back the 4 bytes). With the Polish set applied there is
room to spare.

```bash
python3 tools/aui_translate.py apply factory.skn skins/kwh-per-100km/labels.tsv -o kwh100.skn
python3 tools/skin_recolour.py CARD.img --from-skn kwh100.skn --perm rgb --write
```

Apply it after the Polish set (`skins/polish-ui/`) when both are used; the
two touch different strings. With the green theme, apply the TSV to the
skin that `skin_recolour.py ... --out-skn` wrote and write that skin back.

`tools/econ_unit.py` changes the one number formatter of the drive computer
(`ElectricEconomyAvgValue`, `%2.1f`) from kWh/km to kWh/100 km. No EU 2011
Energy Information screen calls it (gdb, EXP H161), so it is optional.

Tested in the emulator only (EXP H161).
