"""Interactive pages: one HTML file that works offline, with its data inside. Needs only the standard library.

The tax page shows the bars by year; a click on a year shows that year's pie and amounts beside the bars.
The comparison page shows the gain lines, where pointing at a month shows both gains, and the gain by kind of
investment, where a click on a kind lists what is inside it. Given a tax breakdown too, it gets a second tab with
the tax page inside it. Given an outlook too, it gets two tabs at the very top, Portfolio and Insight; an outlook
alone gets the Insight view as a page of its own.
"""

import json
from pathlib import Path

from finance_checks import InputError, required_text

from . import style
from .explainer import explainer
from .insight import VIEW_PLACEHOLDER, insight_data, is_outlook, with_view
from .long_run import long_run_data
from .specs import (BASIS, RETURN_NOTE, comparison_charts, forecast_note, forecast_notes, forecast_part, forecast_rows, held_accounts, other_return_text,
                    held_basis_notes, held_pie, part_amount, return_text, tax_parts, years_of)

TEMPLATE = Path(__file__).with_name("tax_page.html")
COMPARISON_TEMPLATE = Path(__file__).with_name("comparison_page.html")
INSIGHT_TEMPLATE = Path(__file__).with_name("insight_page.html")
PLACEHOLDER = "__PAGE_DATA__"


EMPLOYER_PARTS = {"pension": "Pension insurance", "health": "Health insurance", "care": "Long-term care insurance",
                  "unemployment": "Unemployment insurance (worked out: equal to your half, not on the payroll certificate)"}


def selection(label, values, parts):
    """The amounts of one year, or of all years, in the order of the parts, and what the employer paid on top, by part."""
    employer = values.get("employer_paid") or {}
    return {"label": label, "amounts": [round(part_amount(values, part), 2) for part in parts],
            "gross": round(float(values["gross_pay"]), 2), "charges": round(float(values.get("tax_office_charges", 0)), 2),
            "employer_paid": round(sum(float(amount) for amount in employer.values()), 2),
            "employer_parts": [{"label": EMPLOYER_PARTS.get(key, key), "amount": round(float(employer[key]), 2)}
                               for key in [*EMPLOYER_PARTS, *sorted(set(employer) - set(EMPLOYER_PARTS))]
                               if float(employer.get(key) or 0)]}


FORECAST_BAR = " A lighter bar is a forecast: a year with no assessment yet, with only what was withheld so far."


def tax_page_data(result):
    """The bars by year and each year's split. A year in progress is a forecast: a lighter bar after the assessed
    years, with a note on what it holds. It is in no total."""
    parts, forecast = tax_parts(result), forecast_rows(result)
    shown = [part for part in parts if part_amount(result["totals"], part) > 0 or any(part_amount(row, part) > 0 for row in forecast)]
    years = years_of(result["period"])
    return {
        "title": f"Taxes and social insurance by year, {years}", "all_title": "Taxes and social insurance by year",
        "year_title": "Taxes and social insurance, {year}",
        "subtitle": f"{result['currency']}, tax years with a final assessment, your share of social insurance. Click a year for its split."
                    + (FORECAST_BAR if forecast else ""),
        "currency": result["currency"],
        "parts": [{"label": part["label"], "color": style.HUES[part["hue"]], "section": part["section"],
                   "ink": ink(part["hue"]), "light": style.light(part["hue"])} for part in shown],
        "dark_ink": style.DARK_LABEL,
        "gaps": list(result.get("gaps") or []),
        "undeclared_losses": [{"year": str(loss["year"]), "kind": loss["kind"], "amount": round(float(loss["amount"]), 2),
                               "detail": loss.get("detail") or ""} for loss in result.get("undeclared_losses") or []],
        "context": None,
        "years": [selection(str(row["year"]), row, shown) for row in result["rows"]]
                 + [{**selection(str(row["year"]), row, shown), "forecast": True, "note": row["note"]} for row in forecast],
        "all": selection(f"All years, {years}", result["totals"], shown),
    }


def kind(part):
    """One bar of the gain by kind, with what is inside it. A forecast end and forecast items get the lighter color."""
    amount = float(part["amount"])
    hue = "aqua" if amount >= 0 else "red"
    forecast = forecast_part(part)
    return {"label": part["group"], "amount": amount, "color": style.HUES[hue],
            **({"forecast": forecast, "light": style.light(hue)} if forecast else {}),
            "items": [{"label": item["label"], "amount": float(item["amount"]), **({"color": style.light(hue)} if item.get("forecast") else {})}
                      for item in part["items"]]}


