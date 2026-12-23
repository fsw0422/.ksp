"""Synthetic tests for valuing a comparison between two broker exports: made-up prices and trades; nothing is fetched."""

import copy
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
import tempfile
import unittest

from charts.specs import basis_notes, comparison_charts
from portfolio import quotes
from portfolio.common import InputError
from portfolio.compare import compare
from portfolio.prices import PriceSeries
from portfolio.revalue import mismatches, revalue
from portfolio_fixtures import deposit, model, series, trade
import portfolio_model as cli

ROWS = [("2024-02-26", "19.9"), ("2024-02-27", "20"), ("2024-02-28", "20.5"), ("2024-02-29", "21"), ("2024-03-01", "21"), ("2024-03-04", "22")]


def saved():
    """Bought 90 of a fund at 10 with 1,000 paid in, last valued at 20 on 27 February."""
    data = model([deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "FUND", "90", "-900")],
                 [("2024-01-02", "10"), ("2024-01-31", "12"), ("2024-02-27", "20")],
                 {"FUND": {"price": "20", "category": "equities", "tax_class": "equity_fund", "label": "World fund"}})
    data["actual"]["price_history"] = {"FUND": series([("2024-01-31", "12")])}
    return data


def fetched(rows=ROWS, **changes):
    return {"fetched_on": "2024-03-05", "currency": "EUR", "failed": {},
            "quotes": {"FUND": {"source": "https://example.com/fund", "kind": "exchange close", "rows": [{"date": day, "price": price} for day, price in rows]}}, **changes}


def observed(**changes):
    return {"read_on": "2024-03-05", "source": "The broker's app", "cash": {"broker": "50"}, "positions": {"FUND": {"quantity": "92", "value": "2070"}},
            "events": [trade("2024-03-01", "buy", "FUND", "2", "-50")], **changes}


class PriceTests(unittest.TestCase):
    def test_points_continue_a_price_file_after_its_last_day(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder, "fund.csv").write_text("date,price\n2024-01-02,10\n2024-01-03,11\n")
            spec = {"file": "fund.csv", "price_column": "price", **series([("2024-01-03", "99"), ("2024-01-04", "12")])}
            found = PriceSeries.load("fund", spec, Path(folder))
        self.assertEqual({str(day): str(price) for day, price in found.points.items()}, {"2024-01-02": "10", "2024-01-03": "11", "2024-01-04": "12"})


class QuoteTests(unittest.TestCase):
    def test_a_funds_weekday_closes_and_a_coins_finished_days(self):
        answer = {"series": [{"date": day, "value": {"raw": price}} for day, price in (("2024-03-01", 21.0), ("2024-03-02", 21.0), ("2024-03-04", 22.0))]}
        self.assertEqual(quotes.fund_rows(answer), [{"date": "2024-03-01", "price": "21.0"}, {"date": "2024-03-04", "price": "22.0"}])
        candles = [[1709424000000, "1", "2", "1", "40000.5", "9"], [1709510400000, "1", "2", "1", "41000", "9"], [1709596800000, "1", "2", "1", "42000", "9"]]
        self.assertEqual(quotes.coin_rows(candles, date(2024, 3, 5)), [{"date": "2024-03-03", "price": "40000.5"}, {"date": "2024-03-04", "price": "41000"}])

    def test_it_prices_the_holdings_and_every_benchmark_fund(self):
        data = saved()
        data["actual"]["valuation_prices"]["BTC"] = {"price": "40000"}
        data["other_benchmarks"] = [{"id": "mix", "mix": [{"asset_id": "FUND"}, {"asset_id": "GOLD"}]}]
        self.assertEqual(quotes.assets_of(data), ["BTC", "FUND", "GOLD"])


