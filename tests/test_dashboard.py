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
        rows={}
        for ix,name,val in vals:
            rows[f'{COUNTER_TABLE}.5.{ix}']=name
            rows[f'{COUNTER_TABLE}.9.{ix}']=str(val)
        return parse_counters(rows)

    def test_six_printed_report_values(self):
        metrics=self._source_metrics([
          (3,'Counter:Copy:Black & White',71971),
          (5,'Counter:Copy:Full Color',18077),
          (9,'Counter:Print:Black & White',102167),
          (11,'Counter:Print:Full Color',323964),
        ])
        out=make_dashboard_metrics(metrics)
        expected={"summary_copy_color":18077,"summary_copy_bw":71971,
          "summary_print_color":323964,"summary_print_bw":102167,
          "summary_color_total":342041,"summary_bw_total":174138}
        self.assertEqual({k:v.value for k,v in out.items()},expected)
        self.assertTrue(out['summary_color_total'].attributes['derived'])
        self.assertEqual(out['summary_print_color'].attributes['oid'], f'{COUNTER_TABLE}.9.11')

    def test_missing_source_does_not_invent_total(self):
        metrics=self._source_metrics([(3,'Counter:Copy:Black & White',70),
                                      (5,'Counter:Copy:Full Color',20)])
        out=make_dashboard_metrics(metrics)
        self.assertNotIn('summary_color_total',out)
        self.assertNotIn('summary_bw_total',out)

    def test_unknown_firmware_names_dont_mislabel(self):
        metrics={'counter':Metric('Different name',99,'tờ','counter',{'original_name':'Not Copy'})}
        self.assertEqual(make_dashboard_metrics(metrics),{})
