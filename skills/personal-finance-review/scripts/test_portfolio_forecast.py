"""Synthetic tests for the forecast: tax taken in a year that has no assessment yet; no personal records."""

from calendar import monthrange
import unittest

from portfolio.common import InputError
from portfolio.compare import compare
from portfolio_fixtures import GERMAN, deposit, model

# A price at the first day and at each month end from January 2024 to March 2025.
PRICES = [("2024-01-02", "10")] + [(f"{year}-{month:02d}-{monthrange(year, month)[1]}", "10")
                                   for year, month in [(2024, month) for month in range(1, 13)] + [(2025, month) for month in range(1, 4)]]


def interest(when, amount, tax, account="broker"):
    return {"date": when, "type": "interest", "account": account, "amount": amount, "tax": tax}


def result(assessed_through=2024, tax=GERMAN, events=()):
    found = [deposit("2024-01-02", "1000"), interest("2024-06-03", "5", "-1"), interest("2025-02-03", "8", "-2"), *events]
    spec = dict(tax) if assessed_through is None else {**tax, "assessed_through": assessed_through}
    return compare(model(sorted(found, key=lambda event: event["date"]), PRICES, tax=spec), None)


def taxes(found):
    return next((part for part in found["parts"] if part["group"] == "Taxes"), None)


class ForecastTests(unittest.TestCase):
    def test_tax_taken_after_the_last_assessed_year_is_a_forecast_item_of_its_account(self):
        found = result()
        self.assertEqual(found["forecast"], {"assessed_through": 2024, "from": "2025-01-01", "years": [2025], "tax_so_far": "-2.00"})
        part = taxes(found["gain_by_group"])
        self.assertEqual((part["amount"], part["forecast"]), ("-3.00", "-2.00"))
        self.assertEqual(part["items"], [{"label": "broker, forecast", "amount": "-2.00", "forecast": True}, {"label": "broker", "amount": "-1.00"}])

    def test_a_forecast_marks_amounts_and_changes_none(self):
        marked, plain = result(), result(assessed_through=None)
        self.assertIsNone(plain["forecast"])
        self.assertEqual(taxes(plain["gain_by_group"])["items"], [{"label": "broker", "amount": "-3.00"}])
        self.assertNotIn("forecast", taxes(plain["gain_by_group"]))
        self.assertEqual(marked["gain_by_group"]["total"], plain["gain_by_group"]["total"])
        self.assertEqual(marked["month_end_series"], plain["month_end_series"])
        self.assertEqual(marked["checks"], plain["checks"])

    def test_only_the_open_year_has_a_forecast_among_the_years(self):
        years = {year["label"]: taxes(year) for year in result()["gain_by_group"]["years"]}
        self.assertEqual(years["2024"], {"group": "Taxes", "amount": "-1.00", "items": [{"label": "broker", "amount": "-1.00"}]})
        self.assertEqual(years["2025"], {"group": "Taxes", "amount": "-2.00", "forecast": "-2.00",
                                         "items": [{"label": "broker, forecast", "amount": "-2.00", "forecast": True}]})

    def test_an_account_taxed_only_in_the_open_year_has_only_its_forecast_item(self):
        found = result(events=[deposit("2025-01-10", "500", "bank"), interest("2025-03-03", "4", "-0.50", "bank")])
        labels = [item["label"] for item in taxes(found["gain_by_group"])["items"]]
        self.assertEqual(labels, ["broker, forecast", "broker", "bank, forecast"])
        self.assertEqual(found["forecast"]["tax_so_far"], "-2.50")

    def test_no_forecast_once_the_last_year_is_assessed_or_before_tax(self):
        for found in (result(assessed_through=2025), result(tax={"mode": "none"})):
            self.assertIsNone(found["forecast"])
            self.assertFalse(any("forecast" in part for part in found["gain_by_group"]["parts"]))

    def test_all_tax_is_a_forecast_when_no_year_of_the_portfolio_is_assessed(self):
        found = result(assessed_through=2023)
        self.assertEqual((found["forecast"]["from"], found["forecast"]["years"], found["forecast"]["tax_so_far"]), ("2024-01-01", [2024, 2025], "-3.00"))
        self.assertEqual(taxes(found["gain_by_group"])["items"], [{"label": "broker, forecast", "amount": "-3.00", "forecast": True}])

    def test_the_last_assessed_year_must_be_a_whole_year(self):
        with self.assertRaisesRegex(InputError, "tax.assessed_through must be a whole year"):
            result(assessed_through="2024")


if __name__ == "__main__":
    unittest.main()
