"""The small graphs and pies beside the facts: fetched ones by name, from fact_history.py, and the input's own, whose
figures were read by hand from reports."""

import finance_checks as checks

from .reading import PERIOD, InputError, web_source

KINDS = ("line", "step")
GAUGES = {"yield_curve": "yield_curve", "sahm": "us_sahm"}  # valuation models whose own series are short, and the fetched graph each gets


def own_graph(name, raw):
    """A graph whose figures stand in the input, such as a company's year-ends. It has one series."""
    label = f"own_graphs.{name}"
    if not isinstance(raw, dict) or not isinstance(raw.get("points"), list) or len(raw["points"]) < 2:
        raise InputError(f"{label}: give at least two points")
    points = []
    for index, point in enumerate(raw["points"]):
        if not isinstance(point, list) or len(point) != 2 or not isinstance(point[1], (int, float)) or isinstance(point[1], bool):
            raise InputError(f"{label}.points[{index}]: use a period and a number, such as [\"2030\", 45.8]")
        if not (PERIOD.fullmatch(str(point[0])) or (str(point[0]).isdigit() and len(str(point[0])) == 4)):
            raise InputError(f"{label}.points[{index}]: use a year, a quarter, a month or a day")
        points.append([str(point[0]), point[1]])
    if points != sorted(points, key=lambda point: point[0]):
        raise InputError(f"{label}.points: give them oldest first")
    if raw.get("kind", "line") not in KINDS:
        raise InputError(f"{label}.kind: use one of {', '.join(KINDS)}")
    title = checks.required_text(raw.get("title"), f"{label}.title")
    return {"title": title, "kind": raw.get("kind", "line"), "sources": [web_source(url, f"{label}.sources") for url in raw.get("sources") or []],
            "series": [{"label": raw.get("label") or title, "points": points}],
            **{key: raw[key] for key in ("prefix", "suffix", "places", "measure", "note", "limits", "from_zero") if key in raw}}


def graphs_for(facts, own, history=None):
    """The graphs that the facts name, and the names that have no figures, such as when the first fetch of a source failed."""
    if history is not None and not (isinstance(history, dict) and isinstance(history.get("graphs"), dict)):
        raise InputError("Expected a file of fact_history.py")
    known = {**(history or {}).get("graphs", {}), **{name: own_graph(name, raw) for name, raw in (own or {}).items()}}
    wanted = list(dict.fromkeys(name for fact in facts for name in fact.get("graphs", [])))
    return {name: known[name] for name in wanted if name in known}, [name for name in wanted if name not in known]


def with_gauge_graphs(valuation, history):
    """The valuation, with a fetched graph for each model that brings none of its own."""
    known = (history or {}).get("graphs", {})
    def one(gauge):
        name = GAUGES.get(gauge["id"])
        return {**gauge, "graph": known[name]} if "graph" not in gauge and name in known else gauge
    return {**valuation, "groups": [{**group, "gauges": [one(gauge) for gauge in group["gauges"]]} for group in valuation["groups"]]}


def drawn(fact, graphs):
    """Whether the fact's graphs are all there and none was fetched before the fact's day. Only then may they stand in for its words."""
    return all(name in graphs and graphs[name].get("fetched_on", fact["as_of"]) >= fact["as_of"] for name in fact.get("graphs", []))


def pie(raw, label):
    """A whole split into two or more parts, with each part's share in percent."""
    if raw is None:
        return None
    parts = raw.get("parts") if isinstance(raw, dict) else None
    if not isinstance(parts, list) or len(parts) < 2 or not all(isinstance(part.get("value"), (int, float)) and part["value"] > 0 for part in parts):
        raise InputError(f"{label}: give two or more parts, each with a label and a value above 0")
    whole = sum(part["value"] for part in parts)
    return {"title": checks.required_text(raw.get("title"), f"{label}.title"), "prefix": raw.get("prefix", ""), "suffix": raw.get("suffix", ""),
            "parts": [{"label": checks.required_text(part.get("label"), f"{label}.label"), "value": part["value"], "share": round(part["value"] / whole * 100, 1)} for part in parts]}
