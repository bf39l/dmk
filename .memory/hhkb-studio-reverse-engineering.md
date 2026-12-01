---
name: hhkb-studio-reverse-engineering
description: Studio PD-ID100B research — six-section stock container, additive sums, STM32 application linked at 0x08008400, protected readout and unverified recovery
type: research
---

# HHKB Studio reverse engineering

Last corrected: **2026-12-01 (Pacific/Auckland)** after offline inspection of both
stock images. User owns **ANSI Studio PD-ID100B**, not JIS Studio. User's priority:
**do not brick the board; gather information before any firmware writes**.

## Evidence and preserved history

- Full report, manifests, extracted sections, reproducible offline parser and
  correctly based disassembly:
  `/Users/bo/hhkb-backup/studio-research/analysis-20261201/RESEARCH.md`.
- Original memory before corrections (historical, contains superseded claims):
  `/Users/bo/hhkb-backup/studio-research/analysis-20261201/memory-before-20261201.md`.
- Original stock files remain unchanged under
  `/Users/bo/hhkb-backup/studio-research/stock/`.
- No hardware was accessed during this stock-file analysis. Native Arm objdump
  worked on macOS arm64; Docker was not needed.

## Important corrections to earlier notes

1. **MAIN is linked at 0x08008400, not 0x08000000.** Startup explicitly loads
   0x08008400 into SCB_VTOR. Reset vector 0x080086c1 maps to payload offset
   0x2c0, whose branch reaches normal startup at 0x080085a0. The previous
   Ghidra import at 0x08000000 mislocated functions; the alleged reset-handler
   dependency on preloaded registers is not valid evidence of a handoff ABI.
2. The container has **MAIN, BT, TP1, TP2, TP3, TP4**, not just MAIN and BT.
   BT is 74680 bytes, not all remaining bytes through the file trailer.
3. The outer check value is **sum(payload bytes)**, not an unknown CRC. Header
   bytes 4:10 interpreted big-endian equal that sum for all six sections in
   both files. The old interpretation of header bytes 4:8 as `0x90000000` and
   8:12 as a checksum split one field incorrectly.
4. The stock update is **not a verified full-flash/bootloader recovery image**.
   A bootloader backup is useful, but an independently verified recovery/update
   path that preserves it could also suffice. Neither is currently established.
5. Do not claim SWD reads have “zero brick risk,” that an unlock preserves data,
   or that ROM DFU writes must work because PFU's updater works. Those were
   unsafe assumptions in the old notes.

## Stock file structure

ANSI `PD-ID100_B009_US.bin`: 270752 bytes, SHA-256
`712f7ec50d96438059de887b32f0583088f4e1ed34108e91dc5797ba6dbdef7a`.
JIS reference `PD-ID120_B209_JP.bin`: SHA-256
`52717ab6a5c9bf0032dbfdb4f4b1fb39e7eed5cea771f913c6f77f76e97627b4`.

Per-section header: tag [0:4], byte-sum numeric encoding [4:10], unidentified
metadata [10:12], big-endian payload length [12:16]. The sum field may be
reserved bytes plus a narrower integer; exact original type is not proven.
Payloads are followed by 0xFF alignment to the next 16-byte boundary.

| Tag | ANSI header offset | Payload bytes | Sum | Metadata |
| --- | --- | --- | --- | --- |
| MAIN | 0x00000 | 92750 | 0x905d55 | 0224 |
| BT | 0x16a60 | 74680 | 0x74a2d8 | 0201 |
| TP1 | 0x28e30 | 26040 | 0x153717 | 1200 |
| TP2 | 0x2f400 | 25611 | 0x14ded8 | 2200 |
| TP3 | 0x35820 | 25754 | 0x14fa97 | 3200 |
| TP4 | 0x3bcd0 | 25754 | 0x14fa2b | 4200 |

Trailer at file offset 0x42180 is 32 bytes: NUL-padded model `PD-ID100B` and
release `B009`, each in a 16-byte field. These file offsets are not device
flashing addresses. MAIN/BT differ between ANSI and JIS; TP1–TP4 respectively
match byte-for-byte between the two stock packages.

## Main application and boot region

- Initial SP 0x20000800; reset vector 0x080086c1.
- Confirmed linked/vector base 0x08008400; mapped payload end 0x0801ee4e
  (exclusive). Evidence and annotated startup are in the report/disassembly.
