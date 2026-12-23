"""The S&P 500 and gold over the long run: reading the sources, the lines and figures, the fetch that asks only for what
is behind, and the card on the comparison page. Every number here is made up."""

from datetime import date
from pathlib import Path
import re
import unittest

from finance_checks import InputError
from long_run import behind, kept, last_month
from longrun.model import PARTS, after_inflation, build, fall_before, inflation, joined, longest_below, next_month, span_label, with_dividends, worst_fall
from longrun.moves import moves, noted, noted_moves, saved_notes
from longrun.sources import gold_rows, sp500_rows, world_bank_file
from charts.long_run import before_text, duration, long_run_data


def months_from(first, count):
    found = [first]
    while len(found) < count:
        found.append(next_month(found[-1]))
    return found


def series(count=133, first="2030-12", stocks_step=1.01, gold_step=1.005):
    """An S&P 500 that rises 1% a month and pays no dividend, gold that rises 0.5% a month, and prices that rise 0.3% a month."""
    months = months_from(first, count)
    return {
        "fetched_on": "2041-12-21",
        "gold": {"what": "Gold", "source": "https://example.com/gold", "file": "https://example.com/gold.xlsx",
                 "months": [{"month": m, "usd": 250 * gold_step ** at} for at, m in enumerate(months)]},
        "sp500": {"what": "S&P 500", "source": "https://example.com/sp500",
                  "months": [{"month": m, "price": 50 * stocks_step ** at, "dividend": 0.0, "cpi": 200 * 1.003 ** at} for at, m in enumerate(months)]},
    }


