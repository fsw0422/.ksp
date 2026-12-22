"""Synthetic tests for the Insight view and the two pages that show it; no personal records. They need only the standard library."""

import copy
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

import draw_charts
from charts.insight import AREA_LABELS, BACKGROUND, TONES, bullets, VIEW_PLACEHOLDER, WORLD_MAP, insight_data
from charts.pages import PLACEHOLDER, comparison_page_data, pages_for
from charts.specs import charts_for
from charts.style import HUES
from finance_checks import InputError
from outlook import outlook
from outlook.reading import AREAS
from portfolio.compare import compare
from portfolio_fixtures import deposit, model, trade
from test_chart_pages import embedded
from test_macro_outlook import MODEL
from valuation.models import rating

CHARTS = Path(__file__).parent / "charts"
VIEW_SCRIPT = "window.drawInsight = function"


def comparison():
    prices = [("2024-01-02", "10"), ("2024-01-31", "12"), ("2024-02-29", "20")]
    data = model([deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "FUND", "90", "-900")], prices,
                 {"FUND": {"price": "20", "category": "equities", "tax_class": "equity_fund", "label": "World fund"}})
    data["actual"]["asset_groups"] = {"FUND": "ETFs"}
    return compare(data, None)


class InsightPageTests(unittest.TestCase):
    def setUp(self):
        self.result = outlook(copy.deepcopy(MODEL))

    def test_an_outlook_gets_a_page_of_its_own_and_no_pictures(self):
        self.assertEqual([(page["name"], page["title"]) for page in pages_for(self.result)], [("insight", "Insight")])
        self.assertEqual(charts_for(self.result), [])

    def test_the_page_holds_the_view_and_its_data(self):
        page = pages_for(self.result)[0]["html"]
        self.assertNotIn(PLACEHOLDER, page)
        self.assertNotIn(VIEW_PLACEHOLDER, page)
        self.assertIn(VIEW_SCRIPT, page)
        self.assertEqual(embedded(page), insight_data(self.result))

    def test_every_card_but_the_first_opens_and_closes_with_its_title(self):
        view = (CHARTS / "insight_view.html").read_text(encoding="utf-8")
        cards = re.findall(r'<(section|details) class="card([^"]*)"([^>]*)>\s*(<summary><h2)?', view)
        self.assertEqual([(tag, "in-fold" in names, bool(title)) for tag, names, _, title in cards], [("section", False, False)] + [("details", True, True)] * 5)
        self.assertTrue(all(more.endswith(" open") for _, _, more, _ in cards[1:]))
        self.assertIn("<h2>Ranking</h2>", view)  # the years stand on the buttons at the top, not in the titles
        self.assertRegex(view, r'id="in-ranking-sub"></p>\s*<details class="in-method">\s*<summary class="in-status">How the ranking works')
        self.assertIn('<details class="card in-fold" id="long-run"', (CHARTS / "comparison_page.html").read_text(encoding="utf-8"))

    def test_a_valuation_words_tag_and_line_share_one_color(self):
        words = [rating(value) for value in (2.5, 1.5, 0, -1.5, -2.5)]
        self.assertEqual(len({TONES[word] for word in words}), 5)
        self.assertEqual(insight_data(self.result)["tones"]["overvalued"], HUES["yellow"])
        view = (CHARTS / "insight_view.html").read_text(encoding="utf-8")
        self.assertIn("tone = insight.tones[gauge.level || gauge.rating]", view)
        self.assertIn("rated(gauge.rating, tone)", view)
        self.assertIn("insight.as_of, insight.tones)", view)
        self.assertIn("zone ? tones[zone.tone] : colors[0]", (CHARTS / "insight_graphs.html").read_text(encoding="utf-8"))

    def test_the_rankings_price_tags_are_one_word_in_the_valuations_colors(self):
        for price, value in (("very expensive", "strongly overvalued"), ("expensive", "overvalued"), ("cheap", "undervalued"), ("very cheap", "strongly undervalued")):
            self.assertEqual(TONES[price], TONES[value])
        view = (CHARTS / "insight_view.html").read_text(encoding="utf-8")
        self.assertIn('row.price_label !== "fair" ? rated(row.price_label, insight.tones[row.price_label]) : null', view)
        self.assertNotIn("price_label} today", view)

    def test_estimates_are_named_in_the_groups_title_and_not_by_a_tag(self):
        view = (CHARTS / "insight_view.html").read_text(encoding="utf-8")
        self.assertIn('group.label + (estimated(group) ? " (estimates)" : "")', view)
        self.assertIn('gauge.estimate && !told ? " (estimate)" : ""', view)
        self.assertNotIn('"in-tag" }, "estimate"', view)

    def test_only_a_figures_hyphen_becomes_a_minus(self):
        self.assertIn(r"replace(/-(?=\d)/g, MINUS)", (CHARTS / "insight_view.html").read_text(encoding="utf-8"))

    def test_the_horizon_buttons_go_shortest_first_and_the_shortest_opens(self):
        view = (Path(__file__).parent / "charts/insight_view.html").read_text(encoding="utf-8")
        self.assertIn("let horizon = shortestFirst[0];", view)
        self.assertIn("const shortestFirst = [...insight.horizons].sort((one, other) => one.years - other.years);", view)
        self.assertIn("shortestFirst.forEach((item) => {", view)
        self.assertIn('String(shortestFirst[index] === horizon)', view)

    def test_the_view_gets_the_lines_with_their_readings_moves_and_alarms(self):
        from test_macro_outlook import SPREAD, watching, with_reading
        found = with_reading(watching(SPREAD, {**SPREAD, "id": "court_rules", "proposed": True},
                                      {**SPREAD, "id": "old_line", "retired": {"on": "2030-03-01", "reason": "Merged."}}), "150", "210")
        found["alarms"] = [{"id": "swings", "label": "Swings above 35", "checks": [{"series": "swings", "above": "35"}]}]
        data = insight_data(outlook(found))
        self.assertEqual([(event["id"], event["happened"], bool(event["retired"])) for event in data["events"]],
                         [("spread_wide", True, False), ("old_line", False, True)], "a proposed line is asked about in chat, not shown")
        self.assertEqual((data["moves"]["applied"][0]["text"], data["horizons"][0]["odds"]["bust"], data["horizons"][0]["base_odds"]["bust"]), ("Boom -5, Bust +5", 35, 30))
        self.assertEqual((data["alarms"][0]["fired"], data["alarms"][0]["unread"], data["events"][0]["since"]), (False, True, "2030-03-04"))
        view = (Path(__file__).parent / "charts/insight_view.html").read_text(encoding="utf-8")
        for text in ("<h2>What the check watches</h2>", "Retired lines (", "Alarms that bring the weekly search forward",
                     "% as reviewed", "newer figure out", "New figure expected on", "next check on", "Next review of the odds", "How the updates work"):
            self.assertIn(text, view)
        for text in ("What would trigger a review", "Proposed lines"):
            self.assertNotIn(text, view)

    def test_the_head_gets_the_schedule_and_the_reviews_changes_in_words(self):
        from test_macro_outlook import a_week_later
        before = outlook(copy.deepcopy(MODEL))
        reviewed = a_week_later()
        reviewed["horizons"][0]["odds"].update(boom=45, inflation=25)
        reviewed["review"] = {"date": "2030-03-11", "reasons": ["Oil doubled, so inflation is likelier."]}
        reviewed["schedule"] = {"weekdays_at": "07:30 local time"}
        data = insight_data(outlook(reviewed, before))
        self.assertEqual(data["schedule"], {"weekdays_at": "07:30 local time"})
        self.assertIn({"what": "10 years: odds of Boom", "from": "50%", "to": "45%"}, data["changes"]["reviewed"])
        self.assertIsNone(insight_data(before)["schedule"])
        view = (CHARTS / "insight_view.html").read_text(encoding="utf-8")
        for text in ('h("details", { class: "in-changed", open: ["review_due", "big_change"].includes(changes.status) }, pill("summary"), list)',
                     'tile("Next check"', 'tile("Next search for new lines"', "Overdue: a run needs the app open and the computer awake"):
            self.assertIn(text, view)

    def test_an_older_result_without_lines_still_draws(self):
        old = outlook(copy.deepcopy(MODEL))
        for key in ("alarms", "moves"):
            old.pop(key)
        old.pop("schedule")
        old["changes"].pop("reviewed", None)  # a first outlook, and a result of an older version, have none
        self.assertEqual((insight_data(old)["alarms"], insight_data(old)["moves"]), ([], {"applied": [], "refused": None}))
        self.assertEqual((insight_data(old)["schedule"], insight_data(old)["changes"]["reviewed"]), (None, []))

    def test_scores_are_numbers_and_facts_are_grouped_in_the_order_given(self):
        found = copy.deepcopy(MODEL)
        found["facts"] += [{**found["facts"][0], "group": "Eurozone", "label": "Inflation", "value": "3%"},
                           {**found["facts"][0], "label": "Gold", "value": "3,000 an ounce", "stale": True}]
        data = insight_data(outlook(found))
        best = data["horizons"][0]["ranking"][0]
        self.assertEqual((best["asset"], best["rank"], best["scenario_score"], best["price_points"], best["score"]), ("bonds", 1, 0.2, 0.25, 0.45))
        self.assertEqual([(group["label"], [topic["label"] for topic in group["topics"]]) for group in data["fact_areas"][0]["groups"]],
                         [("Prices", ["Oil", "Gold"]), ("Eurozone", ["Inflation"])])
        self.assertEqual([topic["facts"][0]["stale"] for topic in data["fact_areas"][0]["groups"][0]["topics"]], [False, True])

    def test_facts_are_split_by_area_with_the_worldwide_ones_first_then_the_investors_own(self):
        found = copy.deepcopy(MODEL)
        self.assertEqual(([area["id"] for area in insight_data(outlook(found))["fact_areas"]], insight_data(outlook(found))["map"]), (["world"], None))
        found["facts"] += [{**found["facts"][0], "group": "Inflation", "area": "us"}, {**found["facts"][0], "group": "Inflation", "area": "eu"}]
        shown = lambda: [(area["label"], [group["label"] for group in area["groups"]]) for area in insight_data(outlook(found))["fact_areas"]]
        self.assertEqual(shown(), [("Worldwide", ["Prices"]), ("EU", ["Inflation"]), ("US", ["Inflation"])])
        found["investor"]["currency"] = "USD"
        self.assertEqual([label for label, _ in shown()], ["Worldwide", "US", "EU"])

    def test_the_map_has_every_area_a_fact_can_have(self):
        drawn = json.loads(WORLD_MAP.read_text(encoding="utf-8"))
        self.assertEqual({"world", *drawn["areas"]}, set(AREAS))
        self.assertEqual(set(AREA_LABELS), set(AREAS))
        self.assertLess(WORLD_MAP.stat().st_size, 40_000)  # it travels inside the page

    @unittest.skipUnless(shutil.which("osascript"), "needs macOS, whose osascript reads JavaScript")
    def test_the_pages_scripts_have_no_syntax_error(self):
        for page in (pages_for(self.result)[0]["html"], pages_for(comparison(), insight=self.result)[0]["html"]):
            scripts = re.findall(r"(?s)<script(?![^>]*json)[^>]*>(.*?)</script>", page)
            check = "[" + ",".join(map(json.dumps, scripts)) + "].map(function (code) { new Function(code); return 'fine' }).join()"
            run = subprocess.run(["osascript", "-l", "JavaScript", "-"], input=check, capture_output=True, text=True)
            self.assertEqual(run.stdout.strip(), ",".join(["fine"] * len(scripts)), run.stderr)

    def test_facts_of_one_name_are_one_topic_and_keep_their_own_date_and_source(self):
        found = copy.deepcopy(MODEL)
        found["facts"] += [{**found["facts"][0], "label": "Gold", "value": "3,000 an ounce"},
                           {**found["facts"][0], "value": "Reserves: 40 days", "as_of": "2030-02-01", "source": "https://example.org/reserves"}]
        oil, gold = insight_data(outlook(found))["fact_areas"][0]["groups"][0]["topics"]
        self.assertEqual((oil["label"], [(fact["bullets"], fact["as_of"]) for fact in oil["facts"]], gold["label"]),
                         ("Oil", [(["90 a barrel"], "2030-03-01"), (["Reserves: 40 days"], "2030-02-01")], "Gold"))
        self.assertEqual(oil["facts"][1]["source"], "https://example.org/reserves")

    def test_every_row_ends_with_its_source(self):
        view = (CHARTS / "insight_view.html").read_text(encoding="utf-8")
        self.assertEqual((view.count("lineFoot("), view.count(" foot(")), (2, 2))  # a line and an alarm; those without a graph, and a fact
        self.assertLess(view.index("event.note ?"), view.index("lineFoot(checkedBefore(event"))  # the note comes above the last line
        self.assertEqual(view.count("source(url)"), 2)  # no other place shows a source for these rows
        self.assertIn('...topic.facts.flatMap((fact) => [', view)  # several sources: each is a part with its own last line
        found = copy.deepcopy(MODEL)
        found["facts"][0]["checked_on"] = "2030-03-02"
        self.assertEqual(insight_data(outlook(found))["fact_areas"][0]["groups"][0]["topics"][0]["facts"][0]["checked_on"], "2030-03-02")

    def test_a_facts_value_becomes_bullet_points(self):
        self.assertEqual(bullets("40 tonnes in May 2030. Buyers: Poland 14.5, China 12. $3 billion in all; the rest is an estimate"),
                         ["40 tonnes in May 2030", "Buyers: Poland 14.5, China 12", "$3 billion in all", "The rest is an estimate"])
        self.assertEqual(bullets("about 90% of GDP (St. Louis Fed; updated in May. Final)"), ["About 90% of GDP (St. Louis Fed; updated in May. Final)"])
        self.assertEqual(bullets("the St. Louis series rose 2.5%."), ["The St. Louis series rose 2.5%"])
        self.assertEqual(insight_data(outlook(copy.deepcopy(MODEL)))["fact_areas"][0]["groups"][0]["topics"][0]["facts"][0]["bullets"], ["90 a barrel"])

    def test_a_graphs_lasting_background_has_titles_points_and_sources_and_stands_under_it(self):
        saved = json.loads(BACKGROUND.read_text(encoding="utf-8"))["graphs"]
        self.assertEqual(insight_data(outlook(copy.deepcopy(MODEL)))["backgrounds"], saved)
        known = (Path(__file__).parent / "history/sources.py").read_text(encoding="utf-8")
        for name, one in saved.items():
            self.assertIn(f'"{name}"', known, "a graph that is fetched")
            self.assertRegex(one["checked_on"], r"^\d{4}-\d\d-\d\d$")
            self.assertTrue(one["sections"] and all(section["title"] and section["points"] for section in one["sections"]))
            self.assertTrue(one["sources"] and all(item["label"] and item["url"].startswith("https://") for item in one["sources"]))
        self.assertIn("...factWords(fact, topic.facts.length === 1)), ...backgroundOf(fact)]", (CHARTS / "insight_view.html").read_text(encoding="utf-8"))

    def test_bars_have_the_colors_of_gains_and_losses(self):
        self.assertEqual(insight_data(self.result)["colors"], {"up": HUES["aqua"], "down": HUES["red"]})

    def test_a_comparison_gets_the_two_tabs_only_with_an_outlook(self):
        result = comparison()
        alone = pages_for(result)[0]["html"]
        self.assertIsNone(comparison_page_data(result)["insight"])
        self.assertNotIn(VIEW_SCRIPT, alone)
        self.assertNotIn(VIEW_PLACEHOLDER, alone)
        both = pages_for(result, insight=self.result)
        self.assertEqual([page["name"] for page in both], ["comparison"])
        self.assertIn(VIEW_SCRIPT, both[0]["html"])
        self.assertEqual(embedded(both[0]["html"])["insight"], insight_data(self.result))

    def test_the_two_tabs_sit_at_the_very_top_and_the_address_can_open_insight(self):
        template = (CHARTS / "comparison_page.html").read_text(encoding="utf-8")
        self.assertLess(template.index("<main>"), template.index('id="views"'))
        self.assertLess(template.index('id="views"'), template.index('class="card periods"'))
        self.assertLess(template.index('id="view-portfolio"'), template.index('id="view-insight"'))
        self.assertIn('<div class="view" id="panel-insight" role="tabpanel" aria-labelledby="view-insight" hidden>' + VIEW_PLACEHOLDER, template)
        for name in ("portfolio", "insight"):  # an element named like the address would be scrolled to, past the tabs
            self.assertNotIn(f'id="{name}"', template)
        self.assertIn('showView(location.hash === "#insight" ? "insight" : "portfolio")', template)
        self.assertIn("if (data.insight) {", template)

    def test_only_an_outlook_is_accepted(self):
        for wrong in ({"views": {}}, {"horizons": []}, {"horizons": [{"years": 10}]}, MODEL):
            with self.assertRaises(InputError):
                insight_data(wrong)
        with self.assertRaises(InputError):
            pages_for(comparison(), insight=MODEL)

    def test_text_goes_in_as_text_and_cannot_end_the_data_block(self):
        self.assertNotIn("innerHTML", (CHARTS / "insight_view.html").read_text(encoding="utf-8"))
        tricky = copy.deepcopy(MODEL)
        tricky["assets"][2]["label"] = "</script><b>Gold"
        page = pages_for(outlook(tricky))[0]["html"]
        self.assertNotIn("</script><b>", page)
        self.assertEqual(embedded(page)["assets"][2]["label"], "</script><b>Gold")

    def test_pages_load_nothing_from_the_internet_and_describe_themselves_without_figures(self):
        for page in (pages_for(self.result)[0]["html"], pages_for(comparison(), insight=self.result)[0]["html"]):
            self.assertNotRegex(page, r"(src|href)=\"https?:")
            self.assertNotIn("import(", page)
            tag = page[page.index("</title>"):page.index("<style>")]
            self.assertIn('<meta name="claude:search" content="A personal finance page', tag)
            self.assertNotRegex(tag, r"\d")
        self.assertIn("An Insight tab", (CHARTS / "comparison_page.html").read_text(encoding="utf-8"))

    def test_the_view_fits_a_phone(self):
        view = (CHARTS / "insight_view.html").read_text(encoding="utf-8")
        self.assertIn("@media (max-width: 480px)", view)
        self.assertIn(".insight .in-scroll { overflow-x: auto;", view)  # the wide table scrolls inside its card, not the page
        self.assertIn(".insight > * { min-width: 0; }", view)
        self.assertIn('h("ul", {}, ...items(fact.bullets))', view)  # a fact's points stand under its topic, not squeezed beside it

    def test_the_view_says_what_the_five_words_mean_and_names_the_currency_in_words(self):
        view = (CHARTS / "insight_view.html").read_text(encoding="utf-8")
        self.assertIn("Best gains more than about 4% a year", view)
        self.assertIn('EUR: ["euro", "euros"]', view)


