"""Synthetic tests for the chart specs, colors and number labels; no personal records."""

from itertools import combinations
import unittest

from charts.numbers import compact, tick_label
from charts.specs import HELD_HUES, INSURANCE_HUES, MONEY_USE_HUES, RETURN_NOTE, TAX_PARTS, charts_for, forecast_note, forecast_rows, held_accounts, held_pie, labeled_slices
from charts.style import ANY_NEIGHBOURS, CLASHES, HUES, light
from finance_checks import InputError
from portfolio.compare import compare
from portfolio_fixtures import deposit, model, trade

TAX_KINDS = ("income_tax_on_salary", "income_tax_on_private_sale_gains", "tax_on_investment_income", "solidarity_surcharge", "church_tax")
INSURANCE_PARTS = ("pension", "health", "care", "unemployment")


def year_row(year, **amounts):
    return {"year": year, "taxes": {kind: str(amounts.get(kind, 0)) for kind in TAX_KINDS},
            "social_insurance": {part: str(amounts.get(part, 0)) for part in INSURANCE_PARTS}}


def tax_result(*rows, charges="0"):
    totals = year_row(None)
    for section in ("taxes", "social_insurance"):
        totals[section] = {kind: str(sum(float(row[section][kind]) for row in rows)) for kind in totals[section]}
    return {"currency": "EUR", "period": {"start": f"{rows[0]['year']}-01-01", "end": f"{rows[-1]['year']}-12-31"},
            "private_sale_gains_label": "crypto gains", "rows": list(rows), "totals": {**totals, "tax_office_charges": charges},
            "breakdowns": {"by_kind": [], "social_insurance": []}}


def clashes_in_ring(hues):
    ring = list(zip(hues, hues[1:] + hues[:1])) if len(hues) > 2 else list(zip(hues, hues[1:]))
    return [pair for pair in ring if frozenset(pair) in CLASHES]


class ColorTests(unittest.TestCase):
    def test_tax_parts_never_touch_in_clashing_colors_whichever_optional_parts_are_zero(self):
        hues = [part[0] for part in TAX_PARTS]
        salary, investments, surcharges = hues[:3]
        for dropped in ((), (investments,), (surcharges,), (investments, surcharges), (salary, investments, surcharges)):
            self.assertEqual(clashes_in_ring([hue for hue in hues if hue not in dropped]), [], dropped)

    def test_insurance_parts_never_clash_with_one_part_missing(self):
        hues = [INSURANCE_HUES[part] for part in INSURANCE_PARTS]
        for dropped in (None, *hues):
            self.assertEqual(clashes_in_ring([hue for hue in hues if hue != dropped]), [], dropped)
        self.assertEqual(clashes_in_ring(hues + [INSURANCE_HUES["other"]]), [])

    def test_colors_that_may_touch_in_any_order_have_no_clash(self):
        self.assertFalse([pair for pair in combinations(ANY_NEIGHBOURS, 2) if frozenset(pair) in CLASHES])
        self.assertLessEqual(set(MONEY_USE_HUES["where_pay_went"].values()), set(ANY_NEIGHBOURS))

    def test_every_color_is_a_documented_hue_used_once_per_chart(self):
        hues = [part[0] for part in TAX_PARTS]
        self.assertEqual(len(set(hues)), len(hues))
        self.assertLessEqual(set(hues) | set(INSURANCE_HUES.values()), set(HUES))


class NumberLabelTests(unittest.TestCase):
    def test_value_labels_are_short(self):
        self.assertEqual([compact(value) for value in (922.1, 9500, 60349, 1250000, -27666.42)],
                         ["922", "9,500", "60.3K", "1.25M", "\u221227.7K"])

    def test_axis_ticks_share_one_style(self):
        self.assertEqual([tick_label(value, 60000) for value in (0, 2500, 20000, -20000)], ["0", "2.5K", "20K", "\u221220K"])
        self.assertEqual([tick_label(value, 8000) for value in (0, 2000, 8000)], ["0", "2,000", "8,000"])
        self.assertEqual(tick_label(1500000, 2000000), "1.5M")


