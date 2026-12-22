"""Tests for the graphs beside the outlook's facts, on made-up figures; nothing is fetched."""

import copy
from datetime import date
from pathlib import Path
import re
import unittest
from unittest import mock

from charts.insight import PICK_HUES, insight_data
from finance_checks import InputError
from history import gold, read, sources
from outlook import outlook
from outlook.graphs import own_graph, pie
from test_macro_outlook import MODEL

GRAPH = {"title": "Oil", "kind": "line", "sources": ["https://example.org/oil"], "series": [{"label": "Oil", "points": [["2029", 80], ["2030", 90]]}]}
OWN = {"title": "Stocks' share", "points": [["2028-12-31", 60.5], ["2029-12-31", 45]], "suffix": "%", "sources": ["https://example.org/report"]}


class ReadTests(unittest.TestCase):
    def test_eurostat_series_are_told_apart_by_one_dimension(self):
        answer = {"id": ["freq", "coicop18", "geo", "time"], "size": [1, 2, 1, 3], "value": {"0": 2.5, "2": 3.1, "3": 1.5, "4": 1.6, "5": 1.7},
                  "dimension": {"coicop18": {"category": {"index": {"ALL": 0, "CORE": 1}}}, "time": {"category": {"index": {"2030-01": 0, "2030-02": 1, "2030-03": 2}}}}}
        self.assertEqual(read.eurostat(answer, "coicop18"), {"ALL": [["2030-01", 2.5], ["2030-03", 3.1]], "CORE": [["2030-01", 1.5], ["2030-02", 1.6], ["2030-03", 1.7]]})
        with self.assertRaisesRegex(ValueError, "more than one series"):
            read.eurostat(answer)

    def test_a_yield_above_germanys_is_in_points_on_the_months_both_have(self):
        found = read.ecb("REF_AREA,TIME_PERIOD,OBS_VALUE\nFR,2030-02,3.5\nFR,2030-01,3.25\nDE,2030-01,2.5\n", "REF_AREA")
        self.assertEqual(read.above(found["FR"], found["DE"]), [["2030-01", 75.0]])

    def test_a_daily_series_keeps_each_months_last_day_and_the_newest(self):
        self.assertEqual(read.month_ends([["2028-12-31", 1], ["2029-01-02", 2], ["2029-01-31", 3], ["2029-02-05", 4]], 2029), [["2029-01-31", 3], ["2029-02-05", 4]])

    def test_a_watched_series_keeps_each_months_furthest_day_and_the_newest(self):
        rows = [{"date": day, "value": value} for day, value in (("2029-12-31", "-50"), ("2030-02-01", "-3"), ("2030-02-11", "-31.5"), ("2030-02-28", "-9"), ("2030-03-01", "-12"), ("2030-03-04", "-8"))]
        self.assertEqual(read.furthest(rows, 2030, min), [["2030-02-11", -31.5], ["2030-03-01", -12.0], ["2030-03-04", -8.0]])
        self.assertEqual(read.furthest(rows, 2030, max)[-1], ["2030-03-04", -8.0])  # the newest day is not there twice

    def test_weekly_changes_keep_each_months_worst_week_and_oil_its_best_one_too(self):
        days = [f"2030-01-{day:02}" for day in range(1, 12)]
        prices = list(zip(days, [100, 100, 100, 100, 100, 80, 100, 130, 100, 100, 100]))
        with mock.patch.object(sources, "fund", lambda isin, today, years: prices):
            stocks, oil = (source(2030, date(2030, 1, 11)) for source in (sources.world_stocks, sources.oil_week))
        self.assertEqual(stocks["world_stocks_week"]["series"][0]["points"], [["2030-01-06", -20.0], ["2030-01-11", 25.0]])
        self.assertEqual([one["points"][0] for one in oil["oil_week"]["series"]], [["2030-01-08", 30.0], ["2030-01-06", -20.0]])
        self.assertEqual(set(stocks), set(sources.SOURCES[sources.world_stocks]))

    def test_the_feds_tables(self):
        text = '"Series Description","US 10-year, yield"\n"Unit:","Percent"\n"Time Period","Y10"\n2030-01-02,4.1\n2030-01-03,ND\n'
        self.assertEqual(read.fed_csv(text, "Y10"), [["2030-01-02", 4.1]])
        page = '<th id="r1">19-DEC-29 </th>\n<td headers="r1">  120.5  </td></tr><tr><th>25-DEC-29 </th>\n<td> ND </td>'
        self.assertEqual(read.dollar_index(page), [["2029-12-19", 120.5]])

    def test_the_feds_range_opens_with_the_rate_the_first_year_began_at(self):
        row = "<tr><td class='a'>{}</td><td>25</td><td>0</td><td>{}</td></tr>"
        page = f"<h4>2030</h4><table>{row.format('June 12', '4.00-4.25')}{row.format('March 1', '3.75-4.00')}</table><h4>2028</h4><table>{row.format('December 16', '0-0.25')}</table>"
        self.assertEqual(read.fed_range(page, 2029), [["2029-01-01", 0.25], ["2030-03-01", 4.0], ["2030-06-12", 4.25]])

    def test_treasury_days_and_fiscal_years(self):
        self.assertEqual(read.treasury('Date,"5 YR","10 YR"\n03/04/2030,1.1,2.5\n03/01/2030,1.0,2.4\n'), [["2030-03-01", 2.4], ["2030-03-04", 2.5]])
        row = lambda day, own, parent, what, deficit="null": {"record_date": day, "classification_id": own, "parent_id": parent, "classification_desc": what, "current_month_dfct_sur_amt": deficit}
        statement = [row("2030-09-30", "1", "0", "FY 2029"), row("2030-09-30", "2", "1", "Year-to-Date", "-1500000000000"), row("2030-09-30", "3", "0", "FY 2030"), row("2030-09-30", "4", "3", "Year-to-Date", "-2000000000000")]
        self.assertEqual(read.fiscal_deficits(statement), [["2030", 2.0]])  # not the year before, which the statement repeats

    def test_debt_is_the_quarters_last_day_against_that_quarters_output(self):
        output = read.bea('A191RC,2029Q4,"30,000,000"\nA191RC,2030Q1,"32,000,000"\nA191RL,2030Q1,"2.5"\n', "A191RC", 2030)
        debts = [{"record_date": day, "tot_pub_debt_out_amt": amount} for day, amount in (("2030-02-28", "1"), ("2030-03-28", "39000000000000"), ("2030-03-29", "40000000000000"))]
        self.assertEqual(read.debt_to_output(debts, output), [["2030-Q1", 125.0]])
        self.assertEqual(read.whole_years('A191RC,2027,"25,000,000"\nA191RC,2028,"26,000,000"\n', "A191RC", "2028"), [["2027-Q2", 25000000.0]])

    def test_the_white_houses_tables_give_the_years_before_the_statements(self):
        deficits = [("Year", "Total"), ("1789-1849", 9, 8, 1), ("1913", 714, 715, "-*"), ("1914", 800, 700, 100), ("TQ", 1, 2, -1), ("2015", 1, 2, -1), ("2027 estimate", 1, 2, -1)]
        self.assertEqual(read.old_deficits(deficits, 2015), [["1913", 1e-06], ["1914", -0.0001]])  # below zero is a surplus
        interest = [("Superfunction", "1940", "1941", "2015", "2027 estimate"), ("Net interest", 900, 950, 5, 6), ("Net interest", 9.5, 6.9, 5, 6)]
        self.assertEqual(read.old_interest(interest, 2015), [["1940", 0.0009], ["1941", 0.00095]])

    def test_the_feds_old_balance_sheets_are_read_by_week_and_kept_by_quarter(self):
        rows = [["Title"], [None, None, None, "Starts", "Ends", "Code", "Key", 1.0, 2.0, 3.0], ["Total reserves", None, None, 1.0, 3.0, None, "NA", 7, 7, 7],
                ["TOTAL ASSETS", None, None, 1.0, 3.0, "H41/H41/RESPPMA_N.WW", "NA", 250, None, 275]]
        self.assertEqual(read.weeks_of(rows, lambda stamp: f"1914-12-0{stamp:.0f}"), [["1914-12-01", 250], ["1914-12-03", 275]])
        self.assertEqual(read.quarter_ends([["1914-12-01", 1], ["1914-12-31", 2], ["1915-01-07", 3]]), [["1914-12-31", 2], ["1915-01-07", 3]])

    def test_a_month_that_was_not_published_gives_no_change(self):
        self.assertEqual(read.changes({"2029-12": 100.0, "2030-01": 90.0, "2030-03": 95.0, "2030-04": 96.0}), [["2030-01", -10.0], ["2030-04", 1.0]])

    def test_companies_are_added_only_for_years_that_all_reported(self):
        filed = lambda *years: {"units": {"USD": [{"form": "10-K", "start": f"{year - 1}-07-01", "end": f"{year}-06-30", "val": 2e9} for year in years]
                                          + [{"form": "10-Q", "start": "2030-04-01", "end": "2030-06-30", "val": 9e9}]}}
        self.assertEqual(read.summed([read.yearly_filings(filed(2028, 2029, 2030)), read.yearly_filings(filed(2028, 2029))], 2029), [["2029", 4.0]])

    def test_a_dollar_price_is_turned_into_euros_with_the_months_rate(self):
        rows = [("title",), (None, "Natural gas, US", "Natural gas, Europe"), (None, "($/mmbtu)", "($/mmbtu)"), ("2030M01", 3, 10), ("2030M02", 3, "…"), ("2030M03", 3, 20)]
        prices = read.world_bank(rows, "Natural gas, Europe", 2030)
        self.assertEqual(prices, [["2030-01", 10.0], ["2030-03", 20.0]])
        self.assertEqual(read.in_euros(prices, [["2030-01", 1.25]], 2, 1), [["2030-01", 16.0]])

    def test_an_exchanges_running_week_counts_to_today(self):
        answer = {"result": {"last": 1, "PAIR": [[1893456000, "1", "1", "1", "100.4"], [1894060800, "1", "1", "1", "110.6"]]}}  # the weeks of 1 and 8 January 2030
        self.assertEqual(read.weekly_closes(answer, date(2030, 1, 10)), [["2030-01-07", 100], ["2030-01-10", 111]])


