"""Synthetic tests for the tax and social insurance breakdown; no personal records."""

import copy
import json
from pathlib import Path
import tempfile
import unittest

import finance_checks as checks
import tax_breakdown as cli
from taxes import report
from taxes.breakdown import tax_breakdown

CERTIFICATE = {
    "tax_year": 2024, "employer": "Example GmbH", "period": "01.01.-31.12.", "note_health_and_care_total": "10000.00",
    "lines": {"3": "80000.00", "4": "20000.40", "5": "500.10", "22a": "7000.00", "23a": "7000.00", "24a": "4000.00",
              "24c": "800.00", "25": "8000.00", "26": "2000.00", "27": "1000.00"},
}
# Taxable income 70,000 costs 18,763. Without the 2,000 of gains it is 68,000 and 17,923, below the surcharge limit.
ASSESSMENT = {
    "year": 2024, "dated": "2025-06-01", "gross_pay": "80000", "private_sale_gains": "2000", "taxable_income": "70000",
    "tariff": {"tax": "18763"}, "capital": {"income": "3000", "allowance": "1000", "taxed": "2000", "tax": "500"},
    "income_tax": "19263", "surcharge": {"on_tariff_tax": "75.32", "on_capital_tax": "27.50", "total": "102.82"},
    "credited": {"wage_tax": "20001", "wage_surcharge": "500.10", "capital_tax": "750", "capital_surcharge": "41.25"},
    "charges": [{"label": "Late-filing surcharge", "amount": "25.00"}], "net_due": "-1901.53",
    "deductions_shown": {"employer_pension": "7000", "health": "8000", "care": "2000", "employer_subsidies": "4800"},
}
BROKER = {"year": 2024, "provider": "Example Broker", "capital_income": "3000.00", "capital_tax": "750.00",
          "surcharge": "41.25"}


def data(**changes):
    base = {"payroll_certificates": [copy.deepcopy(CERTIFICATE)], "assessments": [copy.deepcopy(ASSESSMENT)],
            "broker_certificates": [dict(BROKER)], "private_sale_gains_label": "crypto gains"}
    base.update(changes)
    return base


def assessed(**changes):
    return [dict(copy.deepcopy(ASSESSMENT), **changes)]


def status(result, check_id):
    return next(check["status"] for check in result["checks"] if check["id"] == check_id)


