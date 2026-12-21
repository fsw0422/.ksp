"""The Insight view's data, from an outlook result (macro_outlook.py). Needs only the standard library.

The view is one piece of HTML, insight_view.html. It is put into the comparison page as its Insight tab, or into
insight_page.html to stand alone, so both show the same thing.
"""

from pathlib import Path
import re

from finance_checks import InputError

from . import style

VIEW = Path(__file__).with_name("insight_view.html")
VIEW_PLACEHOLDER = "__INSIGHT_VIEW__"
SCORES = ("scenario_score", "price_points", "score")
# A new point starts after a semicolon, or after a full stop that ends a word or a figure and comes before a capital or a
# figure, so "St. Louis" stays whole. Nothing in round brackets is split.
NEW_POINT = re.compile(r"(\([^()]*\))|;\s+|(?:(?<=[a-z]{3})|(?<=[\d%)]))\.\s+(?=[A-Z\d$€])")


def is_outlook(result):
    horizons = result.get("horizons") if isinstance(result, dict) else None
    return isinstance(horizons, list) and bool(horizons) and all(isinstance(horizon, dict) and "ranking" in horizon for horizon in horizons)


def bullets(value):
    """A fact's value as short points, each starting with a capital."""
    points = NEW_POINT.sub(lambda found: found.group(1) or "\n", value).split("\n")
    return [point[:1].upper() + point[1:] for point in (point.strip().rstrip(".") for point in points) if point]


def insight_data(result):
    """What the view shows: the result as it is, with scores as numbers, the facts by group, and the bars' two colors."""
    if not is_outlook(result):
        raise InputError("Expected an outlook result of macro_outlook.py")
    groups = {}
    for fact in result["facts"]:
        topics = groups.setdefault(fact["group"], {})  # facts of one name are one topic, each part with its own date and source
        topics.setdefault(fact["label"], []).append({**fact, "bullets": bullets(fact["value"])})
    return {
        "title": "Insight", "as_of": result["as_of"], "investor": result["investor"], "points": result["points"],
        "scenarios": result["scenarios"], "assets": result["assets"],
        "horizons": [{**horizon, "ranking": [{**row, **{key: float(row[key]) for key in SCORES}} for row in horizon["ranking"]]}
                     for horizon in result["horizons"]],
        "events": [event for event in result["events"] if not event["proposed"]], "alarms": result.get("alarms") or [], "moves": result.get("moves") or {"applied": [], "refused": None},
        "fact_groups": [{"label": group, "topics": [{"label": topic, "facts": facts} for topic, facts in topics.items()]} for group, topics in groups.items()],
        "notes": result["notes"], "review": result["review"], "changes": {"reviewed": [], **result["changes"]}, "schedule": result.get("schedule"),
        "valuation": result.get("valuation"), "colors": {"up": style.HUES["aqua"], "down": style.HUES["red"]},
    }


def with_view(template):
    """A page template with the Insight view in its place."""
    return template.replace(VIEW_PLACEHOLDER, VIEW.read_text(encoding="utf-8"))
