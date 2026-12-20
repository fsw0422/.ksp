"""Synthetic tests for the macro outlook: made-up scenarios, odds and prices; no personal records."""

import copy
import io
import json
from contextlib import redirect_stderr
from pathlib import Path
import tempfile
import unittest

import macro_outlook as cli
from finance_checks import InputError
from outlook import outlook
from outlook.ranking import twice_as_likely

SOURCE = "https://example.com/figures"
VALUATION = {"overall": {"deviation": "0.40", "rating": "fairly valued"}, "groups": [{"id": "prices", "gauges": [
    {"id": "cape", "value": "24.0", "shown": "24.0", "as_of": "2030-03-08", "source": "https://example.com/valuation", "estimate": True, "stale": False}]}]}
MODEL = {
    "as_of": "2030-03-04",
    "investor": {"currency": "EUR", "home": "euro area"},
    "scenarios": [{"id": "boom", "label": "Boom", "summary": "Growth is strong."},
                  {"id": "bust", "label": "Bust", "summary": "Stocks fall."},
                  {"id": "inflation", "label": "Inflation", "summary": "Prices rise fast."}],
    "assets": [
        {"id": "stocks", "label": "Stocks", "price": {"measure": "Price against profits", "value": "30", "normal": "20",
                                                     "cheap_below": "15", "expensive_above": "25", "as_of": "2030-03-01", "source": SOURCE}},
        {"id": "bonds", "label": "Bonds", "price": {"measure": "Yield after inflation", "value": "2.5", "unit": "%",
                                                   "expensive_below": "0", "cheap_above": "2", "as_of": "2030-03-01", "source": SOURCE}},
        {"id": "gold", "label": "Gold"},
        {"id": "cash", "label": "Cash", "note": "Its rate follows the central bank."}],
    # Stocks, bonds and gold all score 0.20 from the scenarios alone, so only today's price sets them apart.
    "horizons": [{"years": 10, "price_weight": "0.25", "odds": {"boom": 50, "bust": 30, "inflation": 20},
                  "words": {"stocks": {"boom": "best", "bust": "worst", "inflation": "bad"},
                            "bonds": {"boom": "mixed", "bust": "best", "inflation": "worst"},
                            "gold": {"boom": "bad", "bust": "good", "inflation": "best"},
                            "cash": {"boom": "mixed", "bust": "good", "inflation": "bad"}}}],
    "events": [{"id": "strait_closes", "label": "The strait closes", "moves": "Inflation up", "happened": False, "checked_on": "2030-03-04"}],
    "facts": [{"group": "Prices", "label": "Oil", "value": "90 a barrel", "as_of": "2030-03-01", "source": SOURCE}],
    "notes": ["A score measures fit, not return."],
    "review": {"date": "2030-03-04", "reasons": ["First run."]},
}


def model(**changes):
    return {**copy.deepcopy(MODEL), **changes}


def a_week_later(**changes):
    return model(as_of="2030-03-11", **changes)


def rows(result, years=10):
    horizon = next(found for found in result["horizons"] if found["years"] == years)
    return {row["asset"]: row for row in horizon["ranking"]}


