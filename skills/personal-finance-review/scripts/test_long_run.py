"""Stocks and gold over the long run: reading the sources, each view's lines and figures, the fetch that asks only for what
is behind, and the card on the comparison page. Every number here is made up."""

from datetime import date
from pathlib import Path
import re
import unittest

from finance_checks import InputError
from long_run import behind, kept, last_month
from longrun.model import PARTS, VIEWS, after_inflation, build, growth, inflation, joined, longest_below, next_month, span_label, with_dividends, worst_fall
from longrun.moves import moves, noted, saved_notes, view_moves
from longrun.sources import gold_rows, msci_rows, sp500_rows, world_bank_file
from charts.long_run import duration, long_run_data


def months_from(first, count):
    found = [first]
    while len(found) < count:
        found.append(next_month(found[-1]))
    return found


MIXED = {"stocks": 0.8, "gold": 0.2}


def series(count=133, first="2030-12", stocks_step=1.01, gold_step=1.005, rate=1.25):
    """Stocks that rise 1% a month, gold that rises 0.5% a month in dollars, a steady euro, an S&P 500 that rises like the
    stocks and pays no dividend, and prices that rise 0.2% a month in the euro area and 0.3% in the US."""
    months = months_from(first, count)
    return {
        "fetched_on": "2041-12-21",
        "stocks": {"what": "World stocks", "source": "https://example.com/stocks", "months": [{"month": m, "level": 100 * stocks_step ** at} for at, m in enumerate(months)]},
        "gold": {"what": "Gold", "source": "https://example.com/gold", "file": "https://example.com/gold.xlsx",
                 "months": [{"month": m, "usd": 250 * gold_step ** at} for at, m in enumerate(months)]},
        "rates": {"what": "Euro rate", "source": "http://example.com/rates", "months": [{"month": m, "rate": rate} for m in months]},
        "sp500": {"what": "S&P 500", "source": "https://example.com/sp500", 
                  "months": [{"month": m, "price": 50 * stocks_step ** at, "dividend": 0.0, "cpi": 200 * 1.003 ** at} for at, m in enumerate(months)]},
        "prices": {"what": "Euro prices", "source": "https://example.com/prices", "months": [{"month": m, "index": 90 * 1.002 ** at} for at, m in enumerate(months)]},
    }


