#!/usr/bin/env python3
"""Capture physical HHKB scan diagnostics for the four USB SOF/RT combinations.

Requires hidapi: uv run --with hidapi python3 tools/hhkb/measure_scan.py --list
Close VIA/Vial and other HID console readers first. Connect one DMK keyboard.
This reads the vendor console, not the keyboard HID reports. Type into a scratch
editor during prompted phases. No flashing, keymap writes or calibration changes.
The rate/debug/RT controls may auto-save in firmware; originals are restored on
normal exit or Ctrl-C. If unplugged, reconnect and use --restore settings.json.
"""

import argparse
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import platform
import re
import statistics
import sys
import time

VID, PID = 0xCAFE, 0x4014
VIA_USAGE, CONSOLE_USAGE = (0xFF60, 0x61), (0xFF31, 0x74)
# Only these settings may be written, including by --restore.
CONTROLS = {3: 'rapid_trigger', 13: 'scan_rate', 19: 'ec_logging',
            23: 'via_logging', 24: 'rate_logging', 25: 'calibration_logging',
            61: 'sof_lock', 62: 'usb_logging', 67: 'eeprom_logging'}
DETAILS = {1: 'actuation_setting', 2: 'custom_calibration', 4: 'rt_press_setting',
           5: 'classic_release_setting', 6: 'rt_reset_setting', 11: 'rt_release_setting',
           18: 'oversampling_setting', 30: 'curve_enabled', 31: 'curve_p1',
           32: 'curve_p2', 33: 'curve_p3', 34: 'curve_depth', 35: 'curve_smooth',
           65: 'bottom_zone_01mm'}
SCAN = re.compile(r'\[SCAN\] actual=(\d+) Hz \| raw=(\d+) us \(max (\d+)\) '
                  r'work_max=(\d+) us \| miss=(\d+) q_full=(\d+) \(usb=(\d+)\)')
FIELDS = ['actual_hz', 'raw_us', 'max_us', 'work_max_us', 'miss', 'q_full', 'usb_loop_hz']


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def select_interfaces(devices):
    via = [d for d in devices if (d.get('usage_page'), d.get('usage')) == VIA_USAGE]
    console = [d for d in devices if (d.get('usage_page'), d.get('usage')) == CONSOLE_USAGE]
    if len(via) != 1 or len(console) != 1:
        raise ValueError('Need exactly one VIA and one Console interface. Connect only one '
                         'DMK keyboard; set SW1 OFF and restart. Check --list.')
    if via[0].get('serial_number') != console[0].get('serial_number'):
        raise ValueError('VIA and Console interfaces have different serial numbers.')
    return via[0], console[0]


class Via:
    def __init__(self, handle):
        self.handle = handle

    def request(self, data):
        packet = bytes(data).ljust(32, b'\0')
        if self.handle.write(b'\0' + packet) != 33:
            raise OSError('Incomplete VIA write')
        reply = bytes(self.handle.read(32, 1500))
        prefix = 3 if packet[0] in (7, 8) else (2 if packet[0] == 2 else 1)
        if len(reply) != 32 or reply[:prefix] != packet[:prefix]:
            raise OSError(f'Unexpected/missing VIA response to {data}: {reply[:8].hex()}. '
                          'Close VIA/Vial and other HID tools.')
        return reply

    def get(self, setting):
        return self.request([8, 0, setting])[3]

    def text(self, setting):
        return self.request([8, 0, setting])[3:].split(b'\0', 1)[0].decode('utf-8', 'replace')

    def set(self, setting, value):
        validate_setting(setting, value)
        if self.get(setting) != value:
            self.request([7, 0, setting, value])
        if self.get(setting) != value:
            raise OSError(f'{CONTROLS[setting]} did not accept {value}')


def validate_setting(setting, value):
    maximum = 4 if setting == 13 else 1
    if setting not in CONTROLS or type(value) is not int or not 0 <= value <= maximum:
        raise ValueError(f'Unsupported setting/value: {setting}={value}')


def validate_original(original):
    values = {int(k): v for k, v in original.items()}
    if set(values) != set(CONTROLS):
        raise ValueError('Restore file must contain exactly the scan/RT/debug control snapshot')
    for k, v in values.items():
        validate_setting(k, v)
    return values


