"""Synthetic tests for the market valuation models and their sources' readers; no personal records, no network. They need only the standard library."""

import copy
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
import tempfile
import unittest

import macro_outlook
import market_valuation
from charts.insight import insight_data
from finance_checks import InputError
from outlook import outlook
from outlook.graphs import with_gauge_graphs
from test_macro_outlook import MODEL
from valuation import rate, sources
from valuation.graphs import points
from valuation.models import by_quarter, from_mean, from_trend, month_end, rating, rises

MONTHS = [f"{year}-{month:02d}" for year in range(1950, 1953) for month in range(1, 13)]


def series():
    """Three made-up years: prices that double, steady profits and consumer prices, and a CAPE that swings between 10 and 30."""
    shiller = [{"month": month, "price": 100.0 * 2 ** (index / 35), "earnings": 5.0 if index < 33 else None, "cpi": 10.0, "yield": 4.0,
                "cape": 10.0 if index % 2 else 30.0} for index, month in enumerate(MONTHS)]
    quarters = [f"{year}-Q{quarter}" for year in range(1950, 1953) for quarter in range(1, 5)][:11]  # the Fed's figures end one quarter early
    return {
        "fetched_on": "1952-12-20",
        "shiller": {"source": "https://example.com/shiller", "rows": [{"month": "1949-12", "price": 1.0, "earnings": 1.0, "cpi": 10.0, "yield": 4.0, "cape": 99.0}] + shiller},
        "equities": {"source": "https://example.com/z1", "rows": [{"quarter": quarter, "equities": 400.0 + 40 * (index % 2), "gdp": 100.0} for index, quarter in enumerate(quarters)]},
        "treasury": {"source": "https://example.com/yields", "rows": [{"day": "1952-06-02", "three_months": 3.0, "ten_years": 4.0},
                                                                    {"day": "1952-12-19", "three_months": 3.5, "ten_years": 4.5}]},
        "unemployment": {"source": "https://example.com/jobs", "rows": [{"month": month, "rate": 4.0} for month in MONTHS[-18:]]},
        "vix": {"source": "https://example.com/vix", "rows": [{"month": month, "close": 10.0 if index % 2 else 30.0} for index, month in enumerate(MONTHS[:-1])],
                "latest": {"day": "1952-12-19", "close": 20.0}},
    }


def with_fund(newest_day="1952-12-19", days=20):
    """The series with a fund at 10.00 on each day of November 1952, and at 11.00 on its newest day."""
    found = series()
    found["daily"] = {"source": "https://example.com/fund", "fund": "a made-up fund",
                      "rows": [{"day": f"1952-11-{day:02d}", "close": 10.0} for day in range(1, days + 1)] + [{"day": newest_day, "close": 11.0}]}
    return found


def with_currency():
    """The series with a euro worth 1.00, 1.20 and 1.10 dollars in 1950, 1951 and 1952, 1.00 on its newest day, and a
    purchasing-power parity of 1.25 dollars (0.80 euros per dollar) in each of those years."""
    found = series()
    found["currency"] = {"source": "https://example.com/rates", "ppp_source": "https://example.com/ppp",
                         "months": [{"month": month, "rate": {"1950": 1.0, "1951": 1.2, "1952": 1.1}[month[:4]]} for month in MONTHS],
                         "latest": {"day": "1952-12-19", "rate": 1.0}, "ppp": [{"year": year, "euros_per_dollar": 0.8} for year in ("1950", "1951", "1952")]}
    return found


def gauges(result):
    return {gauge["id"]: gauge for group in result["groups"] for gauge in group["gauges"]}


