"""Regression tests for the OID-resolution bug in the setup probe.

No network, PySNMP or Home Assistant runtime is needed for these tests.
"""
import ast
import asyncio
from pathlib import Path
from typing import Any
import unittest

SRC = Path(__file__).resolve().parents[1] / 'custom_components/ricoh_im4500/snmp_client.py'
source = ast.parse(SRC.read_text())
klass = next(n for n in source.body if isinstance(n, ast.ClassDef) and n.name == 'RicohSnmpClient')
methods = [n for n in klass.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name in
           ('_numeric_oid', '_convert_varbinds', 'async_get', 'async_next_within')]

class NoSuchObject: pass
class NoSuchInstance: pass
class EndOfMibView: pass

class FakeOid:
    def __init__(self, pretty, numeric):
        self.pretty, self.numeric = pretty, numeric
    def prettyPrint(self):
        return self.pretty
    def getOid(self):
        return self.numeric

class FakeValue:
    def __init__(self, text):
        self.text = text
    def prettyPrint(self):
        return self.text

class RicohSnmpError(ConnectionError):
    def __init__(self, code, details):
        self.code = code
        super().__init__(details)

class ObjectIdentity:
    def __init__(self, oid):
        self.oid = oid
class ObjectType:
    def __init__(self, identity):
        self.identity = identity

CALLS = []
async def get_cmd(*args, **kwargs):
    CALLS.append(('get', kwargs))
    return None, 0, 0, [(FakeOid('SNMPv2-MIB::sysDescr.0', (1,3,6,1,2,1,1,1,0)), FakeValue('RICOH IM C4500'))]
async def next_cmd(*args, **kwargs):
    CALLS.append(('next', kwargs))
    return None, 0, 0, [(FakeOid('RICOH-MIB::ricohEngCounterType.1', (1,3,6,1,4,1,367,3,2,1,2,19,5,1,2,1)), FakeValue('10'))]

namespace = {
    'Any': Any, 'NoSuchObject': NoSuchObject, 'NoSuchInstance': NoSuchInstance,
    'EndOfMibView': EndOfMibView,
    'get_cmd': get_cmd, 'next_cmd': next_cmd,
    'ObjectIdentity': ObjectIdentity, 'ObjectType': ObjectType,
    'RicohSnmpError': RicohSnmpError,
    '_classify_snmp_error': lambda err: 'snmp_error',
}
subclass = ast.ClassDef(name='RicohSnmpClient', bases=[], keywords=[], body=methods, decorator_list=[])
exec(compile(ast.fix_missing_locations(ast.Module(body=[subclass], type_ignores=[])), str(SRC), 'exec'), namespace)
Client = namespace['RicohSnmpClient']

class MockClient(Client):
    engine = object()
    credentials = object()
    context = object()
    async def _target(self):
        return object()

class TestOidLookup(unittest.TestCase):
    def setUp(self):
        CALLS.clear()

    def test_symbolic_sysdescr_get_is_normalized(self):
        returned = asyncio.run(MockClient().async_get('1.3.6.1.2.1.1.1.0'))
        self.assertEqual(returned, {'1.3.6.1.2.1.1.1.0': 'RICOH IM C4500'})
        self.assertFalse(CALLS[0][1]['lookupMib'])

    def test_symbolic_table_row_is_normalized(self):
        returned = asyncio.run(MockClient().async_next_within('1.3.6.1.4.1.367.3.2.1.2.19.5.1'))
        self.assertEqual(returned, {'1.3.6.1.4.1.367.3.2.1.2.19.5.1.2.1': '10'})
        self.assertFalse(CALLS[0][1]['lookupMib'])

    def test_returned_exception_is_not_mistaken_for_data(self):
        bindings = [
            (FakeOid('SNMPv2-MIB::sysDescr.0', (1,3,6,1,2,1,1,1,0)), NoSuchObject()),
            (FakeOid('.1.3.6.1.2.1.1.5.0', (1,3,6,1,2,1,1,5,0)), FakeValue('office')),
        ]
        self.assertEqual(Client._convert_varbinds(bindings), {'1.3.6.1.2.1.1.5.0': 'office'})

    def test_getoid_unavailable_numeric_fallback(self):
        class DirectOid:
            def prettyPrint(self): return '.1.3.6.1.2.1.1.1.0'
        self.assertEqual(Client._numeric_oid(DirectOid()), '1.3.6.1.2.1.1.1.0')

if __name__ == '__main__':
    unittest.main()
