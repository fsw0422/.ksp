"""Split your gain by kind of investment, such as ETFs, stocks, bonds and crypto.

Each asset's realized and unrealized gains and its dividends go to the asset's group. Interest on cash, fees and taxes
are parts of their own. The parts add up to the gain of the comparison's view: value minus net money in.
"""

from collections import defaultdict

import finance_checks as checks

from .common import ZERO, InputError, money

GROUP_OF_CATEGORY = {"equities": "Stocks and funds", "bonds": "Bonds", "crypto": "Crypto", "gold": "Gold", "cash": "Cash"}
INTEREST, FEES, TAXES, NOT_GROUPED = "Interest on cash", "Fees", "Taxes", "Not grouped"
LAST = (INTEREST, FEES, TAXES)


def parse_groups(raw):
    """actual.asset_groups: the group of each asset, by asset ID, such as {"IE00BK5BQT80": "ETFs"}."""
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise InputError("actual.asset_groups must map asset IDs to group names")
    return {asset_id: checks.required_text(group, f"actual.asset_groups.{asset_id}") for asset_id, group in raw.items()}


def group_of(asset_id, groups, valuation):
    if asset_id in groups:
        return groups[asset_id]
    if asset_id in valuation:
        return GROUP_OF_CATEGORY.get(valuation[asset_id]["category"], valuation[asset_id]["category"].capitalize())
    return NOT_GROUPED


def actual_parts(realized, holdings, lumps, income_by_asset, account_fees, taxes, groups, valuation):
    """Before-tax parts of value minus net money in, plus the taxes paid inside the accounts."""
    parts = defaultdict(lambda: ZERO)
    for asset_id, bucket in realized.items():
        parts[group_of(asset_id, groups, valuation)] += bucket["gains"] + bucket["losses"]
    for holding in holdings:
        parts[group_of(holding["asset_id"], groups, valuation)] += holding["unrealized"]
    for lump in lumps:
        parts[lump["group"] or NOT_GROUPED] += lump["amount"]
    for asset_id, amount in income_by_asset.items():
        parts[INTEREST if asset_id is None else group_of(asset_id, groups, valuation)] += amount
    parts[FEES] += account_fees
    parts[TAXES] += taxes
    return dict(parts)


def view_parts(parts, basis, outside_tax_paid):
    """The parts for the comparison's view: before tax leaves taxes out; after tax adds tax paid through tax returns."""
    shown = dict(parts)
    if basis == "before_tax":
        shown.pop(TAXES, None)
    else:
        shown[TAXES] = shown.get(TAXES, ZERO) - outside_tax_paid
    groups = sorted((name for name in shown if name not in LAST), key=lambda name: -abs(shown[name]))
    return [{"group": name, "amount": shown[name]} for name in groups + [name for name in LAST if name in shown]]


def gain_by_group(parts, basis, outside_tax_paid, view, net_money_in):
    rows = view_parts(parts, basis, outside_tax_paid)
    total = sum((row["amount"] for row in rows), ZERO)
    actual_gain = view["actual_value"] - net_money_in
    return {
        "basis": basis, "parts": [{"group": row["group"], "amount": money(row["amount"])} for row in rows],
        "total": money(total), "benchmark_gain": money(view["benchmark_value"] - net_money_in),
        "difference": total - actual_gain,
        "not_grouped": [row["group"] for row in rows if row["group"] == NOT_GROUPED],
    }
