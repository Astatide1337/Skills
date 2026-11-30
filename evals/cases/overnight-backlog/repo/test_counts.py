import unittest

from counts import needs_reorder, total_stock


class CountsTests(unittest.TestCase):
    def test_total_counts_units(self):
        self.assertEqual(total_stock({"bolts": 4, "washers": 6}), 10)

    def test_reorder_below_threshold(self):
        self.assertTrue(needs_reorder(2, 3))
        self.assertFalse(needs_reorder(4, 3))