class DerivedTests(unittest.TestCase):
    def test_the_sahm_graph_starts_with_the_15th_month(self):
        months = [f"{2030 + at // 12}-{at % 12 + 1:02d}" for at in range(16)]
        found = sources.sahm_graph([[month, 4.0] for month in months[:-1]] + [[months[-1], 4.6]])
        self.assertEqual((found["series"][0]["points"], [(level["value"], level["tone"]) for level in found["levels"]]), ([["2031-03", 0.0], ["2031-04", 0.2]], [(0.3, "raised"), (0.5, "high")]))

    def test_the_yield_curve_comes_with_the_10_year_yield(self):
        text = '"Time Period","RIFLGFCM03_N.B","RIFLGFCY10_N.B"\n2030-01-30,4.5,4.0\n2030-01-31,ND,4.1\n'
        with mock.patch.object(sources, "text", lambda url: text):
            found = sources.us_yield(2030, date(2030, 2, 1))
        self.assertEqual([found[name]["series"][0]["points"] for name in ("yield_curve", "us_yield")], [[["2030-01-30", -0.5]], [["2030-01-31", 4.1]]])


class FetchTests(unittest.TestCase):
    def run_fetch(self, saved, today=date(2030, 3, 10)):
        made = lambda names: lambda start, today: {name: dict(GRAPH) for name in names}
        def broken(start, today):
            raise OSError("down")
        fine, big = made(("fine",)), made(("big",))
        with mock.patch.object(sources, "SOURCES", {fine: ("fine",), broken: ("lost", "never")}  | {big: ("big",)}), mock.patch.object(sources, "BIG_FILES", (big,)):
            return sources.fetch(saved, today)

    def test_a_source_that_fails_keeps_its_saved_graph_and_says_why(self):
        found = self.run_fetch({"lost": {**GRAPH, "fetched_on": "2030-03-01"}})
        self.assertEqual({name: graph["fetched_on"] for name, graph in found["graphs"].items()}, {"fine": "2030-03-10", "lost": "2030-03-01", "big": "2030-03-10"})
        self.assertEqual(set(found["failed"]), {"lost", "never"})

    def test_a_big_file_is_left_alone_for_some_days(self):
        days = lambda saved: self.run_fetch({"big": {**GRAPH, "fetched_on": saved}})["graphs"]["big"]["fetched_on"]
        self.assertEqual((days("2030-03-06"), days("2030-03-05")), ("2030-03-06", "2030-03-10"))

    def test_old_years_are_fetched_once_and_then_kept(self):
        asked = []
        def slow(start, today):
            asked.append(start)
            return {"slow": {**GRAPH, "series": [{"label": "Oil", "points": [["1950", 1], ["2019", 2], ["2030", 3]] if start == sources.FIRST else [["2019", 5], ["2030", 6]]}]}}
        with mock.patch.object(sources, "SOURCES", {slow: ("slow",)}), mock.patch.object(sources, "KEPT", (slow,)):
            first = sources.fetch({}, date(2030, 3, 10))
            again = sources.fetch(first["graphs"], date(2030, 3, 11))
        self.assertEqual(asked, [sources.FIRST, 2019])
        self.assertEqual(again["graphs"]["slow"]["series"][0]["points"], [["1950", 1], ["2019", 5], ["2030", 6]])

    def test_a_graph_without_figures_is_a_failed_read(self):
        with self.assertRaisesRegex(ValueError, "No figures found for Oil"):
            sources.graph("Oil", [], [("Oil", [])])

    def test_the_reference_lists_every_graph(self):
        text = (Path(__file__).parents[1] / "references/fact-graphs.md").read_text(encoding="utf-8")
        self.assertEqual({name for name in sources.KNOWN if f"`{name}`" not in text}, set())


