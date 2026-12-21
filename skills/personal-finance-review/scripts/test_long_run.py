"""Stocks and gold over the long run: reading the sources, each view's lines and figures, the fetch that keeps a current
file, and the card on the comparison page. Every number here is made up."""

from datetime import date
from pathlib import Path
import re
import unittest

from finance_checks import InputError
from long_run import is_current, kept, last_month
from longrun.model import VIEWS, build, growth, joined, longest_below, next_month, paid_return, span_label, with_dividends, worst_fall
from longrun.sources import gold_rows, msci_rows, sp500_rows, world_bank_file
from charts.long_run import long_run_data


def months_from(first, count):
    found = [first]
    while len(found) < count:
        found.append(next_month(found[-1]))
    return found


def series(count=133, first="2030-12", stocks_step=1.01, gold_step=1.005, rate=1.25):
    """Stocks that rise 1% a month, gold that rises 0.5% a month in dollars, a steady euro, and an S&P 500 that rises like
    the stocks and pays no dividend."""
    months = months_from(first, count)
    return {
        "fetched_on": "2041-12-21",
        "stocks": {"what": "World stocks", "source": "https://example.com/stocks", "months": [{"month": m, "level": 100 * stocks_step ** at} for at, m in enumerate(months)]},
        "gold": {"what": "Gold", "source": "https://example.com/gold", "file": "https://example.com/gold.xlsx",
                 "months": [{"month": m, "usd": 250 * gold_step ** at} for at, m in enumerate(months)]},
        "rates": {"what": "Euro rate", "source": "http://example.com/rates", "months": [{"month": m, "rate": rate} for m in months]},
        "sp500": {"what": "S&P 500", "source": "https://example.com/sp500", "months": [{"month": m, "price": 50 * stocks_step ** at, "dividend": 0.0} for at, m in enumerate(months)]},
    }