class ModelTests(unittest.TestCase):
    def test_gold_and_the_sp500_are_turned_into_euros_and_only_months_all_lines_have_count(self):
        found = series()
        found["gold"]["months"].append({"month": "2045-01", "usd": 1.0})
        rows = joined(found)
        self.assertEqual((rows[0], rows[-1][0]), (("2030-12", {"gold": 200.0, "sp500": 80.0, "stocks": 100.0}), "2041-12"))
        self.assertEqual(joined(found, VIEWS[1])[0], ("2030-12", {"gold": 250.0, "sp500": 100.0}), "in dollars")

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
        rows = [(month, {"stocks": stocks, "gold": gold}) for month, stocks, gold in (("2030-11", 100, 10), ("2030-12", 110, 10), ("2031-01", 121, 5))]
        # 80 + 20, then 88 + 20 = 108 in December, set back to 86.4 + 21.6, then 95.04 + 10.8 in January
        self.assertEqual([round(value, 2) for value in growth(rows, MIXED)], [100.0, 108.0, 105.84])
        self.assertEqual([round(value, 2) for value in growth(rows, {"stocks": 1.0})], [100.0, 110.0, 121.0])

    def test_dividends_are_put_back_in_and_a_missing_one_takes_the_last_known(self):
        rows = [{"month": "2030-01", "price": 100.0, "dividend": 12.0}, {"month": "2030-02", "price": 110.0, "dividend": 24.0},
                {"month": "2030-03", "price": 110.0, "dividend": None}]
        # a year's dividend of 24 is 2 a month: 100 becomes 112 at 110 + 2, then 112 x 112 / 110
        self.assertEqual({month: round(level, 4) for month, level in with_dividends(rows).items()}, {"2030-01": 100.0, "2030-02": 112.0, "2030-03": 114.0364})
        # with 30% of it taken as tax, 1.40 a month is left: 100 becomes 111.4
        self.assertAlmostEqual(with_dividends(rows, 0.7)["2030-02"], 111.4)

    def test_the_sp500_keeps_70_percent_of_its_dividends_beside_world_stocks_and_all_of_them_alone(self):
        found = series()
        for row in found["sp500"]["months"]:
            row["dividend"] = 0.24 * row["price"]  # 2% of the new price each month
        world, alone = build(found)["views"]
        self.assertAlmostEqual(world["stats"]["sp500"]["per_year"], (1.01 * 1.014) ** 12 - 1)
        self.assertAlmostEqual(alone["stats"]["sp500"]["per_year"], (1.01 * 1.02) ** 12 - 1)

    def test_inflation_ends_at_the_newest_price_index_and_so_does_the_return_after_it(self):
        months = months_from("2030-12", 25)
        prices = {month: 100 * 1.02 ** (at / 12) for at, month in enumerate(months[:-1])}  # the last month's index is not out yet
        rise = inflation(months, prices)
        self.assertEqual((round(rise["per_year"], 9), rise["to"]), (0.02, "2032-11"))
        values = [100 * 1.071 ** (at / 12) for at in range(24)] + [1.0]
        self.assertAlmostEqual(after_inflation(months, values, rise), 1.071 / 1.02 - 1, msg="the last month does not count, or its fall to 1 would show")
        with self.assertRaisesRegex(InputError, "No consumer prices from 2030-12 on; fetch again"):
            inflation(months, {"2031-06": 100.0})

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
        self.assertEqual([line["label"] for line in result["lines"]], ["World stocks", "S&P 500", "Gold", "80% world stocks, 20% gold"], "all in one graph")
        self.assertAlmostEqual(stocks["per_year"], 1.01 ** 12 - 1)
        self.assertAlmostEqual(gold["per_year"], 1.005 ** 12 - 1)
        self.assertTrue(gold["per_year"] < mix["per_year"] < stocks["per_year"])
        self.assertAlmostEqual(stocks["after_inflation"], (1.01 / 1.002) ** 12 - 1)
        self.assertAlmostEqual(result["inflation"]["per_year"], 1.002 ** 12 - 1)
        self.assertAlmostEqual(stocks["spans"]["typical"], 1.01 ** 12 - 1)
        self.assertEqual(result["ahead"], {"spans": 13, "gold_ahead": {"stocks": 0, "sp500": 0}, "years": 11.0})
        self.assertEqual([span["label"] for span in result["spans"]], ["2031–2040", "2032–2041"], "one after the other, then the latest 10 years")
        self.assertEqual((result["start"], result["end"], result["stale"]), ("2030-12", "2041-12", []))
        self.assertEqual(result["sources"][2]["file"], "https://example.com/gold.xlsx")

    def test_the_typical_10_years_are_the_middle_ones(self):
        found = series(count=123)  # three spans, whose gold ends at 2, 8 and 4 times its start
        for at, usd in ((120, 500.0), (121, 2000.0), (122, 1000.0)):
            found["gold"]["months"][at]["usd"] = usd
        for at in range(3):
            found["gold"]["months"][at]["usd"] = 250.0
        gold = build(found)["views"][0]["stats"]["gold"]["spans"]
        self.assertEqual([round(gold[key], 6) for key in ("worst", "typical", "best")], [round(ratio ** 0.1 - 1, 6) for ratio in (2, 4, 8)])

    def test_the_sp500_view_is_in_dollars(self):
        found = series()
        found["sp500"]["months"][-1]["dividend"] = None
        result = build(found)
        view = result["views"][1]
        self.assertEqual(([item["id"] for item in result["views"]], result["left_out"]), (["world", "sp500"], []))
        self.assertEqual((view["currency"], [line["label"] for line in view["lines"]]), ("USD", ["S&P 500", "Gold"]))
        self.assertAlmostEqual(view["stats"]["sp500"]["per_year"], 1.01 ** 12 - 1)
        self.assertAlmostEqual(view["stats"]["gold"]["per_year"], 1.005 ** 12 - 1, msg="gold stays in dollars")
        self.assertAlmostEqual(view["stats"]["gold"]["after_inflation"], (1.005 / 1.003) ** 12 - 1, msg="less US prices")
        self.assertEqual(view["dividends_guessed"], ["2041-12"])
        self.assertEqual([item["what"] for item in view["sources"]], ["S&P 500", "Gold"])

    def test_a_view_starts_no_earlier_than_its_first_month(self):
        early = series(first="1960-01", count=260)
        self.assertEqual((joined(early, VIEWS[1])[0][0], joined(early)[0][0]), ("1969-12", "1960-01"))

    def test_a_view_without_its_source_is_left_out_and_none_at_all_is_an_error(self):
        found = series()
        found["stocks"] = {"what": "World stocks", "source": "https://example.com/stocks", "failed": "OSError('down')"}
        result = build(found)
        self.assertEqual([item["id"] for item in result["views"]], ["sp500"])
        self.assertEqual(result["left_out"], [{"id": "world", "why": "stocks: no months; fetch again (OSError('down'))"}])
        with self.assertRaisesRegex(InputError, "stocks: no months; fetch again .missing.; sp500: no months"):
            build({"fetched_on": "2041-12-21"})