class TaxChartTests(unittest.TestCase):
    ROWS = (year_row(2023, income_tax_on_salary=1000, solidarity_surcharge=10, pension=300, health=200, care=50, unemployment=40),
            year_row(2024, income_tax_on_salary=1200, tax_on_investment_income=80, income_tax_on_private_sale_gains=20,
                     solidarity_surcharge=12, pension=310, health=210, care=55, unemployment=45))

    def test_three_charts_with_the_same_color_for_a_part(self):
        by_kind, by_year, insurance = charts_for(tax_result(*self.ROWS))
        self.assertEqual([chart["name"] for chart in (by_kind, by_year, insurance)],
                         ["taxes-and-insurance-by-kind", "taxes-and-insurance-by-year", "social-insurance-by-part"])
        self.assertEqual([(item["label"], item["amount"]) for item in by_kind["slices"]][:3],
                         [("Income tax on salary", 2200.0), ("Tax on investment income and crypto gains", 100.0), ("Solidarity surcharge", 22.0)])
        colors = {item["label"]: item["hue"] for item in by_kind["slices"]}
        self.assertEqual({item["label"]: item["hue"] for item in by_year["series"]}, colors)
        self.assertEqual([(item["label"], item["hue"]) for item in insurance["slices"]],
                         [(label, colors[label]) for label in ("Pension insurance", "Health insurance", "Long-term care insurance", "Unemployment insurance")])

    def test_years_are_stacked_by_part_and_a_part_that_is_zero_everywhere_is_left_out(self):
        by_year = charts_for(tax_result(*self.ROWS))[1]
        self.assertEqual(by_year["categories"], ["2023", "2024"])
        values = {item["label"]: item["values"] for item in by_year["series"]}
        self.assertEqual(values["Tax on investment income and crypto gains"], [0.0, 100.0])
        self.assertEqual(values["Pension insurance"], [300.0, 310.0])
        self.assertEqual(len(by_year["series"]), 7)
        salary_only = charts_for(tax_result(year_row(2024, income_tax_on_salary=1, pension=1)))[1]
        self.assertEqual([item["label"] for item in salary_only["series"]], ["Income tax on salary", "Pension insurance"])

    def test_label_names_the_kinds_that_are_present(self):
        def labels(**amounts):
            return [item["label"] for item in charts_for(tax_result(year_row(2024, pension=1, **amounts)))[0]["slices"]]

        self.assertEqual(labels(income_tax_on_private_sale_gains=5), ["Income tax on crypto gains", "Pension insurance"])
        self.assertEqual(labels(tax_on_investment_income=5), ["Tax on investment income (flat 25%)", "Pension insurance"])
        self.assertEqual(labels(solidarity_surcharge=5, church_tax=5), ["Solidarity surcharge and church tax", "Pension insurance"])
        self.assertEqual(labels(church_tax=5), ["Church tax", "Pension insurance"])

    def test_charges_outside_the_chart_are_noted(self):
        self.assertEqual(charts_for(tax_result(*self.ROWS))[0]["notes"], [])
        note = charts_for(tax_result(*self.ROWS, charges="25.5"))[0]["notes"][0]
        self.assertIn("EUR 25.50", note)


def in_progress(year, brokers=(), payroll=None):
    """A year without an assessment, as tax_breakdown.py reports it: brokers as (provider, through, net tax withheld)."""
    found = {"year": year, "brokers": [{"provider": provider, "through": through, "net_withheld": amount} for provider, through, amount in brokers]}
    return {**found, "payroll": payroll} if payroll else found


BROKER_NOTE = ("Forecast, shown lighter: 2025 has no assessment yet. Its bar holds only what was withheld so far: EUR 90.50 of tax that "
               "Broker took to 14 Dec 2025, solidarity surcharge included. Salary tax and social insurance are missing until the year's "
               "payroll certificate is in the files.")


