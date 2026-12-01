# HHKB Studio official updater: offline audit

Date: 2026-12-01 (Pacific/Auckland). Scope: local Keymap Tool v1.1.2,
stock ANSI B009 container, and the supplied community source checkout.
**No updater execution or keyboard/USB access was performed by this audit.**
This is research, not a flashing procedure or a recovery guarantee.

## Inputs and reproducibility

- Supplied DMG: `updater/HHKBStudiokeymapTool_112ma.dmg`.
- Executable: `updater/extracted/pkg/HHKBStudiokeymapTool_112ma_ica.pkg/Payload/hhkb-studio-keymap-tool.app/Contents/MacOS/hhkb-studio-keymap-tool`.
- Bundle ID `jp.co.pfu.hhkb-studio-keymap-tool`, version 1.1.2.
- Universal executable has x86_64 and arm64 slices. SHA-256 of the full executable:
  `4862c02450e2dce27a34d5a6e90c8642bdc1fac111310f1f88d38ae471df776d`.
- Evidence in `updater/analysis-20261201/`: native `otool -arch arm64 -tvV`
  disassembly, `nm` symbols, demangled symbols, extracted function snippets,
  strings, and `inspect_constants.py`. The helper only reads the executable file;
  it does not load the app or communicate with hardware. Native macOS tools suffice.
- Earlier report and memory preserved there as `report-before-correction.md`
  and `memory-before-updater-correction.md`. Those snapshots contain superseded claims.

## Corrections to the earlier report

1. `commandE0FirmupModeChange` is an old function name, **not evidence that the
   transmitted command is E0**. Its static UInt8 array contains **0B 02**.
2. HID usage and usage page were reversed. Normal matching is page **FF60**,
   usage **0061**; PFU boot matching is page **FF00**, usage **0001**.
3. Offsets such as `[array, #0x20]` are Swift array storage offsets. They are
   **not a 32-byte on-wire prefix**. The start command has 11 logical bytes.
4. A `CRC16` class symbol does not establish a CRC16 checksum on firmware
   transfers. The examined finish command uses an **8-bit additive byte sum**.
5. MAIN's requested destination is confirmed, but the **device's erase bounds,
   bootloader protection and recovery behavior remain unverified**. The host
   destination alone cannot establish that the bootloader is never erased.
6. Capturing traffic while performing a firmware update is not a read-only
   experiment: the capture is passive, but the update still writes the board.
7. “Read the Firmware” opens a firmware file, according to the bundled English
   `Help/topics/hhkbtool_studio/topic/firmware_update.html`. It is not a flash dump.

## Confirmed MAIN destination and host command construction

All addresses below are virtual addresses in the app's arm64 slice. Bytes are
logical arrays before USB transport framing/padding; do not use them as a ready
flasher specification.

| Stage | Function address | Verified construction |
| --- | --- | --- |
| Enter update mode | 0x10004df50 | Static array at 0x10015bfd0: count 2, bytes `0B 02` |
| Start | 0x10004e0e8 | `F7 31 CE type address[4] size[3]`; address and size big-endian |
| Send | 0x10004eb30 | Prefix `F7 33 CC type`; three-byte field at indices 4–6, byte at 7, data from 8; complete sequencing/transport not audited |
| Finish | 0x10004feb0 | `F7 34 CB type sum8`, where sum8 = sum of supplied firmware bytes modulo 256 |
| Exit | 0x100050678 | `F7 63 9C type` |

`writeMCU` at 0x10005bdb0 calls start/send/finish/exit with **type 0**:
start call at 0x10005bebc, send at 0x10005bf2c, finish at 0x10005bf64,
exit at 0x10005bf7c. The start function selects **0x08008400** for type 0.
This independently corroborates the MAIN vector/startup evidence from the
stock-file analysis. B009 MAIN has 92750 bytes (0x16a4e), so the constructed
logical start message is `F7 31 CE 00 08 00 84 00 01 6A 4E`.
This is documentation, not authorization to send it.

Type 1 selects address **0x00019000**. This is consistent with the candidate
radio application vectors, but its wrapper conversion and full call sequence
still need tracing. Do not apply a STM32 flash address to BT or TP data.

