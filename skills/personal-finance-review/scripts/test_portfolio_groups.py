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



class ByYearTests(unittest.TestCase):
    BENCH = [("2023-01-02", "10"), ("2023-12-29", "12"), ("2024-03-28", "15")]

    def result(self, year_end_price=True):
        data = model([deposit("2023-01-02", "1000"), trade("2023-01-02", "buy", "A", "10", "-100"),
                      trade("2024-02-01", "sell", "A", "-5", "90")], self.BENCH,
                     {"A": {"price": "20", "category": "equities", "tax_class": "equity_fund"}})
        points = [{"date": "2023-12-29", "price": "15"}] if year_end_price else []
        data["actual"].update(asset_groups={"A": "ETFs"}, price_history={"A": {"points": points + [{"date": "2024-03-28", "price": "20"}]}})
        return compare(data, None)

    def test_each_year_is_the_change_in_the_parts_and_adds_up_to_the_gain_line(self):
        result = self.result()
        years = result["gain_by_group"]["years"]
        # 2023: 10 held at 15 that cost 100 (+50). 2024: sold 5 for 90 that cost 50 (+40), 5 held at 20 that cost 50 (+50): +40 more.
        self.assertEqual([(year["label"], year["total"], year["parts"][0]["amount"]) for year in years], [("2023", "50.00", "50.00"), ("2024", "40.00", "40.00")])
        self.assertEqual(years[0]["parts"][0]["items"], [{"label": "A", "amount": "50.00"}])
        self.assertEqual((years[0]["start"], years[0]["end"], years[1]["start"]), (None, "2023-12-31", "2023-12-31"))
        self.assertEqual(check(result, "gain-by-group-by-year-adds-up")["status"], "matched")

    def test_a_year_or_less_has_its_return_over_the_period_and_longer_has_it_per_year(self):
        found = self.result()["gain_by_group"]
        # 2023: 1,000 paid in grows to 1,050. 2024: 1,050 grows to 1,090 by 28 March.
        self.assertEqual([(year["return_per_year"], year["actual_return"]) for year in found["years"]], [(False, 0.05), (False, 0.038095)])
        # All of it: 1,000 grows to 1,090 in 451 days, so the rate per year is below the 9% in total.
        self.assertTrue(found["return_per_year"])
        self.assertAlmostEqual(found["actual_return"], 1.09 ** (365 / 451) - 1, places=5)
        self.assertGreater(found["benchmark_return"], found["actual_return"])

    def test_a_deposit_inside_the_period_counts_from_its_day(self):
        data = model([deposit("2023-01-02", "1000"), deposit("2023-07-03", "1000")], self.BENCH, {})
        found = compare(data, None)["gain_by_group"]
        # Cash that earns nothing returns 0%, however much arrived on the way.
        self.assertEqual(found["actual_return"], 0.0)

    def test_a_year_end_without_a_known_value_joins_its_year_with_the_next(self):
        years = self.result(year_end_price=False)["gain_by_group"]["years"]
        self.assertEqual([(year["label"], year["total"]) for year in years], [("2023\u20132024", "90.00")])

if __name__ == "__main__":
    unittest.main()
