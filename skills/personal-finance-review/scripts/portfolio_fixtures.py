"""Synthetic model inputs shared by the portfolio tests; no personal records."""

GERMAN = {"mode": "de", "filing": "single", "church_tax_rate": "0", "apply_allowance": False}


def series(points):
    return {"points": [{"date": when, "price": price} for when, price in points]}


def model(events, price_points, valuation=None, tax=None, **benchmark):
    return {
        "currency": "EUR", "start_date": events[0]["date"], "valuation_date": price_points[-1][0],
        "actual": {"events": events, "valuation_prices": valuation or {}},
        "benchmark": {"label": "Fund", "asset_id": "FUND", "prices": series(price_points), "invested_fraction": "0.9",
                      "buy_fee": "0", "sell_fee": "0", **benchmark},
        "tax": tax or {"mode": "none"},
    }


def deposit(when, amount, account="broker"):
    return {"date": when, "type": "deposit", "account": account, "amount": amount}


def trade(when, kind, asset, quantity, amount, fee="0", tax="0"):
    return {"date": when, "type": kind, "account": "broker", "asset_id": asset, "quantity": quantity, "amount": amount, "fee": fee, "tax": tax}
