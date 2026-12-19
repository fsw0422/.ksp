"""What each account holds at the valuation date: its cash and each asset at its valuation price, by kind of investment.

Kinds are the groups of the gain by kind, such as ETFs or Crypto, and cash is a kind of its own. An account that holds
nothing, such as a closed one, is left out.
"""

from collections import defaultdict

from .common import ACTUAL_QTY_EPS, ZERO
from .groups import group_of, label_of

CASH = "Cash"


def held_by_account(ledger, holdings, portfolio):
    """[{account, label, value, kinds: [{kind, value, items: [{label, value}]}]}], kinds and items largest first.

    None when an account sold more of an asset than it had. The asset then moved between accounts without an event
    that says so, and a split by account would count it in the wrong one.
    """
    if any(quantity < -ACTUAL_QTY_EPS for quantity in ledger.units.values()):
        return None
    prices = {holding["asset_id"]: holding["price"] for holding in holdings}
    accounts = defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: ZERO)))
    for (account, asset_id), quantity in ledger.units.items():
        if quantity > ACTUAL_QTY_EPS and asset_id in prices:
            accounts[account][group_of(asset_id, portfolio)][label_of(asset_id, portfolio)] += quantity * prices[asset_id]
    for account, cash in ledger.cash.items():
        if cash:
            accounts[account][CASH][portfolio.account_labels.get(account, account)] += cash
    return [{"account": account, "label": portfolio.account_labels.get(account, account),
             "value": sum((sum(items.values(), ZERO) for items in kinds.values()), ZERO), "kinds": largest_first(kinds)}
            for account, kinds in sorted(accounts.items())]


def largest_first(kinds):
    rows = [{"kind": kind, "value": sum(items.values(), ZERO),
             "items": [{"label": label, "value": value} for label, value in sorted(items.items(), key=lambda item: -item[1])]}
            for kind, items in kinds.items()]
    return sorted(rows, key=lambda row: -row["value"])
