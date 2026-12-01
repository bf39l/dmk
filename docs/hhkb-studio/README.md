# HHKB Studio (PD-ID100B) — DMK port research (accurate findings)

> **Status: offline WIP checkpoint — NOT safe to flash.**
> Recovery from a non-working application is unverified; the only known unlock
> path (RDP downgrade) mass-erases flash. This document is the distilled,
> corrected set of findings and supersedes any earlier note that contradicts it.

## TL;DR

- Board: ANSI Studio **PD-ID100B**, MCU **STM32L433RCT6** (Cortex-M4F, LQFP64,
  256 KB flash / 64 KB SRAM).
- A minimal USB-only DMK port **compiles and links** (branch `hhkb-studio-port`,
  `dmk_studio_stm32l433.bin` ≈ 24.4 KB). It has never been flashed.
- **Recovery is the blocker.** Stock flash appears RDP-protected; no verified
  route restores a broken custom app. Decision: keep the board on stock.
- Research is preserved here and under `/Users/bo/hhkb-backup/studio-research/`.

---

## 1. Hardware

- MCU: **STM32L433RCT6** (Cortex-M4F), LQFP64, 256 KB flash / 64 KB SRAM.
- USB: **USB FS device at 0x40006800** (NOT OTG FS at 0x50000000). PA11/PA12 (AF10).
- Clock: HSI16 → PLL (M=1, N=10, R=2) = **80 MHz SYSCLK**; HPRE /2 = **40 MHz
  HCLK**; FLASH 2 wait states; VOS Range 1; HSI48 selected for USB CLK48.

## 2. Stock firmware container

`PD-ID100_B009_US.bin` (270,752 B) is six sections, each with a 16-byte header
`tag[4] + byte-sum[6] + meta[2] + big-endian length[4]`, payload 0xFF-aligned to
16 bytes. Trailer: NUL-padded model `PD-ID100B` + release `B009`.

| Tag | Payload bytes | Notes |
| --- | --- | --- |
| MAIN | 92,750 | STM32 app, linked at 0x08008400 |
| BT | 74,680 | Nordic radio app (plausible vector at +0x140) |
| TP1–TP4 | 26,040 / 25,611 / 25,754 / 25,754 | four gesture-pad controllers (CYACD-like rows) |

- Outer check value = **sum(payload bytes)** (verified across all six sections in
  both ANSI and JIS stock images).
- TP1–TP4 are byte-identical between ANSI and JIS packages.

## 3. Application (MAIN) facts

- Linked at **0x08008400** (SCB_VTOR set at startup), NOT 0x08000000. Reset
  0x080086c1, initial SP 0x20000800. The 33 KiB below 0x08008400 is vendor
  loader/metadata whose internal boundaries are unverified.
- USB identity: **VID 0x04FE / PID 0x0016**. Normal HID page **0xFF60 / usage
  0x0061**; boot page **0xFF00 / usage 0x0001** (boot PID still undetermined).

## 4. Matrix (corrected)

Logical **8 × 15**, active-low sampling.

- Drive rows (8): `PB15, PB14, PB13, PB12, PB11, PB10, PA15, PE15`.
- Inputs (15): `PC15, PC14, PC2, PC12, PC11, PC10, PC9, PC8, PC7, PC6, PC0, PC4, PC3, PC1, PC13`.
- **PE15 is not exposed on LQFP64** — physical/synthetic role unresolved. Rows
  6–7 (PA15/PE15) stay deferred; do NOT label them synthetic.

### GPIO scan electricals (config helper 0x0801afbc)

The helper takes a bit-packed "mode" value:

```
bits[1:0] = MODER   (0 input, 1 output, 2 AF, 3 analog)
bit 2     = OTYPER  (0 push-pull, 1 open-drain)
bits[4:3] = OSPEEDR (0 very-low … 3 high)
bits[6:5] = PUPDR   (0 none, 1 pull-up, 2 pull-down)
bits[10:7]= AFR
```

| State | Mode | MODER | OTYPER | PUPDR | OSPEEDR | Effect |
| --- | --- | --- | --- | --- | --- | --- |
| Selected row (during scan) | 5 | output | **open-drain** | none | very-low | driven LOW via BSRR upper half |
| Unselected rows + columns (init/rest) | 32 | input | — | **pull-up** | very-low | weakly held HIGH |

Scan sequence: row → mode 5 (output open-drain), drive LOW, ~20 NOPs settle,
read 15 inputs active-low, row → mode 32 (input + pull-up).

