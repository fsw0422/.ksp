"""The graph of a watched line or an alarm: how its figure moved over the years, with the level it must cross.

A check's figure has a graph when fact_history.py fetches one under the same name. A line that a search decides may
name one itself. Lines about one figure share one graph, which holds all their levels."""

from .lines import watched
from .reading import SIDES, InputError

WORDS = {"above": "above", "at_least": "at or above", "below": "below", "at_most": "at or below"}
# The check reads this figure from another source than its graph, so the check's own newest day is drawn beside it.
OWN_READINGS = {"france_spread": ("Monthly average, ECB", "Newest day, as the check reads it",
                                  "The dot is the newest day as the check reads it, from yields that gave 6 to 10 points less than the ECB's in 2024 to 2026.")}

BOTH_WAYS = ("oil_week",)  # both lines of this graph show the watched figure: each month's highest and lowest


def named_graph(raw, label):
    """The graph that a line without checks names: {"name": "fed_rate", "at_least": "5"}."""
    if raw is None:
        return None
    sides = [side for side in SIDES if isinstance(raw, dict) and side in raw]
    if len(sides) != 1 or not raw.get("name"):
        raise InputError(f"{label}: give a name and one of {', '.join(SIDES)}")
    try:
        float(raw[sides[0]])
    except (TypeError, ValueError):
        raise InputError(f"{label}.{sides[0]}: use a number") from None
    return {"series": raw["name"], "side": sides[0], "level": str(raw[sides[0]]), "recent": []}


def base(check, graph):
    """The graph a line starts from: the figure that is watched, without the other series of a fact's graph."""
    name, newest = check["series"], check["recent"][-1] if check["recent"] else None
    found = {**graph, "series": graph["series"] if name in BOTH_WAYS else graph["series"][:1], "levels": []}
    if name in OWN_READINGS and newest:
        first, second, note = OWN_READINGS[name]
        found.update({"series": [{**graph["series"][0], "label": first}, {"label": second, "points": [[newest["date"], float(newest["value"])]]}],
                      "note": f"{graph.get('note', '')} {note}".strip(), "sources": [*graph["sources"], check["source"]], "carry": True})
    return found


def line_graphs(events, alarms, named, history):
    """The graphs by name, and for each line's id its graph, whether it is the first line that shows it, and whether the
    graph is as new as the check's newest reading. Only then may it stand in for the reading's words."""
    known, found, lines = (history or {}).get("graphs", {}), {}, {}
    for line in [*watched(events), *alarms]:
        check = line["checks"][0] if line["checks"] else named.get(line["id"])
        if not check or check["series"] not in known:
            continue
        name, first = check["series"], check["series"] not in found
        graph = found.setdefault(name, base(check, known[name]))
        level = {"value": float(check["level"]), "label": f"{WORDS[check['side']]} {check['level']}{graph.get('suffix', '')}"}
        if level not in graph["levels"]:
            graph["levels"].append(level)
        end = max(one["points"][-1][0] for one in graph["series"])
        lines[line["id"]] = {"name": name, "first": first, "current": not check["recent"] or end >= check["recent"][-1]["date"]}
    return found, lines
