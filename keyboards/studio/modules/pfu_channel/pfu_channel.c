/*
 * The HHKB Studio's vendor HID channel (keymap tool / firmware updater), first draft.
 *
 * Framing (from the yuja reverse-engineering, cross-checked against the stock
 * dispatcher at 0x08015100): 32-byte reports, command byte at [0]. The entry
 * command is 0B 02 (byte0=0x0B "enter update", byte1=0x02 "mode 2").
 *
 * The handoff writes the two SRAM markers the stock application writes
 * (0xAEDEAEDE @ 0x2000FFF8, 0x0D15EA5E @ 0x2000FFFC) and resets. Whether the
 * protected bootloader consumes them and reflashes is unverified from the host.
 */
#include "config.h"

#if defined(STUDIO_PFU_CHANNEL)

#include <string.h>

#include "FreeRTOS.h"
#include "hal_gpio.h"
#include "pfu_channel.h"
#include "task.h"
#include "tusb.h"

/* Report descriptor recovered verbatim from stock B009 (0x0801e40e region). */
const uint8_t pfu_channel_report_desc[34] = {
    0x06, 0x60, 0xFF, 0x09, 0x61, 0xA1, 0x01,                                     /* vendor page 0xFF60, usage 0x61 */
    0x09, 0x62, 0x15, 0x00, 0x26, 0xFF, 0x00, 0x95, 0x20, 0x75, 0x08, 0x81, 0x02, /* 32-byte input */
    0x09, 0x63, 0x15, 0x00, 0x26, 0xFF, 0x00, 0x95, 0x20, 0x75, 0x08, 0x91, 0x02, /* 32-byte output */
    0xC0};

/* DMK identity: versions are 4 ASCII bytes; the official tool inserts a decimal
 * point between bytes 1 and 2 (e.g. "B008" -> "B0.08"). Report below every
 * stock release so the tool offers stock as an update. Boot version "A0.01"
 * matches the stock B009 field recovered from MAIN (0x0801dcd0). */
static const uint8_t DMK_PRODUCT[12] = "HHKB-Studio";
static const uint8_t DMK_MODEL[10] = "PD-ID100B";
static const uint8_t DMK_SERIAL[11] = "A000000000";
static const uint8_t DMK_LAYOUT[3] = "US";
static const uint8_t DMK_BOOT_VERSION[4] = {0x41, 0x30, 0x30, 0x31}; /* "A001" -> A0.01 */
static const uint8_t DMK_APP_VERSION[4] = {0x42, 0x30, 0x30, 0x38};  /* "B008" -> B0.08 */

static uint8_t s_tx[32];
static volatile uint8_t s_tx_pending;
static uint8_t s_itf;
static volatile uint8_t s_handoff;
static TickType_t s_handoff_at;

static void reply_get(uint16_t code) {
    memset(s_tx, 0, sizeof s_tx);
    s_tx[0] = 0x02;
    s_tx[1] = (uint8_t)(code >> 8);
    s_tx[2] = (uint8_t)(code & 0xFF);
    switch (code) {
    case 0x1001: /* product name */
        memcpy(s_tx + 3, DMK_PRODUCT, sizeof DMK_PRODUCT);
        break;
    case 0x1005: /* model name */
        memcpy(s_tx + 3, DMK_MODEL, sizeof DMK_MODEL);
        break;
    case 0x1007: /* serial number */
        memcpy(s_tx + 3, DMK_SERIAL, sizeof DMK_SERIAL);
        break;
    case 0x1002: /* keyboard layout */
        memcpy(s_tx + 3, DMK_LAYOUT, sizeof DMK_LAYOUT);
        break;
    case 0x1003: /* bootloader version */
        memcpy(s_tx + 3, DMK_BOOT_VERSION, sizeof DMK_BOOT_VERSION);
        break;
    case 0x100B: /* firmware version */
        memcpy(s_tx + 3, DMK_APP_VERSION, sizeof DMK_APP_VERSION);
        break;
    default:
        break;
    }
    s_tx_pending = 1;
}

static void reply_empty(uint8_t cmd) {
    memset(s_tx, 0, sizeof s_tx);
    s_tx[0] = cmd;
    s_tx_pending = 1;
}

void pfu_channel_request(uint8_t itf, const uint8_t *buf, uint16_t len) {
    s_itf = itf;
    if (s_tx_pending || s_handoff || len < 2)
        return;
    const uint8_t cmd = buf[0];
    switch (cmd) {
    case 0x0B: /* enter update mode */
        if (len >= 2 && buf[1] == 0x02) {
            reply_empty(0x0B);
            s_handoff = 1;
            s_handoff_at = xTaskGetTickCount() + pdMS_TO_TICKS(50); /* let the ack reach the host */
        }
        break;
    case 0x02: /* get */
        if (len >= 3) {
            uint16_t code = (uint16_t)((buf[1] << 8) | buf[2]);
            reply_get(code);
        }
        break;
    case 0x03: /* set */
    case 0x12: /* read data */
    case 0x13: /* write data */
    default:
        /* Refuse keymap/settings access for now (DMK owns the keymap). */
        reply_empty(cmd);
        break;
    }
    pfu_channel_task();
}

void pfu_channel_task(void) {
    if (s_tx_pending && tud_mounted() && tud_hid_n_ready(s_itf) && tud_hid_n_report(s_itf, 0, s_tx, 32))
        s_tx_pending = 0;
    if (s_handoff && !s_tx_pending && (int32_t)(xTaskGetTickCount() - s_handoff_at) >= 0)
        platform_bootloader_jump();
}

#endif
