"""Synthetic tests for the month-end series of the comparison; no personal records."""

from datetime import date
import unittest

from portfolio.common import InputError
from portfolio.compare import compare
from portfolio.series import month_ends
from portfolio_fixtures import GERMAN, deposit, model, series, trade

PRICES = [("2024-01-02", "10"), ("2024-01-31", "12"), ("2024-02-29", "15"), ("2024-03-28", "20")]
HELD_A = {"A": {"price": "7", "category": "equities", "tax_class": "equity_fund"}}


def rows_of(data, tax_mode=None):
    return compare(data, None, tax_mode)["month_end_series"]["rows"]


def column(rows, name):
    return [row[name] for row in rows]


class MonthEndTests(unittest.TestCase):
    def test_month_ends_then_the_valuation_date(self):
        self.assertEqual(month_ends(date(2024, 1, 15), date(2024, 3, 10)), [date(2024, 1, 31), date(2024, 2, 29), date(2024, 3, 10)])
        self.assertEqual(month_ends(date(2024, 1, 15), date(2024, 2, 29)), [date(2024, 1, 31), date(2024, 2, 29)])

    def test_same_strategy_has_the_same_value_every_month(self):
        events = [deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "FUND", "90", "-900")]
        data = model(events, PRICES, {"FUND": {"price": "20", "category": "equities", "tax_class": "equity_fund"}})
        result = compare(data, None)
        rows = result["month_end_series"]["rows"]
        self.assertEqual(column(rows, "date"), ["2024-01-31", "2024-02-29", "2024-03-28"])
        self.assertEqual(column(rows, "actual_value"), ["1180.00", "1450.00", "1900.00"])
        self.assertEqual(column(rows, "benchmark_value"), column(rows, "actual_value"))
        self.assertEqual(column(rows, "actual_gain"), ["180.00", "450.00", "900.00"])
        self.assertEqual(result["month_end_series"]["basis"], "before_tax")
        self.assertEqual(result["month_end_series"]["unknown_month_ends"], 0)

    def test_last_row_is_the_valuation_itself(self):
        events = [deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "A", "100", "-1000")]
        result = compare(model(events, PRICES, HELD_A), None)
        last, view = result["month_end_series"]["rows"][-1], result["views"]["before_tax"]
        self.assertEqual((last["actual_value"], last["benchmark_value"]), (view["actual_value"], view["benchmark_value"]))


class UnknownValueTests(unittest.TestCase):
    EVENTS = [deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "A", "100", "-1000")]

    def test_holding_without_a_price_makes_the_month_unknown_not_zero(self):
        result = compare(model(self.EVENTS, PRICES, HELD_A), None)["month_end_series"]
        self.assertEqual(column(result["rows"], "actual_value"), [None, None, "700.00"])
        self.assertEqual(column(result["rows"], "actual_gain"), [None, None, "-300.00"])
        self.assertEqual(result["rows"][0]["unknown"], ["broker: no price within 7 days for A"])
        self.assertEqual(result["unknown_month_ends"], 2)
        self.assertNotIn("unknown", result["rows"][-1])

    def test_price_history_values_a_holding_and_an_old_price_is_not_used(self):
        data = model(self.EVENTS, PRICES, HELD_A)
        data["actual"]["price_history"] = {"A": series([("2024-01-30", "11"), ("2024-02-10", "9")])}
        self.assertEqual(column(rows_of(data), "actual_value"), ["1100.00", None, "700.00"])

    def test_sold_holding_needs_no_price(self):
        events = self.EVENTS + [trade("2024-01-20", "sell", "A", "-100", "1200")]
        self.assertEqual(column(rows_of(model(events, PRICES)), "actual_value"), ["1200.00", "1200.00", "1200.00"])


class AccountValueTests(unittest.TestCase):
    """An old account known only by its total result, emptied into the broker account."""
    EVENTS = [
        deposit("2023-12-15", "1000", "old"),
        {"date": "2024-02-28", "type": "realized_lump", "account": "old", "amount": "200"},
        {"date": "2024-02-28", "type": "internal", "account": "old", "amount": "-1200"},
        {"date": "2024-03-02", "type": "internal", "account": "broker", "amount": "1200"},
    ]
    PRICES = [("2023-12-15", "10")] + PRICES

    def data(self):
        data = model(self.EVENTS, self.PRICES)
        data["actual"]["account_values"] = {"old": {"points": [{"date": "2024-01-31", "value": "1100"}], "source": "Statement", "evidence": "independent"}}
        return data

    def test_account_value_is_used_and_a_month_without_one_is_unknown(self):
        result = compare(self.data(), None)["month_end_series"]
        self.assertEqual(column(result["rows"], "date"), ["2023-12-31", "2024-01-31", "2024-02-29", "2024-03-28"])
        self.assertEqual(column(result["rows"], "actual_value"), [None, "1100.00", "1200.00", "1200.00"])
        self.assertEqual(result["rows"][0]["unknown"], ["old: no account value for this day"])
        self.assertEqual(result["account_value_sources"], [{"account": "old", "source": "Statement", "evidence": "independent", "points": 1}])

    def test_money_between_own_accounts_still_counts(self):
        february = rows_of(self.data())[2]
        self.assertEqual((february["date"], february["actual_value"], february["net_money_in"]), ("2024-02-29", "1200.00", "1000.00"))

    def test_account_values_are_validated(self):
        for points in ([], [{"date": "2024-01-31", "value": "1"}, {"date": "2024-01-31", "value": "2"}], [{"date": "31.01.2024", "value": "1"}]):
            data = self.data()
            data["actual"]["account_values"]["old"]["points"] = points
            with self.assertRaises(InputError):
                compare(data, None)


class TaxBasisTests(unittest.TestCase):
    EVENTS = [deposit("2024-01-02", "1000")]

    def outside(self, **extra):
        data = model(self.EVENTS, PRICES, tax=GERMAN)
        data["actual"]["taxes_outside_portfolio"] = [{"year": 2023, "assessed_tax": "100", "withheld_in_portfolio": "0", **extra}]
        return compare(data, None)["month_end_series"]

    def test_tax_paid_through_a_tax_return_comes_off_from_its_payment_day(self):
        result = self.outside(paid_on="2024-02-10")
        self.assertEqual(result["basis"], "after_tax")
        self.assertEqual(column(result["rows"], "actual_value"), ["1000.00", "900.00", "900.00"])

    def test_undated_tax_comes_off_in_the_last_row_and_is_noted(self):
        result = self.outside()
        self.assertEqual(column(result["rows"], "actual_value"), ["1000.00", "1000.00", "900.00"])
        self.assertTrue(any("without paid_on" in note for note in result["notes"]))

    def test_before_tax_adds_recorded_tax_back(self):
        events = self.EVENTS + [{"date": "2024-02-10", "type": "tax", "account": "broker", "tax": "-50"}]
        self.assertEqual(column(rows_of(model(events, PRICES)), "actual_value"), ["1000.00", "1000.00", "1000.00"])


if __name__ == "__main__":
    unittest.main()
