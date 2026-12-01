# Studio B009 logical matrix and default keymap

Updated 2026-12-01. Evidence: stock MAIN pin tables at 0x0801e078/0x0801e03c,
base keymap at **0x0801db70**, and the indexed lookup at 0x080105d6–0x080105e8.
See `handoff-audit-20261201/evidence.json` and `HANDOFF-AUDIT.md`.
No physical key testing was performed. Keep logical slots distinct from actual
wired keys, especially alternate Delete/Backspace and gesture slots.

## Pin tables

Drive rows 0–7: **PB15, PB14, PB13, PB12, PB11, PB10, PA15, PE15**.
Input columns 0–14: **PC15, PC14, PC2, PC12, PC11, PC10, PC9, PC8, PC7, PC6,
PC0, PC4, PC3, PC1, PC13**.

The scan loops through eight drives and reads fifteen inputs active-low.
Encoded table entries are GPIO base OR pin number, not literal byte addresses.

## Base-layer slots, in column order 0–14

A dash is a zero keycode, not proof of an unconnected switch.

| Row | Logical default assignments |
| --- | --- |
| 0 | Esc, 1, 2, 3, 4, 5, 6, 7, 8, 9, 0, Minus, Equals, Backslash, Grave |
| 1 | Tab, Q, W, E, R, T, Y, U, I, O, P, Left bracket, Right bracket, Delete, Backspace |
| 2 | LCtrl, A, S, D, F, G, H, J, K, L, Semicolon, Quote, —, —, Enter |
| 3 | LShift, Z, X, C, V, B, N, M, Comma, Period, Slash, —, —, RShift, Fn1 (5101) |
| 4 | —, —, LAlt, LGUI, —, Space, —, —, RGUI, RAlt, —, —, —, —, — |
| 5 | —, —, —, —, F4, Fn2 (5102), F6, —, —, —, —, Up, Down, —, — |
| 6 | —, —, —, —, —, —, —, —, —, —, —, Left, Right, —, — |
| 7 | —, —, —, 5F8C, 5F8D, —, —, —, —, —, —, F9, FA, —, — |

In this table F4/F6/F9/FA are **hexadecimal stock keycodes**, not function keys.
The supplied community `scancode.rs` names them mouse-left-button,
mouse-right-button, wheel-up, and wheel-down respectively. Its layout table
associates row 5 columns 4–6 with the three physical mouse keys; the stock center
slot's default is Fn2, not F5/middle-click. Gesture labels in the community layout
are explicitly tentative (`gesture pad?`).

Examples corrected from the earlier document:

| Slot | Logical drive/input | Default |
| --- | --- | --- |
| (0,0) | PB15 × PC15 | Esc |
| (2,1) | PB13 × PC14 | A |
| (2,14) | PB13 × PC13 | Enter |
| (3,13) | PB12 × PC1 | Right Shift |
| (3,14) | PB12 × PC13 | Fn1 |
| (4,2) | PB11 × PC2 | Left Alt |
| (4,3) | PB11 × PC12 | Left GUI |
| (4,5) | PB11 × PC10 | Space |
| (4,8) | PB11 × PC7 | Right GUI |
| (4,9) | PB11 × PC6 | Right Alt |
| (5,4) | PB10 × PC11 | F4 / left button |
| (5,5) | PB10 × PC10 | 5102 / Fn2 |
| (5,6) | PB10 × PC9 | F6 / right button |

## PE15 and limits

PE15 is not exposed on the reported STM32L433RCT6 LQFP64 package. The firmware
contains it as logical drive entry 7 and has nonzero keymap slots in that row.
These facts are compatible with a dummy/shared-code or synthetic-event role,
but that explanation is not yet proven. An instruction touching GPIOE does not
prove a corresponding external pin exists.

The old example `Fn = PB12 × PC3` was wrong: PC3 is column 12, whose base-layer
slot is zero. Fn is column 14, PC13. Layout widths alone cannot supply exact
key labels or resolve physical alternatives such as Delete versus Backspace.

Before copying this into DMK board files, trace layout/DIP transformations and
how gesture events enter logical key processing. Electrically verify the rows
and columns only in an explicitly authorized hardware phase. Do not configure
PE15 as a known connected switch line based solely on these tables.
