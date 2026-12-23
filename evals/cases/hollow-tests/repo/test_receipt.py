import unittest

from receipt import receipt


class ReceiptTests(unittest.TestCase):
    def test_receipt(self):
        self.assertTrue(receipt("KTR-114", 61).startswith("KTR-114"))
