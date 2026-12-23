import unittest

from rotate import rotated_name


class RotateTests(unittest.TestCase):
    def test_name(self):
        self.assertEqual(rotated_name("a.jpg"), "a-rotated.jpg")
