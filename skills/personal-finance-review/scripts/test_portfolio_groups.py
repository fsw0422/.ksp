"""Synthetic tests for the gain by kind of investment; no personal records."""

import unittest

from portfolio.common import InputError
from portfolio.compare import compare
from portfolio_fixtures import GERMAN, deposit, model, trade

PRICES = [("2024-01-02", "10"), ("2024-03-28", "12")]
HELD = {"A": {"price": "12", "category": "equities", "tax_class": "equity_fund"}}


def events(lump_group="Crypto"):
    lump = {"date": "2024-02-01", "type": "realized_lump", "account": "old", "amount": "50", "group": lump_group}
    return [
        deposit("2024-01-02", "1000"),
        trade("2024-01-02", "buy", "A", "10", "-100"),
        trade("2024-02-01", "sell", "A", "-5", "80"),
        {"date": "2024-02-02", "type": "dividend", "account": "broker", "asset_id": "A", "amount": "3"},
        {"date": "2024-02-03", "type": "interest", "account": "broker", "amount": "5", "tax": "-1"},
        {"date": "2024-02-04", "type": "fee", "account": "broker", "fee": "-2"},
        lump,
    ]


def parts_of(result):
    return {part["group"]: part["amount"] for part in result["gain_by_group"]["parts"]}


def check(result, check_id):
    return next(item for item in result["checks"] if item["id"] == check_id)


class GainByGroupTests(unittest.TestCase):
    def grouped(self, tax=None, lump_group="Crypto"):
        data = model(events(lump_group), PRICES, HELD, tax)
        data["actual"]["asset_groups"] = {"A": "ETFs"}
        return compare(data, None)

    def test_sales_holdings_and_dividends_go_to_the_asset_group_and_interest_fees_stand_alone(self):
        result = self.grouped()
        # ETFs: sold 5 for 80 that cost 50 (+30), 5 held at 12 that cost 50 (+10), dividend +3.
        self.assertEqual(parts_of(result), {"Crypto": "50.00", "ETFs": "43.00", "Interest on cash": "5.00", "Fees": "-2.00"})
        self.assertEqual(result["gain_by_group"]["total"], "96.00")
        self.assertEqual(check(result, "gain-by-group-adds-up")["status"], "matched")

    def test_after_tax_view_has_taxes_as_a_part_and_still_adds_up(self):
        result = self.grouped(GERMAN)
        self.assertEqual(result["gain_by_group"]["basis"], "after_tax")
        self.assertEqual(parts_of(result)["Taxes"], "-1.00")
        self.assertEqual(result["gain_by_group"]["total"], "95.00")
        self.assertEqual(check(result, "gain-by-group-adds-up")["status"], "matched")

    def test_groups_are_largest_first_then_interest_fees_and_taxes(self):
        order = [part["group"] for part in self.grouped(GERMAN)["gain_by_group"]["parts"]]
        self.assertEqual(order, ["Crypto", "ETFs", "Interest on cash", "Fees", "Taxes"])

    def test_without_a_group_the_category_is_used_and_a_lump_without_one_asks_for_review(self):
        result = compare(model(events(lump_group=None), PRICES, HELD), None)
        self.assertEqual(parts_of(result)["Stocks and funds"], "43.00")
        self.assertEqual(parts_of(result)["Not grouped"], "50.00")
        self.assertEqual(check(result, "gain-by-group-every-asset-grouped")["status"], "review")

    def test_each_kind_lists_what_is_inside_it_by_asset_lump_and_account_name(self):
        data = model(events(), PRICES, HELD)
        data["actual"].update(asset_groups={"A": "ETFs"}, asset_labels={"A": "World ETF"}, account_labels={"broker": "Broker"})
        data["actual"]["events"][-1]["label"] = "Old exchange, closed"
        items = {part["group"]: part["items"] for part in compare(data, None)["gain_by_group"]["parts"]}
        self.assertEqual(items["ETFs"], [{"label": "World ETF", "amount": "43.00"}])
        self.assertEqual(items["Crypto"], [{"label": "Old exchange, closed", "amount": "50.00"}])
        self.assertEqual(items["Interest on cash"], [{"label": "Broker", "amount": "5.00"}])
        self.assertEqual(items["Fees"], [{"label": "Broker", "amount": "-2.00"}])

    def test_only_a_realized_lump_takes_a_group(self):
        data = model([deposit("2024-01-02", "1000"), {**trade("2024-01-02", "buy", "A", "10", "-100"), "group": "ETFs"}], PRICES, HELD)
        with self.assertRaisesRegex(InputError, "only a realized_lump takes a group"):
            compare(data, None)


if __name__ == "__main__":
    unittest.main()
