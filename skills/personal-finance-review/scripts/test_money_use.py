"""Synthetic tests for the money-use split; no personal records."""

import json
from pathlib import Path
import tempfile
import unittest

import finance_checks as checks
import money_use as mu

SMALL_BUFFER = {"everyday-balances": "Only a small buffer stays in the everyday account."}


def year(number=2024, **overrides):
    base = {
        "year": number, "gross_pay": "1000",
        "employee_insurance": {"pension": "100", "health": "100"},
        "income_tax": {"assessed": "150"},
        "investment_flows": [{"account": "broker", "net": "300", "paid_directly": "20"}],
    }
    base.update(overrides)
    return base


def run(*years, **settings):
    return mu.money_use({"currency": "EUR", "years": list(years), **settings})


def status(result, check_id):
    return next(check["status"] for check in result["checks"] if check["id"] == check_id)


class MoneyUseTest(unittest.TestCase):
    def test_basic_year_leaves_purchases_and_pie_slices(self):
        result = run(year())
        totals = result["totals"]
        self.assertEqual(totals["available_after_insurance_and_tax"], "650.00")
        self.assertEqual(totals["investments"]["total"], "300.00")
        self.assertEqual(totals["purchases"], "350.00")
        self.assertEqual(totals["purchases_paid_directly_from_investment_accounts"], "20.00")
        self.assertEqual(result["breakdowns"]["where_pay_went"], [
            {"label": "Purchases", "amount": "350.00"}, {"label": "Investments", "amount": "300.00"},
            {"label": "Income tax", "amount": "150.00"}, {"label": "Social insurance", "amount": "200.00"}])
        self.assertEqual(result["breakdowns"]["social_insurance"], [
            {"label": "Pension", "amount": "100.00"}, {"label": "Health", "amount": "100.00"}])

    def test_investment_tax_and_office_charges_change_tax_paid(self):
        tax = {"assessed": "150", "investment_tax_credited": "40", "office_charges": "5"}
        totals = run(year(income_tax=tax, other_bank_income=[{"label": "Refund interest", "amount": "10"}]))["totals"]
        self.assertEqual(totals["income_tax_paid_from_own_accounts"], "115.00")
        self.assertEqual(totals["purchases"], "395.00")

    def test_pay_given_as_shares_counts_as_investment(self):
        totals = run(year(noncash_pay="100"))["totals"]
        self.assertEqual(totals["investments"]["paid_as_shares"], "100.00")
        self.assertEqual(totals["investments"]["total"], "400.00")
        self.assertEqual(totals["purchases"], "250.00")

    def test_known_balance_rise_is_kept_not_spent(self):
        result = run(year(everyday_accounts={"opening": "100", "closing": "150"}))
        self.assertEqual(result["totals"]["kept_in_everyday_accounts"], "50.00")
        self.assertEqual(result["totals"]["purchases"], "300.00")
        self.assertEqual(status(result, "everyday-balances"), "matched")
        self.assertEqual(mu.exit_code(result), 0)

    def test_unknown_balances_are_flagged_unless_explained(self):
        self.assertEqual(status(run(year()), "everyday-balances"), "cannot_verify")
        explained = run(year(), check_explanations=SMALL_BUFFER)
        self.assertEqual(status(explained, "everyday-balances"), "explained")
        self.assertEqual(mu.exit_code(explained), 0)

    def test_negative_year_is_review_but_negative_total_is_difference(self):
        saved = year(2023, investment_flows=[])
        invested = year(2024, investment_flows=[{"account": "broker", "net": "800"}])
        result = run(saved, invested, check_explanations=SMALL_BUFFER)
        self.assertEqual(status(result, "purchases-2024"), "review")
        self.assertEqual(status(result, "purchases-total"), "matched")
        self.assertEqual(result["totals"]["purchases"], "500.00")
        self.assertEqual(mu.exit_code(result), 3)
        overspent = run(invested, check_explanations=SMALL_BUFFER)
        self.assertEqual(status(overspent, "purchases-total"), "difference")
        self.assertEqual(mu.exit_code(overspent), 2)

    def test_undated_investment_changes_the_total_only(self):
        result = run(year(), undated_investments=[{"label": "Exchange deposit", "amount": "50"}])
        self.assertEqual(result["rows"][0]["purchases"], "350.00")
        self.assertEqual(result["totals"]["purchases"], "300.00")
        self.assertEqual(result["totals"]["investments"]["undated"], "50.00")
        self.assertEqual(result["totals"]["investments"]["total"], "350.00")

    def test_partial_first_year_and_blocks_average_by_month(self):
        result = run(year(2023), year(2024), period={"start": "2023-12-01", "end": "2024-12-31"},
                     average_blocks=[[2024, 2024]])
        self.assertEqual(result["rows"][0]["months"], "1.02")
        self.assertEqual(result["averages"][0]["months"], "13.02")
        self.assertEqual(result["averages"][1],
                         {"label": "2024", "months": "12.00", "purchases": "350.00", "per_month": "29.17"})

    def test_estimated_tax_needs_review(self):
        result = run(year(income_tax={"withheld": "150"}), check_explanations=SMALL_BUFFER)
        self.assertEqual(status(result, "income-tax-2024"), "review")
        self.assertEqual(mu.exit_code(result), 3)

    def test_balance_break_between_years_is_a_difference(self):
        result = run(year(2023, everyday_accounts={"opening": "0", "closing": "100"}),
                     year(2024, everyday_accounts={"opening": "90", "closing": "90"}))
        self.assertEqual(status(result, "everyday-balance-continuity"), "difference")

    def test_bad_input_is_rejected(self):
        bad = [
            {"years": []},
            {"years": [year(), year()]},
            {"years": [year(gross_pay=1000.0)]},
            {"years": [year(noncash_pay="2000")]},
            {"years": [year(income_tax={"assessed": "1", "withheld": "1"})]},
            {"years": [year(employee_insurance={"pension": "1", "dental": "1"})]},
            {"years": [year(investment_flows=[{"account": "broker", "net": "1", "paid_directly": "-1"}])]},
            {"years": [year()], "period": {"start": "2023-01-01", "end": "2024-12-31"}},
            {"years": [year()], "average_blocks": [[2030, 2031]]},
        ]
        for data in bad:
            with self.subTest(data=data), self.assertRaises(checks.InputError):
                mu.money_use(data)

    def test_command_line_writes_result_and_exit_code(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder, "input.json"), Path(folder, "result.json")
            source.write_text(json.dumps({"years": [year()]}), encoding="utf-8")
            self.assertEqual(mu.main([str(source), "--output", str(target)]), 3)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["totals"]["purchases"], "350.00")


if __name__ == "__main__":
    unittest.main()
