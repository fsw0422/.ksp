"""Compare an outlook with the one before it: which lines were crossed, which price labels flipped, which ranks moved.

Odds, words, price weights, price bounds and each line's agreed move are judgment. A check must not let them drift,
so they may differ from the outlook before only when the input names a review of the same day, with its reasons.
A crossed line with an agreed move shifts the odds by rule, which is no drift: the reviewed odds stay as they are.
"""

from decimal import Decimal, InvalidOperation

from .lines import move_text, watched
from .reading import PRICE_BOUNDS, InputError

BIG_MOVE, TOP = 3, 3  # a kind that moves this many ranks, or a change in the top three, is a big change


def judgment(result):
    """What only a review may change, as one flat list of key: (what, value, shown). Key and value use ids, so a new
    label is no change; what and shown use labels, for the page. Example: {"10 years: odds of bust": ("10 years:
    odds of Bust, then rebuild", 30, 30), "gold: expensive above": ("Gold: expensive above", "2625", "2625")}."""
    scenario = {item["id"]: item["label"] for item in result["scenarios"]}
    asset = {item["id"]: item["label"] for item in result["assets"]}
    found = {"scenarios": ("Scenarios", ", ".join(scenario), ", ".join(scenario.values())),
             "kinds of assets": ("Kinds of assets", ", ".join(asset), ", ".join(asset.values()))}
    for horizon in result["horizons"]:
        years = f"{horizon['years']} years"
        found[f"{years}: price weight"] = (f"{years}: weight of today's price", horizon["price_weight"], horizon["price_weight"])
        for one, share in horizon.get("base_odds", horizon["odds"]).items():  # the reviewed odds, before any agreed move
            found[f"{years}: odds of {one}"] = (f"{years}: odds of {scenario.get(one, one)}", share, f"{share}%")
        for kind, words in horizon["words"].items():
            for one, word in words.items():
                found[f"{years}: {kind} in {one}"] = (f"{years}: {asset.get(kind, kind)} in {scenario.get(one, one)}", word, word)
    for item in result["assets"]:
        for key in (key for bounds in PRICE_BOUNDS for key in bounds if item.get("price") and key in item["price"]):
            found[f"{item['id']}: {key.replace('_', ' ')}"] = (f"{item['label']}: {key.replace('_', ' ')}", item["price"][key], item["price"][key])
    return found


def agreed_moves(result, previous):
    """The agreed moves of the lines watched in both outlooks, as judgment() lists things. A line that joins or leaves
    the watched list does so by line_rules(), with the user's agreement or in a review."""
    both = {item["id"] for item in watched(result["events"])} & {item["id"] for item in watched(previous.get("events") or [])}
    names = {item["id"]: item["label"] for item in result["scenarios"]}

    def text(events):
        return {f"line {item['id']}: agreed move": (f"Agreed move of “{item['label']}”",
                                                     move_text(item["move"], {}) if item.get("move") else "none",
                                                     move_text(item["move"], names) if item.get("move") else "none")
                for item in events if item["id"] in both}
    return text(result["events"]), text(previous.get("events") or [])


def comparable(value):
    """29.1 and 29.10 are the same bound."""
    try:
        return Decimal(str(value))
    except InvalidOperation:
        return value


def changed_keys(now, before):
    value = lambda found, key: comparable(found[key][1]) if key in found else None
    return [key for key in sorted(set(now) | set(before)) if value(now, key) != value(before, key)]


def differences(now, before):
    return [f"{key}: {before[key][1] if key in before else 'not there'} -> {now[key][1] if key in now else 'removed'}" for key in changed_keys(now, before)]


def in_words(now, before):
    """What differences() lists, with labels, for the page: [{"what": ..., "from": ..., "to": ...}]."""
    return [{"what": (now.get(key) or before[key])[0], "from": before[key][2] if key in before else "not there",
             "to": now[key][2] if key in now else "removed"} for key in changed_keys(now, before)]


