# Studio B009: application handoff and matrix follow-up

2026-12-01, Pacific/Auckland. Offline inspection only. No USB commands, reset,
flash, erase, unlock, relock, or updater execution. Inputs are the preserved
ANSI B009 MAIN and official Keymap Tool 1.1.2 executable identified by the hashes
in the adjacent evidence and earlier updater report.

## 0B 02: application-side dispatch and reset established

The application receive routine at 0x08018704 reads up to 32 bytes and calls
0x08015100 with the buffer at 0x08018722. That dispatcher reads byte zero,
subtracts one, and uses the TBB at 0x0801510e. Its table at 0x08015112 maps
command 0B to **0x08015210**. This loads byte one and calls **0x0801509c**.
The official updater's entry payload is 0B 02, so the helper receives mode 2.

Mode 2 performs the following traced sequence:

1. At 0x080150a2, store **0xAEDEAEDE at 0x2000FFF8**. The address comes from
   the 0x20010000 literal at 0x080150e8, minus eight.
2. Branch to 0x080150d0; at 0x080150d2, store **0x0D15EA5E at 0x2000FFFC**.
3. Call 0x0800b78c with arguments 0xABFF and 250, then 0x0800df24 with argument 7.
   The former calls 0x0800ae5c and 0x0800b744; the latter loops over four items
   calling 0x0800be48 with (index,7,7). Their complete peripheral-side effects
   and time-unit interpretation are not established here. Do not silently omit
   them when claiming a faithful reproduction of the stock path.
4. Execute DSB, write **0x05FA0004 | (old_AIRCR & 0x700)** to **0xE000ED0C**
   at 0x080150be, DSB again, then loop awaiting reset.

The final write requests a system reset while retaining PRIGROUP bits.
This establishes the stock application's handoff preparation. It does **not**
show how PFU's loader consumes these SRAM values, whether a damaged app invokes
recovery, or which flash ranges the loader might erase.

A future port must reserve these two words from conflicting allocation if it
uses this mechanism, preserve compatible host access, and validate the complete
handoff on suitable hardware. A working-application handoff is not recovery from
an application that fails before servicing USB. No flashing implementation or
live experiment is supplied by this report.

## Distinct mode 1 / STM32 system-memory path

Mode 1 at 0x080150c8 writes **0xDEADBEEF at 0x2000FFFC**, after the same
0xAEDEAEDE write, then requests reset. A separate stock startup helper at
0x08017ec8 checks that DEADBEEF word, replaces it with 0x0E0351AE, sets CONTROL
and MSP, enables interrupts, and calls the vector at **0x1FFF0000 + 4**. Its
vector base literal is at 0x08017f00. The startup wrapper at 0x08018730 calls
this helper before later initialization.

Thus mode 1 and the updater's mode 2 are distinct paths. This is static evidence
of a stock path towards STM32 system memory, **not** evidence that ROM DFU can
read or restore protected PFU flash. Do not send either command during research.
A helper at 0x08017e98 also writes the mode-2 marker and resets without the
full mode-2 dispatch sequence; do not assume these paths have identical cleanup.

## isMCUDestroy: host progress use, not an established erase flag

The earlier claim that its meaning requires live capture was too strong.
In `commandF7FirmupSend` (arm64 0x10004eb30), the Boolean is saved at
0x10004eb68–0x10004eb6c. Its observed read at 0x10004f744–0x10004f74c branches
between progress calculations. The result is captured for the `onProgress`
closure and dispatched onto the main queue at 0x10004f95c. No use as an F7
packet field or an erase instruction was found in this function.

One `writeMCU` caller passes literal true at 0x100056abc; another loads a
variable at 0x1000599a4. `writeMCU` forwards its argument to the send routine.
Therefore “always 1 for MAIN” is not established either. This is a narrower
host-code finding, not a claim that all device-side update behavior is known.

## Logical keymap recovered directly from MAIN

The base keymap is at **0x0801DB70**, with 8 rows of 15 little-endian 16-bit
values (240 bytes per layer). The lookup at 0x080105d6–0x080105e8 computes
`layer*120 + row*15 + column` and reads a halfword from this table. This gives
better evidence than inferring key positions from the community width table.
The JSON contains every base-layer value; MATRIX-MAP.md documents useful slots.

Corrections include:
- Fn1 = row 3, column **14**, code 5101; column 13 = right Shift; column 12 = zero.
- Bottom modifiers: row 4 columns 2,3,5,8,9 are LAlt,LGUI,Space,RGUI,RAlt.
- Mouse-key row 5 columns 4,5,6 are F4,5102,F6 (community names left button,
  Fn2, right button). The middle physical-key candidate defaults to Fn2,
  not necessarily a middle-button click.
- Row 7 has nonzero mappings at columns 3,4,11,12: 5F8C,5F8D,F9,FA.
  Nonzero remapping slots do not establish physical wires to PE15.