class ModelTests(unittest.TestCase):
    def test_gold_is_turned_into_euros_and_only_months_all_three_have_count(self):
        found = series()
        found["gold"]["months"].append({"month": "2045-01", "usd": 1.0})
        rows = joined(found)
        self.assertEqual((rows[0][0], rows[0][2], rows[-1][0]), ("2030-12", 200.0, "2041-12"))

    def test_a_missing_month_too_few_months_or_a_failed_source_is_refused(self):
        gap = series()
        del gap["rates"]["months"][5]
        with self.assertRaisesRegex(InputError, "A month is missing between 2031-04 and 2031-06"):
            joined(gap)
        with self.assertRaisesRegex(InputError, "a 10-year span needs 121"):
            joined(series(count=120))
        failed = series()
        failed["gold"] = {"failed": "OSError('down')"}
        with self.assertRaisesRegex(InputError, r"gold: no months; fetch again \(OSError\('down'\)\)"):
            joined(failed)

    def test_the_mix_goes_back_to_its_shares_each_december(self):
        rows = [("2030-11", 100, 10), ("2030-12", 110, 10), ("2031-01", 121, 5)]
        # 80 + 20, then 88 + 20 = 108 in December, set back to 86.4 + 21.6, then 95.04 + 10.8 in January
        self.assertEqual([round(value, 2) for value in growth(rows, 0.8)], [100.0, 108.0, 105.84])
        self.assertEqual([round(value, 2) for value in growth(rows, 1.0)], [100.0, 110.0, 121.0])

    def test_dividends_are_put_back_in_and_a_missing_one_takes_the_last_known(self):
        rows = [{"month": "2030-01", "price": 100.0, "dividend": 12.0}, {"month": "2030-02", "price": 110.0, "dividend": 24.0},
                {"month": "2030-03", "price": 110.0, "dividend": None}]
        # a year's dividend of 24 is 2 a month: 100 becomes 112 at 110 + 2, then 112 x 112 / 110
        self.assertEqual({month: round(level, 4) for month, level in with_dividends(rows).items()}, {"2030-01": 100.0, "2030-02": 112.0, "2030-03": 114.0364})

    def test_monthly_payments_count_each_payment_from_its_own_month(self):
        rows = [("2030-01", 100, 10), ("2030-02", 200, 10), ("2030-03", 200, 10)]
        self.assertEqual(growth(rows, 1.0, 100.0), [100.0, 300.0, 300.0], "paid at the first two month ends, never at the last")
        self.assertEqual(growth(rows, 0.0, 100.0), [100.0, 200.0, 200.0])
        self.assertAlmostEqual(paid_return(200.0, 2), 0.0, places=9)
        steady = sum(100 * 1.01 ** months for months in range(1, 25))
        self.assertAlmostEqual(paid_return(steady, 24), 1.01 ** 12 - 1, places=9)

    def test_the_worst_fall_and_the_longest_stretch_below_a_high(self):
        months = months_from("2030-01", 7)
        values = [100, 120, 90, 60, 110, 125, 100]
        self.assertEqual(worst_fall(months, values), {"fall": -0.5, "from": "2030-02", "to": "2030-04"})
        self.assertEqual(longest_below(months, values), {"months": 3, "from": "2030-02", "back": "2030-06"})
        self.assertEqual(longest_below(months, [100, 90, 95, 99, 98])["back"], None, "still below its high at the end")

    def test_spans_are_named_by_the_years_or_months_they_cover(self):
        self.assertEqual((span_label("2030-12", "2040-12"), span_label("2031-05", "2041-05")), ("2031–2040", "Jun 2031 – May 2041"))

    def test_the_result_has_the_lines_their_figures_and_how_often_gold_came_out_ahead(self):
        result = build(series())["views"][0]
        stocks, gold, mix = (result["stats"][key] for key in ("stocks", "gold", "mix"))
        self.assertEqual([line["label"] for line in result["lines"]], ["World stocks", "Gold", "80% world stocks, 20% gold"])
        self.assertAlmostEqual(stocks["per_year"], 1.01 ** 12 - 1)
        self.assertAlmostEqual(gold["per_year"], 1.005 ** 12 - 1)
        self.assertTrue(gold["per_year"] < mix["per_year"] < stocks["per_year"])
        self.assertEqual(result["ahead"], {"spans": 13, "gold_ahead": 0, "years": 11.0})
        self.assertEqual([span["label"] for span in result["spans"]], ["2031–2040", "2032–2041"], "one after the other, then the latest 10 years")
        self.assertEqual((result["start"], result["end"], result["stale"]), ("2030-12", "2041-12", []))
        self.assertEqual(result["sources"][1]["file"], "https://example.com/gold.xlsx")
        self.assertNotIn("monthly", result)

    def test_the_sp500_view_is_in_dollars_with_monthly_payments(self):
        found = series()
        found["sp500"]["months"][-1]["dividend"] = None
        result = build(found)
        view = result["views"][1]
        self.assertEqual(([item["id"] for item in result["views"]], result["left_out"]), (["world", "sp500"], []))
        self.assertEqual((view["currency"], [line["label"] for line in view["lines"]]), ("USD", ["S&P 500", "Gold"]))
        self.assertAlmostEqual(view["stats"]["stocks"]["per_year"], 1.01 ** 12 - 1)
        self.assertAlmostEqual(view["stats"]["gold"]["per_year"], 1.005 ** 12 - 1, msg="gold stays in dollars")
        self.assertEqual(view["dividends_guessed"], ["2041-12"])
        self.assertEqual([item["what"] for item in view["sources"]], ["S&P 500", "Gold"])
        paid = view["monthly"]
        self.assertEqual((paid["pay"], paid["paid"], paid["ahead"]), (100.0, 13200.0, {"spans": 13, "gold_ahead": 0}))
        self.assertAlmostEqual(paid["lines"]["stocks"]["per_year"], 1.01 ** 12 - 1, places=9)
        self.assertEqual(paid["lines"]["stocks"]["value"], round(sum(100 * 1.01 ** months for months in range(1, 133)), 2))

    def test_a_view_starts_no_earlier_than_its_first_month(self):
        early = series(first="1960-01", count=260)
        self.assertEqual((joined(early, VIEWS[1])[0][0], joined(early)[0][0]), ("1969-12", "1960-01"))

    def test_a_view_without_its_source_is_left_out_and_none_at_all_is_an_error(self):
        found = series()
        found["sp500"] = {"what": "S&P 500", "source": "https://example.com/sp500", "failed": "OSError('down')"}
        result = build(found)
        self.assertEqual([item["id"] for item in result["views"]], ["world"])
        self.assertEqual(result["left_out"], [{"id": "sp500", "why": "sp500: no months; fetch again (OSError('down'))"}])
        with self.assertRaisesRegex(InputError, "stocks: no months; fetch again .missing.; sp500: no months"):
            build({"fetched_on": "2041-12-21"})


