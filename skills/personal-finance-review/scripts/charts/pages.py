"""Interactive pages: one HTML file that works offline, with its data inside. Needs only the standard library.

The tax page shows the bars by year; a click on a year shows that year's pie and amounts beside the bars.
The comparison page shows the gain lines, where pointing at a month shows both gains, and the gain by kind of
investment, where a click on a kind lists what is inside it.
"""

import json
from pathlib import Path

from . import style
from .specs import comparison_charts, part_amount, tax_parts, years_of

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
        "parts": [{"label": part["label"], "color": style.HUES[part["hue"]],
                   "ink": style.DARK_LABEL if part["hue"] in style.DARK_LABEL_ON else style.LABEL_ON_FILL} for part in shown],
        "years": [selection(str(row["year"]), row, shown) for row in result["rows"]],
        "all": selection(f"All years, {years}", result["totals"], shown),
    }


def comparison_page_data(result):
    """The gain lines and the gain by kind, from the same specs as the pictures, with what is inside each kind."""
    line, bars = comparison_charts(result)
    parts = result["gain_by_group"]["parts"]
    return {
        "title": line["title"], "currency": result["currency"],
        "line": {"subtitle": line["subtitle"], "notes": line["notes"], "dates": line["x"],
                 "series": [{"label": item["label"], "color": style.HUES[item["hue"]], "values": item["values"]} for item in line["series"]]},
        "kinds": {
            "title": bars["title"], "subtitle": bars["subtitle"] + ". Click a kind for what is inside it.", "notes": bars["notes"],
            "parts": [{"label": bar["label"], "amount": bar["value"], "color": style.HUES[bar["hue"]],
                       "items": [{"label": item["label"], "amount": float(item["amount"])} for item in part.get("items", [])]}
                      for bar, part in zip(bars["bars"], parts)],
            "totals": [{"label": item["label"], "amount": item["value"], "color": style.HUES[item["hue"]]} for item in bars["totals"]],
            "total": bars["totals"][0]["value"], "benchmark_gain": bars["totals"][1]["value"], "benchmark_label": (result.get("benchmark_after_tax") or result["benchmark_before_tax"])["label"],
        },
    }


def fill(data, template=TEMPLATE):
    """The page with its data. '<' is escaped, so no text in the data can end the script block."""
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return template.read_text(encoding="utf-8").replace(PLACEHOLDER, text)


def pages_for(result):
    """The interactive pages of a result: [{name, title, html}]. A tax breakdown and a comparison with gain by kind have one."""
    if "views" in result:
        if not result.get("gain_by_group") or not result.get("month_end_series"):
            return []
        data = comparison_page_data(result)
        return [{"name": "comparison", "title": data["title"], "html": fill(data, COMPARISON_TEMPLATE)}]
    if "by_kind" not in (result.get("breakdowns") or {}):
        return []
    data = tax_page_data(result)
    return [{"name": "taxes-and-insurance", "title": data["title"], "html": fill(data)}]
