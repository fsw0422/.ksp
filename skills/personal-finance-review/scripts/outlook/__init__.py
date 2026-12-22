"""Kinds of assets ranked across scenarios of the coming years, split by responsibility. The command line is macro_outlook.py."""

from .changes import compare
from .graphs import drawn, graphs_for, pie, with_gauge_graphs
from .line_graphs import line_graphs, named_graph
from .lines import odds_with_moves
from .ranking import rank
from .reading import WORDS, InputError, read


def outlook(model, previous=None, valuation=None, history=None):
    """The outlook of one day: every horizon's ranking, and what changed since the outlook before it.

    valuation, a result of market_valuation.py, is carried along for the page to show, with fetched graphs for two of its models. A yardstick with
    `from_valuation` takes its value from it, so the ranking and the valuation show one figure. history, a file of fact_history.py, gives
    the graphs that the facts name."""
    if valuation is not None and not (isinstance(valuation, dict) and isinstance(valuation.get("groups"), list) and isinstance(valuation.get("overall"), dict)):
        raise InputError("Expected a valuation result of market_valuation.py")
    found = read(model, valuation)
    names = {scenario["id"]: scenario["label"] for scenario in found["scenarios"]}
    odds, applied, refused = odds_with_moves(found["horizons"], found["events"], names)
    result = {
        "as_of": found["as_of"], "investor": found["investor"], "points": WORDS, "scenarios": found["scenarios"],
        "assets": found["assets"],
        # base_odds are the reviewed odds, as the input has them; odds are what the ranking uses.
        "horizons": [{**horizon, "base_odds": horizon["odds"], "odds": odds[horizon["years"]],
                      "ranking": rank({**horizon, "odds": odds[horizon["years"]]}, found["assets"])} for horizon in found["horizons"]],
        "events": found["events"], "alarms": found["alarms"], "moves": {"applied": applied, "refused": refused},
        "facts": found["facts"], "notes": found["notes"], "review": found["review"], "schedule": found["schedule"],
    }
    for index, raw in enumerate(model["facts"]):
        if raw.get("pie"):
            result["facts"][index]["pie"] = pie(raw["pie"], f"facts[{index}].pie")
    result["graphs"], result["graphs_missing"] = graphs_for(result["facts"], model.get("own_graphs"), history)
    for fact in result["facts"]:
        if "graphed" in fact:
            fact["on_graph"] = drawn(fact, result["graphs"])
    named = {raw["id"]: named_graph(raw.get("graph"), f"events[{index}].graph") for index, raw in enumerate(model["events"])}
    result["line_graphs"], graph_of = line_graphs(result["events"], result["alarms"], named, history)
    for line in [*result["events"], *result["alarms"]]:
        if line["id"] in graph_of:
            line["graph"] = graph_of[line["id"]]
    result["changes"] = compare(result, previous)
    if valuation is not None:
        result["valuation"] = with_gauge_graphs(valuation, history)
    return result
