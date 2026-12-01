import sys
import unittest
from decimal import Decimal
from pathlib import Path

# Make `app.server` importable however this file is run: directly
# (`python failure/tests/test_adapter.py`), via unittest discovery, or from
# another working directory. The repository root is two levels up.
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from app.server import amount, integer  # noqa: E402

class ValidationTests(unittest.TestCase):
    def test_amount(self):
        self.assertEqual(amount('100.01', 'amount'), '100.01')
        with self.assertRaises(ValueError): amount('1.001', 'amount')
        with self.assertRaises(ValueError): amount('-1', 'amount')
        with self.assertRaises(ValueError): amount('nan', 'amount')
        with self.assertRaises(ValueError): amount(True, 'amount')
    def test_limits(self):
        self.assertEqual(amount('0', 'rate', Decimal('0'), Decimal('100')), '0.00')
        with self.assertRaises(ValueError): integer(True, 'months', 1, 600)

if __name__ == '__main__': unittest.main()
