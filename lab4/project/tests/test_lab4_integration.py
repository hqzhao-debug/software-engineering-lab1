"""One real transaction across accounts, products, moderation, trades and SQLite."""

import os

from tests.helpers import PASSWORD, MarketCase


class CompleteSaleTests(MarketCase):
    def check_step(self, stage, expected, actual):
        if os.environ.get("LAB4_TRACE") == "1":
            print(f"{stage} | expected={expected!r} | actual={actual!r}", flush=True)
        self.assertEqual(actual, expected, stage)

    def test_one_sale_survives_database_reopen(self):
        seller, buyer, admin = (
            self.market.login(name, PASSWORD)["token"] for name in ("seller", "buyer", "admin")
        )
        actors = [self.market.whoami(token)["username"] for token in (seller, buyer, admin)]
        self.check_step("I01 登录", ["seller", "buyer", "admin"], actors)

        draft = self.market.save_draft(seller, self.content(price="12.34"))
        pid = draft["id"]
        self.check_step("I02 保存草稿", "DRAFT", draft["state"])
        submission = self.market.submit_product(seller, pid, draft["row_version"], "lab4-submit")
        self.check_step(
            "I03 等待审核",
            ("PENDING", "REVIEW"),
            (submission["status"], self.market.get_product(pid, seller)["state"]),
        )
        decision = self.market.review(admin, submission["id"], True, "资料完整")
        item = self.market.get_product(pid)
        self.check_step("I04 通过审核并公开", ("APPROVED", "ON_SALE"), (decision["status"], item["state"]))

        hold = self.market.reserve(buyer, pid, item["content_version"], "明天下午面交", "lab4-hold")
        rid = hold["id"]
        self.check_step(
            "I05 买家预约",
            ("PENDING", "PENDING"),
            (hold["state"], self.market.get_product(pid, seller)["state"]),
        )
        accepted = self.market.confirm(seller, rid, "lab4-confirm")
        self.check_step(
            "I06 卖家确认",
            ("CONFIRMED", "CONFIRMED"),
            (accepted["state"], self.market.get_product(pid, seller)["state"]),
        )
        closed = self.market.complete(seller, rid, "lab4-complete")
        self.check_step("I07 完成预约", "COMPLETED", closed["state"])

        reopened = self.new_market()
        reread = (
            reopened.get_product(pid, seller)["state"],
            reopened.get_reservation(buyer, rid)["state"],
        )
        self.check_step("I08 重开 SQLite 后读取状态", ("SOLD", "COMPLETED"), reread)
        stats = reopened.statistics(admin)
        self.check_step(
            "I09 平台成交汇总",
            (1, 1234, "12.34"),
            (stats["completed"], stats["amount_cents"], stats["amount"]),
        )
        category = next(row for row in stats["categories"] if row["category"] == "教材书籍")
        self.check_step(
            "I10 教材书籍成交汇总", (1, 1234), (category["completed"], category["amount_cents"])
        )
