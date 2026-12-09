"""Regression checks for the title and the zero-balance display."""

import unittest

from campus_market.models import format_money, validate_content


class BusinessRuleTests(unittest.TestCase):
    def test_title_exactly_50_characters_is_valid(self):
        title = "书" * 50
        draft = validate_content({"title": title})
        self.assertEqual(draft["title"], title)

    def test_zero_cent_summary_displays_two_decimals(self):
        self.assertEqual(format_money(0), "0.00")