> **Correction:** earlier notes claimed "push-pull" for mode 5 and "floating /
> no pull" for mode 32. Those were wrong. Mode 5 has bit 2 = 1 → **open-drain**;
> mode 32 has bits[6:5] = 01 → **pull-up**. The DMK draft's column pull-up
> therefore matches stock exactly; the remaining differences are minor
> (unselected rows driven-high vs weak pull-up; push-pull vs open-drain for the
> active-low drive).

### Default keymap

- Stored at **0x0801db70**; lookup = `layer*120 + row*15 + column`.
- Fn1 = **(3,14)** = PB12 × PC13. (3,13) = RShift, (3,12) = zero.
- Bottom row 4: cols 2,3,5,8,9 = LAlt, LGui, Space, RGui, RAlt.
- Row 5: cols 4,5,6 = mouse-left (F4), Fn2 (5102), mouse-right (F6).

## 5. PFU update protocol (host side, offline)

- **Entry command is `0B 02`** (NOT `E0`).
- Stage prefixes: start `F7 31 CE`, send `F7 33 CC`, finish `F7 34 CB` (includes
  sum(payload) mod 256), exit `F7 63 9C`, each followed by a type byte.
- MAIN type 0 requests destination **0x08008400**; type 1 requests 0x00019000.
- Identity (0x02 get): product `HHKB-Studio`, layout `US`, model `PD-ID100B`,
  serial `A000000000`, boot `A001` (→ A0.01), firmware `B009` (→ B0.09).
  Versions are **4 ASCII bytes**; the tool inserts `.` between bytes 1 and 2.

## 6. Boot-mode handoff (application side, traced)

Dispatcher 0x08015100 → 0x08015210 → 0x0801509c(mode):

- **Mode 2** (firmware update): writes `0xAEDEAEDE` → `0x2000FFF8` and
  `0x0D15EA5E` → `0x2000FFFC`; calls 0x0800b78c(0xABFF,250) and 0x0800df24(7);
  then SYSRESETREQ via AIRCR (VECTKEY + preserved PRIGROUP).
- **Mode 1**: writes `0xDEADBEEF`; a startup hook tests it and jumps through the
  vector at 0x1FFF0000 (ROM DFU). This is NOT evidence ROM DFU can restore
  protected flash.

Loader-side interpretation of the markers is **unobserved** — writing the SRAM
markers does not by itself prove the protected bootloader will reflash.

## 7. Recovery status (the blocker)

- ST ROM DFU enumerates: 0483:df11, flash descriptor 128 × 2 KiB pages.
- Bounded 64-byte read at 0x08000000 failed → consistent with **RDP Level 1**,
  but the option byte was NOT read, so this is not definitive.
- **J-Link does not bypass RDP.** SWD/JTAG flash reads are blocked at RDP L1
  regardless of probe. Unlock/unprotect = mass erase → destroys the bootloader.
- The official updater + stock B009 is a candidate restore, but "a normal update
  works" does not prove recovery from a broken custom app or loader-preserving
  erase bounds.

## 8. DMK port status (branch `hhkb-studio-port`)

- `platforms/stm32l433/`: Cortex-M4F platform (CMSIS L4 + LL/HAL vendored in
  `dep/`), linker at 0x08008400, SP 0x2000FFF8 (reserves the two handoff words),
  40 MHz HCLK + 2 WS, TinyUSB `stm32_fsdev`.
- `keyboards/studio/`: 6×15 ROW2COL active-low matrix (rows 0–5 only), stock
  identity (VID/PID 0x04FE:0x0016), `pfu_channel` vendor-HID module (exact stock
  report descriptor from **0x0801E442**, identity queries, 0B 02 handoff; keymap
  R/W refused).
- Builds to ~24,452 B `.bin`. The Classic/Hybrid 0x08010000 Bank-2 arrangement
  does NOT apply to the Studio.
- **Not done**: VIA/Vial, full keymap R/W, Bluetooth, gesture/mouse, packaging
  into the stock MAIN/BT/TP container, any hardware test.

## 9. Evidence pointers

- `/Users/bo/hhkb-backup/studio-research/analysis-20261201/RESEARCH.md`
- `.../HARDWARE-MAP.md` · `.../MATRIX-MAP.md` · `.../HANDOFF-AUDIT.md`
- `/Users/bo/hhkb-backup/studio-research/updater/RESEARCH-UPDATER.md`
- `.memory/hhkb-studio-reverse-engineering.md` · `.memory/hhkb-studio-dmk-port-plan.md`

## 10. Known identity-audit qualifications

- `A001` found in MAIN is a stored field of the stock MAIN image, not proof of
  the installed protected bootloader's version.
- Version strings present in the compiled binary do not prove the replies reach
  the host correctly (USB framing/routing unexercised).
