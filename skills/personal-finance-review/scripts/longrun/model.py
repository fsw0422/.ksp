"""What €100 put in at the start became: world stocks, gold, and a mix of 80% world stocks and 20% gold that is set back to
80/20 each December. In euros, month by month, before tax and fund costs. It describes the past in general, never what
one person should buy or sell."""

from finance_checks import InputError

MIX = 0.8  # world stocks' share of the mix
SPAN = 120  # months in a 10-year span
START = 100.0
LINES = (("stocks", "World stocks", 1.0), ("gold", "Gold", 0.0), ("mix", "80% world stocks, 20% gold", MIX))
PARTS = ("stocks", "gold", "rates")


def next_month(month):
    year, number = int(month[:4]), int(month[5:])
    return f"{year + number // 12}-{number % 12 + 1:02d}"


def joined(series):
    """The months all three sources have, as (month, world stocks' level, gold in euros), oldest first. A month missing in
    between is refused, since the lines would jump over it."""
    for name in PARTS:
        if not (series.get(name) or {}).get("months"):
            raise InputError(f"{name}: no months; fetch again ({(series.get(name) or {}).get('failed', 'missing')})")
    stocks = {row["month"]: row["level"] for row in series["stocks"]["months"]}
    gold = {row["month"]: row["usd"] for row in series["gold"]["months"]}
    rates = {row["month"]: row["rate"] for row in series["rates"]["months"]}
    months = sorted(set(stocks) & set(gold) & set(rates))
    if len(months) < SPAN + 1:
        raise InputError(f"Only {len(months)} months in common; a 10-year span needs {SPAN + 1}")
    for before, month in zip(months, months[1:]):
        if month != next_month(before):
            raise InputError(f"A month is missing between {before} and {month}")
    return [(month, stocks[month], gold[month] / rates[month]) for month in months]


def growth(rows, share):
    """What 100 became at each month's end, with world stocks at this share and gold at the rest, set back to it each December."""
    in_stocks, in_gold, found = START * share, START * (1 - share), []
    for at, (month, level, gold) in enumerate(rows):
        if at:
            _, level_before, gold_before = rows[at - 1]
            in_stocks, in_gold = in_stocks * level / level_before, in_gold * gold / gold_before
        found.append(in_stocks + in_gold)
        if month.endswith("-12"):
            in_stocks, in_gold = share * found[-1], (1 - share) * found[-1]
    return found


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


def stats(months, values):
    found = spans(values)
    low, high = min(range(len(found)), key=found.__getitem__), max(range(len(found)), key=found.__getitem__)
    return {"became": round(values[-1], 2), "per_year": per_year(values[-1] / values[0], len(values) - 1),
            "worst_fall": worst_fall(months, values), "longest_below": longest_below(months, values),
            "spans": {"worst": found[low], "worst_from": months[low], "best": found[high], "best_from": months[high]}}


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
             "returns": {line["id"]: per_year(line["exact"][at + SPAN] / line["exact"][at], SPAN) for line in lines}} for at in starts]


def build(series):
    """The lines, each line's figures, the 10-year spans, and how often gold came out ahead of world stocks."""
    rows = joined(series)
    months = [row[0] for row in rows]
    lines = [{"id": key, "label": label, "share": share, "exact": growth(rows, share)} for key, label, share in LINES]
    by_id = {line["id"]: line["exact"] for line in lines}
    count = len(months) - SPAN
    ahead = sum(1 for at in range(count) if by_id["gold"][at + SPAN] / by_id["gold"][at] > by_id["stocks"][at + SPAN] / by_id["stocks"][at])
    return {
        "kind": "long_run", "currency": "EUR", "start": months[0], "end": months[-1], "fetched_on": series.get("fetched_on"),
        "months": months,
        "lines": [{"id": line["id"], "label": line["label"], "values": [round(value, 2) for value in line["exact"]]} for line in lines],
        "stats": {line["id"]: stats(months, line["exact"]) for line in lines},
        "spans": table_spans(months, lines),
        "ahead": {"spans": count, "gold_ahead": ahead, "years": round((len(months) - 1) / 12, 1)},
        "sources": [{"what": series[name]["what"], "source": series[name]["source"], **({"file": series[name]["file"]} if series[name].get("file") else {}),
                     "newest": series[name]["months"][-1]["month"]} for name in PARTS],
        "stale": [{"what": series[name]["what"], "failed": series[name]["failed"]} for name in PARTS if series[name].get("failed")],
    }