class ModelTests(unittest.TestCase):
    def test_both_lines_start_at_100_and_only_months_they_share_count(self):
        found = series()
        found["gold"]["months"].append({"month": "2045-01", "usd": 1.0})
        months, lines = joined(found)
        self.assertEqual((months[0], months[-1], lines["gold"][0], lines["sp500"][0]), ("2030-12", "2041-12", 100.0, 100.0))
        self.assertAlmostEqual(lines["gold"][1], 100.5)

    def test_a_missing_month_too_few_months_or_a_failed_source_is_refused(self):
        gap = series()
        del gap["gold"]["months"][5]
        with self.assertRaisesRegex(InputError, "A month is missing between 2031-04 and 2031-06"):
            joined(gap)
        with self.assertRaisesRegex(InputError, "a 10-year span needs 121"):
            joined(series(count=120))
        failed = series()
        failed["gold"] = {"failed": "OSError('down')"}
        with self.assertRaisesRegex(InputError, r"gold: no months; fetch again \(OSError\('down'\)\)"):
            build(failed)

    def test_dividends_are_put_back_in_and_a_missing_one_takes_the_last_known(self):
        rows = [{"month": "2030-01", "price": 100.0, "dividend": 12.0}, {"month": "2030-02", "price": 110.0, "dividend": 24.0},
                {"month": "2030-03", "price": 110.0, "dividend": None}]
        # a year's dividend of 24 is 2 a month: 100 becomes 112 at 110 + 2, then 112 x 112 / 110
        self.assertEqual({month: round(level, 4) for month, level in with_dividends(rows).items()}, {"2030-01": 100.0, "2030-02": 112.0, "2030-03": 114.0364})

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
        found = series()
        found["sp500"]["months"][-1]["dividend"] = None
        result = build(found)
        stocks, gold = result["stats"]["sp500"], result["stats"]["gold"]
        self.assertEqual((result["currency"], [line["label"] for line in result["lines"]]), ("USD", ["S&P 500", "Gold"]))
        self.assertAlmostEqual(stocks["per_year"], 1.01 ** 12 - 1)
        self.assertAlmostEqual(gold["per_year"], 1.005 ** 12 - 1)
        self.assertAlmostEqual(gold["after_inflation"], (1.005 / 1.003) ** 12 - 1, msg="less US prices")
        self.assertAlmostEqual(stocks["spans"]["typical"], 1.01 ** 12 - 1)
        self.assertEqual(result["ahead"], {"spans": 13, "gold_ahead": 0, "years": 11.0})
        self.assertEqual([span["label"] for span in result["spans"]], ["2031–2040", "2032–2041"], "one after the other, then the latest 10 years")
        self.assertEqual((result["start"], result["end"], result["stale"], result["dividends_guessed"]), ("2030-12", "2041-12", [], ["2041-12"]))
        self.assertEqual([(item["what"], item.get("file")) for item in result["sources"]], [("S&P 500", None), ("Gold", "https://example.com/gold.xlsx")])

    def test_the_typical_10_years_are_the_middle_ones(self):
        found = series(count=123)  # three spans, whose gold ends at 2, 8 and 4 times its start
        for at, usd in ((120, 500.0), (121, 2000.0), (122, 1000.0)):
            found["gold"]["months"][at]["usd"] = usd
        for at in range(3):
            found["gold"]["months"][at]["usd"] = 250.0
        gold = build(found)["stats"]["gold"]["spans"]
        self.assertEqual([round(gold[key], 6) for key in ("worst", "typical", "best")], [round(ratio ** 0.1 - 1, 6) for ratio in (2, 4, 8)])

    def test_the_lines_start_no_earlier_than_december_1969(self):
        self.assertEqual(joined(series(first="1960-01", count=260))[0][0], "1969-12")

    def test_the_worst_fall_before_the_lines_start_is_named_with_the_month_it_was_made_up(self):
        months = months_from("1960-01", 150)  # to June 1972
        levels = dict(zip(months, [100.0, 120.0, 30.0, 60.0, 119.0, 121.0] + [130.0] * 144))
        self.assertEqual(fall_before(levels), {"fall": -0.75, "from": "1960-02", "to": "1960-03", "back": "1960-06"})
        self.assertIsNone(fall_before({**levels, months[-1]: 20.0}), "a deeper one since then is on the graph itself")
        self.assertIsNone(fall_before(dict.fromkeys(months, 100.0)), "no fall")
        self.assertIsNone(fall_before({month: level for month, level in levels.items() if month >= "1969-12"}), "no months before the lines")
        self.assertIsNone(build(series())["before"])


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

    def test_the_moves_of_all_lines_are_in_order_with_their_notes(self):
        months = months_from("2031-01", 13)
        found = noted_moves(months, {"sp500": [100.0] * 12 + [80.0], "gold": [100.0] * 12 + [150.0]}, [NOTE])
        self.assertEqual([(move["line"], move["note"] and move["note"]["by"]) for move in found], [("gold", "Example"), ("sp500", None)])

    def test_every_saved_note_has_a_period_a_source_and_a_line_that_is_marked(self):
        for note in saved_notes():
            self.assertTrue(note["what"] and note["by"] and note["source"].startswith("https://"), note)
            self.assertIn((note["line"], note["way"]), {(line, way) for line in ("gold", "sp500") for way in ("up", "down")})
            self.assertRegex(note["from"] + note["to"], r"^\d{4}-\d\d\d{4}-\d\d$")
            self.assertLess(note["from"], note["to"])


class SourceTests(unittest.TestCase):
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
        self.assertEqual(sp500_rows(cells), [{"month": "1959-12", "price": 59.0, "dividend": 1.8, "cpi": 29.4}, {"month": "2031-01", "price": 100.0, "dividend": 12.0, "cpi": 350.0}, {"month": "2031-10", "price": 110.0, "dividend": None, "cpi": 351.5}],
                         "every month from the first, and the last row is one day of a month in progress")
        with self.assertRaisesRegex(InputError, "no months of the S&P 500"):
            sp500_rows([["Date", "P", "D"]])


