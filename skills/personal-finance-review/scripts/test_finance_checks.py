"""Synthetic behavioral checks; contains no personal financial records."""

from contextlib import redirect_stderr, redirect_stdout
import copy
from decimal import Decimal
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import finance_checks as finance


def cash_check():
    return {
        "id": "cash", "kind": "cash", "unit": "EUR", "quantum": "0.01",
        "coverage": "complete", "evidence": "independent", "link_status": "confirmed",
        "components": [
            {"amount": "0.10", "source": "opening.pdf#p1", "record_id": "opening"},
            {"amount": "0.20", "source": "ledger.csv#row1", "record_id": "deposit"},
        ],
        "expected": {"amount": "0.30", "source": "closing.pdf#p1"},
    }


def snapshot():
    return {
        "as_of": "2026-01-31", "currency": "EUR", "scope": "Synthetic broker only",
        "cash_held": "1000.00",
        "assets": [
            {"id": "fund", "category": "equities", "value": "8000.00"},
            {"id": "gold", "category": "gold", "value": "1000.00"},
        ],
        "adjustments": [{"label": "Tax comparison adjustment", "value": "100.00"}],
    }


class ReconciliationTests(unittest.TestCase):
    def test_decimal_cash_identity_is_exact(self):
        result = finance.reconcile({"checks": [cash_check()]})
        self.assertTrue(result["fully_matched"])
        self.assertEqual(result["checks"][0]["raw_difference"], "0.00")

    def test_one_cent_difference_is_reported(self):
        check = cash_check()
        check["expected"]["amount"] = "0.31"
        result = finance.evaluate_check(check)
        self.assertEqual(result["status"], "difference")
        self.assertEqual(result["raw_difference"], "-0.01")

    def test_partial_coverage_cannot_pass_even_when_amounts_match(self):
        check = cash_check()
        check["coverage"] = "partial"
        self.assertEqual(finance.evaluate_check(check)["status"], "cannot_verify")

    def test_derived_balance_is_not_independent_validation(self):
        check = cash_check()
        check["evidence"] = "derived"
        self.assertEqual(finance.evaluate_check(check)["status"], "arithmetic_only")

    def test_unknown_expected_amount_is_not_zero(self):
        check = cash_check()
        check["expected"]["amount"] = None
        result = finance.evaluate_check(check)
        self.assertEqual(result["status"], "cannot_verify")
        self.assertIsNone(result["raw_difference"])

    def test_missing_provenance_cannot_pass(self):
        check = cash_check()
        del check["components"][0]["source"]
        self.assertEqual(finance.evaluate_check(check)["status"], "cannot_verify")

    def test_inferred_transfer_is_distinct_from_confirmed(self):
        check = cash_check()
        check["kind"] = "transfer"
        check["link_status"] = "inferred"
        self.assertEqual(finance.evaluate_check(check)["status"], "inferred_match")

    def test_split_transfer_with_income_and_tax_conserves_money(self):
        check = cash_check()
        check["kind"] = "transfer"
        check["components"] = [
            {"amount": "10000", "source": "out.csv#t1", "record_id": "out"},
            {"amount": "100", "source": "income.pdf#p1", "record_id": "gross"},
            {"amount": "-25", "source": "income.pdf#p1", "record_id": "tax"},
            {"amount": "-10074", "source": "in.csv#t2", "record_id": "in-1"},
            {"amount": "-1", "source": "in.csv#t3", "record_id": "in-2"},
        ]
        check["expected"] = {"amount": "0", "source": "Conservation of documented own-account transfers"}
        self.assertEqual(finance.evaluate_check(check)["status"], "matched")

    def test_duplicate_component_leg_is_not_double_counted_as_verified(self):
        check = cash_check()
        check["components"].append(copy.deepcopy(check["components"][1]))
        check["expected"]["amount"] = "0.50"
        self.assertEqual(finance.evaluate_check(check)["status"], "difference")

    def test_duplicate_provider_id_is_scoped_to_account(self):
        payload = {"checks": [cash_check()], "transactions": [{"account": "A", "id": "1"}, {"account": "B", "id": "1"}]}
        self.assertTrue(finance.reconcile(payload)["fully_matched"])
        payload["transactions"].append({"account": "A", "id": "1"})
        result = finance.reconcile(payload)
        self.assertFalse(result["fully_matched"])
        self.assertEqual(result["duplicate_transactions"][0]["count"], 2)

    def test_one_transfer_leg_cannot_close_two_separate_transfer_groups(self):
        first = cash_check()
        first["kind"] = "transfer"
        second = copy.deepcopy(first)
        second["id"] = "another-transfer"
        result = finance.reconcile({"checks": [first, second]})
        self.assertFalse(result["fully_matched"])
        self.assertEqual(len(result["reused_transfer_legs"]), 2)
        second["kind"] = "cash"
        self.assertTrue(finance.reconcile({"checks": [first, second]})["fully_matched"])

    def test_rounding_requires_an_explanation_and_preserves_raw_difference(self):
        check = cash_check()
        check["components"] = [{"amount": "0.105", "source": "nav.csv#row1"}]
        check["expected"]["amount"] = "0.11"
        self.assertEqual(finance.evaluate_check(check)["status"], "cannot_verify")
        check["rounding_explanation"] = "The statement prints the valuation at EUR cent precision."
        result = finance.evaluate_check(check)
        self.assertEqual(result["status"], "rounding_match")
        self.assertEqual(result["raw_difference"], "-0.005")

    def test_asset_precision_is_explicit(self):
        check = cash_check()
        check["kind"] = "holdings"
        check["unit"] = "TOKEN"
        del check["quantum"]
        with self.assertRaises(finance.InputError):
            finance.evaluate_check(check)
        check["quantum"] = "0.00000001"
        check["components"] = [{"amount": "0.00000001", "source": "wallet.csv#row1"}]
        check["expected"]["amount"] = "0.00000002"
        self.assertEqual(finance.evaluate_check(check)["status"], "difference")

    def test_mixed_currencies_are_rejected(self):
        check = cash_check()
        check["components"][0]["unit"] = "USD"
        with self.assertRaises(finance.InputError):
            finance.evaluate_check(check)

    def test_invalid_decimal_inputs_are_rejected(self):
        for value in (0.1, True, "NaN", "Infinity", "1,000.00", None):
            with self.subTest(value=value), self.assertRaises(finance.InputError):
                finance.decimal(value, "test")

    def test_empty_check_list_is_not_a_success(self):
        with self.assertRaises(finance.InputError):
            finance.reconcile({"checks": []})