class DrawInsightTests(unittest.TestCase):
    def run_cli(self, *arguments):
        printed, errors = io.StringIO(), io.StringIO()
        with redirect_stdout(printed), redirect_stderr(errors):
            code = draw_charts.main(list(arguments))
        return code, printed.getvalue(), errors.getvalue()

    def test_an_outlook_is_drawn_as_a_page_without_matplotlib(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "outlook.json").write_text(json.dumps(outlook(copy.deepcopy(MODEL))), encoding="utf-8")
            code, printed, _ = self.run_cli(str(folder / "outlook.json"), "--output-dir", str(folder / "charts"))
            self.assertEqual(code, 0)
            self.assertEqual([(Path(chart["file"]).name, chart["kind"]) for chart in json.loads(printed)["charts"]], [("insight.html", "page")])
            self.assertIn(VIEW_SCRIPT, (folder / "charts/insight.html").read_text(encoding="utf-8"))

    def test_the_insight_tab_needs_a_comparison_as_the_first_file(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "outlook.json").write_text(json.dumps(outlook(copy.deepcopy(MODEL))), encoding="utf-8")
            code, _, errors = self.run_cli(str(folder / "outlook.json"), "--insight", str(folder / "outlook.json"), "--output-dir", str(folder / "charts"))
            self.assertEqual(code, 2)
            self.assertIn("--insight adds a tab to a comparison's page", json.loads(errors)["error"])


if __name__ == "__main__":
    unittest.main()
