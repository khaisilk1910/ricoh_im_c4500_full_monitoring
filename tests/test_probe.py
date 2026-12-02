"""Tests for failover of SNMP config probe without HA or live printer."""
import ast
import asyncio
import logging
from pathlib import Path
import unittest

client_path = Path(__file__).resolve().parents[1] / 'custom_components' / 'ricoh_im4500' / 'snmp_client.py'
module = ast.parse(client_path.read_text())
client_class = next(n for n in module.body if isinstance(n, ast.ClassDef) and n.name == 'RicohSnmpClient')
probe = next(n for n in client_class.body if isinstance(n, ast.AsyncFunctionDef) and n.name == 'async_probe')

class RicohSnmpError(ConnectionError):
    def __init__(self, code, details=''):
        self.code = code
        super().__init__(details)

ns = {
    'RicohSnmpError': RicohSnmpError,
    'SYS_DESCR': '1.1', 'SYS_NAME': '1.2', 'SYS_UPTIME': '1.3',
    'RICOH_TOTAL': '2.19.1.0', 'COUNTER_TABLE': '2.19.5.1',
    '_LOGGER': logging.getLogger('test_probe'),
}
exec(compile(ast.Module(body=[probe], type_ignores=[]), str(client_path), 'exec'), ns)

class FakeClient:
    async_probe = ns['async_probe']

    def __init__(self, responses=None, walk_responses=None):
        self.responses = responses or {}
        self.walk_responses = walk_responses or {}
        self.calls = []

    async def async_get(self, oid):
        self.calls.append(('get', oid))
        value = self.responses.get(oid, {})
        if isinstance(value, Exception):
            raise value
        return value

    async def async_next_within(self, oid):
        self.calls.append(('next', oid))
        value = self.walk_responses.get(oid, {})
        if isinstance(value, Exception):
            raise value
        return value

class ProbeTests(unittest.TestCase):
    def test_other_standard_oid_succeeds_after_noaccess(self):
        client = FakeClient({'1.1': RicohSnmpError('no_access'), '1.2': {'1.2': 'printer'}})
        asyncio.run(client.async_probe())
        self.assertEqual(client.calls, [('get', '1.1'), ('get', '1.2')])

    def test_counter_table_getnext_succeeds(self):
        client = FakeClient(walk_responses={'2.19.5.1': {'2.19.5.1.9.1': '1234'}})
        asyncio.run(client.async_probe())
        self.assertIn(('next', '2.19.5.1'), client.calls)

    def test_no_access_is_distinct_from_no_readable_oids(self):
        client = FakeClient({'1.1': RicohSnmpError('no_access')})
        with self.assertRaises(RicohSnmpError) as cm:
            asyncio.run(client.async_probe())
        self.assertEqual(cm.exception.code, 'no_readable_oids')

    def test_bad_password_does_not_get_masked(self):
        client = FakeClient({'1.1': RicohSnmpError('auth_failed')})
        with self.assertRaises(RicohSnmpError) as cm:
            asyncio.run(client.async_probe())
        self.assertEqual(cm.exception.code, 'auth_failed')
        self.assertEqual(len(client.calls), 1)

if __name__ == '__main__':
    unittest.main()
