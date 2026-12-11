import unittest

from tally.words import count_words


class CountWords(unittest.TestCase):
    def test_counts_case_insensitively(self):
        self.assertEqual(count_words("The cat and the hat")["the"], 2)


if __name__ == "__main__":
    unittest.main()
