"""Read and check an outlook input: the scenarios, each horizon's odds and words, the price yardsticks,
the events that would trigger a review, and the facts with their sources. references/macro-outlook.md describes it."""

from datetime import date
from decimal import Decimal

import finance_checks as checks

InputError = checks.InputError
WORDS = {"best": 2, "good": 1, "mixed": 0, "bad": -1, "worst": -2}
ODDS_STEP, CENT, MOST_PRICE_WEIGHT = 5, Decimal("0.01"), Decimal("0.5")
# The values where a price label changes, in rising order. For a price, higher is dearer; for a yield, higher is
# cheaper. The inner two are needed. The outer two, for "very cheap" and "very expensive", go in together or not at all.
PRICE_BOUNDS = (("very_cheap_below", "cheap_below", "expensive_above", "very_expensive_above"),
                ("very_expensive_below", "expensive_below", "cheap_above", "very_cheap_above"))


def day(value, label, latest=None):
    text = checks.required_text(value, label)
    try:
        found = date.fromisoformat(text)
    except ValueError as exc:
        raise InputError(f"{label}: use a date such as 2026-12-19") from exc
    if latest and found > latest:
        raise InputError(f"{label}: {text} is after the outlook's date, {latest}")
    return found


def web_source(value, label):
    text = checks.required_text(value, label)
    if not text.startswith("https://"):
        raise InputError(f"{label}: use an https address")
    return text


def objects(items, label, least=1):
    if not isinstance(items, list) or len(items) < least or not all(isinstance(item, dict) for item in items):
        raise InputError(f"{label}: expected a list of at least {least} {'object' if least == 1 else 'objects'}")
    return items


def ids_of(items, label):
    ids = [checks.required_text(item.get("id"), f"{label}[{index}].id") for index, item in enumerate(items)]
    repeated = sorted({found for found in ids if ids.count(found) > 1})
    if repeated:
        raise InputError(f"{label}: id used more than once: {', '.join(repeated)}")
    return ids


def same_keys(found, expected, label):
    if not isinstance(found, dict) or set(found) != set(expected):
        raise InputError(f"{label}: expected exactly these keys: {', '.join(expected)}")


def price_label(value, bounds):
    """The label of the outermost bound that the value lies beyond, such as "very expensive"; "fair" between the inner two."""
    for key, bound in bounds:  # rising, so the outer "below" bound is tried first
        if key.endswith("_below") and value < bound:
            return key.removesuffix("_below").replace("_", " ")
    for key, bound in reversed(bounds):
        if key.endswith("_above") and value > bound:
            return key.removesuffix("_above").replace("_", " ")
    return "fair"


def from_valuation(raw, label, valuation):
    """A yardstick that names a model of the market valuation takes that model's value, day and source,
    so the ranking and the valuation card show one figure. Without a valuation it needs a value of its own."""
    model = checks.required_text(raw["from_valuation"], f"{label}.from_valuation")
    if valuation is None:
        if raw.get("value") is None:
            raise InputError(f"{label}: its value comes from the valuation's model {model}. Pass --valuation, or give value, as_of and source by hand")
        return raw, {}
    gauges = [gauge for group in valuation.get("groups") or [] for gauge in group.get("gauges") or []]
    found = next((gauge for gauge in gauges if gauge.get("id") == model), None)
    if found is None or found.get("value") is None:
        raise InputError(f"{label}.from_valuation: the valuation has no model {model} with a value. Rate the series again with this version")
    taken = {"from_valuation": model, "estimate": found.get("estimate") is True, "stale": found.get("stale") is True}
    return {**raw, "value": found["value"], "as_of": found.get("as_of"), "source": found.get("source")}, taken