class RankingTests(unittest.TestCase):
    def test_score_is_odds_times_points_plus_the_price_correction(self):
        found = rows(outlook(model()))
        self.assertEqual({asset: row["scenario_score"] for asset, row in found.items()},
                         {"stocks": "0.20", "bonds": "0.20", "gold": "0.20", "cash": "0.10"})
        self.assertEqual({asset: (row["price_label"], row["price_points"], row["score"]) for asset, row in found.items()},
                         {"stocks": ("expensive", "-0.25", "-0.05"), "bonds": ("cheap", "0.25", "0.45"),
                          "gold": ("fair", "0.00", "0.20"), "cash": ("fair", "0.00", "0.10")})

    def test_best_comes_first(self):
        ranking = outlook(model())["horizons"][0]["ranking"]
        self.assertEqual([(row["rank"], row["asset"]) for row in ranking], [(1, "bonds"), (2, "gold"), (3, "cash"), (4, "stocks")])

    def test_equal_scores_share_a_rank(self):
        flat = model()
        flat["horizons"][0]["price_weight"] = "0"
        ranking = outlook(flat)["horizons"][0]["ranking"]
        self.assertEqual([(row["rank"], row["asset"]) for row in ranking], [(1, "stocks"), (1, "bonds"), (1, "gold"), (4, "cash")])

    def test_a_price_is_labeled_by_its_bounds_and_a_yield_the_other_way_round(self):
        for value, label in (("14.9", "cheap"), ("15", "fair"), ("25", "fair"), ("25.1", "expensive")):
            found = model()
            found["assets"][0]["price"]["value"] = value
            self.assertEqual(outlook(found)["assets"][0]["price"]["label"], label, value)
        for value, label in (("-0.1", "expensive"), ("0", "fair"), ("2", "fair"), ("2.1", "cheap")):
            found = model()
            found["assets"][1]["price"]["value"] = value
            self.assertEqual(outlook(found)["assets"][1]["price"]["label"], label, value)

    def test_a_price_far_from_normal_counts_twice(self):
        far = model()
        far["assets"][0]["price"].update(very_cheap_below="10", very_expensive_above="40")
        for value, label, points in (("9.9", "very cheap", "0.50"), ("10", "cheap", "0.25"), ("40", "expensive", "-0.25"), ("40.1", "very expensive", "-0.50")):
            far["assets"][0]["price"]["value"] = value
            result = outlook(far)
            self.assertEqual((result["assets"][0]["price"]["label"], rows(result)["stocks"]["price_points"]), (label, points), value)
        far["assets"][1]["price"].update(very_expensive_below="-2", very_cheap_above="4")
        for value, label in (("-2.1", "very expensive"), ("-2", "expensive"), ("4", "cheap"), ("4.1", "very cheap")):
            far["assets"][1]["price"]["value"] = value
            self.assertEqual(outlook(far)["assets"][1]["price"]["label"], label, value)

    def test_a_kind_without_a_yardstick_counts_as_fair(self):
        result = outlook(model())
        self.assertIsNone(result["assets"][2]["price"])
        self.assertEqual(rows(result)["gold"]["price_label"], "fair")

    def test_twice_as_likely_scales_the_other_scenarios_down(self):
        self.assertEqual(twice_as_likely({"boom": 50, "bust": 30, "inflation": 20}, "inflation"), {"boom": 37.5, "bust": 22.5, "inflation": 40})
        self.assertEqual(twice_as_likely({"boom": 50, "bust": 30, "inflation": 20}, "boom"), {"boom": 100, "bust": 0, "inflation": 0})

    def test_each_kind_is_ranked_again_with_every_scenario_twice_as_likely(self):
        found = rows(outlook(model()))
        self.assertEqual(found["stocks"]["rank_if_twice_as_likely"], {"boom": 1, "bust": 4, "inflation": 4})
        self.assertEqual(found["gold"]["rank_if_twice_as_likely"], {"boom": 4, "bust": 2, "inflation": 1})
        self.assertEqual({asset: (row["rank_range"]["best"], row["rank_range"]["worst"], row["steady"]) for asset, row in found.items()},
                         {"stocks": (1, 4, False), "bonds": (1, 2, True), "gold": (1, 4, False), "cash": (3, 3, True)})

    def test_each_horizon_has_its_own_odds_words_and_price_weight(self):
        two = model()
        two["horizons"].append({**copy.deepcopy(two["horizons"][0]), "years": 5, "price_weight": "0.10",
                                "odds": {"boom": 20, "bust": 60, "inflation": 20}})
        result = outlook(two)
        self.assertEqual(rows(result, 5)["bonds"]["score"], "0.90")  # (0 + 60 x 2 - 20 x 2) / 100 + 0.10
        self.assertEqual(rows(result, 10)["bonds"]["score"], "0.45")

    def test_the_result_carries_what_a_page_needs(self):
        result = outlook(model())
        self.assertEqual(result["points"], {"best": 2, "good": 1, "mixed": 0, "bad": -1, "worst": -2})
        self.assertEqual(result["investor"], {"currency": "EUR", "home": "euro area"})
        self.assertEqual(result["facts"][0], {"group": "Prices", "label": "Oil", "value": "90 a barrel", "as_of": "2030-03-01",
                                              "source": SOURCE, "stale": False})
        self.assertEqual(result["changes"], {"status": "first"})


