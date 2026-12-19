"""Your gain by kind of investment, year by year.

At each year end the parts are put together again from what the ledger had then: each asset's results so far, what
was held at that day's price minus its cost, and the income, fees and taxes so far. A closed account known only by its
total result counts with its account value minus the money that went into it. A year's parts are the change from the
year before. A year end with an unknown value joins its year with the next one, such as "2020-2021".
"""

from datetime import date

from .common import CENT, ZERO, D, money, xirr
from .forecast import open_taxes
from .groups import collect, ordered, shown_parts


def lump_accounts(portfolio):
    """The group and label of each account known only by its total result."""
    return {event["account"]: (event["group"], event["label"]) for event in portfolio.events if event["type"] == "realized_lump"}


def parts_at(day, state, history, portfolio, basis, dated_taxes, assessed=None):
    """The shown parts so far at a day, or None when a value is unknown that day."""
    lumps, unrealized, lump_items = lump_accounts(portfolio), {}, []
    held = {}
    for (account, asset_id), quantity in state["units"].items():
        if account not in lumps:
            held[asset_id] = held.get(asset_id, ZERO) + quantity
    for asset_id, quantity in held.items():
        price = history.price(asset_id, day)
        if price is None:
            return None
        unrealized[asset_id] = quantity * price - state["cost"].get(asset_id, ZERO)
    sources = state["by_source"]
    for account, (group, label) in lumps.items():
        value, reasons = history.account_value(account, day, state)
        if reasons:
            return None
        inside = sum((amount for (_, owner), amount in sources["income"].items() if owner == account), ZERO)
        inside += sources["fees"].get(account, ZERO) + sources["taxes"].get(account, ZERO)
        lump_items.append((group, label, value - state["account_flows"].get(account, ZERO) - inside))
    parts = collect(state["realized"], unrealized, lump_items, {kind: sources.get(kind, {}) for kind in ("income", "fees", "taxes")}, portfolio)
    paid = sum((amount for paid_on, amount in dated_taxes if paid_on and date.fromisoformat(paid_on) <= day), ZERO)
    return shown_parts(parts, basis, paid, open_taxes(portfolio, assessed, day))


def change(end, start):
    """end minus start, item by item; items that did not change are left out."""
    out = {}
    for group in set(end) | set(start):
        items = {}
        for label in set(end.get(group, {})) | set(start.get(group, {})):
            amount = end.get(group, {}).get(label, ZERO) - start.get(group, {}).get(label, ZERO)
            if abs(amount) >= D("0.005"):
                items[label] = amount
        if items:
            out[group] = items
    return out


def period_label(first, last):
    return str(first) if first == last else f"{first}–{last}"


def returns(start, end, rows, flows):
    """Your return and the benchmark's from start to end, counting when each deposit arrived (money-weighted).

    A stretch longer than a year gives the rate per year; a shorter one gives the return over the stretch itself,
    since a few months turned into a yearly rate would mislead. start None means from the first deposit.
    """
    values = {row["date"]: row for row in rows}
    inside = [(when, -amount) for when, amount in sorted(flows.items()) if (start is None or when > start) and when <= end]
    first = start or min((when for when, _ in inside), default=end)
    years = (end - first).days / 365.0
    out = {"return_per_year": years > 366 / 365.0}

    def rate_of(value_at):
        opening = [] if start is None else [(start, -value_at(values[str(start)]))]
        rate = xirr(opening + inside + [(end, value_at(values[str(end)]))])
        if rate is not None and not out["return_per_year"]:
            rate = (1.0 + rate) ** years - 1.0
        return None if rate is None else round(rate, 6) + 0.0  # + 0.0 turns -0.0 into 0.0

    for side in ("actual", "benchmark"):
        out[f"{side}_return"] = rate_of(lambda row, side=side: D(row[f"{side}_value"]))
    if "others" in rows[-1]:
        out["others_return"] = {key: rate_of(lambda row, key=key: D(row["others"][key]["value"])) for key in rows[-1]["others"]}
    return out


def others_gains(row):
    """The other benchmarks' gains in a month-end row, by id; none in a comparison without other benchmarks."""
    return {key: D(item["gain"]) for key, item in (row.get("others") or {}).items()}


def by_year(portfolio, history, benchmark, final_parts, basis, outside, rows, flows, assessed=None):
    """Periods of whole years where both ends are known, each with its parts, your gain and the benchmark's.

    assessed is the last day of the last tax year with an assessment; tax taken inside the accounts after it is a forecast.
    """
    gains = {row["date"]: row for row in rows}
    year_ends = [day for day in portfolio.states if day.month == 12 and day.day == 31 and str(day) in gains]
    points, misses = [(None, {}, ZERO, ZERO, {})], []
    for day in sorted(year_ends):
        found = parts_at(day, portfolio.states[day], history, portfolio, basis, outside["dated"], assessed)
        row = gains[str(day)]
        if found is None or row["actual_gain"] is None:
            continue
        total = sum((sum(items.values(), ZERO) for items in found.values()), ZERO)
        if abs(total - D(row["actual_gain"])) >= CENT:
            misses.append(f"{day}: parts {money(total)}, gain {row['actual_gain']}")
        points.append((day, found, D(row["actual_gain"]), D(row["benchmark_gain"]), others_gains(row)))
    last = rows[-1]
    points.append((date.fromisoformat(last["date"]), final_parts, D(last["actual_gain"]), D(last["benchmark_gain"]), others_gains(last)))
    first_year = min(portfolio.states).year
    periods = []
    for (start, before, gain0, bench0, others0), (end, after, gain1, bench1, others1) in zip(points, points[1:]):
        parts = ordered(change(after, before))
        periods.append({"label": period_label(first_year if start is None else start.year + 1, end.year),
                        "start": None if start is None else str(start), "end": str(end),
                        "parts": [{**part, "amount": money(part["amount"])} for part in parts],
                        "total": money(gain1 - gain0), "benchmark_gain": money(bench1 - bench0),
                        **({"others_gain": {key: money(gain - others0.get(key, ZERO)) for key, gain in others1.items()}} if others1 else {}),
                        **returns(start, end, rows, flows)})
    return periods, misses
