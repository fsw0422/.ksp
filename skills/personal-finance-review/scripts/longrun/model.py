"""How the S&P 500 and gold grew since 1970, month by month, in dollars, before the investor's own tax and fund costs. Both
lines start at 100. It describes the past in general, never what one person should buy or sell."""

from statistics import median

from finance_checks import InputError
from .moves import noted_moves, saved_notes

FROM = "1969-12"
SPAN = 120  # months in a 10-year span
START = 100.0
PARTS = ("sp500", "gold")  # the sources, and the lines they become
LABELS = {"sp500": "S&P 500", "gold": "Gold"}


def next_month(month):
    year, number = int(month[:4]), int(month[5:])
    return f"{year + number // 12}-{number % 12 + 1:02d}"


def with_dividends(rows):
    """The S&P 500 with each month's dividend put back in, as {month: level}. A row's dividend is a year's, so a month gets a
    twelfth. A month whose dividend is not out yet takes the last one known."""
    levels, level, dividend = {}, START, 0.0
    for before, row in zip([None, *rows], rows):
        dividend = dividend if row["dividend"] is None else row["dividend"]
        if before:
            level *= (row["price"] + dividend / 12) / before["price"]
        levels[row["month"]] = level
    return levels


def joined(series):
    """The months that both lines have, oldest first, and each line's levels from 100. A month missing in between is refused,
    since the lines would jump over it."""
    for name in PARTS:
        if not (series.get(name) or {}).get("months"):
            raise InputError(f"{name}: no months; fetch again ({(series.get(name) or {}).get('failed', 'missing')})")
    found = {"sp500": with_dividends(series["sp500"]["months"]), "gold": {row["month"]: row["usd"] for row in series["gold"]["months"]}}
    months = sorted(month for month in found["sp500"].keys() & found["gold"].keys() if month >= FROM)
    if len(months) < SPAN + 1:
        raise InputError(f"Only {len(months)} months in common; a 10-year span needs {SPAN + 1}")
    for before, month in zip(months, months[1:]):
        if month != next_month(before):
            raise InputError(f"A month is missing between {before} and {month}")
    return months, {name: [START * levels[month] / levels[months[0]] for month in months] for name, levels in found.items()}


def fall_before(levels):
    """The S&P 500's worst fall before the lines start, with the month it was back at its old high. None when the history
    starts no earlier, or when a fall since then was deeper, since the graph then shows the worst one itself."""
    months = sorted(levels)
    values = [levels[month] for month in months]
    count = sum(month <= FROM for month in months)
    if count < 2:
        return None
    worst = worst_fall(months[:count], values[:count])
    if not worst["from"] or worst["fall"] >= worst_fall(months[count - 1:], values[count - 1:])["fall"]:
        return None
    high = levels[worst["from"]]
    return {**worst, "back": next((month for month in months if month > worst["to"] and levels[month] >= high), None)}


def per_year(ratio, months):
    return ratio ** (12 / months) - 1


def worst_fall(months, values):
    """The largest fall from a high, with the high's month and the low's."""
    high, worst = 0, {"fall": 0.0, "from": None, "to": None}
    for at, value in enumerate(values):
        high = at if value > values[high] else high
        if value / values[high] - 1 < worst["fall"]:
            worst = {"fall": value / values[high] - 1, "from": months[high], "to": months[at]}
    return worst


def longest_below(months, values):
    """The most months in a row below an earlier high: from the high's month to the month that passed it, or to the end."""
    high, longest = 0, {"months": 0, "from": None, "back": None}
    for at, value in enumerate([*values, float("inf")]):
        if value >= values[high]:
            if at - high - 1 > longest["months"]:
                longest = {"months": at - high - 1, "from": months[high], "back": months[at] if at < len(values) else None}
            high = min(at, len(values) - 1)
    return longest


def spans(values):
    """Each 10-year span's return a year, by its first month's end."""
    return [per_year(values[at + SPAN] / values[at], SPAN) for at in range(len(values) - SPAN)]