class InputTests(unittest.TestCase):
    def rejected(self, change, message):
        found = model()
        change(found)
        with self.assertRaises(InputError) as raised:
            outlook(found)
        self.assertIn(message, str(raised.exception))

    def test_odds_are_whole_steps_of_five_that_add_up_to_a_hundred(self):
        self.rejected(lambda found: found["horizons"][0]["odds"].update(boom=55), "add up to 105, not 100")
        self.rejected(lambda found: found["horizons"][0]["odds"].update(boom=52, bust=28), "steps of 5")
        self.rejected(lambda found: found["horizons"][0]["odds"].update(boom=80, inflation=0, bust=20), "from 5 up")
        self.rejected(lambda found: found["horizons"][0]["odds"].pop("bust"), "expected exactly these keys: boom, bust, inflation")

    def test_every_kind_has_one_of_the_five_words_for_every_scenario(self):
        self.rejected(lambda found: found["horizons"][0]["words"]["gold"].update(boom="great"), "use one of best, good, mixed, bad, worst")
        self.rejected(lambda found: found["horizons"][0]["words"]["gold"].pop("bust"), "horizons[0].words.gold")
        self.rejected(lambda found: found["horizons"][0]["words"].pop("cash"), "expected exactly these keys: stocks, bonds, gold, cash")

    def test_a_price_needs_one_pair_of_bounds_in_order_and_a_source(self):
        self.rejected(lambda found: found["assets"][0]["price"].update(cheap_above="1"), "give cheap_below and expensive_above for a price")
        self.rejected(lambda found: found["assets"][0]["price"].update(cheap_below="26"), "cheap_below must be below expensive_above")
        self.rejected(lambda found: found["assets"][0]["price"].update(very_expensive_above="40"), "go in together or not at all")
        self.rejected(lambda found: found["assets"][0]["price"].update(very_cheap_below="10", very_expensive_above="24"),
                      "expensive_above must be below very_expensive_above")
        self.rejected(lambda found: found["assets"][0]["price"].update(value=30.5), "not a float")
        self.rejected(lambda found: found["assets"][0]["price"].update(source="http://example.com"), "use an https address")
        self.rejected(lambda found: found["assets"][0]["price"].update(as_of="2030-03-05"), "after the outlook's date")

    def test_facts_events_and_the_review_are_checked(self):
        self.rejected(lambda found: found["facts"][0].update(source="a newspaper"), "facts[0].source: use an https address")
        self.rejected(lambda found: found["facts"][0].update(as_of="last week"), "use a date such as")
        self.rejected(lambda found: found["events"][0].update(happened=True), "events[0].source")
        self.rejected(lambda found: found["events"].append(dict(found["events"][0])), "id used more than once: strait_closes")
        self.rejected(lambda found: found.pop("review"), "review: give its date and at least one reason")
        self.rejected(lambda found: found["horizons"][0].update(price_weight="0.6"), "use hundredths from 0 to 0.5")
        self.rejected(lambda found: found["horizons"].append(copy.deepcopy(found["horizons"][0])), "each number of years may appear once")


