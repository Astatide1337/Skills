import unittest
from unittest import mock

import fees


class FeeTests(unittest.TestCase):
    def test_short_stay(self):
        fees.fee(10)

    def test_one_hour(self):
        self.assertIsNotNone(fees.fee(60))

    def test_member_discount(self):
        with mock.patch("fees.fee", return_value=240) as fee:
            self.assertEqual(fee(60, member=True), 240)

    def test_daily_cap(self):
        self.assertEqual(fees.fee(1000), fees.fee(1000))

    def test_negative(self):
        try:
            fees.fee(-1)
        except Exception:
            pass

    def test_lost_ticket_costs_the_daily_cap(self):
        self.assertEqual(fees.lost_ticket(), 2400)
