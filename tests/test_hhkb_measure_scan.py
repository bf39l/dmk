"""Offline scan capture tests: no hardware access."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'tools/hhkb/measure_scan.py'
spec = importlib.util.spec_from_file_location('measure_scan', SCRIPT)
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)


class FakeHID:
    def __init__(self):
        self.values = {k: 0 for k in scan.CONTROLS}
        self.writes = []

    def write(self, data):
        self.writes.append(data)
        assert len(data) == 33 and data[0] == 0
        self.reply = bytearray(data[1:])
        if self.reply[0] == 7:
            self.values[self.reply[2]] = self.reply[3]
        elif self.reply[0] == 8:
            self.reply[3] = self.values[self.reply[2]]
        return len(data)

    def read(self, size, timeout):
        return self.reply


class MeasureScanTest(unittest.TestCase):
    def test_via_packets_and_readback(self):
        hid = FakeHID()
        via = scan.Via(hid)
        via.set(61, 1)
        self.assertEqual(via.get(61), 1)
        self.assertEqual([d[1] for d in hid.writes], [8, 7, 8, 8])
        with patch.object(hid, 'read', return_value=bytes([255]) + bytes(31)):
            with self.assertRaises(OSError):
                via.get(61)
        with patch.object(hid, 'write', return_value=0):
            with self.assertRaises(OSError):
                via.get(61)

    def test_write_allowlist_and_restore_validation(self):
        hid = FakeHID()
        via = scan.Via(hid)
        for setting in (2, 7, 8, 37, 38, 63, 64):
            with self.assertRaises(ValueError):
                via.set(setting, 1)
        self.assertEqual(hid.writes, [])
        with self.assertRaises(ValueError):
            scan.restore(via, {'38': 1})
        self.assertEqual(hid.writes, [])

    def test_interfaces_require_one_keyboard(self):
        devices = [{'usage_page': p, 'usage': u, 'serial_number': 'same'}
                   for p, u in (scan.VIA_USAGE, scan.CONSOLE_USAGE)]
        self.assertEqual(scan.select_interfaces(devices), tuple(devices))
        for bad in ([], devices[:1], devices + devices):
            with self.assertRaises(ValueError):
                scan.select_interfaces(bad)

    def test_fragmented_padded_console_and_counter_deltas(self):
        decoder = scan.ConsoleLines()
        text = '[SCAN] actual=1000 Hz | raw=640 us (max 650) work_max=700 us | miss=7 q_full=0 (usb=2000)\r\n'
        lines = []
        encoded = text.encode()
        for offset in range(0, len(encoded), 32):
            lines.extend(decoder.feed(encoded[offset:offset+32].ljust(32, b'\0')))
        self.assertEqual(lines, [text.rstrip()])
        row = dict(zip(scan.FIELDS, map(int, scan.SCAN.search(lines[0]).groups())))
        summary = scan.summarize([row, {**row, 'miss': 9}])
        self.assertEqual(summary['miss']['delta'], 2)
        self.assertEqual(summary['q_full']['delta'], 0)
        wrap = scan.summarize([{**row, 'miss': 0xFFFFFFFF}, {**row, 'miss': 1}])
        self.assertEqual(wrap['miss']['delta'], 2)
        with self.assertRaises(ValueError):
            scan.summarize([])
        with self.assertRaises(ValueError):
            scan.summarize([{**row, 'raw_us': 0}])

    def test_matrix_conditions_and_restore_on_success_or_interrupt(self):
        for interrupt in (False, True):
            with self.subTest(interrupt=interrupt), tempfile.TemporaryDirectory() as tmp:
                hid = FakeHID()
                hid.values.update({13: 2, 19: 1, 61: 1, 3: 1})
                original = dict(hid.values)
                captured = []
                def capture(*args):
                    captured.append((hid.values[61], hid.values[3]))
                    self.assertEqual(hid.values[13], 4)
                    self.assertEqual(hid.values[24], 1)
                    self.assertEqual(hid.values[19], 0)
                    if interrupt:
                        raise KeyboardInterrupt
                    return {'test': True}
                with patch.object(scan, 'capture', side_effect=capture), \
                        patch.object(scan, 'drain'):
                    if interrupt:
                        with self.assertRaises(KeyboardInterrupt):
                            scan.run_matrix(scan.Via(hid), None, Path(tmp), original, 60, 10, True)
                    else:
                        scan.run_matrix(scan.Via(hid), None, Path(tmp), original, 60, 10, True)
                self.assertEqual(hid.values, original)
                self.assertTrue(json.loads((Path(tmp) / 'restoration.json').read_text())['restored'])
                self.assertEqual(captured, [(0, 0)] if interrupt else [(0, 0), (1, 0), (0, 1), (1, 1)])

    def test_restore_attempts_other_controls_after_failure(self):
        hid = FakeHID()
        via = scan.Via(hid)
        original = dict(hid.values)
        attempted = []
        def set_value(key, value):
            attempted.append(key)
            if key == 3:
                raise OSError('disconnected')
        with patch.object(via, 'set', side_effect=set_value):
            with self.assertRaises(OSError):
                scan.restore(via, original)
        self.assertEqual(attempted, list(original))


if __name__ == '__main__':
    unittest.main()
