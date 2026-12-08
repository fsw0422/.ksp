"""Draw the calls under the map: a box for each part, in its lane, and a curve with an arrow head for each call.

Each box and each curve tells the page which steps use it, as pairs of a flow's number and a screen's number, so
the page can light up what the picked flow, or the chosen screen, passes through. A screen also tells what its
calls carry, so the page can put a dot on each such call's arrow, which shows what it carries when the pointer
rests on it.
"""
import html
import json
import re

from calls_data import merged
from calls_layout import place

PART = 176, 40          # a part's box, which holds its name on two lines at most
BETWEEN = 56, 14        # the room between two columns, which the calls cross, and between two rows
LANES = 30              # the height of the line of the lanes' names, above the parts
STEP = PART[0] + BETWEEN[0], PART[1] + BETWEEN[1]  # from one column to the next, and from one row to the next
LOWER = 8               # a call to the left leaves and ends this far under the middle, apart from one to the right
BREAKS = re.compile(r'(?<=[./])')  # a long name may go on in the next line after a dot or a slash
TOGGLE = '<button id="calls-toggle" type="button" aria-pressed="true" aria-controls="calls">Calls</button>\n'
HINT = " Pick a flow, or click a screen's name, to light up its calls below."
CHOOSER = '<button class="choose" type="button" aria-pressed="false">'  # around the name of a screen with calls
REGION = '''<section class="calls" id="calls" aria-label="Calls">
<p class="lit"><span class="lit-label">Calls</span> <span id="lit" aria-live="polite">All flows</span></p>
<div class="wiring" id="wiring" tabindex="0" aria-label="The calls. They scroll both ways.">
<div class="graph" id="graph" style="width:{width}px;height:{height}px;{sizes}">
<div class="lanes">{lanes}</div>
<svg class="wires" width="{width}" height="{height}" viewBox="0 0 {width} {height}" aria-hidden="true">
<defs>
<marker id="call-head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path class="call-head" d="M0 0 10 5 0 10z"/></marker>
<marker id="call-head-picked" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path class="call-head-picked" d="M0 0 10 5 0 10z"/></marker>
</defs>
{edges}
{wires}
<g class="hits" id="hits"></g>
</svg>
{parts}
<div class="marks" id="marks"></div>
</div>
</div>
<div class="carried" id="carried" role="tooltip" hidden></div>
</section>
'''


class OnPage:
    """The calls' share of the map's page. A map without calls gets none of it: every piece is then empty."""

    def __init__(self, graph):
        self.chains = graph.chains
        self.carried = on_wires(graph)
        self.toggle, self.hint, self.region = (TOGGLE, HINT, region(graph)) if graph.parts else ('', '', '')

    def screen(self, number):
        """What a screen with calls tells the page: its number, and what its calls carry, when they carry something."""
        if number not in self.chains:
            return ''
        carried = f' data-carried="{as_data(self.carried[number])}"' if number in self.carried else ''
        return f' data-screen="{number}"{carried}'

    def chooser(self, number):
        """How a screen with calls is chosen: the start of a button around its name, which the keyboard reaches too."""
        return CHOOSER if number in self.chains else ''


def on_wires(graph):
    """What each screen's calls carry, by the screen's number: for each flow that walks it, by the flow's number,
    and for every flow together, as `all`. So the page puts nothing together itself.

    Each call is its wire's number among the graph's wires, with its caller's name and its callee's.
    """
    wires = {call: number for number, call in enumerate(graph.calls)}
    return {screen: {**{flow: listed(wires, labels) for flow, labels in flows.items()},
                     'all': listed(wires, [label for labels in flows.values() for label in labels])}
            for screen, flows in graph.carried.items()}


def listed(wires, labels):
    return [on_wire(wires, label) for label in merged(labels)]


def on_wire(wires, label):
    caller, callee = label['call']
    rest = {key: value for key, value in label.items() if key != 'call'}
    return {'wire': wires[label['call']], 'from': caller.name, 'to': callee.name, **rest}


def as_data(value):
    return html.escape(json.dumps(value))


