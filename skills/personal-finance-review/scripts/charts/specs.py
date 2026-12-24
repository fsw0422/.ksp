"""Which charts a result gets and what each one shows. Needs only the standard library; draw.py does the drawing.

A part keeps its color in every chart. Parts that can touch never get two colors that are hard to tell apart,
also when a part between them is zero: test_chart_specs.py checks this against style.CLASHES.
"""

from collections import Counter, defaultdict
from datetime import date, timedelta
import re

from finance_checks import InputError
import money_use
from taxes.report import INSURANCE_LABELS, TAX_LABELS

from .insight import is_outlook
from .style import ANY_NEIGHBOURS

# Color, section of the result, kinds added together, and the label when more than one of the kinds is present.
TAX_PARTS = (
    ("blue", "taxes", ("income_tax_on_salary",), None),
    ("aqua", "taxes", ("tax_on_investment_income", "income_tax_on_private_sale_gains"), "Tax on investment income and {gains}"),
    ("red", "taxes", ("solidarity_surcharge", "church_tax"), "Solidarity surcharge and church tax"),
    ("yellow", "social_insurance", ("pension",), None),
    ("violet", "social_insurance", ("health",), None),
    ("magenta", "social_insurance", ("care",), None),
    ("green", "social_insurance", ("unemployment",), None),
)
INSURANCE_HUES = {"pension": "yellow", "health": "violet", "care": "magenta", "unemployment": "green", "other": "blue"}
MONEY_USE_HUES = {
    "where_pay_went": {"Purchases": "blue", "Investments": "aqua", "Income tax": "yellow", "Social insurance": "green",
                       "Kept in everyday accounts": "red"},
    "social_insurance": {money_use.INSURANCE_LABELS[part]: hue for part, hue in INSURANCE_HUES.items()},
}
BASIS = {"after_tax": "after taxes paid so far", "before_tax": "before tax"}
MOST_SLICES = len(ANY_NEIGHBOURS)


def years_of(period):
    first, last = period["start"][:4], (period.get("end") or period.get("valuation_date"))[:4]
    return first if first == last else f"{first} to {last}"


def pie(name, title, subtitle, slices, notes=()):
    shown = [item for item in slices if item["amount"] > 0]
    if not shown:
        raise InputError(f"{title}: nothing above zero to show")
    return {"name": name, "kind": "pie", "title": title, "subtitle": subtitle, "slices": shown, "notes": list(notes)}


def labeled_slices(items, hues):
    """Slices from a result's [{label, amount}] list. Past five, the smallest become Other: more colors could not all touch."""
    slices = [{"label": item["label"], "amount": float(item["amount"]), "hue": hues.get(item["label"])} for item in items]
    if len(slices) > MOST_SLICES:
        keep = sorted(slices, key=lambda item: -item["amount"])[:MOST_SLICES - 1]
        rest = sum(item["amount"] for item in slices if item not in keep)
        slices = [item for item in slices if item in keep] + [{"label": "Other", "amount": rest, "hue": "other"}]
    free = [hue for hue in ANY_NEIGHBOURS if hue not in {item["hue"] for item in slices}]
    for item in slices:
        item["hue"] = item["hue"] or free.pop(0)
    return slices


def tax_parts(result):
    """The parts of the tax charts in drawing order, with the label that fits the kinds present."""
    labels, totals = {**TAX_LABELS, **INSURANCE_LABELS}, result["totals"]
    parts = []
    for hue, section, kinds, joined in TAX_PARTS:
        present = [kind for kind in kinds if float(totals[section][kind]) > 0]
        label = joined if len(present) > 1 else labels[(present or kinds)[0]]
        parts.append({"label": label.format(gains=result.get("private_sale_gains_label", "private sale gains")),
                      "hue": hue, "section": section, "kinds": kinds})
    return parts


def part_amount(values, part):
    return sum(float(values[part["section"]][kind]) for kind in part["kinds"])


def withheld_note(currency, year, brokers):
    """What the bar of a year in progress holds, and what it still misses."""
    known = ["wage tax and social insurance from the payroll certificate"] if year.get("payroll") else []
    if brokers > 0:
        names = " and ".join(sorted({item["provider"] for item in year["brokers"]}))
        through = max((item["through"] for item in year["brokers"] if item.get("through")), default=None)
        known.append(f"{currency} {brokers:,.2f} of tax that {names} took{f' to {day_text(through)}' if through else ''}, solidarity surcharge included")
    missing = "" if year.get("payroll") else " Salary tax and social insurance are missing until the year's payroll certificate is in the files."
    return (f"Forecast, shown lighter: {year['year']} has no assessment yet. Its bar holds only what was withheld so far: "
            f"{' and '.join(known)}.{missing}")


