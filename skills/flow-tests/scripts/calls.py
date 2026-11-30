"""Join the flows' calls into one graph: which parts of the code each step of a flow passes through.

In a chain of calls, such as Player screen → loadAudio → GET /classes/{id}/audio, each part calls the next.
A step's chains are everything that runs to bring its screen up. Across flows, two parts are the same part
when their lane and their name are the same, so the graph shows once what several flows call.
"""
from calls_files import FOLDER, read_files
from descriptions import SPELLED
from map_page import counted
from screen_tree import each, path

UNKNOWN = '?'  # the lane of a part that a chain names, though it isn't among its file's parts


class Part:
    """One named piece of code, or something outside it, in its lane, such as `backend`."""

    def __init__(self, lane, name):
        self.lane, self.name = lane, name
        self.file = None    # where it is in the code, when a flow says so
        self.uses = []      # the steps that pass through it, each as (flow number, screen number)
        self.column = 0     # its place, which calls_layout.py gives it
        self.row = 0


class Graph:
    """Every flow's calls, in the order in which the flows, their steps and their chains give them."""

    def __init__(self):
        self.parts = {}     # each part, by its lane and its name
        self.calls = {}     # each call's uses, by its caller and its callee
        self.chains = {}    # each screen's chains, by the screen's number, and then by the flow's number
        self.files = {}     # the files that the flows give for a part, each with the titles of those flows
        self.notes = []     # the lines for the report

    def part(self, lane, name):
        if (lane, name) not in self.parts:
            self.parts[lane, name] = Part(lane, name)
        return self.parts[lane, name]

    def walk(self, use, chain):
        """Take in one chain of a step: each of its parts, and each call from one part to the next."""
        if not chain:
            return
        for part in chain:
            add(part.uses, use)
        for call in zip(chain, chain[1:]):
            add(self.calls.setdefault(call, []), use)
        flow, screen = use
        self.chains.setdefault(screen, {}).setdefault(flow, []).append([part.name for part in chain])


def add(uses, use):
    """A step counts once, however many of its chains pass through. Its chains are read one after another."""
    if use not in uses[-1:]:
        uses.append(use)


def read_calls(folder, names, flows, starts):
    """The graph of the calls files in the map folder. `names` are the flows' names, in the order of `flows`.

    A map folder without a calls file gives an empty graph, with no line for the report.
    """
    graph = Graph()
    told, left_out = read_files(folder, names)
    if not (told or left_out):
        return graph
    numbers = {screen: number for number, screen in enumerate(each(starts))}
    notes = []
    for number, (name, flow) in enumerate(zip(names, flows)):
        if name in told:
            uses = [(number, numbers[screen]) for screen in path(starts, flow)]
            notes += take_in(graph, told[name], f'{FOLDER}/{name}.json', flow, uses)
    for named, part in graph.parts.items():
        part.file = next(iter(graph.files.get(named, [])), None)  # the first file that a flow gives for it
    graph.notes = [summary(graph, len(flows))] + left_out + notes + clashes(graph)
    return graph


def take_in(graph, told, file, flow, uses):
    """Put one flow's calls into the graph, where `uses` has the flow's number and the screen's for each step.

    Return a line for each thing in its file that doesn't fit the flow.
    """
    lanes = {name: part['in'].strip() for name, part in told.get('parts', {}).items()}
    for name, part in told.get('parts', {}).items():
        if part.get('file'):
            graph.files.setdefault((lanes[name], name), {}).setdefault(part['file'], []).append(flow['title'])
    chains, strays = matched(told.get('steps', []), flow['steps'])
    unknown = []
    for place in sorted(chains):
        for chain in chains[place]:
            unknown += [name for name in dict.fromkeys(chain) if name not in lanes and name not in unknown]
            graph.walk(uses[place], [graph.part(lanes.get(name, UNKNOWN), name) for name in chain])
    return ([f'{file}: "{name}" is no step of {flow["title"]}.' for name in strays]
            + [f'{file}: "{name}" is called, but isn\'t among its parts.' for name in unknown])


def matched(entries, steps):
    """Each step's chains, by the step's place in its flow, and the names of the entries that match no step.

    An entry goes to the step of its name. Where a flow walks a name twice, the n-th entry goes to the n-th step.
    """
    places = {}
    for place, step in enumerate(steps):
        places.setdefault(step['name'], []).append(place)
    chains, strays = {}, []
    for entry in entries:
        if places.get(entry['step']):
            chains[places[entry['step']].pop(0)] = entry.get('calls', [])
        else:
            strays.append(entry['step'])
    return chains, strays


def summary(graph, flows):
    """How much of the map has calls, such as `Calls: 5 of 14 flows have calls, on 42 parts in 4 lanes.`"""
    parts = graph.parts.values()
    with_calls = len({flow for part in parts for flow, _ in part.uses})
    lanes = len({part.lane for part in parts})
    return (f'Calls: {with_calls} of {counted(flows, "flow")} {"has" if with_calls == 1 else "have"} calls, '
            f'on {counted(len(parts), "part")} in {counted(lanes, "lane")}.')


def clashes(graph):
    """One line for each part that the flows put in different files."""
    return [clash(lane, name, files) for (lane, name), files in graph.files.items() if len(files) > 1]


def clash(lane, name, files):
    """The part's files, each with the flows that give it, so the one to change is quick to find."""
    each_file = [f'{file} ({", ".join(dict.fromkeys(titles))})' for file, titles in files.items()]
    return (f'{SPELLED.get(len(each_file), len(each_file))} files for {lane} {name}: '
            f'{", ".join(each_file[:-1])} and {each_file[-1]}.')
