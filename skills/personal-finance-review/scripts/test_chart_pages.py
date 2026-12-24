"""Synthetic tests for the interactive pages; no personal records. They need only the standard library."""

import json
import re
import unittest
from pathlib import Path

from charts.pages import PLACEHOLDER, comparison_page_data, fill, pages_for, tax_page_data
from charts.style import HUES
from charts.style import light
from test_chart_specs import BROKER_NOTE, FORECAST_NOTE, LINE_FORECAST_NOTE, held, in_progress, tax_result, with_forecast, year_row

ROWS = (year_row(2023, income_tax_on_salary=1000, pension=300, health=200, care=50, unemployment=40),
        year_row(2024, income_tax_on_salary=1200, tax_on_investment_income=80, pension=310, health=210, care=55, unemployment=45))


def with_gross(result, *gross):
    for row, amount in zip(result["rows"], gross):
        row["gross_pay"], row["tax_office_charges"] = str(amount), "0"
    result["totals"]["gross_pay"] = str(sum(gross))
    return result


def embedded(html):
    found = re.search(r'<script type="application/json" id="data">(.*?)</script>', html, re.S)
    return json.loads(found.group(1))


class TaxPageTests(unittest.TestCase):
    def setUp(self):
        self.result = with_gross(tax_result(*ROWS, charges="25"), 10000, 12000)

    def test_one_page_for_a_tax_breakdown_and_none_for_other_results(self):
        self.assertEqual([page["name"] for page in pages_for(self.result)], ["taxes-and-insurance"])
        self.assertEqual(pages_for({"views": {}, "breakdowns": None}), [])
        self.assertEqual(pages_for({"breakdowns": {"where_pay_went": []}}), [])

    def test_years_and_all_years_carry_the_amounts_of_the_parts_present(self):
        data = tax_page_data(self.result)
        self.assertEqual([part["label"] for part in data["parts"]],
                         ["Income tax on salary", "Tax on investment income (flat 25%)", "Pension insurance", "Health insurance",
                          "Long-term care insurance", "Unemployment insurance"])
        self.assertEqual([(year["label"], year["amounts"], year["gross"]) for year in data["years"]],
                         [("2023", [1000.0, 0.0, 300.0, 200.0, 50.0, 40.0], 10000.0), ("2024", [1200.0, 80.0, 310.0, 210.0, 55.0, 45.0], 12000.0)])
        self.assertEqual((data["all"]["label"], data["all"]["amounts"][0], data["all"]["gross"], data["all"]["charges"]),
                         ("All years, 2023 to 2024", 2200.0, 22000.0, 25.0))

    def test_a_year_in_progress_is_a_forecast_year_after_the_assessed_ones(self):
        self.result["years_in_progress"] = [in_progress(2025, [("Broker", "2025-12-14", "90.50")])]
        data = tax_page_data(self.result)
        self.assertEqual([(year["label"], year.get("forecast")) for year in data["years"]], [("2023", None), ("2024", None), ("2025", True)])
        forecast = data["years"][-1]
        self.assertEqual((forecast["amounts"], forecast["gross"], forecast["note"]), ([0.0, 90.5, 0.0, 0.0, 0.0, 0.0], 0.0, BROKER_NOTE))
        self.assertEqual(data["all"]["amounts"][1], 80.0)  # the forecast is in no total
        self.assertTrue(data["subtitle"].endswith("A lighter bar is a forecast: a year with no assessment yet, with only what was withheld so far."))
        self.assertEqual([part["light"] for part in data["parts"]], [light(hue) for hue in ("blue", "aqua", "yellow", "violet", "magenta", "green")])

    def test_a_part_that_only_the_forecast_has_is_shown(self):
        result = with_gross(tax_result(year_row(2024, income_tax_on_salary=1200, pension=310)), 12000)
        self.assertEqual(len(tax_page_data(result)["parts"]), 2)
        result["years_in_progress"] = [in_progress(2025, [("Broker", "2025-12-14", "90.50")])]
        self.assertEqual([part["label"] for part in tax_page_data(result)["parts"]],
                         ["Income tax on salary", "Tax on investment income (flat 25%)", "Pension insurance"])

    def test_the_tax_page_draws_a_forecast_lighter_and_names_it(self):
        page = (Path(__file__).parent / "charts/tax_page.html").read_text(encoding="utf-8")
        self.assertIn("const colorOf = (selection, part) => selection.forecast ? part.light : part.color;", page)
        self.assertIn("const color = colorOf(year, data.parts[part]);", page)
        self.assertIn('shape.setAttribute("fill", colorOf(selection, info));', page)
        self.assertIn('yearTitle(selection.label) + (selection.forecast ? ", forecast" : "")', page)
        notes = page[page.index("  showNotes([\n"):]
        self.assertLess(notes.index("selection.note,"), notes.index("selection.employer_paid ?"))
        self.assertNotIn("forecast", tax_page_data(self.result)["subtitle"])
        self.assertTrue(all("forecast" not in year for year in tax_page_data(self.result)["years"]))

    def test_a_part_has_the_same_color_as_in_the_pictures(self):
        colors = {part["label"]: part["color"] for part in tax_page_data(self.result)["parts"]}
        self.assertEqual((colors["Income tax on salary"], colors["Pension insurance"]), (HUES["blue"], HUES["yellow"]))

    def test_page_holds_its_data_and_text_cannot_end_the_script(self):
        page = pages_for(self.result)[0]["html"]
        self.assertNotIn(PLACEHOLDER, page)
        self.assertEqual(embedded(page), tax_page_data(self.result))
        tricky = fill({"label": "</script><b>"})
        self.assertNotIn("</script><b>", tricky)
        self.assertEqual(embedded(tricky), {"label": "</script><b>"})

    def test_a_chosen_year_is_named_once(self):
        template = (Path(__file__).parent / "charts/tax_page.html").read_text(encoding="utf-8")
        self.assertIn('getElementById("split-title").hidden = index !== null', template)

    def test_the_share_of_gross_pay_sits_under_the_pie(self):
        template = (Path(__file__).parent / "charts/tax_page.html").read_text(encoding="utf-8")
        self.assertLess(template.index('id="pie"'), template.index('id="split-summary"'))
        self.assertIn("selection.gross ? `${share(total, selection.gross)} of gross pay", template)

    def test_a_chosen_year_is_left_out_where_the_selector_shows_it(self):
        charts = Path(__file__).parent / "charts"
        tax, comparison = ((charts / name).read_text(encoding="utf-8") for name in ("tax_page.html", "comparison_page.html"))
        self.assertIn('embedded ? data.year_title.replace(", {year}", "")', tax)
        self.assertIn("gap.slice(label.length + 1)", tax)
        self.assertIn("const withPeriod = (text, label) => label === chosenLabel ? text", comparison)
        self.assertNotIn("${data.line.title}, ${kinds.label}", comparison)
        self.assertLess(comparison.index('id="chosen-year"'), comparison.index('id="policy"'))
        self.assertIn('choice.investments === 0 ? "All years" : choice.label', comparison)
        self.assertIn("embedded ? data.all_title : data.title", tax)

    def test_charts_are_drawn_at_their_width_on_screen(self):
        """A chart drawn at a fixed width and shrunk to a phone's would have labels of about 4px."""
        charts = Path(__file__).parent / "charts"
        for name in ("tax_page.html", "comparison_page.html"):
            page = (charts / name).read_text(encoding="utf-8")
            self.assertNotRegex(page, r"const W = \d", name)
            self.assertIn("getBoundingClientRect().width", page, name)
            self.assertIn("new ResizeObserver", page, name)
            self.assertIn("@media (max-width: 480px)", page, name)

    def test_the_comparison_page_describes_itself_without_personal_data(self):
        """A Claude artifact needs this tag; it is the same for everyone, so it holds no names or amounts."""
        page = (Path(__file__).parent / "charts/comparison_page.html").read_text(encoding="utf-8")
        tag = page[page.index("</title>"):page.index("<style>")]
        self.assertIn('<meta name="claude:search" content="A personal finance page', tag)
        self.assertNotRegex(tag, r"\d")

    def test_the_period_is_chosen_in_one_picker(self):
        """A select opens the phone's own scrolling list of years; a row of buttons took several lines."""
        page = (Path(__file__).parent / "charts/comparison_page.html").read_text(encoding="utf-8")
        self.assertIn('<label class="label" for="periods">Period</label><select id="periods"></select>', page)
        self.assertIn('picker.addEventListener("change", () => selectChoice(Number(picker.value)))', page)
        self.assertNotIn("periodButtons", page)

    def test_a_tap_shows_a_month_end_and_only_a_mouse_gets_bar_tips(self):
        charts = Path(__file__).parent / "charts"
        comparison = (charts / "comparison_page.html").read_text(encoding="utf-8")
        self.assertIn('hit.addEventListener("pointerdown", point)', comparison)
        self.assertNotIn('"mousemove"', comparison)
        self.assertNotIn('"mousemove"', (charts / "tax_page.html").read_text(encoding="utf-8"))

    def test_no_total_tiles_above_the_chart(self):
        template = (Path(__file__).parent / "charts/tax_page.html").read_text(encoding="utf-8")
        self.assertNotIn('id="overall"', template)
        self.assertNotIn("Taxes paid", template)

    def test_parts_name_their_section_and_the_employer_share(self):
        self.result["totals"]["employer_paid"] = {"pension": "610", "health": "400"}
        data = tax_page_data(self.result)
        self.assertEqual([part["section"] for part in data["parts"]],
                         ["taxes", "taxes", "social_insurance", "social_insurance", "social_insurance", "social_insurance"])
        self.assertEqual(data["all"]["employer_paid"], 1010.0)
        self.assertEqual(data["all"]["employer_parts"], [{"label": "Pension insurance", "amount": 610.0},
                                                         {"label": "Health insurance", "amount": 400.0}])
        self.assertIsNone(data["context"])

    def test_page_loads_nothing_from_the_internet(self):
        page = pages_for(self.result)[0]["html"]
        self.assertNotRegex(page, r"(src|href)=\"https?:")
        self.assertNotIn("import(", page)