class StressTests(unittest.TestCase):
    def test_zero_shock_preserves_recorded_and_comparison_totals(self):
        result = finance.stress(snapshot(), {})
        self.assertEqual(result["recorded_after"], Decimal("10000"))
        self.assertEqual(result["comparison_after"], Decimal("10100"))
        self.assertEqual(result["change"], 0)

    def test_stock_shock_leaves_gold_and_cash_unchanged(self):
        result = finance.stress(snapshot(), {"equities": "-0.50"})
        self.assertEqual(result["cash_held_unchanged"], Decimal("1000"))
        self.assertEqual(result["recorded_after"], Decimal("6000"))
        self.assertEqual(result["comparison_after"], Decimal("6100"))
        self.assertEqual(result["assets"][1]["after"], Decimal("1000"))

    def test_total_asset_loss_preserves_only_held_cash_in_recorded_total(self):
        result = finance.stress(snapshot(), {"equities": "-1", "gold": "-1"})
        self.assertEqual(result["recorded_after"], Decimal("1000"))
        self.assertEqual(result["comparison_after"], Decimal("1100"))

    def test_unknown_category_and_impossible_loss_are_rejected(self):
        for shocks in ({"equites": "-0.5"}, {"equities": "-1.01"}):
            with self.subTest(shocks=shocks), self.assertRaises(finance.InputError):
                finance.stress(snapshot(), shocks)

    def test_missing_price_and_duplicate_asset_do_not_become_zero(self):
        missing = snapshot()
        missing["assets"][0]["value"] = None
        duplicate = snapshot()
        duplicate["assets"].append(copy.deepcopy(duplicate["assets"][0]))
        for data in (missing, duplicate):
            with self.assertRaises(finance.InputError):
                finance.stress(data, {})

    def test_currency_mismatch_is_rejected(self):
        data = snapshot()
        data["assets"][0]["currency"] = "USD"
        with self.assertRaises(finance.InputError):
            finance.stress(data, {})


