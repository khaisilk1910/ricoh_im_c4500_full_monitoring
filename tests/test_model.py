"""Run using: python -m unittest discover -s tests -v"""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
# Loading model.py normally loads package __init__ (requires HA). Stub that
# package while testing the dependency-free parser.
import types
package = types.ModuleType("custom_components")
package.__path__ = [str(pathlib.Path(__file__).resolve().parents[1] / "custom_components")]
sys.modules["custom_components"] = package
component = types.ModuleType("custom_components.ricoh_im4500")
component.__path__ = [str(pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "ricoh_im4500")]
sys.modules["custom_components.ricoh_im4500"] = component
from custom_components.ricoh_im4500.const import COUNTER_TABLE
from custom_components.ricoh_im4500.model import parse_counters, parse_table_rows


class RicohModelTests(unittest.TestCase):
    def test_discover_every_counter_including_duplicate_type(self):
        d = {}
        for index, ctype, name, value, unit in [(1, 10, "Counter: Machine Total", 100, 8),
                                                 (8, 10, "Counter: Machine Total", 100, 8),
                                                 (9, 700, "A3", 3, 8),
                                                 (10, 701, "Duplex", 41, 50),
                                                 (20, 9999, "Extra Firmware Counter", 19, 8)]:
            for col, data in {2: ctype, 4: unit, 5: name, 9: value}.items():
                d[f"{COUNTER_TABLE}.{col}.{index}"] = str(data)
        parsed = parse_counters(d)
        self.assertEqual(len(parsed), 5)
        self.assertEqual(parsed["ricoh_counter_8"].value, 100)
        self.assertEqual(parsed["ricoh_counter_10"].unit, "lượt")
        self.assertIn("Extra Firmware", parsed["ricoh_counter_20"].name)
        self.assertEqual(parsed["ricoh_counter_9"].attributes["counter_type"], 700)


    def test_native_counter_name_overrides_type_code(self):
        d = {
            f"{COUNTER_TABLE}.2.1": "10",
            f"{COUNTER_TABLE}.4.1": "8",
            f"{COUNTER_TABLE}.5.1": "Counter: Machine Total",
            f"{COUNTER_TABLE}.9.1": "518012",
            f"{COUNTER_TABLE}.2.23": "610",
            f"{COUNTER_TABLE}.4.23": "8",
            f"{COUNTER_TABLE}.5.23": "Total Prints: Full Color A3",
            f"{COUNTER_TABLE}.9.23": "8272",
        }
        out = parse_counters(d)
        self.assertEqual(out["ricoh_counter_1"].value, 518012)
        self.assertIn("Full Color A3", out["ricoh_counter_23"].name)

    def test_coverage_raw_value_never_fake_percentage(self):
        d = {
            f"{COUNTER_TABLE}.2.213": "1604",
            f"{COUNTER_TABLE}.4.213": "51",
            f"{COUNTER_TABLE}.5.213": "Coverage: Full Color: Printer",
            f"{COUNTER_TABLE}.9.213": "2003803",
        }
        metric = parse_counters(d)["ricoh_counter_213"]
        self.assertEqual(metric.value, 2003803)
        self.assertIsNone(metric.unit)
        self.assertEqual(metric.kind, "measurement")

    def test_missing_values_are_skipped_not_zero(self):
        parsed = parse_counters({f"{COUNTER_TABLE}.5.1": "Name only",
                                 f"{COUNTER_TABLE}.9.2": "not a number"})
        self.assertEqual(parsed, {})

    def test_multi_part_indices(self):
        rows = parse_table_rows({"1.2.3.9.1.2": "700", "1.2.3.6.1.2": "Black"}, "1.2.3")
        self.assertEqual(rows["1.2"][9], "700")


if __name__ == "__main__":
    unittest.main()
