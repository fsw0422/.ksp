"""The lines the check watches, and what a crossed one does to the odds.

A line is watched once the user agreed to it: a proposed one waits, and a retired one is kept only as a record. A
crossed line with an agreed move shifts the odds by that move, by rule, for as long as it stays crossed. The reviewed
odds stay in the input as they are, so the move comes off again when the line is no longer crossed.
"""

from .reading import ODDS_STEP


def watched(events):
    return [event for event in events if not event.get("proposed") and not event.get("retired")]


def move_text(move, names):
    """Such as "Inflation +5, Boom -5"."""
    return ", ".join(f"{names.get(scenario, scenario)} {points:+d}" for scenario, points in move.items())


def odds_with_moves(horizons, events, names):
    """Each horizon's odds with the agreed move of every crossed line added, the lines that were applied, and why
    none was when a scenario would fall below the smallest share. Then the reviewed odds stand, and a review is due."""
    crossed = [event for event in watched(events) if event["happened"] and event.get("move")]
    moved = {horizon["years"]: {scenario: share + sum(event["move"].get(scenario, 0) for event in crossed)
                                for scenario, share in horizon["odds"].items()} for horizon in horizons}
    short = sorted({names.get(scenario, scenario) for odds in moved.values() for scenario, share in odds.items() if share < ODDS_STEP})
    if short:
        return ({horizon["years"]: horizon["odds"] for horizon in horizons}, [],
                f"The agreed moves of the crossed lines would put {', '.join(short)} below {ODDS_STEP}%, so none was applied")
    return moved, [{"id": event["id"], "label": event["label"], "move": event["move"], "text": move_text(event["move"], names)} for event in crossed], None
