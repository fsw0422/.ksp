"""The card of the S&P 500 and gold since 1970 on the comparison page: their lines, their strongest and weakest 12 months with
what was happening then, a table of figures and the 10-year spans. Every text is made here, so the page only draws."""

from datetime import date

from finance_checks import InputError
from longrun.model import month_text

from . import style

HUES = {"sp500": "red", "gold": "yellow"}
MINUS = "−"
CAUTION = ("A rule picks these 12 months, not a person. What was happening then isn't proof of the cause, "
           "and a similar event doesn't always move prices the same way.")
PAST = "Past results over one period, not a forecast. The month it starts decides much of the result, as the 10-year stretches show."
NOTES = ("The S&P 500 is the US market alone, with each month's dividends put back in, before any tax on them. Both prices are a month's average.",
         "Governments held gold near $35 an ounce until 1971, so 1970 is a low start for gold.",
         "In dollars: an investor in euros also gains or loses on the dollar's own moves.")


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


def figures(stats):
    """The table's rows, with a cell for each line: the return a year, the 10-year stretches, and the falls."""
    rows = (("A year", lambda found: percent(found["per_year"])),
            ("A year, after inflation", lambda found: percent(found["after_inflation"])),
            ("Worst 10 years, a year", lambda found: percent(found["spans"]["worst"])),
            ("Typical 10 years, a year", lambda found: percent(found["spans"]["typical"])),
            ("Best 10 years, a year", lambda found: percent(found["spans"]["best"])),
            ("Worst fall", lambda found: fall_text(found["worst_fall"])),
            ("Longest below an earlier high", lambda found: below_text(found["longest_below"])))
    return [{"label": label, "cells": [cell(found) for found in stats]} for label, cell in rows]


def ahead_text(ahead):
    """How often gold came out ahead, and what the 10-year stretches in the tables are."""
    return (f"One 10-year stretch starts at each month's end, {ahead['spans']} in all, and the typical one is their middle. Gold came out ahead "
            f"of the S&P 500 in {ahead['gold_ahead']}. The stretches overlap, so {ahead['years']:g} years hold only about {ahead['years'] / 10:.1f} separate 10-year periods.")


def before_text(fall, since):
    """The worst fall from before the first year, so that the graph doesn't make stocks look safer than their full history."""
    if not fall:
        return None
    back = f", and took until {fall['back'][:4]} to recover" if fall["back"] else ""
    return f"Before {since}, US stocks fell {abs(100 * fall['fall']):.0f}% from {fall['from'][:4]} to {fall['to'][:4]}{back}."


def signed(value):
    return (MINUS if value < 0 else "+") + f"{abs(100 * value):.0f}%"


def move_data(at, move, line):
    """One of the strongest or weakest 12 months: its number on the graph, its change, its months, and what was happening."""
    note = move["note"]
    return {**named(line), "line": move["line"], "number": at, "from": move["from"], "to": move["to"], "up": move["change"] > 0, "change": signed(move["change"]),
            "months": f"{month_text(move['from'])} to {month_text(move['to'])}.",
            "what": note["what"] if note else "No checked note yet.", "by": note["by"] if note else None, "url": note["source"] if note else None}


def long_run_data(result):
    """The card's lines, tables, notes and sources, from a result of long_run.py build."""
    if not is_long_run(result):
        raise InputError("--long-run takes a result of long_run.py build")
    if "moves" not in result:
        raise InputError("--long-run: this result is of an earlier version; run long_run.py build again")
    found, lines, rise, guessed = result["stats"], result["lines"], result["inflation"], result["dividends_guessed"]
    start, end, by_id = month_text(result["start"]), month_text(result["end"]), {line["id"]: line for line in lines}
    since = int(result["start"][:4]) + 1
    return {
        "title": f"S&P 500 and gold since {since}",
        "since": since,
        "subtitle": f"Each line's value against its own at the end of {start}, in dollars, month by month to {end}, with dividends: 2× is doubled. "
                    "Before tax and fund costs. The numbers mark the strongest and weakest 12 months: point at one, or tap it, to see what was happening then.",
        "months": result["months"],
        "series": [{**named(line), "id": line["id"], "values": line["values"],
                    "legend": f"{line['label']}, {percent(found[line['id']]['per_year'])} a year"} for line in lines],
        "caution": CAUTION,
        "before": before_text(result.get("before"), since),
        "head": ["", *map(named, lines)],
        "rows": figures([found[line["id"]] for line in lines]),
        "spans_head": ["10 years", *map(named, lines)],
        "spans": [{"label": span["label"], "cells": [percent(span["returns"][line["id"]]) for line in lines]} for span in result["spans"]],
        "ahead": ahead_text(result["ahead"]),
        "moves": [move_data(at, move, by_id[move["line"]]) for at, move in enumerate(result["moves"], 1)],
        "notes": [PAST, f"After inflation: US consumer prices rose {percent(rise['per_year'])} a year to {month_text(rise['to'])}.", *NOTES,
                  *([f"The dividends from {month_text(guessed[0])} on are not out yet, so the last ones known are used."] if guessed else []),
                  *[f"Not updated: {item['what']} ({item['failed']})." for item in result["stale"]]],
        "sources": [{"label": item["what"], "url": item["source"]} for item in result["sources"] if item["source"].startswith("https://")],
        "fetched": f"Data to {end}, fetched on {day_text(result['fetched_on'])}.",
    }