def period(label, start, end, found, result):
    """One choice of the period selector: the bars of the gain by kind, with what is inside each kind, and both totals."""
    forecast = sum(float(part.get("forecast") or 0) for part in found["parts"])
    totals = [{"label": "You in total", "amount": float(found["total"]), "color": style.HUES["blue"]},
              {"label": "Benchmark in total", "amount": float(found["benchmark_gain"]), "color": style.HUES["orange"]}]
    return {"label": label, "start": start, "end": end, "parts": [kind(part) for part in found["parts"]], "totals": totals,
            "total": totals[0]["amount"], "benchmark_gain": totals[1]["amount"],
            "returns": [return_text(found, "actual"), return_text(found, "benchmark"),
                        *[other_return_text(found, item["id"]) for item in result.get("other_benchmarks") or []]],
            "forecast_note": forecast_note(result["currency"], result["forecast"], forecast) if forecast else None}


TAX_TAB_NOTE = ("Here a tax counts in the year it was for. On the Investments tab, the Taxes bar counts a tax in the year it was paid: "
                "tax on 2021 gains settled in 2024 counts in 2021 here and in 2024 there. Tax on investments is in both tabs; do not add them up.")


def shared_periods(kinds, tax_years, policy_years=()):
    """The one period selector of a page with both tabs: all years, then every calendar year either tab or the policy notes know.

    Each choice says which investment period and which tax years it shows. Two joined investment years, such as
    2020-2021, are one investment period, so choosing 2020 or 2021 shows that period on the Investments tab.
    """
    joined = {}
    for index, item in enumerate(kinds[1:], start=1):
        years = item["label"].split("–")
        first, last = years[0], years[-1]  # a label is one year, such as 2022, or a span, such as 2020–2021
        for year in range(int(first), int(last) + 1):
            joined[str(year)] = index
    years = sorted(set(joined) | set(tax_years) | set(policy_years), key=int)
    return [{"label": kinds[0]["label"].split(",")[0], "investments": 0, "taxes": None}] + [
        {"label": year, "investments": joined.get(year), "taxes": year if year in tax_years else None} for year in years]


POLICY_AREAS = {"investments": "Investments", "taxes": "Salary", "both": "Salary and investments"}


def policy_data(raw):
    """The policy notes above the tabs, sorted by year. Each needs a year, an area, a title, an effect and a web source."""
    if not isinstance(raw, dict) or not isinstance(raw.get("notes"), list):
        raise InputError("policy notes: expected an object with a list of notes")
    found = []
    for index, note in enumerate(raw["notes"]):
        where = f"policy notes[{index}]"
        if not isinstance(note, dict) or type(note.get("year")) is not int:
            raise InputError(f"{where}.year: use a whole year")
        if note.get("area") not in POLICY_AREAS:
            raise InputError(f"{where}.area: use one of {', '.join(POLICY_AREAS)}")
        if note.get("status", "law") not in ("law", "proposal"):
            raise InputError(f"{where}.status: use law or proposal")
        source = required_text(note.get("source"), f"{where}.source")
        if not source.startswith("https://"):
            raise InputError(f"{where}.source: use an https address")
        found.append({"year": str(note["year"]), "area": POLICY_AREAS[note["area"]], "proposal": note.get("status") == "proposal",
                      "title": required_text(note.get("title"), f"{where}.title"),
                      "effect": required_text(note.get("effect"), f"{where}.effect"), "source": source})
    return {"title": required_text(raw.get("title"), "policy notes.title"), "scope": raw.get("scope") or "",
            "checked_on": required_text(raw.get("checked_on"), "policy notes.checked_on"),
            "notes": sorted(found, key=lambda note: note["year"])}


def held_data(result):
    """What each account holds at the valuation date: the slices of the same pie as the picture, and a table row for
    every kind with its share of the account and what is inside it. What all pies stand on is said under the first."""
    found = []
    for account in held_accounts(result):
        spec, total = held_pie(result, account), float(account["value"])
        hues = {item["label"]: item["hue"] for item in spec["slices"]}
        said = held_basis_notes(result) if found else []
        found.append({
            "title": spec["title"], "subtitle": spec["subtitle"], "notes": [note for note in spec["notes"] if note not in said], "total": total,
            "slices": [{"label": item["label"], "amount": item["amount"], "color": style.HUES[item["hue"]], "ink": ink(item["hue"])}
                       for item in spec["slices"]],
            # A kind folded into Other, or below zero and so not drawn, gets Other's gray. Cash of one account names only
            # that account, so it lists nothing inside.
            "rows": [{"label": kind["kind"], "amount": float(kind["value"]), "share": round(100 * float(kind["value"]) / total, 1),
                      "color": style.HUES[hues.get(kind["kind"], "other")],
                      "items": [] if kind["kind"] == "Cash" and len(kind["items"]) == 1 else [{"label": item["label"], "amount": float(item["value"])} for item in kind["items"]]}
                     for kind in account["kinds"] if float(kind["value"])]})
    return found


