---
name: hhkb-dip-switches-dev
description: dev-branch HHKB DIP switch functions — SW1 paranoid mode, SW6 bank recovery, SW5+SW6 erase
type: fact
---

# HHKB DIP switch functions (dev branch)

Verified from `keyboards/hhkb/modules/dip_switch/dip_switch.{h,c}` and
`keyboards/hhkb/config.h` on dev (`455fea71`, post-`8bedc953`).

| SW | Pin | Function |
|---|---|---|
| SW1 | PA3 | Paranoid mode (new on dev, commit `8f83a596`): ON disables VIA/Vial (`0xFF60`), Debug Console (`0xFF31`), and PFU update (`0xFF00`) USB interfaces at boot; reboot/replug to change |
| SW2 | PA4 | "Mode select bit 1" — defined in enum, not wired to any logic yet |
| SW3 | PA5 | Delete vs Backspace |
| SW4 | PA6 | Left ◇ (Gui) vs Fn |
| SW5 | PA7 | Alt / ◇ swap; SW5+SW6 (dev) = erase recognized DMK EEPROM records, then normal Bank 1 recovery |
| SW6 | PC4 | Bank recovery: ON at boot (with `HHKB_SW6_REBOOT_TO_BANK1=1`) erases Bank 2 vector page + invalidates EEPROM status/CRC → resets into stock Bank 1; OFF = normal Bank 2 boot |

## Why

Bank 1↔2 switching is **SW6 (DIP06)**, NOT SW1. The new dev feature on SW1 is
paranoid mode, which hides the non-HID USB interfaces. SW5+SW6 (new on dev)
erases DMK settings before the normal SW6 recovery, preserving PFU/factory data.

## How to apply

- Normal use: **SW6 OFF** (SW6 ON at boot erases Bank 2 → BROKEN).
- To flash: boot with **SW6 ON** to enter Bank 1 recovery, then turn **SW6 OFF**
  before flashing the patched `.hfb`.
- SW1 ON only when you want a keyboard-only HID device (no VIA/Vial/Console/PFU).

## Related

- [[hhkb-jis-build-flash-workflow]], [[dmk-layer-keycodes-via]]
