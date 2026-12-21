"""The card of stocks and gold over the long run on the comparison page: one graph of world stocks, the S&P 500, gold and an
80/20 mix since 2001 in euros, which can also start in 1970 with the S&P 500 and gold in dollars. Each start has its lines, a
table of each line's figures and the 10-year spans. Every text is made here, so the page only draws."""

from datetime import date

from finance_checks import InputError
from longrun.model import month_text

from . import style

HUES = {"stocks": "blue", "sp500": "red", "gold": "yellow", "mix": "aqua"}
IN_TEXT = {"stocks": "world stocks", "sp500": "the S&P 500"}
MINUS = "−"
PAST = "Past results over one period, not a forecast. The month it starts decides much of the result, as the 10-year stretches show."
TEXT = {
    "world": {"tab": "Since {year} (€)", "title": "World stocks, S&P 500 and gold since {year}", "symbol": "€", "money": "euros", "prices": "Euro-area",
              "notes": ["The S&P 500 is the US market alone. The 30% US tax on dividends is taken off it, since the world index also counts dividends after such taxes.",
                        "The mix is set back to 80% world stocks and 20% gold each December.",
                        "World stocks are taken at each month's end. The S&P 500 and gold are a month's average price in dollars, turned into euros at the rate of the month's last day. So their timing differs slightly, and a fall in an average looks a little smaller."]},
    "sp500": {"tab": "Since {year} ($)", "title": "S&P 500 and gold since {year}", "symbol": "$", "money": "dollars", "prices": "US",
              "notes": ["World stocks are missing here: their monthly history is free only from the end of 2000.",
                        "The S&P 500 is the US market alone, with each month's dividends put back in, before any tax on them. Both prices are a month's average.",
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


def named(line):
    """A line's name with its color, for the head of a table's column or row."""
    return {"label": line["label"], "color": style.HUES[HUES[line["id"]]]}


def duration(months):
    """Months in words, such as 6 years 3 months."""
    parts = [(months // 12, "year"), (months % 12, "month")]
    return " ".join(f"{count} {unit}{'' if count == 1 else 's'}" for count, unit in parts if count)


def fall_text(fall):
    return f"{percent(fall['fall'])}, {month_text(fall['from'])} to {month_text(fall['to'])}" if fall["from"] else "No fall"


def below_text(below):
    if not below["months"]:
        return "Never below an earlier high"
    return f"{duration(below['months'])}, from {month_text(below['from'])} " + (f"to {month_text(below['back'])}" if below["back"] else "and not back yet")


def figures(stats, symbol):
    """The table's rows, with a cell for each line: what 100 became, the return a year, the 10-year stretches, and the falls."""
    rows = ((f"{symbol}100 became", lambda found: f"{symbol}{found['became']:,.0f}"),
            ("A year", lambda found: percent(found["per_year"])),
            ("A year, after inflation", lambda found: percent(found["after_inflation"])),
            ("Worst 10 years, a year", lambda found: percent(found["spans"]["worst"])),
            ("Typical 10 years, a year", lambda found: percent(found["spans"]["typical"])),
            ("Best 10 years, a year", lambda found: percent(found["spans"]["best"])),
            ("Worst fall", lambda found: fall_text(found["worst_fall"])),
            ("Longest below an earlier high", lambda found: below_text(found["longest_below"])))
    return [{"label": label, "cells": [cell(found) for found in stats]} for label, cell in rows]


def ahead_text(ahead):
    """How often gold came out ahead, and what the 10-year stretches in the tables are."""
    counts = " and ".join(f"of {IN_TEXT[key]} in {count}" for key, count in ahead["gold_ahead"].items())
    return (f"One 10-year stretch starts at each month's end, {ahead['spans']} in all, and the typical one is their middle. Gold came out ahead "
            f"{counts}. The stretches overlap, so {ahead['years']:g} years hold only about {ahead['years'] / 10:.1f} separate 10-year periods.")


def monthly_data(view, text):
    """The table of the same amount paid in at each month's end, where the view has it."""
    paid, symbol = view.get("monthly"), text["symbol"]
    if not paid:
        return None
    ahead, stocks = paid["ahead"], next(IN_TEXT[line["id"]] for line in view["lines"] if line["id"] in IN_TEXT)
    return {"title": f"{symbol}{paid['pay']:,.0f} paid in at each month's end",
            "head": ["", "Paid in", "Became", "A year, on the money paid in"],
            "rows": [{**named(line), "cells": [f"{symbol}{paid['paid']:,.0f}", f"{symbol}{paid['lines'][line['id']]['value']:,.0f}", percent(paid["lines"][line["id"]]["per_year"])]}
                     for line in view["lines"]],
            "note": f"Each payment counts from its own month. With such payments, gold came out ahead of {stocks} in "
                    f"{ahead['gold_ahead']} of {ahead['spans']} 10-year stretches."}


def view_data(view, result):
    """One view's lines, tables, notes and sources."""
    text, found, lines, rise = TEXT[view["id"]], view["stats"], view["lines"], view["inflation"]
    start, end, symbol, year = month_text(view["start"]), month_text(view["end"]), text["symbol"], int(view["start"][:4]) + 1
    guessed = view.get("dividends_guessed") or []
    return {
        "id": view["id"], "tab": text["tab"].format(year=year), "title": text["title"].format(year=year), "symbol": symbol,
        "subtitle": f"What {symbol}100 put in at the end of {start} became, in {text['money']}, month by month to {end}, with dividends. "
                    "Before your own tax and fund costs. It stays the same whichever period is chosen above.",
        "months": view["months"],
        "series": [{**named(line), "values": line["values"],
                    "legend": f"{line['label']}, {percent(found[line['id']]['per_year'])} a year"} for line in lines],
        "head": ["", *map(named, lines)],
        "rows": figures([found[line["id"]] for line in lines], symbol),
        "spans_head": ["10 years", *map(named, lines)],
        "spans": [{"label": span["label"], "cells": [percent(span["returns"][line["id"]]) for line in lines]} for span in view["spans"]],
        "ahead": ahead_text(view["ahead"]),
        "monthly": monthly_data(view, text),
        "notes": [PAST, f"After inflation: {text['prices']} consumer prices rose {percent(rise['per_year'])} a year to {month_text(rise['to'])}.",
                  *text["notes"],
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
    if not all("inflation" in view for view in result.get("views") or [{}]):
        raise InputError("--long-run: this result is of an earlier version; run long_run.py fetch and build again")
    return {"views": [view_data(view, result) for view in result["views"]]}
