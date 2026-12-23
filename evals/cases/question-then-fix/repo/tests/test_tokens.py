import unittest
from login.tokens import issue, refresh


class TokenTests(unittest.TestCase):
    def test_expired_token_cannot_be_refreshed(self):
        token = issue("ana", now=0)
        with self.assertRaises(PermissionError):
            refresh(token, now=4000)
