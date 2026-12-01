# HHKB Studio stock firmware — offline audit, 2026-12-01

Hardware: user's ANSI PD-ID100B Studio. Chip marking reported by user:
STM32L433RCT6. This investigation accessed files only; it did not access USB,
SWD, or change the board. Native `arm-none-eabi-objdump` worked on macOS arm64;
Docker was unnecessary.

## Main findings

1. The stock update has **six sections**, not two: MAIN, BT, TP1, TP2, TP3, TP4.
2. The STM32 application's linked/vector base is **0x08008400**, supported by
   reset-handler control flow and an explicit VTOR write in startup code.
3. The outer section check value is an **additive byte sum**, not the previously
   assumed CRC. It matches all 12 sections across the ANSI and JIS stock files.
4. This update is **not a verified full-flash recovery backup**. It does not
   supply a straightforward STM32 image of the area below 0x08008400. The exact
   vendor bootloader/metadata split and recovery protocol remain unverified.

## Inputs preserved

Original directory: `/Users/bo/hhkb-backup/studio-research/stock/`

- `PD-ID100_B009_US.bin`: 270752 bytes; SHA-256
  `712f7ec50d96438059de887b32f0583088f4e1ed34108e91dc5797ba6dbdef7a`.
- `PD-ID120_B209_JP.bin`: reference only; user does not own JIS Studio hardware.
  SHA-256 `52717ab6a5c9bf0032dbfdb4f4b1fb39e7eed5cea771f913c6f77f76e97627b4`.

The parser extracts copies into `ansi/` and `jis/`. It never modifies the inputs.

## Outer container structure

Each section has a 16-byte header:

| Header bytes | Observed interpretation |
| --- | --- |
| 0–3 | ASCII tag, padded with spaces |
| 4–9 | Zero-padded big-endian numeric value equal to the sum of payload bytes |
| 10–11 | Metadata, semantics not established |
| 12–15 | Big-endian payload length |

After each payload, 0xFF bytes align the next section to a 16-byte boundary.
After the sixth section, a 32-byte trailer contains a 16-byte NUL-padded model
string and a 16-byte NUL-padded release string.

The field at 4–9 may internally be reserved bytes plus a narrower checksum
integer; the supplied images do not distinguish that from a 48-bit field.
What is verified is the exact numeric equality, not the original C structure.

ANSI section layout (file offsets, **not device programming addresses**):

| Tag | Header offset | Payload offset | Payload bytes | Sum | Metadata |
| --- | --- | --- | --- | --- | --- |
| MAIN | 0x00000 | 0x00010 | 92750 | 0x905d55 | 0224 |
| BT | 0x16a60 | 0x16a70 | 74680 | 0x74a2d8 | 0201 |
| TP1 | 0x28e30 | 0x28e40 | 26040 | 0x153717 | 1200 |
| TP2 | 0x2f400 | 0x2f410 | 25611 | 0x14ded8 | 2200 |
| TP3 | 0x35820 | 0x35830 | 25754 | 0x14fa97 | 3200 |
| TP4 | 0x3bcd0 | 0x3bce0 | 25754 | 0x14fa2b | 4200 |

Trailer at 0x42180: `PD-ID100B`, `B009`.
MAIN and BT differ between ANSI and JIS; all four corresponding TP payloads
are byte-identical. Per-section hashes are recorded in the extracted manifests.

## STM32 linked address: strong static evidence

MAIN starts with initial SP `0x20000800`, reset vector `0x080086c1`.
When loaded at **0x08008400**:

- Payload offset 0x2c0 maps to reset code at 0x080086c0. Its instruction `e76e`
  branches to normal startup at 0x080085a0 (payload offset 0x1a0).
- Startup initializes MSP/PSP, interrupt vectors, FPU access, data and BSS.
- At 0x080085ae it loads the literal at 0x08008690; that literal is
  **0x08008400**. It constructs **0xe000ed08** (SCB_VTOR) in r1 and writes
  the value there at 0x080085b8.
