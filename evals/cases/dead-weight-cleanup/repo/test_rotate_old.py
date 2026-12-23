import unittest

from rotate_old import rotated_name


class OldRotateTests(unittest.TestCase):
    def test_name(self):
        self.assertEqual(rotated_name("a"), "a.rot")
