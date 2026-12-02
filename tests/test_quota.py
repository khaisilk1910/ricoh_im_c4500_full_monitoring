"""Test manual billing cycles without requiring a Home Assistant installation."""
import asyncio
from datetime import date, datetime
from importlib.util import spec_from_file_location, module_from_spec
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import sys

PATH = Path(__file__).resolve().parents[1] / 'custom_components' / 'ricoh_im4500' / 'quota.py'


class MemoryStore:
    data = {}
    def __init__(self, hass, version, key): self.key = key
    async def async_load(self): return self.data.get(self.key)
    async def async_save(self, value):
        from copy import deepcopy
        self.data[self.key] = deepcopy(value)


class QuotaTests(TestCase):
    @classmethod
    def setUpClass(cls):
        stubs = {
            'homeassistant': ModuleType('homeassistant'),
            'homeassistant.components': ModuleType('homeassistant.components'),
            'homeassistant.helpers': ModuleType('homeassistant.helpers'),
            'homeassistant.helpers.storage': ModuleType('homeassistant.helpers.storage'),
            'homeassistant.util': ModuleType('homeassistant.util'),
            'homeassistant.util.dt': ModuleType('homeassistant.util.dt'),
        }
        stubs['homeassistant.components'].persistent_notification = SimpleNamespace(async_create=lambda *a, **kw: cls.messages.append(kw))
        stubs['homeassistant.helpers.storage'].Store = MemoryStore
        stubs['homeassistant.util.dt'].now = lambda: datetime(2026, 12, 2, 15, 0)
        cls._patch = patch.dict(sys.modules, stubs)
        cls._patch.start()
        spec = spec_from_file_location('quota_test_impl', PATH)
        cls.mod = module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    @classmethod
    def tearDownClass(cls):
        cls._patch.stop()
        sys.modules.pop('quota_test_impl', None)

    def setUp(self):
        MemoryStore.data = {}
        self.messages = []
        type(self).messages = self.messages
        self.manager = self.mod.QuotaManager(SimpleNamespace(), 'printer_test', lambda: None)
        self.metrics = {'summary_bw_total': SimpleNamespace(value=174700), 'summary_color_total': SimpleNamespace(value=342510)}

    def test_initial_readings_and_quota(self):
        async def run():
            await self.manager.async_set_baseline(bw=174138, color=342041,
                closing_date='2026-11-17', current=(174700,342510))
            s = self.manager.status(self.metrics)
            self.assertEqual(s['bw'], 562)
            self.assertEqual(s['color'], 469)
            self.assertEqual(s['baseline']['date'], '2026-11-17')
            await self.manager.async_check(self.metrics)
            self.assertEqual(len(self.messages), 1) # color warning only
            await self.manager.async_check(self.metrics)
            self.assertEqual(len(self.messages), 1)
        asyncio.run(run())

    def test_alerts_once_and_persist_after_restart(self):
        async def run():
            await self.manager.async_set_baseline(bw=171000, color=341000,
                closing_date='2026-10-20', current=(174700,342510))
            await self.manager.async_check(self.metrics)
            self.assertEqual(len(self.messages), 4) # 2 warn + 2 limits
            again = self.mod.QuotaManager(SimpleNamespace(), 'printer_test', lambda: None)
            await again.async_load()
            await again.async_check(self.metrics)
            self.assertEqual(len(self.messages), 4)
        asyncio.run(run())

    def test_new_period_closes_history_and_resets_used(self):
        async def run():
            await self.manager.async_set_baseline(bw=170000,color=340000,
                closing_date='2026-10-01', current=(174700,342510))
            await self.manager.async_set_baseline(bw=174000,color=342000,
                closing_date='2026-11-24', current=(174700,342510))
            s = self.manager.status(self.metrics)
            self.assertEqual((s['bw'],s['color']), (700,510))
            self.assertEqual(s['history'][0]['bw_used'],4000)
            self.assertEqual(s['history'][0]['color_used'],2000)
        asyncio.run(run())

    def test_correct_baseline_no_spurious_history(self):
        async def run():
            await self.manager.async_set_baseline(bw=174000,color=342000,
                closing_date='2026-11-24', current=(174700,342510))
            await self.manager.async_set_baseline(bw=174138,color=342041,
                closing_date='2026-11-20', current=(174700,342510), new_period=False)
            self.assertEqual(len(self.manager.history), 0)
        asyncio.run(run())

    def test_exact_warning_boundaries_and_remaining(self):
        async def run():
            await self.manager.async_set_baseline(bw=172700, color=342060,
                closing_date='2026-11-16', current=(174700,342510))
            status = self.manager.status(self.metrics)
            self.assertEqual(status['bw'], 2000)
            self.assertEqual(status['color'], 450)
            self.assertEqual(status['limits']['bw_limit']-status['bw'], 500)
            self.assertEqual(status['limits']['color_limit']-status['color'], 50)
            await self.manager.async_check(self.metrics)
            self.assertEqual(len(self.messages), 2)
            self.assertTrue(all('Cảnh báo' in msg['title'] for msg in self.messages))
        asyncio.run(run())

    def test_corrected_baseline_does_not_repeat_notifications(self):
        async def run():
            await self.manager.async_set_baseline(bw=172000,color=342000,
                closing_date='2026-11-17',current=(174700,342510))
            await self.manager.async_check(self.metrics)
            self.assertEqual(len(self.messages), 4)
            await self.manager.async_set_baseline(bw=172010,color=342010,
                closing_date='2026-11-17',current=(174700,342510),new_period=False)
            await self.manager.async_check(self.metrics)
            self.assertEqual(len(self.messages), 4)
        asyncio.run(run())

    def test_future_negative_and_counter_reset(self):
        with self.assertRaises(ValueError):
            self.mod.validate_readings(-1, 3, '2026-11-01')
        with self.assertRaises(ValueError):
            self.mod.validate_readings(100, 3, '2027-01-01')
        with self.assertRaises(ValueError):
            self.mod.validate_readings(200, 3, '2026-11-01', (190, 8))
        s = self.mod.compute_usage({'bw':500,'color':100,'date':'2026-10-01'},(300,190))
        self.assertTrue(s['counter_reset'])
        self.assertIsNone(s['bw'])
        self.assertEqual(s['color'],90)