if __name__ == "__main__":
    unittest.main()


class ComparisonPageTests(unittest.TestCase):
    def result(self, with_groups=True):
        from portfolio.compare import compare
        from portfolio_fixtures import deposit, model, trade
        prices = [("2024-01-02", "10"), ("2024-01-31", "12"), ("2024-02-29", "20")]
        data = model([deposit("2024-01-02", "1000"), trade("2024-01-02", "buy", "FUND", "90", "-900")], prices,
                     {"FUND": {"price": "20", "category": "equities", "tax_class": "equity_fund", "label": "World <fund>"}})
        if with_groups:
            data["actual"]["asset_groups"] = {"FUND": "ETFs"}
        result = compare(data, None)
        if not with_groups:
            result.pop("gain_by_group")
        return result

    def test_a_comparison_gets_one_page_and_one_without_gain_by_kind_gets_none(self):
        self.assertEqual([page["name"] for page in pages_for(self.result())], ["comparison"])
        self.assertEqual(pages_for(self.result(with_groups=False)), [])

    def test_page_has_both_lines_and_each_kind_with_what_is_inside(self):
        data = comparison_page_data(self.result())
        self.assertEqual([item["label"] for item in data["line"]["series"]], ["You", "Fund"])
        self.assertEqual(data["line"]["dates"], ["2024-01-31", "2024-02-29"])
        etfs = data["kinds"]["periods"][0]["parts"][0]
        self.assertEqual((etfs["label"], etfs["amount"], etfs["color"]), ("ETFs", 900.0, HUES["aqua"]))
        self.assertEqual(etfs["items"], [{"label": "World <fund>", "amount": 900.0}])
        self.assertEqual([item["label"] for item in data["kinds"]["periods"][0]["totals"]], ["You in total", "Benchmark in total"])
        self.assertEqual(data["kinds"]["benchmark_label"], "Fund")

    def test_page_shows_what_each_account_holds_as_a_pie_and_a_table(self):
        result = self.result()
        account, = comparison_page_data(result)["held"]
        # 90 units at 20 are 1,800, and 100 of the 1,000 paid in stayed cash.
        self.assertEqual((account["title"], account["subtitle"], account["total"], account["notes"]),
                         ("What broker holds on 29 Feb 2024", "EUR, by kind of investment, cash included", 1900.0, []))
        self.assertEqual(account["slices"], [{"label": "ETFs", "amount": 1800.0, "color": HUES["aqua"], "ink": "#ffffff"},
                                             {"label": "Cash", "amount": 100.0, "color": HUES["blue"], "ink": "#ffffff"}])
        self.assertEqual(account["rows"], [
            {"label": "ETFs", "amount": 1800.0, "share": 94.7, "color": HUES["aqua"], "items": [{"label": "World <fund>", "amount": 1800.0}]},
            {"label": "Cash", "amount": 100.0, "share": 5.3, "color": HUES["blue"], "items": []}])
        html = pages_for(result)[0]["html"]
        self.assertIn('<section class="card" id="held" aria-label="What you hold" hidden></section>', html)
        self.assertEqual(embedded(html)["held"], [account])

    def test_cash_below_zero_is_a_row_of_the_table_but_not_a_slice(self):
        result = {**self.result(), "actual": held(("ETFs", "1000"), ("Gold", "50"), ("Cash", "-50"))["actual"]}
        account, = comparison_page_data(result)["held"]
        self.assertEqual([item["label"] for item in account["slices"]], ["ETFs", "Gold"])
        self.assertEqual([(row["label"], row["amount"], row["share"], row["color"]) for row in account["rows"]],
                         [("ETFs", 1000.0, 100.0, HUES["aqua"]), ("Gold", 50.0, 5.0, HUES["yellow"]), ("Cash", -50.0, -5.0, HUES["other"])])
        self.assertEqual(account["notes"], ["Cash of EUR \u221250.00 is below zero, so the pie leaves it out."])
        self.assertEqual(account["slices"][1]["ink"], "#0b0b0b")  # a label inside yellow is dark

    def test_an_asset_outside_the_accounts_is_a_row_with_its_share_of_everything(self):
        actual = held(("ETFs", "300"), ("Cash", "100"))["actual"]
        actual["other_assets"] = [{"label": "Flat", "kind": "Property", "value": "600.00", "basis": "its purchase price"}]
        basis = {"kind": "observed", "read_on": "2024-02-29"}
        found, account = comparison_page_data({**self.result(), "actual": actual, "valuation_basis": basis})["held"]
        self.assertEqual((found["title"], found["total"]), ("What you hold on 29 Feb 2024", 1000.0))
        self.assertEqual([(row["label"], row["share"], [item["label"] for item in row["items"]]) for row in found["rows"]],
                         [("Property", 60.0, ["Flat"]), ("ETFs", 30.0, ["ETFs item"]), ("Cash", 10.0, [])])
        self.assertEqual((account["total"], [(row["label"], row["share"]) for row in account["rows"]]), (400.0, [("ETFs", 75.0), ("Cash", 25.0)]))
        # What both pies stand on is said once, under the first.
        self.assertEqual((len(found["notes"]), account["notes"]), (2, []))

    def test_a_comparison_without_the_split_by_account_keeps_its_page(self):
        result = self.result()
        del result["actual"]["held_by_account"]
        self.assertEqual(comparison_page_data(result)["held"], [])
        self.assertEqual([page["name"] for page in pages_for(result)], ["comparison"])

    def test_what_an_account_holds_shows_with_all_years_and_the_last_period_only(self):
        """It is of the valuation date, so under an earlier year it would show holdings that year never had."""
        page = (Path(__file__).parent / "charts/comparison_page.html").read_text(encoding="utf-8")
        chosen = page[page.index("function selectPeriod("):page.index("function drawHeld(")]
        self.assertIn('document.getElementById("held").hidden = !data.held.length || (index !== 0 && index !== data.kinds.periods.length - 1);', chosen)
        self.assertLess(page.index("\ndrawHeld();"), page.index("\nselectChoice(0);"))

    def test_a_forecast_is_dotted_in_your_line_and_lighter_in_the_taxes_bar_and_its_items(self):
        data = comparison_page_data(with_forecast(self.result()))
        you, benchmark = data["line"]["series"]
        self.assertEqual(you["forecast_from"], "2024-02-01")
        self.assertNotIn("forecast_from", benchmark)
        self.assertNotIn("light", you, "a lighter color now means a line that is not the chosen one")
        etfs, taxes = data["kinds"]["periods"][0]["parts"]
        self.assertNotIn("forecast", etfs)
        self.assertEqual((taxes["forecast"], taxes["light"]), (-50.0, light("red")))
        self.assertEqual(taxes["items"], [{"label": "Broker", "amount": -150.0}, {"label": "Broker, forecast", "amount": -50.0, "color": light("red")}])

    def test_the_forecast_note_shows_only_with_a_period_that_has_a_forecast(self):
        result = with_forecast(self.result())
        result["gain_by_group"]["years"] = [{**result["gain_by_group"], "label": "2023", "start": None, "end": "2024-01-31",
                                             "parts": [{"group": "ETFs", "amount": "900.00", "items": []}]}]
        data = comparison_page_data(result)
        self.assertEqual(data["line"]["forecast_note"], LINE_FORECAST_NOTE)
        self.assertEqual([period["forecast_note"] for period in data["kinds"]["periods"]], [FORECAST_NOTE, None])
        for note in (FORECAST_NOTE, LINE_FORECAST_NOTE):
            self.assertNotIn(note, data["line"]["notes"] + data["kinds"]["notes"])
        page = pages_for(result)[0]["html"]
        self.assertIn('showNote("line-forecast", forecast ? full.forecast_note : null);', page)
        self.assertIn('showNote("kinds-forecast", kinds.forecast_note);', page)
        self.assertIn('draw(Math.max(first - 1, 0), days.length, true);', page)
        self.assertIn('...(dotted ? { "stroke-dasharray": "0.1 5" } : {})', page)
        self.assertIn('mark.className = "key dotted";', page)
        self.assertIn('fill: item.forecast ? item.light : item.color', page)

    def test_a_line_can_be_chosen_in_both_line_charts_and_the_others_turn_light(self):
        page = pages_for(self.result())[0]["html"]
        lines = page[page.index("function drawLines("):page.index("let clearLong")]
        long_run = page[page.index("function drawLongRun("):page.index("function fillLongTable(")]
        for which, script in (("lines", lines), ("long", long_run)):
            self.assertIn(f"chosen.{which} = chosen.{which} === at ? null : at;", script, "a second click shows all again")
            self.assertIn(f'showChosen("{which}", groups, dots, keys, guide);', script)
            self.assertIn("legendKey(legend, ", script)
            self.assertIn("chooseByMouse(hit, ", script)
        self.assertIn('showChosen("lines", groups, dots, keys, guide);\n}', lines, "a redraw keeps the chosen line")
        self.assertIn("  show();\n}", long_run, "a redraw keeps the chosen line and its numbers")
        self.assertIn("svg .faded { opacity: 0.22; }", page)
        self.assertEqual(page.count('<p class="hint">Click a line or its name to show it in full color. Click it again to show all.</p>'), 2)
        self.assertIn("if (at !== null) front.before(groups[at]);", page, "the chosen line is drawn over the others")

    def test_the_long_run_shows_the_insight_tabs_years_and_all_of_them_in_the_popup(self):
        page = pages_for(self.result())[0]["html"]
        self.assertIn("graphs.follow((years) => { longYears = years; clearLong(); drawLongCard(); });", page)
        self.assertIn("graphs.zoomButton(data.long_run.title, make, back)", page)
        self.assertIn("let longYears = Infinity;", page, "a page without an Insight tab has no buttons, so it shows all years")
        self.assertIn("100 * value / item.values[from]", page, "each line starts at 1x where the years on show start")

    def test_the_dialog_explains_a_forecast_only_when_there_is_one(self):
        def titles(result):
            return [section["title"] for section in comparison_page_data(result)["explainer"]["sections"]]

        self.assertEqual(titles(with_forecast(self.result()))[3:5], ["Taxes", "Forecast, the dotted and lighter parts"])
        self.assertNotIn("Forecast, the dotted and lighter parts", titles(self.result()))
        self.assertIsNone(comparison_page_data(self.result())["line"]["forecast_note"])

    def test_each_period_names_both_returns(self):
        data = comparison_page_data(self.result())
        # 1,000 paid in on 2 January is worth 1,900 on 29 February: +90% in under a year, so not a yearly rate.
        self.assertEqual(data["kinds"]["periods"][0]["returns"], ["+90.0% in this period", "+90.0% in this period"])
        self.assertEqual(data["line"]["notes"], [])

    def test_how_gains_are_counted_opens_in_a_dialog_with_an_example_for_each_rule(self):
        result = self.result()
        found = comparison_page_data(result)["explainer"]
        titles = [section["title"] for section in found["sections"]]
        self.assertEqual(titles[:4], ["Gain", "Net money paid in", "Selling and buying again", "Taxes"])
        self.assertIn("Percent beside each name", titles)
        self.assertTrue(all(section["text"] and section["example"] for section in found["sections"]))
        self.assertIn("Fund gets the same money", found["sections"][4]["text"])
        self.assertIn("added back", found["sections"][3]["text"])
        html = pages_for(result)[0]["html"]
        self.assertEqual(html.count("data-help"), 3)
        self.assertIn('<dialog id="help"', html)

    def test_after_tax_explains_tax_paid_on_its_day(self):
        from charts.explainer import explainer
        taxes = explainer("after_tax", "EUR", "Plan")["sections"][3]
        self.assertIn("on the day it is paid", taxes["text"])
        self.assertIn("+2,000 EUR", taxes["example"])

    def test_names_cannot_end_the_data_block(self):
        html = pages_for(self.result())[0]["html"]
        self.assertNotIn("World <fund>", html)
        self.assertNotIn(PLACEHOLDER, html)
        self.assertEqual(embedded(html)["kinds"]["periods"][0]["parts"][0]["items"][0]["label"], "World <fund>")

    def test_policy_notes_are_sorted_and_checked(self):
        from finance_checks import InputError
        note = {"year": 2024, "area": "taxes", "title": "A <new> rule", "effect": "It costs more.", "source": "https://example.org/a"}
        policy = {"title": "Policy", "checked_on": "2026-01-01", "notes": [note, {**note, "year": 2023, "status": "proposal"}]}
        self.assertIsNone(comparison_page_data(self.result())["policy"])
        html = pages_for(self.result(), policy=policy)[0]["html"]
        self.assertNotIn("<new>", html)
        self.assertEqual([(item["year"], item["proposal"]) for item in embedded(html)["policy"]["notes"]], [("2023", True), ("2024", False)])
        for change in ({"year": "2024"}, {"area": "other"}, {"title": ""}, {"source": "javascript:alert(1)"}, {"status": "maybe"}):
            with self.subTest(change=change), self.assertRaises(InputError):
                pages_for(self.result(), policy={**policy, "notes": [{**note, **change}]})

    def test_the_policy_notes_for_germany_are_valid(self):
        from pathlib import Path
        from charts.pages import policy_data
        raw = json.loads((Path(__file__).parents[1] / "references/policy-notes-germany.json").read_text(encoding="utf-8"))
        self.assertEqual(len(policy_data(raw)["notes"]), len(raw["notes"]))

    def test_one_period_selector_serves_both_tabs(self):
        from charts.pages import shared_periods
        kinds = [{"label": "All years, 2020 to 2026"}, {"label": "2020–2021"}, {"label": "2022"}, {"label": "2026"}]
        self.assertEqual(shared_periods(kinds, ["2019", "2020", "2021", "2022"]), [
            {"label": "All years", "investments": 0, "taxes": None},
            {"label": "2019", "investments": None, "taxes": "2019"},   # taxes only
            {"label": "2020", "investments": 1, "taxes": "2020"},      # a joined investment period
            {"label": "2021", "investments": 1, "taxes": "2021"},
            {"label": "2022", "investments": 2, "taxes": "2022"},
            {"label": "2026", "investments": 3, "taxes": None}])       # no assessment yet
        self.assertEqual(shared_periods(kinds, ["2022"], ["2027"])[-1], {"label": "2027", "investments": None, "taxes": None})  # policy notes only

    def test_the_period_selector_offers_a_forecast_tax_year(self):
        taxes = with_gross(tax_result(*ROWS), 10000, 12000)
        taxes["years_in_progress"] = [in_progress(2025, [("Broker", "2025-12-14", "90.50")]), in_progress(2026)]
        choices = {choice["label"]: choice["taxes"] for choice in comparison_page_data(self.result(), taxes)["shared_periods"]}
        self.assertEqual(choices, {"All years": None, "2023": "2023", "2024": "2024", "2025": "2025"})

    def test_gaps_reach_the_tax_page(self):
        taxes = with_gross(tax_result(*ROWS), 10000, 12000)
        taxes["gaps"] = ["2024, not declared: a small gain."]
        self.assertEqual(tax_page_data(taxes)["gaps"], ["2024, not declared: a small gain."])
        self.assertEqual(tax_page_data(with_gross(tax_result(*ROWS), 10000, 12000))["gaps"], [])

    def test_a_year_with_no_assessment_still_lists_its_own_notes(self):
        template = (Path(__file__).parent / "charts/tax_page.html").read_text(encoding="utf-8")
        missing = template[template.index("function chooseMissing"):]
        missing = missing[:missing.index("\n}\n")]
        self.assertIn("showNotes(notesOf(label))", missing)
        self.assertIn('data.gaps.filter((gap) => gap.startsWith(label + ","))', template)

    def test_side_notes_sit_in_the_bottom_list(self):
        template = (Path(__file__).parent / "charts/tax_page.html").read_text(encoding="utf-8")
        self.assertNotIn('id="context"', template)
        self.assertNotIn('id="note"', template)
        self.assertIn("Your employer paid another", template[template.index("function choose("):])
        self.assertIn('index === null || embedded', template)

    def test_undeclared_losses_reach_the_tax_page(self):
        taxes = with_gross(tax_result(*ROWS), 10000, 12000)
        taxes["undeclared_losses"] = [{"year": 2024, "kind": "Crypto", "amount": "-480.25", "detail": ""}]
        self.assertEqual(tax_page_data(taxes)["undeclared_losses"], [{"year": "2024", "kind": "Crypto", "amount": -480.25, "detail": ""}])

    def test_a_tax_breakdown_adds_a_taxes_tab_holding_the_tax_page(self):
        self.assertIsNone(comparison_page_data(self.result())["taxes_html"])
        taxes = with_gross(tax_result(*ROWS), 10000, 12000)
        pages = pages_for(self.result(), taxes)
        self.assertEqual([page["name"] for page in pages], ["comparison"])
        inner = embedded(embedded(pages[0]["html"])["taxes_html"])
        self.assertEqual(inner["years"], tax_page_data(taxes)["years"])
        self.assertIn("year it was for", inner["context"])

