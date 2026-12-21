"""The Insight view's data, from an outlook result (macro_outlook.py). Needs only the standard library.

The view is one piece of HTML, insight_view.html. It is put into the comparison page as its Insight tab, or into
insight_page.html to stand alone, so both show the same thing.
"""

from pathlib import Path

from finance_checks import InputError

from . import style

VIEW = Path(__file__).with_name("insight_view.html")
VIEW_PLACEHOLDER = "__INSIGHT_VIEW__"
SCORES = ("scenario_score", "price_points", "score")


def is_outlook(result):
    horizons = result.get("horizons") if isinstance(result, dict) else None
    return isinstance(horizons, list) and bool(horizons) and all(isinstance(horizon, dict) and "ranking" in horizon for horizon in horizons)


def insight_data(result):
    """What the view shows: the result as it is, with scores as numbers, the facts by group, and the bars' two colors."""
    if not is_outlook(result):
        raise InputError("Expected an outlook result of macro_outlook.py")
    groups = {}
    for fact in result["facts"]:
        groups.setdefault(fact["group"], []).append(fact)
    return {
        "title": "Insight", "as_of": result["as_of"], "investor": result["investor"], "points": result["points"],
        "scenarios": result["scenarios"], "assets": result["assets"],
        "horizons": [{**horizon, "ranking": [{**row, **{key: float(row[key]) for key in SCORES}} for row in horizon["ranking"]]}
                     for horizon in result["horizons"]],
        "events": [event for event in result["events"] if not event["proposed"]], "alarms": result.get("alarms") or [], "moves": result.get("moves") or {"applied": [], "refused": None},
        "fact_groups": [{"label": label, "facts": facts} for label, facts in groups.items()],
        "notes": result["notes"], "review": result["review"], "changes": {"reviewed": [], **result["changes"]}, "schedule": result.get("schedule"),
        "valuation": result.get("valuation"), "colors": {"up": style.HUES["aqua"], "down": style.HUES["red"]},
    }


def with_view(template):
    """A page template with the Insight view in its place."""
    return template.replace(VIEW_PLACEHOLDER, VIEW.read_text(encoding="utf-8"))
