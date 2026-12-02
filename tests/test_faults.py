"""Printer fault diagnostics based on RFC3805 and the user's actual Ricoh capture."""
import pathlib
import sys
import types
import unittest
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if 'custom_components' not in sys.modules:
    package = types.ModuleType('custom_components')
    package.__path__ = [str(ROOT / 'custom_components')]
    sys.modules['custom_components'] = package
if 'custom_components.ricoh_im4500' not in sys.modules:
    package = types.ModuleType('custom_components.ricoh_im4500')
    package.__path__ = [str(ROOT / 'custom_components' / 'ricoh_im4500')]
    sys.modules['custom_components.ricoh_im4500'] = package
from custom_components.ricoh_im4500.const import (
    PRINTER_ALERT_ROOT, PRINTER_COVER_ROOT, PRINTER_CONSOLE_TEXT,
    PRINTER_ALERT_CRITICAL_EVENTS, PRINTER_ALERT_ALL_EVENTS, HR_PRINTER_ROOT,
)
from custom_components.ricoh_im4500.model import decode_hr_printer_error_bits, parse_printer_faults


def fixture_alert(code, sev, desc=''):
    base = PRINTER_ALERT_ROOT
    return {f'{base}.2.1.50': str(sev), f'{base}.7.1.50': str(code),
            f'{base}.8.1.50': desc, f'{base}.4.1.50': '8', f'{base}.5.1.50': '1'}


class FaultTests(unittest.TestCase):
    def test_live_ricoh_capture_ready_and_closed_covers(self):
        raw = (ROOT / 'tests' / 'fixtures' / 'printer_mib_sample.txt').read_text(errors='replace')
        printer_mib = raw.split('1.3.6.1.2.1.43\n', 1)[1]
        parsed = dict(re.findall(r'^\.(1\.3\.6\.1\.2\.1\.43\.[0-9.]+)\s*=\s*(?:INTEGER|Counter32|STRING):\s*(.*)$', printer_mib, re.M))
        parsed = {oid: value.strip('"') for oid, value in parsed.items()}
        def extract(root):
            return {oid: value for oid, value in parsed.items() if oid.startswith(root+'.')}
        m = parse_printer_faults(
            extract(PRINTER_ALERT_ROOT), extract(PRINTER_COVER_ROOT),
            extract(PRINTER_CONSOLE_TEXT), {},
            {PRINTER_ALERT_CRITICAL_EVENTS: parsed[PRINTER_ALERT_CRITICAL_EVENTS],
             PRINTER_ALERT_ALL_EVENTS: parsed[PRINTER_ALERT_ALL_EVENTS]},
        )
        self.assertEqual(m['historical_critical_events'].value, 158)
        self.assertEqual(m['historical_all_events'].value, 2768)
        self.assertEqual(m['active_alerts'].value, 0)
        self.assertEqual(m['critical_alerts'].value, 0)
        self.assertEqual(m['console_message'].value, 'Ready')
        self.assertIs(m['printer_problem'].value, False)
        covers = [k for k in m if k.startswith('cover_open_')]
        self.assertEqual(len(covers), 8)
        self.assertTrue(all(m[k].value is False for k in covers))
        self.assertIs(m['any_cover_open'].value, False)

    def test_jam_is_critical(self):
        m = parse_printer_faults(fixture_alert(8, 3, 'Paper Jam'), {}, {}, {}, {})
        self.assertEqual(m['active_alerts'].value, 1)
        self.assertEqual(m['critical_alerts'].value, 1)
        self.assertIs(m['printer_problem'].value, True)
        self.assertIs(m['paper_jam'].value, True)
        self.assertIn('Paper Jam', m['current_error_message'].value)

    def test_jam_is_fault_even_with_warning_severity(self):
        m = parse_printer_faults(fixture_alert(8, 4, 'Paper Jam'), {}, {}, {}, {})
        self.assertIs(m['printer_problem'].value, True)
        self.assertIs(m['paper_jam'].value, True)

    def test_warning_doesnt_become_hard_fault(self):
        m = parse_printer_faults(fixture_alert(807, 4, 'Low Paper'), {}, {}, {}, {})
        self.assertIs(m['printer_problem'].value, False)
        self.assertIs(m['printer_warning'].value, True)
        self.assertEqual(m['warning_alerts'].value, 1)

    def test_open_cover_causes_problem(self):
        raw = {f'{PRINTER_COVER_ROOT}.2.1.1': 'Front Cover', f'{PRINTER_COVER_ROOT}.3.1.1': '3'}
        m = parse_printer_faults({}, raw, {}, {}, {})
        self.assertIs(m['any_cover_open'].value, True)
        self.assertIs(m['printer_problem'].value, True)
        self.assertTrue(m['cover_open_1_1'].value)

    def test_unavailable_error_oids_must_not_mean_ok(self):
        m = parse_printer_faults({}, {}, {f'{PRINTER_CONSOLE_TEXT}.1.1': 'Ready'}, {}, {})
        self.assertIsNone(m['printer_problem'].value)
        self.assertIsNone(m['paper_jam'].value)
        self.assertEqual(m['fault_monitoring'].value, 'Chưa xác nhận khả năng đọc lỗi')

    def test_host_resource_octet_string_decoder(self):
        self.assertEqual(decode_hr_printer_error_bits('0x04'), {5})  # jam bit 5
        self.assertEqual(decode_hr_printer_error_bits('0x80'), {0})  # low paper bit 0
        self.assertEqual(decode_hr_printer_error_bits('0x'), set())
        self.assertIsNone(decode_hr_printer_error_bits('unknown'))

    def test_host_resource_fault_bitsets(self):
        m = parse_printer_faults({}, {}, {}, {f'{HR_PRINTER_ROOT}.2.1': '0x04'}, {})
        self.assertIs(m['paper_jam'].value, True)
        self.assertIs(m['printer_problem'].value, True)
        self.assertEqual(m['hr_printer_error_bits'].attributes['bits'], [5])

    def test_historical_errors_do_not_trigger_current_problem(self):
        m = parse_printer_faults({}, {}, {}, {}, {PRINTER_ALERT_CRITICAL_EVENTS: '158', PRINTER_ALERT_ALL_EVENTS: '2768'})
        self.assertEqual(m['active_alerts'].value, 0)
        self.assertIs(m['printer_problem'].value, False)

if __name__ == '__main__':
    unittest.main()
