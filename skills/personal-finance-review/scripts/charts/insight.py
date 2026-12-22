"""The Insight view's data, from an outlook result (macro_outlook.py). Needs only the standard library.

The view is one piece of HTML, insight_view.html. It is put into the comparison page as its Insight tab, or into
insight_page.html to stand alone, so both show the same thing.
"""

import json
from pathlib import Path
import re

from finance_checks import InputError

from . import style

VIEW = Path(__file__).with_name("insight_view.html")
GRAPHS = Path(__file__).with_name("insight_graphs.html")  # the small graphs and pies beside the facts
VIEW_PLACEHOLDER = "__INSIGHT_VIEW__"
WORLD_MAP = Path(__file__).with_name("world_map.json")  # made by build_world_map.py
BACKGROUND = Path(__file__).parent.parent / "history/background.json"  # lasting words under a graph, by its name
AREA_LABELS = {"world": "Worldwide", "eu": "EU", "us": "US"}
HOME_AREAS = {"USD": "us"}  # the area that shows first, by the investor's currency; the EU for any other
GRAPH_HUES = ("blue", "orange", "aqua", "yellow")  # the first series is always blue
PICK_HUES = style.ANY_NEIGHBOURS + ("black", "brown", "violet", "orange", "magenta")  # picked lines may cross, so the hues easiest to tell apart come first; the 11th to 20th line repeat them, dashed
# One color for each word or level of the valuation card, on its tag and its graph's line, and for the ranking's price tags: dear is yellow, then red; cheap is aqua, then green.
TONES = {"strongly overvalued": "red", "overvalued": "yellow", "fairly valued": "other", "undervalued": "aqua", "strongly undervalued": "green",
         "high": "red", "raised": "yellow", "normal": "other",
         "very expensive": "red", "expensive": "yellow", "cheap": "aqua", "very cheap": "green"}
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


def words(fact):
    """A fact's points. What its graph shows is said in words only when the graph is missing or older than the fact."""
    said = [fact["value"]] if fact.get("on_graph") else [fact.get("graphed", ""), fact["value"]]
    return [point for value in said for point in bullets(value)]


def by_area(facts, currency):
    """The facts by area and group: worldwide first, then the investor's own area, then the others. An area with no fact is left out."""
    areas = {"world": {}, HOME_AREAS.get(currency, "eu"): {}, **{area: {} for area in AREA_LABELS}}
    for fact in facts:
        topics = areas[fact.get("area") or "world"].setdefault(fact["group"], {})
        topics.setdefault(fact["label"], []).append({**fact, "bullets": words(fact)})  # facts of one name are one topic, each part with its own date and source
    return [{"id": area, "label": AREA_LABELS[area], "groups": [{"label": group, "topics": [{"label": topic, "facts": parts} for topic, parts in topics.items()]}
                                                                for group, topics in groups.items()]} for area, groups in areas.items() if groups]


def insight_data(result):
    """What the view shows: the result as it is, with scores as numbers, the facts by area and group, and the bars' two colors."""
    if not is_outlook(result):
        raise InputError("Expected an outlook result of macro_outlook.py")
    areas = by_area(result["facts"], result["investor"]["currency"])
    return {
        "title": "Insight", "as_of": result["as_of"], "investor": result["investor"], "points": result["points"],
        "scenarios": result["scenarios"], "assets": result["assets"],
        "horizons": [{**horizon, "ranking": [{**row, **{key: float(row[key]) for key in SCORES}} for row in horizon["ranking"]]}
                     for horizon in result["horizons"]],
        "events": [event for event in result["events"] if not event["proposed"]], "alarms": result.get("alarms") or [], "moves": result.get("moves") or {"applied": [], "refused": None},
        "fact_areas": areas, "map": json.loads(WORLD_MAP.read_text(encoding="utf-8")) if any(area["id"] != "world" for area in areas) else None,
        "notes": result["notes"], "review": result["review"], "changes": {"reviewed": [], **result["changes"]}, "schedule": result.get("schedule"),
        "valuation": result.get("valuation"), "graphs": result.get("graphs") or {}, "backgrounds": json.loads(BACKGROUND.read_text(encoding="utf-8"))["graphs"], "line_graphs": result.get("line_graphs") or {}, "colors": {"up": style.HUES["aqua"], "down": style.HUES["red"]},
        "graph_colors": [style.HUES[hue] for hue in GRAPH_HUES], "pick_colors": [style.HUES[hue] for hue in PICK_HUES],
        "tones": {word: style.HUES[hue] for word, hue in TONES.items()},
    }


def with_view(template):
    """A page template with the Insight view in its place."""
    return template.replace(VIEW_PLACEHOLDER, GRAPHS.read_text(encoding="utf-8") + VIEW.read_text(encoding="utf-8"))