class EstimateTests(unittest.TestCase):
    def setUp(self):
        self.new = revalue(saved(), fetched(), Path("."))

    def test_the_holdings_get_the_newest_close_every_price_reaches(self):
        self.assertEqual((self.new["valuation_date"], self.new["actual"]["valuation_prices"]["FUND"]["price"]), ("2024-03-04", "22"))
        self.assertEqual(self.new["actual"]["valuation_prices"]["FUND"]["source"], "https://example.com/fund (exchange close, 2024-03-04)")
        self.assertEqual(self.new["valuation_basis"], {"kind": "estimate", "ledger_through": "2024-01-02", "prices_as_of": "2024-03-04", "valued_before": "2024-02-27"})

    def test_the_month_end_between_gets_its_price(self):
        self.assertEqual(self.new["actual"]["price_history"]["FUND"]["points"],
                         [{"date": "2024-01-31", "price": "12"}, {"date": "2024-02-29", "price": "21"}, {"date": "2024-03-04", "price": "22"}])

    def test_the_benchmark_gets_each_new_trading_day(self):
        points = self.new["benchmark"]["prices"]["points"]
        self.assertEqual([point["date"] for point in points[-3:]], ["2024-02-28", "2024-02-29", "2024-03-04"])  # 1 March repeats a price: no trading

    def test_the_comparison_runs_on_it_and_says_it_is_an_estimate(self):
        result = compare(self.new, Path("."))
        self.assertEqual((result["period"]["valuation_date"], result["views"]["before_tax"]["actual_value"], result["valuation_basis"]["kind"]),
                         ("2024-03-04", "2080.00", "estimate"))
        self.assertIn("takes the holdings and cash of the last broker export, which ends on 2 Jan 2024, as unchanged, at newer closing prices", basis_notes(result)[0])
        self.assertEqual(basis_notes(compare(saved(), Path("."))), [])

    def test_your_line_is_dotted_after_the_export_and_whole_without_one(self):
        self.assertEqual(comparison_charts(compare(self.new, Path(".")))[0]["series"][0]["forecast_from"], "2024-01-03")
        self.assertNotIn("forecast_from", comparison_charts(compare(saved(), Path(".")))[0]["series"][0])

    def test_the_saved_input_is_left_as_it_was(self):
        before = saved()
        revalue(before, fetched(), Path("."))
        self.assertEqual(before, saved())

    def test_it_changes_nothing_when_a_price_is_missing_old_or_of_another_series(self):
        for prices, message in ((fetched(quotes={}), "No newer price for FUND"), (fetched(currency="USD"), "The prices are in USD"),
                                (fetched(ROWS[:2]), "already valued on 2024-02-27"),
                                (fetched([("2024-02-27", "23.4"), ("2024-03-04", "25")]), "They are not the same series")):
            with self.assertRaises(InputError) as raised:
                revalue(saved(), prices, Path("."))
            self.assertIn(message, str(raised.exception))


class StatedTests(unittest.TestCase):
    """Money in or out that the user told us about since the export."""

    def told(self, *bookings, **options):
        data = saved()
        data["actual"]["declared_closing_cash"] = {"broker": {"amount": "100", "evidence": "independent", "source": "App"}}
        data["actual"]["stated_bookings"] = list(bookings)
        return revalue(data, fetched(), Path("."), **options)

    def test_a_deposit_adds_cash_on_every_side_and_no_gain(self):
        result, plain = (compare(self.told(*bookings, day="2024-03-05"), Path(".")) for bookings in ([deposit("2024-03-05", "300")], []))
        for side in ("actual_value", "benchmark_value"):
            self.assertEqual(float(result["views"]["before_tax"][side]) - float(plain["views"]["before_tax"][side]), 300)
        gains = [float(found["actual"]["value"]) - float(found["actual"]["net_external"]) for found in (result, plain)]
        self.assertEqual(gains[0], gains[1])
        check, = [item for item in result["checks"] if item["id"] == "closing-cash-broker"]
        self.assertEqual((check["status"], check["difference"]), ("explained", "0.00"))

    def test_the_page_says_that_it_is_your_word(self):
        result = compare(self.told(deposit("2024-03-05", "300"), day="2024-03-05"), Path("."))
        self.assertEqual((result["valuation_basis"]["prices_as_of"], result["valuation_basis"]["ledger_through"]), ("2024-03-04", "2024-01-02"))
        self.assertIn("Added as you said: EUR 300.00 in on 5 Mar 2024. Other transfers", basis_notes(result)[0])

    def test_it_waits_for_its_day_and_goes_once_the_export_has_it(self):
        for when in ("2024-03-05", "2024-01-02"):
            new = self.told(deposit(when, "300"))
            self.assertEqual((len(new["actual"]["events"]), "stated" in new["valuation_basis"]), (2, False))

    def test_a_trade_needs_an_export(self):
        with self.assertRaises(InputError) as raised:
            self.told(trade("2024-03-01", "buy", "FUND", "2", "-50"))
        self.assertIn("A trade needs a new export", str(raised.exception))

    def test_what_the_app_shows_replaces_what_was_said(self):
        new = self.told(deposit("2024-03-01", "300"), observed=observed())
        self.assertEqual(sum(1 for event in new["actual"]["events"] if event.get("provisional")), 1)


