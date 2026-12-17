"""Interactive pages: one HTML file that works offline, with its data inside. Needs only the standard library.

The tax page shows the bars by year; a click on a year shows that year's pie and amounts beside the bars.
The comparison page shows the gain lines, where pointing at a month shows both gains, and the gain by kind of
investment, where a click on a kind lists what is inside it. Given a tax breakdown too, it gets a second tab with
the tax page inside it.
"""

import json
from pathlib import Path

from . import style
from .specs import BASIS, comparison_charts, part_amount, tax_parts, years_of

TEMPLATE = Path(__file__).with_name("tax_page.html")
COMPARISON_TEMPLATE = Path(__file__).with_name("comparison_page.html")
PLACEHOLDER = "__PAGE_DATA__"


def selection(label, values, parts):
    """The amounts of one year, or of all years, in the order of the parts."""
    return {"label": label, "amounts": [round(part_amount(values, part), 2) for part in parts],
            "gross": round(float(values["gross_pay"]), 2), "charges": round(float(values.get("tax_office_charges", 0)), 2)}


def tax_page_data(result):
    parts = tax_parts(result)
    shown = [part for part in parts if part_amount(result["totals"], part) > 0]
    years = years_of(result["period"])
    return {
        "title": f"Taxes and social insurance by year, {years}",
        "subtitle": f"{result['currency']}, tax years with a final assessment, your share of social insurance. Click a year for its split.",
        "currency": result["currency"],
        "parts": [{"label": part["label"], "color": style.HUES[part["hue"]], "section": part["section"],
                   "ink": style.DARK_LABEL if part["hue"] in style.DARK_LABEL_ON else style.LABEL_ON_FILL} for part in shown],
        "employer_paid": round(sum(float(amount) for amount in (result["totals"].get("employer_paid") or {}).values()), 2),
        "context": None,
        "years": [selection(str(row["year"]), row, shown) for row in result["rows"]],
        "all": selection(f"All years, {years}", result["totals"], shown),
    }


def period(label, start, end, found):
    """One choice of the period selector: the bars of the gain by kind, with what is inside each kind, and both totals."""
    def color(amount):
        return style.HUES["aqua" if amount >= 0 else "red"]

    parts = [{"label": part["group"], "amount": float(part["amount"]), "color": color(float(part["amount"])),
              "items": [{"label": item["label"], "amount": float(item["amount"])} for item in part["items"]]} for part in found["parts"]]
    totals = [{"label": "You in total", "amount": float(found["total"]), "color": style.HUES["blue"]},
              {"label": "Benchmark in total", "amount": float(found["benchmark_gain"]), "color": style.HUES["orange"]}]
    return {"label": label, "start": start, "end": end, "parts": parts, "totals": totals,
            "total": totals[0]["amount"], "benchmark_gain": totals[1]["amount"]}


TAX_TAB_NOTE = ("Here a tax counts in the year it was for. On the Investments tab, the Taxes bar counts a tax in the year it was paid: "
                "tax on 2021 gains settled in 2024 counts in 2021 here and in 2024 there. Tax on investments is in both tabs; do not add them up.")


def comparison_page_data(result, taxes=None):
    """The gain lines and the gain by kind, from the same specs as the pictures, with what is inside each kind."""
    line, bars = comparison_charts(result)
    found = result["gain_by_group"]
    return {
        "title": line["title"], "currency": result["currency"],
        "line": {"title": "Gain over time", "subtitle": line["subtitle"], "notes": line["notes"], "dates": line["x"],
                 "series": [{"label": item["label"], "color": style.HUES[item["hue"]], "values": item["values"]} for item in line["series"]]},
        "kinds": {
            "title": "Gain by kind of investment", "subtitle": bars["subtitle"] + ". Click a kind for what is inside it.",
            "period_subtitle": f"How much each kind added to or took from your gain in {{period}}, {result['currency']}, "
                               f"{BASIS[found['basis']]}. Click a kind for what is inside it.",
            "notes": bars["notes"], "benchmark_label": (result.get("benchmark_after_tax") or result["benchmark_before_tax"])["label"],
            "periods": [period(f"All years, {years_of(result['period'])}", None, result["period"]["valuation_date"], found)]
                       + [period(item["label"], item["start"], item["end"], item) for item in found.get("years", [])],
        },
        "taxes_html": None if taxes is None else fill({**tax_page_data(taxes), "context": TAX_TAB_NOTE}),
    }


def fill(data, template=TEMPLATE):
    """The page with its data. '<' is escaped, so no text in the data can end the script block."""
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return template.read_text(encoding="utf-8").replace(PLACEHOLDER, text)


def pages_for(result, taxes=None):
    """The interactive pages of a result: [{name, title, html}]. A tax breakdown and a comparison with gain by kind have one.

    taxes, a tax breakdown result, adds a Taxes tab to the comparison page.
    """
    if "views" in result:
        if not result.get("gain_by_group") or not result.get("month_end_series"):
            return []
        data = comparison_page_data(result, taxes)
        return [{"name": "comparison", "title": data["title"], "html": fill(data, COMPARISON_TEMPLATE)}]
    if "by_kind" not in (result.get("breakdowns") or {}):
        return []
    data = tax_page_data(result)
    return [{"name": "taxes-and-insurance", "title": data["title"], "html": fill(data)}]
