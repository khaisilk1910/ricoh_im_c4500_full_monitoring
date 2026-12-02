"""Static tests of SNMPv3 error classification without pysnmp/HA dependencies."""
import ast
from pathlib import Path
import unittest

src = Path(__file__).resolve().parents[1] / 'custom_components' / 'ricoh_im4500' / 'snmp_client.py'
module = ast.parse(src.read_text())
function = next(node for node in module.body if isinstance(node, ast.FunctionDef) and node.name == '_classify_snmp_error')
namespace = {}
exec(compile(ast.Module(body=[function], type_ignores=[]), str(src), 'exec'), namespace)
classify = namespace['_classify_snmp_error']

class DiagnosticTests(unittest.TestCase):
    def test_timeout(self):
        self.assertEqual(classify('No SNMP response received before timeout'), 'timeout')
    def test_bad_user(self):
        self.assertEqual(classify('usmStatsUnknownUserNames'), 'auth_failed')
    def test_bad_digest(self):
        self.assertEqual(classify('wrongDigest'), 'auth_failed')
    def test_context(self):
        self.assertEqual(classify('unknownContextName'), 'invalid_context')
    def test_no_access(self):
        self.assertEqual(classify('authorizationError'), 'no_access')
    def test_unknown(self):
        self.assertEqual(classify('something unexpected'), 'snmp_error')

if __name__ == '__main__':
    unittest.main()
