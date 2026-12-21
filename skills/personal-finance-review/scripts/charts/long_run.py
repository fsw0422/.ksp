"""The card of stocks and gold over the long run on the comparison page, one view at a time: world stocks and gold since
2001 in euros, and the S&P 500 and gold since 1970 in dollars. Each view has its lines, a table of each line's figures and
the 10-year spans. Every text is made here, so the page only draws."""

from datetime import date

from finance_checks import InputError
from longrun.model import month_text

from . import style

HUES = {"stocks": "blue", "gold": "yellow", "mix": "aqua"}
MINUS = "−"
PAST = "Past results over one period, not a forecast. The month it starts decides much of the result, as the 10-year spans show."
TEXT = {
    "world": {"tab": "World stocks since {year} (€)", "title": "World stocks and gold since {year}", "symbol": "€", "money": "euros", "stocks": "world stocks",
              "notes": ["The mix is set back to 80% world stocks and 20% gold each December.",
                        "World stocks are taken at each month's end and gold as a month's average, so their timing differs slightly."]},
    "sp500": {"tab": "S&P 500 since {year} ($)", "title": "S&P 500 and gold since {year}", "symbol": "$", "money": "dollars", "stocks": "the S&P 500",
              "notes": ["The S&P 500 is the US market alone, with each month's dividends put back in. Both prices are a month's average.",
                        "Governments held gold near $35 an ounce until 1971, so 1970 is a low start for gold.",
                        "In dollars: an investor in euros also gains or loses on the dollar's own moves."]},
}


def percent(value):
    return (MINUS if value < 0 else "") + f"{abs(100 * value):.1f}%"


def day_text(day):
    found = date.fromisoformat(day)
    return f"{found.day} {month_text(day[:7])[:3]} {found.year}"


def is_long_run(result):
    return isinstance(result, dict) and result.get("kind") == "long_run"


def figures(line, found, symbol):
    """One row of the table: what 100 became, a year, the worst fall, the longest stretch below a high, and the 10-year range."""
    fall, below, spans = found["worst_fall"], found["longest_below"], found["spans"]
    back = f"to {month_text(below['back'])}" if below["back"] else "and not back yet"
    return {"label": line["label"], "color": style.HUES[HUES[line["id"]]], "cells": [
        f"{symbol}{found['became']:,.0f}", percent(found["per_year"]),
        f"{percent(fall['fall'])}, {month_text(fall['from'])} to {month_text(fall['to'])}" if fall["from"] else "No fall",
        f"{below['months']} months, from {month_text(below['from'])} {back}" if below["months"] else "Never below an earlier high",
        f"{percent(spans['worst'])} to {percent(spans['best'])} a year"]}


def monthly_data(view, text):
    """The table of the same amount paid in at each month's end, where the view has it."""
    paid, symbol = view.get("monthly"), text["symbol"]
    if not paid:
        return None
    ahead = paid["ahead"]
    return {"title": f"{symbol}{paid['pay']:,.0f} paid in at each month's end",
            "head": ["", "Paid in", "Became", "A year, on the money paid in"],
            "rows": [{"label": line["label"], "color": style.HUES[HUES[line["id"]]],
                      "cells": [f"{symbol}{paid['paid']:,.0f}", f"{symbol}{paid['lines'][line['id']]['value']:,.0f}", percent(paid["lines"][line["id"]]["per_year"])]}
                     for line in view["lines"]],
            "note": f"Each payment counts from its own month. With such payments, gold came out ahead of {text['stocks']} in "
                    f"{ahead['gold_ahead']} of {ahead['spans']} 10-year spans."}


def view_data(view, result):
    """One view's lines, tables, notes and sources."""
    text, found, lines, ahead = TEXT[view["id"]], view["stats"], view["lines"], view["ahead"]
    start, end, symbol, year = month_text(view["start"]), month_text(view["end"]), text["symbol"], int(view["start"][:4]) + 1
    guessed = view.get("dividends_guessed") or []
    return {
        "id": view["id"], "tab": text["tab"].format(year=year), "title": text["title"].format(year=year), "symbol": symbol,
        "subtitle": f"What {symbol}100 put in at the end of {start} became, in {text['money']}, month by month to {end}. "
                    "Before tax and fund costs. It stays the same whichever period is chosen above.",
        "months": view["months"],
        "series": [{"label": line["label"], "color": style.HUES[HUES[line["id"]]], "values": line["values"],
                    "legend": f"{line['label']}, {percent(found[line['id']]['per_year'])} a year"} for line in lines],
        "head": ["", f"{symbol}100 became", "A year", "Worst fall", "Longest below an earlier high", "10-year spans, worst to best"],
        "rows": [figures(line, found[line["id"]], symbol) for line in lines],
        "spans_head": ["10 years", *[line["label"] for line in lines]],
        "spans": [{"label": span["label"], "cells": [percent(span["returns"][line["id"]]) for line in lines]} for span in view["spans"]],
        "ahead": f"Gold came out ahead of {text['stocks']} in {ahead['gold_ahead']} of {ahead['spans']} 10-year spans that start at a month's end. "
                 f"They overlap, so {ahead['years']:g} years hold only about {ahead['years'] / 10:.1f} separate 10-year periods.",
        "monthly": monthly_data(view, text),
        "notes": [PAST, *text["notes"],
                  *([f"The dividends from {month_text(guessed[0])} on are not out yet, so the last ones known are used."] if guessed else []),
                  *[f"Not updated: {item['what']} ({item['failed']})." for item in view.get("stale") or []],
                  *[f"Not shown: {TEXT[item['id']]['title'].format(year='its start')} ({item['why']})." for item in result.get("left_out") or []]],
        "sources": [{"label": item["what"], "url": item["source"]} for item in view["sources"] if item["source"].startswith("https://")],
        "fetched": f"Data to {end}, fetched on {day_text(result['fetched_on'])}.",
    }


def long_run_data(result):
    """The card's views, from a result of long_run.py build."""
    if not is_long_run(result):
        raise InputError("--long-run takes a result of long_run.py build")
    if not result.get("views"):
        raise InputError("--long-run: this result is of an earlier version; run long_run.py build again")
    return {"views": [view_data(view, result) for view in result["views"]]}
