"""Synthetic tests for the cash-flow-matched comparison; no personal records."""

from datetime import date
from decimal import Decimal as D
import unittest

from portfolio.common import InputError, xirr
from portfolio.compare import compare
from portfolio_fixtures import deposit, model, trade


class StrategyTests(unittest.TestCase):
    def test_same_strategy_gives_zero_difference(self):
        events = [deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "FUND", "90", "-900")]
        data = model(events, [("2024-01-02", "10"), ("2024-06-28", "20")], {"FUND": {"price": "20", "category": "equities", "tax_class": "equity_fund"}})
        result = compare(data, None)
        self.assertEqual(result["views"]["before_tax"]["difference"], "0.00")
        self.assertEqual(result["actual"]["value"], "1900.00")

    def test_reinvested_gain_is_realized_once_and_new_holding_starts_at_its_cost(self):
        events = [
            deposit("2024-01-02", "1000"),
            trade("2024-01-02", "buy", "A", "100", "-1000"),
            trade("2024-03-01", "sell", "A", "-100", "1500"),
            trade("2024-03-01", "buy", "B", "300", "-1500"),
        ]
        data = model(events, [("2024-01-02", "10"), ("2024-06-28", "12")], {"B": {"price": "6", "category": "equities", "tax_class": "equity_fund"}})
        actual = compare(data, None)["actual"]
        self.assertEqual(actual["realized_by_asset"]["A"]["net"], "500.00")
        self.assertEqual(actual["unrealized"], "300.00")
        self.assertEqual(actual["value"], "1800.00")
        self.assertEqual(actual["net_external"], "1000.00")
        self.assertEqual(actual["identity_difference"], "0")

    def test_gains_and_losses_are_kept_apart(self):
        events = [
            deposit("2024-01-02", "1000"),
            trade("2024-01-02", "buy", "A", "10", "-500"), trade("2024-01-02", "buy", "B", "10", "-500"),
            trade("2024-02-01", "sell", "A", "-10", "600"), trade("2024-02-01", "sell", "B", "-10", "450", fee="-1"),
        ]
        actual = compare(model(events, [("2024-01-02", "10"), ("2024-03-01", "10")]), None)["actual"]
        self.assertEqual(actual["realized_by_asset"]["A"]["gains"], "100.00")
        self.assertEqual(actual["realized_by_asset"]["B"]["losses"], "-51.00")
        self.assertEqual(actual["realized"], "49.00")

    def test_missing_valuation_and_oversell_are_rejected(self):
        held = [deposit("2024-01-02", "100"), trade("2024-01-02", "buy", "A", "1", "-100")]
        with self.assertRaises(InputError):
            compare(model(held, [("2024-01-02", "10"), ("2024-02-01", "10")]), None)
        oversold = held + [trade("2024-01-03", "sell", "A", "-2", "200")]
        with self.assertRaises(InputError):
            compare(model(oversold, [("2024-01-02", "10"), ("2024-02-01", "10")], {"A": {"price": "1", "category": "equities"}}), None)

    def test_unmatched_internal_transfer_is_flagged(self):
        events = [deposit("2024-01-02", "100"), {"date": "2024-01-03", "type": "internal", "account": "broker", "amount": "-50"}]
        result = compare(model(events, [("2024-01-02", "10"), ("2024-02-01", "10")]), None)
        status = {check["id"]: check["status"] for check in result["checks"]}
        self.assertEqual(status["internal-transfers-net-to-zero"], "difference")

    def test_negative_cash_needs_review_until_explained(self):
        events = [deposit("2024-01-02", "100"), {"date": "2024-01-03", "type": "tax", "account": "broker", "tax": "-150"}, deposit("2024-01-04", "150")]
        data = model(events, [("2024-01-02", "10"), ("2024-02-01", "10")])
        status = {check["id"]: check["status"] for check in compare(data, None)["checks"]}
        self.assertEqual(status["cash-not-negative-broker"], "review")
        data["actual"]["check_explanations"] = {"cash-not-negative-broker": "Tax debited before a top-up."}
        status = {check["id"]: check["status"] for check in compare(data, None)["checks"]}
        self.assertEqual(status["cash-not-negative-broker"], "explained")

    def test_stress_keeps_cash_unchanged(self):
        events = [deposit("2024-01-02", "1000")]
        data = model(events, [("2024-01-02", "10"), ("2024-02-01", "10")])
        data["scenarios"] = [{"id": "stocks-down", "shocks": {"equities": "-0.50"}}]
        row = compare(data, None)["scenarios"][0]
        self.assertEqual(row["benchmark_value"], "550.00")
        self.assertEqual(row["actual_value"], "1000.00")

    def test_xirr(self):
        rate = xirr([(date(2023, 1, 1), D("-1000")), (date(2024, 1, 1), D("1100"))])
        self.assertAlmostEqual(rate, 0.10, places=6)


class FixedReserveTests(unittest.TestCase):
    PRICES = [("2024-01-02", "10"), ("2024-01-15", "12"), ("2024-02-01", "10"), ("2024-03-01", "20")]

    def run_benchmark(self, events, **benchmark):
        data = model(events, self.PRICES, invested_fraction=None, reserve_amount="400", **benchmark)
        return compare(data, None)["benchmark_before_tax"]

    def test_monthly_schedule_buys_on_the_first_trading_day_of_each_month(self):
        events = [deposit("2024-01-02", "1000"), deposit("2024-01-15", "500")]
        monthly = self.run_benchmark(events, invest_schedule="monthly")
        self.assertEqual([(t["date"], t["cash"]) for t in monthly["trades"]], [("2024-01-02", "-600.00"), ("2024-02-01", "-500.00")])
        self.assertEqual(monthly["cash"], "400.00")
        self.assertEqual(monthly["value"], "2600.00")
        on_arrival = self.run_benchmark(events)
        self.assertEqual([t["date"] for t in on_arrival["trades"]], ["2024-01-02", "2024-01-15"])

    def test_reserve_is_refilled_on_the_next_monthly_date(self):
        events = [deposit("2024-01-02", "1000"), {"date": "2024-02-10", "type": "withdrawal", "account": "broker", "amount": "-300"}]
        result = self.run_benchmark(events, invest_schedule="monthly")
        refill = result["trades"][-1]
        self.assertEqual((refill["date"], refill["type"], refill["cash"], refill["reason"]), ("2024-03-01", "SELL", "300.00", "Refill the cash reserve"))
        self.assertEqual(result["cash"], "400.00")
        self.assertEqual(D(result["shares"]), D("45"))

    def test_withdrawal_above_cash_sells_that_day_and_restores_the_reserve(self):
        events = [deposit("2024-01-02", "1000"), {"date": "2024-02-01", "type": "withdrawal", "account": "broker", "amount": "-500"}]
        result = self.run_benchmark(events, invest_schedule="monthly")
        self.assertEqual((result["trades"][-1]["date"], result["trades"][-1]["cash"]), ("2024-02-01", "500.00"))
        self.assertEqual(result["cash"], "400.00")

    def test_reserve_settings_are_validated(self):
        events = [deposit("2024-01-02", "1000")]
        for benchmark in ({"invested_fraction": "0.9", "reserve_amount": "400"}, {"invested_fraction": None},
                          {"invested_fraction": None, "reserve_amount": "400", "invest_schedule": "weekly"},
                          {"invested_fraction": None, "reserve_amount": "400", "deposit_policy": "split_each_deposit"}):
            with self.assertRaises(InputError):
                compare(model(events, self.PRICES, **benchmark), None)


if __name__ == "__main__":
    unittest.main()