class DistanceTests(unittest.TestCase):
    def test_distance_from_the_mean_is_in_standard_deviations(self):
        distances, mean, spread = from_mean([1.0, 2.0, 3.0, 4.0, 5.0])
        self.assertEqual((round(distances[0], 4), round(distances[-1], 4), mean, round(spread, 4)), (-1.4142, 1.4142, 3.0, 1.4142))

    def test_distance_from_a_trend_ignores_steady_growth(self):
        distances, trend, spread = from_trend([0.0, 2.0, 2.0, 4.0, 4.0, 6.0, 6.0, 8.0, 8.0, 11.0])
        self.assertGreater(distances[-1], 1.0)
        self.assertLess(trend[-1], 11.0)
        self.assertEqual((len(distances), len(trend)), (10, 10), "one for each value, for the graph")
        self.assertAlmostEqual(distances[-1] * spread, 11.0 - trend[-1])
        self.assertRaises(InputError, from_trend, [1.0, 2.0, 3.0])
        self.assertRaises(InputError, from_mean, [2.0, 2.0])

    def test_the_bands_name_each_distance(self):
        self.assertEqual([rating(value) for value in (2.5, 1.5, 0.0, -1.0, -1.5, -2.5)],
                         ["strongly overvalued", "overvalued", "fairly valued", "undervalued", "undervalued", "strongly undervalued"])

    def test_a_running_month_counts_from_its_first_day(self):
        self.assertEqual(month_end("1952-11", date(1952, 12, 20)), date(1952, 11, 30))
        self.assertEqual(month_end("1952-12", date(1952, 12, 20)), date(1952, 12, 1))


    def test_the_feds_yearly_rows_before_its_quarterly_ones_do_not_count(self):
        rows = [{"quarter": quarter} for quarter in ("1949-Q4", "1950-Q4", "1951-Q4", "1952-Q1", "1952-Q2")]
        self.assertEqual([row["quarter"] for row in by_quarter(rows)], ["1951-Q4", "1952-Q1", "1952-Q2"])
        self.assertEqual(by_quarter(rows[2:]), rows[2:])

    def test_the_sahm_rules_figure_for_each_month(self):
        found = rises([4.0] * 15 + [4.6, 4.6, 4.6])
        self.assertEqual([round(rise, 2) for rise in found], [0.0, 0.2, 0.4, 0.6])


