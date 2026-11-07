"""Synthetic tests for the German tax rules and the taxed benchmark; no personal records."""

from datetime import date
from decimal import Decimal as D
import unittest

from portfolio.common import InputError, money
from portfolio.compare import compare
from portfolio.german_tax import GermanTax, acquisition_factor
from portfolio.prices import PriceSeries
from portfolio_fixtures import GERMAN, deposit, model, series


class GermanTaxTests(unittest.TestCase):
    def test_rate_allowance_and_church_tax(self):
        tax = GermanTax({"filing": "single"})
        self.assertEqual(tax.rate, D("0.26375"))
        self.assertEqual(tax.allowance(2022), D("801"))
        self.assertEqual(tax.allowance(2023), D("1000"))
        self.assertEqual(GermanTax({"filing": "joint"}).allowance(2024), D("2000"))
        church = GermanTax({"church_tax_rate": "0.09"}).rate
        self.assertEqual(church.quantize(D("0.00001")), D("0.27995"))

    def test_allowance_then_tax_and_loss_carry_forward(self):
        tax = GermanTax({})
        self.assertEqual(tax.book(date(2023, 5, 1), D("800"), "interest", "x"), 0)
        self.assertEqual(tax.book(date(2023, 6, 1), D("400"), "interest", "x"), D("200") * D("0.26375"))
        tax.book(date(2023, 7, 1), D("-2000"), "sale", "loss")
        self.assertLess(tax.tax, 0 + D("0.0000001"))
        due = tax.book(date(2024, 2, 1), D("2000"), "sale", "gain")
        self.assertEqual(due, (D("2000") - D("800") - D("1000")) * D("0.26375"))

    def test_vorabpauschale_rules(self):
        tax = GermanTax({})
        prices = PriceSeries.load("p", series([("2023-01-03", "100"), ("2023-12-29", "120"), ("2021-01-04", "50"), ("2021-12-31", "60"), ("2024-01-02", "120"), ("2024-12-30", "110")]), None)
        self.assertEqual(tax.vorabpauschale_per_share(2023, prices)[0], D("1.785"))
        self.assertEqual(tax.vorabpauschale_per_share(2021, prices)[0], 0)
        self.assertEqual(tax.vorabpauschale_per_share(2024, prices)[0], 0)
        self.assertEqual(acquisition_factor(date(2023, 4, 17), 2023), D("0.75"))
        self.assertEqual(acquisition_factor(date(2022, 4, 17), 2023), 1)
        with self.assertRaises(InputError):
            tax.basis_rate(2031)

    def test_benchmark_vorabpauschale_tax_matches_hand_calculation(self):
        events = [deposit("2023-04-17", "1000")]
        points = [("2023-01-03", "100"), ("2023-04-17", "100"), ("2023-12-29", "120"), ("2024-01-02", "120"), ("2024-01-31", "120")]
        result = compare(model(events, points, tax=GERMAN), None)
        event = result["benchmark_after_tax"]["vorabpauschale"][0]
        quantity = D("900") / D("100")
        expected = quantity * D("1.785") * D("0.75") * D("0.7") * D("0.26375")
        self.assertEqual(event["year"], 2023)
        self.assertEqual(event["deemed_received"], "2024-01-02")
        self.assertEqual(event["tax"], money(expected))

    def test_withdrawal_sale_pays_its_tax_restores_reserve_and_credits_earlier_vorabpauschale(self):
        events = [deposit("2023-02-01", "10000"), {"date": "2024-03-01", "type": "withdrawal", "account": "broker", "amount": "-5000"}]
        points = [("2023-01-03", "10"), ("2023-02-01", "10"), ("2023-12-29", "15"), ("2024-01-02", "15"), ("2024-03-01", "20"), ("2024-03-28", "20")]
        result = compare(model(events, points, tax=GERMAN, sell_fee="1"), None)
        taxed = result["benchmark_after_tax"]
        sale = [trade for trade in taxed["trades"] if trade["type"] == "SELL"][0]
        self.assertGreater(D(sale["tax"]), 0)
        cash, invested = D(taxed["cash"]), D(taxed["invested_value"])
        self.assertAlmostEqual(float(cash / (cash + invested)), 0.10, places=5)
        vp_paid = D(taxed["vorabpauschale"][0]["vorabpauschale"])
        self.assertGreater(vp_paid, 0)
        expected_taxable = (D(sale["realized_gain"]) - vp_paid * D(sale["quantity"]) / D("900")) * D("0.7")
        self.assertAlmostEqual(float(D(sale["taxable_gain"])), float(expected_taxable), places=2)
        identity = {check["id"]: check["status"] for check in result["checks"]}
        self.assertEqual(identity["benchmark-gain-identity"], "matched")

    def test_outside_tax_settlement_uses_the_same_yearly_rules(self):
        events = [deposit("2021-01-04", "100")]
        data = model(events, [("2021-01-04", "10"), ("2021-02-01", "10")], tax={"mode": "de"})
        data["actual"]["taxes_outside_portfolio"] = [
            {"year": 2021, "taxable_income": "10801", "withheld_in_portfolio": "0"},
            {"year": 2024, "taxable_income": "21000", "withheld_in_portfolio": "6000"},
        ]
        items = compare(data, None)["actual"]["outside"]["items"]
        self.assertEqual(items[0]["paid_outside_portfolio"], "2637.50")
        self.assertEqual(items[1]["paid_outside_portfolio"], "-725.00")


if __name__ == "__main__":
    unittest.main()