- The area below 0x08008400 (33 KiB) is not included as a direct MAIN prefix.
  Vendor bootloader/metadata placement within that area remains unverified.
- Do not apply the Classic/Hybrid 0x08010000 Bank 2 flashing arrangement.
- Prior Ghidra function addresses, reset interpretation, and peripheral-enable
  decoding must be redone at the correct base with an L433 register map.

## Other firmware components

- BT contains Nordic-related strings and a plausible vector table at offset
  0x140: SP 0x20008000, reset 0x00019375. The trailing 74360 bytes are a
  candidate radio application. Wrapper, signing/init data and radio bootloader
  coverage are not yet established.
- TP payloads are ASCII row records resembling CYACD, **not Intel HEX**.
  Header `0A48119A0000`; 64-byte rows; row checksums all validate (sum including
  checksum = 0 modulo 256). Row counts TP1–TP4: 182,179,180,180. Likely four
  gesture-pad controllers; exact chip and physical mapping still unverified.

## MCU and hardware evidence

- User read U4 marking as **STM32L433RCT6** (Cortex-M4F), not L072/L476.
- The earlier notes identify 256 KiB flash / 64 KiB SRAM. DFU advertises
  128 × 2 KiB internal-flash pages, corroborating 256 KiB.
- L433-specific peripheral details should be checked against its datasheet;
  previous “USB OTG FS” and AES claims were not verified and should not be reused.
- PCB photos: `.memory/hhkb-studio/IMG_9876.HEIC`, `IMG_9877.HEIC`, `IMG_9878.HEIC`.
  Historical OCR: `PFU Mocho KB US V1.3`, `2023/02/10`, `27-050-0768-103S`.
- User has a clone ST-Link. Prior SWD connection failed; exact cause unresolved.
- Prior candidate SWD pads: TP32/TP38 for PA13/SWDIO, TP35 for PA14/SWCLK.
  **Not fully verified:** PA13 pin 46 is adjacent to ground pin 47. The old
  notes explicitly questioned whether TP32 is actually ground. Do not connect
  or drive these pads based only on the old mapping.

## DFU/read protection and recovery status

- User booted Studio into ST ROM DFU using BOOT0 and reset.
- Enumeration: 0483:df11, serial 20A2339A3432. Flash descriptor:
  `@Internal Flash /0x08000000/0128*0002Kg`.
- Bounded 64-byte read at 0x08000000 failed at SET_ADDRESS and returned no data.
  Saved evidence is in the analysis folder. Earlier session reported similar
  vendor errors / upload stalls on flash and other regions.
- Consistent with RDP protection, likely Level 1; **the actual RDP option byte
  was not read**, so this is not a direct register-level confirmation.
- No erase, unlock, firmware write, option-byte write, or reset was performed
  by the audit. Clearing a DFU protocol error was performed by dfu-util.
- ST ROM bootloader and PFU's flash-resident loader are distinct. RDP Level 1
  -> Level 0 erases flash (full/partial depending on protection configuration).
  Relocking cannot recover erased code. Never unlock to obtain a backup.
- A standard ROM-DFU dump is currently blocked. Do not claim every possible
  recovery/research method is impossible; do not bypass protections or change
  them without a verified preservation plan and explicit user authorization.

## Official updater protocol (corrected offline, 2026-12-01)

- Corrected report: `/Users/bo/hhkb-backup/studio-research/updater/RESEARCH-UPDATER.md`.
  Evidence and pre-correction report/memory: `updater/analysis-20261201/`.
  Supplied Keymap Tool 1.1.2 universal executable SHA-256:
  `4862c02450e2dce27a34d5a6e90c8642bdc1fac111310f1f88d38ae471df776d`.
- No updater launch or USB/hardware access during this analysis.
- **MAIN type 0 requests destination 0x08008400**, independently verified in
  `writeMCU` and `commandF7FirmupStart`. B009 logical start bytes:
  `F7 31 CE 00 08 00 84 00 01 6A 4E`. Type 1 requests 0x00019000;
  full BT wrapper handling/component mapping remains to be traced.
- **Entry command is 0B 02, not E0**, despite `commandE0FirmupModeChange`'s name.
- Logical stage prefixes: start `F7 31 CE`, send `F7 33 CC`, finish `F7 34 CB`,
  exit `F7 63 9C`, followed by type. Finish includes sum(payload bytes) mod 256.
  A CRC16 class name does not prove CRC16 on transfers. Full HID framing and
  send sequencing are not yet audited; do not use these notes as a flasher.
