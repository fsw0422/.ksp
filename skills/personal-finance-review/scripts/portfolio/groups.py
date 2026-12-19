"""Split your gain by kind of investment, such as ETFs, stocks, bonds and crypto, and list what is inside each kind.

Each asset's realized and unrealized gains and its dividends go to the asset's group. Interest on cash, fees and taxes
are parts of their own. The parts add up to the gain of the comparison's view: value minus net money in.
"""

from collections import defaultdict

import finance_checks as checks

from .common import ZERO, InputError, money
from .forecast import SUFFIX

GROUP_OF_CATEGORY = {"equities": "Stocks and funds", "bonds": "Bonds", "crypto": "Crypto", "gold": "Gold", "cash": "Cash"}
INTEREST, FEES, TAXES, NOT_GROUPED = "Interest on cash", "Fees", "Taxes", "Not grouped"
LAST = (INTEREST, FEES, TAXES)
RETURNS = "Tax paid through tax returns"


def parse_groups(raw, name):
    """actual.asset_groups, asset_labels or account_labels: a name by asset or account ID, such as {"IE00BK5BQT80": "ETFs"}."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise InputError(f"actual.{name} must map IDs to names")
    return {asset_id: checks.required_text(value, f"actual.{name}.{asset_id}") for asset_id, value in raw.items()}


def group_of(asset_id, portfolio):
    if asset_id in portfolio.groups:
        return portfolio.groups[asset_id]
    item = portfolio.valuation.get(asset_id)
    return GROUP_OF_CATEGORY.get(item["category"], item["category"].capitalize()) if item else NOT_GROUPED


def label_of(asset_id, portfolio):
    item = portfolio.valuation.get(asset_id)
    return portfolio.labels.get(asset_id) or (item["label"] if item and item["label"] != asset_id else asset_id)


def collect(realized, unrealized, lumps, by_source, portfolio):
    """{group: {item label: amount}} from results by asset, lump results [(group, label, amount)] and amounts by account."""
    parts = defaultdict(lambda: defaultdict(lambda: ZERO))

    def add(asset_id, amount):
        parts[group_of(asset_id, portfolio)][label_of(asset_id, portfolio)] += amount

    for found in (realized, unrealized):
        for asset_id, amount in found.items():
            add(asset_id, amount)
    for group, label, amount in lumps:
        parts[group or NOT_GROUPED][label or "Closed account"] += amount
    for (asset_id, account), amount in by_source["income"].items():
        if asset_id is None:
            parts[INTEREST][portfolio.account_labels.get(account, account)] += amount
        else:
            add(asset_id, amount)
    for kind, group in (("fees", FEES), ("taxes", TAXES)):
        for account, amount in by_source[kind].items():
            if amount:
                parts[group][portfolio.account_labels.get(account, account)] += amount
    return parts


def actual_parts(ledger, holdings, portfolio):
    """Before-tax parts of value minus net money in at the valuation date, plus taxes paid inside the accounts."""
    realized = {asset_id: bucket["gains"] + bucket["losses"] for asset_id, bucket in ledger.realized.items()}
    unrealized = {holding["asset_id"]: holding["unrealized"] for holding in holdings}
    lumps = [(lump["group"], lump["label"], lump["amount"]) for lump in ledger.lumps]
    return collect(realized, unrealized, lumps, ledger.by_source, portfolio)


def shown_parts(parts, basis, outside_tax_paid, open_taxes=None):
    """The parts for the comparison's view: before tax leaves taxes out; after tax adds tax paid through tax returns.

    open_taxes, tax taken in years without an assessment by account label, becomes forecast items of their own.
    """
    shown = {group: dict(items) for group, items in parts.items()}
    if basis == "before_tax":
        shown.pop(TAXES, None)
        return shown
    if outside_tax_paid:
        shown.setdefault(TAXES, {})[RETURNS] = -outside_tax_paid
    for label, amount in (open_taxes or {}).items():
        taxes = shown.setdefault(TAXES, {})
        taxes[label + SUFFIX] = amount
        taxes[label] = taxes.get(label, ZERO) - amount
        if not taxes[label]:
            del taxes[label]
    return shown


def row_of(name, items):
    """One group with its items, largest first. Forecast items are marked, and the row names their sum."""
    found = [{"label": label, "amount": money(amount), **({"forecast": True} if label.endswith(SUFFIX) else {})}
             for label, amount in sorted(items.items(), key=lambda item: -abs(item[1]))]
    forecast = sum((amount for label, amount in items.items() if label.endswith(SUFFIX)), ZERO)
    return {"group": name, "amount": sum(items.values(), ZERO), "items": found, **({"forecast": money(forecast)} if forecast else {})}


def ordered(shown):
    """Rows of groups, largest first, then interest, fees and taxes; each with its items, largest first."""
    totals = {group: sum(items.values(), ZERO) for group, items in shown.items()}
    groups = sorted((name for name in shown if name not in LAST), key=lambda name: -abs(totals[name]))
    return [row_of(name, shown[name]) for name in groups + [name for name in LAST if name in shown]]


def gain_by_group(shown, basis, view, net_money_in):
    rows = ordered(shown)
    total = sum((row["amount"] for row in rows), ZERO)
    return {
        "basis": basis, "parts": [{**row, "amount": money(row["amount"])} for row in rows],
        "total": money(total), "benchmark_gain": money(view["benchmark_value"] - net_money_in),
        "difference": total - (view["actual_value"] - net_money_in),
        "not_grouped": [row["group"] for row in rows if row["group"] == NOT_GROUPED],
    }
