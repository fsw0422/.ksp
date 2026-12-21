"""Synthetic tests for the watch script: made-up pages, prices and calendars; nothing is fetched."""

import copy
import io
import json
from contextlib import redirect_stdout
from datetime import date
from pathlib import Path
import tempfile
import unittest

from outlook import outlook
from test_macro_outlook import MODEL, SOURCE, SPREAD
from watch import fetch as fetching
from watch import releases, series
from watch.apply import apply, wanted
import watch_lines as cli

FRENCH_PAGE = """<table><tbody>
<tr> <td class="Strong"></td> <td><span >04/03/2030</span></td> <td><span >05/03/2030</span></td> <td><span >06/03/2030</span></td> </tr>
<tr> <td><span >TEC1</span></td> <td>2,1000</td> <td>2,1100</td> <td>2,1200</td> </tr>
<tr> <td><span >TEC10</span></td> <td class="TabCenter">3,5000</td> <td class="TabCenter"></td> <td class="TabCenter">3,6500</td> </tr>
<tr> <td><span >TEC15</span></td> <td>3,9000</td> <td>3,9100</td> <td>3,9200</td> </tr>
</tbody></table> <table><tr><td>TEC 10 +0,25%</td></tr></table>"""
GERMAN_CSV = "Term structure,daily\nunit,Prozent\n2030-03-04,2.50,\n2030-03-05,2.52,\n2030-03-06,.,\n"
FOMC_PAGE = """<h4><a id="1">2030 FOMC Meetings</a></h4>
<div class="fomc-meeting__month col"><strong>January</strong></div> <div class="fomc-meeting__date col">29-30</div>
<div class="fomc-meeting__month col"><strong>Apr/May</strong></div> <div class="fomc-meeting__date col">30-1*</div>
<div class="fomc-meeting__month col"><strong>June</strong></div> <div class="fomc-meeting__date col">3 (unscheduled)</div>
<h4><a id="2">2031 FOMC Meetings</a></h4>
<div class="fomc-meeting__month col"><strong>January</strong></div> <div class="fomc-meeting__date col">28-29</div>"""
ECB_PAGE = """<dt> 06/03/2030 </dt> <dd> Governing Council of the ECB: monetary policy meeting in Frankfurt (Day 1)<br> </dd>
<dt> 07/03/2030 </dt> <dd> Governing Council of the ECB: monetary policy meeting in Frankfurt (Day 2), followed by press conference<br> </dd>
<dt> 20/03/2030 </dt> <dd> Governing Council of the ECB: non-monetary policy meeting (virtual)<br> </dd>"""
CALENDAR = "\r\n".join(["BEGIN:VCALENDAR",
                        "BEGIN:VEVENT", "DTSTART;VALUE=DATE:20300301", "SUMMARY:Flash estimate inflation euro area", "X-CATEGORY:Data release\\,Euro indicators release", "END:VEVENT",
                        "BEGIN:VEVENT", "DTSTART;VALUE=DATE:20300402", "SUMMARY:Flash estimate inflation euro area", "X-CATEGORY:Data release", "END:VEVENT",
                        "BEGIN:VEVENT", "DTSTART;VALUE=DATE:20300305", "SUMMARY:Unemployment", "X-CATEGORY:Statistics Explained", "END:VEVENT",
                        "BEGIN:VEVENT", "DTSTART;VALUE=DATE:20300318", "SUMMARY:Inflation (HICP)", "X-CATEGORY:Euro indicators release", "END:VEVENT",
                        "BEGIN:VEVENT", "DTSTART;VALUE=DATE:20300307", "SUMMARY:GDP main aggregates and employment", "X-CATEGORY:Euro indicators release", "END:VEVENT",
                        "BEGIN:VEVENT", "DTSTART;VALUE=DATE:20300308", "SUMMARY:Building permits", "X-CATEGORY:Data release", "END:VEVENT"])