def forecast_rows(result):
    """Years in progress in the shape of an assessed year's row: what was withheld so far, by kind, with a note.

    Tax that brokers took counts as tax on investment income, surcharge included, since their records do not split it.
    A year with nothing above zero is left out. These rows are in no total.
    """
    rows = []
    for year in result.get("years_in_progress") or []:
        pay = year.get("payroll") or {}
        brokers = sum(float(item["net_withheld"]) for item in year.get("brokers") or [])
        taxes = {kind: 0.0 for _, section, kinds, _ in TAX_PARTS if section == "taxes" for kind in kinds}
        taxes.update(income_tax_on_salary=float(pay.get("wage_tax_withheld") or 0), solidarity_surcharge=float(pay.get("wage_surcharge_withheld") or 0),
                     tax_on_investment_income=max(0.0, brokers))
        insurance = {part: float((pay.get("social_insurance") or {}).get(part) or 0) for part in INSURANCE_LABELS}
        if any(amount > 0 for amount in [*taxes.values(), *insurance.values()]):
            rows.append({"year": year["year"], "taxes": taxes, "social_insurance": insurance, "gross_pay": pay.get("gross_pay") or 0,
                         "note": withheld_note(result["currency"], year, brokers)})
    return rows


def tax_charts(result):
    parts, totals, forecast = tax_parts(result), result["totals"], forecast_rows(result)
    rows = result["rows"] + forecast
    years, currency = years_of(result["period"]), result["currency"]
    slices = [{"label": part["label"], "hue": part["hue"], "amount": part_amount(totals, part)} for part in parts]
    series = [{"label": part["label"], "hue": part["hue"], "values": [part_amount(row, part) for row in rows]} for part in parts]
    charges = float(totals.get("tax_office_charges", 0))
    notes = [f"Tax-office charges of {currency} {charges:,.2f} are in the table, not in the chart."] if charges else []
    basis = f"{currency}, tax years with a final assessment, your share of social insurance"
    return [
        pie("taxes-and-insurance-by-kind", f"Taxes and social insurance by kind, {years}", basis, slices, notes),
        # The bars also show a year in progress, lighter: a forecast, which is in no total and in neither pie.
        {"name": "taxes-and-insurance-by-year", "kind": "stacked_bar", "title": f"Taxes and social insurance by year, {years}",
         "subtitle": basis, "categories": [str(row["year"]) for row in rows], "forecast": [str(row["year"]) for row in forecast],
         "series": [item for item in series if any(item["values"])], "notes": notes + [row["note"] for row in forecast]},
        pie("social-insurance-by-part", f"Social insurance by part, {years}", f"{currency}, your share",
            [item for item, part in zip(slices, parts) if part["section"] == "social_insurance"]),
    ]


def money_use_charts(result):
    years, currency, found = years_of(result["period"]), result["currency"], result["breakdowns"]
    return [
        pie("where-pay-went", f"Where pay went, {years}", f"{currency}, parts above zero",
            labeled_slices(found["where_pay_went"], MONEY_USE_HUES["where_pay_went"])),
        pie("social-insurance-by-part", f"Social insurance by part, {years}", f"{currency}, your share",
            labeled_slices(found["social_insurance"], MONEY_USE_HUES["social_insurance"])),
    ]


def series_notes(series):
    rows, notes = series["rows"], []
    reasons = Counter(reason for row in rows for reason in row.get("unknown", []))
    if series["unknown_month_ends"]:
        why = "; ".join(f"{reason}, {count} times" for reason, count in reasons.most_common(3))
        notes.append(f"Your line has gaps: no known value at {series['unknown_month_ends']} of {len(rows)} month ends ({why}).")
    supplied = ", ".join(f"{item['account']} ({item['evidence']})" for item in series["account_value_sources"])
    if supplied:
        notes.append(f"Values of whole accounts, not rebuilt from trades, are used for: {supplied}.")
    return notes


def comparison_charts(result):
    series = result.get("month_end_series")
    if not series:
        raise InputError("This comparison has no month_end_series; run it again with the current portfolio_model.py")
    rows = series["rows"]
    benchmark = (result.get("benchmark_after_tax") or result["benchmark_before_tax"])["label"]

    def gains(name):
        return [None if row[name] is None else float(row[name]) for row in rows]

    return ([gain_line(result, series, rows, benchmark, gains)] + group_bars(result, benchmark)
            + [held_pie(result, account) for account in held_accounts(result)])


def return_text(found, side):
    """Such as "6.7% per year", or "4.1% in this period" for a year or less; None for a result saved before returns."""
    return rate_text(found.get(f"{side}_return"), found)


def other_return_text(found, key):
    """The same for another benchmark of the gain line, by its id."""
    return rate_text((found.get("others_return") or {}).get(key), found)


