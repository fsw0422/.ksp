"""Read and check an outlook input: the scenarios, each horizon's odds and words, the price yardsticks,
the lines the check watches, and the facts with their sources. references/macro-outlook.md describes it."""

from datetime import date
from decimal import Decimal
import re

import finance_checks as checks

InputError = checks.InputError
WORDS = {"best": 2, "good": 1, "mixed": 0, "bad": -1, "worst": -2}
ODDS_STEP, CENT, MOST_PRICE_WEIGHT = 5, Decimal("0.01"), Decimal("0.5")
# The values where a price label changes, in rising order. For a price, higher is dearer; for a yield, higher is
# cheaper. The inner two are needed. The outer two, for "very cheap" and "very expensive", go in together or not at all.
PRICE_BOUNDS = (("very_cheap_below", "cheap_below", "expensive_above", "very_expensive_above"),
                ("very_expensive_below", "expensive_below", "cheap_above", "very_cheap_above"))
CHECKED = ("news", "number", "release")  # how a line is checked: by a search, by a daily figure, or on a figure's release day
SIDES = {"above": lambda value, level: value > level, "at_least": lambda value, level: value >= level,
         "below": lambda value, level: value < level, "at_most": lambda value, level: value <= level}
PERIOD = re.compile(r"\d{4}(-\d{2}(-\d{2})?|-Q[1-4])")  # a day, a month or a quarter: 2030-03-04, 2030-03, 2030-Q1
REVIEW_MONTHS = (1, 2, 3, 4, 6, 12)  # periods that fit a year, counted from January
AREAS = ("world", "us", "eu")  # where a fact belongs: everywhere, or an area of the page's map (charts/world_map.json)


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


def condition(raw, label):
    """One part of a line that a figure decides: the series, the level, and how many readings in a row must be beyond it.

    `recent` holds the newest readings, oldest first, as the watch script wrote them. Without enough of them the
    condition is not read yet, and never counts as met."""
    if not isinstance(raw, dict):
        raise InputError(f"{label}: expected an object")
    sides = [side for side in SIDES if raw.get(side) is not None]
    if len(sides) != 1:
        raise InputError(f"{label}: give exactly one of {', '.join(SIDES)}")
    level, times = checks.decimal(raw[sides[0]], f"{label}.{sides[0]}"), raw.get("times", 1)
    if type(times) is not int or times < 1:
        raise InputError(f"{label}.times: use a whole number from 1 up")
    recent = objects(raw.get("recent") or [], f"{label}.recent", 0)
    periods = [checks.required_text(row.get("date"), f"{label}.recent[{index}].date") for index, row in enumerate(recent)]
    if not all(PERIOD.fullmatch(period) for period in periods) or periods != sorted(set(periods)):
        raise InputError(f"{label}.recent: give each reading a day, month or quarter, such as 2030-03-04, 2030-03 or 2030-Q1, oldest first")
    values = [checks.decimal(row.get("value"), f"{label}.recent[{index}].value") for index, row in enumerate(recent)]
    beyond = [SIDES[sides[0]](value, level) for value in values]
    run = next((count for count, met in enumerate(reversed(beyond)) if not met), len(beyond))
    return {"series": checks.required_text(raw.get("series"), f"{label}.series"), "what": raw.get("what") or raw["series"], "side": sides[0],
            "level": str(level), "times": times, "unit": raw.get("unit") or "",
            "recent": [{"date": period, "value": str(value)} for period, value in zip(periods, values)],
            "source": web_source(raw.get("source"), f"{label}.source") if recent or raw.get("source") else None,
            "read": len(recent) >= times, "in_a_row": min(run, times), "met": run >= times}


def conditions(raw, label):
    return [condition(item, f"{label}[{index}]") for index, item in enumerate(objects(raw or [], label, 0))]


