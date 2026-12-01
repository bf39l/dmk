# HHKB Studio hardware map — corrected offline audit

Updated 2026-12-01 (Pacific/Auckland). Source: ANSI B009 `ansi/main.bin`,
92750 bytes, SHA-256 `259682109c74082330d957ffc28f2d5f213a824bd83a23a0a1554cd32e5c7fea`,
linked at 0x08008400. No device access, firmware writes, resets, or protection
changes were performed. Earlier notes are preserved in `hardware-audit-20261201/`.

## Method and confidence

A raw byte match is a search lead, not proof of a peripheral access. It can be
unaligned data, an immediate value, or a packed pin identifier. The findings
below trace literal loads to actual register accesses and call sites. The
linear disassembly also renders data as instructions; those apparent instructions
must not be treated as executable code without cross-references.

Evidence: `hardware-audit-20261201/` contains function excerpts, the downloaded
ST register header, an offline extraction script and its JSON output. The
previous hardware map and memory are archived unchanged alongside them.

## USB: corrected controller identification

**STM32L433 uses the USB FS device peripheral at 0x40006800, not OTG FS at
0x50000000.** Its packet memory starts at 0x40006c00. On this MCU, 0x40005c00
is I2C3, not the alternative USB controller hypothesized in the old notes.

Sources:
- [ST STM32L433 datasheet, memory map and pin tables](https://www.st.com/resource/en/datasheet/stm32l433rc.pdf)
- [ST STM32L433 CMSIS register definitions](https://github.com/STMicroelectronics/cmsis-device-l4/blob/master/Include/stm32l433xx.h)

Binary evidence: at 0x0801c2f6, the code loads the literal at 0x0801c340,
whose value is 0x40006800. It accesses controller offset 0x40 at 0x0801c31c
and 0x0801c328. At 0x0801c2f8–0x0801c2fe it enables RCC_APB1ENR1 bit 26,
USBFSEN. This is a traced USB register access, not just a byte-pattern match.

The five raw 0x50000000 matches are all unaligned (addresses in the JSON).
They do not establish an OTG controller. The immediate 0x50000000 at
0x0801a900 is written as a value to another register; it is not used there as
an MMIO base.

ST documents PA11/PA12 as USB_DM/USB_DP (AF10). That establishes the chip's pin
functions; the prior GPIO-literal frequency count did not establish board wiring
or the complete stock pin initialization sequence.

## Initial clocks: traced and decoded

Clock routine 0x0801a6e8–0x0801a7e2, with RCC base literal at 0x0801a7e4:

- HSI16 enable at 0x0801a714–0x0801a718, then ready polling.
- HSI48 enable at 0x0801a720–0x0801a728, then ready polling.
- PLLCFGR = 0x01000a02 written at 0x0801a786: HSI16 source, M=1, N=10,
  R=2, PLLR output enabled. Nominal PLLR/SYSCLK = 16 MHz / 1 * 10 / 2 = 80 MHz.
- CFGR = 0x80 at 0x0801a798 sets HPRE to divide by two. The subsequent OR with
  3 at 0x0801a7ba and write at 0x0801a7be selects PLL without clearing HPRE.
  Thus **at the end of this routine HCLK/CPU = 40 MHz**, not 80 MHz.
- FLASH latency is set and checked at two wait states, 0x0801a7a2–0x0801a7b6.
- CCIPR = 0x30015555 at 0x0801a79e gives CLK48SEL[27:26] = 0, selecting HSI48
  on the L433. Both oscillator enable and clock selection support stock HSI48 use.

The local ST `stm32l4xx_ll_rcc.h` defines the HSI48 USB source as zero and the
CMSIS header defines HPRE_DIV2 as 0x80. These statements describe this initial
configuration, not every possible later power-management state. HSI48 is the
observed stock source; the hardware also has other clock-selection options, so
“a port must use HSI48” was too categorical.

## Matrix: recovered logical drive/input pin tables

The values previously described as byte-level GPIO ODR accesses are **packed
pin identifiers: GPIO base OR pin number**. Code at 0x0801447a–0x08014484 and
0x080144e8–0x080144fc masks the low nibble, forms a one-bit pin mask, and calls
the GPIO configuration helper at 0x0801afbc. Actual GPIO IDR/ODR offsets are
0x10/0x14; GPIO base+1 is not ODR.

Ordered logical drive table at **0x0801e078**, eight entries:

| Logical row | Encoded pin |
| --- | --- |
| 0 | PB15 |
| 1 | PB14 |
| 2 | PB13 |
| 3 | PB12 |
| 4 | PB11 |
| 5 | PB10 |
| 6 | PA15 |
| 7 | PE15 — physical role unresolved |

Ordered input table at **0x0801e03c**, fifteen entries, corresponding to bits
0–14 of each stored row value:

`PC15, PC14, PC2, PC12, PC11, PC10, PC9, PC8, PC7, PC6, PC0, PC4, PC3, PC1, PC13`

Evidence:
- Initialization at 0x08014490 consumes eight drive entries and fifteen inputs.
- Scan-row routine 0x080144cc indexes the drive table by row number. It configures
  the selected pin with mode argument 5 (output open-drain) and resets it via the
  upper half of BSRR (halfword store at GPIO+0x1a, instruction 0x08014500).
- It reads fifteen input pins through GPIO+0x10 at 0x08014526. A low input sets
  the corresponding result bit at 0x0801452e–0x0801453e: active-low sampling.
- After reading, it reconfigures the row pin through the 0x08014470 wrapper with
  mode argument 32 (input + internal pull-up) and stores the 16-bit row result at
  0x08014560. Columns are also configured mode 32 (input + pull-up) at init.
- Caller 0x080145a8 invokes the row routine for indices 0 through 7.

This establishes the **firmware's logical 8 × 15 scan tables**, not a complete
physical key-to-matrix map. In particular, PE15 is not exposed on the reported
STM32L433RCT6 LQFP64 package. It could be a placeholder or reflect shared code;
that explanation is not proven. Do not wire or claim an eighth physical row
based on this table alone. No GPIOD matrix connection follows from this routine.
The GPIO-mode helper and board electrical arrangement should be fully reviewed
before copying its configuration into a port.

## BT/TP buses: likely candidates, traced from literal loads + enables

The initial **RCC_APB1ENR1 = 0x10000400** enables PWR (bit 28) and RTC APB
(bit 10). It does not identify a UART, SPI or I2C bus. Tracing later enables
and peripheral literals gives likely candidates (confidence: medium-high, needs
a full init/transfer trace to confirm):

- **I2C1 (0x40005400)** — literal present (0x0801b3e0) and enabled via
  `APB1ENR1 |= 0x200000` (bit 21, I2C1EN) at 0x0801b41c. Likely the **touchpad
  (TP1–TP4) controllers** (Cypress-like CYACD payloads are I2C/SWD-programmable).
- **USART2 (0x40004400)** — literal present twice (0x0801bcc0, 0x0801bd08); the
  only USART referenced. Likely the **Nordic Bluetooth chip** UART.
- **DMA1 (0x40020000, 8 refs) + DMA2 (0x40020400, 7 refs)** — transfers for the
  serial buses and/or USB.
- **ADC (0x50040000, 2 refs)** — battery/pointing-stick sensing. **TIM2/TIM1/TIM15**
  — timing. None of these identify the BT/TP data protocol itself.

Preserve all stock BT/TP components meanwhile; the exact pin/alternate-function
wiring still needs the GPIO AF registers traced per peripheral.

## Recovery facts remain separate

The correct PFU boot HID identity is **usage page FF00, usage 0001**; normal
is page FF60, usage 0061. The latest pasted summary reversed boot page/usage
again. The updater report and main memory already retain the correct values.

Host MAIN destination 0x08008400 remains confirmed. It does not prove device-side
erase limits or exact bootloader boundaries. RDP is suspected from failed reads;
the option byte was not read. Recovery behavior remains unverified; the later
HANDOFF-AUDIT.md traces isMCUDestroy to host progress calculations. No hardware
test is authorized by these notes.

## Next offline steps

1. Map the stock key layout to the recovered row/column indices; investigate the
   PE15 entry and physical package constraints before making board definitions.
2. Trace BT/TP bus initialization and individual transfers to endpoints.
3. Finish PFU update framing and recovery analysis before considering a board test.

## Follow-up: keymap and handoff

HANDOFF-AUDIT.md and the corrected MATRIX-MAP.md now decode default logical
keys directly from MAIN (0x0801db70), including Fn1 at (3,14) and bottom-row
slots. PE15's physical/synthetic role is still unresolved. The handoff report
also records the 0B 02 application-side SRAM markers and reset sequence.
