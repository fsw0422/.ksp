"""Synthetic tests for a benchmark that holds a mix, and for other benchmarks beside the main one; no personal records."""

from calendar import monthrange
from datetime import date
import unittest

from charts.pages import comparison_page_data
from charts.specs import comparison_charts
from portfolio.common import D, InputError
from portfolio.compare import compare
from portfolio.mix import read_holdings, toward_weights
from portfolio_fixtures import GERMAN, deposit, model, series

MONTHS = [(2024, month) for month in range(1, 13)] + [(2025, month) for month in range(1, 4)]
FUND = [("2024-01-02", "10")] + [(f"{year}-{month:02d}-{monthrange(year, month)[1]}", str(10 + index)) for index, (year, month) in enumerate(MONTHS)]
GOLD = [(day, "5") for day, _ in FUND]
ZERO_COST = D(0)


def mix(fund="0.8", gold="0.2"):
    return [{"asset_id": "FUND", "label": "World fund", "weight": fund, "tax_class": "equity_fund", "prices": series(FUND)},
            {"asset_id": "GOLD", "label": "Gold ETC", "weight": gold, "tax_class": "other_security", "prices": series(GOLD)}]


def other(key="mix", **extra):
    return {"id": key, "label": "80% fund, 20% gold", "mix": mix(), "invested_fraction": "1", "buy_fee": "0", "sell_fee": "0", **extra}


def result(others, tax=None, events=None):
    found = model(events or [deposit("2024-01-02", "1000")], FUND, tax=tax)
    found["other_benchmarks"] = others
    return compare(found, None)


class TowardWeightsTests(unittest.TestCase):
    def holdings(self, fund_units, gold_units):
        found = read_holdings({"mix": mix()}, None, "test")
        for holding, units in zip(found, (fund_units, gold_units)):
            holding.lots.append({"qty": D(units), "cost": ZERO_COST, "acquired": date(2024, 1, 2), "vp": D(0)})
        return found

    def test_a_buy_goes_to_the_holding_below_its_weight(self):
        # Worth 900 and 100; 1,100 split 80/20 is 880 and 220, so all 100 goes to gold.
        self.assertEqual(toward_weights(self.holdings("90", "20"), date(2024, 1, 2), D(100), selling=False), [D(0), D(100)])

    def test_a_sale_comes_from_the_holding_above_its_weight(self):
        # Worth 900 and 100; 900 split 80/20 is 720 and 180, so all 100 comes from the fund.
        self.assertEqual(toward_weights(self.holdings("90", "20"), date(2024, 1, 2), D(100), selling=True), [D(100), D(0)])

    def test_holdings_on_their_weights_split_by_weight(self):
        self.assertEqual(toward_weights(self.holdings("80", "40"), date(2024, 1, 2), D(100), selling=False), [D(80), D(20)])


class MixTests(unittest.TestCase):
    def test_a_one_fund_mix_is_the_fund_itself(self):
        plain = result([{"id": "plain", "label": "Fund", "asset_id": "FUND", "prices": series(FUND), "invested_fraction": "1", "buy_fee": "0", "sell_fee": "0"}])
        mixed = result([{**other("one"), "mix": [{**mix()[0], "weight": "1"}]}])
        self.assertEqual(plain["other_benchmarks"][0]["value"], mixed["other_benchmarks"][0]["value"])
        self.assertEqual((plain["other_benchmarks"][0]["mix"], mixed["other_benchmarks"][0]["mix"]), (None, None))

    def test_the_money_is_split_by_the_weights(self):
        found = result([other()])["other_benchmarks"][0]
        bought = {item["asset_id"]: D(item["shares"]) * D(item["valuation_price"]) for item in found["mix"]}
        self.assertEqual(found["mix"][1]["invested_value"], D("200"))  # gold stays at 5
        self.assertEqual(bought["GOLD"], D("200"))
        self.assertEqual(found["mix"][0]["tax_class"], "equity_fund")

    def test_only_a_fund_pays_the_vorabpauschale(self):
        found = result([other()], tax=GERMAN)["other_benchmarks"][0]
        self.assertEqual([event["asset_id"] for event in found["vorabpauschale"]], ["FUND"])

    def test_weights_must_add_up_to_one(self):
        with self.assertRaisesRegex(InputError, "add up to 1"):
            result([{**other(), "mix": mix("0.7", "0.2")}])

    def test_each_other_benchmark_needs_its_own_id(self):
        with self.assertRaisesRegex(InputError, "used twice"):
            result([other(), other()])


class OtherBenchmarkTests(unittest.TestCase):
    def test_the_main_benchmark_and_your_side_do_not_change(self):
        plain, found = compare(model([deposit("2024-01-02", "1000")], FUND), None), result([other()])
        self.assertEqual(found["views"], plain["views"])
        self.assertEqual([{key: value for key, value in row.items() if key != "others"} for row in found["month_end_series"]["rows"]],
                         plain["month_end_series"]["rows"])
        self.assertNotIn("other_benchmarks", plain)
        self.assertNotIn("others", plain["month_end_series"]["rows"][0])

    def test_each_row_year_and_total_has_the_other_benchmark(self):
        found = result([other()])
        rows, groups = found["month_end_series"]["rows"], found["gain_by_group"]
        self.assertEqual(rows[-1]["others"]["mix"]["gain"], found["other_benchmarks"][0]["gain"])
        self.assertEqual(groups["others_gain"], {"mix": found["other_benchmarks"][0]["gain"]})
        self.assertEqual(set(groups["others_return"]), {"mix"})
        self.assertEqual(sum(D(year["others_gain"]["mix"]) for year in groups["years"]), D(groups["others_gain"]["mix"]))
        self.assertTrue(all("mix" in year["others_return"] for year in groups["years"]))
        self.assertEqual(next(check for check in found["checks"] if check["id"] == "benchmark-gain-identity")["status"], "matched")

    def test_the_gain_line_and_the_page_get_a_third_line_with_its_return(self):
        found = result([other()])
        line = comparison_charts(found)[0]
        self.assertEqual([(item["label"], item["hue"]) for item in line["series"]], [("You", "blue"), ("Fund", "orange"), ("80% fund, 20% gold", "aqua")])
        self.assertEqual(line["series"][2]["values"][-1], float(found["other_benchmarks"][0]["gain"]))
        self.assertTrue(line["series"][2]["return"].endswith("per year"))
        page = comparison_page_data(found)
        self.assertEqual(len(page["line"]["series"]), 3)
        self.assertTrue(all(len(period["returns"]) == 3 for period in page["kinds"]["periods"]))


if __name__ == "__main__":
    unittest.main()