class FetchTests(unittest.TestCase):
    def test_only_the_sources_that_do_not_reach_last_month_are_fetched(self):
        self.assertEqual((last_month(date(2031, 1, 5)), last_month(date(2031, 3, 1))), ("2030-12", "2031-02"))
        saved = series(first="2030-01", count=133)  # to 2041-01
        self.assertEqual(behind(saved, date(2041, 2, 3)), [])
        self.assertEqual(behind(saved, date(2041, 3, 3)), list(PARTS), "February can be out")
        self.assertEqual(behind({}, date(2041, 2, 3)), list(PARTS))
        saved["sp500"]["months"].pop()
        self.assertEqual(behind(saved, date(2041, 2, 3)), ["sp500"], "Shiller's file can come out later than the rest")
        del saved["sp500"]
        self.assertEqual(behind(saved, date(2041, 2, 3)), ["sp500"], "a file saved before a source was added")
        fetched = kept({"fetched_on": "2041-02-17", "sp500": {"what": "S&P 500", "months": []}}, saved)
        self.assertEqual((sorted(fetched), fetched["gold"]), (sorted(["fetched_on", *PARTS]), saved["gold"]), "the others keep their saved months")

    def test_a_failed_source_keeps_its_saved_months_and_says_why(self):
        saved = series()
        found = {**series(count=134), "fetched_on": "2042-01-05", "gold": {"what": "Gold", "source": "https://example.com/gold", "failed": "OSError('down')"}}
        result = kept(found, saved)
        self.assertEqual(result["gold"]["months"], saved["gold"]["months"])
        self.assertEqual(result["gold"]["failed"], "OSError('down') on 2042-01-05; months kept from 2041-12-21")
        self.assertEqual(len(result["sp500"]["months"]), 134, "a source that answered is new")


