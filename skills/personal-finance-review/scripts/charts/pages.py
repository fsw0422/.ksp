"""Interactive pages: one HTML file that works offline, with its data inside. Needs only the standard library.

The tax page shows the bars by year; a click on a year shows that year's pie and amounts beside the bars.
"""

import json
from pathlib import Path

from . import style
from .specs import part_amount, tax_parts, years_of

TEMPLATE = Path(__file__).with_name("tax_page.html")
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


def fill(data):
    """The page with its data. '<' is escaped, so no text in the data can end the script block."""
    text = json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")
    return TEMPLATE.read_text(encoding="utf-8").replace(PLACEHOLDER, text)


def pages_for(result):
    """The interactive pages of a result: [{name, title, html}]. Only a tax breakdown has one so far."""
    if "by_kind" not in (result.get("breakdowns") or {}):
        return []
    data = tax_page_data(result)
    return [{"name": "taxes-and-insurance", "title": data["title"], "html": fill(data)}]
