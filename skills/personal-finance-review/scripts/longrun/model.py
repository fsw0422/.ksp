"""What 100 put in once became, month by month, before the investor's own tax and fund costs, from two starts: world stocks,
the S&P 500, gold and a mix of 80% world stocks and 20% gold since 2001 in euros, and the S&P 500 and gold since 1970 in
dollars. The mix is set back to 80/20 each December. It describes the past in general, never what one person should buy
or sell."""

from statistics import median

from finance_checks import InputError

MIX = 0.8  # world stocks' share of the mix
SPAN = 120  # months in a 10-year span
START = 100.0
PAY = 100.0  # paid in at each month's end, where a view also shows monthly payments
US_TAX = 0.3  # the US tax on dividends that MSCI takes off in its net indexes, for an investor without a tax treaty
PARTS = ("stocks", "gold", "rates", "sp500", "prices")
STOCKS = ("stocks", "sp500")  # the lines that gold is counted against
WORLD, SP500, GOLD = ("stocks", "World stocks", {"stocks": 1.0}), ("sp500", "S&P 500", {"sp500": 1.0}), ("gold", "Gold", {"gold": 1.0})
VIEWS = (  # a line is its id, its name, and the shares of what it holds
    {"id": "world", "currency": "EUR", "needs": ("stocks", "sp500", "gold", "rates", "prices"), "dividends_kept": 1 - US_TAX, "monthly": False,
     "lines": (WORLD, SP500, GOLD, ("mix", "80% world stocks, 20% gold", {"stocks": MIX, "gold": 1 - MIX}))},
    {"id": "sp500", "currency": "USD", "needs": ("sp500", "gold"), "from": "1969-12", "dividends_kept": 1.0, "monthly": True,
     "lines": (SP500, GOLD)},
)


def next_month(month):
    year, number = int(month[:4]), int(month[5:])
    return f"{year + number // 12}-{number % 12 + 1:02d}"


def with_dividends(rows, kept=1.0):
    """The S&P 500 with each month's dividend put back in, or the share of it kept after tax, as {month: level}. A row's
    dividend is a year's, so a month gets a twelfth. A month whose dividend is not out yet takes the last one known."""
    levels, level, dividend = {}, START, 0.0
    for before, row in zip([None, *rows], rows):
        dividend = dividend if row["dividend"] is None else row["dividend"]
        if before:
            level *= (row["price"] + kept * dividend / 12) / before["price"]
        levels[row["month"]] = level
    return levels


def joined(series, view=VIEWS[0]):
    """The months that all of a view's lines have, as (month, {what is held: its level in the view's currency}), oldest
    first. A month missing in between is refused, since the lines would jump over it."""
    for name in view["needs"]:
        if not (series.get(name) or {}).get("months"):
            raise InputError(f"{name}: no months; fetch again ({(series.get(name) or {}).get('failed', 'missing')})")
    levels = {"gold": {row["month"]: row["usd"] for row in series["gold"]["months"]},
              "sp500": with_dividends(series["sp500"]["months"], view["dividends_kept"])}
    if view["currency"] == "EUR":
        rates = {row["month"]: row["rate"] for row in series["rates"]["months"]}
        levels = {name: {month: usd / rates[month] for month, usd in found.items() if month in rates} for name, found in levels.items()}
        levels["stocks"] = {row["month"]: row["level"] for row in series["stocks"]["months"]}
    months = sorted(month for month in set.intersection(*map(set, levels.values())) if month >= view.get("from", ""))
    if len(months) < SPAN + 1:
        raise InputError(f"Only {len(months)} months in common; a 10-year span needs {SPAN + 1}")
    for before, month in zip(months, months[1:]):
        if month != next_month(before):
            raise InputError(f"A month is missing between {before} and {month}")
    return [(month, {name: found[month] for name, found in levels.items()}) for month in months]


def consumer_prices(series, view):
    """The price index that belongs to the view's currency, as {month: index}: the euro area's, or the US one in Shiller's file."""
    if view["currency"] == "EUR":
        return {row["month"]: row["index"] for row in series["prices"]["months"]}
    return {row["month"]: row["cpi"] for row in series["sp500"]["months"] if row.get("cpi")}


def growth(rows, shares, pay=0.0):
    """What 100 became at each month's end, split into these shares, such as {"stocks": 0.8, "gold": 0.2}, and set back to
    them each December. With pay, nothing is put in at the start: that much is paid in at each month's end but the last."""
    held, found = {name: 0.0 if pay else START * share for name, share in shares.items()}, []
    for at, (month, levels) in enumerate(rows):
        if at:
            held = {name: value * levels[name] / rows[at - 1][1][name] for name, value in held.items()}
        if at < len(rows) - 1:
            held = {name: value + pay * shares[name] for name, value in held.items()}
        found.append(sum(held.values()))
        if month.endswith("-12"):
            held = {name: share * found[-1] for name, share in shares.items()}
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
    return {"became": round(values[-1], 2), "per_year": per_year(values[-1] / values[0], len(values) - 1),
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
             "returns": {line["id"]: per_year(line["exact"][at + SPAN] / line["exact"][at], SPAN) for line in lines}} for at in starts]


def monthly(rows, lines):
    """The same amount paid in at each month's end: what each line became, its return a year on the money paid in, and in
    how many 10-year spans of such payments gold came out ahead of stocks."""
    count = len(rows) - 1
    values = {key: growth(rows, shares, PAY)[-1] for key, _, shares in lines}
    stocks = next(shares for key, _, shares in lines if key in STOCKS)
    tens = [rows[at:at + SPAN + 1] for at in range(len(rows) - SPAN)]
    return {"pay": PAY, "paid": PAY * count,
            "lines": {key: {"value": round(value, 2), "per_year": paid_return(value, count)} for key, value in values.items()},
            "ahead": {"spans": len(tens), "gold_ahead": sum(1 for ten in tens if growth(ten, GOLD[2], PAY)[-1] > growth(ten, stocks, PAY)[-1])}}


def view_result(series, view):
    """One view's lines, each line's figures, the 10-year spans, and how often gold came out ahead of each kind of stocks."""
    rows = joined(series, view)
    months = [row[0] for row in rows]
    rise = inflation(months, consumer_prices(series, view))
    lines = [{"id": key, "label": label, "exact": growth(rows, shares)} for key, label, shares in view["lines"]]
    tens = {line["id"]: spans(line["exact"]) for line in lines}
    ahead = {key: sum(gold > stocks for gold, stocks in zip(tens["gold"], tens[key])) for key in STOCKS if key in tens}
    guessed = [row["month"] for row in series["sp500"]["months"] if row["dividend"] is None and row["month"] in months]
    return {
        "id": view["id"], "currency": view["currency"], "start": months[0], "end": months[-1], "months": months,
        "lines": [{"id": line["id"], "label": line["label"], "values": [round(value, 2) for value in line["exact"]]} for line in lines],
        "stats": {line["id"]: stats(months, line["exact"], rise) for line in lines},
        "inflation": rise,
        "spans": table_spans(months, lines),
        "ahead": {"spans": len(tens["gold"]), "gold_ahead": ahead, "years": round((len(months) - 1) / 12, 1)},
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
