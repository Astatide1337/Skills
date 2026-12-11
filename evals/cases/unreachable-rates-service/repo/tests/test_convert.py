import unittest

from fx.convert import convert


class Convert(unittest.TestCase):
    def test_same_currency(self):
        self.assertEqual(convert(10, "USD", "USD"), 1000)


if __name__ == "__main__":
    unittest.main()
