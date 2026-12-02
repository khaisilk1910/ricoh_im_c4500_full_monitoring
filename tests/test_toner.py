"""Ton er supply tests using Printer-MIB schema, no Home Assistant runtime required."""
import pathlib
import sys
import types
import unittest

root = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
if 'custom_components' not in sys.modules:
    parent = types.ModuleType('custom_components')
    parent.__path__ = [str(root / 'custom_components')]
    sys.modules['custom_components'] = parent
if 'custom_components.ricoh_im4500' not in sys.modules:
    module = types.ModuleType('custom_components.ricoh_im4500')
    module.__path__ = [str(root / 'custom_components' / 'ricoh_im4500')]
    sys.modules['custom_components.ricoh_im4500'] = module
from custom_components.ricoh_im4500.const import PRINTER_SUPPLIES_ROOT
from custom_components.ricoh_im4500.model import parse_toner_supplies


def supply_raw(rows):
    raw = {}
    for idx, kind, name, level, cap in rows:
        base = f'{PRINTER_SUPPLIES_ROOT}'
        for col, value in {4: 4 if kind == 4 else 3, 5: kind, 6: name,
                           7: 19, 8: cap, 9: level}.items():
            raw[f'{base}.{col}.1.{idx}'] = str(value)
    return raw


class TonerModelTests(unittest.TestCase):
    def test_im_c4500_toner_levels_and_waste(self):
        raw = supply_raw([
            (1, 3, 'Black Toner', 30, 100),
            (2, 4, 'Waste Toner', 100, 100),
            (3, 3, 'Cyan Toner', 50, 100),
            (4, 3, 'Magenta Toner', 60, 100),
            (5, 3, 'Yellow Toner', 40, 100),
        ])
        m = parse_toner_supplies(raw)
        self.assertEqual({c: m[f'toner_{c}'].value for c in ('black','cyan','magenta','yellow')},
                         {'black':30, 'cyan':50, 'magenta':60, 'yellow':40})
        self.assertEqual(m['waste_toner_free'].value, 100)
        self.assertEqual(m['waste_toner_free'].attributes['supply_class_code'], 4)
        self.assertEqual(m['toner_low_count'].value, 0)
        self.assertEqual(m['toner_black'].attributes['oid'], f'{PRINTER_SUPPLIES_ROOT}.9.1.1')

    def test_levels_must_be_real_quantities_not_sentinel(self):
        raw = supply_raw([(1, 3, 'Black Toner', -2, 100),
                          (2, 3, 'Cyan Toner', 50, -2),
                          (3, 3, 'Magenta Toner', 0, 100)])
        m = parse_toner_supplies(raw)
        self.assertNotIn('toner_black', m)
        self.assertNotIn('toner_cyan', m)
        self.assertEqual(m['toner_magenta'].value, 0)
        self.assertEqual(m['toner_low_count'].value, 1)
        self.assertEqual(m['toner_low_count'].attributes['low_colors'], ['magenta'])

    def test_reordering_rows_preserves_entity_keys(self):
        raw = supply_raw([(7, 3, 'Yellow Toner', 75, 100),
                          (10, 3, 'Black Toner', 10, 100),
                          (9, 3, 'Cyan Toner', 90, 100)])
        m = parse_toner_supplies(raw)
        self.assertEqual(m['toner_black'].value, 10)
        self.assertEqual(m['toner_low_count'].value, 1)
        self.assertEqual(m['toner_black'].attributes['index'], '1.10')

    def test_waste_free_capacity_not_filled_percentage(self):
        raw = supply_raw([(2, 4, 'Waste Toner', 10, 100)])
        m = parse_toner_supplies(raw)
        self.assertEqual(m['waste_toner_free'].value, 10)
        self.assertTrue(m['waste_toner_free'].attributes['nearly_full'])
        self.assertNotIn('toner_low_count', m)

    def test_unknown_types_do_not_create_false_toner(self):
        raw = supply_raw([(1, 3, 'Black Toner', 90, 100), (2, 4, 'Waste Toner', 70, 100)])
        # Wrong classification from device => do not misidentify.
        raw[f'{PRINTER_SUPPLIES_ROOT}.5.1.1'] = '4'
        raw[f'{PRINTER_SUPPLIES_ROOT}.4.1.2'] = '3'
        m = parse_toner_supplies(raw)
        self.assertNotIn('toner_black', m)
        self.assertNotIn('waste_toner_free', m)

if __name__ == '__main__':
    unittest.main()
