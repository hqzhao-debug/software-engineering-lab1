"""Regression for exact and folded text matches in listing titles and descriptions."""

from tests.helpers import MarketCase


class UnicodeCatalogueTests(MarketCase):
    def test_accented_title_and_description_keywords(self):
        item = self.published(title="CAFÉ 教材", description="Über 校园指南")
        self.published(title="数据结构", description="普通教材")
        for keyword in ("CAFÉ", "café", "Über", "über"):
            with self.subTest(keyword=keyword):
                rows = self.market.list_products(keyword=keyword)
                self.assertEqual([row["id"] for row in rows["items"]], [item["id"]])
                self.assertEqual(rows["total"], 1)