class TaxForecastTests(unittest.TestCase):
    def result(self, *years):
        return {**tax_result(*TaxChartTests.ROWS), "years_in_progress": list(years)}

    def test_a_year_in_progress_is_a_lighter_bar_after_the_assessed_years(self):
        by_kind, by_year, insurance = charts_for(self.result(in_progress(2025, [("Broker", "2025-12-14", "90.50")])))
        self.assertEqual((by_year["categories"], by_year["forecast"]), (["2023", "2024", "2025"], ["2025"]))
        values = {item["label"]: item["values"] for item in by_year["series"]}
        self.assertEqual(values["Tax on investment income and crypto gains"], [0.0, 100.0, 90.5])
        self.assertEqual(values["Income tax on salary"], [1000.0, 1200.0, 0.0])
        self.assertEqual(by_year["notes"], [BROKER_NOTE])

    def test_a_forecast_is_in_no_total_and_in_neither_pie(self):
        plain, marked = charts_for(self.result()), charts_for(self.result(in_progress(2025, [("Broker", "2025-12-14", "90.50")])))
        self.assertEqual((marked[0], marked[2]), (plain[0], plain[2]))
        self.assertEqual((plain[1]["categories"], plain[1]["forecast"], plain[1]["notes"]), (["2023", "2024"], [], []))

    def test_a_payroll_certificate_fills_the_bar_with_what_was_withheld(self):
        payroll = {"gross_pay": "9000", "wage_tax_withheld": "1100", "wage_surcharge_withheld": "11",
                   "social_insurance": {"pension": "320", "health": "215", "care": "56", "unemployment": "46"}}
        row = forecast_rows(self.result(in_progress(2025, [("Broker", "2025-12-14", "90.50"), ("Bank", "2025-11-30", "9.50")], payroll)))[0]
        self.assertEqual((row["taxes"]["income_tax_on_salary"], row["taxes"]["solidarity_surcharge"], row["taxes"]["tax_on_investment_income"]), (1100.0, 11.0, 100.0))
        self.assertEqual((row["social_insurance"], row["gross_pay"]), ({"pension": 320.0, "health": 215.0, "care": 56.0, "unemployment": 46.0}, "9000"))
        self.assertEqual(row["note"], "Forecast, shown lighter: 2025 has no assessment yet. Its bar holds only what was withheld so far: wage tax and social "
                                      "insurance from the payroll certificate and EUR 100.00 of tax that Bank and Broker took to 14 Dec 2025, "
                                      "solidarity surcharge included.")

    def test_a_year_with_nothing_above_zero_has_no_bar(self):
        # Brokers gave back more than they took, and a year known only by a prepayment.
        self.assertEqual(forecast_rows(self.result(in_progress(2025, [("Broker", "2025-12-14", "-12.00")]), in_progress(2026))), [])
        self.assertEqual(forecast_rows(tax_result(*TaxChartTests.ROWS)), [])  # a result saved before years in progress existed


class MoneyUseChartTests(unittest.TestCase):
    RESULT = {"currency": "EUR", "period": {"start": "2023-01-01", "end": "2024-12-31"}, "breakdowns": {
        "where_pay_went": [{"label": "Purchases", "amount": "350.00"}, {"label": "Income tax", "amount": "150.00"}],
        "social_insurance": [{"label": "Pension", "amount": "90.00"}, {"label": "Health", "amount": "70.00"}]}}

    def test_two_pies_and_a_part_keeps_its_color_when_another_part_is_missing(self):
        where, insurance = charts_for(self.RESULT)
        self.assertEqual((where["name"], where["title"]), ("where-pay-went", "Where pay went, 2023 to 2024"))
        self.assertEqual([(item["label"], item["hue"], item["amount"]) for item in where["slices"]],
                         [("Purchases", "blue", 350.0), ("Income tax", "yellow", 150.0)])
        self.assertEqual([item["hue"] for item in insurance["slices"]], ["yellow", "violet"])

    def test_more_than_five_parts_fold_the_smallest_into_other(self):
        items = [{"label": f"Part {number}", "amount": str(number)} for number in range(1, 8)]
        slices = labeled_slices(items, {})
        self.assertEqual([item["label"] for item in slices], ["Part 4", "Part 5", "Part 6", "Part 7", "Other"])
        self.assertEqual((slices[-1]["amount"], slices[-1]["hue"]), (6.0, "other"))
        self.assertEqual([item["hue"] for item in slices[:4]], list(ANY_NEIGHBOURS[:4]))