class OutlookGraphTests(unittest.TestCase):
    def model(self, **fact):
        found = copy.deepcopy(MODEL)
        found["facts"][0].update(fact)
        found["own_graphs"] = {"share": copy.deepcopy(OWN)}
        return found

    def test_the_result_carries_only_the_graphs_its_facts_name_and_says_which_are_missing(self):
        result = outlook(self.model(graphs=["oil", "share", "gone"]), history={"graphs": {"oil": GRAPH, "other": GRAPH}})
        self.assertEqual((list(result["graphs"]), result["graphs_missing"]), (["oil", "share"], ["gone"]))
        self.assertEqual(result["graphs"]["share"]["series"], [{"label": "Stocks' share", "points": OWN["points"]}])
        data = insight_data(result)
        self.assertEqual((data["graphs"], data["fact_areas"][0]["groups"][0]["topics"][0]["facts"][0]["graphs"]), (result["graphs"], ["oil", "share", "gone"]))
        self.assertEqual(outlook(self.model(graphs=["oil"]))["graphs_missing"], ["oil"])  # without a history the outlook still runs

    def test_words_that_the_graph_shows_are_left_out_only_while_it_is_as_new_as_the_fact(self):
        def points(fetched_on, **fact):
            model = self.model(graphs=["oil"], graphed="90 a barrel, after 80", **fact)
            history = {"graphs": {"oil": {**GRAPH, "fetched_on": fetched_on}}} if fetched_on else None
            return insight_data(outlook(model, history=history))["fact_areas"][0]["groups"][0]["topics"][0]["facts"][0]["bullets"]
        as_of, more = self.model()["facts"][0]["as_of"], "the producers expect 95"
        self.assertEqual(points(as_of, value=more), ["The producers expect 95"])
        self.assertEqual(points(as_of, value=""), [])
        for older in ("2029-01-01", None):
            self.assertEqual(points(older, value=more), ["90 a barrel, after 80", "The producers expect 95"])

    def test_words_for_a_graph_need_a_graph_and_a_fact_needs_words(self):
        with self.assertRaisesRegex(InputError, "only for a fact with graphs or a pie"):
            outlook(self.model(graphed="90 a barrel"))
        with self.assertRaisesRegex(InputError, "value"):
            outlook(self.model(graphs=["oil"], value=""))

    def test_a_pie_gets_each_parts_share(self):
        parts = [{"label": "Stocks", "value": 30}, {"label": "Cash", "value": 90}]
        fact = outlook(self.model(pie={"title": "In June 2030", "parts": parts}))["facts"][0]
        self.assertEqual([(part["label"], part["share"]) for part in fact["pie"]["parts"]], [("Stocks", 25.0), ("Cash", 75.0)])
        for wrong in (parts[:1], [parts[0], {"label": "Debt", "value": -5}]):
            with self.assertRaisesRegex(InputError, "two or more parts"):
                pie({"title": "x", "parts": wrong}, "pie")

    def test_a_graph_of_ones_own_needs_sorted_points_and_an_https_source(self):
        for change, reason in (({"points": [["2030", 1], ["2029", 2]]}, "oldest first"), ({"points": [["2030", 1]]}, "at least two"), ({"points": [["2029", 1], ["2030", "2"]]}, "a period and a number"),
                               ({"points": [["soon", 1], ["2030", 2]]}, "a year, a quarter"), ({"sources": ["http://example.org"]}, "https"), ({"kind": "bar"}, "line, step")):
            with self.assertRaisesRegex(InputError, reason):
                own_graph("share", {**OWN, **change})
        with self.assertRaisesRegex(InputError, "a file of fact_history.py"):
            outlook(self.model(graphs=["oil"]), history=GRAPH)