class ChangeTests(unittest.TestCase):
    def setUp(self):
        self.before = outlook(model())

    def test_nothing_changed(self):
        changes = outlook(a_week_later(), self.before)["changes"]
        self.assertEqual((changes["status"], changes["previous_as_of"], changes["review_due"], changes["big_change"]),
                         ("unchanged", "2030-03-04", False, False))
        self.assertEqual((changes["events"], changes["price_labels"], changes["rank_moves"], changes["judgment"]), ([], [], [], []))

    def test_an_event_that_happened_makes_a_review_due_until_it_is_done(self):
        happened = a_week_later()
        happened["events"][0].update(happened=True, source=SOURCE)
        changes = outlook(happened, self.before)["changes"]
        self.assertEqual((changes["status"], changes["review_due"]), ("review_due", True))
        self.assertEqual(changes["events"], [{"id": "strait_closes", "label": "The strait closes", "moves": "Inflation up", "happened": True}])
        happened["review"] = {"date": "2030-03-11", "reasons": ["The strait closed; the odds stay, since oil had priced it in."]}
        changes = outlook(happened, self.before)["changes"]
        self.assertEqual((changes["status"], changes["review_due"]), ("changed", False))

    def test_odds_and_words_cannot_drift_without_a_review(self):
        drifted = a_week_later()
        drifted["horizons"][0]["odds"].update(boom=45, inflation=25)
        drifted["horizons"][0]["words"]["gold"]["bust"] = "best"
        with self.assertRaises(InputError) as raised:
            outlook(drifted, self.before)
        message = str(raised.exception)
        self.assertIn("change only in a review", message)
        self.assertIn("10 years: odds of boom: 50 -> 45", message)
        self.assertIn("10 years: gold in bust: good -> best", message)
        drifted["review"] = {"date": "2030-03-11", "reasons": ["Oil doubled, so inflation is likelier."]}
        changes = outlook(drifted, self.before)["changes"]
        self.assertEqual(len(changes["judgment"]), 3)
        self.assertEqual(changes["status"], "changed")

    def test_price_bounds_and_weights_are_judgment_too_but_their_notation_is_not(self):
        same = a_week_later()
        same["assets"][0]["price"].update(expensive_above="25.0", value="31")
        self.assertEqual(outlook(same, self.before)["changes"]["status"], "unchanged")
        for change in (lambda found: found["assets"][0]["price"].update(expensive_above="35"),
                       lambda found: found["assets"][0]["price"].update(very_cheap_below="10", very_expensive_above="40"),
                       lambda found: found["horizons"][0].update(price_weight="0.10"),
                       lambda found: found["assets"].pop() and [words.pop("cash") for words in [found["horizons"][0]["words"]]]):
            moved = a_week_later()
            change(moved)
            with self.assertRaises(InputError):
                outlook(moved, self.before)

    def test_a_price_that_crosses_a_bound_moves_the_ranking_without_a_review(self):
        cheaper = a_week_later()
        cheaper["assets"][0]["price"]["value"] = "20"
        changes = outlook(cheaper, self.before)["changes"]
        self.assertEqual(changes["price_labels"], [{"asset": "stocks", "label": "Stocks", "from": "expensive", "to": "fair"}])
        self.assertEqual([(move["asset"], move["from"], move["to"]) for move in changes["rank_moves"]], [("stocks", 4, 2), ("cash", 3, 4)])
        self.assertEqual((changes["status"], changes["big_change"], changes["review_due"]), ("big_change", True, False))

    def test_a_small_move_outside_the_top_three_is_not_a_big_change(self):
        five = model()
        five["assets"].append({"id": "oil", "label": "Oil"})
        five["horizons"][0]["words"]["oil"] = {"boom": "bad", "bust": "bad", "inflation": "good"}  # -0.60, last
        before = outlook(five)
        later = copy.deepcopy(five)
        later["as_of"] = "2030-03-11"
        later["assets"][0]["price"]["value"] = "40"
        later["assets"][0]["price"].update(cheap_below="15", expensive_above="25")
        later["horizons"][0]["words"]["oil"] = {"boom": "bad", "bust": "bad", "inflation": "best"}  # -0.40, still last
        later["review"] = {"date": "2030-03-11", "reasons": ["Oil does better in inflation than first thought."]}
        changes = outlook(later, before)["changes"]
        self.assertEqual((changes["rank_moves"], changes["big_change"], changes["status"]), ([], False, "changed"))

    def test_the_outlook_before_must_be_older_and_a_result(self):
        with self.assertRaises(InputError):
            outlook(model(as_of="2030-03-01", review={"date": "2030-03-01", "reasons": ["First run."]},
                          facts=[], events=[], assets=[{"id": "gold", "label": "Gold"}, {"id": "cash", "label": "Cash"}],
                          horizons=[{"years": 10, "price_weight": "0.25", "odds": {"boom": 50, "bust": 30, "inflation": 20},
                                     "words": {name: {"boom": "bad", "bust": "good", "inflation": "best"} for name in ("gold", "cash")}}]),
                    self.before)
        with self.assertRaises(InputError):
            outlook(a_week_later(), MODEL)


