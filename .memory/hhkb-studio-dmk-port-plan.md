---
name: hhkb-studio-dmk-port-plan
description: Studio PD-ID100B port — offline implementation preparation and recovery gate before hardware writes
type: plan
---

# HHKB Studio DMK port plan

Updated 2026-12-01. User owns ANSI Studio PD-ID100B, reportedly STM32L433RCT6.
Priority: preserve the only board. USB keyboard first; preserve stock BT and TP
components. No flashing, erase, unlock/relock, option-byte changes, or live
boot-mode commands without explicit authorization. Current work is offline.

## Work sequence

1. Continue offline update/recovery analysis and hardware mapping. Separate
   decoded instructions from assumptions about external wiring or the loader.
2. A minimal USB-only port may be developed and built offline: startup, correct
   linker placement, USB FS device support, matrix scan and a compatible update
   handoff. Building code does not establish that it is safe to flash.
3. Before any hardware write, establish a recovery route that remains available
   when the custom application cannot run. Prefer a spare board for validation.
   An intact, independently restorable loader backup would help; unlocking and
   relocking is not a preservation method.
4. Only after recovery and write scope are established and the user authorizes
   it, test USB enumeration, keys, then other features incrementally.

## Preservation constraints

- Stock MAIN is linked at 0x08008400. Preserve all addresses below it; the exact
  vendor-loader/metadata boundaries within that area are not yet known.
- Preserve stock firmware, extracted components, recovery backups and research
  snapshots. Do not replace BT/TP payloads with guessed images.
- Failed DFU reads are consistent with read protection, likely RDP level 1;
  the option byte was not read. Do not assert that every dump route is impossible.
- The official updater plus stock B009 is a candidate restore workflow when its
  required interfaces work. Neither B0.09 being installed nor a normal update
  proves recovery from a broken custom app or loader-preserving erase bounds.

## Established offline findings

- Stock descriptor at 0x0801e40e: VID 04FE / PID 0016. PFU boot usage page FF00,
  usage 0001; boot PID remains undetermined. Normal page FF60 / usage 0061.
- USB FS device controller at 0x40006800, not OTG FS. Initial clock configuration
  gives 80 MHz SYSCLK / 40 MHz HCLK; HSI48 selected for USB.
- Logical 8x15 matrix pin tables and default keymap recovered. Fn1 is (3,14),
  not (3,12). Bottom modifier and mouse-key slots are now documented directly
  from the stock keymap; PE15's physical/synthetic role remains unresolved.
- USART2 and I2C1 are candidate BT/TP buses. Presence of register references
  does not alone prove endpoint ownership, exclusive bus use or protocol.
- Official DIP functions, if confirmed from the manual, do not exclude an
  undocumented boot-entry mechanism. Do not state software entry is the only path.

## 0B 02 handoff: application side traced

Report dispatcher 0x08015100 maps byte 0 = 0B to 0x08015210, which passes byte 1
as the mode to 0x0801509c. For mode 2:

- 0x2000FFF8 receives 0xAEDEAEDE.
- 0x2000FFFC receives 0x0D15EA5E.
- Calls 0x0800b78c(0xABFF,250) and 0x0800df24(7) precede the reset. Their full
  peripheral effects still need tracing.
- Writes SYSRESETREQ with VECTKEY and preserved PRIGROUP to AIRCR 0xE000ED0C.

The protected loader's interpretation remains unobserved. Reserve the SRAM
marker words and review the entire pre-reset sequence before implementing a
compatible handoff. A working USB handoff cannot rescue firmware that fails
before handling USB, so it does not replace the independent recovery requirement.

Mode 1 is different: it uses 0xDEADBEEF, which a stock startup hook tests before
jumping through the vector at 0x1FFF0000. This is not evidence that ROM DFU can
restore protected flash. Do not send mode 1 or mode 2 as part of offline research.

## isMCUDestroy: corrected interpretation

One writeMCU call passes true; another loads a variable. The traced use in
commandF7FirmupSend selects host progress calculations feeding onProgress on
the main queue. No corresponding F7 wire flag or erase request was found.
Do not assume it is a device mass-erase/validation flag merely from its name;
its host behavior was investigable offline. Device-side erase bounds remain a
separate open question.

## Next concrete offline tasks

1. Trace mode-2 pre-reset peripheral calls and the necessary USB interface
   compatibility. Keep application-side behavior separate from loader behavior.
2. Trace synthetic gesture events / layout and DIP translation. Resolve the
   PE15 entry before assigning physical switches to it.
3. Trace complete BT/TP initialization, AF pins and transactions.
4. Continue host resource/protocol analysis for boot identity, transport and
   validation. Live observation is not proven to be the only source of boot PID.

## Build status (2026-12-01): minimal USB-only port compiles

New branch **`hhkb-studio-port`** (from `origin/dev` 60f49591). A minimal
USB-only port now **compiles and links** (no flashing):

```bash
cmake -S . -B /tmp/dmk-studio-build -G Ninja -DKEYBOARD=studio
cmake --build /tmp/dmk-studio-build --parallel 4
# -> dmk_studio_stm32l433.bin (24,452 B), reset vector 0x0800b699, SP 0x2000fff8
```

Implemented:
- `platforms/stm32l433/` — new Cortex-M4F platform (CMSIS L4 + LL drivers vendored
  in `dep/`), linker at 0x08008400, SP 0x2000FFF8 (reserves the 0B 02 handoff
  words), clock HSI16→PLL 80 MHz + HSI48 for USB, TinyUSB `stm32_fsdev` (L4).
