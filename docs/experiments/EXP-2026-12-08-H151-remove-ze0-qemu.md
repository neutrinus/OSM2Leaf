# EXP-2026-12-08-H151: remove the `-M ze0` QEMU machine, use leaf-hu-emulator

## Question

The owner decided (2026-12-08) to use the fork `neutrinus/leaf-hu-emulator`
for emulation and to remove our QEMU from this repository, moving to the fork
anything we have that it lacks. What does it lack?

## Method

Same card (whole-Poland card of 2026-12-05) and the same unit kernel on both
emulators; fork at `c21de58`, built with `--target-list=sh4-softmmu`.

## Observations

| Item | `-M ze0` (here) | `clarion-qy7` (fork) |
| --- | --- | --- |
| Boot path | built-in loader: kernel image copied to RAM, IPL patch lines | the unit's own boot loaders from NOR offset 0 |
| Flash image with only PROD and NK1 (anonymous image) | boots | stays at the reset address `0xa0000000` |
| Screen | consent text stays over every screenshot | clean |
| MENU / MAP hard keys | do not reach the UI (EXP M8.H42) | work (MCAN `PUSH_SW`) |
| Destination search screens | not reachable | street, house number and POI by name work |
| GPS, speed pulses, gyro | Python peers and `/machine/dr` | machine properties and a route player |

The one thing the fork lacked for our use was the start from a flash image
without boot loaders. That was added to the fork (branch `builtin-loader`,
pull request 1 in the fork): when the first 16 bytes of NOR are `0xFF`, the
machine copies the CE image at NOR `0x40000` to its load address and enters
`nk.exe`. With the anonymous image and the Poland card the map appears and
MENU opens about three minutes after start. No IPL patch lines were needed:
the three lines `ze0_ipl.py --nk` wrote for `-M ze0` are not required there.
A complete dump still goes through its own IPL (`IPL : IP10XENI.017` printed).

## Removed

`tools/qemu-ze0/`, `tools/ze0_peers/`, 36 `tools/ze0_*.py`
host tools, `ze0_keymap.json`, `ce_qemu_probe.py`, `qemu_boot_cmp.py`,
`l4check.py`, `l4_status.py`, the guides in `docs/emulator/` (replaced by one
README; `running.md` kept as a historical page because claims cite it), and the CI job that applied the patch series. Kept: `ze0_consent.py`
(card patch), `ze0_tile_header.py` (format), `ze0_syms.py` (ROM symbols), `tools/ze0-viewer/` (tile decoder used by the format tools),
`firmware/unit-flash/`, `unitflash_anon.py`. 38 open or blocked tasks that
needed the machine were closed as cancelled (M8.* and M3.43).

## Limits

- Not carried over: GDB helpers, guest process list, SD read trace, PC
  sampler, coverage plugin, SSI audio capture. They stay in Git history.
- `unitflash_anon.py capture` used `-M ze0` to produce the default user
  areas; the committed files remain, a new capture needs a rewrite for the
  fork.
- Older EXP files and documents still link to the removed files.
