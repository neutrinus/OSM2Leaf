# `CAN.dll`: the UART link to the VCAN microcontroller and the vehicle signals

Static read for M8.H49, EU 2011, extended by M1.68 (2026-12-24) with an
emulator trace of the link. It answers two different questions that are
often conflated: (1) what the SH-4 receives as a *decoded* CAN frame, and (2)
what bytes travel on `UAT3:`. The first is established statically; the second
is known from the emulator (§2a), not from a capture on hardware. Sections
1–5 were not executed; §2a, §7 and §8 come from runs of the stock firmware in
neutrinus/leaf-hu-emulator. All VAs: build A
(`--image-start 0x200200`) for `Vehicle.exe`, build B (`--image-start
0x3e00200`) for `CAN.dll`; SH-4 code is little-endian. Status tags:
**VERIFIED** (command reproduces), **OBSERVED** (assembly/string read),
**HYPOTHESIS**, **UNKNOWN**. Companion pages: [`vehicle.md`](vehicle.md)
(frame table, consumers, setting requests) and
[`../hardware/vehicle-can.md`](../hardware/vehicle-can.md) (which bus, which
control units, what a card program could add).

## 1. The two layers

| Layer | Path | Data unit | Status |
| --- | --- | --- | --- |
| Application | `Vehicle.exe` → `CreateFileW("CAN1:")` → Device Manager → `CAN.dll` stream driver → `DeviceIoControl` | decoded object: `can_id` + 8 bytes | VERIFIED |
| Wire | `CAN.dll` → `serial_uat.dll` `UAT3:` at 230400 bps → VCAN sub-microcontroller | bytes on a 16550-like UART | transport VERIFIED; messages OBSERVED in the emulator (§2a) |

The SH-4 is **not** the CAN node for the vehicle bus; the sub-microcontroller
is, and the SH-4 sees decoded frames (C-6416, now OBSERVED-for-structure).
The list of ids the sub-microcontroller passes on is not its own: the card
programs register it at every start (§2a, C-10712). `Vehicle.exe` has no CAN
or UART imports; it only opens the `CAN1:` prefix. The clients of `CAN1:`
are three managers in `Vehicle.exe`, `Consult.exe` and the kernel's
`Antitheft.exe` (§7).

Modules and entry points:

| Module | ROM | VA / code size | Role |
| --- | --- | --- | --- |
| `CAN.dll` | B | `0x03b40000`, 91 666 B code | `CAN1:` stream driver, owner of `UAT3:` |
| `Vehicle.exe` | A | `0x00010000`, 405 386 B code | VCAN dispatcher: registers 22 receive ids, 3 cyclic frames, 2 request channels |

`CAN.dll` has 11 exports: `CAN_Init 0x03b431f4`, `CAN_Open 0x03b43290`,
`CAN_Close 0x03b432d0`, `CAN_Read 0x03b43310`, `CAN_Write 0x03b43350`,
`CAN_Seek 0x03b43390`, `CAN_IOControl 0x03b43440`, `CAN_PowerUp 0x03b433d0`,
`CAN_PowerDown 0x03b43408`, `CAN_Deinit 0x03b43504`, `DllEntry 0x03b43194`.
The CE registry publishes `CAN1:` from key `Launch/default/CAN`
(`Dll=CAN.dll`, Order 1, AppLaunch id `0x16`). `Vehicle.exe` opens it in
`fn 0x00032120` with `GENERIC_READ|GENERIC_WRITE` (`0xc0000000`), share 3,
`OPEN_EXISTING`, and calls `DeviceIoControl` on that handle. No module imports
`CAN.dll` by name (C-6450).

## 2. Wire transport on `UAT3:` (established facts)

- `fn 0x03b4c1e0` opens `L"UAT3:"` (literal `0x03b41b44`) with
  `CreateFileW` (import stub `0x03b5461c`), `0xc0000000`, share 0,
  `OPEN_EXISTING`, flag `0x80` — VERIFIED.
- The default bit rate passed to that open is **230 400**: the u32
  `0x00038400` at `0x03b511f0` is written into the context at `0x03b51090`
  and reloaded at `0x03b5115a` before the call to `fn 0x03b4c1e0` at
  `0x03b51168` — VERIFIED. The debug menu also offers 115 200 and 57 600
  (strings `0x03b42484`, `0x03b4249c`); which value is selected at boot is
  UNKNOWN.