NOTE = {"line": "gold", "way": "up", "from": "2031-01", "to": "2032-01", "what": "A made-up event.", "by": "Example", "source": "https://example.com/note"}


class MoveTests(unittest.TestCase):
    def test_the_largest_rises_and_falls_are_picked_without_overlap_and_small_ones_left_out(self):
        months = months_from("2030-01", 49)
        # flat, then a rise by half, a fall by a third and a rise of 5%, each within one month
        values = [100.0] * 6 + [150.0] * 18 + [100.0] * 18 + [105.0] * 7
        found = moves(months, values)
        self.assertEqual([round(move["change"], 4) for move in found], [0.5, -0.3333], "5% is too small, and each move counts once")
        self.assertTrue(all(next_month(move["from"])[:4] <= move["to"][:4] for move in found))
        self.assertEqual(moves(months[:12], values[:12]), [], "less than 12 months")

    def test_at_most_four_rises_and_four_falls_are_shown(self):
        months = months_from("2030-01", 241)
        values = [200.0 if at // 12 % 2 else 100.0 for at in range(241)]
        found = moves(months, values)
        self.assertEqual((sum(move["change"] > 0 for move in found), sum(move["change"] < 0 for move in found)), (4, 4))
        self.assertEqual([move["from"] for move in found], sorted(move["from"] for move in found))

    def test_a_note_belongs_to_its_line_its_direction_and_at_least_six_shared_months(self):
        move = {"from": "2031-04", "to": "2032-04", "change": 0.4}
        self.assertEqual(noted("gold", move, [NOTE])["note"], {"what": "A made-up event.", "by": "Example", "source": "https://example.com/note"})
        nearer = {**NOTE, "from": "2031-03", "to": "2032-03", "what": "Nearer."}
        self.assertEqual(noted("gold", move, [NOTE, nearer])["note"]["what"], "Nearer.")
        self.assertIsNone(noted("sp500", move, [NOTE])["note"])
        self.assertIsNone(noted("gold", {**move, "change": -0.4}, [NOTE])["note"])
        self.assertIsNone(noted("gold", {**move, "from": "2031-08", "to": "2032-08"}, [NOTE])["note"], "five months in common")

    def test_a_move_in_euros_also_says_its_change_in_dollars(self):
        months = months_from("2031-01", 13)
        found = view_moves(months, {"gold": [100.0] * 12 + [150.0]}, [NOTE], {month: 1.25 if month < "2032-01" else 1.0 for month in months})
        self.assertAlmostEqual(found[0]["in_dollars"], 0.2, msg="150 euros at $1.00 against 100 at $1.25")
        self.assertNotIn("in_dollars", view_moves(months, {"gold": [100.0] * 12 + [150.0]}, [])[0])

    def test_every_saved_note_has_a_period_a_source_and_a_line_that_is_marked(self):
        for note in saved_notes():
            self.assertTrue(note["what"] and note["by"] and note["source"].startswith("https://"), note)
            self.assertIn((note["line"], note["way"]), {(line, way) for line in ("gold", "sp500") for way in ("up", "down")})
            self.assertRegex(note["from"] + note["to"], r"^\d{4}-\d\d\d{4}-\d\d$")
            self.assertLess(note["from"], note["to"])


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
        cells = [["Date", "P", "D", "E"], [1959.12, 59.0, 1.8, 3.4, 29.4], [2031.01, 100.0, 12.0, 40.0, 350.0], [2031.1, 110.0, "", "", 351.5], [2031.11, 111.0, "", "", 352.0], ["", "", ""], []]
        self.assertEqual(sp500_rows(cells), [{"month": "2031-01", "price": 100.0, "dividend": 12.0, "cpi": 350.0}, {"month": "2031-10", "price": 110.0, "dividend": None, "cpi": 351.5}],
                         "before 1960 there is no gold price, and the last row is one day of a month in progress")
        with self.assertRaisesRegex(InputError, "no months of the S&P 500"):
            sp500_rows([["Date", "P", "D"]])


class FetchTests(unittest.TestCase):
    def test_only_the_sources_that_do_not_reach_last_month_are_fetched(self):
        self.assertEqual((last_month(date(2031, 1, 5)), last_month(date(2031, 3, 1))), ("2030-12", "2031-02"))
        saved = series(first="2030-01", count=133)  # to 2041-01
        self.assertEqual(behind(saved, date(2041, 2, 3)), [])
        self.assertEqual(behind(saved, date(2041, 3, 3)), list(PARTS), "February can be out")
        self.assertEqual(behind({}, date(2041, 2, 3)), list(PARTS))
        saved["prices"]["months"].pop()
        self.assertEqual(behind(saved, date(2041, 2, 3)), ["prices"], "the price index comes out later than the rest")
        del saved["prices"]
        self.assertEqual(behind(saved, date(2041, 2, 3)), ["prices"], "a file saved before a source was added")
        fetched = kept({"fetched_on": "2041-02-17", "prices": {"what": "Euro prices", "months": []}}, saved)
        self.assertEqual((sorted(fetched), fetched["gold"]), (sorted(["fetched_on", *PARTS]), saved["gold"]), "the others keep their saved months")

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
        self.assertEqual((data["title"], data["tab"]), ("World stocks, S&P 500 and gold since 2031", "Since 2031 (€)"))
        self.assertIn("Each line's value against its own at the end of Dec 2030, in euros, month by month to Dec 2041, with dividends: 2× is doubled.", data["subtitle"])
        self.assertEqual(data["series"][0]["legend"], "World stocks, 12.7% a year")
        names = [(item["label"], item["color"]) for item in data["series"]]
        self.assertEqual([item["label"] for item in data["series"]], ["World stocks", "S&P 500", "Gold", "80% world stocks, 20% gold"])
        self.assertEqual(len({color for _, color in names}), 4, "each line has its own color")
        for head in (data["head"], data["spans_head"]):
            self.assertEqual([(item["label"], item["color"]) for item in head[1:]], names, "a column for each line")
        self.assertEqual([(row["label"], row["cells"][0]) for row in data["rows"]], [
            ("A year", "12.7%"), ("A year, after inflation", "10.0%"), ("Worst 10 years, a year", "12.7%"),
            ("Typical 10 years, a year", "12.7%"), ("Best 10 years, a year", "12.7%"), ("Worst fall", "No fall"),
            ("Longest below an earlier high", "Never below an earlier high")])
        self.assertIn("One 10-year stretch starts at each month's end, 13 in all, and the typical one is their middle.", data["ahead"])
        self.assertIn("Gold came out ahead of world stocks in 0 and of the S&P 500 in 0.", data["ahead"])
        self.assertIn("After inflation: Euro-area consumer prices rose 2.4% a year to Dec 2041.", data["notes"])
        self.assertIn("11 years hold only about 1.1 separate 10-year periods", data["ahead"])
        self.assertIn("Not updated: Gold (OSError('down') on 2042-01-05; months kept from 2041-12-21).", data["notes"])
        self.assertEqual([item["url"] for item in data["sources"]], ["https://example.com/stocks", "https://example.com/sp500", "https://example.com/gold", "https://example.com/prices"], "only https links")
        self.assertEqual(data["fetched"], "Data to Dec 2041, fetched on 21 Dec 2041.")
        with self.assertRaisesRegex(InputError, "--long-run takes a result of long_run.py build"):
            long_run_data({"kind": "outlook"})
        with self.assertRaisesRegex(InputError, "of an earlier version; run long_run.py fetch and build again"):
            long_run_data({"kind": "long_run", "lines": []})
        old = build(series())
        del old["views"][1]["moves"]
        with self.assertRaisesRegex(InputError, "run long_run.py fetch and build again"):
            long_run_data(old)

    def test_the_sp500_view_is_in_dollars(self):
        found = series()
        found["sp500"]["months"][-2]["dividend"] = found["sp500"]["months"][-1]["dividend"] = None
        data = long_run_data(build(found))["views"][1]
        self.assertEqual((data["title"], data["tab"]), ("S&P 500 and gold since 2031", "Since 2031 ($)"))
        self.assertIn("at the end of Dec 2030, in dollars, month by month to Dec 2041", data["subtitle"])
        self.assertEqual((data["head"][1]["label"], data["rows"][0]["label"], data["rows"][0]["cells"][0]), ("S&P 500", "A year", "12.7%"))
        self.assertIn("Gold came out ahead of the S&P 500 in 0.", data["ahead"])
        self.assertIn("After inflation: US consumer prices rose 3.7% a year to Dec 2041.", data["notes"])
        self.assertIn("The dividends from Nov 2041 on are not out yet, so the last ones known are used.", data["notes"])

    def test_a_numbered_row_has_its_change_its_months_and_its_note_or_says_it_has_none(self):
        found = build(series(stocks_step=1.0, gold_step=1.02))
        rows = long_run_data(found)["views"][0]["moves"]
        self.assertEqual([row["number"] for row in rows], [1, 2, 3, 4])
        self.assertEqual((rows[0]["label"], rows[0]["change"], rows[0]["up"], rows[0]["what"], rows[0]["url"]), ("Gold", "+27%", True, "No checked note yet.", None))
        self.assertRegex(rows[0]["months"], r"^\w{3} \d{4} to \w{3} \d{4}\. In dollars: \+27%\.$")
        found["views"][0]["moves"][0]["note"] = {"what": "A made-up event.", "by": "Example", "source": "https://example.com/note"}
        row = long_run_data(found)["views"][0]["moves"][0]
        self.assertEqual((row["what"], row["by"], row["url"]), ("A made-up event.", "Example", "https://example.com/note"))

    def test_a_view_that_was_left_out_is_named_in_the_notes(self):
        found = series()
        del found["stocks"]
        data = long_run_data(build(found))["views"]
        self.assertEqual(len(data), 1)
        self.assertIn("Not shown: World stocks, S&P 500 and gold since its start (stocks: no months; fetch again (missing)).", data[0]["notes"])

    def test_a_fall_is_written_with_a_minus_sign_and_its_months(self):
        falling = series(stocks_step=0.99)
        data = long_run_data(build(falling))["views"][0]
        cells = {row["label"]: row["cells"][0] for row in data["rows"]}
        self.assertEqual(cells["Worst fall"], "−73.5%, Dec 2030 to Dec 2041")
        self.assertEqual(cells["Longest below an earlier high"], "11 years, from Dec 2030 and not back yet")
        self.assertEqual([duration(months) for months in (1, 12, 14, 75)], ["1 month", "1 year", "1 year 2 months", "6 years 3 months"])

    def test_the_comparison_page_shows_the_card_above_the_gain_lines(self):
        from charts.pages import comparison_page_data, pages_for
        from test_chart_pages import ComparisonPageTests

        comparison = ComparisonPageTests().result()
        result = build(series())
        self.assertEqual([view["title"] for view in comparison_page_data(comparison, long_run=result)["long_run"]["views"]],
                         ["World stocks, S&P 500 and gold since 2031", "S&P 500 and gold since 2031"])
        self.assertIsNone(comparison_page_data(comparison)["long_run"])
        html = pages_for(comparison, long_run=result)[0]["html"]
        self.assertLess(html.index('id="long-run"'), html.index('aria-label="Gain over time"'))
        self.assertIn('<ul class="note long-sources" id="long-sources"></ul>', html, "one source on each line")
        self.assertIn('id="long-views" role="group"', html, "the switch between the starts")
        self.assertNotIn("long-monthly", html, "no made-up investment, only the lines")
        self.assertIn('<ol class="long-moves" id="long-moves"></ol>', html)
        self.assertIn('aria-label="Each kind in each scenario"', (Path(__file__).parent / "charts/insight_view.html").read_text(encoding="utf-8"), "the card goes after this one on a page with an Insight tab")
        self.assertIn(".long-table th:first-child, .long-table td:first-child { position: sticky; left: 0;", html, "the figures' names stay in place on a phone")

    def test_the_page_script_names_each_function_once(self):
        """Two functions of one name in a script: the second wins without an error, as the long-run tables once found out."""
        page = (Path(__file__).parent / "charts/comparison_page.html").read_text(encoding="utf-8")
        names = re.findall(r"^function (\w+)\(", page, re.MULTILINE)
        self.assertEqual(sorted({name for name in names if names.count(name) > 1}), [])


if __name__ == "__main__":
    unittest.main()