GOLD_PAGE = """<span class="wgc-field wgc-field-publication-date">

      <time datetime="2030-03-05T12:00:00Z" class="datetime">5 March, 2030</time>"""
GOLD_REPORTS = "".join(f"""<article class="m-publication-card"> <a href="/goldhub/research/gold-demand-trends/gold-demand-trends-{name}"> <h3> A report </h3>
<p>Buying rose 5% in 2 May countries.</p> <time class="plain">{day}</time> </a> </article>""" for name, day in (
    ("india-focus-q4-2029", "20 February, 2030"), ("full-year-2029", "31 January, 2030"), ("q3-2029", "1 November, 2029")))


def prices(*closes, start=date(2030, 3, 1)):
    """One close for each weekday from a Friday on, as justETF sends them, weekends repeated."""
    points, day = [], start.toordinal()
    for close in closes:
        while date.fromordinal(day).weekday() > 4:
            points.append({"date": date.fromordinal(day).isoformat(), "value": {"raw": points[-1]["value"]["raw"]}})
            day += 1
        points.append({"date": date.fromordinal(day).isoformat(), "value": {"raw": close}})
        day += 1
    return {"series": points}


class SeriesTests(unittest.TestCase):
    def test_a_fund_is_measured_against_its_record_and_against_a_week_before(self):
        closes = series.closes(prices(100, 110, 99, 88, 77, 110, 121))
        self.assertEqual([day for day, _ in closes][:3], ["2030-03-01", "2030-03-04", "2030-03-05"])  # the weekend's repeats are left out
        self.assertEqual([row["value"] for row in series.from_record(closes)], ["0.0", "0.0", "-10.0", "-20.0", "-30.0", "0.0", "0.0"])
        self.assertEqual(series.over_a_week(closes), [{"date": "2030-03-08", "value": "10.0"}, {"date": "2030-03-11", "value": "10.0"}])

    def test_the_spread_is_frances_yield_above_germanys_on_days_both_have(self):
        french, german = series.french_yields(FRENCH_PAGE), series.german_yields(GERMAN_CSV)
        self.assertEqual((french, german), ({"2030-03-04": 3.5, "2030-03-06": 3.65}, {"2030-03-04": 2.5, "2030-03-05": 2.52}))
        self.assertEqual(series.spread(french, german), [{"date": "2030-03-04", "value": "100"}])
        self.assertEqual(series.french_yields("<p>The page moved.</p>"), {})

    def test_vix_closes_are_read_by_day(self):
        self.assertEqual(series.vix_closes("DATE,OPEN,HIGH,LOW,CLOSE\n03/01/2030,20,22,19,21.5\n03/04/2030,21,36,21,35.25\n"),
                         [{"date": "2030-03-01", "value": "21.50"}, {"date": "2030-03-04", "value": "35.25"}])

    def test_eurostat_and_bls_answers_become_readings_by_month_and_quarter(self):
        answer = {"dimension": {"time": {"category": {"index": {"2030-02": 1, "2030-01": 0, "2030-03": 2}}}}, "value": {"0": 2.1, "1": 2.4}}
        self.assertEqual(series.eurostat_rates(answer), [{"date": "2030-01", "value": "2.1"}, {"date": "2030-02", "value": "2.4"}])
        found = series.bls_series({"Results": {"series": [
            {"seriesID": "PRICES", "data": [{"year": "2030", "period": "M02", "value": "309.0"}, {"year": "2030", "period": "M13", "value": "305"},
                                            {"year": "2029", "period": "M02", "value": "300.0"}, {"year": "2030", "period": "M01", "value": "-"}]},
            {"seriesID": "OUTPUT", "data": [{"year": "2030", "period": "Q01", "value": "2.6"}, {"year": "2029", "period": "Q04", "value": "2.4"}]}]}})
        self.assertEqual(found, {"PRICES": {"2029-02": 300.0, "2030-02": 309.0}, "OUTPUT": {"2029-Q4": 2.4, "2030-Q1": 2.6}})
        self.assertEqual(series.as_rows(series.over_a_year(found["PRICES"])), [{"date": "2030-02", "value": "3.0"}])
        self.assertEqual(series.as_rows(found["OUTPUT"]), [{"date": "2029-Q4", "value": "2.4"}, {"date": "2030-Q1", "value": "2.6"}])


