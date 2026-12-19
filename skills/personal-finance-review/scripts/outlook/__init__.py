"""Kinds of assets ranked across scenarios of the coming years, split by responsibility. The command line is macro_outlook.py."""

from .changes import compare
from .ranking import rank
from .reading import WORDS, read


def outlook(model, previous=None):
    """The outlook of one day: every horizon's ranking, and what changed since the outlook before it."""
    found = read(model)
    result = {
        "as_of": found["as_of"], "investor": found["investor"], "points": WORDS, "scenarios": found["scenarios"],
        "assets": found["assets"],
        "horizons": [{**horizon, "ranking": rank(horizon, found["assets"])} for horizon in found["horizons"]],
        "events": found["events"], "facts": found["facts"], "notes": found["notes"], "review": found["review"],
    }
    result["changes"] = compare(result, previous)
    return result
