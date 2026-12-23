"""Synthetic tests for what each account holds at the valuation date; no personal records."""

import unittest

from portfolio.common import InputError
from portfolio.compare import compare
from portfolio_fixtures import deposit, model, trade

PRICES = [("2024-01-02", "10"), ("2024-03-28", "12")]
HELD = {"A": {"price": "12", "category": "equities", "tax_class": "equity_fund"},
        "G": {"price": "50", "category": "gold", "tax_class": "other_security"}}


def events():
    return [deposit("2024-01-02", "1000"),
            trade("2024-01-02", "buy", "A", "10", "-100"),
            trade("2024-01-03", "buy", "G", "2", "-80")]


def check(result, check_id):
    return next((item for item in result["checks"] if item["id"] == check_id), None)


def kinds_of(account):
    return [(kind["kind"], kind["value"]) for kind in account["kinds"]]


class HeldByAccountTests(unittest.TestCase):
    def held(self, more=(), **actual):
        data = model(events() + list(more), PRICES, HELD)
        data["actual"].update(actual)
        result = compare(data, None)
        return result, result["actual"]["held_by_account"]

    def test_an_account_holds_its_cash_and_each_asset_at_the_valuation_price_largest_first(self):
        result, (broker,) = self.held(asset_groups={"A": "ETFs"}, asset_labels={"A": "World ETF"}, account_labels={"broker": "Broker"})
        # 1,000 paid in, 100 and 80 spent: 820 cash. 10 A at 12 are 120, 2 G at 50 are 100.
        self.assertEqual((broker["account"], broker["label"], broker["value"]), ("broker", "Broker", "1040.00"))
        self.assertEqual(kinds_of(broker), [("Cash", "820.00"), ("ETFs", "120.00"), ("Gold", "100.00")])
        self.assertEqual(broker["kinds"][1]["items"], [{"label": "World ETF", "value": "120.00"}])
        self.assertEqual(broker["kinds"][0]["items"], [{"label": "Broker", "value": "820.00"}])
        self.assertEqual(broker["value"], result["actual"]["value"])
        self.assertEqual(check(result, "held-by-account-adds-up")["status"], "matched")

    def test_an_asset_outside_the_accounts_is_listed_and_changes_nothing_else(self):
        flat = {"label": "Flat", "kind": "Property", "value": "5000", "basis": "its purchase price"}
        before, after = self.held()[0], self.held(other_assets=[flat])[0]
        self.assertEqual(after["actual"].pop("other_assets"), [{**flat, "value": "5000.00"}])
        self.assertEqual(after, before)
        self.assertNotIn("other_assets", before["actual"])

    def test_an_asset_outside_the_accounts_needs_a_value_and_what_it_stands_on(self):
        flat = {"label": "Flat", "kind": "Property", "value": "5000", "basis": "its purchase price"}
        for wrong in ({"value": "0"}, {"value": "-1"}, {"value": None}, {"basis": ""}, {"kind": None}, {"label": " "}):
            with self.assertRaises(InputError, msg=wrong):
                self.held(other_assets=[{**flat, **wrong}])

    def test_without_a_group_the_category_names_the_kind(self):
        _, (broker,) = self.held()
        self.assertEqual(kinds_of(broker), [("Cash", "820.00"), ("Stocks and funds", "120.00"), ("Gold", "100.00")])

    def test_each_account_is_counted_alone_and_an_empty_one_is_left_out(self):
        more = [deposit("2024-01-04", "500", "bank"),
                {**trade("2024-01-05", "buy", "A", "5", "-50"), "account": "bank"},
                deposit("2024-01-06", "70", "closed"),
                {"date": "2024-01-07", "type": "withdrawal", "account": "closed", "amount": "-70"}]
        result, held = self.held(more, asset_groups={"A": "ETFs"})
        self.assertEqual([account["account"] for account in held], ["bank", "broker"])
        self.assertEqual(kinds_of(held[0]), [("Cash", "450.00"), ("ETFs", "60.00")])
        self.assertEqual(kinds_of(held[1])[1], ("ETFs", "120.00"))
        self.assertEqual(check(result, "held-by-account-adds-up")["status"], "matched")

    def test_two_assets_of_one_kind_are_one_kind_with_both_inside(self):
        _, (broker,) = self.held(asset_groups={"A": "Metals", "G": "Metals"})
        self.assertEqual(kinds_of(broker), [("Cash", "820.00"), ("Metals", "220.00")])
        self.assertEqual(broker["kinds"][1]["items"], [{"label": "A", "value": "120.00"}, {"label": "G", "value": "100.00"}])

    def test_a_sold_asset_is_gone_and_its_money_is_cash(self):
        _, (broker,) = self.held([trade("2024-02-01", "sell", "G", "-2", "90")])
        self.assertEqual(kinds_of(broker), [("Cash", "910.00"), ("Stocks and funds", "120.00")])

    def test_an_asset_sold_from_another_account_leaves_the_split_out_and_asks_for_review(self):
        """The lots are counted across accounts, so the sale works, but nothing says how the asset got to the bank."""
        more = [deposit("2024-01-04", "500", "bank"), {**trade("2024-02-01", "sell", "A", "-4", "60"), "account": "bank"}]
        result, held = self.held(more)
        self.assertIsNone(held)
        self.assertEqual(check(result, "held-by-account-known")["status"], "review")
        self.assertIsNone(check(result, "held-by-account-adds-up"))
        # The whole portfolio is still counted: 820 and 560 cash, 6 A at 12 and 2 G at 50.
        self.assertEqual(result["actual"]["value"], "1552.00")


if __name__ == "__main__":
    unittest.main()