def price(raw, label, as_of, valuation=None):
    """A price yardstick: one measure, its value today, and the values where its label changes."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise InputError(f"{label}: expected an object, or leave it out for a kind with no yardstick")
    raw, taken = from_valuation(raw, label, valuation) if raw.get("from_valuation") is not None else (raw, {})
    given = [keys for keys in PRICE_BOUNDS if any(key in raw for key in keys)]
    if len(given) != 1 or not all(key in raw for key in given[0][1:3]) or (given[0][0] in raw) != (given[0][3] in raw):
        raise InputError(f"{label}: give cheap_below and expensive_above for a price, or expensive_below and cheap_above for a yield; "
                         "the two outer bounds, such as very_expensive_above, go in together or not at all")
    bounds = [(key, checks.decimal(raw[key], f"{label}.{key}")) for key in given[0] if key in raw]
    for (low_key, low), (high_key, high) in zip(bounds, bounds[1:]):
        if low >= high:
            raise InputError(f"{label}: {low_key} must be below {high_key}")
    value = checks.decimal(raw.get("value"), f"{label}.value")
    found = {"measure": checks.required_text(raw.get("measure"), f"{label}.measure"), "value": str(value), "unit": raw.get("unit") or "",
             **{key: str(bound) for key, bound in bounds}, "as_of": str(day(raw.get("as_of"), f"{label}.as_of", as_of)),
             "source": web_source(raw.get("source"), f"{label}.source"), "label": price_label(value, bounds), **taken}
    if raw.get("normal") is not None:
        found["normal"] = str(checks.decimal(raw["normal"], f"{label}.normal"))
    return found


def odds_of(raw, scenario_ids, label):
    same_keys(raw, scenario_ids, label)
    for scenario, share in raw.items():
        if type(share) is not int or share < ODDS_STEP or share % ODDS_STEP:
            raise InputError(f"{label}.{scenario}: use whole percent in steps of {ODDS_STEP}, from {ODDS_STEP} up")
    if sum(raw.values()) != 100:
        raise InputError(f"{label}: the odds add up to {sum(raw.values())}, not 100")
    return {scenario: raw[scenario] for scenario in scenario_ids}


def words_of(raw, asset_ids, scenario_ids, label):
    same_keys(raw, asset_ids, label)
    for asset in asset_ids:
        same_keys(raw[asset], scenario_ids, f"{label}.{asset}")
        for scenario, word in raw[asset].items():
            if word not in WORDS:
                raise InputError(f"{label}.{asset}.{scenario}: use one of {', '.join(WORDS)}")
    return {asset: {scenario: raw[asset][scenario] for scenario in scenario_ids} for asset in asset_ids}


def horizon(raw, index, asset_ids, scenario_ids):
    label = f"horizons[{index}]"
    if type(raw.get("years")) is not int or raw["years"] < 1:
        raise InputError(f"{label}.years: use a whole number of years")
    weight = checks.decimal(raw.get("price_weight"), f"{label}.price_weight")
    if not 0 <= weight <= MOST_PRICE_WEIGHT or weight != weight.quantize(CENT):
        raise InputError(f"{label}.price_weight: use hundredths from 0 to {MOST_PRICE_WEIGHT}")
    return {"years": raw["years"], "price_weight": str(weight.quantize(CENT)), "odds": odds_of(raw.get("odds"), scenario_ids, f"{label}.odds"),
            "words": words_of(raw.get("words"), asset_ids, scenario_ids, f"{label}.words")}


def event(raw, index, as_of):
    label = f"events[{index}]"
    if type(raw.get("happened")) is not bool:
        raise InputError(f"{label}.happened: use true or false")
    if raw["happened"] or raw.get("source"):
        source = web_source(raw.get("source"), f"{label}.source")  # an event that happened needs proof
    else:
        source = None
    return {"id": raw["id"], "label": checks.required_text(raw.get("label"), f"{label}.label"),
            "moves": checks.required_text(raw.get("moves"), f"{label}.moves"), "happened": raw["happened"],
            "checked_on": str(day(raw.get("checked_on"), f"{label}.checked_on", as_of)), "source": source, "note": raw.get("note") or ""}


def fact(raw, index, as_of):
    label = f"facts[{index}]"
    return {"group": checks.required_text(raw.get("group"), f"{label}.group"), "label": checks.required_text(raw.get("label"), f"{label}.label"),
            "value": checks.required_text(raw.get("value"), f"{label}.value"), "as_of": str(day(raw.get("as_of"), f"{label}.as_of", as_of)),
            "source": web_source(raw.get("source"), f"{label}.source"), "stale": raw.get("stale") is True}


def review(raw, as_of):
    """The last time the odds and words were set, and why. A change to them needs a review dated the outlook's day."""
    if not isinstance(raw, dict) or not isinstance(raw.get("reasons"), list) or not raw["reasons"]:
        raise InputError("review: give its date and at least one reason")
    return {"date": str(day(raw.get("date"), "review.date", as_of)),
            "reasons": [checks.required_text(reason, f"review.reasons[{index}]") for index, reason in enumerate(raw["reasons"])]}


def read(model, valuation=None):
    if not isinstance(model, dict):
        raise InputError("Input must be a JSON object")
    as_of = day(model.get("as_of"), "as_of")
    investor = model.get("investor") if isinstance(model.get("investor"), dict) else {}
    scenarios, assets = objects(model.get("scenarios"), "scenarios", 2), objects(model.get("assets"), "assets", 2)
    scenario_ids, asset_ids = ids_of(scenarios, "scenarios"), ids_of(assets, "assets")
    horizons = [horizon(raw, index, asset_ids, scenario_ids) for index, raw in enumerate(objects(model.get("horizons"), "horizons"))]
    if len({found["years"] for found in horizons}) != len(horizons):
        raise InputError("horizons: each number of years may appear once")
    events = objects(model.get("events") or [], "events", 0)
    ids_of(events, "events")
    return {
        "as_of": str(as_of),
        "investor": {"currency": checks.required_text(investor.get("currency"), "investor.currency"),
                     "home": checks.required_text(investor.get("home"), "investor.home")},
        "scenarios": [{"id": raw["id"], "label": checks.required_text(raw.get("label"), f"scenarios[{index}].label"),
                       "summary": checks.required_text(raw.get("summary"), f"scenarios[{index}].summary"),
                       "home_currency": raw.get("home_currency") or "", "example": raw.get("example") or ""}
                      for index, raw in enumerate(scenarios)],
        "assets": [{"id": raw["id"], "label": checks.required_text(raw.get("label"), f"assets[{index}].label"), "note": raw.get("note") or "",
                    "price": price(raw.get("price"), f"assets[{index}].price", as_of, valuation)} for index, raw in enumerate(assets)],
        "horizons": horizons,
        "events": [event(raw, index, as_of) for index, raw in enumerate(events)],
        "facts": [fact(raw, index, as_of) for index, raw in enumerate(objects(model.get("facts") or [], "facts", 0))],
        "notes": [checks.required_text(note, f"notes[{index}]") for index, note in enumerate(model.get("notes") or [])],
        "review": review(model.get("review"), as_of),
    }
