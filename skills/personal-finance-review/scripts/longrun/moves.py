"""The strongest and weakest 12 months of a line, picked by one rule and never by hand, each with a note on what was
happening then from events.json. A note says what went on at the time, not what caused the move."""

import json
from pathlib import Path

SPAN = 12  # months in a move
MOST = 4  # rises, and as many falls, of each line
LEAST = 0.10  # a smaller move is not shown
OVERLAP = 6  # a note belongs to a move that shares at least this many months with its period
NOTES = Path(__file__).with_name("events.json")


def number(month):
    return 12 * int(month[:4]) + int(month[5:])


def moves(months, values):
    """The largest rises and falls over 12 months, none overlapping another of its direction, oldest first."""
    changes = [(values[at + SPAN] / values[at] - 1, at) for at in range(len(values) - SPAN)]
    found = []
    for sign in (1, -1):
        picked = []
        for change, at in sorted(changes, key=lambda item: -sign * item[0]):
            if sign * change < LEAST or len(picked) == MOST:
                break
            if all(abs(at - other) >= SPAN for _, other in picked):
                picked.append((change, at))
        found += picked
    return [{"from": months[at], "to": months[at + SPAN], "change": change} for change, at in sorted(found, key=lambda item: item[1])]


def shared(move, note):
    """How many months a move and a note's period have in common."""
    return min(number(move["to"]), number(note["to"])) - max(number(move["from"]), number(note["from"]))


def noted(line, move, notes):
    """The move with the note of its line and direction that shares the most months with it, or none."""
    fitting = [note for note in notes if note["line"] == line and (note["way"] == "up") == (move["change"] > 0) and shared(move, note) >= OVERLAP]
    note = max(fitting, key=lambda item: shared(move, item), default=None)
    return {"line": line, **move, "note": note and {key: note[key] for key in ("what", "by", "source")}}


def saved_notes():
    return json.loads(NOTES.read_text(encoding="utf-8"))["notes"]


def view_moves(months, lines, notes, rates=None):
    """The moves of each of these lines, {id: values}, oldest first. With the euro's dollar rates, each also has its change in
    dollars, so a reader sees how much of it was the euro."""
    found = [noted(line, move, notes) for line, values in lines.items() for move in moves(months, values)]
    if rates:
        for move in found:
            move["in_dollars"] = (1 + move["change"]) * rates[move["to"]] / rates[move["from"]] - 1
    return sorted(found, key=lambda move: (move["from"], move["line"]))