- Array storage offset 0x20 is Swift bookkeeping, **not a wire prefix**.
  Start array length is 11. Internal GET_FIRMWARE sizes: header 5, data length 1,
  data number 2, max data length 58; these alone do not prove wire report size.
- VID 04FE. **Normal usage page FF60 / usage 0061; boot page FF00 / usage 0001**.
  Earlier notes reversed these pairs. Stock MAIN descriptor at 0x0801e40e
  confirms PID 0016; boot-mode PID is still undetermined.
- Bundled help confirms **Read the Firmware opens a file**, not keyboard flash.
  Community yuja source implements keymap/profile access, not a bootloader dump;
  ReadProfile can change the current profile when given an index.
- Recovery-related code exists, but **bootloader preservation, device-side erase
  bounds and recovery after custom firmware remain unverified**. MAIN's address
  does not prove the loader can never be erased. `isMCUDestroy` has an observed
  host-progress role; no F7 erase flag was found (see handoff audit below).
- A USB capture during an update is passive observation of an actual firmware
  write; do not call the whole experiment read-only or risk-free.

## Hardware map (corrected from stock MAIN, offline 2026-12-01)

- Full notes: `/Users/bo/hhkb-backup/studio-research/analysis-20261201/HARDWARE-MAP.md`.
  Evidence and previous-note snapshots: `analysis-20261201/hardware-audit-20261201/`.
- **USB is the L433 USB FS device at 0x40006800, not OTG FS at 0x50000000.**
  Traced controller access at 0x0801c2f6–0x0801c328; USBFSEN at RCC APB1 bit 26.
  The five raw 0x50000000 byte matches were unaligned and did not establish MMIO.
  0x40005c00 is I2C3 on this MCU. ST documents PA11/PA12 USB_DM/DP, AF10;
  the earlier literal-count method did not verify physical board wiring.
- Initial clock routine 0x0801a6e8: PLLCFGR 0x01000a02 = HSI16 / M1 * N10 / R2
  gives nominal 80 MHz SYSCLK. CFGR HPRE=divide by 2 gives **40 MHz HCLK/CPU**
  at the end of that routine. FLASH latency 2. HSI48 enabled and CCIPR
  0x30015555 selects it for CLK48. Later clock changes are not fully audited.
- **GPIO base OR pin number** is a packed identifier; values like 0x48000401
  are not byte-level ODR accesses. Code masks the low nibble and shifts a pin
  mask. GPIO IDR/ODR offsets are 0x10/0x14.
- Traced logical matrix scan at 0x080144cc, caller 0x080145a8: eight logical
  drive entries, fifteen active-low inputs. Drive table 0x0801e078:
  PB15, PB14, PB13, PB12, PB11, PB10, PA15, PE15. Input table 0x0801e03c:
  PC15, PC14, PC2, PC12, PC11, PC10, PC9, PC8, PC7, PC6, PC0, PC4, PC3, PC1, PC13.
  **PE15 is not exposed on reported LQFP64**; placeholder/shared-code explanation
  remains unverified. Physical key mapping and electrical validation remain.
  GPIOD membership in the matrix was not established.
- **Scan electricals decoded** (GPIO config helper 0x0801afbc mode encoding:
  bits[1:0]=MODER, bit2=OTYPER, bits[4:3]=OSPEEDR, bits[6:5]=PUPDR,
  bits[10:7]=AFR). Selected row = mode 5 (output push-pull, OSPEEDR 0 =
  very-low, driven LOW via BSRR upper half). After reading, the row returns to
  mode 32 (input, no pull = **high-Z**); columns are also mode 32 (input, no
  internal pull → external pull-ups implied). Settle ~20 NOPs after driving.
- RCC_APB1ENR1 0x10000400 only enables PWR + RTC APB. Later traces find
  **I2C1 (0x40005400)** enabled (APB1ENR1 bit 21, `|= 0x200000`) — likely the
  **touchpad TP1–TP4 controllers** — and **USART2 (0x40004400)** referenced (the
  only USART) — likely the **Nordic Bluetooth UART**. DMA1/DMA2 for transfers;
  ADC (0x50040000) for sensing. Exact AF pins + protocol still to trace;
  confidence medium-high, not a full init trace.