class ComparisonChartTests(unittest.TestCase):
    PRICES = [("2024-01-02", "10"), ("2024-01-31", "12"), ("2024-02-29", "15"), ("2024-03-28", "20")]

    def result(self, asset):
        events = [deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", asset, "90", "-900")]
        return compare(model(events, self.PRICES, {asset: {"price": "20", "category": "equities", "tax_class": "equity_fund"}}), None)

    def test_gain_lines_for_both_sides(self):
        chart = charts_for(self.result("FUND"))[0]
        self.assertEqual((chart["name"], chart["kind"], chart["x"]), ("gain-by-month", "line", ["2024-01-31", "2024-02-29", "2024-03-28"]))
        self.assertEqual([(item["label"], item["hue"], item["values"]) for item in chart["series"]],
                         [("You", "blue", [180.0, 450.0, 900.0]), ("Fund", "orange", [180.0, 450.0, 900.0])])
        self.assertIn("before tax", chart["subtitle"])
        self.assertEqual([item["return"] for item in chart["series"]], ["+90.0% in this period", "+90.0% in this period"])
        self.assertEqual(chart["notes"], [RETURN_NOTE])

    def test_unknown_months_are_gaps_with_a_note(self):
        chart = charts_for(self.result("A"))[0]
        self.assertEqual(chart["series"][0]["values"], [None, None, 900.0])
        self.assertEqual(chart["notes"], ["Your line has gaps: no known value at 2 of 3 month ends (broker: no price within 7 days for A, 2 times).", RETURN_NOTE])

    def test_gain_by_group_bars_are_colored_by_sign_and_end_with_both_totals(self):
        result = self.result("FUND")
        result["gain_by_group"] = {"basis": "after_tax", "total": "700.00", "benchmark_gain": "900.00",
                                   "parts": [{"group": "ETFs", "amount": "900.00"}, {"group": "Taxes", "amount": "-200.00"}]}
        bars = charts_for(result)[1]
        self.assertEqual((bars["name"], bars["kind"]), ("gain-by-group", "bars"))
        self.assertEqual([(row["label"], row["value"], row["hue"]) for row in bars["bars"]], [("ETFs", 900.0, "aqua"), ("Taxes", -200.0, "red")])
        self.assertEqual([(row["label"], row["value"], row["hue"]) for row in bars["totals"]],
                         [("You in total", 700.0, "blue"), ("Benchmark in total", 900.0, "orange")])
        self.assertEqual(bars["notes"][0], "Benchmark: Fund.")
        self.assertIn("after taxes paid so far", bars["subtitle"])

    def test_results_without_charts_are_rejected(self):
        old_result = self.result("FUND")
        del old_result["month_end_series"]
        for result in (old_result, {"rows": []}):
            with self.assertRaises(InputError):
                charts_for(result)


FORECAST = {"assessed_through": 2023, "from": "2024-01-01", "years": [2024], "tax_so_far": "-50.00"}
FORECAST_NOTE = "Forecast, shown lighter: tax for 2024 has no assessment yet, so the EUR 50.00 that banks and brokers took can still change."
LINE_FORECAST_NOTE = FORECAST_NOTE.replace("shown lighter", "shown dotted")  # your line's forecast part is dotted, a bar's is lighter


def with_forecast(result, forecast=-50, taxes=-200, start="2024-02-01"):
    """A comparison whose tax from start on has no assessment yet, and whose Taxes part holds that much forecast tax."""
    result["forecast"] = {**FORECAST, "from": start, "tax_so_far": f"{forecast:.2f}"}
    result["gain_by_group"] = {**result["gain_by_group"], "basis": "after_tax", "total": "700.00", "benchmark_gain": "900.00", "parts": [
        {"group": "ETFs", "amount": "900.00", "items": [{"label": "Fund", "amount": "900.00"}]},
        {"group": "Taxes", "amount": f"{taxes:.2f}", "forecast": f"{forecast:.2f}", "items": [
            {"label": "Broker", "amount": f"{taxes - forecast:.2f}"}, {"label": "Broker, forecast", "amount": f"{forecast:.2f}", "forecast": True}]}]}
    return result


class ForecastChartTests(unittest.TestCase):
    def result(self):
        events = [deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "FUND", "90", "-900")]
        return compare(model(events, ComparisonChartTests.PRICES, {"FUND": {"price": "20", "category": "equities", "tax_class": "equity_fund"}}), None)

    def test_your_line_is_a_forecast_from_its_first_day_and_the_benchmark_has_none(self):
        line = charts_for(with_forecast(self.result()))[0]
        self.assertEqual([item.get("forecast_from") for item in line["series"]], ["2024-02-01", None])
        self.assertEqual(line["notes"], [LINE_FORECAST_NOTE, RETURN_NOTE])

    def test_the_taxes_bar_names_its_forecast_end_and_no_other_bar_does(self):
        bars = charts_for(with_forecast(self.result()))[1]
        self.assertEqual([(row["label"], row.get("forecast")) for row in bars["bars"]], [("ETFs", None), ("Taxes", -50.0)])
        self.assertTrue(all("forecast" not in row for row in bars["totals"]))
        self.assertEqual(bars["notes"][-1], FORECAST_NOTE)

    def test_a_forecast_that_is_no_piece_of_its_bar_is_not_drawn(self):
        # A refund in the open year inside a part that is a cost, and a forecast larger than its bar.
        for forecast, taxes in ((50, -200), (-300, -200)):
            bars = charts_for(with_forecast(self.result(), forecast, taxes))[1]
            self.assertNotIn("forecast", bars["bars"][1], (forecast, taxes))

    def test_the_note_names_the_years_and_what_was_taken_or_returned(self):
        open_years = {**FORECAST, "years": [2024, 2025]}
        self.assertEqual(forecast_note("EUR", open_years, -1234.5),
                         "Forecast, shown lighter: tax for 2024 to 2025 has no assessment yet, so the EUR 1,234.50 that banks and brokers took can still change.")
        self.assertIn("EUR 12.00 that banks and brokers returned", forecast_note("EUR", FORECAST, 12))
        self.assertEqual(forecast_note("EUR", FORECAST, 0), "Forecast, shown lighter: tax for 2024 has no assessment yet.")
        self.assertEqual(forecast_note("EUR", FORECAST, 0, shown="dotted"), "Forecast, shown dotted: tax for 2024 has no assessment yet.")

    def test_a_comparison_without_a_forecast_has_no_forecast_part_and_no_note(self):
        line, bars, *_ = charts_for(self.result())
        self.assertTrue(all("forecast_from" not in item for item in line["series"]))
        self.assertTrue(all("forecast" not in row for row in bars["bars"]))
        self.assertFalse(any("Forecast" in note for note in line["notes"] + bars["notes"]))

    def test_the_lighter_color_is_the_hue_mixed_with_white(self):
        self.assertEqual(light("blue"), "#9dc4f1")  # 55% of the way from #257de0 to white: 37 to 157, 125 to 196, 224 to 241
        for hue, color in HUES.items():
            self.assertTrue(all(int(light(hue)[at:at + 2], 16) > int(color[at:at + 2], 16) for at in (1, 3, 5)), hue)


