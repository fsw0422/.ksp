"""The card of world stocks and gold since 2001 on the comparison page: the lines, a table of each line's figures and
the 10-year spans. Every text is made here, so the page only draws."""

from datetime import date

from finance_checks import InputError
from longrun.model import month_text

from . import style

HUES = {"stocks": "blue", "gold": "yellow", "mix": "aqua"}
MINUS = "−"


def percent(value):
    return (MINUS if value < 0 else "") + f"{abs(100 * value):.1f}%"


def euros(value):
    return f"€{value:,.0f}"


def day_text(day):
    found = date.fromisoformat(day)
    return f"{found.day} {month_text(day[:7])[:3]} {found.year}"


def is_long_run(result):
    return isinstance(result, dict) and result.get("kind") == "long_run"


def figures(line, found):
    """One row of the table: what €100 became, a year, the worst fall, the longest stretch below a high, and the 10-year range."""
    fall, below, spans = found["worst_fall"], found["longest_below"], found["spans"]
    back = f"to {month_text(below['back'])}" if below["back"] else "and not back yet"
    return {"label": line["label"], "color": style.HUES[HUES[line["id"]]], "cells": [
        euros(found["became"]), percent(found["per_year"]),
        f"{percent(fall['fall'])}, {month_text(fall['from'])} to {month_text(fall['to'])}" if fall["from"] else "No fall",
        f"{below['months']} months, from {month_text(below['from'])} {back}" if below["months"] else "Never below an earlier high",
        f"{percent(spans['worst'])} to {percent(spans['best'])} a year"]}


def long_run_data(result):
    """The card's lines, tables, notes and sources, from a result of long_run.py build."""
    if not is_long_run(result):
        raise InputError("--long-run takes a result of long_run.py build")
    start, end, ahead = month_text(result["start"]), month_text(result["end"]), result["ahead"]
    lines, found = result["lines"], result["stats"]
    return {
        "title": f"World stocks and gold since {int(result['start'][:4]) + 1}",
        "subtitle": f"What €100 put in at the end of {start} became, in euros, month by month to {end}. "
                    "Before tax and fund costs. It stays the same whichever period is chosen above.",
        "months": result["months"],
        "series": [{"label": line["label"], "color": style.HUES[HUES[line["id"]]], "values": line["values"],
                    "legend": f"{line['label']}, {percent(found[line['id']]['per_year'])} a year"} for line in lines],
        "head": ["", "€100 became", "A year", "Worst fall", "Longest below an earlier high", "10-year spans, worst to best"],
        "rows": [figures(line, found[line["id"]]) for line in lines],
        "spans_head": ["10 years", *[line["label"] for line in lines]],
        "spans": [{"label": span["label"], "cells": [percent(span["returns"][line["id"]]) for line in lines]} for span in result["spans"]],
        "ahead": f"Gold came out ahead of world stocks in {ahead['gold_ahead']} of {ahead['spans']} 10-year spans that start at a month's end. "
                 f"They overlap, so {ahead['years']:g} years hold only about {ahead['years'] / 10:.1f} separate 10-year periods.",
        "notes": ["Past results over one period, not a forecast. The month it starts decides much of the result, as the 10-year spans show.",
                  "The mix is set back to 80% world stocks and 20% gold each December.",
                  "World stocks are taken at each month's end and gold as a month's average, so their timing differs slightly.",
                  *[f"Not updated: {item['what']} ({item['failed']})." for item in result.get("stale") or []]],
        "sources": [{"label": item["what"], "url": item["source"]} for item in result["sources"] if item["source"].startswith("https://")],
        "fetched": f"Data to {end}, fetched on {day_text(result['fetched_on'])}.",
    }
