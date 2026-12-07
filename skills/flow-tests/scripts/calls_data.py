"""What a step's calls carry: the data on each arrow, as the step's run saw it, or the shape that the code gives it.

A request that the step's run recorded lands on the call into the operation that it matches, or out of it, where
the calls start at the operation, as an API's do. The step's entry in
its calls file can add what a call carries where no recorded request shows it: what a trace of the call saw, or
the shape of its data, read from the code. Where a call has both, what was seen wins.
"""
from seen_requests import lands_on, masked, shown, specific

MOST = 3  # the most values that one call shows, for a flow or for every flow together. The rest are counted


def carried(calls, entry, step):
    """What each of the step's calls carries, in the order of `calls`, for the calls that carry something.

    `calls` are the step's calls, each a (caller, callee) pair of parts, `entry` is the step's entry in its calls
    file, and `step` is the step as its run recorded it.
    """
    seen, shapes = {call: [] for call in calls}, {call: [] for call in calls}
    for item in entry.get('data', []):
        call = call_of(calls, item)
        if call and 'seen' in item:
            seen[call].append(masked(item['seen']))
        elif call:
            shapes[call].append(' '.join(item['shape'].split()))
    for request in step.get('requests', []):
        for call in landing(calls, request):
            seen[call].append(shown(request))
    return [{'call': call, 'kind': 'seen' if seen[call] else 'shape', 'values': seen[call] or shapes[call]}
            for call in calls if seen[call] or shapes[call]]


def merged(labels):
    """Labels of several steps, such as every flow's on one screen, as one label for each call, in the order in
    which the calls first come. What was seen wins over a shape, each value shows once, and at most MOST show,
    with a count of the rest."""
    known = {}
    for each in labels:
        kind, values = known.get(each['call'], (each['kind'], []))
        if kind == 'shape' and each['kind'] == 'seen':
            kind, values = 'seen', []
        if kind == each['kind']:
            values = values + each['values']
        known[each['call']] = kind, values
    return [label(call, kind, values) for call, (kind, values) in known.items()]


def label(call, kind, values):
    values = list(dict.fromkeys(values))
    more = len(values) - MOST
    return {'call': call, 'kind': kind, 'values': values[:MOST], **({'more': more} if more > 0 else {})}


def call_of(calls, item):
    """The call that a `data` item names, by its caller's name and its callee's, when the step has it."""
    return next((call for call in calls if (call[0].name, call[1].name) == (item['from'], item['to'])), None)


def landing(calls, request):
    """The calls into the operation that a request matches, or where no call goes into it, the calls out of it, such
    as for an API's step, whose calls start at the operation. When it matches more than one operation, only those of
    the one that names the most of its path, so `/api/teachers/3/classes/42` lands on `GET /teachers/{id}/classes/{id}`,
    and not on `GET /classes/{id}` or `GET /{id}` too."""
    for side in (1, 0):  # the callee, and then the caller
        landed = [call for call in calls if lands_on(request, call[side].name)]
        if landed:
            most = max(specific(call[side].name) for call in landed)
            return [call for call in landed if specific(call[side].name) == most]
    return []


def stray_data(calls, entry):
    """The `data` items of a step's entry that name no call of the step."""
    return [item for item in entry.get('data', []) if not call_of(calls, item)]