def region(graph):
    """The region under the map: the line that says what is lit, and the graph, which scrolls both ways."""
    lanes = place(graph)
    parts = sorted(graph.parts.values(), key=lambda part: (part.column, part.row))
    width = (parts[-1].column + 1) * STEP[0]
    height = LANES + BETWEEN[1] + (max(part.row for part in parts) + 1) * STEP[1]
    return REGION.format(
        width=width, height=height,
        sizes=f'--part-width:{PART[0]}px;--part-height:{PART[1]}px;--lanes-height:{LANES}px',
        lanes=''.join(lane_name(*lane) for lane in lanes),
        edges='\n'.join(lane_edge(first, height) for _, first, _ in lanes[1:]),
        wires='\n'.join(f'<path data-uses="{pairs(uses)}" d="{curve(*call)}"/>' for call, uses in graph.calls.items()),
        parts='\n'.join(box(part) for part in parts))


def lane_name(name, first, columns):
    """The lane's name, over its columns."""
    text = html.escape(name)
    return (f'<span class="lane" title="{text}" style="left:{first * STEP[0]}px;width:{columns * STEP[0]}px">'
            f'{text}</span>')


def lane_edge(first, height):
    """A line down the graph, where a lane starts."""
    return f'<line x1="{first * STEP[0]}" y1="0" x2="{first * STEP[0]}" y2="{height}"/>'


def box(part):
    """A part's box, with its name inside. Its place in the code opens in a box beside it, with links to open the
    file in an editor. A part whose file no walked checkout holds has the file as its title."""
    if part.place:
        file = f' data-code="{as_data(part.place)}" tabindex="0"'
    else:
        file = f' title="{html.escape(part.file)}"' if part.file else ''
    name = '<wbr>'.join(html.escape(piece) for piece in BREAKS.split(part.name))
    return (f'<div class="part" data-uses="{pairs(part.uses)}"{file} '
            f'style="left:{left(part)}px;top:{top(part)}px"><span>{name}</span></div>')


def pairs(uses):
    """The steps that use a part or a call, each as `flow:screen` with a space around it.

    So the page's script can look for ` 3:` (a flow), `:12 ` (a screen), or ` 3:12 ` (both).
    """
    return ' ' + ' '.join(f'{flow}:{screen}' for flow, screen in uses) + ' '


def curve(caller, callee):
    """The line of a call, from the caller's side that faces the callee to the callee's near side.

    To the next column, it bends once. Further, it runs between two rows, where no box stands, so no box hides it.
    A call to the left is drawn too, a little lower.
    """
    if caller.column == callee.column:
        return bow(caller, callee)
    way = 1 if callee.column > caller.column else -1
    lower = 0 if way > 0 else LOWER
    start = left(caller) + (PART[0] if way > 0 else 0), middle(caller) + lower
    end = left(callee) + (0 if way > 0 else PART[0]), middle(callee) + lower
    if abs(callee.column - caller.column) > 1:
        return long_way(start, end, way, between_rows(caller, callee))
    bend = (start[0] + end[0]) // 2
    return f'M{start[0]} {start[1]}C{bend} {start[1]} {bend} {end[1]} {end[0]} {end[1]}'


def long_way(start, end, way, height):
    """Out into the room beside the caller, along a line between two rows, and in from the room beside the callee."""
    reach = way * BETWEEN[0] // 2
    out, back = start[0] + reach // 2, end[0] - reach // 2
    return (f'M{start[0]} {start[1]}C{out} {start[1]} {out} {height} {start[0] + reach} {height}'
            f'H{end[0] - reach}C{back} {height} {back} {end[1]} {end[0]} {end[1]}')


def between_rows(caller, callee):
    """The height at which a long call runs: between the caller's row and the next row towards the callee."""
    if callee.row >= caller.row:
        return top(caller) + PART[1] + BETWEEN[1] // 2
    return top(caller) - BETWEEN[1] // 2


def bow(caller, callee):
    """A call inside one column bows out to the right, and comes back. So does a part's call to itself."""
    x, reach = left(caller) + PART[0], BETWEEN[0] * 2 // 3
    start, end, lift = middle(caller), middle(callee), 0
    if caller is callee:
        start, end, lift = start - LOWER, end + LOWER, 14
    return f'M{x} {start}C{x + reach} {start - lift} {x + reach} {end + lift} {x} {end}'


def left(part):
    return BETWEEN[0] // 2 + part.column * STEP[0]


def top(part):
    return LANES + BETWEEN[1] + part.row * STEP[1]


def middle(part):
    return top(part) + PART[1] // 2