def rate_text(rate, found):
    if rate is None:
        return None
    return f"{rate:+.1%} {'per year' if found['return_per_year'] else 'in this period'}".replace("-", "\u2212")


# Other benchmarks of the gain line, in order. Only these stand beside blue and orange without clashing.
OTHER_HUES = ("aqua", "other")


def other_lines(result, rows, found):
    """A line for each other benchmark, such as a mix of a world fund and gold, after your line and the benchmark's."""
    return [{"label": item["label"], "hue": OTHER_HUES[min(at, len(OTHER_HUES) - 1)], "id": item["id"],
             "values": [None if row.get("others") is None else float(row["others"][item["id"]]["gain"]) for row in rows],
             "return": other_return_text(found, item["id"])}
            for at, item in enumerate(result.get("other_benchmarks") or [])]


RETURN_NOTE = ("Percent per year is money-weighted: the yearly rate your deposits would have needed, each from the day it arrived, "
               "to reach the value. A period of a year or less shows its return over that period.")


def forecast_years(forecast):
    """The years without an assessment, such as "2026" or "2025 to 2026"."""
    first, last = forecast["years"][0], forecast["years"][-1]
    return str(first) if first == last else f"{first} to {last}"


def forecast_note(currency, forecast, amount=None, shown="lighter"):
    """What a forecast part means: the lighter part of a bar, or the dotted part of your line. amount is the tax taken
    inside the accounts in the open years; default: all of it."""
    amount = float(forecast["tax_so_far"]) if amount is None else amount
    text = f"Forecast, shown {shown}: tax for {forecast_years(forecast)} has no assessment yet"
    if not amount:
        return text + "."
    return f"{text}, so the {currency} {abs(amount):,.2f} that banks and brokers {'took' if amount < 0 else 'returned'} can still change."


def forecast_notes(result, shown="lighter"):
    forecast = result.get("forecast")
    return [forecast_note(result["currency"], forecast, shown=shown)] if forecast else []


def basis_notes(result):
    """How the newest value was made, when it is not from a full broker export of that day."""
    basis, day = result.get("valuation_basis") or {}, day_text
    if basis.get("kind") == "estimate":
        return [f"The newest value, of {day(basis['prices_as_of'])}, takes the holdings and cash of the last broker export, which ends on "
                f"{day(basis['ledger_through'])}, as unchanged, at newer closing prices. Transfers, interest and any trade since then come with the next export."]
    if basis.get("kind") == "observed":
        count = basis.get("provisional") or 0
        tail = (f" {count} booking{'s' if count != 1 else ''} after the last export, which ends on {day(basis['ledger_through'])}, "
                f"{'are' if count != 1 else 'is'} provisional until the next export.") if count else ""
        return [f"The newest value is as the broker's app showed it on {day(basis['read_on'])}.{tail}"]
    return []


def after_export(result):
    """The day after the last broker export, when the value was brought to a newer day: your line is dotted from there,
    since the next export can still change it. None when the result is of the export itself."""
    through = (result.get("valuation_basis") or {}).get("ledger_through")
    return str(date.fromisoformat(through) + timedelta(days=1)) if through else None


def gain_line(result, series, rows, benchmark, gains):
    """Your gain line, the benchmark's and any other benchmark's. Your line is a forecast from the first day of the first
    year without an assessment."""
    found, forecast = result.get("gain_by_group") or {}, result.get("forecast")
    you = {"label": "You", "hue": "blue", "values": gains("actual_gain"), "return": return_text(found, "actual")}
    dotted_from = forecast["from"] if forecast else after_export(result)
    if dotted_from:
        you["forecast_from"] = dotted_from
    return {
        "name": "gain-by-month", "kind": "line", "title": f"Gain over time, {years_of(result['period'])}",
        "subtitle": f"Value minus net money paid in, {result['currency']}, month ends, {BASIS[series['basis']]}",
        "x": [row["date"] for row in rows],
        "series": [you, {"label": benchmark, "hue": "orange", "values": gains("benchmark_gain"), "return": return_text(found, "benchmark")},
                   *other_lines(result, rows, found)],
        "notes": basis_notes(result) + series_notes(series) + forecast_notes(result, "dotted") + ([RETURN_NOTE] if found.get("actual_return") is not None else []),
    }


def forecast_part(part):
    """The forecast end of a part's bar. None when the part has none, or when it is no piece of the bar: it has the
    other sign or is larger than the bar, such as a refund inside a part that is a cost."""
    amount, forecast = float(part["amount"]), float(part.get("forecast") or 0)
    return forecast if forecast and forecast * amount > 0 and abs(forecast) <= abs(amount) else None