def restore(via, original):
    values = validate_original(original)
    failures = []
    for setting, value in values.items():
        try:
            via.set(setting, value)
        except Exception as exc:
            failures.append(f'{CONTROLS[setting]}: {exc}')
    if failures:
        raise OSError('Settings restoration incomplete: ' + '; '.join(failures))


class ConsoleLines:
    def __init__(self):
        self.pending = ''

    def feed(self, report):
        self.pending += bytes(report).replace(b'\0', b'').decode('utf-8', 'replace')
        lines = self.pending.split('\n')
        self.pending = lines.pop()
        if len(self.pending) > 8192:
            raise OSError('Console stream has no line endings; check firmware/interface')
        return [line.rstrip('\r') for line in lines]


def summarize(rows):
    if not rows or not any(row['raw_us'] > 0 for row in rows):
        raise ValueError('No usable [SCAN] timings. Build with HHKB_SCAN_DIAGNOSTICS=1 '
                         'and keep the keyboard connected over USB.')
    result = {'scan_samples': len(rows)}
    for key in ('actual_hz', 'raw_us', 'max_us', 'work_max_us'):
        values = [r[key] for r in rows]
        result[key] = {'min': min(values), 'median': statistics.median(values), 'max': max(values)}
    # Firmware counters are cumulative, not reset by reading or clearing console.
    for key in ('miss', 'q_full'):
        result[key] = {'first': rows[0][key], 'last': rows[-1][key],
                       'delta': (rows[-1][key] - rows[0][key]) & 0xFFFFFFFF}
    result['counter_note'] = 'Deltas cover first-to-last captured SCAN sample; firmware counters wrap at 32 bits.'
    return result


