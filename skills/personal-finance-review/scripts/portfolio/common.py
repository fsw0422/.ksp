"""Numbers, dates, FIFO lots and XIRR shared by the comparison model."""

from datetime import date
from decimal import Decimal, ROUND_HALF_UP, getcontext
import math

import finance_checks as checks

getcontext().prec = 60
D = Decimal
ZERO = D(0)
ONE = D(1)
CENT = D("0.01")
ACTUAL_QTY_EPS = D("1e-11")
MODEL_QTY_EPS = D("1e-17")
InputError = checks.InputError


def dec(value, label):
    return checks.decimal(value, label)


def opt_dec(value, label, default="0"):
    return dec(default if value is None or value == "" else value, label)


def parse_day(value, label):
    try:
        return date.fromisoformat(checks.required_text(value, label))
    except ValueError as exc:
        raise InputError(f"{label}: use an ISO date (YYYY-MM-DD)") from exc


def month_key(when):
    return f"{when.year:04d}-{when.month:02d}"


def money(value):
    return None if value is None else str(value.quantize(CENT, rounding=ROUND_HALF_UP))


def fifo_take(lots, quantity, label, eps):
    portions = []
    remaining = quantity
    for lot in lots:
        if remaining <= eps:
            break
        take = min(remaining, lot["qty"])
        share = take / lot["qty"]
        portions.append((lot, take, lot["cost"] * share, lot["vp"] * share))
        remaining -= take
    if remaining > eps:
        raise InputError(f"{label}: sale exceeds documented holdings by {remaining}")
    return portions


def fifo_commit(lots, portions, eps):
    for lot, take, cost, vp in portions:
        lot["qty"] -= take
        lot["cost"] -= cost
        lot["vp"] -= vp
    while lots and lots[0]["qty"] <= eps:
        lots.popleft()


def xirr(flows):
    """Annual money-weighted return for (date, amount) flows from the investor's view.

    Hand-written because the skill uses only the standard library, which has no XIRR.
    """
    if not any(amount < 0 for _, amount in flows) or not any(amount > 0 for _, amount in flows):
        return None
    origin = min(when for when, _ in flows)
    points = [((when - origin).days / 365.0, float(amount)) for when, amount in flows]

    def npv(rate):
        return sum(amount / (1.0 + rate) ** years for years, amount in points)

    low, high = -0.9999, 1e6  # high enough for a few weeks of a steep rise turned into a yearly rate
    if npv(low) * npv(high) > 0:
        return None
    for _ in range(300):
        middle = (low + high) / 2
        if npv(low) * npv(middle) <= 0:
            high = middle
        else:
            low = middle
    rate = (low + high) / 2
    return rate if math.isfinite(rate) else None
