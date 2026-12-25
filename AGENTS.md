# AGENTS.md

Research and tools for the Clarion navigation unit of the Nissan Leaf ZE0
(2011–2012, QY7 unit): EU maps on a US unit, themes, Polish menus and voice,
and the firmware knowledge behind them. Several of these run in Marek's car
(see `README.md`); everything else is research. All repo content (code,
docs, commits) is English; conversation may be Polish.

## Where the work happens

| Work | Repository |
| --- | --- |
| Unit side: firmware reading, card patches, skins, language, radio, SD lock | this repo |
| OSM maps (the Poland card, `x08-02` / `x08-03` formats) | [neutrinus/osm2clarion](https://github.com/neutrinus/osm2clarion), fork of albertbm/osm2clarion |
| Full-system emulation of the unit (QY7, QY8) | [neutrinus/leaf-hu-emulator](https://github.com/neutrinus/leaf-hu-emulator) |
| Facelift Leaf (AZE0, 2013–2017, QY8 unit) | [drrcastro/OSM2Leaf](https://github.com/drrcastro/OSM2Leaf) — QY8 work continues in that fork |

Map generation and the old `-M ze0` QEMU machine are not developed here any
more: fix map tools in the osm2clarion fork and emulator issues in the
leaf-hu-emulator fork. What this repo still knows about QY8 is summarised in
`README.md` ("Does any of this work on a facelift Leaf?").

## How to work

One person, a few agents at a time. No claim protocol, no draft-PR
reservations, no worktree rules.

1. Branch from current `origin/main`, one branch per piece of work.
2. Do the work; run the checks that touch it (`tools/selftest.py --only
   <tool>`, `tools/gate.py` before the PR).
3. Record what you learned (below), then open a PR. Marek reviews and merges.

Where things are written down:

- `docs/experiments/EXP-YYYY-MM-DD-<topic>-slug.md` — what was tried, how,
  and what came out, including negative results. Copy `TEMPLATE.md`.
- `docs/research/claims.md` — the ledger of established facts (claim IDs).
  A claim is never deleted: mark it `RETRACTED` and add one with
  `Supersedes: C-xxx`. Take the next free ID with
  `python3 tools/board.py next-claims`.
- `docs/format/*.md`, `docs/firmware/*.md`, `docs/hardware/*.md` — living
  pages; update them when a finding changes them.
- `TODO.md` — open questions and task history with IDs (M1.68, H162 …). A
  task ID is optional: name the EXP and PR after one when the work belongs
  to a task, otherwise just describe the topic.
- `docs/research/sources.md` (external links) and
  `docs/research/open-questions.md` (unknowns).

`TODO.md` and `claims.md` are large: change them with `tools/board.py`
(`add-task`, `done`, `field`, `add-claims`, `claim-status`, `next-id`), not by
rewriting the file, and on a merge conflict run
`python3 tools/board.py resolve <file>` instead of editing the markers. A
pasted old copy once dropped 42 tasks and 199 claim rows with every check
green (PR #340).

The old multi-agent organisation (claims by draft PR, the SM/SE/PO/QA/TL role
cycle, worktrunk worktrees, TL batches) is history. Its role prompts
(`prompt_*.txt`), role logs (`dev_process/`), retros (`docs/retro/`) and
`.config/wt.toml` were removed; read them at commit `af5e78a408` when an old record
cites them. The "How to take a task" section of `TODO.md` is kept only for
reading old task blocks.

## Before you search firmware code

Four facts cost this project whole sessions:

- **SH-4 code is little-endian.** A big-endian search finds nothing *and looks
  like a refutation* (M8.E1 vs M8.E1b). `tools/sh4dis.py` pins the convention.
- **All executable sections are readable.** Build A has **zero compressed
  executable sections** (149 code sections, 22.8 MB); the 245 compressed
  sections (30.2 MB) are `.data` and resources (C-2128). So "searched every
  section and did not find it" is a *complete* search — the failure is the
  **signature**, not hidden bytes. (The "56 % compressed" reading counts all
  sections; do not use it to excuse a search.)
- **Derive the signature; do not guess it from the doc.** The `POINT` walker
  was missed twice by searching the byte grammar in `refer.md`; it reads a
  packed `u16` (`0x3ff`/`0xfc00` masks) and was found by *executing* the code
  (C-2129, `tools/point_walk_l3.py`). Prefer an L3 run or the writer's inverse.
- **"No static caller" usually means an indirect call**: the pointer lives in
  `.data` and the call is `jsr @Rn` with `Rn` loaded from a table.

- **"Compressed `.data`" is mostly zeros and import slots (H49, C-3440).**
  Of the 30.2 MB in compressed sections of build A only **1.67 MB (5.5 %)**
  are stored bytes (`cerom.py comphdr --all`, `uncompressed_len`); the rest is
  BSS, zero at load and written by the program. `Navi.exe` sec1 is 16.7 MB
  with **98,330 B** initialised, and its first 0xd38 B are the **import
  address table** (846 slots), which the loader overwrites. Before you write
  "blocked: in compressed sec1", run
  `python3 tools/va_class.py IMG --module M --resolve-with 0x3e00200 VA`:
  `IAT` → bind the import to a stub (M9.35); `BSS` → find the code that writes
  it (decompressing yields zeros there); only `INIT` waits for M1.2f.

Compressed `.data` that is really `INIT` stays unreadable until M1.2f/M8.E1 —
that blocks M1.3/M1.4 and some constant tables, **not** reader searches and
not runs that touch IAT/BSS addresses. Verified decompressor entries
(LE): `DECOMP_WRAP 0x88037590`, `DECOMP_SECT 0x88037464`,
`DECOMP_BLK 0x8803a384` (loader flag test `0x88038666` in `fn 0x880385e4`).

## Commands

Vendor images are **not** required for most work, and "no image on this
machine" is never a blocker: `https://files.viaaq.eu/sd-images/`
serves the EU 2011, US 2011 and 2014/2016 images (7.4–7.5 GB each; `curl -r
0-268435455` gets the 256 MiB firmware head in about a minute).

```bash
python3 tools/gate.py                     # the standing gate: one PASS/FAIL/SKIP policy
python3 tools/selftest.py                 # all tools that have --selftest
python3 tools/selftest.py --only imgpatch # one tool
python3 tools/claims_check.py             # ledger: duplicates, unregistered claims
python3 tools/realcheck.py IMG256         # pinned checks on real bytes (exit 2 = no image)
python3 tools/l3check.py --build-corpus   # L3 rung; exit 3 = nothing runnable, never a pass
```

`tools/gate.py` runs `selftest.py`, `claims_check.py --strict --count-check`, `todo_check.py` and
`fn_audit.py --corpus … --overlay …` in one fixed order and prints one
`PASS/FAIL/SKIP (reason)` table (plus `--json`). **A SKIP is never a pass**: it
exits 0 only when every *runnable* gate passed, and a missing
`archive/head256.img` makes `fn_audit` a named `SKIP`, not a silent
`passed=` line. Use `--board-clean` to add `todo_check --strict` (red until
H53), and `--json -` for a stdout document. CI runs it on every PR.

Verification ladder for a data/code change, in order:

```bash
python3 tools/cmpind.py verify REFER001     # expect 194/194 OK
python3 tools/cardcheck.py --root <root>    # L1 structural
python3 tools/l2check.py --root <root>      # L2 round-trip + golden
cd tools/ze0-viewer && python3 harness.py verify <tile>   # byte-identical tiles
```

- `l2check.py --cmp-limit 20 --no-tiles` for a fast pass; `--update-golden`
  only after an intentional decoder change, never to make a failure pass.
- Recompression needs **stock zlib 1.3.1** (`python3.13`). zlib-ng (often
  Python 3.14) reproduces none of the factory streams; `tools/zlibinfo.py`
  reports the runtime and exits 3 when a byte-identical claim is unverifiable.
- Firmware image starts: A (apps, `Navi.exe`) `0x200200`, B (kernel/updaters)
  `0x3e00200`, C (kernel/test mode) `0x5200200`.

## Repo shape

- `tools/` — Python 3.10+, standard library only, entrypoints run directly.
  `tools/selftest.py` auto-discovers `--selftest`; new tools must have one.
- `tools/ze0-viewer/` — viewer plus a **checked-in** copy of the pinned
  `osm2clarion` tools in `tools_ze0/`; `setup.sh` only audits/regenerates it
  against a git-ignored `vendor/` clone (see `docs/format/ze0-tools.md`).
- `docs/format/` living format knowledge · `docs/experiments/` append-only
  records (`TEMPLATE.md` carries the required five-part Method) ·
  `docs/research/` claims, roadmap, protocols · `profiles/` build profiles.
- `archive/` — git-ignored vendor data. Working data lives outside the repo;
  on this machine the full EU 2011 image is
  `/home/marek/projekty/leafre-work/leaf2011.img` (SHA-256 `105e2032…76307`),
  extracted tree `leafre-work/root/`.
- **Scratch goes in the home tree, not `/tmp`.** `/tmp` here is a 3.8 GiB
  tmpfs (RAM) and has filled twice in one day: `mkcard --selftest` died with
  `ENOSPC` and a 7.5 GB extraction could not be written. Use
  `~/projekty/leafre-work/scratch/<task>/` for intermediates, generated
  trees and probe work dirs (`run.sh --workdir`, `ce_qemu_probe.py
  --workdir`, `build.sh --srcdir`), and delete the directory when the task's
  EXP is written. `/tmp` is fine only for a few-MB file that the same
  command removes. Anything big enough to make you think twice about the
  disk belongs in the home tree; a scratch directory left behind is a task
  that is not finished.

## Format facts agents get wrong

- Common header text is UTF-16 **big-endian**, only `0x000`–`0x17f`; `0x180`
  onward is binary.
- `REFER001/*.cmp` is **not** one zlib stream: `chunk_count` independent
  streams indexed by `.ind`.
- `.ind` = `u32 uncompressed, u32 compressed, u32 count, u32 chunk_size
  (0x10000), u32 offsets[count]`. Payloads keep the 512-byte header.
- `REFER002` has **16 files**, not 194; it is a separate EV/charging layer.
- `DRSTR001.DAT` has **no header**: root `/` at `0x0000`, 40-byte nodes, then
  32-byte entries. Entry `value` = logical size for `.cmp`, on-disk size for
  `MAPAL001` tiles, recursive total for directories. Entry case is preserved
  (US stores `ltntbl.dat`).
- `MAPAL001` has 45 `BxxRyyR.DAT` + `LEV3456R.DAT`; B/R are hex:
  `lat_min = int(B,16)*2/3`, `lon_max = 108-int(R,16)`, 5.333° × 8°. Stream
  keys `A = 32768 + lat*192`, `B = 52736 + lon*128`, plus a table tag.
- `COORD001` is a 33-entry region-bbox table at `0x1010`:
  `lat = (x-32768)/192`, `lon = (y-52742)/128`. The same formula covers
  `ADDRE`/`POINT` ids; `ADDRE`/`POINT` share ids (join is street + house no.).
- Tile **section 4 is an administrative/place-name index**, not geometry. Road
  names come from the odd partner record's names section.
- `REFER001/INDEX003.DAT` does **not exist** on EU/US 2011 cards; the firmware
  string exists but the path is conditional (M3.12).
- The `0..2047` coordinate bound is a runtime/bit-packed constraint, not a
  plain-u16 storage rule; raw payloads contain larger `u16` values.
- Prefer `tools/mesh_grid.py`, `tools/cmpind.py`, `tools/cmpind_writer.py`,
  `tools/coord.py` over re-deriving any of the above.

## Writing data back

- **Unchanged file:** preserve original streams (or copy the pair) —
  byte-identical on any machine.
- **Changed file:** recompress only 64 KiB chunks containing changed bytes,
  keep the rest verbatim, rebuild `.ind` offsets.
- **New/whole-file rewrite:** stock zlib 1.3.1, level 6, wbits 15, memLevel 8,
  default strategy.
- **One-variable test cards:** `tools/imgpatch.py` writes a file into its
  existing cluster chain (FAT layout, timestamps, root label untouched);
  `tools/mkcard.py` rebuilds the whole partition for generated trees.

## Firmware: use the CE ROM TOC, and do not redo these dead ends

Start every address with `tools/cerom.py` (never fitted deltas):

```bash
python3 tools/cerom.py --image-start 0x200200 IMG256 romhdr
# expect: nummods=149 numfiles=1 cpu=0x01a6 physfirst=0x8cae1000 physlast=0x8e233c88
```

`ROMHDR` sits at file `0x01951b78`; `tools/cerom.py` also does `sections`,
`va2file`, `file2va`, `extract`, `memmap`, `comphdr`, `imports`, `exports`,
`thunks`. `tools/sh4xref.py` answers "who loads this VA" and "what does this
function call" — use it instead of ad-hoc scanning.

Retired, with no re-run: the `0x6fab2c → 0x6faeb0 → 0x6fb05c` "map-code
check" (it is `BT_MGR.dll`, C-520); global VA / module-base / delta fitting;
"no XIP table" (C-380/381, retracted); "static is closed for the reader"
(EXP-29, wrong address model); `NaviStateCC` vtable hunting; `+0x02200000`
as a map-code delta. `docs/research/todo-history-*.md` keeps the details.

Map-code checks (M2.5, M2.15): 11 bytes of kernel target info
(`KernelIoControl 0x0101302C` `+0x60`) vs `HDD_INFO.TXT` line 1, and a
`MapDBVer` range check — **not** the `0x06000000` copy, and `HDD_CHK.ATT` is
read only by `MapUpdate.exe`, not by `Navi.exe` at boot.

## Method that this repo already paid for

- **Test the textbook structure before inventing a model.** CE ROMs, FAT, zlib
  and PE have public layouts; start from `ECEC`/`ROMHDR` with its documented
  field order. EXP-05…29 were ~20 rounds of fitted parameters that mostly
  retracted each other.
- **Addresses come from structure, not code literals.** `cerom.py` gives
  module/section/offset; literal scoring with prologue percentages never
  proves a base (and `V − S` matches are not injective here).
- **Prefer checks that can fail loudly** — a wrong hypothesis should give 0 %,
  not 40 %. "The name resolves", "physfirst equals the image base", "an
  independent anchor reproduces" are tests that can fail.
- **One module, one claim.** Attribute every VA through `cerom.py` and say so
  in the claim row.
- **Cheap before expensive.** The firmware is in the first ~100 MB, so use
  ranged reads, cross-year diffs and the offline validators before asking for
  hardware, a spare card or a full download.

## Evidence and retraction

- An EXP records sample SHA-256, runnable commands,
  controls (positive and negative), the counted corpus, and the falsifier —
  then observations, then interpretation. Never mix the two.
- Negative results are first-class; a negative without a positive control is
  not a result.
- Levels of acceptance: L3 = a firmware function run against our file, L4 =
  a full boot in the emulator, L5 = in the car. Say which level a result
  reached; the car is the final check. (Records before 2026-11-09 swap L4 and
  L5; see `feedback-loop.md`.)

## Data, license, safety

- Never commit vendor data: images, dumps, firmware, `.DAT`, `.cmp`, `.ind`,
  `.AGM`, `.TTS`, `.GID`. `.gitignore` also drops `*.img`/`*.7z`. Keep them in
  `archive/` or outside the repo; `git add -f` only for tiny synthetic
  fixtures.
- One exception, decided by the repository owner (2026-11-22, M8.C1k):
  `firmware/unit-flash/nk1-QY7200ND.bin`, the unit-flash kernel image NK1,
  so that `-M ze0` runs without a unit dump. Its README says what was cut
  out and checked. No other part of a real unit dump (rest of the NAND,
  `SRAM`, `VFlash`, `PROD`) and no card image is committed. The
  `*-anon.bin` files next to it (2026-11-23, M6.24) are not parts of a dump:
  a fictitious product record and the firmware's default stores, made by
  `tools/unitflash_anon.py` from a boot on erased flash.
- Code is GPL-3.0-or-later; OSM-derived data is ODbL-1.0. Link to
  incompatible projects instead of copying code.
- The original SD card is read-only: back up, verify the hash, test on a
  spare card.
- Commit only offsets, counts, hashes and short header bytes from vendor data.

## Commit style

Small, logical commits. Imperative subject ≤ ~72 chars, no trailing period;
prefixes `docs:`, `tools:`, `format:`, `fix:`, `chore:`. Explain *why* in the
body.