PE15 remains unresolved physically. The scanner does iterate all eight table
entries; that fact does not make the reported LQFP64 package expose PE15.
Tracing the source of synthetic gesture events and layout/DIP translation is
still needed. Do not silently convert logical gesture slots into GPIO switches.

## USB identity and recovery claims

The device descriptor at **0x0801E40E** contains VID 04FE and PID 0016.
This confirms the stock MAIN descriptor, not the boot-mode PID or a live device
state. The internal build string is not a substitute for the B009 package ID.

The official stock package plus updater is a candidate restoration workflow
when its required interfaces work. Being on B0.09, or having completed a normal
update, does not demonstrate recovery from broken custom firmware. The host
start address 0x08008400 does not establish device-side erase bounds. The region
below it must be preserved, but its exact bootloader/metadata layout is not
known. RDP level 1 is suspected, not directly read from option bytes.

Likewise, a manual assigning functions to DIP switches does not prove that no
undocumented boot-entry path exists. Boot PID might also be discoverable from
host resources or other evidence; live capture is not proven to be the only way.

## Reproducibility and remaining scope

Run the adjacent `inspect_handoff.py` against the preserved `ansi/main.bin`.
It checks the input hash and extracts dispatch, markers, descriptor, and keymap;
it never communicates with hardware. Function excerpts preserve the trace.

Next offline work: trace pre-reset peripheral calls, gesture/event-to-keymap
translation (including PE15), and updater identity/framing. Before hardware
writes, establish an independent recovery route. The board can stay assembled
and disconnected throughout this work.

## Supplement: pre-reset follow-up, corrected after call-site review

The following supersedes the earlier supplements, archived in
`milestone-review-20261201/before/`. No hardware was accessed.

- `0x0800ae5c(0xABFF)` calls `0x0800ad84` for indices 0–3. That helper stores
  the low halfword and bits 16–23 of its argument into four 4-byte SRAM slots
  at **0x20004dc0**. For 0xABFF the bytes are FF AB 00. **0xABFF is not a
  10-bit mask**, and four slots do not prove four GPIO ports. The downstream
  code at 0x0801784c handles three channels per slot and reaches the PWM-like
  transfer function at 0x0801764c. This is consistent with an RGB indicator
  buffer, but its physical interpretation is not fully established. Do not
  implement an alleged four-port GPIO latch from this evidence.
- `0x0800b744(250)` can rescale the argument through 0x0800b6b4 depending on a
  runtime setting. It then computes `(999 + adjusted_value*10000)/1000` and
  calls 0x0801903e. The initial 250 is not a proven fixed 250 ms wall-clock
  delay across all states; the scaling and tick semantics need correlation.
- `0x0800df24(7)` sets bit zero in four 12-byte records rooted at
  **0x200088DA**, not 0x2000DA88, then calls `0x0800be48(i,7,7)`.
- At **0x0800be5a**, the comparison is against the saved **second argument**
  (command/register 7), not the device index. Consequently these calls take
  the **6000** timeout branch; the old “i==7, never taken” interpretation was
  wrong. Other command values use 2500. Units are not established here.
- `0x08017538` prepends the command/register byte to the payload. Here the
  transmit buffer contains **07 07** (two bytes), not just a single 07.
  At 0x0801759c it explicitly shifts the supplied device byte right by one,
  confirming conversion of **10,12,14,16 to 7-bit 08,09,0A,0B** before the
  lower-level transaction. There is no receive buffer for this transfer.
  The controller-side meaning of 07 07 remains unknown; “graceful shutdown”
  is a hypothesis, not a decoded effect.

Thus the markers and reset request are established, but “fully characterized
handoff” is still too strong at the peripheral-effect level.

## Supplement 2: keycode classification does not establish synthetic rows

The table at 0x0801c860 contains HHKB-specific gesture/mouse keycodes. A traced
reference is the literal at 0x0800c118. Its caller copies table groups and
compares an already obtained keycode against them at 0x0800c04c–0x0800c0b4,
selecting values such as 0x18,0x20,0x30,0x80,0x400, then applying further
configuration/scaling. This shows **keycode classification**, not by itself
an event-to-keymap mapping that generates row-7 events.

PE15 is absent from the reported LQFP64 package, and the logical keymap has
row-7 gesture slots. A synthetic/placeholder role remains plausible. It is
not yet proven that both rows 6 and 7 are exclusively synthetic, or that rows
0–5 constitute the complete electrically verified physical matrix. Row 6's
PA15 exists on the package, so its purpose needs its own evidence.

For an offline first draft, rows 0–5 can be selected as a **provisional feature
subset** for the ordinary keyboard and mouse-button candidates. Keep logical
row numbering stable, leave rows 6–7 inactive and mark the exclusions as
unverified/deferred. This is an implementation scope choice, not a hardware
finding. Do not flash the draft based on these notes.