class CardTests(unittest.TestCase):
    def test_the_card_names_each_line_with_its_figures_in_words(self):
        found = series()
        found["sp500"]["months"][-2]["dividend"] = found["sp500"]["months"][-1]["dividend"] = None
        result = build(found)
        result["stale"] = [{"what": "Gold", "failed": "OSError('down') on 2042-01-05; months kept from 2041-12-21"}]
        data = long_run_data(result)
        self.assertEqual(data["title"], "S&P 500 and gold since 2031")
        self.assertIn("Each line's value against its own at the end of Dec 2030, in dollars, month by month to Dec 2041, with dividends: 2× is doubled.", data["subtitle"])
        self.assertEqual([item["legend"] for item in data["series"]], ["S&P 500, 12.7% a year", "Gold, 6.2% a year"])
        names = [(item["label"], item["color"]) for item in data["series"]]
        self.assertEqual(len({color for _, color in names}), 2, "each line has its own color")
        for head in (data["head"], data["spans_head"]):
            self.assertEqual([(item["label"], item["color"]) for item in head[1:]], names, "a column for each line")
        self.assertEqual([(row["label"], row["cells"][0]) for row in data["rows"]], [
            ("A year", "12.7%"), ("A year, after inflation", "8.7%"), ("Worst 10 years, a year", "12.7%"),
            ("Typical 10 years, a year", "12.7%"), ("Best 10 years, a year", "12.7%"), ("Worst fall", "No fall"),
            ("Longest below an earlier high", "Never below an earlier high")])
        self.assertIn("One 10-year stretch starts at each month's end, 13 in all, and the typical one is their middle.", data["ahead"])
        self.assertIn("Gold came out ahead of the S&P 500 in 0.", data["ahead"])
        self.assertIn("11 years hold only about 1.1 separate 10-year periods", data["ahead"])
        self.assertIn("After inflation: US consumer prices rose 3.7% a year to Dec 2041.", data["notes"])
        self.assertIn("The dividends from Nov 2041 on are not out yet, so the last ones known are used.", data["notes"])
        self.assertIn("Not updated: Gold (OSError('down') on 2042-01-05; months kept from 2041-12-21).", data["notes"])
        self.assertEqual([item["url"] for item in data["sources"]], ["https://example.com/sp500", "https://example.com/gold"])
        self.assertEqual(data["fetched"], "Data to Dec 2041, fetched on 21 Dec 2041.")
        with self.assertRaisesRegex(InputError, "--long-run takes a result of long_run.py build"):
            long_run_data({"kind": "outlook"})
        with self.assertRaisesRegex(InputError, "of an earlier version; run long_run.py build again"):
            long_run_data({"kind": "long_run", "views": []})

    def test_a_number_has_its_change_its_months_and_its_note_or_says_it_has_none(self):
        found = build(series(stocks_step=1.0, gold_step=1.02))
        rows = long_run_data(found)["moves"]
        self.assertEqual([row["number"] for row in rows], [1, 2, 3, 4])
        self.assertEqual((rows[0]["label"], rows[0]["change"], rows[0]["up"], rows[0]["what"], rows[0]["url"]), ("Gold", "+27%", True, "No checked note yet.", None))
        self.assertRegex(rows[0]["months"], r"^\w{3} \d{4} to \w{3} \d{4}\.$")
        found["moves"][0]["note"] = {"what": "A made-up event.", "by": "Example", "source": "https://example.com/note"}
        row = long_run_data(found)["moves"][0]
        self.assertEqual((row["what"], row["by"], row["url"]), ("A made-up event.", "Example", "https://example.com/note"))

    def test_the_worst_fall_before_the_graph_is_one_sentence_or_nothing(self):
        fall = {"fall": -0.753, "from": "1911-02", "to": "1913-03", "back": "1921-06"}
        self.assertEqual(before_text(fall, 1970), "Before 1970, US stocks fell 75% from 1911 to 1913, and took until 1921 to recover.")
        self.assertEqual(before_text({**fall, "back": None}, 1970), "Before 1970, US stocks fell 75% from 1911 to 1913.")
        self.assertIsNone(long_run_data(build(series()))["before"])
        page = (Path(__file__).parent / "charts/comparison_page.html").read_text(encoding="utf-8")
        self.assertIn('<div class="long-plot"><svg id="long-lines" class="long-lines" role="group"></svg></div>\n    <p class="note" id="long-before" hidden></p>', page, "right under the graph")

    def test_a_fall_is_written_with_a_minus_sign_and_its_months(self):
        falling = series(stocks_step=0.99)
        data = long_run_data(build(falling))
        cells = {row["label"]: row["cells"][0] for row in data["rows"]}
        self.assertEqual(cells["Worst fall"], "−73.5%, Dec 2030 to Dec 2041")
        self.assertEqual(cells["Longest below an earlier high"], "11 years, from Dec 2030 and not back yet")
        self.assertEqual([duration(months) for months in (1, 12, 14, 75)], ["1 month", "1 year", "1 year 2 months", "6 years 3 months"])

    def test_the_comparison_page_shows_the_card_above_the_gain_lines(self):
        from charts.pages import comparison_page_data, pages_for
        from test_chart_pages import ComparisonPageTests

        comparison = ComparisonPageTests().result()
        result = build(series())
        self.assertEqual(comparison_page_data(comparison, long_run=result)["long_run"]["title"], "S&P 500 and gold since 2031")
        self.assertIsNone(comparison_page_data(comparison)["long_run"])
        html = pages_for(comparison, long_run=result)[0]["html"]
        self.assertLess(html.index('id="long-run"'), html.index('aria-label="Gain over time"'))
        self.assertIn('<ul class="note long-sources" id="long-sources"></ul>', html, "one source on each line")
        self.assertNotIn("long-views", html, "one start, so no switch")
        self.assertNotIn("long-monthly", html, "no made-up investment, only the lines")
        self.assertNotIn("long-moves", html, "what was happening stands in each number's box, not in a list")
        self.assertIn("explain(mark, move, [x(middle), height]);", html)
        self.assertIn('mark.addEventListener("click"', html, "a phone has no hover, so a tap opens the box")
        self.assertIn("isn't proof of the cause", comparison_page_data(comparison, long_run=result)["long_run"]["caution"])
        self.assertIn('aria-label="Scenarios"', (Path(__file__).parent / "charts/insight_view.html").read_text(encoding="utf-8"), "the card goes after this one on a page with an Insight tab")
        self.assertIn(".long-table th:first-child, .long-table td:first-child { position: sticky; left: 0;", html, "the figures' names stay in place on a phone")

    def test_the_page_script_names_each_function_once(self):
        """Two functions of one name in a script: the second wins without an error, as the long-run tables once found out."""
        page = (Path(__file__).parent / "charts/comparison_page.html").read_text(encoding="utf-8")
        names = re.findall(r"^function (\w+)\(", page, re.MULTILINE)
        self.assertEqual(sorted({name for name in names if names.count(name) > 1}), [])


if __name__ == "__main__":
    unittest.main()