def group_bars(result, benchmark):
    """Bars of the gain by kind of investment, then your total and the benchmark's. A comparison without groups has none."""
    found = result.get("gain_by_group")
    if not found:
        return []
    bars = [{"label": part["group"], "value": float(part["amount"]), "hue": "aqua" if float(part["amount"]) >= 0 else "red",
             **({"forecast": forecast_part(part)} if forecast_part(part) else {})} for part in found["parts"]]
    totals = [{"label": "You in total", "value": float(found["total"]), "hue": "blue"},
              {"label": "Benchmark in total", "value": float(found["benchmark_gain"]), "hue": "orange"}]
    return [{"name": "gain-by-group", "kind": "bars", "title": f"Gain by kind of investment, {years_of(result['period'])}",
             "subtitle": f"Value minus net money paid in, {result['currency']}, {BASIS[found['basis']]}",
             "bars": bars, "totals": totals, "notes": [f"Benchmark: {benchmark}.", *GROUP_NOTES, *forecast_notes(result)]}]


# A kind keeps its color in every account's pie. Another kind gets one of the colors still free; all of these may touch.
HELD_HUES = {"Cash": "blue", "ETFs": "aqua", "Gold": "yellow", "Crypto": "red", "Bonds": "green"}


def day_text(day):
    """2026-12-15 as "15 Dec 2026"."""
    found = date.fromisoformat(day)
    return f"{found.day} {found:%b %Y}"


def held_accounts(result):
    """The accounts that hold something at the valuation date. A result saved before held_by_account existed has none,
    and so has one whose split by account is not known. With assets outside the accounts, a pie of everything comes first."""
    accounts = [account for account in result["actual"].get("held_by_account") or [] if float(account["value"]) > 0]
    others = result["actual"].get("other_assets")
    return [everything_held(accounts, others), *accounts] if accounts and others else accounts


def everything_held(accounts, others):
    """The accounts and the assets outside them, such as a property, as if they were one account."""
    kinds = defaultdict(list)
    for kind in (kind for account in accounts for kind in account["kinds"]):
        kinds[kind["kind"]] += kind["items"]
    for asset in others:
        kinds[asset["kind"]].append({"label": asset["label"], "value": asset["value"]})
    rows = [{"kind": kind, "value": round(sum(float(item["value"]) for item in items), 2), "items": items} for kind, items in kinds.items()]
    return {"account": "everything", "title": "What you hold", "value": round(sum(row["value"] for row in rows), 2),
            "kinds": sorted(rows, key=lambda row: -row["value"]),
            "notes": [f"{asset['label']} counts at {asset['basis']} until you give a new value. It is in this pie only, not in your gain or the benchmarks."
                      for asset in others]}


def held_basis_notes(result):
    """What a pie of a value brought past the last export stands on, since its title names the newer day."""
    basis, day = result.get("valuation_basis") or {}, day_text
    if basis.get("kind") == "estimate":
        return [f"Holdings and cash of the last export, which ends on {day(basis['ledger_through'])}, taken as unchanged, "
                f"at closing prices of {day(basis['prices_as_of'])}. Cash moves with transfers and interest, which come with the next export."]
    if basis.get("kind") == "observed":
        return [f"As the broker's app showed it on {day(basis['read_on'])}."]
    return []


def held_pie(result, account):
    """One account at the valuation date: a slice for each kind of investment, cash included. Cash below zero cannot
    be a slice, so a note names it."""
    currency = result["currency"]
    kinds = [{"label": kind["kind"], "amount": float(kind["value"])} for kind in account["kinds"]]
    notes = [f"{kind['label']} of {currency} \u2212{-kind['amount']:,.2f} is below zero, so the pie leaves it out."
             for kind in kinds if kind["amount"] < 0] + held_basis_notes(result) + account.get("notes", [])
    return pie("held-" + re.sub(r"[^a-z0-9]+", "-", account["account"].lower()).strip("-"),
               f"{account.get('title') or 'What ' + account['label'] + ' holds'} on {day_text(result['period']['valuation_date'])}",
               f"{currency}, by kind of investment, cash included",
               labeled_slices([kind for kind in kinds if kind["amount"] > 0], HELD_HUES), notes)


GROUP_NOTES = ["Each kind holds its sales' results, what is still held minus its cost, and its dividends. "
               "Interest on cash, fees and taxes are parts of their own."]


def charts_for(result):
    """The standard charts of a comparison, a tax breakdown or a money-use result. An outlook has a page and no pictures."""
    if is_outlook(result):
        return []
    found = result.get("breakdowns") or {}
    if "views" in result:
        return comparison_charts(result)
    if "by_kind" in found:
        return tax_charts(result)
    if "where_pay_went" in found:
        return money_use_charts(result)
    raise InputError("Unknown result: expected a comparison, a tax breakdown, a money-use result or an outlook")
