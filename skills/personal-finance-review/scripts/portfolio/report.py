"""Turn model results into JSON-ready values, with money rounded to cents."""

from decimal import Decimal

from .common import money

TRADE_MONEY = {"cash", "fee", "realized_gain", "taxable_gain", "tax"}


def serialize_view(view):
    out = {"basis": view["basis"]}
    for key in ("actual_value", "benchmark_value", "difference"):
        out[key] = money(view[key])
    for key in ("actual_annual_return", "benchmark_annual_return"):
        out[key] = None if view[key] is None else round(view[key], 6)
    return out


def plain(value):
    return str(value) if isinstance(value, Decimal) else value


def serialize_benchmark(result):
    out = {}
    for key, value in result.items():
        if key == "trades":
            out[key] = [{k: (money(v) if k in TRADE_MONEY and isinstance(v, Decimal) else plain(v)) for k, v in trade.items()} for trade in value]
        elif key == "vorabpauschale":
            out[key] = [{k: (money(v) if k in {"vorabpauschale", "tax"} else plain(v)) for k, v in item.items()} for item in value]
        elif key in {"shares", "valuation_price", "identity_difference"}:
            out[key] = str(value)
        elif isinstance(value, Decimal):
            out[key] = money(value)
        else:
            out[key] = value
    return out


def serialize_realized(value):
    return {asset: {"gains": money(bucket["gains"]), "losses": money(bucket["losses"]),
                    "net": money(bucket["gains"] + bucket["losses"]), "sales": bucket["sales"]}
            for asset, bucket in sorted(value.items())}


def serialize_held(accounts):
    """What each account holds, with money rounded at every level. None, for a split that is not known, stays None."""
    if accounts is None:
        return None
    return [{**account, "value": money(account["value"]), "kinds": [
        {**kind, "value": money(kind["value"]), "items": [{**item, "value": money(item["value"])} for item in kind["items"]]}
        for kind in account["kinds"]]} for account in accounts]


ACTUAL_FIELDS = {
    "holdings": lambda value: [{k: (str(v) if k in {"quantity", "price"} else money(v) if isinstance(v, Decimal) else v) for k, v in holding.items()} for holding in value],
    "declared_closing_cash": lambda value: [{k: (money(v) if isinstance(v, Decimal) else v) for k, v in row.items()} for row in value],
    "negative_cash_days": lambda value: value,
    "cash_by_account": lambda value: {account: money(amount) for account, amount in value.items()},
    "minimum_cash_by_account": lambda value: {account: money(amount) for account, amount in value.items()},
    "realized_by_asset": serialize_realized,
    "realized_lumps": lambda value: [{**lump, "amount": money(lump["amount"])} for lump in value],
    "outside": lambda value: {"items": value["items"], "net_paid": money(value["net_paid"])},
    "identity_difference": str,
    "held_by_account": serialize_held,
}


def serialize_actual(result):
    out = {}
    for key, value in result.items():
        if key in ACTUAL_FIELDS:
            out[key] = ACTUAL_FIELDS[key](value)
        elif isinstance(value, Decimal):
            out[key] = money(value)
        else:
            out[key] = value
    return out