- Serial configuration uses `GetCommState`/`SetCommState`/`SetCommTimeouts`/
  `PurgeComm` in `fn 0x03b4bce8`; the DCB baud field is at struct `+64`,
  byte size/parity/stop bits at `+68/+72/+76` — OBSERVED (values not pinned).
- Raw RX is `COREDLL!ReadFile` called only from `fn 0x03b4b90c` into a ring
  buffer in the context (capacity `+96`, write pointer `+100`, total `+104`,
  flags `+112/+116`, overflow `+0x84`). Raw TX is `WriteFile` in
  `fn 0x03b4b9ec`. Event-driven RX uses `SetCommMask`/`WaitCommEvent`/
  `GetCommModemStatus` in `fn 0x03b4bbac` — OBSERVED.
- `fn 0x03b4c078` and `fn 0x03b4c15c` build the manager objects and store
  the read/write/event callbacks in their vtables (`read = fn 0x03b4b994`,
  `write = fn 0x03b4ba60`, `event = fn 0x03b4bbac`, dispatcher
  `fn 0x03b4bea0`, line config `fn 0x03b4bce8`) — OBSERVED.
- A debug read path in `fn 0x03b476b0` issues a request with command
  `0x01f5`, a variable `len`, and a 16-byte staging buffer, then prints
  `GDIC_DOCAN2[0x%x]:ReadReq[len=%d]` (literal `0x03b419f0`). Variable-length
  records and a command code therefore exist — OBSERVED.
- Named sub-CPU command classes in the debug menu: `SEQUENCE_CMD`,
  `RX_RESPONSE_CMD`, `TX_RESPONSE_CMD`, `DATA_RECV_CMD`, `LOADING_CMD`,
  `DEBUGGING_CMD` (literals `0x03b42944`–`0x03b429ac`); high-nibble switch
  values `0x2/0x4/0x5/0x6/0x7/0x9` in the debug display — OBSERVED.
- `CAN.dll` also opens `GPI1:` and sends IOCTL `0x80092064` (candidate:
  sub-CPU reset, not proven) — OBSERVED.

### What is still not known about the wire

The static search for the framing failed (C-7469, retracted): there is no
`CHECKSUM`/`FRAME`/`HEADER` string, and the ring parser is reached only
through vtables. The messages below come from the other side, an emulator
whose sub-CPU model the stock driver accepts. Not known: the real
sub-microcontroller's own rules (how many ids it accepts, whether it refuses
an id to send), the meaning of most parameter bytes, and the bit rate chosen
at boot. **A capture on the real unit has not been made.**

## 2a. Link messages (emulator, M1.68)

Source: `-d guest_errors` trace of neutrinus/leaf-hu-emulator (`master`
af18b9f + cfebabe), EU 2011 card on the anonymous unit flash; each line is
one message body. The framing around a body is the model's
(`hw/misc/clarion_scpu.c`): `10 02`, body with `10` doubled, `10 03`, one
check byte (XOR of everything after `10 02`); each side answers a good frame
with `10 06`. The driver in these runs is the unit kernel's own `CAN.dll`
(NK1, vbase `0x03dc0000`), a different build from the card's ROM B copy that
§1–§5 read; it completes its start-up against the model.

| Body | Direction | Meaning | Status |
| --- | --- | --- | --- |
| `23` | SH-4 → sub-CPU | first message after start | OBSERVED |
| `24 …` | sub-CPU → SH-4 | version block (the model sends its own text) | OBSERVED |
| `25`, `61 03` | SH-4 → sub-CPU | follow the version block; meaning unknown | OBSERVED |
| `54 31 00 05 03` + 3 × (id 2 B, length 1 B, data 8 B, 3 B) | SH-4 → sub-CPU | set up the cyclic frames `0x5FA`, `0x5FC`, `0x5FB` | OBSERVED (C-10714) |
| `55 31` + 3 × (id 2 B, data 8 B) | SH-4 → sub-CPU | new data for the cyclic frames, every 500 ms | OBSERVED |
| `41 c f 00 cy idH idL ff×8 t1 t2` | SH-4 → sub-CPU | register a receive id; `c` class digit `30`–`33`, `f` `31` for a signal frame and `30` for a request channel, `cy` cycle, `t1 t2` two class-3 bytes | OBSERVED, 25 ids (C-10712, C-10713) |
| `41 c f 00 cy 00 idH idL` | sub-CPU → SH-4 | the model's answer to a registration | model |
| `65 idH idL n len data…` | sub-CPU → SH-4 | a received frame | OBSERVED (accepted by the guest) |
| `51 30 00 idH idL data[8]` | SH-4 → sub-CPU | send one frame with this id | OBSERVED (C-10715) |
| `51 30 00` | sub-CPU → SH-4 | the model's answer to a send | model |
| `62` | SH-4 → sub-CPU | every 3 s | OBSERVED |

