"""Twelve individually collected cases for the amount-to-cents conversion."""

import os
import unittest

from campus_market.models import DomainError, money_cents


class MoneyCentsTests(unittest.TestCase):
    def check_amount(self, case, value, expected, *, allow_zero=False):
        try:
            actual = money_cents(value, allow_zero=allow_zero)
        except DomainError as exc:
            actual = f"DomainError({exc.code})"
        if os.environ.get("LAB4_TRACE") == "1":
            print(
                f"{case} | {value!r} | allow_zero={allow_zero} | "
                f"expected={expected!r} | actual={actual!r}",
                flush=True,
            )
        self.assertEqual(actual, expected)

    def test_u01_normal_price(self):
        self.check_amount("U01", "12.34", 1234)

    def test_u02_minimum(self):
        self.check_amount("U02", "0.01", 1)

    def test_u03_maximum(self):
        self.check_amount("U03", "99999.99", 9999999)

    def test_u04_zero_allowed(self):
        self.check_amount("U04", "0", 0, allow_zero=True)

    def test_u05_zero_rejected_by_default(self):
        self.check_amount("U05", "0", "DomainError(VALIDATION)")

    def test_u06_negative(self):
        self.check_amount("U06", "-0.01", "DomainError(VALIDATION)")

    def test_u07_above_maximum(self):
        self.check_amount("U07", "100000.00", "DomainError(VALIDATION)")

    def test_u08_excess_precision(self):
        self.check_amount("U08", "1.001", "DomainError(VALIDATION)")

    def test_u09_non_numeric_text(self):
        self.check_amount("U09", "abc", "DomainError(VALIDATION)")

    def test_u10_non_finite(self):
        self.check_amount("U10", "NaN", "DomainError(VALIDATION)")

    def test_u11_missing_value(self):
        self.check_amount("U11", None, "DomainError(VALIDATION)")

    def test_u12_boolean(self):
        self.check_amount("U12", True, "DomainError(VALIDATION)")