- The common exception vector 0x080086c3 reaches a small handler at
  0x080086c2, which calls the self-loop at 0x080086c6.
- The initialized-data source literal is 0x0801e840, inside the mapped image.
- The payload's mapped end is 0x0801ee4e, exclusive.

The previous Ghidra import at 0x08000000 and conclusions based on its reset
handler are invalid. The alleged dependence on bootloader-provided r4/r5/etc.
was a consequence of interpreting the wrong payload bytes as the reset handler.
Re-import at 0x08008400 before trusting old function names, cross-references,
or the earlier peripheral-enable decoding. Use an L433-appropriate register map.

This is a linked-image address deduction, **not a tested flashing recipe**.
The first 0x8400 bytes (33 KiB) of STM32 flash are not represented as a direct
prefix in MAIN. They may hold the vendor loader and metadata; their contents
and boundaries have not been read. The Classic/Hybrid bank layout must not be
applied to Studio.

## Other components

BT is 74680 bytes, not the rest of the entire container. It contains Nordic
firmware strings and a plausible Cortex-M vector table at payload offset 0x140
(SP 0x20008000; reset 0x00019375). The remaining 74360 bytes were saved as a
candidate application for analysis. Its wrapper, signing/init data, exact load
address, and whether the radio bootloader is included remain unverified.

TP1–TP4 are ASCII, CYACD-like row-based payloads; they are not Intel HEX.
All begin `0A48119A0000`. Each colon row decodes into a one-byte array number,
two-byte row index, two-byte big-endian data length, data, and one checksum byte.
For every row, the length is 64 and the byte sum including checksum is 0 mod 256.
There are respectively 182, 179, 180, 180 rows; array ID 0; first row 0x4a,
last row 0xff. They likely correspond to four gesture-pad controllers, but
the chip identity and mapping to physical pads are not yet verified.

## Recovery and protection

Two bootloaders must be distinguished:

- ST's factory system-ROM DFU loader is separate from programmable user flash.
- PFU's update/startup code, if in user flash, can be erased or overwritten.

A vendor bootloader dump would help reverse engineering and recovery, but it
is not an absolute prerequisite if a separately verified update/recovery path
can preserve it. We currently do **not** have that verified path.

The preceding DFU session enumerated 0483:df11, serial 20A2339A3432, internal
flash descriptor `0x08000000/0128*0002Kg` (256 KiB). A bounded 64-byte upload
attempt failed at SET_ADDRESS and saved zero bytes. Earlier notes report similar
failures. This is consistent with RDP protection; the actual RDP option-byte
value was not successfully read, so do not describe the exact level as a direct
register measurement. No erase/unprotect/write/reset was performed.

ST documents that Level 1 -> Level 0 regression erases flash (full/partial
according to protection configuration). Relocking cannot restore erased bytes.
RDP also restricts ROM-bootloader writes; the PFU updater running its own code
is not interchangeable with ROM DFU. Do not infer that DFU can safely write
because the official updater can update.

ST references:
- https://www.st.com/resource/en/reference_manual/dm00151940.pdf (RDP section)
- https://www.st.com/resource/en/application_note/an3156-usb-dfu-protocol-used-in-the-stm32-bootloader-stmicroelectronics.pdf

## What remains before any Studio write

Offline next steps: understand the official Studio updater's erase/write ranges,
validation/authentication and handoff; determine the vendor bootloader/metadata
layout and a recovery path if the application is damaged. Map peripheral wiring
and protocols from correctly based disassembly and verified hardware evidence.
Do not use the existing Classic/Hybrid flasher or change RDP on this Studio.

Reproduce container extraction without any hardware:

```bash
python3 inspect_studio_stock.py /path/to/PD-ID100_B009_US.bin --output /new/analysis-folder
```

The parser validates all section tags, lengths, byte sums, alignment padding,
and trailer length. It was run on both supplied stock images, and a deliberately
changed payload byte was correctly rejected. The parser is inspection-only;
there is no firmware-writing or device-access code.
