"""What 100 put in once became, month by month, before tax and fund costs, in two views: world stocks, gold and a mix of 80%
world stocks and 20% gold since 2001 in euros, and the S&P 500 with its dividends against gold since 1970 in dollars. The
mix is set back to 80/20 each December. It describes the past in general, never what one person should buy or sell."""

from finance_checks import InputError

MIX = 0.8  # world stocks' share of the mix
SPAN = 120  # months in a 10-year span
START = 100.0
PAY = 100.0  # paid in at each month's end, where a view also shows monthly payments
PARTS = ("stocks", "gold", "rates", "sp500")
VIEWS = (
    {"id": "world", "currency": "EUR", "needs": ("stocks", "gold", "rates"), "monthly": False,
     "lines": (("stocks", "World stocks", 1.0), ("gold", "Gold", 0.0), ("mix", "80% world stocks, 20% gold", MIX))},
    {"id": "sp500", "currency": "USD", "needs": ("sp500", "gold"), "from": "1969-12", "monthly": True,
     "lines": (("stocks", "S&P 500", 1.0), ("gold", "Gold", 0.0))},
)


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


def joined(series, view=VIEWS[0]):
    """The months all of a view's sources have, as (month, stocks, gold in the view's currency), oldest first. A month missing
    in between is refused, since the lines would jump over it."""
    for name in view["needs"]:
        if not (series.get(name) or {}).get("months"):
            raise InputError(f"{name}: no months; fetch again ({(series.get(name) or {}).get('failed', 'missing')})")
    gold = {row["month"]: row["usd"] for row in series["gold"]["months"]}
    if "sp500" in view["needs"]:
        stocks = with_dividends(series["sp500"]["months"])
    else:
        stocks = {row["month"]: row["level"] for row in series["stocks"]["months"]}
        rates = {row["month"]: row["rate"] for row in series["rates"]["months"]}
        gold = {month: usd / rates[month] for month, usd in gold.items() if month in rates}
    months = sorted(month for month in set(stocks) & set(gold) if month >= view.get("from", ""))
    if len(months) < SPAN + 1:
        raise InputError(f"Only {len(months)} months in common; a 10-year span needs {SPAN + 1}")
    for before, month in zip(months, months[1:]):
        if month != next_month(before):
            raise InputError(f"A month is missing between {before} and {month}")
    return [(month, stocks[month], gold[month]) for month in months]


def growth(rows, share, pay=0.0):
    """What 100 became at each month's end, with stocks at this share and gold at the rest, set back to it each December.
    With pay, nothing is put in at the start: that much is paid in at each month's end but the last."""
    in_stocks, in_gold, found = (0.0, 0.0, []) if pay else (START * share, START * (1 - share), [])
    for at, (month, level, gold) in enumerate(rows):
        if at:
            _, level_before, gold_before = rows[at - 1]
            in_stocks, in_gold = in_stocks * level / level_before, in_gold * gold / gold_before
        if at < len(rows) - 1:
            in_stocks, in_gold = in_stocks + pay * share, in_gold + pay * (1 - share)
        found.append(in_stocks + in_gold)
        if month.endswith("-12"):
            in_stocks, in_gold = share * found[-1], (1 - share) * found[-1]
    return found


def per_year(ratio, months):
    return ratio ** (12 / months) - 1


def paid_return(value, count):
    """The return a year that turns this many monthly payments into the value, each payment counted from its own month."""
    low, high = -0.99, 10.0
    for _ in range(100):
        rate = (low + high) / 2
        worth = sum(PAY * (1 + rate) ** (months / 12) for months in range(1, count + 1))
        low, high = (rate, high) if worth < value else (low, rate)
    return rate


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


def monthly(rows, lines):
    """The same amount paid in at each month's end: what each line became, its return a year on the money paid in, and in
    how many 10-year spans of such payments gold came out ahead of stocks."""
    count = len(rows) - 1
    values = {key: growth(rows, share, PAY)[-1] for key, _, share in lines}
    tens = [rows[at:at + SPAN + 1] for at in range(len(rows) - SPAN)]
    return {"pay": PAY, "paid": PAY * count,
            "lines": {key: {"value": round(value, 2), "per_year": paid_return(value, count)} for key, value in values.items()},
            "ahead": {"spans": len(tens), "gold_ahead": sum(1 for ten in tens if growth(ten, 0.0, PAY)[-1] > growth(ten, 1.0, PAY)[-1])}}


def view_result(series, view):
    """One view's lines, each line's figures, the 10-year spans, and how often gold came out ahead of stocks."""
    rows = joined(series, view)
    months = [row[0] for row in rows]
    lines = [{"id": key, "label": label, "exact": growth(rows, share)} for key, label, share in view["lines"]]
    by_id = {line["id"]: line["exact"] for line in lines}
    count = len(months) - SPAN
    ahead = sum(1 for at in range(count) if by_id["gold"][at + SPAN] / by_id["gold"][at] > by_id["stocks"][at + SPAN] / by_id["stocks"][at])
    guessed = [row["month"] for row in series["sp500"]["months"] if row["dividend"] is None and row["month"] in months] if "sp500" in view["needs"] else []
    return {
        "id": view["id"], "currency": view["currency"], "start": months[0], "end": months[-1], "months": months,
        "lines": [{"id": line["id"], "label": line["label"], "values": [round(value, 2) for value in line["exact"]]} for line in lines],
        "stats": {line["id"]: stats(months, line["exact"]) for line in lines},
        "spans": table_spans(months, lines),
        "ahead": {"spans": count, "gold_ahead": ahead, "years": round((len(months) - 1) / 12, 1)},
        **({"monthly": monthly(rows, view["lines"])} if view["monthly"] else {}),
        "dividends_guessed": guessed,
        "sources": [{"what": series[name]["what"], "source": series[name]["source"], **({"file": series[name]["file"]} if series[name].get("file") else {}),
                     "newest": series[name]["months"][-1]["month"]} for name in view["needs"]],
        "stale": [{"what": series[name]["what"], "failed": series[name]["failed"]} for name in view["needs"] if series[name].get("failed")],
    }


def build(series):
    """Each view that its sources allow. A view whose source has no months is left out, with the reason; none at all is an error."""
    views, left_out = [], []
    for view in VIEWS:
        try:
            views.append(view_result(series, view))
        except InputError as exc:
            left_out.append({"id": view["id"], "why": str(exc)})
    if not views:
        raise InputError("; ".join(item["why"] for item in left_out))
    return {"kind": "long_run", "fetched_on": series.get("fetched_on"), "views": views, "left_out": left_out}