def inflation(months, prices):
    """How much prices rose a year from the first month to the newest one whose price index is out, with that month. The
    newest index comes out weeks after the month, so it can end earlier than the lines."""
    known = [at for at, month in enumerate(months) if month in prices]
    if not known or known[0] or not known[-1]:
        raise InputError(f"No consumer prices from {months[0]} on; fetch again")
    return {"per_year": per_year(prices[months[known[-1]]] / prices[months[0]], known[-1]), "to": months[known[-1]]}


def after_inflation(months, values, rise):
    """A line's return a year to the same month as the inflation, less that inflation: what the money can buy."""
    at = months.index(rise["to"])
    return (1 + per_year(values[at] / values[0], at)) / (1 + rise["per_year"]) - 1


def stats(months, values, rise):
    found = spans(values)
    low, high = min(range(len(found)), key=found.__getitem__), max(range(len(found)), key=found.__getitem__)
    return {"per_year": per_year(values[-1] / values[0], len(values) - 1),
            "after_inflation": after_inflation(months, values, rise),
            "worst_fall": worst_fall(months, values), "longest_below": longest_below(months, values),
            "spans": {"worst": found[low], "worst_from": months[low], "typical": median(found), "best": found[high], "best_from": months[high]}}


MONTH_NAMES = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def month_text(month):
    return f"{MONTH_NAMES[int(month[5:]) - 1]} {month[:4]}"


def span_label(start, end):
    """The months a span covers: after the start's month end, to the end's. From December to December, just the years."""
    if start.endswith("-12") and end.endswith("-12"):
        return f"{int(start[:4]) + 1}–{end[:4]}"
    return f"{month_text(next_month(start))} – {month_text(end)}"


def table_spans(months, lines):
    """10-year spans one after the other from the start, and the latest 10 years, with each line's return a year."""
    last = len(months) - 1
    starts = list(range(0, last - SPAN + 1, SPAN))
    starts += [] if last - SPAN in starts else [last - SPAN]
    return [{"label": span_label(months[at], months[at + SPAN]), "from": months[at], "to": months[at + SPAN],
             "returns": {name: per_year(values[at + SPAN] / values[at], SPAN) for name, values in lines.items()}} for at in starts]


def build(series):
    """The lines, each line's figures, the 10-year spans, how often gold came out ahead, and the strongest and weakest 12
    months with their notes."""
    months, lines = joined(series)
    rise = inflation(months, {row["month"]: row["cpi"] for row in series["sp500"]["months"] if row.get("cpi")})
    tens = {name: spans(values) for name, values in lines.items()}
    return {
        "kind": "long_run", "fetched_on": series.get("fetched_on"), "currency": "USD", "start": months[0], "end": months[-1], "months": months,
        "lines": [{"id": name, "label": LABELS[name], "values": [round(value, 2) for value in lines[name]]} for name in PARTS],
        "stats": {name: stats(months, lines[name], rise) for name in PARTS},
        "inflation": rise,
        "before": fall_before(with_dividends(series["sp500"]["months"])),
        "spans": table_spans(months, lines),
        "ahead": {"spans": len(tens["gold"]), "gold_ahead": sum(gold > stocks for gold, stocks in zip(tens["gold"], tens["sp500"])),
                  "years": round((len(months) - 1) / 12, 1)},
        "moves": noted_moves(months, lines, saved_notes()),
        "dividends_guessed": [row["month"] for row in series["sp500"]["months"] if row["dividend"] is None and row["month"] in months],
        "sources": [{"what": series[name]["what"], "source": series[name]["source"], **({"file": series[name]["file"]} if series[name].get("file") else {}),
                     "newest": series[name]["months"][-1]["month"]} for name in PARTS],
        "stale": [{"what": series[name]["what"], "failed": series[name]["failed"]} for name in PARTS if series[name].get("failed")],
    }