- Raw literal frequency is not evidence of peripheral ownership. Do not restore
  the superseded OTG FS / byte-level ODR / confirmed matrix-ports claims.

## Handoff and keymap follow-up (offline, 2026-12-01)

- Report: `analysis-20261201/HANDOFF-AUDIT.md`; preserved evidence/snapshots:
  `analysis-20261201/handoff-audit-20261201/`. No hardware access.
- **0B 02 application path traced:** dispatcher 0x08015100 → 0x08015210 →
  reset helper 0x0801509c(mode=2). Writes 0xAEDEAEDE to 0x2000FFF8 and
  0x0D15EA5E to 0x2000FFFC; calls 0x0800b78c(0xABFF,250) and 0x0800df24(7),
  then requests reset through AIRCR. Full peripheral cleanup and loader-side
  interpretation are not yet established. Reserve marker words in a future port.
- Mode 1 instead writes 0xDEADBEEF; stock startup helper 0x08017ec8 recognizes
  it and jumps through vectors at 0x1FFF0000. This is not permission to send
  a boot command or evidence that ROM DFU can restore protected flash.
- `isMCUDestroy`: saved Boolean in commandF7FirmupSend is read to choose progress
  calculations, then passed to onProgress on the main queue. No packet flag or
  device erase instruction follows from this parameter in the traced function.
  One writeMCU call passes true, another a variable; do not say always true.
- Default keymap at **0x0801db70**, lookup uses layer*120 + row*15 + column.
  Correct Fn1 = **(3,14), PB12 × PC13**; (3,13) is RShift; (3,12) is zero.
  Bottom row 4 columns 2,3,5,8,9 = LAlt,LGUI,Space,RGUI,RAlt. Row 5 columns
  4,5,6 = mouse-left code F4, Fn2 code 5102, mouse-right code F6.
  See MATRIX-MAP.md for all slots. These are logical mappings, not newly tested
  electrical connections. PE15/gesture synthesis remains unresolved.
- Never promote “stock B009 installed” to proven recovery from a broken custom
  app, or host destination to proof of loader-safe erase. The port plan has
  been corrected to distinguish offline builds from authorized hardware writes.

## Pre-reset supplement review / first-draft scope

- Corrected HANDOFF-AUDIT.md supplements: 0xABFF is a packed three-byte value
  stored in four SRAM slots, **not a 10-bit GPIO mask / four-port latch**.
  A downstream three-channel/PWM-like path suggests indicators; physical role
  remains an inference. Delay is runtime-scaled, not unconditionally 250 ms.
- `df24(7)` records start at **0x200088DA**. `be48(i,7,7)` compares command 7,
  not index i, and takes timeout **6000**. `17538` constructs payload **07 07**
  and explicitly shifts address bytes 10,12,14,16 right to 7-bit 08–0B.
  Device-side command meaning is unresolved; no shutdown guarantee follows.
- Table 0x0801c860 is used to classify already selected keycodes in the traced
  caller. It does not establish generation of synthetic row-7 events. Neither
  “rows 6–7 purely synthetic” nor “physical matrix is exactly rows 0–5” is proven.
- A minimal offline draft can provisionally implement rows 0–5 while keeping
  row IDs stable and rows 6–7 inactive/deferred. This is a chosen subset, not
  newly verified wiring. Recovery remains required before authorized flashing.

## Next useful work: offline only until authorized otherwise

1. Continue offline updater analysis: complete transport framing, component
   sequencing, validation/authentication, and recovery behavior. Host-side MAIN
   destination is confirmed; device-side erase protection remains unknown.
2. Trace synthetic gesture handling and layout/DIP transformations. Default
   keymap and bottom-row logical slots now decoded directly from MAIN; PE15's
   role and physical wiring still need resolution. See HANDOFF-AUDIT.md.
3. Identify the BT wrapper and TP protocols/chips. Preserve all stock components.
4. Establish a verified recovery route before any Studio firmware write.

Historical Ghidra/Docker setup and other session details are retained in the
archived original notes. No installation of those tools is currently required
to reproduce the container parsing and native disassembly above.

## Related

- [[hhkb-dip-switches-dev]], [[hhkb-jis-build-flash-workflow]]
- The Classic/Hybrid workflow is not a Studio flashing procedure.
