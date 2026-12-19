"""Compare an outlook with the one before it: which events happened, which price labels flipped, which ranks moved.

Odds, words, price weights and price bounds are judgment. A weekly check must not let them drift, so they may differ
from the outlook before only when the input names a review of the same day, with its reasons.
"""

from decimal import Decimal, InvalidOperation

from .reading import PRICE_BOUNDS, InputError

BIG_MOVE, TOP = 3, 3  # a kind that moves this many ranks, or a change in the top three, is a big change


def judgment(result):
    """What only a review may change, as one flat list: {"10 years: odds of bust": 30, "gold: expensive above": "2625", ...}."""
    found = {"scenarios": ", ".join(item["id"] for item in result["scenarios"]),
             "kinds of assets": ", ".join(item["id"] for item in result["assets"])}
    for horizon in result["horizons"]:
        years = f"{horizon['years']} years"
        found[f"{years}: price weight"] = horizon["price_weight"]
        for scenario, share in horizon["odds"].items():
            found[f"{years}: odds of {scenario}"] = share
        for asset, words in horizon["words"].items():
            for scenario, word in words.items():
                found[f"{years}: {asset} in {scenario}"] = word
    for asset in result["assets"]:
        for key in (key for bounds in PRICE_BOUNDS for key in bounds if asset.get("price") and key in asset["price"]):
            found[f"{asset['id']}: {key.replace('_', ' ')}"] = asset["price"][key]
    return found


def comparable(value):
    """29.1 and 29.10 are the same bound."""
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return value


def differences(now, before):
    return [f"{key}: {before.get(key, 'not there')} -> {now.get(key, 'removed')}" for key in sorted(set(now) | set(before))
            if comparable(now.get(key)) != comparable(before.get(key))]


def event_changes(result, previous):
    before = {item["id"]: item["happened"] for item in previous.get("events") or []}
    return [{"id": item["id"], "label": item["label"], "moves": item["moves"], "happened": item["happened"]}
            for item in result["events"] if item["happened"] != before.get(item["id"], False)]


def label_changes(result, previous):
    before = {item["id"]: (item.get("price") or {}).get("label", "fair") for item in previous["assets"]}
    now = {item["id"]: (item["label"], (item["price"] or {}).get("label", "fair")) for item in result["assets"]}
    return [{"asset": asset, "label": label, "from": before[asset], "to": price_label}
            for asset, (label, price_label) in now.items() if asset in before and price_label != before[asset]]


def rank_moves(result, previous):
    before = {horizon["years"]: {row["asset"]: row["rank"] for row in horizon["ranking"]} for horizon in previous["horizons"]}
    return [{"years": horizon["years"], "asset": row["asset"], "label": row["label"], "from": before[horizon["years"]][row["asset"]], "to": row["rank"]}
            for horizon in result["horizons"] for row in horizon["ranking"]
            if before.get(horizon["years"], {}).get(row["asset"], row["rank"]) != row["rank"]]


def top_changed(result, previous):
    def top(horizon):
        return {row["asset"] for row in horizon["ranking"] if row["rank"] <= TOP}

    before = {horizon["years"]: top(horizon) for horizon in previous["horizons"]}
    return any(horizon["years"] in before and top(horizon) != before[horizon["years"]] for horizon in result["horizons"])


def compare(result, previous):
    """What changed since the outlook before, and whether a review is due. Without one before, this is the first."""
    if previous is None:
        return {"status": "first"}
    horizons = previous.get("horizons") if isinstance(previous, dict) else None
    if not isinstance(horizons, list) or "as_of" not in previous or not all("ranking" in horizon for horizon in horizons):
        raise InputError("The outlook before must be a result of this script, not its input")
    if previous["as_of"] > result["as_of"]:
        raise InputError(f"The outlook before is of {previous['as_of']}, after this one's {result['as_of']}")
    reviewed = result["review"]["date"] == result["as_of"]
    judged = differences(judgment(result), judgment(previous))
    if judged and not reviewed:
        raise InputError(f"Odds, words, price weights and price bounds change only in a review. Changed since {previous['as_of']}: "
                         f"{'; '.join(judged[:5])}{' and more' if len(judged) > 5 else ''}. "
                         f"Put them back, or give a review dated {result['as_of']} with its reasons.")
    events, labels, moves = event_changes(result, previous), label_changes(result, previous), rank_moves(result, previous)
    due = bool(events) and not reviewed
    big = top_changed(result, previous) or any(abs(move["from"] - move["to"]) >= BIG_MOVE for move in moves)
    status = "review_due" if due else "big_change" if big else "changed" if events or labels or moves or judged else "unchanged"
    return {"status": status, "previous_as_of": previous["as_of"], "review_due": due, "big_change": big, "events": events,
            "price_labels": labels, "rank_moves": moves, "judgment": judged}
