---
name: hhkb-jis-build-flash-workflow
description: Build + package + flash workflow for all HHKB boards (JIS/ANSI Hybrid, Classic Type-S)
type: howto
---

# HHKB JIS Hybrid (PD-KB820WS) build & flash workflow

User's canonical workflow for building DMK for the JIS Hybrid and flashing it.
Use these exact commands; the DIP06 ON→OFF sequence is load-bearing.

> **"Build for JIS Hybrid" = build the STM32 binary AND bundle it with the
> official stock firmware (BLE/nRF payload).** Both steps 1 and 2 are required.
> A bare `dmk_hhkb_stm32l072.bin` is NOT flashable on the Hybrid — it must be
> patched into the stock `HHKB820_FW_JP_A249.hfb` template via step 2.

## 1. Build (CMake + Ninja, not build_all.sh)

```bash
cmake -S /Users/bo/github/src/dmk \
  -B /private/tmp/dmk-layer-fix/hybrid-jis \
  -G Ninja \
  -DKEYBOARD=hhkb \
  -DMCU=stm32l072 \
  -DDEFINE=HHKB_HYBRID,HHKB_JIS \
  -DCMAKE_BUILD_TYPE=MinSizeRel
cmake --build /private/tmp/dmk-layer-fix/hybrid-jis --clean-first --parallel 4
wc -c < /private/tmp/dmk-layer-fix/hybrid-jis/dmk_hhkb_stm32l072.bin
```

Inspected good build was **64,540 bytes** on upstream dev (`455fea71`, with
upstream's own size optimizations `b686226b`/`8bedc953`; Bank 2 limit is 65,536
→ 996 B headroom). My earlier 65,448-byte build (dev + my TO/DF/TT fix) is
superseded — upstream merged DF/TO, dropped TT.

## 2. Package with the stock HFB (keeps BLE/nRF payload)

```bash
python3 /Users/bo/github/src/dmk/tools/hhkb/patch_hybrid_hfb.py \
  /private/tmp/dmk-layer-fix/hybrid-jis/dmk_hhkb_stm32l072.bin \
  /Users/bo/hhkb-backup/PD-KB820WS/HHKB820_FW_JP_A249.hfb \
  /private/tmp/dmk-layer-fix/hybrid-jis/layer-fix-jis.hfb \
  --layout jis
```

Positional order = `application stock output`, then `--layout jis`.

## 3. Get the keyboard into the flashable state

The PFU update interface (Bank 1 recovery) is entered by turning **DIP06 ON**
at boot; `--info` then reports `Bank 2 State: BROKEN`:

```bash
uv run --with hidapi python3 \
  /Users/bo/github/src/dmk/tools/hhkb/hhkb_flasher.py --info
# expected: PD-KB820WS, A2.49, "BROKEN (Running in Bank 1 recovery bootloader)"
```

## 4. Turn DIP06 OFF, then flash

**Turn DIP06 OFF before flashing** (otherwise the freshly-written DMK boots
with SW6 ON and immediately erases Bank 2 again → BROKEN). Then:

```bash
uv run --with hidapi python3 \
  /Users/bo/github/src/dmk/tools/hhkb/hhkb_flasher.py \
  /private/tmp/dmk-layer-fix/hybrid-jis/layer-fix-jis.hfb
```

Keep DIP06 OFF during normal use. Stock recovery (if ever needed) is
`/Users/bo/hhkb-backup/PD-KB820WS/HHKB820_FW_JP_A249.hfb` (SHA
`4978c4595f8588b682b2815bf088e99493cd1fe42fbf19909bfb387d3af9634e`).

## Other boards (same workflow, different DEFINE / patch)

| Board | CMake `-DDEFINE` | Package step | Output |
|---|---|---|---|
| **JIS Hybrid** (PD-KB820WS) | `HHKB_HYBRID,HHKB_JIS` | `patch_hybrid_hfb.py --layout jis` (stock `HHKB820_FW_JP_A249.hfb`) | `.hfb` 282,672 B |
| **ANSI Hybrid** (PD-KB800WS) | `HHKB_HYBRID` | `patch_hybrid_hfb.py --layout ansi` (stock `HHKB800_FW_A048.hfb`, SHA `635b995e…`) | `.hfb` 282,672 B |
| **Classic Type-S** (PD-KB401YSC, wired) | `HHKB_CLASSIC_TYPE_S` | **none** — build auto-emits ready `.hfb` (model `AHHS01`, ver `A8.50`) | `.hfb` 65,570 B |

- Hybrid = bundle the STM32 `.bin` with stock firmware (BLE/nRF payload).
- Classic (wired) = **no bundling** — `platform.cmake` post-build runs `make_hfb.py`
  directly to emit a ready `.hfb`.
- Classic ANSI (non-Type-S) = `HHKB_CLASSIC` (model `AHHX01`, ver `A4.50`).
- Sizes on dev (`455fea71`): JIS Hybrid 64,540 B, ANSI Hybrid 64,100 B, Classic
  Type-S 52,132 B `.bin`.
- DIP06 ON→OFF sequence is the same for all boards (Classic + Hybrid).
- **Layer switching** (dev): System 1/2 removed → use `DF(0)`/`DF(1)`/`DF(2)` or
  `TO(n)` from VIA's Layers tab. DF is session-only (not persisted).

## Related

- [[dmk-layer-keycodes-via]], [[hhkb-dip-switches-dev]], [[hhkb-studio-reverse-engineering]]