def event_changes(result, previous):
    """The watched lines that were crossed, or are no longer crossed, since the outlook before."""
    before = {item["id"]: item["happened"] for item in watched(previous.get("events") or [])}
    applied = {item["id"]: item["text"] for item in result["moves"]["applied"]}
    return [{"id": item["id"], "label": item["label"], "moves": item["moves"], "happened": item["happened"],
             "agreed_move": move_text(item["move"], {scenario["id"]: scenario["label"] for scenario in result["scenarios"]}) if item["move"] else None,
             "applied": item["id"] in applied}
            for item in watched(result["events"]) if item["happened"] != before.get(item["id"], False)]


def line_rules(result, previous, reviewed):
    """A line comes and goes in the open: watched only once the user agreed, and retired with a day and a reason, never deleted."""
    before = {item["id"]: item for item in previous.get("events") or []}
    now = {item["id"]: item for item in result["events"]}
    gone = sorted(found for found, item in before.items() if found not in now and not item.get("proposed"))
    if gone:
        raise InputError(f"A line is retired with a day and a reason, not deleted: {', '.join(gone)}")
    for found, item in now.items():
        was = before.get(found)
        if not item["proposed"] and not item["retired"] and (was is None or was.get("proposed")) and not item["approved_on"]:
            raise InputError(f"events: {found} is new on the watched list. Add it as proposed, and give approved_on once the user agreed to it")
        if item["retired"] and was and not was.get("retired") and was["happened"] and was.get("move") and not reviewed:
            raise InputError(f"events: {found} is crossed and its agreed move is in the odds, so retire it in a review dated {result['as_of']}")


def since(result, previous):
    """Each crossed line gets the day of the first check that found it crossed."""
    before = {item["id"]: item for item in watched((previous or {}).get("events") or []) if item["happened"]}
    for item in result["events"]:
        item["since"] = (before[item["id"]].get("since") or previous["as_of"] if item["id"] in before else result["as_of"]) if item["happened"] else None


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
    since(result, previous)
    alarms = [{"id": item["id"], "label": item["label"]} for item in result.get("alarms") or [] if item["fired"]]
    if previous is None:
        return {"status": "first", "alarms": alarms}
    horizons = previous.get("horizons") if isinstance(previous, dict) else None
    if not isinstance(horizons, list) or "as_of" not in previous or not all("ranking" in horizon for horizon in horizons):
        raise InputError("The outlook before must be a result of this script, not its input")
    if previous["as_of"] > result["as_of"]:
        raise InputError(f"The outlook before is of {previous['as_of']}, after this one's {result['as_of']}")
    reviewed = result["review"]["date"] == result["as_of"]
    line_rules(result, previous, reviewed)
    pairs = [(judgment(result), judgment(previous)), agreed_moves(result, previous)]
    judged = [text for pair in pairs for text in differences(*pair)]
    if judged and not reviewed:
        raise InputError(f"Odds, words, price weights, price bounds and agreed moves change only in a review. Changed since {previous['as_of']}: "
                         f"{'; '.join(judged[:5])}{' and more' if len(judged) > 5 else ''}. "
                         f"Put them back, or give a review dated {result['as_of']} with its reasons.")
    events, labels, moves = event_changes(result, previous), label_changes(result, previous), rank_moves(result, previous)
    why = [f"{event['label']}: {'crossed' if event['happened'] else 'no longer crossed'}, and it has no agreed move" for event in events if not event["agreed_move"]]
    why += [result["moves"]["refused"]] if result["moves"]["refused"] else []
    if result["review"].get("next_due") and result["review"]["next_due"] <= result["as_of"]:
        why.append(f"The odds were last reviewed on {result['review']['date']}, and a review was due by {result['review']['next_due']}")
    due = bool(why) and not reviewed
    big = top_changed(result, previous) or any(abs(move["from"] - move["to"]) >= BIG_MOVE for move in moves)
    status = "review_due" if due else "big_change" if big else "changed" if events or labels or moves or judged else "unchanged"
    return {"status": status, "previous_as_of": previous["as_of"], "review_due": due, "review_reasons": why if due else [], "big_change": big,
            "events": events, "price_labels": labels, "rank_moves": moves, "judgment": judged,
            "reviewed": [item for pair in pairs for item in in_words(*pair)], "alarms": alarms}
