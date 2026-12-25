# EXP-2026-12-25: What can be plugged into the unit's USB (QY7, ZE0 2011)

- **Status:** done
- **Date:** 2026-12-25
- **Sample:** `us256.img` = first 256 MiB of
  `https://files.viaaq.eu/sd-images/LEAF_2011-2012_US.img`, SHA-256
  `70d945d823f93f04cae4e6c7113a723cae3a992ab7a6f9b24e94ce2e006a04da` (same as
  M8.E2's US256); `firmware/unit-flash/nk1-QY7200ND.bin`, SHA-256
  `b4b3542bb95d336c55ed11e1a4854be2c5f3dce1b60e074629d2b185f3b9fb00`
- **Tools:** Python 3; `tools/cerom.py` (modules, files, extract),
  `tools/nk_decomp.py files` (new `--kernel-image` option, this record),
  `tools/cehive.py`; GNU `strings`; `neutrinus/leaf-hu-emulator` at `af18b9f`
  (read only)
- **Claims:** C-10730–C-10736
- **Supersedes:** none
- **Superseded by:** none

## Question

Which USB devices does the ZE0 unit (QY7200ND + 2011 card) already drive in
normal mode, and what could be added, for use or for fun?

## Hypothesis

Exploratory. Expected from `head-unit.md`: one OHCI host with mass storage,
HID, the TCU serial class and iPod as clients. Falsifier: the client DLLs
named in the registry are not present in the ROMs that run in normal mode
(NK1 + image A).

## Inputs

| Item | Value |
| --- | --- |
| Image A (normal mode apps) | `us256.img`, `--image-start` default (0x200) |
| Build B (update mode kernel) | `us256.img`, `--image-start 0x3e00200` |
| Build C (test mode kernel) | `us256.img`, `--image-start 0x5200200` |
| NK1 (normal mode kernel, unit NAND) | `nk1-QY7200ND.bin`, `--image-start 0` |

## Method

1. **Sample and hash.** As above.
2. **Commands.**

   ```bash
   I=us256.img; N=firmware/unit-flash/nk1-QY7200ND.bin; S=/tmp/usb
   for s in 0x200 0x3e00200 0x5200200; do
     python3 tools/cerom.py --image-start $s $I modules | awk '{print $2}' \
       | grep -i -E 'usb|hid|msc|disk|fomab|com[dh]|ipod|bolero'; done
   python3 tools/cerom.py $N modules | awk '{print $2}'
   python3 tools/nk_decomp.py files $N --image-start 0 --kernel-image $I -o $S/nk1
   python3 tools/cehive.py $S/nk1/default.hv --grep usb
   python3 tools/cehive.py $S/nk1/default.hv --grep hid
   python3 tools/cehive.py $S/nk1/default.hv --keys | grep 'Drivers\\Launch'
   grep -E 'USB|HID|FATFS|PPP|NDIS' $S/nk1/ceconfig.h
   for m in Usb.exe BOLERODLL.dll Bolero.dll FOMAB.dll COMD.dll; do
     python3 tools/cerom.py $I extract $m -o $S/A/$m
     cat $S/A/$m/*.bin | strings -n 5 -e l; cat $S/A/$m/*.bin | strings -n 6; done
   grep -n 'usb-cdc-acm\|fomab\|tcu' ../leaf-hu-emulator/hw/sh4/clarion_qy7.c
   ```

3. **Controls.** Positive: `nk_decomp.py files` on NK1 with the card's nk.exe
   decodes all 7 compressed files with `r0 == rsize` (hives parse closed,
   `dangling 0`, 1,484 keys); `--src-skip 16` on `ceconfig.h` gives
   `r0=0xffffffff FAIL`. The module grep finds `UsbOhci.dll` in A, B-less and
   C, as the M1.36 census says. Negative: `USBMSC.DLL`, `USBDISK6.DLL`,
   `USBHID.DLL`, `KBDHID.DLL`, `MOUHID.DLL`, `CONSHID.DLL` are searched by
   module name in A, NK1, B and C.
4. **Scope.** US 2011 card (A, B, C) and the US unit's NK1. The EU 2011 card
   is covered only through the M1.36 census rows (`docs/research/rom-atlas.md`:
   same USB module set in A). No code was disassembled; roles come from
   module names, registry and strings. No hardware test.
5. **Falsifier.** As under Hypothesis.

## Observations

- **O1 (normal-mode USB modules).** NK1 (51 modules) has no USB module. Image
  A has `usbd.dll`, `UsbOhci.dll`, `FOMAB.dll`, `COMD.dll`, `COMH.dll`,
  `Usb.exe`, `UsbAudioCC.dll`, `iPodCC.dll`, `Bolero.dll`, `BOLERODLL.dll`.
  NK1's `Drivers\Launch` has `OHCI` and `Bolero`. No mass-storage or HID
  client DLL is in A or NK1. Build C (test mode) has `usbhid.dll` +
  `hidparse.dll`; build B has `hidparse.dll`; no 2011 build has
  `usbmsc.dll`/`usbdisk6.dll` (AZE0 build C has both, M1.36).
- **O2 (registry is ready for more).** NK1 `default.hv` has
  `Drivers\USB\LoadClients\Default\Default\3` → `USBHID.DLL`, `\8` →
  `USBMSC.DLL` (prefix `DSK`), `ClientDrivers\Mass_Storage_Class\6` →
  `USBDISK6.DLL` + `FATFS.DLL`, folder `USB Disk`, `\2` → UDFS (CD), and
  `Drivers\HID\LoadClients` `1_6` → `KBDHID.DLL`, `1_2` → `MOUHID.DLL`,
  `12_1` → `CONSHID.DLL`. `LoadClients\Default\255_255_255\Default` →
  `FOMAB.DLL`: every vendor-specific device goes to the TCU driver.
  `ceconfig.h` of NK1 sets `USBHOST`, `USBD`, `USBHID`, `HIDPARSE`, `FATFSD`,
  `TFAT`, `PPP`, `NDIS`, `SERIAL`.
- **O3 (the car's USB/iPod socket is not on the SoC).** `BOLERODLL.dll`
  carries `CCommandUsb::GetFolderList`, `GetFileList`, `USBPlay`,
  `GetUSBTagTitle` and the whole `CCommandIpod` set; `Bolero.dll` talks to
  the chip over I2C (`CRoseCtl::I2CReadStart`) with GPIO reset/request
  lines (`IOCTL_GPIO_ACCESS_BOLERO_RST/REQ`). With no mass-storage driver
  on the SoC (O1), the music stick and the iPod are read by the Bolero media
  chip, which sends the SoC only folder lists, tags and audio. The SoC never
  sees those USB devices.
- **O4 (what the SoC OHCI serves).** The TCU: `FOMAB.dll` parses CDC and
  3GPP functional descriptors and hands the interfaces to `COMD.dll` ("DCM
  on USB:", `COM3:`, CDC serial state, network connection, encapsulated
  command notifications) and `COMH.dll` (`COM4:`). `Telema.exe` dials over
  `COM3:` with `AT+CGDCONT` and PPP (M1.45). A has `ppp.dll`, `tcpstk.dll`,
  `ws2.dll`, `winsock.dll`, `ndis.dll`, `dhcp.dll`, `asyncmac.dll`,
  `unimodem.dll`, `tapi.dll`.
- **O5 (emulator).** `leaf-hu-emulator` `clarion_qy7.c` maps OHCI at
  `0xffe70400` with 2 ports and attaches `usb-cdc-acm` with `fomab=on`
  (property `tcu`, default on; `tcu-netdev` gives it a PPP network backend,
  upstream PR #41). Whether `Telema.exe` gets an IP address on QY7 was not
  run here.

## Result

The hypothesis is refuted in part: the registry names mass storage and HID,
but in normal mode only the TCU class runs on the SoC USB; the console
socket belongs to the Bolero chip. What can be added, in order of value:

1. **A device that looks like the TCU** (ESP32-S3 or RP2040 with TinyUSB,
   vendor class, CDC + 3GPP descriptors as FOMAB expects): becomes `COM3:`,
   answers AT and PPP, and gives the unit an IP link over the phone's
   hotspot or LTE. Uses: own data feed (weather, chargers, traffic), log
   upload, Home Assistant, remote screenshots, a serial link for our card
   programs (LEAFDASH). Test first in the emulator (O5). Needs a USB hub or
   the TCU slot if the real TCU stays.
2. **Mass storage on the SoC**: copy `usbmsc.dll` + `usbdisk6.dll` (AZE0
   build C) into image A; the NK1 registry already mounts `\USB Disk` with
   FATFS. Uses: CAN/GPS logs, screenshots, loading themes or POI without
   pulling the map card.
3. **HID**: `usbhid.dll` + `hidparse.dll` from 2011 build C plus
   `kbdhid.dll`/`conshid.dll` from a CE 5.0 build (not on any card checked).
   Uses: a rotary knob or macro pad for zoom/menus, a gamepad for parked
   games.
4. Not worth it on USB 1.1 full speed without drivers: cameras (UVC), USB
   audio, Wi-Fi dongles, a second Bluetooth adapter.

## Open

- Which physical socket of the unit carries the SoC OHCI and which the
  Bolero (the harness picture shows two mini-USB-like sockets).
- Exact descriptors FOMAB accepts (decompile `ParseUsbDescriptors`).
- Whether AZE0 `usbmsc.dll`/`usbdisk6.dll` load on the 2011 kernel (same CE
  5.0 SH-4, imports to check).