The 25 registered ids equal the static tables of `Vehicle.exe` and
`Consult.exe` (`vcan_reg.py trace --image`: PASS). The emulator's trace
prints `xx` for data bytes 1–5 of every `65` message and of a `51` message
whose data starts with `24`; that is the emulator hiding a vehicle code of
the antitheft exchange, not something on the link.

## 3. Decoded frame grammar (established)

`fn 0x03b4e194` lays out a CAN-message object; the format strings
`RecvData[0x%02x]…` (`0x03b41c68`) and `can_id = 0x%x` (`0x03b41cd8`) are
referenced from that function:

| Field | Offset in object | Width | Status |
| --- | --- | --- | --- |
| flags | `+0`, `+4` | u32 | OBSERVED |
| 8 data bytes | `+8`…`+0x0f` | 8 × u8 | VERIFIED |
| `recv_size` | `+0x10` | u32 | VERIFIED |
| `can_id` | `+0x14` | u32 | VERIFIED |
| `Filter[8]` | `+0x18`…`+0x2f` | 8 × u8 | OBSERVED |
| diag / power / cycle / notice | `+0x20`…`+0x23` | 4 bytes | OBSERVED |
| `recv_cnt` | `+0x58` | u32 | VERIFIED |

`fn 0x03b43bc0` builds a 60-byte (`0x3c` stride) application-facing record
from typed input records: a type byte selects cases 1/2/3/4, eight payload
bytes are written to `+16`…`+23`, and the output pointer advances by `0x3c`.
This is the shape `Vehicle.exe` consumes through `CAN1:` IOCTLs — OBSERVED.
It is a *decoded-layer* frame, not the `UAT3:` wire format.

## 4. Vehicle signals

`Vehicle.exe` has name strings for 17 frames, the block at VAs
`0x022160`…`0x022408` (sec0) — VERIFIED. It registers more: 22 receive ids,
3 cyclic transmit frames and 2 request channels (table at `0x00074600`,
C-10711); `Consult.exe` adds `0x747`. Full list and consumer analysis are in
[`vehicle.md`](vehicle.md) §3; the 17 named ones:

`0x180 ECM_TorqueControl_RN1`, `0x260 VCM_HMI_GeneralData4`,
`0x280 CLUSTER_BasicInfo_1`, `0x354 Brake_GeneralData`,
`0x355 CLUSTER_BasicInfo_2`, `0x35D BCM_SystemControl`,
`0x421 ATCVT_to_MMI_RN1`, `0x50D VCM_HMI_GeneralData1`,
`0x510 VCM_HMI_GeneralData2`, `0x54A Aircon_GeneralStatus1_ITM`,
`0x54B Aircon_GeneralStatus2_ITM`, `0x5B3 VCM_HMI_GeneralData3`,
`0x5C0 LBCMSG5`, `0x5C5 CLUSTER_GeneralStatus`,
`0x5EB VCM_ChargeHistoryData1`, `0x60D BCM_GeneralStatus7`,
`0x625 USM_GeneralStatus`.

The five signals requested by M8.H49, with a VA per row:

| Signal | Frame / source | Setter / literal VA | Payload byte | Scale / kind | Consumer | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Speed | `0x280 CLUSTER_BasicInfo_1` | `0x00023b9c` (`Set VehicleSpeed_CLUSTER (copy)`), `u16` read at `0x00067be0`/`0x00067c2c` | **UNKNOWN** | `0.1[km/h]` (`0x000249dc`, also `1[km/h]`) | speedometer, `DriveComputerCC` | id/scale VERIFIED, byte OBSERVED |
| Reverse | no frame in the 17 carries a reverse name; `0x421 ATCVT_RangeIndication` is a gear-range enum | probe label `0x00021460` (`Navi Reverse`) only | UNKNOWN | UNKNOWN | positioning / probe | **negative**: no decoder found (agrees M8.H28, C-7259) |
| Ignition / ACC | not one of the 17; HVAC message `MSG_TYPE_VCAN_IGN_STATUS` | `0x0001a0e7`, `0x00015a5c` (`8:IGN_STATUS`), `0x000204ec`/`0x00020514` (`VPRB_EVT_IGN_ON/OFF`) | UNKNOWN | flag / enum | `EvTimerCC`, `HvacCC`, CRM | OBSERVED |
| Illumination / lights | `0x60D BCM_GeneralStatus7`, `0x35D BCM_SystemControl` | `0x00022430` (`Set LowBeamStatus`), `0x00022454` (`Set HighBeamStatus`), `0x00022408` (RearDefrost) | UNKNOWN | flag | `ComfortCC`, lamp screens | OBSERVED (arbitration with `kepdrv`'s `CApi_GetCurrentIlluminationMode` unknown) |
| State of charge | `0x5B3 VCM_HMI_GeneralData3` (`HiVoltBattery_Real_Capacity`), `0x5C0 LBCMSG5` | `0x00023024`, `0x000175c0` (`target_charge_soc = %d`), `0x0001bdd8` (`DrivengRange`) | UNKNOWN | unknown (`%d`) | `EvNoticeCC`, `DriveComputerCC` | OBSERVED |

Only **speed** has a verified unit/scale. No frame-byte offsets were
recovered for the other four; a peer must not claim them.

## 5. What a peer can and cannot do today

Can encode from this page: the registered ids and their classes, the decoded
object layout, the 60-byte application record, the 230 400 bps default, the
link messages of §2a as the emulator's model speaks them, a diagnostic
request to the unit (§8). Cannot encode: the signals' byte offsets beyond
what `vehicle.md` lists, the real sub-microcontroller's limits, runtime
bit-rate selection. A frame injected through the emulator's `vcan-rx`
property reaches `Vehicle.exe` through the `65` message; whether the guest
*used* a value needs its own check (a screen, a log line).

## 6. Reproduction

```bash
python3 tools/cerom.py --image-start 0x3e00200 archive/head256.img exports CAN.dll
python3 tools/sh4xref.py archive/head256.img CAN.dll --image-start 0x3e00200 --to 0x03b41b44
python3 tools/sh4dis.py archive/head256.img CAN.dll --image-start 0x3e00200 --va 0x3b4c1e0 --count 40
python3 tools/sh4dis.py archive/head256.img CAN.dll --image-start 0x3e00200 --va 0x3b51090 --count 8
python3 tools/sh4dis.py archive/head256.img CAN.dll --image-start 0x3e00200 --va 0x3b4e194 --count 100
python3 tools/sh4dis.py archive/head256.img Vehicle.exe --image-start 0x200200 --va 0x32120 --count 30
python3 tools/ce_drivers.py archive/head256.img --image-start 0x3e00200 --markdown | grep -i CAN
python3 tools/vcan_reg.py table archive/head256.img
python3 tools/vcan_reg.py ioctls archive/head256.img --nk1 firmware/unit-flash/nk1-QY7200ND.bin
python3 tools/vcan_reg.py trace qemu.log --image archive/head256.img   # an emulator log made with -d guest_errors
```

## 7. `CAN1:` control codes (M1.68)

Names are the debug strings whose literal sits beside the code
(`vcan_reg.py ioctls IMG --nk1 firmware/unit-flash/nk1-QY7200ND.bin`).

| Code | Name | Where the name comes from | Status |
| --- | --- | --- | --- |
| `0x80202000` | `IOCTL_CAN_SET_DEFDCB` | group of three beside three names, in order of use (`Vehicle.exe`, `Antitheft.exe`) | OBSERVED |
| `0x80202004` | `IOCTL_CAN_REG_SETTINGS` | same group | OBSERVED |
| `0x80202008` | `IOCTL_CAN_REG_NOTICE` | same group; input `0x90` bytes in `Antitheft.exe` | OBSERVED |
| `0x8020200c` | `IOCTL_CAN_STARTDEV` | `Vehicle.exe` `0x00031c54`, `0x00032510` | VERIFIED |
| `0x80202010` | `IOCTL_CAN_STOPDEV` | `Antitheft.exe` `0x00013fc0` | VERIFIED |
| `0x80202014` | `IOCTL_CAN_READ` | `Antitheft.exe` `0x00014098` | VERIFIED |
| `0x80202018` | `IOCTL_CAN_WRITE` | `Antitheft.exe` `0x00014198`; `Vehicle.exe` `0x0003a630` beside `VCAN MGR_Diag / send error` | VERIFIED |
| `0x8020202c` | `IOCTL_CAN_SET_DIAGMUX` (name by its pair, no string) | `Consult.exe` `fn 0x0001deb4`: passes on `0x50A` byte 1 bit 4; read back with `0x80202030`, gates the Comfort dialogue | VERIFIED (L4, C-10730) |
| `0x80202030` | `IOCTL_CAN_GET_DIAGMUX` | `Consult.exe` `0x00019cec` | VERIFIED |
| `0x80202038` | `IOCTL_CAN_GET_DIAGRESULT` | `Consult.exe` `0x0001b200` | VERIFIED |
| `0x80202040` | `IOCTL_CAN_CLEAR_DIAG` | `Consult.exe` `0x0001b2e4` | VERIFIED |
| `0x80202070` | `IOCTL_CAN_WRITE_CYCLE` | `Vehicle.exe` `0x000340dc`, `0x00034180` | VERIFIED |
| `0x80202020`, `0x80202028`, `0x80202034` | unknown | no name string | UNKNOWN |

A client opens `CAN1:`, sets defaults, registers its ids (settings, then
notice), starts each device, waits for the receive event and reads; it sends
with `IOCTL_CAN_WRITE`. `Vehicle.exe`'s send routine `fn 0x0003a558` passes a
12-byte input (device id byte at +0, buffer pointer at +4, size 1–8 at +8)
and a 4-byte output (C-10717).

Registration, as far as our own client needs it (M1.70, L4;
`tools/leafdash/candrv.h`): `SET_DEFDCB` takes the channel type (1 broadcast,
2 diagnostic) and returns a 60-byte settings block. A diagnostic channel has
the request id at +8 and the answer id at +12; a broadcast channel has the id
at +12. `REG_SETTINGS` returns the device number, `0xff` when the id is taken.
A diagnostic channel carries whole messages: the driver does the ISO-TP
framing and asks for one frame at a time, `30 01 00` (C-10741). Ids outside
the stock set are accepted by the driver (C-10742).

## 8. The unit as a diagnostic server (emulator, M1.68)

`Consult.exe` registers request id `0x747` and answers on `0x767` (id table
`0x0001662c`). The same requests are answered on the vehicle CAN (through the
`51` message of §2a) and on the unit's second CAN (RCAN mailbox 1 receives,
mailbox 31 sends). Multi-frame answers follow ISO 15765-2: first frame, then
the rest only after a flow control frame `30 00 00`; a flow control frame
0.19 s or 0.54 s after the first frame was accepted, one 2.23 s after it was
not.