class GraphTests(unittest.TestCase):
    """Each model's figure over the last years, with its normal."""

    def setUp(self):
        self.result = rate(with_fund(), "1952-12-20")
        self.gauges = gauges(self.result)

    def lines(self, name):
        return {line["label"]: line["points"] for line in self.gauges[name]["graph"]["series"]}

    def test_the_newest_point_is_what_the_model_shows(self):
        number = lambda text: float(text.split("%")[0].split()[0].replace(",", ""))
        for name in ("cape", "yield_gap", "vix", "mean_reversion", "buffett"):
            [points], places = self.lines(name).values(), self.gauges[name]["graph"]["places"]
            self.assertEqual((points[-1][0], f"{points[-1][1]:.{places}f}"), ("1952-12-19", f"{number(self.gauges[name]['shown']):.{places}f}"), name)

    def test_the_newest_points_zone_is_the_models_word(self):
        """The page colors the line by the last threshold it is past, so that must say what the tag says."""
        checked = [*self.result["groups"][0]["gauges"], *rate(with_currency(), "1952-12-20")["groups"][-1]["gauges"], {**self.result["overall"]}, self.gauges["vix"]]
        for gauge in checked:
            [line], levels = gauge["graph"]["series"], gauge["graph"]["levels"]
            value = line["points"][-1][1]
            past = [level["word"] for level in levels if level.get("side") and (value >= level["value"] if level["side"] == "above" else value < level["value"])]
            self.assertEqual(past[-1] if past else None, gauge["rating"] if gauge["rating"] not in ("fairly valued", "neutral") else None, gauge.get("id"))

    def test_the_normal_and_the_words_are_lines_with_a_tone_each(self):
        words = lambda name: [(level.get("word"), level.get("tone"), level.get("side")) for level in self.gauges[name]["graph"]["levels"]]
        self.assertEqual(words("cape"), [(None, None, None), ("overvalued", "overvalued", "above"), ("strongly overvalued", "strongly overvalued", "above"),
                                         ("undervalued", "undervalued", "below"), ("strongly undervalued", "strongly undervalued", "below")])
        self.assertEqual([side for _, _, side in words("yield_gap")], [None, "below", "below", "above", "above"], "a low gap is dear")
        self.assertEqual(words("vix")[1:], [("fearful", "raised", "above"), ("complacent", "raised", "below")])
        self.assertEqual([level.get("rare", False) for level in self.gauges["cape"]["graph"]["levels"]], [False, False, False, True, True])

    def test_only_the_graphs_with_a_trend_have_a_percent_scale_over_many_years(self):
        self.assertEqual({name for name in ("cape", "mean_reversion", "buffett", "yield_gap", "vix") if "percent_from" in self.gauges[name]["graph"]}, {"mean_reversion", "buffett"})

    def test_a_trends_lines_are_curves(self):
        levels = self.gauges["mean_reversion"]["graph"]["levels"]
        periods = [period for period, _ in self.lines("mean_reversion")["S&P 500"]]
        for level in levels:
            self.assertEqual(([period for period, _ in level["points"]], level["points"][-1][1]), (periods, level["value"]))
        self.assertEqual(levels[0]["label"], f"trend {self.gauges['mean_reversion']['normal']} today")
        self.assertAlmostEqual(levels[2]["value"] / levels[1]["value"], levels[1]["value"] / levels[0]["value"], places=3)

    def test_the_average_goes_by_quarter_and_ends_with_todays(self):
        graph = self.result["overall"]["graph"]
        points = graph["series"][0]["points"]
        self.assertEqual([period for period, _ in points], ["1950-12", "1951-03", "1951-06", "1951-09", "1951-12", "1952-03", "1952-06", "1952-09", "1952-12-19"])
        self.assertEqual(f"{points[-1][1]:.2f}", self.result["overall"]["deviation"])
        self.assertIn("not what the models would have said back then", graph["note"])

    def test_every_year_is_kept_and_the_later_figure_of_a_period_wins(self):
        found = points(["1950-01", "1968-12", "1969-01", "1980-06", "1980-06"], [1, 2, 3, 9, 4], 0)
        self.assertEqual(found, [["1950-01", 1], ["1968-12", 2], ["1969-01", 3], ["1980-06", 4]])

    def test_years_before_the_normals_show_on_the_graph_but_do_not_move_the_normal(self):
        for name, value in (("cape", 99.0), ("yield_gap", 96.0)):
            [points] = self.lines(name).values()
            self.assertEqual(points[:1], [["1949-12", value]])
            self.assertIn("since 1950", self.gauges[name]["graph"]["note"])
        self.assertEqual(self.lines("mean_reversion")["S&P 500"][0][0], "1950-01")  # its trend starts there

    def test_the_dollars_graph_goes_by_month(self):
        [gauge] = rate(with_currency(), "1952-12-20")["groups"][-1]["gauges"]
        found = gauge["graph"]["series"][0]["points"]
        self.assertEqual((len(found), found[0], found[-1]), (37, ["1950-01", 25], ["1952-12-19", 25]))
        self.assertNotIn("past", gauge)

    def test_the_recession_signals_take_fetched_graphs(self):
        valuation, fetched = rate(series(), "1952-12-20"), {"graphs": {"yield_curve": {"title": "Curve"}, "us_sahm": {"title": "Rise"}}}
        found = gauges(with_gauge_graphs(valuation, fetched))
        self.assertEqual((found["yield_curve"]["graph"], found["sahm"]["graph"]), ({"title": "Curve"}, {"title": "Rise"}))
        self.assertEqual(with_gauge_graphs(valuation, None), valuation)


