"""Both sides at each month end: value, net money in and gain.

A value that cannot be known is left out with its reason; it is never counted as zero.
"""

from calendar import monthrange
from datetime import date

from .common import CENT, ZERO, InputError, dec, money, parse_day
from .prices import PriceSeries

MAX_PRICE_AGE_DAYS = 7


def month_ends(start, end):
    """The last day of each month from start, then the valuation date itself."""
    days = []
    year, month = start.year, start.month
    while (year, month) <= (end.year, end.month):
        last = date(year, month, monthrange(year, month)[1])
        if last < end:
            days.append(last)
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return days + [end]


def account_points(account, spec):
    """Dated values of a whole account, for accounts whose holdings cannot be rebuilt from the events."""
    where = f"actual.account_values.{account}"
    if not isinstance(spec, dict):
        raise InputError(f"{where} must be an object")
    points = {}
    for index, item in enumerate(spec.get("points", [])):
        when = parse_day(item.get("date"), f"{where}.points[{index}].date")
        if when in points:
            raise InputError(f"{where}: duplicate date {when}")
        points[when] = dec(item.get("value"), f"{where}.points[{index}].value")
    if not points:
        raise InputError(f"{where}: no values supplied")
    return points


class ValueHistory:
    """What is known about the actual side's past: prices by asset, whole-account values and the life of each account."""

    def __init__(self, spec, events, benchmark, base_dir):
        self.prices = {asset: PriceSeries.load(f"actual.price_history.{asset}", item, base_dir)
                       for asset, item in (spec.get("price_history") or {}).items()}
        self.prices.setdefault(benchmark.asset_id, benchmark.prices)
        supplied = spec.get("account_values") or {}
        self.accounts = {account: account_points(account, item) for account, item in supplied.items()}
        self.sources = [{"account": account, "source": item.get("source"), "evidence": item.get("evidence", "unknown"),
                         "points": len(self.accounts[account])} for account, item in sorted(supplied.items())]
        self.lump_accounts = {event["account"] for event in events if event["type"] == "realized_lump"}
        self.first, self.last = {}, {}
        for event in events:
            self.first[event["account"]] = min(self.first.get(event["account"], event["date"]), event["date"])
            self.last[event["account"]] = max(self.last.get(event["account"], event["date"]), event["date"])

    def price(self, asset, day):
        found = self.prices[asset].latest(day) if asset in self.prices else None
        return found[1] if found and (day - found[0]).days <= MAX_PRICE_AGE_DAYS else None

    def account_value(self, account, day, state):
        """One account's value on a day, or the reasons it is unknown."""
        supplied = self.accounts.get(account, {}).get(day)
        if supplied is not None:
            return supplied, []
        cash = state["cash"].get(account, ZERO)
        held = {asset: quantity for (owner, asset), quantity in state["units"].items() if owner == account}
        if account in self.lump_accounts:
            return self.lump_account_value(account, day, cash, held)
        missing = sorted(asset for asset in held if self.price(asset, day) is None)
        if missing:
            return None, [f"{account}: no price within {MAX_PRICE_AGE_DAYS} days for {asset}" for asset in missing]
        return cash + sum((quantity * self.price(asset, day) for asset, quantity in held.items()), ZERO), []

    def lump_account_value(self, account, day, cash, held):
        """An account known only by its total result has a value before it opens and after it is empty."""
        closed = day >= self.last[account] and not held and abs(cash) < CENT
        if day < self.first[account] or closed:
            return ZERO, []
        return None, [f"{account}: no account value for this day"]

    def value(self, day, state):
        """All accounts together with money on its way between them, or the reasons the value is unknown."""
        total, unknown = state["in_transit"], []
        for account in sorted(set(self.first) | set(self.accounts)):
            value, reasons = self.account_value(account, day, state)
            total += value or ZERO
            unknown += reasons
        return (None if unknown else total), unknown


def tax_adjustment(basis, state, day, dated_taxes):
    """After tax: tax paid through tax returns by that day comes off. Before tax: recorded taxes are added back."""
    if basis == "before_tax":
        return -state["taxes"]
    return -sum((amount for paid_on, amount in dated_taxes if paid_on and date.fromisoformat(paid_on) <= day), ZERO)


def row(day, paid_in, actual_value, benchmark_value, unknown, others=()):
    out = {"date": str(day), "net_money_in": money(paid_in), "actual_value": money(actual_value),
           "benchmark_value": money(benchmark_value),
           "actual_gain": None if actual_value is None else money(actual_value - paid_in),
           "benchmark_gain": money(benchmark_value - paid_in)}
    if others:
        out["others"] = {item["id"]: {"value": money(item["strategy"].values[day]), "gain": money(item["strategy"].values[day] - paid_in)}
                         for item in others}
    if unknown:
        out["unknown"] = unknown
    return out


def month_end_series(history, portfolio, outside, benchmark, view, basis, days, others=()):
    """Rows for each month end, and a last row that is the valuation itself. Each other benchmark adds its value and gain."""
    rows = []
    for day in days[:-1]:
        state = portfolio.states[day]
        value, unknown = history.value(day, state)
        if value is not None:
            value += tax_adjustment(basis, state, day, outside["dated"])
        rows.append(row(day, state["net_money_in"], value, benchmark.values[day], unknown, others))
    rows.append(row(days[-1], portfolio.states[days[-1]]["net_money_in"], view["actual_value"], view["benchmark_value"], [], others))
    notes = [f"A holding is valued with its last price from the {MAX_PRICE_AGE_DAYS} days up to the month end."]
    if basis == "after_tax" and any(paid_on is None for paid_on, _ in outside["dated"]):
        notes.append("Tax paid through tax returns without paid_on is taken off in the last row only.")
    return {"basis": basis, "rows": rows, "unknown_month_ends": sum(1 for item in rows if item["actual_value"] is None),
            "account_value_sources": history.sources, "notes": notes}