- `keyboards/studio/config.h` — 6×15 ROW2COL active-low matrix (rows B15..B10,
  cols C15,C14,C2,C12,C11,C10,C9,C8,C7,C6,C0,C4,C3,C1,C13), 61-key keymap,
  placeholder `platform_bootloader_jump` (0B 02 markers + reset).
- Shared driver edits: `gpio.c` + `hal_gpio.h` gained `MCU_stm32l433`; L433's
  `platform_bootloader_jump` lives in `platform.c` (gpio.c's generic one is
  compiled out for L433). `FreeRTOSConfig.h` gained L433 @ 40 MHz.

Not yet done: VIA/Vial, full keymap read/write (0x12/0x13 refused), real USB
enumeration test, Bluetooth/gesture/mouse, packaging into the stock MAIN/BT/TP
container. **Compiling does not establish that it is safe to flash.**

Updates since first draft:
- **Clock now matches stock** (HSI16→PLL 80 MHz SYSCLK, HPRE /2 → 40 MHz HCLK,
  FLASH 2 WS, VOS Range 1); `configCPU_CLOCK_HZ` = 40 MHz.
- **`keyboards/studio/modules/pfu_channel/`** — vendor HID channel (first draft)
  with the **exact stock report descriptor** (usage page 0xFF60 / usage 0x0061,
  32-byte in/out, recovered verbatim from B009 at **0x0801E442** — not
  0x0801E40E, which is the USB device descriptor), identity queries (0x02 get)
  and the **0B 02 boot-mode handoff** (writes 0xAEDEAEDE/0x0D15EA5E markers via
  `platform_bootloader_jump`). Keymap 0x12/0x13 refused for now. **Unverified**
  whether the protected bootloader consumes the markers and restores.
- **Discovery fixed**: VID/PID = **0x04FE:0x0016** (was 0xCAFE:0x4016).
- **Version encoding fixed**: identity versions are **4 ASCII bytes**; the tool
  inserts a '.' between bytes 1/2. Firmware version "B008" → B0.08 (below stock
  B0.09); boot version "A001" → A0.01 (stock value recovered from MAIN
  `0x0801dcd0`). Stock identity fields: product "HHKB-Studio", layout "US",
  model "PD-ID100B", serial "A000000000", boot "A001", firmware "B009".

## Matrix electrical review (offline, 2026-12-01)

Stock scan routine 0x080144cc + GPIO config helper 0x0801afbc (mode encoding:
bits[1:0]=MODER, bit2=OTYPER, bits[4:3]=OSPEEDR, bits[6:5]=PUPDR, bits[10:7]=AFR):

- **Selected row** (mode 5): output **open-drain**, **very-low speed**
  (OSPEEDR=0), no pull, driven **LOW** via BSRR upper half. DMK uses push-pull
  (functionally equivalent for driving LOW).
- **Unselected rows**: after each read the row is reconfigured to mode 32 =
  **input, internal pull-up** (weakly held HIGH), NOT actively driven. DMK
  drives them HIGH push-pull — a minor fidelity gap, functionally equivalent
  for a diode matrix.
- **Columns** (mode 32): input, **internal pull-up** — DMK matches this exactly.
- **Settle**: stock ~20 NOPs (~0.5 µs @ 40 MHz) after driving the row; DMK
  `MATRIX_IO_DELAY_US=1` (~10-30 cycles) — comparable.
- **Startup**: stock configures all matrix pins as input + pull-up at init; DMK
  drives rows high at init (same gap as unselected-row behavior).
- **Speed fixed**: L433 `hal_gpio_set_dir` output speed HIGH→LOW to match stock
  OSPEEDR=0.
- **Row coverage**: only rows 0..5 (PB15..PB10) implemented. Rows 6..7
  (PA15, PE15) are **unresolved** — not proven physical or synthetic; config
  comment no longer labels them synthetic.

Identity audit qualifications:
- "A001" in MAIN is the stock MAIN's stored field, not proof of the installed
  protected bootloader's version.
- Version bytes present in the compiled binary do not prove the replies reach
  the host correctly (USB framing/routing unexercised).

Size accounting (24,472 B vs 34,744 B): different metrics, not a flash increase.
- Flash `.bin` = 24,452 B = .text 22,732 + .isr_vector 396 + .rodata 1,196 +
  dmk_hooks 48 + .ARM 8 + .init_array 4 + .fini_array 4 + .data 60 (+4 pad).
- `dec` 34,724 B = text 24,380 + data 68 + **bss 10,276** (RAM). The 10,276 B
  BSS (.bss 8,224 + heap/stack 2,052) is SRAM, not flash: USB/keyboard/matrix/
  idle task stacks (~5 KB), FreeRTOS + TinyUSB state, debounce arrays, queue.
  The 24,472 figure is flash-only; 34,744 adds the RAM-resident BSS.

## Evidence

- `/Users/bo/hhkb-backup/studio-research/analysis-20261201/HANDOFF-AUDIT.md`
- `/Users/bo/hhkb-backup/studio-research/analysis-20261201/MATRIX-MAP.md`
- `/Users/bo/hhkb-backup/studio-research/analysis-20261201/HARDWARE-MAP.md`
- `/Users/bo/hhkb-backup/studio-research/updater/RESEARCH-UPDATER.md`
- [[hhkb-studio-reverse-engineering]]

## First offline implementation milestone (reviewed)

Draft startup/linker configuration, USB FS keyboard reporting and a provisional
row-0–5 scanner. Preserve logical row IDs; leave rows 6–7 inactive and explicitly
unverified/deferred. Build without flashing. Handoff markers are known, but
peripheral cleanup is not fully characterized; do not advertise recovery as
verified or copy the superseded GPIO-latch interpretation. See corrected
HANDOFF-AUDIT.md supplements for two-byte I2C writes and timeout decoding.