class RateTests(unittest.TestCase):
    def setUp(self):
        self.result = rate(series(), "1952-12-20")
        self.gauges = gauges(self.result)

    def test_every_model_has_a_value_a_normal_a_rating_a_date_and_a_source(self):
        self.assertEqual(list(self.gauges), ["cape", "mean_reversion", "buffett", "yield_gap", "yield_curve", "sahm", "vix"])
        for gauge in self.gauges.values():
            self.assertTrue(all(gauge[key] for key in ("label", "shown", "normal", "rating", "how", "as_of", "source", "updated")), gauge)

    def test_each_price_model_has_the_plain_number_behind_what_it_shows(self):
        found = self.gauges
        self.assertEqual(found["cape"]["value"], found["cape"]["shown"])
        self.assertEqual(f"{int(found['mean_reversion']['value']):,}", found["mean_reversion"]["shown"])
        self.assertEqual(f"{found['buffett']['value']}% of GDP", found["buffett"]["shown"])
        self.assertEqual(f"{float(found['yield_gap']['value']):+.2f} points", found["yield_gap"]["shown"])

    def test_the_normals_start_in_1950(self):
        self.assertEqual((self.gauges["cape"]["shown"], self.gauges["cape"]["normal"], self.gauges["cape"]["deviation"]), ("10.0", "20.0", "-1.00"))

    def test_steady_growth_sits_on_its_trend(self):
        self.assertLess(abs(float(self.gauges["mean_reversion"]["deviation"])), 2.0)
        self.assertEqual(self.gauges["mean_reversion"]["shown"], "200")

    def test_a_low_gap_over_bonds_counts_as_expensive(self):
        gauge = self.gauges["yield_gap"]
        self.assertEqual(gauge["shown"], "-2.00 points")  # 5 of profit on a price of 200 is 2.5%, minus the newest Treasury yield of 4.5%
        self.assertGreater(float(gauge["deviation"]), 0)
        self.assertIn("1952-09", gauge["note"])

    def test_the_last_quarter_is_moved_to_the_newest_month_and_marked_as_an_estimate(self):
        gauge = self.gauges["buffett"]
        self.assertTrue(gauge["estimate"])
        self.assertIn("1952 Q3", gauge["note"])
        self.assertEqual(gauge["as_of"], "1952-12-01")
        late = series()
        late["shiller"]["rows"] = late["shiller"]["rows"][:-3]  # the monthly prices end with the Fed's quarter
        gauge = gauges(rate(late, "1952-12-20"))["buffett"]
        self.assertEqual((gauge["shown"], gauge["as_of"], gauge["updated"], gauge.get("estimate")), ("100% of GDP", "1952-09-30", "quarterly", None))

    def test_the_dollar_is_dear_when_a_euro_buys_less_than_at_parity(self):
        result = rate(with_currency(), "1952-12-20")
        group = result["groups"][-1]
        self.assertEqual((group["id"], [gauge["id"] for gauge in group["gauges"]]), ("currency", ["dollar"]))
        dollar = group["gauges"][0]
        # 1.25 against 1.00, 1.20, 1.10 and today's 1.00: +25%, +4.2%, +13.6% and +25%, so the normal is +17%.
        self.assertEqual((dollar["shown"], dollar["normal"], dollar["as_of"], dollar["stale"]), ("+25%", "+17%", "1952-12-19", False))
        self.assertGreater(float(dollar["deviation"]), 0)
        self.assertEqual(dollar["also"]["url"], "https://example.com/ppp")
        self.assertIn("at purchasing-power parity it would buy 1.250", dollar["note"])
        self.assertEqual(result["overall"], rate(series(), "1952-12-20")["overall"])  # it is no price model of US stocks

    def test_an_old_parity_figure_is_marked_stale(self):
        self.assertTrue(gauges(rate(with_currency(), "1955-12-20"))["dollar"]["stale"])

    def test_a_missing_or_failed_currency_leaves_the_gauge_out_and_says_why(self):
        self.assertNotIn("dollar", self.gauges)
        failed = with_currency()
        failed["currency"] = {"source": "https://example.com/rates", "failed": "TimeoutError()"}
        result = rate(failed, "1952-12-20")
        self.assertNotIn("dollar", gauges(result))
        self.assertEqual(result["left_out"][0], {"label": "The dollar against its purchasing-power value", "why": "Left out this time: not fetched: TimeoutError()"})

    def test_the_average_covers_the_price_models_only(self):
        prices = [float(self.gauges[name]["deviation"]) for name in ("cape", "mean_reversion", "buffett", "yield_gap")]
        self.assertEqual(self.result["overall"]["deviation"], f"{sum(prices) / 4:.2f}")
        self.assertEqual(self.result["overall"]["models"], 4)

    def test_a_curve_that_was_inverted_within_a_year_still_counts(self):
        self.assertEqual(self.gauges["yield_curve"]["level"], "normal")
        was, now = series(), series()
        was["treasury"]["rows"][0].update(three_months=5.0)
        now["treasury"]["rows"][1].update(three_months=5.0)
        self.assertEqual(gauges(rate(was, "1952-12-20"))["yield_curve"]["level"], "raised")
        self.assertEqual(gauges(rate(now, "1952-12-20"))["yield_curve"]["rating"], "high recession risk")

    def test_the_sahm_rule_fires_at_half_a_point(self):
        self.assertEqual((self.gauges["sahm"]["shown"], self.gauges["sahm"]["level"]), ("+0.00 points", "normal"))
        rising = series()
        for row, rate_now in zip(rising["unemployment"]["rows"][-3:], (4.3, 4.6, 4.9)):
            row["rate"] = rate_now
        self.assertEqual(gauges(rate(rising, "1952-12-20"))["sahm"]["rating"], "high recession risk")  # the average of 4.6 is 0.6 above the low of 4.0

    def test_an_old_figure_is_marked_stale(self):
        self.assertFalse(any(gauge["stale"] for gauge in self.gauges.values()))
        later = gauges(rate(series(), "1953-03-01"))
        self.assertTrue(all(later[name]["stale"] for name in ("cape", "yield_curve", "sahm", "vix")))
        self.assertEqual(later["vix"]["age_days"], 72)

    def test_a_fund_brings_the_price_models_to_its_newest_day(self):
        november = 100.0 * 2 ** (34 / 35)  # the index's average of November, when the fund stood at 10.00
        found = gauges(rate(with_fund(), "1952-12-20"))
        for name in ("cape", "mean_reversion", "buffett", "yield_gap"):
            self.assertEqual((found[name]["as_of"], found[name]["updated"], found[name]["estimate"], found[name]["age_days"]), ("1952-12-19", "daily", True, 1), name)
            self.assertIn("a made-up fund", found[name]["note"])
        self.assertEqual(found["mean_reversion"]["shown"], f"{november * 1.1:,.0f}")
        self.assertEqual(found["cape"]["shown"], f"{10.0 * november * 1.1 / 200:.1f}")  # Shiller's CAPE of December, moved with the price
        self.assertIn("1952-12-19", found["buffett"]["note"])
        self.assertIn("1952-09", found["yield_gap"]["note"])
        self.assertEqual(found["sahm"], self.gauges["sahm"])

    def test_a_fund_starts_a_month_that_shiller_does_not_have_yet(self):
        early = with_fund()
        early["shiller"]["rows"] = early["shiller"]["rows"][:-1]  # Shiller's file ends with November
        found = gauges(rate(early, "1952-12-20"))
        self.assertEqual((found["mean_reversion"]["as_of"], found["mean_reversion"]["shown"]), ("1952-12-19", f"{100.0 * 2 ** (34 / 35) * 1.1:,.0f}"))
        self.assertIn("1952-11", found["mean_reversion"]["note"])

    def test_a_fund_without_the_last_full_month_changes_nothing(self):
        for found in (with_fund(days=10), with_fund(newest_day="1953-02-02"), {**series(), "daily": {"rows": [], "failed": "no answer"}}):
            self.assertEqual(rate(found, "1952-12-20")["groups"], self.result["groups"])

    def test_series_that_lack_a_part_are_refused(self):
        broken = series()
        del broken["vix"]
        self.assertRaises(InputError, rate, broken, "1952-12-20")


