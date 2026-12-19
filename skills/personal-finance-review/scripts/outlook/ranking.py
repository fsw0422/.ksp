"""Rank the kinds of assets of one horizon.

A kind's score is the sum over the scenarios of odds x the word's points, divided by 100, plus the horizon's price
weight x today's price label (very cheap +2, cheap +1, fair 0, expensive -1, very expensive -2). Each kind is also
ranked with every scenario in turn twice as likely, which shows how much its place hangs on the odds.
"""

from decimal import Decimal
from fractions import Fraction

from .reading import CENT, WORDS

PRICE_POINTS = {"very cheap": 2, "cheap": 1, "fair": 0, "expensive": -1, "very expensive": -2}
STEADY_WITHIN = 2  # a kind is steady when its best and worst rank are at most this far apart


def scenario_score(odds, words):
    return sum(Fraction(odds[scenario]) * WORDS[word] for scenario, word in words.items()) / 100


def ranks(scores):
    """Rank 1 is the highest score. Equal scores share a rank, and the ranks after them are skipped: 1, 2, 2, 4."""
    return {asset: 1 + sum(other > score for other in scores.values()) for asset, score in scores.items()}


def twice_as_likely(odds, scenario):
    """The odds with one scenario twice as likely, at most 100, and the others scaled down to fit."""
    more = min(2 * odds[scenario], 100)
    scale = Fraction(100 - more, 100 - odds[scenario])
    return {name: Fraction(more) if name == scenario else share * scale for name, share in odds.items()}


def hundredths(number):
    return str((Decimal(number.numerator) / Decimal(number.denominator)).quantize(CENT))


def rank(horizon, assets):
    """The kinds of one horizon, best first; kinds with equal scores keep the input's order."""
    weight = Fraction(horizon["price_weight"])
    price_labels = {asset["id"]: (asset["price"] or {}).get("label", "fair") for asset in assets}
    price_points = {asset: weight * PRICE_POINTS[label] for asset, label in price_labels.items()}

    def scores(odds):
        return {asset: scenario_score(odds, words) + price_points[asset] for asset, words in horizon["words"].items()}

    found = scores(horizon["odds"])
    places = ranks(found)
    doubled = {scenario: ranks(scores(twice_as_likely(horizon["odds"], scenario))) for scenario in horizon["odds"]}
    rows = []
    for asset in assets:
        key = asset["id"]
        seen = [places[key], *(doubled[scenario][key] for scenario in doubled)]
        rows.append({
            "asset": key, "label": asset["label"], "rank": places[key], "scenario_score": hundredths(found[key] - price_points[key]),
            "price_label": price_labels[key], "price_points": hundredths(price_points[key]), "score": hundredths(found[key]),
            "rank_if_twice_as_likely": {scenario: doubled[scenario][key] for scenario in doubled},
            "rank_range": {"best": min(seen), "worst": max(seen)}, "steady": max(seen) - min(seen) <= STEADY_WITHIN,
        })
    return sorted(rows, key=lambda row: row["rank"])