def held(*kinds, account="broker", label="Broker"):
    """A result with one account that holds these (kind, value) pairs, as the engine reports it."""
    return {"currency": "EUR", "period": {"start": "2024-01-02", "valuation_date": "2024-03-05"}, "actual": {"held_by_account": [
        {"account": account, "label": label, "value": f"{sum(float(value) for _, value in kinds):.2f}",
         "kinds": [{"kind": kind, "value": value, "items": [{"label": f"{kind} item", "value": value}]} for kind, value in kinds]}]}}


def held_pies(result):
    return [held_pie(result, account) for account in held_accounts(result)]


class HeldPieTests(unittest.TestCase):
    def test_a_comparison_gets_a_pie_for_each_account_that_holds_something(self):
        events = [deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "FUND", "90", "-900")]
        prices = [("2024-01-02", "10"), ("2024-03-05", "20")]
        result = compare(model(events, prices, {"FUND": {"price": "20", "category": "equities", "tax_class": "equity_fund"}}), None)
        charts = charts_for(result)
        self.assertEqual([chart["name"] for chart in charts], ["gain-by-month", "gain-by-group", "held-broker"])
        pie = charts[2]
        self.assertEqual((pie["kind"], pie["title"], pie["subtitle"]),
                         ("pie", "What broker holds on 5 Mar 2024", "EUR, by kind of investment, cash included"))
        # 90 units at 20 are 1,800, and 100 of the 1,000 paid in stayed cash.
        self.assertEqual([(item["label"], item["amount"]) for item in pie["slices"]], [("Stocks and funds", 1800.0), ("Cash", 100.0)])
        self.assertEqual(pie["notes"], [])

    def test_a_kind_keeps_its_color_and_another_kind_gets_a_free_one(self):
        pie, = held_pies(held(("Cash", "500"), ("ETFs", "400"), ("Stocks", "300"), ("Crypto", "200"), ("Gold", "100")))
        self.assertEqual([(item["label"], item["hue"]) for item in pie["slices"]],
                         [("Cash", "blue"), ("ETFs", "aqua"), ("Stocks", "green"), ("Crypto", "red"), ("Gold", "yellow")])
        pie, = held_pies(held(("Gold", "500"), ("Cash", "100")))
        self.assertEqual([(item["label"], item["hue"]) for item in pie["slices"]], [("Gold", "yellow"), ("Cash", "blue")])

    def test_the_colors_of_kinds_may_all_touch(self):
        """The slices are in order of size, and the last touches the first, so any two kinds can be neighbours."""
        self.assertLessEqual(set(HELD_HUES.values()), set(ANY_NEIGHBOURS))
        self.assertEqual(len(set(HELD_HUES.values())), len(HELD_HUES))

    def test_cash_below_zero_is_not_a_slice_and_a_note_names_it(self):
        pie, = held_pies(held(("ETFs", "1000"), ("Cash", "-50")))
        self.assertEqual([(item["label"], item["amount"]) for item in pie["slices"]], [("ETFs", 1000.0)])
        self.assertEqual(pie["notes"], ["Cash of EUR \u221250.00 is below zero, so the pie leaves it out."])

    def test_no_pie_without_the_split_or_for_an_account_worth_nothing(self):
        saved_before = {"currency": "EUR", "period": {"valuation_date": "2024-03-05"}, "actual": {}}
        not_known = {**saved_before, "actual": {"held_by_account": None}}
        for result in (saved_before, not_known, held(("Cash", "0")), held(("ETFs", "100"), ("Cash", "-150"))):
            self.assertEqual(held_pies(result), [])

    def test_a_pie_past_the_last_export_says_what_it_stands_on(self):
        estimate = {**held(("ETFs", "100")), "valuation_basis": {"kind": "estimate", "ledger_through": "2024-03-01", "prices_as_of": "2024-03-05"}}
        pie, = held_pies(estimate)
        self.assertEqual(pie["notes"], ["Holdings and cash of the last export, which ends on 1 Mar 2024, taken as unchanged, at closing prices "
                                        "of 5 Mar 2024. Cash moves with transfers and interest, which come with the next export."])
        pie, = held_pies({**held(("ETFs", "100")), "valuation_basis": {"kind": "observed", "read_on": "2024-03-05"}})
        self.assertEqual(pie["notes"], ["As the broker's app showed it on 5 Mar 2024."])

    def test_an_asset_outside_the_accounts_joins_them_in_a_first_pie_of_everything(self):
        result = held(("ETFs", "400"), ("Cash", "100"))
        result["actual"]["held_by_account"] += held(("Cash", "50"), account="bank", label="Bank")["actual"]["held_by_account"]
        accounts = held_pies(result)
        self.assertEqual(len(accounts), 2)
        result["actual"]["other_assets"] = [{"label": "Flat", "kind": "Property", "value": "900.00", "basis": "its purchase price"}]
        pie, *others = held_pies(result)
        self.assertEqual(others, accounts)
        self.assertEqual((pie["name"], pie["title"]), ("held-everything", "What you hold on 5 Mar 2024"))
        self.assertEqual([(item["label"], item["amount"], item["hue"]) for item in pie["slices"]],
                         [("Property", 900.0, "yellow"), ("ETFs", 400.0, "aqua"), ("Cash", 150.0, "blue")])
        self.assertEqual(pie["notes"], ["Flat counts at its purchase price until you give a new value. It is in this pie only, not in your gain or the benchmarks."])

    def test_an_unknown_split_by_account_gives_no_pie_of_the_other_assets_alone(self):
        assets = [{"label": "Flat", "kind": "Property", "value": "900.00", "basis": "its purchase price"}]
        self.assertEqual(held_pies({"currency": "EUR", "period": {"valuation_date": "2024-03-05"}, "actual": {"held_by_account": None, "other_assets": assets}}), [])

    def test_the_file_is_named_after_the_account(self):
        pie, = held_pies(held(("Cash", "10"), account="Old_Broker/2", label="Old broker"))
        self.assertEqual((pie["name"], pie["title"]), ("held-old-broker-2", "What Old broker holds on 5 Mar 2024"))


if __name__ == "__main__":
    unittest.main()