class TaxBreakdownTest(unittest.TestCase):
    def test_year_is_split_by_kind(self):
        row = tax_breakdown(data())["rows"][0]
        self.assertEqual(row["taxes"], {
            "income_tax_on_salary": "17923.00", "income_tax_on_private_sale_gains": "840.00",
            "tax_on_investment_income": "500.00", "solidarity_surcharge": "102.82", "church_tax": "0.00"})
        self.assertEqual(row["social_insurance"],
                         {"pension": "7000.00", "health": "4000.00", "care": "1200.00", "unemployment": "1000.00"})
        self.assertEqual((row["taxes_total"], row["social_insurance_total"], row["tax_office_charges"], row["total"]),
                         ("19365.82", "13200.00", "25.00", "32590.82"))
        self.assertEqual(row["share_of_gross_pay"], {"salary_tax_and_insurance": "0.3890", "everything": "0.4074"})
        self.assertEqual(row["employer_paid"], {"pension": "7000.00", "health": "4000.00", "care": "800.00", "unemployment": "1000.00"})

    def test_gains_share_is_the_tax_with_them_minus_the_tax_without(self):
        row = tax_breakdown(data())["rows"][0]
        self.assertEqual(row["tax_by_source_with_surcharge"],
                         {"salary": "17923.00", "private_sale_gains": "915.32", "investment_income": "527.50"})
        self.assertEqual(row["surcharge_by_source"],
                         {"salary": "0.00", "private_sale_gains": "75.32", "investment_income": "27.50"})

    def test_consistent_records_pass_every_check(self):
        flows = [{"year": 2024, "provider": "Example Broker", "withheld": "800.00", "returned": "8.75"}]
        result = tax_breakdown(data(broker_tax_flows=flows))
        self.assertEqual({check["status"] for check in result["checks"]}, {"matched"})
        self.assertEqual(status(result, "broker-export-2024-example-broker"), "matched")
        self.assertEqual(cli.exit_code(result), 0)

    def test_two_certificates_in_a_year_add_up(self):
        half = copy.deepcopy(CERTIFICATE)
        half["lines"] = {name: "4000.00" if name in {"22a", "23a"} else "0.00" for name in half["lines"]}
        half["note_health_and_care_total"] = "0.00"
        rest = copy.deepcopy(CERTIFICATE)
        rest["lines"].update({"22a": "3000.00", "23a": "3000.00"})
        result = tax_breakdown(data(payroll_certificates=[half, rest]))
        self.assertEqual(result["rows"][0]["social_insurance"]["pension"], "7000.00")
        self.assertEqual(status(result, "certificate-pension-shares-2024-2"), "matched")

    def test_premiums_paid_directly_count_as_insurance(self):
        shown = dict(ASSESSMENT["deductions_shown"], health="8100", care="2022")
        result = tax_breakdown(data(assessments=assessed(deductions_shown=shown,
                                                         paid_directly={"health": "100", "care": "22"})))
        self.assertEqual(result["rows"][0]["social_insurance"]["health"], "4100.00")
        self.assertEqual(result["rows"][0]["social_insurance"]["care"], "1222.00")
        self.assertEqual(status(result, "health-in-assessment-2024"), "matched")

    def test_note_deducted_as_a_second_premium_needs_review(self):
        shown = dict(ASSESSMENT["deductions_shown"], health="18000")
        result = tax_breakdown(data(assessments=assessed(deductions_shown=shown)))
        self.assertEqual(status(result, "health-in-assessment-2024"), "review")
        self.assertEqual(cli.exit_code(result), 3)
        said = {"health-in-assessment-2024": "The user knows and keeps the assessment as it stands."}
        explained = tax_breakdown(data(assessments=assessed(deductions_shown=shown), check_explanations=said))
        self.assertEqual(status(explained, "health-in-assessment-2024"), "explained")
        self.assertEqual(cli.exit_code(explained), 0)

    def test_capital_income_without_a_broker_record_cannot_be_verified(self):
        result = tax_breakdown(data(broker_certificates=[],
                                    assessments=assessed(credited=dict(ASSESSMENT["credited"], capital_tax="0",
                                                                       capital_surcharge="0"), net_due="-1110.28")))
        self.assertEqual(status(result, "capital-income-source-2024"), "cannot_verify")
        self.assertEqual(status(result, "settlement-2024"), "matched")
        self.assertEqual(cli.exit_code(result), 3)

    def test_assessment_that_does_not_add_up_is_a_difference(self):
        result = tax_breakdown(data(assessments=assessed(income_tax="19300")))
        self.assertEqual(status(result, "assessment-sum-2024"), "difference")
        self.assertEqual(cli.exit_code(result), 2)

    def test_whole_euro_rounding_by_the_tax_office_is_a_rounding_match(self):
        result = tax_breakdown(data(assessments=assessed(gross_pay="80001")))
        self.assertEqual(status(result, "gross-pay-2024"), "rounding_match")
        self.assertEqual(cli.exit_code(result), 0)

    def test_year_without_assessment_is_in_progress_and_outside_the_totals(self):
        new = {"tax_year": 2025, "lines": {"3": "1000.00", "4": "100.00", "5": "0.00", "23a": "93.00", "25": "80.00",
                                           "24a": "40.00", "26": "20.00", "24c": "8.00", "27": "13.00"}}
        result = tax_breakdown(data(
            payroll_certificates=[copy.deepcopy(CERTIFICATE), new],
            broker_tax_flows=[{"year": 2025, "provider": "Example Broker", "withheld": "50", "returned": "10",
                               "through": "2025-06-30"}],
            prepayments_for_open_years=[{"year": 2025, "due": "2025-03-10", "income_tax": "100", "surcharge": "5"}]))
        self.assertEqual([row["year"] for row in result["rows"]], [2024])
        self.assertEqual(result["totals"]["total"], "32590.82")
        year = result["years_in_progress"][0]
        self.assertEqual(year["year"], 2025)
        self.assertEqual(year["payroll"]["social_insurance"],
                         {"pension": "93.00", "health": "40.00", "care": "12.00", "unemployment": "13.00"})
        self.assertEqual(year["brokers"][0]["net_withheld"], "40.00")
        self.assertEqual(year["prepayments_set_by_tax_office"],
                         {"total": "105.00", "due": ["2025-03-10"], "payment_seen": False})
        self.assertIn("2025 has no assessment yet, so it is not in the totals.", result["gaps"])

    def test_pies_and_money_use_rows_come_with_the_result(self):
        result = tax_breakdown(data())
        self.assertEqual(result["breakdowns"]["by_kind"][1], {"label": "Income tax on crypto gains", "amount": "840.00"})
        self.assertEqual([part["label"] for part in result["breakdowns"]["social_insurance"]],
                         ["Pension insurance", "Health insurance", "Long-term care insurance", "Unemployment insurance"])
        self.assertEqual(result["money_use_years"][0]["income_tax"],
                         {"assessed": "19365.82", "investment_tax_credited": "791.25", "office_charges": "25.00"})

    def test_undeclared_losses_are_listed_and_stay_out_of_the_totals(self):
        loss = {"year": 2025, "kind": "Crypto sold within a year", "amount": "-480.25", "detail": "Not in the assessment."}
        with_loss, without = tax_breakdown(data(undeclared_losses=[loss])), tax_breakdown(data())
        self.assertEqual(with_loss["undeclared_losses"], [loss])
        self.assertEqual(with_loss["totals"], without["totals"])
        self.assertIn("## Losses not declared (not in the totals)", report.summary(with_loss))
        self.assertIn("2025, Crypto sold within a year: EUR -480.25", report.summary(with_loss))
        for bad in ({**loss, "amount": "480.25"}, {**loss, "kind": ""}, {**loss, "year": "2025"}):
            with self.subTest(bad=bad), self.assertRaises(checks.InputError):
                tax_breakdown(data(undeclared_losses=[bad]))

    def test_report_rounds_a_share_once(self):
        row = {"total": "42649.00", "gross_pay": "100000.00", "social_insurance_total": "10000.00",
               "tax_by_source_with_surcharge": {"salary": "20000.00"}}
        self.assertEqual(report.shares(row), ("42.6%", "30.0%"))  # not 0.4265 first and then 42.7%

    def test_bad_input_is_rejected(self):
        float_pay = copy.deepcopy(CERTIFICATE)
        float_pay["lines"]["3"] = 80000.0
        bad = [
            data(assessments=[]),
            data(assessments=assessed() + assessed()),
            data(assessments=assessed(year=1999)),
            data(assessments=assessed(tariff=None)),
            data(assessments=assessed(surcharge={"total": "102.82", "soli": "1"})),
            data(assessments=assessed(surcharge={"on_tariff_tax": "75.32"})),
            data(payroll_certificates=[float_pay]),
            data(payroll_certificates=[dict(CERTIFICATE, lines={"gross": "1"})]),
            data(period={"start": "2025-01-01", "end": "2024-12-31"}),
        ]
        for case in bad:
            with self.subTest(case=case), self.assertRaises(checks.InputError):
                tax_breakdown(case)

    def test_command_line_writes_result_table_and_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            source, target = Path(folder, "input.json"), Path(folder, "result.json")
            table, summary = Path(folder, "by-year.csv"), Path(folder, "summary.md")
            source.write_text(json.dumps(data()), encoding="utf-8")
            code = cli.main([str(source), "--output", str(target), "--table", str(table), "--summary", str(summary)])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(target.read_text(encoding="utf-8"))["totals"]["total"], "32590.82")
            rows = table.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(rows), 3)
            self.assertTrue(rows[2].startswith("total,80000.00,17923.00,840.00,500.00,102.82,0.00,19365.82,"))
            text = summary.read_text(encoding="utf-8")
            self.assertIn("| Income tax on crypto gains | 840.00 | 1.1% |", text)
            self.assertIn("| **Total** | **32,590.82** | **40.7%** |", text)


if __name__ == "__main__":
    unittest.main()
