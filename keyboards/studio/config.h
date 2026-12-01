#ifndef CONFIG_H
#define CONFIG_H

// Minimal USB-only HHKB Studio (PD-ID100B) port. Compile-check target only:
// no Bluetooth, no gesture pads, no pointing stick, no VIA/Vial yet.

#include "pin_defs.h"

#define DEFAULT_MCU stm32l433

// Vendor HID channel for the official keymap tool / firmware updater (first
// draft: identity queries + 0B 02 boot-mode handoff; keymap read/write refused).
#define STUDIO_PFU_CHANNEL 1

/* --- Matrix geometry: 6 drive rows x 15 inputs, active-low (stock scan) --- */
#define MATRIX_ROWS 6
#define NUM_ROWS 6
#define MATRIX_COLS 15
#define NUM_COLS 15
#define NUM_KEYS 61

// Rows are driven (ROW2COL); columns are read. Stock drives the active row low
// (open-drain) and reads a low input as pressed. Stock keeps unselected rows and
// columns as input + internal pull-up; this port drives unselected rows high
// push-pull — a minor fidelity gap, functionally equivalent (see .memory review).
#define MATRIX_TYPE ROW2COL
#define MATRIX_ACTIVE_LOW

// Drive pins (logical rows 0..5). Logical rows 6..7 are PA15/PE15 in the stock
// 8-entry table; their role (physical vs synthetic) is UNRESOLVED and deferred.
#define ROW_PINS {B15, B14, B13, B12, B11, B10}
// Input pins (logical columns 0..14)
#define COL_PINS {C15, C14, C2, C12, C11, C10, C9, C8, C7, C6, C0, C4, C3, C1, C13}

/* --- USB HID keyboard --- */
// Match the stock Studio identity so the official updater can discover DMK
// (VID 0x04FE = PFU; PID 0x0016 = HHKB Studio normal mode).
#define VIAL_VENDOR_ID 0x04FE
#define VIAL_PRODUCT_ID 0x0016

#define TAPPING_TERM_DEFAULT 200
#define HOLD_TAP_TAP_PREFERRED 0
#define QUICK_TAP_TERM 150

/* {ROW, COL} coordinate mapping from physical key position to the matrix,
 * in keymap-array order (61 keys). Recovered from the stock base keymap. */
// clang-format off
#define LAYOUT { \
    {0, 0}, {0, 1}, {0, 2}, {0, 3}, {0, 4}, {0, 5}, {0, 6}, {0, 7}, {0, 8}, {0, 9}, {0, 10}, {0, 11}, {0, 12}, {0, 13}, {0, 14}, \
    {1, 0}, {1, 1}, {1, 2}, {1, 3}, {1, 4}, {1, 5}, {1, 6}, {1, 7}, {1, 8}, {1, 9}, {1, 10}, {1, 11}, {1, 12}, {1, 13}, {1, 14}, \
    {2, 0}, {2, 1}, {2, 2}, {2, 3}, {2, 4}, {2, 5}, {2, 6}, {2, 7}, {2, 8}, {2, 9}, {2, 10}, {2, 11}, {2, 14}, \
    {3, 0}, {3, 1}, {3, 2}, {3, 3}, {3, 4}, {3, 5}, {3, 6}, {3, 7}, {3, 8}, {3, 9}, {3, 10}, {3, 13}, {3, 14}, \
    {4, 2}, {4, 3}, {4, 5}, {4, 8}, {4, 9} \
}
#define LAYOUT_DEFAULT LAYOUT
// clang-format on

#ifdef DEFINE_KEYMAP
#include "keys.h"

enum layers { BASE = 0, FN = 1 };

#define ___ K_TRNS

// clang-format off
const uint32_t keymap[][NUM_KEYS] = {
    // Layer 0: BASE (stock Studio US layout)
    [BASE] = {
        K_ESC,  K_1,    K_2,    K_3,    K_4,    K_5,    K_6,    K_7,    K_8,    K_9,    K_0,    K_MINS, K_EQL,  K_BKSL, K_GRAV,
        K_TAB,  K_Q,    K_W,    K_E,    K_R,    K_T,    K_Y,    K_U,    K_I,    K_O,    K_P,    K_LBRC, K_RBRC, K_DEL,  K_BSPC,
        K_LCTL, K_A,    K_S,    K_D,    K_F,    K_G,    K_H,    K_J,    K_K,    K_L,    K_SCLN, K_QUOT, K_ENT,
        K_LSFT, K_Z,    K_X,    K_C,    K_V,    K_B,    K_N,    K_M,    K_COMM, K_DOT,  K_SLSH, K_RSFT, MO(FN),
                K_LALT, K_LGUI,                 K_SPC,                  K_RGUI, K_RALT
    },
    // Layer 1: FN (minimal placeholder)
    [FN] = {
        K_PWR,  K_F1,   K_F2,   K_F3,   K_F4,   K_F5,   K_F6,   K_F7,   K_F8,   K_F9,   K_F10,  K_F11,  K_F12,  K_INS,  K_DEL,
        K_CAPS, ___,    ___,    ___,    ___,    ___,    ___,    ___,    K_PSCR, K_SLCK, K_PAUS, K_UP,   ___,    ___,    ___,
        ___,    K_VOLD, K_VOLU, K_MUTE, ___,    ___,    K_PAST, K_PSLS, K_HOME, K_PGUP, K_LEFT, K_RGHT, K_PENT,
        ___,    ___,    ___,    ___,    ___,    ___,    K_PPLS, K_PMNS, K_END,  K_PGDN, K_DOWN, ___,    ___,
                ___,    ___,                    ___,                    ___,    ___
    },
};
// clang-format on

const size_t keymap_layers = sizeof(keymap) / sizeof(keymap[0]);

// Macros (none in the minimal port)
const Macro keyboard_macros[] = {};
const uint8_t keyboard_macros_count = sizeof(keyboard_macros) / sizeof(keyboard_macros[0]);
#endif // DEFINE_KEYMAP

#endif // CONFIG_H