def agreed_move(raw, label, scenario_ids):
    """What a crossed line does to the odds, agreed before it happens: points for each scenario it names, adding up to zero."""
    if raw is None:
        return None
    if not isinstance(raw, dict) or not raw or not set(raw) <= set(scenario_ids):
        raise InputError(f"{label}: name scenarios from this list: {', '.join(scenario_ids)}")
    if any(type(points) is not int or not points or points % ODDS_STEP for points in raw.values()):
        raise InputError(f"{label}: use whole points in steps of {ODDS_STEP}, up or down, and leave out a scenario that does not move")
    if sum(raw.values()):
        raise InputError(f"{label}: the points must add up to zero, so that the odds still add up to 100; they add up to {sum(raw.values())}")
    return {scenario: raw[scenario] for scenario in scenario_ids if scenario in raw}


def event(raw, index, as_of, scenario_ids):
    """A line the check watches. A figure decides it where it has `checks`; a search does otherwise, and sets `happened`."""
    label = f"events[{index}]"
    checked = raw.get("checked", "news")
    if checked not in CHECKED:
        raise InputError(f"{label}.checked: use one of {', '.join(CHECKED)}")
    parts = conditions(raw.get("checks"), f"{label}.checks")
    if (checked == "news") == bool(parts):
        raise InputError(f"{label}: a line checked by a figure needs checks, and one checked by a search has none")
    by_hand = raw.get("happened", False) if parts else raw.get("happened")
    if type(by_hand) is not bool:
        raise InputError(f"{label}.happened: use true or false")
    if by_hand or raw.get("source"):
        source = web_source(raw.get("source"), f"{label}.source")  # a line that happened needs proof
    else:
        source = None
    if raw.get("proposed") is True and raw.get("retired") is not None:
        raise InputError(f"{label}: a line is proposed or retired, not both")
    retired = raw.get("retired")
    if retired is not None:
        if not isinstance(retired, dict):
            raise InputError(f"{label}.retired: give the day and the reason")
        retired = {"on": str(day(retired.get("on"), f"{label}.retired.on", as_of)), "reason": checks.required_text(retired.get("reason"), f"{label}.retired.reason")}
    return {"id": raw["id"], "label": checks.required_text(raw.get("label"), f"{label}.label"),
            "moves": checks.required_text(raw.get("moves"), f"{label}.moves"), "happened": by_hand or (bool(parts) and all(part["met"] for part in parts)),
            "checked_on": str(day(raw.get("checked_on"), f"{label}.checked_on", as_of)), "source": source, "note": raw.get("note") or "",
            "checked": checked, "checks": parts, "unread": any(not part["read"] for part in parts),
            "move": agreed_move(raw.get("move"), f"{label}.move", scenario_ids), "proposed": raw.get("proposed") is True, "retired": retired,
            "approved_on": str(day(raw["approved_on"], f"{label}.approved_on", as_of)) if raw.get("approved_on") else None}


def alarm(raw, index):
    """A market move that brings the weekly search forward. It never moves the odds."""
    label = f"alarms[{index}]"
    parts = conditions(raw.get("checks"), f"{label}.checks")
    if not parts:
        raise InputError(f"{label}: an alarm needs checks")
    return {"id": raw["id"], "label": checks.required_text(raw.get("label"), f"{label}.label"), "checks": parts,
            "unread": any(not part["read"] for part in parts), "fired": all(part["met"] for part in parts)}


def names(raw, label):
    if not isinstance(raw, list):
        raise InputError(f"{label}: use a list of names")
    return [checks.required_text(name, label) for name in raw]


