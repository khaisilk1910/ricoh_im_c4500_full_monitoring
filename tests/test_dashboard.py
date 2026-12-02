"""Verify the six dashboard values against user's printed Ricoh report."""
import pathlib
import sys
import types
import unittest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
if "custom_components" not in sys.modules:
    package = types.ModuleType("custom_components")
    package.__path__ = [str(pathlib.Path(__file__).resolve().parents[1] / "custom_components")]
    sys.modules["custom_components"] = package
if "custom_components.ricoh_im4500" not in sys.modules:
    component = types.ModuleType("custom_components.ricoh_im4500")
    component.__path__ = [str(pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ricoh_im4500")]
    sys.modules["custom_components.ricoh_im4500"] = component
from custom_components.ricoh_im4500.model import Metric, parse_counters
from custom_components.ricoh_im4500.dashboard import make_dashboard_metrics
from custom_components.ricoh_im4500.const import COUNTER_TABLE

class DashboardTests(unittest.TestCase):
    def _source_metrics(self, vals):
        """vals: index, description, type code, reading."""
        rows = {}
        for ix, name, code, val in vals:
            rows[f'{COUNTER_TABLE}.2.{ix}'] = str(code)
            rows[f'{COUNTER_TABLE}.5.{ix}'] = name
            rows[f'{COUNTER_TABLE}.9.{ix}'] = str(val)
        return parse_counters(rows)

    def test_six_printed_report_values(self):
        # Recreate the printed report, including both function totals.
        metrics = self._source_metrics([
            (1, 'Counter: Machine Total', 10, 516179),
            (2, 'Counter:Copy:Total', 200, 90048),
            (3, 'Counter:Copy:Black & White', 201, 71971),
            (5, 'Counter:Copy:Full Color', 203, 18077),
            (8, 'Counter:Print:Total', 400, 426131),
            (9, 'Counter:Print:Black & White', 401, 102167),
            (10, 'Counter:Print:Single/Two-col.', 402, 1037),
            (11, 'Counter:Print:Full Color', 403, 322927),
            (21, 'Total Prints: Color', 608, 342041),
            (22, 'Total Prints: Black & White', 609, 174138),
        ])
        out = make_dashboard_metrics(metrics)
        expected = {
            'summary_copy_color': 18077,
            'summary_copy_bw': 71971,
            'summary_print_color': 323964,
            'summary_print_bw': 102167,
            'summary_color_total': 342041,
            'summary_bw_total': 174138,
        }
        self.assertEqual({key: out[key].value for key in expected}, expected)
        self.assertEqual(out['summary_color_total'].attributes['oid'], f'{COUNTER_TABLE}.9.21')
        self.assertEqual(out['summary_bw_total'].attributes['oid'], f'{COUNTER_TABLE}.9.22')
        self.assertFalse(out['summary_color_total'].attributes['derived'])
        self.assertEqual(out['counter_report_consistency'].value, '\u004b\u0068\u1edb\u0070')

    def test_live_snmpwalk_matches_machine_total_and_accepts_baseline(self):
        # REAL sanitized fixture from user's 307-row IM C4500 SNMP walk.
        metrics = self._source_metrics([
            (1, 'Counter: Machine Total', 10, 518012),
            (2, 'Counter:Copy:Total', 200, 90108),
            (3, 'Counter:Copy:Black & White', 201, 72031),
            (5, 'Counter:Copy:Full Color', 203, 18077),
            (8, 'Counter:Print:Total', 400, 427904),
            (9, 'Counter:Print:Black & White', 401, 103629),
            (10, 'Counter:Print:Single/Two-col.', 402, 1037),
            (11, 'Counter:Print:Full Color', 403, 323238),
            (21, 'Total Prints: Color', 608, 342352),
            (22, 'Total Prints: Black & White', 609, 175660),
        ])
        out = make_dashboard_metrics(metrics)
        self.assertEqual(out['summary_color_total'].value, 342352)
        self.assertEqual(out['summary_bw_total'].value, 175660)
        self.assertEqual(out['summary_print_color'].value, 324275)
        self.assertEqual(out['summary_copy_color'].value, 18077)
        self.assertEqual(out['summary_color_total'].value + out['summary_bw_total'].value, 518012)
        self.assertEqual(out['counter_report_consistency'].attributes['difference'], 0)
        # Old implementation would have incorrectly rejected the user's
        # Nov 17 color baseline of 342041 because 341315 < 342041.
        self.assertGreaterEqual(out['summary_color_total'].value, 342041)
        self.assertGreaterEqual(out['summary_bw_total'].value, 174138)
        self.assertEqual(out['summary_color_total'].value - 342041, 311)
        self.assertEqual(out['summary_bw_total'].value - 174138, 1522)

    def test_missing_report_color_field_does_not_fallback_to_full_color(self):
        metrics = self._source_metrics([
            (3, 'Counter:Copy:Black & White', 201, 70),
            (5, 'Counter:Copy:Full Color', 203, 20),
            (9, 'Counter:Print:Black & White', 401, 100),
            (11, 'Counter:Print:Full Color', 403, 30),
            (22, 'Total Prints: Black & White', 609, 170),
        ])
        out = make_dashboard_metrics(metrics)
        self.assertNotIn('summary_color_total', out)
        self.assertNotIn('summary_print_color', out)
        self.assertEqual(out['summary_bw_total'].value, 170)

    def test_inconsistent_data_is_detected_not_silently_hidden(self):
        metrics = self._source_metrics([
            (1, 'Counter: Machine Total', 10, 100),
            (21, 'Total Prints: Color', 608, 60),
            (22, 'Total Prints: Black & White', 609, 45),
        ])
        out = make_dashboard_metrics(metrics)
        self.assertEqual(out['counter_report_consistency'].attributes['difference'], 5)
        self.assertNotEqual(out['counter_report_consistency'].value, 'Kh\u1edbp')

    def test_unknown_firmware_names_dont_mislabel(self):
        metrics = {'counter': Metric('Different name', 99, 't\u1edd', 'counter', {'original_name': 'Not Copy'})}
        self.assertEqual(make_dashboard_metrics(metrics), {})