class SourceTests(unittest.TestCase):
    def test_msci_levels_become_months_and_its_own_error_is_kept(self):
        answer = {"indexes": {"INDEX_LEVELS": [{"level_eod": 101.5, "calc_date": 20310131}, {"level_eod": 100.0, "calc_date": 20301231}]}}
        self.assertEqual(msci_rows(answer), [{"month": "2030-12", "level": 100.0}, {"month": "2031-01", "level": 101.5}])
        with self.assertRaisesRegex(InputError, "Calculation date cannot be earlier"):
            msci_rows({"error_message": " Calculation date cannot be earlier than 19970101"})

    def test_the_world_banks_newest_file_is_found_on_its_page(self):
        page = '<a href="https://thedocs.worldbank.org/en/doc/abc-0050012031/related/CMO-Historical-Data-Monthly.xlsx">Monthly prices</a>'
        self.assertEqual(world_bank_file(page), "https://thedocs.worldbank.org/en/doc/abc-0050012031/related/CMO-Historical-Data-Monthly.xlsx")
        with self.assertRaisesRegex(InputError, "links no monthly file"):
            world_bank_file("<p>No file today</p>")

    def test_gold_is_read_from_its_column_and_empty_cells_are_left_out(self):
        rows = [("World Bank Commodity Price Data",), (None, "Crude oil", "Gold ($/troy oz)"), (None, "($/bbl)", None),
                ("2031M01", 80.0, 2500), ("2031M02", 81.0, "…"), ("2031M03", 82.0, 2550.5)]
        self.assertEqual(gold_rows(rows), [{"month": "2031-01", "usd": 2500.0}, {"month": "2031-03", "usd": 2550.5}])
        with self.assertRaisesRegex(InputError, "no gold column"):
            gold_rows([(None, "Crude oil"), ("2031M01", 80.0)])

    def test_the_sp500_is_read_from_shillers_sheet_without_the_month_in_progress(self):
        cells = [["Date", "P", "D", "E"], [1959.12, 59.0, 1.8, 3.4], [2031.01, 100.0, 12.0, 40.0], [2031.1, 110.0, "", ""], [2031.11, 111.0, "", ""], ["", "", ""], []]
        self.assertEqual(sp500_rows(cells), [{"month": "2031-01", "price": 100.0, "dividend": 12.0}, {"month": "2031-10", "price": 110.0, "dividend": None}],
                         "before 1960 there is no gold price, and the last row is one day of a month in progress")
        with self.assertRaisesRegex(InputError, "no months of the S&P 500"):
            sp500_rows([["Date", "P", "D"]])


class FetchTests(unittest.TestCase):
    def test_a_file_that_reaches_last_month_is_current(self):
        self.assertEqual((last_month(date(2031, 1, 5)), last_month(date(2031, 3, 1))), ("2030-12", "2031-02"))
        saved = series(first="2030-01", count=133)  # to 2041-01
        self.assertTrue(is_current(saved, date(2041, 2, 3)))
        self.assertFalse(is_current(saved, date(2041, 3, 3)), "February can be out")
        self.assertFalse(is_current({}, date(2041, 2, 3)))
        del saved["sp500"]
        self.assertFalse(is_current(saved, date(2041, 2, 3)), "a file saved before the S&P 500 was added is fetched again")

    def test_a_failed_source_keeps_its_saved_months_and_says_why(self):
        saved = series()
        found = {**series(count=134), "fetched_on": "2042-01-05", "gold": {"what": "Gold", "source": "https://example.com/gold", "failed": "OSError('down')"}}
        result = kept(found, saved)
        self.assertEqual(result["gold"]["months"], saved["gold"]["months"])
        self.assertEqual(result["gold"]["failed"], "OSError('down') on 2042-01-05; months kept from 2041-12-21")
        self.assertEqual(len(result["stocks"]["months"]), 134, "a source that answered is new")