class ValuationPriceTests(unittest.TestCase):
    """A yardstick can take its value from the market valuation, so the ranking and the valuation show one figure."""

    def stocks_from_the_valuation(self, **by_hand):
        found = a_week_later()
        found["assets"][0]["price"] = {"measure": "Price against profits", "from_valuation": "cape", "normal": "20", "cheap_below": "15",
                                       "expensive_above": "25", **by_hand}
        return found

    def test_a_yardstick_takes_value_day_and_source_from_the_valuations_model(self):
        price = outlook(self.stocks_from_the_valuation(), None, VALUATION)["assets"][0]["price"]
        self.assertEqual((price["value"], price["as_of"], price["source"], price["label"]), ("24.0", "2030-03-08", "https://example.com/valuation", "fair"))
        self.assertEqual((price["from_valuation"], price["estimate"], price["stale"]), ("cape", True, False))

    def test_the_valuations_figure_wins_over_one_given_by_hand(self):
        by_hand = {"value": "30", "as_of": "2030-03-01", "source": SOURCE}
        self.assertEqual(outlook(self.stocks_from_the_valuation(**by_hand), None, VALUATION)["assets"][0]["price"]["value"], "24.0")
        alone = outlook(self.stocks_from_the_valuation(**by_hand))["assets"][0]["price"]  # no valuation that day, so the one by hand counts
        self.assertEqual((alone["value"], alone["label"], "from_valuation" in alone), ("30", "expensive", False))

    def test_it_is_refused_without_a_valuation_or_a_value_by_hand(self):
        with self.assertRaisesRegex(InputError, "Pass --valuation, or give value, as_of and source by hand"):
            outlook(self.stocks_from_the_valuation())
        with self.assertRaisesRegex(InputError, "the valuation has no model cape"):
            outlook(self.stocks_from_the_valuation(), None, {**VALUATION, "groups": []})
        saved_before_models_had_a_value = copy.deepcopy(VALUATION)
        del saved_before_models_had_a_value["groups"][0]["gauges"][0]["value"]
        with self.assertRaisesRegex(InputError, "Rate the series again"):
            outlook(self.stocks_from_the_valuation(), None, saved_before_models_had_a_value)

    def test_the_valuations_figure_moves_the_ranking_without_a_review(self):
        changes = outlook(self.stocks_from_the_valuation(), outlook(model()), VALUATION)["changes"]  # stocks were at 30, expensive
        self.assertEqual(changes["price_labels"], [{"asset": "stocks", "label": "Stocks", "from": "expensive", "to": "fair"}])
        self.assertEqual(changes["judgment"], [])


class ReferenceTests(unittest.TestCase):
    def test_the_example_in_the_reference_gives_the_scores_of_its_table(self):
        text = (Path(__file__).resolve().parent.parent / "references" / "macro-outlook.md").read_text(encoding="utf-8")
        found = rows(outlook(json.loads(text.split("```json\n")[1].split("\n```")[0])))
        self.assertEqual({asset: (row["rank"], row["scenario_score"], row["price_label"], row["score"]) for asset, row in found.items()},
                         {"bonds": (1, "0.20", "cheap", "0.45"), "gold": (2, "0.20", "fair", "0.20"),
                          "cash": (3, "0.10", "fair", "0.10"), "stocks": (4, "0.20", "expensive", "-0.05")})
        for line in ("| Bonds | Mixed 0 | Best +0.60 | Worst −0.40 | 0.20 | Cheap +0.25 | 0.45 | 1 |",
                     "| Stocks | Best +1.00 | Worst −0.60 | Bad −0.20 | 0.20 | Expensive −0.25 | −0.05 | 4 |"):
            self.assertIn(line, text)


class CommandLineTests(unittest.TestCase):
    def run_cli(self, folder, found, *extra):
        (folder / "input.json").write_text(json.dumps(found), encoding="utf-8")
        errors = io.StringIO()
        with redirect_stderr(errors):
            code = cli.main([str(folder / "input.json"), "--output", str(folder / "result.json"), *extra])
        return code, errors.getvalue()

    def test_it_writes_the_result_and_says_when_a_review_is_due(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            self.assertEqual(self.run_cli(folder, model())[0], 0)
            first = folder / "first.json"
            (folder / "result.json").rename(first)
            happened = a_week_later()
            happened["events"][0].update(happened=True, source=SOURCE)
            self.assertEqual(self.run_cli(folder, happened, "--previous", str(first))[0], 3)
            self.assertEqual(json.loads((folder / "result.json").read_text(encoding="utf-8"))["changes"]["status"], "review_due")

    def test_a_wrong_input_is_reported_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as name:
            folder, wrong = Path(name), model()
            wrong["horizons"][0]["odds"]["boom"] = 60
            code, errors = self.run_cli(folder, wrong)
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(errors)["status"], "invalid_input")
            self.assertFalse((folder / "result.json").exists())


if __name__ == "__main__":
    unittest.main()