class ViewTests(unittest.TestCase):
    charts = Path(__file__).parent / "charts"

    def test_the_worldwide_panel_opens_and_closes_and_starts_open(self):
        view = (self.charts / "insight_view.html").read_text(encoding="utf-8")
        self.assertIn('h("details", { class: "in-world", open: "" }, h("summary", {}', view)

    def test_a_balance_sheet_reads_by_friday_and_in_trillions(self):
        self.assertEqual(read.fridays([["2030-W01", 5]]), [["2030-01-04", 5]])
        self.assertEqual(read.trillions([["2030-01-04", 5432100]]), [["2030-01-04", 5.43]])
        self.assertEqual(read.trillions([["1914-12-31", 277.844]]), [["1914-12-31", 0.000278]])  # enough places for "$278 million"

    def test_gold_by_country_in_tonnes_the_biggest_first(self):
        cells = lambda rows: "".join(f'<Obs TIME_PERIOD="{month}" OBS_VALUE="{tonnes / gold.TONNES}"/>' for month, tonnes in rows)
        codes = {"POL": [("2030-M03", 100), ("2030-M04", 110), ("2030-M05", 700)], "CHN": [("2029-M06", 2000)], "G200": [("2030-M05", 9000)], "VEN": [("2027-M06", 300)]}
        text = '<m:Data xmlns:m="urn:m">' + "".join(f'<Series COUNTRY="{code}">{cells(rows)}</Series>' for code, rows in codes.items()) + "</m:Data>"
        series = gold.holders(gold.reported(text))
        self.assertEqual(series, [("China", [["2029-06", 2000.0]]), ("Poland", [["2030-03", 100.0], ["2030-05", 700.0]])])  # no group, none silent for years
        self.assertEqual(gold.late(series), "China (Jun 2029)")

        many = {code: {"2030-05": rank} for rank, code in enumerate(gold.NAMES, 1)}
        self.assertEqual([rows[-1][1] for _, rows in gold.holders(many)], [len(many) - place for place in range(gold.MOST)])  # only those that hold the most

        with self.assertRaises(ValueError):  # a failed read of one source, which must not stop the others
            gold.reported('{"status": 500}')

    def test_the_pages_buttons_say_how_many_years_a_graph_shows_and_only_the_popup_scrolls(self):
        graphs, view = ((self.charts / name).read_text(encoding="utf-8") for name in ("insight_graphs.html", "insight_view.html"))
        self.assertIn("return { svg, draw: place, pie, years, follow, zoomButton, rangeButtons, bigHeight };", graphs)
        self.assertIn("horizon = item; drawHorizon(); graphs.years(horizon.years);", view)
        self.assertLess(view.index("  graphs.years(horizon.years);\n  drawHead();"), view.index("drawValuation(insight.valuation);"))
        self.assertIn("!graph.forecast_from || period < graph.forecast_from)", graphs, "a forecast stays beyond the past years")
        self.assertIn("view = graph.view || { back: 0 }", graphs)  # drawn again, a graph stands at its newest years
        self.assertIn("overflow-x: auto; overscroll-behavior-x: contain", graphs)
        self.assertIn('scroller.addEventListener("scroll"', graphs)
        self.assertIn("within(times[at]) ? at + step : times.findLastIndex(within)", graphs)  # the arrow keys start in the years on show
        self.assertIn("earlier = big ? Math.max(0, last - first - length) : 0;", graphs)
        self.assertIn("earlier ? `Scroll back to ${since}. ` : last - first - length > 0.5 ? `Enlarged, it goes back to ${since}. `", graphs)
        self.assertNotIn("in-scroll", graphs, "that class is the wide table's, which scrolls on a phone")

    def test_a_button_opens_a_graph_in_a_popup_with_all_its_years_on_one_scale(self):
        graphs = (self.charts / "insight_graphs.html").read_text(encoding="utf-8")
        self.assertIn("popup.showModal();", graphs)
        self.assertIn('"aria-label": `Enlarge: ${name}`, title: "Enlarge" }', graphs, "the button is an icon, so it needs a name in words")
        self.assertIn("if (big) view.years ??= Infinity;", graphs)
        self.assertIn("RANGES = [5, 10, 25, 50]", graphs)
        self.assertIn("percent = length > graph.percent_from - 1 && Math.min(...shown) > 0;", graphs, "a percent scale has no zero")

    def test_a_double_click_leaves_one_country_and_another_brings_all_back(self):
        graphs = (self.charts / "insight_graphs.html").read_text(encoding="utf-8")
        self.assertIn("picked = new Set(before.alone ? names : [name]);", graphs)
        self.assertIn("time - before.time < DOUBLE", graphs)

    def test_many_countries_share_one_graph_all_picked_at_first_and_each_looks_different(self):
        graphs = (self.charts / "insight_graphs.html").read_text(encoding="utf-8")
        self.assertIn('if (graph.kind === "pick") return pick(graph, topicName, big);', graphs)
        self.assertIn("from_zero: true", graphs)
        self.assertIn("style: `height: ${high}px`", graphs)  # a new graph never pushes the buttons down for a moment
        self.assertIn("let picked = picks.get(topicName) || new Set(names);", graphs)
        self.assertIn("dashed = (at) => at >= pickColors.length", graphs)
        self.assertEqual(2 * len(set(PICK_HUES)), gold.MOST)  # a solid and a dashed line in each color are enough for all
        self.assertIn("maximumFractionDigits: big ? 1 : places", graphs)  # 2,500 is 2.5K, not 3K

    def test_amounts_are_lines_that_keep_zero_in_view_and_a_years_figure_has_a_dot(self):
        graphs = (self.charts / "insight_graphs.html").read_text(encoding="utf-8")
        self.assertIn("if (graph.from_zero || !shown.length) shown.push(0);", graphs)
        self.assertIn("if (yearly && perYear() >= 10) for (const { time, value } of split > 0 ? points.slice(0, split) : points)", graphs, "a forecast gets none")
        self.assertTrue(own_graph("share", {**OWN, "from_zero": True})["from_zero"])

    def test_a_facts_words_stand_below_its_graph(self):
        view = (self.charts / "insight_view.html").read_text(encoding="utf-8")
        self.assertIn("drawnFor(fact, drawings(topic) === 1), ...factWords(fact,", view)

    def test_the_only_graph_of_a_topic_has_no_title_but_says_its_measure(self):
        graphs = (self.charts / "insight_graphs.html").read_text(encoding="utf-8")
        self.assertIn('graph.title === topicName || (only && "measure" in graph)', graphs)
        self.assertIn("named ? graph.measure : null", graphs)
        self.assertEqual(own_graph("share", {**OWN, "measure": "At each year's end."})["measure"], "At each year's end.")

    def test_the_check_days_stand_once_under_a_cards_title(self):
        view = (self.charts / "insight_view.html").read_text(encoding="utf-8")
        for card, name in (("What the check watches", "in-lines-checked"), ("The facts behind it", "in-facts-checked")):
            self.assertRegex(view, rf'<h2>{card}</h2></summary>\s*<p class="in-checked" id="{name}">')
        self.assertEqual(view.count("next check on"), 1)
        self.assertNotIn("Checked by", view)

    def test_graphs_put_text_in_as_text_and_name_their_source(self):
        graphs = (self.charts / "insight_graphs.html").read_text(encoding="utf-8")
        self.assertNotIn("innerHTML", graphs)
        self.assertIn(".insight .in-graph { flex: 1 1 min(440px, 100%);", graphs)  # over the whole width of the card
        self.assertIn("new ResizeObserver(", graphs)  # drawn at the width it has, so its text keeps its size
        self.assertIn("graph.sources.flatMap((url, index) => [index ? \" · \" : \"\", source(url)])", graphs)
        self.assertTrue(re.search(r'addEventListener\("keydown"', graphs))

    def test_figures_and_the_color_key_show_only_in_the_box_beside_a_point(self):
        graphs = (self.charts / "insight_graphs.html").read_text(encoding="utf-8")
        self.assertIn('tip.replaceChildren(dayOf(periods[index]), ...rows(periods[index]))', graphs)
        self.assertIn('several ? [key(place), label + " "] : null', graphs)
        self.assertNotIn("in-graph-keys", graphs)
        self.assertIn('if (event.pointerType === "mouse") closeOwn();', graphs)  # a tap keeps the box open when the finger lifts
        self.assertIn('addEventListener("blur", closeOwn)', graphs)  # and a graph never closes the box of the next one


if __name__ == "__main__":
    unittest.main()