class CardTests(unittest.TestCase):
    def test_the_card_names_each_line_with_its_figures_in_words(self):
        result = build(series())
        result["views"][0]["stale"] = [{"what": "Gold", "failed": "OSError('down') on 2042-01-05; months kept from 2041-12-21"}]
        data = long_run_data(result)["views"][0]
        self.assertEqual((data["title"], data["tab"], data["symbol"], data["monthly"]), ("World stocks and gold since 2031", "World stocks since 2031 (€)", "€", None))
        self.assertIn("What €100 put in at the end of Dec 2030 became, in euros, month by month to Dec 2041.", data["subtitle"])
        self.assertEqual(data["series"][0]["legend"], "World stocks, 12.7% a year")
        self.assertEqual(data["rows"][0]["cells"], ["€372", "12.7%", "No fall", "Never below an earlier high", "12.7% to 12.7% a year"])
        self.assertIn("Gold came out ahead of world stocks in 0 of 13 10-year spans", data["ahead"])
        self.assertIn("11 years hold only about 1.1 separate 10-year periods", data["ahead"])
        self.assertIn("Not updated: Gold (OSError('down') on 2042-01-05; months kept from 2041-12-21).", data["notes"])
        self.assertEqual([item["url"] for item in data["sources"]], ["https://example.com/stocks", "https://example.com/gold"], "only https links")
        self.assertEqual(data["fetched"], "Data to Dec 2041, fetched on 21 Dec 2041.")
        with self.assertRaisesRegex(InputError, "--long-run takes a result of long_run.py build"):
            long_run_data({"kind": "outlook"})
        with self.assertRaisesRegex(InputError, "of an earlier version; run long_run.py build again"):
            long_run_data({"kind": "long_run", "lines": []})

    def test_the_sp500_view_is_in_dollars_and_shows_the_monthly_payments(self):
        found = series()
        found["sp500"]["months"][-2]["dividend"] = found["sp500"]["months"][-1]["dividend"] = None
        data = long_run_data(build(found))["views"][1]
        self.assertEqual((data["title"], data["tab"], data["symbol"]), ("S&P 500 and gold since 2031", "S&P 500 since 2031 ($)", "$"))
        self.assertIn("What $100 put in at the end of Dec 2030 became, in dollars, month by month to Dec 2041.", data["subtitle"])
        self.assertEqual((data["head"][1], data["rows"][0]["label"], data["rows"][0]["cells"][0]), ("$100 became", "S&P 500", "$372"))
        self.assertIn("Gold came out ahead of the S&P 500 in 0 of 13 10-year spans", data["ahead"])
        paid = data["monthly"]
        self.assertEqual((paid["title"], paid["head"]), ("$100 paid in at each month's end", ["", "Paid in", "Became", "A year, on the money paid in"]))
        self.assertEqual(paid["rows"][0]["cells"], ["$13,200", "$27,461", "12.7%"])
        self.assertIn("gold came out ahead of the S&P 500 in 0 of 13 10-year spans", paid["note"])
        self.assertIn("The dividends from Nov 2041 on are not out yet, so the last ones known are used.", data["notes"])

    def test_a_view_that_was_left_out_is_named_in_the_notes(self):
        found = series()
        del found["sp500"]
        data = long_run_data(build(found))["views"]
        self.assertEqual(len(data), 1)
        self.assertIn("Not shown: S&P 500 and gold since its start (sp500: no months; fetch again (missing)).", data[0]["notes"])

    def test_a_fall_is_written_with_a_minus_sign_and_its_months(self):
        falling = series(stocks_step=0.99)
        data = long_run_data(build(falling))["views"][0]
        self.assertTrue(data["rows"][0]["cells"][2].startswith("−"), data["rows"][0]["cells"][2])
        self.assertIn("from Dec 2030 and not back yet", data["rows"][0]["cells"][3])

    def test_the_comparison_page_shows_the_card_above_the_gain_lines(self):
        from charts.pages import comparison_page_data, pages_for
        from test_chart_pages import ComparisonPageTests

        comparison = ComparisonPageTests().result()
        result = build(series())
        self.assertEqual([view["title"] for view in comparison_page_data(comparison, long_run=result)["long_run"]["views"]],
                         ["World stocks and gold since 2031", "S&P 500 and gold since 2031"])
        self.assertIsNone(comparison_page_data(comparison)["long_run"])
        html = pages_for(comparison, long_run=result)[0]["html"]
        self.assertLess(html.index('id="long-run"'), html.index('aria-label="Gain over time"'))
        self.assertIn('<ul class="note long-sources" id="long-sources"></ul>', html, "one source on each line")
        self.assertIn('id="long-views" role="group"', html, "the switch between the views")
        self.assertIn('<table class="long-table" id="long-monthly"></table>', html)

    def test_the_page_script_names_each_function_once(self):
        """Two functions of one name in a script: the second wins without an error, as the long-run tables once found out."""
        page = (Path(__file__).parent / "charts/comparison_page.html").read_text(encoding="utf-8")
        names = re.findall(r"^function (\w+)\(", page, re.MULTILINE)
        self.assertEqual(sorted({name for name in names if names.count(name) > 1}), [])


if __name__ == "__main__":
    unittest.main()