def drain(console, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        console.read(32, 100)


def capture(console, folder, name, seconds):
    decoder, rows = ConsoleLines(), []
    start = time.monotonic()
    previous_phase = None
    phases = ['idle: release every key', 'typing: type into a scratch editor',
              'chords: press/release several letter keys together']
    with (folder / (name + '.txt')).open('x') as raw, \
            (folder / (name + '.csv')).open('x', newline='') as tabular:
        writer = csv.DictWriter(tabular, fieldnames=['elapsed_s', 'phase'] + FIELDS)
        writer.writeheader()
        raw.write(f'# {name}; firmware/settings in metadata.json; duration={seconds}s\n')
        while time.monotonic() - start < seconds:
            elapsed = time.monotonic() - start
            phase = min(2, int(elapsed / (seconds / 3)))
            if phase != previous_phase:
                message = f'{name}: {phases[phase]} ({seconds / 3:g} seconds)'
                print(message, flush=True)
                raw.write('# ' + message + '\n')
                previous_phase = phase
            for line in decoder.feed(console.read(32, 100)):
                raw.write(line + '\n')
                match = SCAN.search(line)
                if match:
                    row = dict(zip(FIELDS, map(int, match.groups())))
                    rows.append(row)
                    writer.writerow({'elapsed_s': round(time.monotonic() - start, 3),
                                     'phase': phase, **row})
            raw.flush()
            tabular.flush()
        if decoder.pending:
            raw.write('# Partial final console line: ' + decoder.pending + '\n')
    return summarize(rows)


def run_matrix(via, console, folder, original, seconds, settle, automatic):
    results = {}
    try:
        # Keep diagnostic overhead identical. Setters may auto-save in firmware.
        for setting in (19, 23, 25, 62, 67):
            via.set(setting, 0)
        via.set(13, 4)
        via.set(24, 1)
        for sof, rt in ((0, 0), (1, 0), (0, 1), (1, 1)):
            name = f'sof-{"on" if sof else "off"}-rt-{"on" if rt else "off"}'
            if not automatic:
                input(f'\nReady for {name}? Press Enter, then switch to a scratch editor. ')
            via.set(61, sof)
            via.set(3, rt)
            print(f'{name}: settling for {settle:g}s; release all keys.', flush=True)
            drain(console, settle)
            results[name] = capture(console, folder, name, seconds)
            write_json(folder / 'summary.json', results)
    finally:
        print('Restoring original scan/RT/debug settings...', flush=True)
        try:
            restore(via, original)
        except Exception as exc:
            write_json(folder / 'restoration.json', {'restored': False, 'error': str(exc)})
            print(f'Reconnect and run --restore {folder / "settings.json"}', file=sys.stderr)
            raise
        write_json(folder / 'restoration.json', {'restored': True})
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--list', action='store_true', help='enumerate interfaces without opening or writing them')
    mode.add_argument('--output', type=Path, help='new directory for four captures and original settings')
    mode.add_argument('--restore', type=Path, help='restore controls from a previous settings.json')
    parser.add_argument('--seconds', type=float, default=60, help='duration per run, split into three phases')
    parser.add_argument('--settle', type=float, default=10, help='discarded settling seconds per run')
    parser.add_argument('--auto', action='store_true', help='run all four conditions without Enter prompts')
    parser.add_argument('--model', default='unspecified', help='physical model, e.g. PD-KB820WS')
    parser.add_argument('--notes', default='', help='USB port/hub, cable, OS input tools, etc.')
    args = parser.parse_args()
    if not 6 <= args.seconds <= 3600 or not 2 <= args.settle <= 120:
        parser.error('seconds must be 6..3600; settle must be 2..120')
    import hid
    devices = hid.enumerate(VID, PID)
    if args.list:
        for d in devices:
            print(f'{d.get("product_string")} serial={d.get("serial_number")} '
                  f'usage={d.get("usage_page", 0):04x}:{d.get("usage", 0):04x} path={d["path"]!r}')
        if not devices:
            print('No DMK HHKB found. Connect USB and check SW1 is OFF.')
        return 0 if devices else 1
    via_info, console_info = select_interfaces(devices)
    via_handle, console_handle = hid.device(), hid.device()
    try:
        via_handle.open_path(via_info['path'])
        via_handle.set_nonblocking(False)
        via = Via(via_handle)
        if args.restore:
            restore(via, json.loads(args.restore.read_text())['original'])
            print('Original scan/RT/debug settings restored.')
            return 0
        console_handle.open_path(console_info['path'])
        console_handle.set_nonblocking(False)
        version = via.text(28)
        protocol = int.from_bytes(via.request([1])[1:3], 'big')
        layout = int.from_bytes(via.request([2, 2])[2:6], 'big')
        metadata = {'firmware': version, 'via_protocol': protocol, 'layout_options': layout,
                    'layout': 'JIS' if layout & 1 else 'ANSI', 'model': args.model,
                    'host': platform.platform(), 'notes': args.notes,
                    'utc_start': datetime.now(timezone.utc).isoformat(),
                    'seconds_per_run': args.seconds, 'settle_seconds': args.settle,
                    'target_hz': 1000, 'phase_order': ['idle', 'typing', 'chords'],
                    'control_names': CONTROLS,
                    'details': {name: via.get(k) for k, name in DETAILS.items()},
                    'calibration_status': via.text(26), 'storage_status': via.text(12)}
        original = {key: via.get(key) for key in CONTROLS}
        validate_original(original)
        # Exclusive directory avoids mixing runs or overwriting a previous backup.
        args.output.mkdir(parents=True, exist_ok=False)
        write_json(args.output / 'settings.json', {'firmware': version, 'original': original})
        write_json(args.output / 'metadata.json', metadata)
        print(f'Firmware {version}; {metadata["layout"]}; model {args.model}.')
        print('Settings saved. Type into a scratch editor, not the terminal running this script.')
        if metadata['details']['custom_calibration'] != 1:
            print('Note: custom calibration is disabled; this is recorded in metadata.')
        run_matrix(via, console_handle, args.output, original, args.seconds, args.settle, args.auto)
        print(f'Complete. Share the files in {args.output}.')
        return 0
    finally:
        console_handle.close()
        via_handle.close()


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('\nCapture interrupted.', file=sys.stderr)
        sys.exit(130)
    except (OSError, ValueError, EOFError) as exc:
        print(f'Error: {exc}', file=sys.stderr)
        sys.exit(1)