class ReleaseTests(unittest.TestCase):
    def test_a_fed_meeting_counts_on_its_last_day(self):
        self.assertEqual(releases.fomc_days(FOMC_PAGE), ["2030-01-30", "2030-05-01", "2031-01-29"])

    def test_an_ecb_decision_is_the_second_day_of_a_monetary_meeting(self):
        self.assertEqual(releases.ecb_days(ECB_PAGE), ["2030-03-07"])

    def test_eurostats_calendar_gives_each_releases_days(self):
        self.assertEqual(releases.eurostat_days(CALENDAR), {"eurostat_inflation": ["2030-03-01", "2030-03-18", "2030-04-02"],
                                                           "eurostat_unemployment": [], "eurostat_gdp": ["2030-03-07"]})

    def test_the_gold_councils_releases_go_by_the_dates_on_its_pages(self):
        self.assertEqual(releases.gold_reserve_days(GOLD_PAGE), ["2030-03-05"])
        self.assertEqual(releases.gold_demand_days(GOLD_REPORTS), ["2029-11-01", "2030-01-31"])  # the report on one country is left out
        self.assertEqual((releases.gold_reserve_days("<p>Moved.</p>"), releases.gold_demand_days("<p>Moved.</p>")), ([], []))

    def test_a_companys_filings_go_by_the_day_and_the_form(self):
        company = {"filings": {"recent": {"form": ["13F-HR", "10-Q", "13F-HR/A", "13F-HR"], "filingDate": ["2030-02-14", "2030-02-04", "2030-01-10", "2029-11-14"]}}}
        self.assertEqual((releases.filing_days(company, ("13F-HR",)), releases.filing_days(company, ("10-Q", "10-K"))), (["2029-11-14", "2030-02-14"], ["2030-02-04"]))

    def test_the_newest_release_and_the_next_one(self):
        days = ["2030-03-01", "2030-04-02"]
        self.assertEqual((releases.around(days, date(2030, 3, 1)), releases.around(days, date(2030, 2, 1)), releases.around(days, date(2030, 5, 1))),
                         (("2030-03-01", "2030-04-02"), (None, "2030-03-01"), ("2030-04-02", None)))


def fetched(**changes):
    return {"fetched_on": "2030-03-11", "failed": {}, **changes,
            "series": {"spread": {"source": SOURCE, "what": "The spread, measured", "unit": "points",
                                  "rows": [{"date": f"2030-03-{day:02d}", "value": value} for day, value in ((6, "150"), (7, "190"), (8, "205"), (11, "210"), (12, "90"))]},
                       **changes.get("series", {})}}


def watching():
    found = {**copy.deepcopy(MODEL), "as_of": "2030-03-11"}
    found["events"] = [copy.deepcopy(SPREAD), {**copy.deepcopy(MODEL["events"][0]), "checked_on": "2030-03-04"},
                       {**copy.deepcopy(SPREAD), "id": "old_line", "retired": {"on": "2030-03-04", "reason": "Merged."}}]
    found["alarms"] = [{"id": "vix_high", "label": "The VIX closes above 35", "checks": [{"series": "vix", "above": "35"}]}]
    found["facts"] = [{**MODEL["facts"][0], "release": "inflation_flash", "release_taken": "2030-03-01"},
                      {**MODEL["facts"][0], "label": "Rate", "release": "council", "next_release": "2030-03-07", "release_taken": "2030-01-30"},
                      {**MODEL["facts"][0], "label": "Jobs", "release": "jobs", "release_taken": "2030-01"}, MODEL["facts"][0]]
    return found