def fact(raw, index, as_of):
    """A fact with its area, date and source. One with a `release` also says which release its figure is from, so a newer one shows.

    `graphed` holds the words that its graph or pie shows too, and `value` the rest, which may then be empty."""
    label = f"facts[{index}]"
    found = {"group": checks.required_text(raw.get("group"), f"{label}.group"), "label": checks.required_text(raw.get("label"), f"{label}.label"),
             "value": "" if raw.get("graphed") and not raw.get("value") else checks.required_text(raw.get("value"), f"{label}.value"), "as_of": str(day(raw.get("as_of"), f"{label}.as_of", as_of)),
             "source": web_source(raw.get("source"), f"{label}.source"), "stale": raw.get("stale") is True,
             "area": raw.get("area") or AREAS[0]}
    if raw.get("graphs"):
        found["graphs"] = names(raw["graphs"], f"{label}.graphs")
    if raw.get("graphed"):
        if not raw.get("graphs") and not raw.get("pie"):
            raise InputError(f"{label}.graphed: only for a fact with graphs or a pie")
        found["graphed"] = checks.required_text(raw["graphed"], f"{label}.graphed")
    if found["area"] not in AREAS:
        raise InputError(f"{label}.area: use one of {', '.join(AREAS)}")
    if raw.get("checked_on"):
        found["checked_on"] = str(day(raw["checked_on"], f"{label}.checked_on", as_of))
    if raw.get("release"):
        latest = raw.get("release_latest") or None
        found.update({"release": checks.required_text(raw["release"], f"{label}.release"), "release_taken": raw.get("release_taken") or None,
                      "release_latest": latest, "next_release": raw.get("next_release") or None,
                      "overdue": latest is not None and raw.get("release_taken") != latest})
    return found


def next_period_start(after, months):
    """The first day of the next calendar period of some months after a day, counted from January.

    With 3 months, that is the next 1 January, 1 April, 1 July or 1 October: after 21 December, 1 January."""
    month = ((after.month - 1) // months + 1) * months
    return date(after.year + month // 12, month % 12 + 1, 1)


def review(raw, as_of):
    """The last time the odds and words were set, and why. A change to them needs a review dated the outlook's day.

    `every_months` sets how often they are argued again in full, whatever happened: on the first day of each period of that many
    months, counted from January, such as each quarter's first day for 3. `next_due` is the first such day after the last review."""
    if not isinstance(raw, dict) or not isinstance(raw.get("reasons"), list) or not raw["reasons"]:
        raise InputError("review: give its date and at least one reason")
    found = {"date": str(day(raw.get("date"), "review.date", as_of)),
             "reasons": [checks.required_text(reason, f"review.reasons[{index}]") for index, reason in enumerate(raw["reasons"])]}
    if raw.get("every_months") is not None:
        if type(raw["every_months"]) is not int or raw["every_months"] not in REVIEW_MONTHS:
            raise InputError(f"review.every_months: use one of {', '.join(map(str, REVIEW_MONTHS))}, so the periods fit a year")
        found.update({"every_months": raw["every_months"], "next_due": str(next_period_start(date.fromisoformat(found["date"]), raw["every_months"]))})
    return found


def schedule(raw):
    """When a scheduled task checks the outlook, for the page to say when the next check comes. None without one."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise InputError("schedule: give weekdays_at, such as {\"weekdays_at\": \"08:00 German time\"}")
    return {"weekdays_at": checks.required_text(raw.get("weekdays_at"), "schedule.weekdays_at")}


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
    events, alarms = objects(model.get("events") or [], "events", 0), objects(model.get("alarms") or [], "alarms", 0)
    ids_of(events, "events")
    ids_of(alarms, "alarms")
    lines = [event(raw, index, as_of, scenario_ids) for index, raw in enumerate(events)]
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
        "events": lines,
        "alarms": [alarm(raw, index) for index, raw in enumerate(alarms)],
        "facts": [fact(raw, index, as_of) for index, raw in enumerate(objects(model.get("facts") or [], "facts", 0))],
        "notes": [checks.required_text(note, f"notes[{index}]") for index, note in enumerate(model.get("notes") or [])],
        "review": review(model.get("review"), as_of),
        "schedule": schedule(model.get("schedule")),
    }
