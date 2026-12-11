**Language:** [English](config.md)

**Documentation:** [Install](install.md) • [Models](models.md) • [Hardware](hw.md) • [Build](build.md) • [Config](config.md) • [VIA/DIA](via.md) • [Debug](debug.md) • [Backup & restore](backup-restore.md)

# Configuration

## Build Defines

### Model and Layout

| Flag         | Purpose                                                                          |
| ------------ | -------------------------------------------------------------------------------- |
| *(default)*  | HHKB Studio ANSI (`PD-ID100B`, USB ID `CAFE:4015`)                               |
| `STUDIO_JIS` | Provisional HHKB Studio JIS (`PD-ID120`, USB ID `CAFE:4016`)                     |

## Matrix Wake

DMK uses its IRQ scanner on both layouts. With no debounced key held and no transition awaiting debounce, the scanner asserts the rows and waits for a column to go low. Eleven columns use EXTI. `TIM6` samples the GPIO levels every 1 ms while waiting, covering `PC0–PC3` because those EXTI lines belong to the gesture pads on port B. Once awake, the scanner uses the 1 ms debounce cadence on both USB and Bluetooth. Check wake and key timing for both groups on hardware.

## Bluetooth and Battery Operation

Studio follows the Hybrid output policy, using the Studio's stock UART radio protocol:

- **Output routing:** on USB power, USB is the default output. Selecting or pairing a BLE profile explicitly selects Bluetooth even with a USB host connected. Link loss keeps that output selected (keys do not fall back to USB while Bluetooth reconnects). On battery, Bluetooth is always the output.
- **Host switching:** `BT/USB` returns to the remembered profile; on battery it keeps Bluetooth active and selects USB for the next cable connection. Unplugging USB requests the last profile; plugging it in selects USB unless Bluetooth was explicitly selected while USB-powered. Accepted profile selections are saved through the Vial storage task (spare settings index 24); allow its deferred save to finish before removing power. Default before any saved selection is profile 1. This does not reset the keymap, change pointing-stick speed, or erase radio bonds.
- **State cleanup & passkeys:** the previous output receives released keyboard, consumer, and mouse-button states when changing hosts. The new link receives current held state; old pointer movement is never replayed. Reconnection retries target the remembered bond, leave active pairing alone, and never auto-pair. Passkey digits use the stock radio command FIFO (including Backspace/Delete and keypad digits).
- **VBUS and battery sensing:** with no VBUS on `PC5`, DMK powers down the USB peripheral and `HSI48` until the cable returns. On batteries, it enables the divider while sampling `PA0`, then releases it. Battery voltage is sent to the radio in centivolts (scale traced in stock code; needs comparison against a meter). Deep stop/standby, wake sources, and battery current remain to be validated before enabling deep sleep.

## Flash and RAM Usage

## EEPROM Storage

DMK stores its unified Vial buffer (keymap + settings) in the **internal STM32 flash** at `0x0802F000` (pages 94+, 2 KiB each on the L433), above the app image region `0x08008400..0x0802F000`. Saving settings erases and reprograms only those pages.

The **stock firmware** keeps its user settings in the **external I²C EEPROM at 7-bit `0x54`** (`PB8`/`PB9` on `I2C1`, `PB7` write-protect). DMK has no code path that reads or writes that EEPROM. This boundary is hardware-verified on an ANSI `PD-ID100B`: after saving a VIA/Vial setting in DMK, the internal page at `0x0802F000` holds DMK's Vial buffer (magic `0x44aad049`), while a 256-byte dump of `0x54` is byte-identical before and after the save. Both stock `MAIN` images reference the internal flash literals `0x0802F000` and `0x0802F108`, so treat the internal page as shared by both firmwares.

### Stock EEPROM (ANSI `PD-ID100B`, read-only dump)

The stock EEPROM at `0x54` uses **two-byte word addressing** (reading past the 256-byte boundary continues instead of wrapping), so it is larger than 256 B — not a 24C02. Exact capacity is undetermined: a current-address walk of 256 KiB found no wrap back to the header, suggesting a part ≥ 64 KiB (possibly 128 KiB+). The prober's single-byte `AT+WRRD`/`AT+READ` cannot address above `0xff` directly, so the full map needs a two-byte read tool.

The low 256 bytes show:

| Offset | Content |
| --- | --- |
| `0x00` | magic `0xfe` |
| `0x06` | flag `0xff` |
| `0x20–0x3f` | 16 little-endian 16-bit entries: fourteen `0x0001` (transparent), plus `0x5f01` at `0x38` and `0x00a2` at `0x3a` |
| `0x84`, `0x86` | `0x00f9` (249), `0x00fa` (250) — settings, likely pointer/scroll speed |
| `0xa0`, `0xa2` | `0x00f9`, `0x00fa` — settings copy/backup |
| `0xa8–0xbf` | twelve `0x0001` (transparent) |
| `0xc0–0xff` | unused (zero) |

Addresses above 256 B (including the bulk of the keymap if the layout mirrors the JIS) are unread with the current single-byte prober tool and remain to be mapped.

### Hardware verification (ANSI `PD-ID100B`)

The map and boundary are captured by booting the prober (the same image the flasher's Backup tab uses) and driving the stock EEPROM over its I²C pass-through. Enter the bootloader first (Esc held at boot, or DIP 6), then:

1. Flash the prober: `firmup.py flash prober.main.bin`.
2. Dump the EEPROM at `0x54` in ≤32-byte reads: `AT+I2CLEASE=2000` then `AT+WRRD=PB9,PB8,0x54,<offset>,<len>`, covering `0x00–0xff`.
3. Determine addressing by reading past the 256-byte boundary — the read continues rather than wrapping, confirming two-byte word addressing. Probing device addresses `0x54`, `0x55`, `0x56`, `0x57` shows only `0x54` ACKs. A 256 KiB current-address walk found no wrap, so the exact capacity is ≥ 64 KiB and needs a two-byte read.
4. Dump the internal flash page: `AT+DUMP=0802F000,1000` — blank on stock, non-blank (Vial buffer, magic `0x44aad049`) after a DMK save.
5. Restore DMK: `AT+BOOT` then `firmup.py flash <dmk main image>`.

**Round-trip check:** save a VIA/Vial setting in DMK (wait ~2 s for the deferred Vial write), then re-dump the EEPROM. It must be byte-identical to the baseline taken before the DMK save — that proves DMK never writes `0x54`, so reflashing stock later reads the same settings.

### Boot-time recovery

- **Esc held at boot** or **DIP 6 (SW6) on at boot** enters the PFU bootloader and preserves settings.
- **DIP 5 + DIP 6 (SW5 + SW6) on at boot** erases only the DMK-owned flash pages at `0x0802F000` and then enters the PFU bootloader. The stock external EEPROM (`0x54`) is left untouched.
