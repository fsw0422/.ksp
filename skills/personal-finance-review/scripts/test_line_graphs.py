"""Tests for the graphs of the watched lines and alarms, on made-up figures; nothing is fetched."""

from pathlib import Path
import unittest

from charts.insight import insight_data
from finance_checks import InputError
from outlook import outlook
from test_macro_outlook import SOURCE, SPREAD, watching, with_reading

GRAPH = {"title": "Spread", "kind": "line", "suffix": " points", "measure": "By month.", "sources": [SOURCE], "fetched_on": "2030-03-04",
         "series": [{"label": "All", "points": [["2029-01", 90], ["2030-03", 150]]}, {"label": "Part", "points": [["2029-01", 1]]}]}
NEWS = {"id": "rate", "label": "The bank raises its rate to 5% or more", "moves": "Bust up", "checked": "news", "happened": False, "checked_on": "2030-03-04"}


def low(side="at_most", level="100"):
    check = {key: value for key, value in SPREAD["checks"][0].items() if key != "above"}
    return {**SPREAD, "id": "spread_low", "label": "The spread is at 100 or less", "checks": [{**check, side: level}]}


class LineGraphTests(unittest.TestCase):
    def result(self, *lines, name="spread", **graph):
        return outlook(watching(*lines), history={"graphs": {name: {**GRAPH, **graph}}})

    def test_lines_about_one_figure_share_one_graph_with_all_their_levels(self):
        found = self.result(SPREAD, low())
        self.assertEqual(found["line_graphs"]["spread"]["levels"], [{"value": 200.0, "label": "above 200 points"}, {"value": 100.0, "label": "at or below 100 points"}])
        self.assertEqual([event["graph"]["first"] for event in found["events"]], [True, False])
        self.assertEqual([one["label"] for one in found["line_graphs"]["spread"]["series"]], ["All"])  # only the figure that is watched
        self.assertEqual(insight_data(found)["line_graphs"], found["line_graphs"])

    def test_a_retired_or_proposed_line_draws_no_level(self):
        for state in ({"proposed": True}, {"retired": {"on": "2030-03-01", "reason": "It passed"}}):
            found = self.result(SPREAD, {**low(), **state})
            self.assertEqual(len(found["line_graphs"]["spread"]["levels"]), 1)
            self.assertNotIn("graph", found["events"][1])

    def test_an_older_graph_does_not_stand_in_for_the_reading(self):
        self.assertTrue(self.result(SPREAD, series=[{"label": "All", "points": [["2030-03-01", 150]]}])["events"][0]["graph"]["current"])
        self.assertFalse(self.result(SPREAD, series=[{"label": "All", "points": [["2030-02-28", 140]]}])["events"][0]["graph"]["current"])

    def test_a_line_without_a_graph_stays_as_it_is(self):
        self.assertNotIn("graph", self.result(SPREAD, name="other")["events"][0])
        self.assertEqual(outlook(watching(SPREAD))["line_graphs"], {})

    def test_a_line_that_a_search_decides_may_name_a_graph(self):
        found = self.result({**NEWS, "graph": {"name": "bank_rate", "at_least": "5"}}, name="bank_rate", suffix="%")
        self.assertEqual((found["line_graphs"]["bank_rate"]["levels"], found["events"][0]["graph"]["current"]), ([{"value": 5.0, "label": "at or above 5%"}], True))
        for wrong in ({"name": "bank_rate"}, {"name": "bank_rate", "above": "5", "below": "3"}, {"above": "5"}, {"name": "bank_rate", "above": "high"}):
            with self.assertRaises(InputError):
                outlook(watching({**NEWS, "graph": wrong}))

    def test_a_figure_read_elsewhere_adds_the_checks_own_newest_day(self):
        french = {**SPREAD, "checks": [{**SPREAD["checks"][0], "series": "france_spread"}]}
        found = outlook(with_reading(watching(french, as_of="2030-03-11"), "130", "126"), history={"graphs": {"france_spread": GRAPH}})
        self.assertEqual(found["line_graphs"]["france_spread"]["series"][1]["points"], [["2030-03-02", 126.0]])
        self.assertIn("as the check reads it", found["line_graphs"]["france_spread"]["note"])
        self.assertTrue(found["line_graphs"]["france_spread"]["carry"])  # the box on that day also gives the last month's average
        drawing = (Path(__file__).parent / "charts/insight_graphs.html").read_text(encoding="utf-8")
        self.assertIn("graph.carry && at && all.length === 1 && lines[at - 1].findLast(", drawing, "a dotted line leads to the dot")

    def test_a_figure_that_alarms_watch_both_ways_keeps_its_highest_and_its_lowest(self):
        oil = {**SPREAD, "checks": [{**SPREAD["checks"][0], "series": "oil_week"}]}
        found = outlook(watching(oil), history={"graphs": {"oil_week": GRAPH}})
        self.assertEqual([one["label"] for one in found["line_graphs"]["oil_week"]["series"]], ["All", "Part"])

    def test_the_level_is_a_dashed_line_that_the_scale_covers(self):
        charts = Path(__file__).parent / "charts"
        graphs, view = ((charts / name).read_text(encoding="utf-8") for name in ("insight_graphs.html", "insight_view.html"))
        self.assertIn("...levels.flatMap((level) => curves.has(level) ? inFrame.map((period) => heightOf(level, period)) : level.value)]", graphs)
        self.assertIn('"stroke-dasharray": "6 4"', graphs)
        self.assertIn("crowded = place < TOP + 14 ||", graphs)  # its words stay inside the graph at the top edge
        self.assertIn("own && on.current && own.in_a_row ? gap(own, own.recent.at(-1)) : null", view)  # a crossed line keeps its red label beside a graph
        self.assertLess(view.index("const graphs = window.insightGraphs("), view.index("  drawLines();"))


if __name__ == "__main__":
    unittest.main()
