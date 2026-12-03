import unittest

from retry import should_retry


class RetryTests(unittest.TestCase):
    def test_recent_first_failure_is_retryable(self):
        self.assertTrue(should_retry(attempts=1, elapsed_seconds=0))