class ObservedTests(unittest.TestCase):
    def test_what_the_app_shows_goes_in_with_the_bookings_since_the_export(self):
        new = revalue(saved(), fetched(), Path("."), observed=observed())
        self.assertEqual((new["valuation_date"], new["actual"]["valuation_prices"]["FUND"]["price"], new["actual"]["declared_closing_cash"]["broker"]["amount"]),
                         ("2024-03-05", "22.500000", "50"))
        self.assertEqual((new["actual"]["events"][-1]["provisional"], new["valuation_basis"]["kind"], new["valuation_basis"]["provisional"], new["valuation_basis"]["ledger_through"]),
                         (True, "observed", 1, "2024-01-02"))
        result = compare(new, Path("."))
        self.assertEqual((mismatches(result, observed()), result["views"]["before_tax"]["actual_value"]), ([], "2120.00"))
        self.assertEqual(basis_notes(result), ["The newest value is as the broker's app showed it on 5 Mar 2024. 1 booking after the last export, which ends on 2 Jan 2024, is provisional until the next export."])

    def test_a_booking_that_was_missed_shows_as_a_mismatch(self):
        missed = observed(events=[])
        found = mismatches(compare(revalue(saved(), fetched(), Path("."), observed=missed), Path(".")), missed)
        self.assertEqual(len(found), 2)
        self.assertIn("closing-cash-broker", found[0])
        self.assertIn("FUND: the app shows 92, and the ledger with the provisional bookings gives 90", found[1])

    def test_yesterdays_provisional_bookings_are_read_again_not_kept(self):
        once = revalue(saved(), fetched(), Path("."), observed=observed())
        twice = revalue(once, fetched(ROWS + [("2024-03-05", "23"), ("2024-03-06", "24")], fetched_on="2024-03-07"), Path("."), observed=observed(read_on="2024-03-06"))
        self.assertEqual(sum(1 for event in twice["actual"]["events"] if event.get("provisional")), 1)

    def test_every_holding_needs_a_position_and_a_booking_must_be_new(self):
        bought = observed(positions={"FUND": {"quantity": "92", "value": "2070"}, "OTHER": {"quantity": "1", "value": "5"}})
        for shown, message in ((observed(positions={}), "no position for FUND"), (bought, "OTHER is a new holding"),
                               (observed(events=[trade("2024-01-02", "buy", "FUND", "2", "-50")]), "The export has it already")):
            with self.assertRaises(InputError) as raised:
                revalue(saved(), fetched(), Path("."), observed=shown)
            self.assertIn(message, str(raised.exception))


class CommandLineTests(unittest.TestCase):
    def run_revalue(self, folder, shown=None):
        names = {"input": saved(), "quotes": fetched(), **({"observed": shown} if shown else {})}
        for name, data in names.items():
            Path(folder, f"{name}.json").write_text(json.dumps(data))
        arguments = ["revalue", str(Path(folder, "input.json")), str(Path(folder, "quotes.json")), "--output", str(Path(folder, "new.json"))]
        printed, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(printed), redirect_stderr(errors):
            code = cli.main(arguments + (["--observed", str(Path(folder, "observed.json"))] if shown else []))
        return code, printed.getvalue(), errors.getvalue()

    def test_it_writes_the_new_input_and_prints_its_basis(self):
        with tempfile.TemporaryDirectory() as folder:
            code, printed, _ = self.run_revalue(folder)
            self.assertEqual((code, json.loads(printed)["kind"], json.loads(Path(folder, "new.json").read_text())["valuation_date"]), (0, "estimate", "2024-03-04"))

    def test_it_writes_nothing_when_the_ledger_does_not_match_the_app(self):
        with tempfile.TemporaryDirectory() as folder:
            code, _, errors = self.run_revalue(folder, observed(events=[]))
            self.assertEqual((code, Path(folder, "new.json").exists()), (2, False))
            self.assertIn("does not match the app, so nothing was written", errors)


if __name__ == "__main__":
    unittest.main()