class DiscoveryAndCliTests(unittest.TestCase):
    def test_google_drive_discovery_and_ambiguity(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"FINANCE_REPORTS_DIR": ""}):
            home = Path(temp)
            first = home / "Library/CloudStorage/GoogleDrive-synthetic-a/My Drive/Finance"
            first.mkdir(parents=True)
            self.assertEqual(finance.discover_root(home=home), first.resolve())
            second = home / "Library/CloudStorage/GoogleDrive-synthetic-b/My Drive/Tax Reports"
            second.mkdir(parents=True)
            with self.assertRaises(finance.InputError):
                finance.discover_root(home=home)
            self.assertEqual(finance.discover_root(first, home=home), first.resolve())

    def test_new_records_names_the_tax_documents_and_exports_since_a_saved_inventory(self):
        entry = lambda path, digest: {"path": path, "bytes": 1, "sha256": digest}
        before = {"files": [entry("2029/Tax/assessment.pdf", "a"), entry("2030/Transactions/Equities/broker.csv", "b"), entry("2029/Tax/old.pdf", "c")]}
        now = {"root": "/records", "unreadable": [], "files": [entry("2029/Tax/assessment.pdf", "a"), entry("2030/Transactions/Equities/broker.csv", "b2"),
                                                               entry("2030/Tax/payroll-certificate.pdf", "d"), entry("notes/Tax/readme.txt", "e")]}
        found = finance.new_records(now, before)
        self.assertEqual((found["new"], found["changed"], found["gone"]),
                         (["2030/Tax/payroll-certificate.pdf", "notes/Tax/readme.txt"], ["2030/Transactions/Equities/broker.csv"], ["2029/Tax/old.pdf"]))
        self.assertEqual((found["tax_documents"], found["exports"]), (["2030/Tax/payroll-certificate.pdf", "notes/Tax/readme.txt"], ["2030/Transactions/Equities/broker.csv"]))
        with self.assertRaises(finance.InputError):
            finance.new_records(now, {"files": "none"})

    def test_inventory_skips_generated_state_and_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "a.csv").write_text("synthetic", encoding="utf-8")
            (root / "copy.csv").write_text("synthetic", encoding="utf-8")
            state = root / ".personal-finance"
            state.mkdir()
            (state / "result.json").write_text("{}", encoding="utf-8")
            (root / "linked.csv").symlink_to(root / "a.csv")
            result = finance.inventory(root)
            self.assertEqual(result["file_count"], 2)
            self.assertEqual(len(result["identical_file_groups"]), 1)

    def test_cli_exit_codes_and_saved_report(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "checks.json"
            output = Path(temp) / "report.json"
            for expected_exit, evidence, target in ((0, "independent", "0.30"), (3, "derived", "0.30"), (2, "independent", "0.31")):
                check = cash_check()
                check["evidence"] = evidence
                check["expected"]["amount"] = target
                source.write_text(json.dumps({"checks": [check]}), encoding="utf-8")
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    self.assertEqual(finance.main(["reconcile", str(source), "--output", str(output)]), expected_exit)
                self.assertIn("checks", json.loads(output.read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