class ReaderTests(unittest.TestCase):
    def test_shiller_rows_keep_months_and_leave_gaps_empty(self):
        cells = [["Date", "P"], [1950.01, 16.88, 1.15, 2.34, 23.5, 1950.04, 2.32, "", "", "", "", "", "NA"],
                 [1950.1, 19.87, 1.41, "", 24.6, 1950.79, 2.43, "", "", "", "", "", 11.9]]
        self.assertEqual(sources.shiller_rows(cells), [
            {"month": "1950-01", "price": 16.88, "earnings": 2.34, "cpi": 23.5, "yield": 2.32, "cape": None},
            {"month": "1950-10", "price": 19.87, "earnings": None, "cpi": 24.6, "yield": 2.43, "cape": 11.9}])

    def test_equities_add_both_kinds_of_company_and_skip_quarters_without_output(self):
        levels = [{"date": "1945:Q4", "LM103164105.Q": "100", "FL793164105.Q": "20"}, {"date": "1950:Q1", "LM103164105.Q": "300", "FL793164105.Q": "50"}]
        flows = [{"date": "1945:Q4", "FU086902005.Q": "ND"}, {"date": "1950:Q1", "FU086902005.Q": "70"}]
        self.assertEqual(sources.equities_rows(levels, flows), [{"quarter": "1950-Q1", "equities": 350.0, "gdp": 70.0}])

    def test_treasury_rows_are_sorted_by_day(self):
        text = 'Date,"3 Mo","10 Yr"\n12/18/2030,4.42,4.98\n01/02/2030,4.10,\n12/17/2030,4.40,4.99\n'
        self.assertEqual(sources.treasury_rows([text]), [{"day": "2030-12-17", "three_months": 4.4, "ten_years": 4.99},
                                                         {"day": "2030-12-18", "three_months": 4.42, "ten_years": 4.98}])

    def test_unemployment_skips_a_month_that_was_not_published(self):
        answer = {"Results": {"series": [{"data": [{"year": "2030", "period": "M11", "value": "4.0"}, {"year": "2030", "period": "M10", "value": "-"},
                                                    {"year": "2030", "period": "M09", "value": "4.2"}, {"year": "2030", "period": "M13", "value": "4.1"}]}]}}
        self.assertEqual(sources.unemployment_rows(answer), [{"month": "2030-09", "rate": 4.2}, {"month": "2030-11", "rate": 4.0}])

    def test_fund_rows_skip_the_weekend(self):
        answer = {"series": [{"date": "2030-12-13", "value": {"raw": 7.5}}, {"date": "2030-12-14", "value": {"raw": 7.5}}, {"date": "2030-12-16", "value": {"raw": 7.75}}]}
        self.assertEqual(sources.fund_rows(answer), [{"day": "2030-12-13", "close": 7.5}, {"day": "2030-12-16", "close": 7.75}])

    def test_ecb_rows_are_sorted_and_skip_a_day_without_a_rate(self):
        text = "KEY,FREQ,TIME_PERIOD,OBS_VALUE\nEXR.D,D,2030-12-18,1.0704\nEXR.D,D,2030-12-16,1.0711\nEXR.D,D,2030-12-17,\n"
        self.assertEqual(sources.ecb_rows(text), [("2030-12-16", 1.0711), ("2030-12-18", 1.0704)])

    def test_ppp_rows_are_oldest_first_and_skip_empty_years(self):
        answer = [{"page": 1}, [{"date": "2030", "value": None}, {"date": "2029", "value": 0.71}, {"date": "2028", "value": 0.70}]]
        self.assertEqual(sources.ppp_rows(answer), [{"year": "2028", "euros_per_dollar": 0.70}, {"year": "2029", "euros_per_dollar": 0.71}])

    def test_vix_keeps_each_month_end_and_the_newest_close(self):
        text = "DATE,OPEN,HIGH,LOW,CLOSE\n11/27/2030,1,1,1,15.5\n11/29/2030,1,1,1,16.5\n12/17/2030,1,1,1,20.4\n12/18/2030,1,1,1,17.4\n"
        self.assertEqual(sources.vix_rows(text), ([{"month": "2030-11", "close": 16.5}], {"day": "2030-12-18", "close": 17.4}))


