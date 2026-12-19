"""Forecast: the part of your gain whose tax is not final yet.

Tax for a year is final only with its assessment. tax.assessed_through names the last year that has one. A later year
is open: tax taken inside the accounts in it is what the banks worked out so far, and its assessment can still change
it. That tax is the forecast part of the Taxes part, and your gain line is a forecast from the first day of the first
open year. Nothing is estimated: the amounts stay as recorded, and the forecast only marks them.
"""

from collections import defaultdict
from datetime import date

from .common import ZERO, InputError, money

SUFFIX = ", forecast"  # ends the label of a forecast item, such as "Broker, forecast"


def last_assessed_day(tax_spec, basis):
    """31 December of tax.assessed_through. None without it, or before tax, where no tax counts at all."""
    year = tax_spec.get("assessed_through")
    if year is None or basis != "after_tax":
        return None
    if type(year) is not int:
        raise InputError("tax.assessed_through must be a whole year, such as 2025")
    return date(year, 12, 31)


def open_taxes(portfolio, assessed, day):
    """Tax taken inside the accounts after the last assessed day and up to day, by account label."""
    if assessed is None or day <= assessed:
        return {}
    closed = (portfolio.states.get(assessed) or {"by_source": {"taxes": {}}})["by_source"]["taxes"]
    found = defaultdict(lambda: ZERO)
    for account, amount in portfolio.states[day]["by_source"]["taxes"].items():
        found[portfolio.account_labels.get(account, account)] += amount - closed.get(account, ZERO)
    return {label: amount for label, amount in found.items() if amount}


def describe(portfolio, assessed, end):
    """The forecast of a result: its open years, its first day and the tax taken in them so far. None without one."""
    if assessed is None or end <= assessed:
        return None
    return {"assessed_through": assessed.year, "from": str(date(assessed.year + 1, 1, 1)),
            "years": list(range(assessed.year + 1, end.year + 1)),
            "tax_so_far": money(sum(open_taxes(portfolio, assessed, end).values(), ZERO))}