| Request | Answer | Note |
| --- | --- | --- |
| `10 C0`, `10 81` | `50 C0`, `50 81` | session |
| `3E 01` | `7E` | tester present |
| `21 01` | `61 01 10` | |
| `21 82` | 106 bytes `61 82 …` | 16 frames |
| `21 83` | 26 bytes `61 83 …` | the text part is the part-number suffix of the product block |
| `19 02 09` | `59 02 09` + four records `D3 10 49 08`, `D0 00 01 09`, `D2 44 02 09`, `D2 1F 04 09` | U1310, U1000, U1244, U121F, all in the service manual's list for the AV control unit |
| `14`, `21 81`, `21 84` | `7F .. 12` | refused |
| `1A 81`, `22 F1 90` | `7F .. 11` | not supported |

The manual names the four codes "CONTROL UNIT (AV)", "CAN COMM CIRC", "GPS
ANTENNA CONN" and "CONTROL UNIT" (AV-62). Claims: C-10715, C-10716.

Claims: C-7460–C-7469 (C-7469 retracted by C-10713), C-10711–C-10717,
C-10740–C-10744.
Experiments: `docs/experiments/EXP-2026-11-22-M8.H49-can-uart.md`,
`docs/experiments/EXP-2026-12-24-M1.68-vehicle-can-access.md`.