class ApplyTests(unittest.TestCase):
    def test_it_names_the_series_and_releases_to_fetch(self):
        self.assertEqual(wanted(watching()), ["council", "inflation_flash", "jobs", "spread", "vix"])

    def test_a_line_gets_its_newest_readings_up_to_the_day_of_the_check(self):
        model, report = apply(watching(), fetched())
        check = model["events"][0]["checks"][0]
        self.assertEqual(([row["value"] for row in check["recent"]], check["source"], check["what"], model["events"][0]["checked_on"]),
                         (["190", "205", "210"], SOURCE, "The spread", "2030-03-11"))
        self.assertEqual((report["lines_read"], report["lines_not_read"], report["alarms_not_read"]), (["spread_wide"], [], ["vix_high"]))
        self.assertTrue(outlook(model)["events"][0]["happened"])

    def test_a_month_or_a_quarter_counts_once_it_has_begun(self):
        rows = lambda *periods: fetched(series={"spread": {"what": "The spread", "unit": "points", "source": SOURCE,
                                                           "rows": [{"date": period, "value": "1"} for period in periods]}})
        read = lambda found: [row["date"] for row in apply(watching(), found)[0]["events"][0]["checks"][0]["recent"]]
        self.assertEqual(read(rows("2029-Q4", "2030-Q1", "2030-Q2")), ["2029-Q4", "2030-Q1"])  # a quarter of this year is no later day
        self.assertEqual(read(rows("2030-02", "2030-03", "2030-04")), ["2030-02", "2030-03"])
        self.assertEqual(read(rows("2030-03-08", "2030-03-11", "2030-03-12")), ["2030-03-08", "2030-03-11"])

    def test_a_line_that_was_not_read_keeps_what_it_had(self):
        model, report = apply(watching(), {"series": {}, "failed": {"spread": "OSError()"}})
        self.assertEqual((model["events"][0]["checks"][0]["recent"], model["events"][0]["checked_on"]), (SPREAD["checks"][0]["recent"], "2030-03-04"))
        self.assertEqual((report["lines_not_read"], report["failed"]), (["spread_wide"], {"spread": "OSError()"}))

    def test_the_search_gets_the_lines_only_news_decides(self):
        self.assertEqual(apply(watching(), fetched())[1]["lines_for_a_search"], [{"id": "strait_closes", "label": "The strait closes"}])

    def test_a_fact_is_looked_up_when_a_newer_release_is_out(self):
        releases_found = {"inflation_flash": {"latest": "2030-03-01", "next": "2030-04-02"}, "council": {"latest": None, "next": "2030-04-18"},
                          "jobs": {"latest": "2030-02", "next": None}}
        model, report = apply(watching(), fetched(releases=releases_found))
        flash, council, jobs, plain = model["facts"]
        self.assertEqual((flash["release_latest"], flash["next_release"]), ("2030-03-01", "2030-04-02"))
        self.assertEqual((council["release_latest"], council["next_release"]), ("2030-03-07", "2030-04-18"))  # the day saved as next has passed
        self.assertEqual((jobs["release_latest"], jobs["next_release"], "release_latest" in plain), ("2030-02", None, False))
        self.assertEqual(report["facts_to_look_up"], [{"label": "Rate", "release": "council", "out_since": "2030-03-07", "has": "2030-01-30"},
                                                      {"label": "Jobs", "release": "jobs", "out_since": "2030-02", "has": "2030-01"}])
        self.assertEqual([fact.get("overdue") for fact in outlook(model)["facts"]], [False, True, True, None])
        self.assertEqual([fact.get("checked_on") for fact in model["facts"]], ["2030-03-11"] * 3 + [None])  # the last one waits for the weekly look-up

    def test_a_fact_whose_calendar_was_not_read_keeps_its_check_day(self):
        found = watching()
        found["facts"][0]["checked_on"] = "2030-03-08"
        self.assertEqual(apply(found, fetched(releases={}))[0]["facts"][0]["checked_on"], "2030-03-08")

    def test_the_weekly_search_is_due_on_mondays_and_after_a_week(self):
        due = lambda as_of, last: apply({**watching(), "as_of": as_of}, fetched(), last)[1]["weekly_search"]
        self.assertEqual(due("2030-03-11", "2030-03-04"), {"due": True, "why": "it is Monday"})
        self.assertEqual(due("2030-03-11", "2030-03-11"), {"due": False, "why": None})  # already done today
        self.assertEqual(due("2030-03-12", "2030-03-11"), {"due": False, "why": None})
        self.assertEqual(due("2030-03-13", "2030-03-05"), {"due": True, "why": "the last search for new lines was 8 days ago"})
        self.assertEqual(due("2030-03-13", None), {"due": True, "why": "no search for new lines is on record"})


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.sources = fetching.SOURCES
        self.addCleanup(lambda: setattr(fetching, "SOURCES", self.sources))

    def test_a_source_that_fails_takes_only_its_own_figures_with_it(self):
        def good(today):
            return {"spread": {"rows": [], "source": SOURCE, "what": "The spread", "unit": "points"}}, {"council": {"latest": None, "next": "2030-04-18"}}

        def bad(today):
            raise OSError("no answer")

        fetching.SOURCES = {good: ("spread", "council", "unasked"), bad: ("vix",)}
        fetching.KNOWN, known = ["spread", "council", "unasked", "vix"], fetching.KNOWN
        self.addCleanup(lambda: setattr(fetching, "KNOWN", known))
        found = fetching.fetch(["spread", "council", "vix", "tides"], date(2030, 3, 11))
        self.assertEqual((list(found["series"]), list(found["releases"]), found["fetched_on"]), (["spread"], ["council"], "2030-03-11"))
        self.assertEqual(found["failed"], {"tides": "No source is known for it", "vix": "OSError('no answer')"})

    def test_a_page_without_a_date_fails_instead_of_looking_like_no_news(self):
        self.addCleanup(lambda read: setattr(fetching, "text", read), fetching.text)
        fetching.text = {fetching.GOLD_RESERVES: GOLD_PAGE, fetching.GOLD_DEMAND: "<p>The page moved.</p>"}.get
        found = fetching.fetch(["wgc_gold_reserves", "wgc_gold_demand"], date(2030, 3, 11))
        self.assertEqual((found["releases"]["wgc_gold_reserves"]["latest"], found["releases"]["wgc_gold_reserves"]["next"]), ("2030-03-05", None))
        self.assertEqual((list(found["releases"]), list(found["failed"])), (["wgc_gold_reserves"], ["wgc_gold_demand"]))
        self.assertIn("No date found", found["failed"]["wgc_gold_demand"])

    def test_every_series_and_release_has_one_source(self):
        names = [name for names in self.sources.values() for name in names]
        self.assertEqual(len(names), len(set(names)))
        self.assertIn("france_spread", names)


class CommandLineTests(unittest.TestCase):
    def test_apply_writes_the_input_and_prints_the_report(self):
        with tempfile.TemporaryDirectory() as folder:
            source, series_file, output = Path(folder, "input.json"), Path(folder, "series.json"), Path(folder, "out.json")
            source.write_text(json.dumps(watching()))
            series_file.write_text(json.dumps(fetched()))
            printed = io.StringIO()
            with redirect_stdout(printed):
                code = cli.main(["apply", str(source), str(series_file), "--last-search", "2030-03-04", "--output", str(output)])
            self.assertEqual((code, json.loads(printed.getvalue())["weekly_search"]["due"]), (0, True))
            self.assertEqual(json.loads(output.read_text())["events"][0]["checked_on"], "2030-03-11")


if __name__ == "__main__":
    unittest.main()
