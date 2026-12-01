#ifndef STUDIO_PFU_CHANNEL_H
#define STUDIO_PFU_CHANNEL_H

/*
 * The HHKB Studio's vendor HID channel (keymap tool / firmware updater).
 *
 * Normal-mode interface: usage page 0xFF60, usage 0x0061, 32-byte in/out.
 * Report descriptor recovered verbatim from the stock B009 MAIN firmware.
 *
 * Commands (byte 0), per the yuja reverse-engineering and the stock dispatcher:
 *   0x02 get        + 16-bit code -> identity/settings (product, model, serial,
 *                   firmware version, bootloader version, DIP, profile)
 *   0x03 set        + 16-bit code -> settings (profile)
 *   0x12 read data  + 16-bit addr + len -> keymap read
 *   0x13 write data + 16-bit addr + len -> keymap write
 *   0x0B 0x02       -> enter PFU boot mode (0B 02), then hand off to the
 *                   flash-resident bootloader (writes the two SRAM markers,
 *                   then resets)
 *
 * This is a first draft for compile/review. It implements identity queries and
 * the 0B 02 handoff; keymap read/write (0x12/0x13) is refused until the layout
 * storage is implemented. Nothing here is proven to make the official updater
 * able to restore a nonworking application.
 */

#include <stdint.h>

extern const uint8_t pfu_channel_report_desc[34];

void pfu_channel_request(uint8_t itf, const uint8_t *buf, uint16_t len);
void pfu_channel_task(void);

#endif
