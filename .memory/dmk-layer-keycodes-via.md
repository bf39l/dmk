---
name: dmk-layer-keycodes-via
description: DMK VIA layer keycode mapping (QMK 0.0.9); upstream merged DF+TO, dropped TT, replaced System 1/2
type: fact
---

# DMK VIA layer keycode mapping (QMK 0.0.9)

## Why

DMK's `to_via_keycode`/`from_via_keycode` (`dmk_core/features/vial.c`) use the
**QMK 0.0.9** keycode layout, where all layer keycodes live in `0x5200..0x52FF`:

| Keycode | QMK 0.0.9 range | DMK macro |
|---|---|---|
| TO  | `0x5200-0x521F` | `TO(l)` (DMK_TO = 0x0C000000) |
| MO  | `0x5220-0x523F` | `MO(l)` |
| DF  | `0x5240-0x525F` | `DF(l)` (DMK_DF = 0x0D000000) |
| TG  | `0x5260-0x527F` | `TG(l)` |
| OSL | `0x5280-0x529F` | `OS_LAYER(l)` |
| OSM | `0x52A0-0x52BF` | `OS_MOD(m)` |
| TT  | `0x52C0-0x52DF` | `TT(l)` (DMK_TT = 0x0E000000) |
| PDF | `0x52E0-0x52FF` | (not implemented) |

DMK already handled MO/TG/OSL/OSM but **omitted TO, DF, TT**, so VIA-assigned
TO/DF/TT resolved to `K_NULL` and did nothing (user-reported bug).

The older QMK layout (pre-0.0.9) had MO=`0x5100`, TG=`0x5300`,
TO=`0x5000`, DF=`0x5200`, etc. Do not mix these up.

## How to apply

- Layer extraction is `via_key & 0x0F` (16 layers, DMK's `uint16_t layer_state`).
- TO(N) and DF(N) both = `layers_set_state(1U << N)` (DMK has no separate
  persisted default-layer; DF clears the old base and installs N).
- TT(N) = momentary MO while held; taps counted per layer (`s_tt_tap_count[16]`,
  `s_tt_press_time[16]` in `dmk_core/core/keyboard.c`), toggles after
  `TAPPING_TOGGLE` (5) taps, count resets on hold or >800 ms gap.
- HHKB JIS Bank 2 flash budget is tight: dev-branch baseline was 65176/65536
  bytes; this fix adds ~270 B (ends ~88 B headroom). Keep new HHKB code lean.

## Resolution (upstream dev, commit `633d6f57`)

- Maintainer merged **DF and TO** (from PR #26), **dropped TT**, and **removed the
  HHKB System 1 / System 2 selectors** in favor of `DF(0)` / `DF(2)`.
- **DF/TO semantics** (dev, `dmk_core/features/layers.c`): `DF(n)` →
  `layers_set_default(n)` = session-only default base layer; `TO(n)` →
  `layers_move(n)` = latched overlay, clears other latched layers, keeps DF
  underneath. Transparent keys fall back to DF. Layers 0–15 supported.
- **DF is NOT persisted across reboot** (unlike the old System 1/2).
- TT range (`0x52C0-0x52DF`) is unhandled → `from_via_keycode` returns `K_NULL`
  (= `K_TRNS` = 0) → key behaves as **transparent** (falls through), no tap-toggle.
- Verified on hardware: DF(N) + TO(N) work on Hybrid JIS, Hybrid ANSI, Classic
  Type-S. User's use case = DF(0)/DF(1) for QWERTY↔Colemak with shared Fn (MO(2)).

## Related

- [[hhkb-jis-sw6-root-cause]], [[hhkb-hybrid-boot-check]], [[hhkb-dip-switches-dev]]