def ink(hue):
    """The color of a label inside a fill of this hue."""
    return style.DARK_LABEL if hue in style.DARK_LABEL_ON else style.LABEL_ON_FILL


def comparison_page_data(result, taxes=None, policy=None, insight=None, long_run=None):
    """The gain lines, the gain by kind with what is inside each kind, and what each account holds, from the same
    specs as the pictures."""
    line, bars, *_ = comparison_charts(result)
    found, forecast = result["gain_by_group"], result.get("forecast")
    # The dialog explains the percent, and the page shows the forecast note only with a period that has a forecast,
    # so the page leaves out both notes the pictures need.
    dropped = [RETURN_NOTE, *forecast_notes(result), *forecast_notes(result, "dotted")]
    data = {
        "title": line["title"], "currency": result["currency"],
        "line": {"title": "Gain over time", "subtitle": line["subtitle"], "notes": [note for note in line["notes"] if note not in dropped], "dates": line["x"],
                 "series": [{"label": item["label"], "color": style.HUES[item["hue"]], "values": item["values"],
                             **({"forecast_from": item["forecast_from"]} if item.get("forecast_from") else {})}
                            for item in line["series"]],
                 "forecast_note": forecast_notes(result, "dotted")[0] if forecast else None},
        "kinds": {
            "title": "Gain by kind of investment", "subtitle": bars["subtitle"] + ". Click a kind for what is inside it.",
            "period_subtitle": f"How much each kind added to or took from your gain in {{period}}, {result['currency']}, "
                               f"{BASIS[found['basis']]}. Click a kind for what is inside it.",
            "notes": [note for note in bars["notes"] if note not in dropped],
            "benchmark_label": (result.get("benchmark_after_tax") or result["benchmark_before_tax"])["label"],
            "periods": [period(f"All years, {years_of(result['period'])}", None, result["period"]["valuation_date"], found, result)]
                       + [period(item["label"], item["start"], item["end"], item, result) for item in found.get("years", [])],
        },
        "explainer": explainer(found["basis"], result["currency"], (result.get("benchmark_after_tax") or result["benchmark_before_tax"])["label"], bool(forecast)),
        "policy": None if policy is None else policy_data(policy),
        "taxes_html": None if taxes is None else fill({**tax_page_data(taxes), "context": TAX_TAB_NOTE}),
        "insight": None if insight is None else insight_data(insight),
        "long_run": None if long_run is None else long_run_data(long_run),
        "held": held_data(result),
    }
    if taxes is not None:
        policy_years = [note["year"] for note in data["policy"]["notes"]] if data["policy"] else []
        tax_years = [str(row["year"]) for row in taxes["rows"] + forecast_rows(taxes)]
        data["shared_periods"] = shared_periods(data["kinds"]["periods"], tax_years, policy_years)
    return data


def fill(data, template=TEMPLATE, insight=False):
    """The page with its data, and with the Insight view when it shows one. '<' is escaped, so no text in the data can end the script block."""
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    page = template.read_text(encoding="utf-8")
    return (with_view(page) if insight else page.replace(VIEW_PLACEHOLDER, "")).replace(PLACEHOLDER, text)


def pages_for(result, taxes=None, policy=None, insight=None, long_run=None):
    """The interactive pages of a result: [{name, title, html}]. A tax breakdown, a comparison with gain by kind and an outlook have one.

    taxes, a tax breakdown result, adds a Taxes tab to the comparison page. policy, a file of policy notes, adds a card
    above the tabs with what changed in the chosen year. insight, an outlook result, adds the Portfolio and Insight
    tabs at the very top. long_run, a result of long_run.py build, adds the card of stocks and gold over the long run
    on the Insight tab, or above the gain lines without one.
    """
    if is_outlook(result):
        data = insight_data(result)
        return [{"name": "insight", "title": data["title"], "html": fill(data, INSIGHT_TEMPLATE, insight=True)}]
    if "views" in result:
        if not result.get("gain_by_group") or not result.get("month_end_series"):
            return []
        data = comparison_page_data(result, taxes, policy, insight, long_run)
        return [{"name": "comparison", "title": data["title"], "html": fill(data, COMPARISON_TEMPLATE, insight=insight is not None)}]
    if "by_kind" not in (result.get("breakdowns") or {}):
        return []
    data = tax_page_data(result)
    return [{"name": "taxes-and-insurance", "title": data["title"], "html": fill(data)}]
