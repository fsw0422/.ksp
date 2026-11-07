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


if __name__ == "__main__":
    unittest.main()