class CommandLineTests(unittest.TestCase):
    def run_in(self, main, arguments):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(arguments)
        return code, out.getvalue(), err.getvalue()

    def test_rate_writes_a_result_that_an_outlook_carries_to_the_page(self):
        with tempfile.TemporaryDirectory() as folder:
            files = {name: Path(folder) / f"{name}.json" for name in ("series", "valuation", "model", "outlook")}
            files["series"].write_text(json.dumps(series()), encoding="utf-8")
            files["model"].write_text(json.dumps(MODEL), encoding="utf-8")
            code, _, _ = self.run_in(market_valuation.main, ["rate", str(files["series"]), "--as-of", "1952-12-20", "--output", str(files["valuation"])])
            self.assertEqual(code, 0)
            code, _, _ = self.run_in(macro_outlook.main, [str(files["model"]), "--valuation", str(files["valuation"]), "--output", str(files["outlook"])])
            self.assertEqual(code, 0)
            result = json.loads(files["outlook"].read_text(encoding="utf-8"))
        self.assertEqual(result["valuation"]["overall"]["models"], 4)
        self.assertEqual(insight_data(result)["valuation"], result["valuation"])

    def test_a_yardstick_of_the_ranking_takes_the_cape_that_the_valuation_shows(self):
        model, valuation = copy.deepcopy(MODEL), rate(with_fund(), "1952-12-20")
        model["assets"][0]["price"] = {"measure": "Price against 10 years of profits", "from_valuation": "cape", "cheap_below": "15", "expensive_above": "25"}
        price = outlook(model, None, valuation)["assets"][0]["price"]
        self.assertEqual(gauges(valuation)["cape"]["shown"], "10.8")  # the card's figure, which the fund's newest day moved
        self.assertEqual((price["value"], price["as_of"], price["source"]), ("10.8", "1952-12-19", "https://example.com/shiller"))
        self.assertEqual((price["estimate"], price["label"]), (True, "cheap"))  # below the yardstick's own line of 15

    def test_an_outlook_without_a_valuation_has_none(self):
        self.assertNotIn("valuation", outlook(copy.deepcopy(MODEL)))
        self.assertIsNone(insight_data(outlook(copy.deepcopy(MODEL)))["valuation"])
        self.assertRaises(InputError, outlook, copy.deepcopy(MODEL), None, {"overall": {}})

    def test_a_broken_series_file_fails_with_a_message(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "series.json"
            path.write_text("{}", encoding="utf-8")
            code, out, err = self.run_in(market_valuation.main, ["rate", str(path)])
        self.assertEqual((code, out), (2, ""))
        self.assertEqual(json.loads(err)["status"], "failed")


class ViewTests(unittest.TestCase):
    def test_the_view_shows_the_valuation_only_when_there_is_one(self):
        view = (Path(__file__).parent / "charts" / "insight_view.html").read_text(encoding="utf-8")
        self.assertIn('id="in-valuation-card" hidden', view)
        self.assertIn("if (insight.valuation) drawValuation(insight.valuation);", view)
        self.assertIn("gauge.stale", view)
        self.assertIn("price.from_valuation ?", view)


if __name__ == "__main__":
    unittest.main()