MAIN's mapped payload ends at **0x0801ee4e exclusive**. The first 0x8400 bytes
of STM32 flash are not supplied as a direct MAIN prefix in the stock file.
Their precise bootloader/metadata boundaries remain unknown. No verified
bootloader backup or full-flash restore image has been recovered.

The finish sum is visible at 0x10004ffb4 (add), 0x10004ffb8 onwards (reduce
by 256), and 0x100050004 (write byte 4). It is separate from the outer container's
full additive sums. No claim is made here about every other component's checksum
or device-side authentication.

## Internal size constants

HHKBDriver initialization at 0x10005e6a8 copies constants from 0x10010da40
onwards. Named field offsets and values recovered by `inspect_constants.py`:

| Field | Object offset | Value |
| --- | --- | --- |
| GET_FIRMWARE_LENGTH_HEADER | 0x58 | 5 |
| GET_FIRMWARE_LENGTH_DATALENGTH | 0x60 | 1 |
| GET_FIRMWARE_LENGTH_DATANUMBER | 0x68 | 2 |
| GET_FIRMWARE_MAX_DATALENGTH | 0x70 | 58 |

These are internal constants, not a completed reconstruction of packet length,
report ID, padding, or bytes-per-write. Their names must not override the actual
send-function instructions when completing the protocol analysis.

## USB matching and recovery indications

PFU VID **04FE** appears in both normal/boot matching call sites. In
`communicateNormal`, 0x10005c930–0x10005c948 passes usage 0061 and page FF60.
`seekHHKBInBootMode`, 0x1000549d4–0x1000549ec passes usage 0001 and page FF00.
Although parameter names are confusing, the USB driver constructs the dictionary
with `DeviceUsage` and `DeviceUsagePage`; the boot implementation's dictionary
stores are at 0x1000e81f8–0x1000e8230. Product IDs are passed in; this audit has
not established their values or where every supported ID originates.

The app contains boot-firmware-running and Bluetooth-corruption recovery paths.
The English warning says a failed update should be followed by updating the
firmware. This shows intended recovery support; it does **not** prove survival
of a custom image, mass erase, changed option bytes, or a damaged PFU loader.
The follow-up HANDOFF-AUDIT.md traces `isMCUDestroy` to host progress
calculations; no wire erase flag was found in the send function.

PFU HID update mode is distinct from STM32 ROM DFU (0483:df11). Nothing in this
host analysis changes the earlier failed protected-read result or makes
unlocking safe. No unlock, relock, reset, boot-mode switch, or write was attempted.

## Community keymap source: scope, not a bootloader dumper

`updater/yuja-studio-tools/src/cli.rs` implements profile/keymap operations with
32-byte messages: 02 get, 03 set, 12 read-data, 13 write-data. For data commands,
indices 1 and 2 hold a big-endian 16-bit address, index 3 the length, and data
starts at 4. Its chosen chunk size is 26 (source comment questions 28).
This is evidence of profile access, not arbitrary physical flash reads.
The name for query 1003 is itself marked uncertain in that source.
The ReadProfile command can switch profiles when an index is supplied, so it
must not be assumed to leave settings untouched. No community tool was run.

## Remaining questions before considering custom firmware

- Complete USB framing, send sequencing, acknowledgments, timeouts, component
  mapping, and validation/authentication paths.
- Device-side erase range enforcement, metadata layout and protection of PFU's
  loader. Host analysis cannot answer all of these without the loader code.
- A recovery path independent of a working custom application, verified without
  risking the only board. A stock update package alone is insufficient evidence.
- BT wrapper and TP controller handoff; preserve every original component.

Continue with offline disassembly and file analysis. No live update or protection
change is part of this task.

## Follow-up: application handoff traced

See `../analysis-20261201/HANDOFF-AUDIT.md` for the 0B 02 dispatcher and
pre-reset SRAM markers, the distinct mode-1 path, and the host-progress use
of isMCUDestroy. Stock MAIN descriptor PID is 0016; boot PID remains unknown.
These findings do not establish device erase bounds or broken-app recovery.
