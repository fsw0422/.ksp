"""Give each part of the calls its place: lanes from left to right, and in a lane one column for each call deeper.

A lane holds the parts of one kind, such as `frontend` or `backend`. Lanes and parts stand in the order in which
the flows, their steps and their chains first name them.
"""


def place(graph):
    """Give each part its column and its row. Return the lanes as (name, first column, columns), from left to right."""
    lanes, first = [], 0
    for name in dict.fromkeys(part.lane for part in graph.parts.values()):
        members = [part for part in graph.parts.values() if part.lane == name]
        inside = [(caller, callee) for caller, callee in graph.calls if caller.lane == callee.lane == name]
        columns = columns_in(members, inside)
        for part in members:
            part.column = first + columns[part]
        wide = max(columns.values()) + 1
        lanes.append((name, first, wide))
        first += wide
    settle_rows(graph)
    return lanes


def columns_in(members, calls):
    """Each part's column in its lane: the length of the longest chain of calls inside the lane that leads to it.

    A part that no part of its lane calls stands in column 0, and a lane is as wide as its deepest column.
    """
    kept = forward(calls)
    column = dict.fromkeys(members, 0)
    moved = True
    while moved:  # ends, because the calls that are kept close no cycle
        moved = False
        for caller, callee in kept:
            if column[callee] <= column[caller]:
                column[callee], moved = column[caller] + 1, True
    return column


def forward(calls):
    """The calls in the order they were read, without each one that would close a cycle with those before it.

    Such a call pushes no part further right. It is still drawn, from right to left.
    """
    kept, callees = [], {}
    for caller, callee in calls:
        if not leads(callees, callee, caller):
            kept.append((caller, callee))
            callees.setdefault(caller, []).append(callee)
    return kept


def leads(callees, start, goal):
    """Whether a chain of calls leads from one part to another, where `callees` has the parts that each part calls.

    A part leads to itself.
    """
    reached, new = {start}, [start]
    while new:
        part = new.pop()
        if part is goal:
            return True
        found = [callee for callee in callees.get(part, []) if callee not in reached]
        reached.update(found)
        new += found
    return False


def settle_rows(graph):
    """Give each part its row, column by column from the left.

    In a column, parts stand in the order they first appear. One light pass then moves each part towards the parts
    that call it from the left: it sorts the column by the middle of their rows, so fewer calls cross.
    """
    callers, columns = {}, {}
    for caller, callee in graph.calls:
        callers.setdefault(callee, []).append(caller)
    for part in graph.parts.values():
        columns.setdefault(part.column, []).append(part)
    for column in sorted(columns):
        pulls = {part: pull(part, own, callers.get(part, [])) for own, part in enumerate(columns[column])}
        for row, part in enumerate(sorted(columns[column], key=pulls.get)):
            part.row = row


def pull(part, own, callers):
    """Where a part wants to stand: midway between the rows of its callers on the left, or where it first appeared."""
    rows = [caller.row for caller in callers if caller.column < part.column]
    return sum(rows) / len(rows) if rows else own
