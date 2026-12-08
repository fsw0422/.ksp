"""Join the flows' calls into one graph: which parts of the code each step of a flow passes through.

In a chain of calls, such as Player screen → loadAudio → GET /classes/{id}/audio, each part calls the next.
A step's chains are everything that runs to bring its screen up. Across flows, two parts are the same part
when their lane and their name are the same, so the graph shows once what several flows call. A call can also show
what it carried in a step, as calls_data.py finds it.
"""
from calls_data import carried, landing, stray_data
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
        self.place = None   # its file and line in a walked checkout, with links to open it, as code_links.py finds it
        self.uses = []      # the steps that pass through it, each as (flow number, screen number)
        self.column = 0     # its place, which calls_layout.py gives it
        self.row = 0


class Graph:
    """Every flow's calls, in the order in which the flows, their steps and their chains give them."""

    def __init__(self):
        self.parts = {}     # each part, by its lane and its name
        self.calls = {}     # each call's uses, by its caller and its callee
        self.chains = {}    # each screen's chains, by the screen's number, and then by the flow's number
        self.carried = {}   # what each screen's calls carry, by the screen's number, and then by the flow's number
        self.recorded = 0   # the requests that the flows with calls recorded
        self.landed = 0     # those of them that land on a call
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

    def carry(self, use, calls, entry, step):
        """Take in what a step's calls carry. `calls` are the step's calls, in the order its chains give them."""
        labels = carried(calls, entry, step)
        if labels:
            flow, screen = use
            self.carried.setdefault(screen, {}).setdefault(flow, []).extend(labels)
        self.landed += sum(1 for request in step.get('requests', []) if landing(calls, request))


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
    graph.notes = [summary(graph, len(flows))] + data_summary(graph) + left_out + notes + clashes(graph)
    return graph


def take_in(graph, told, file, flow, uses):
    """Put one flow's calls into the graph, where `uses` has the flow's number and the screen's for each step.

    Return a line for each thing in its file that doesn't fit the flow.
    """
    lanes = {name: part['in'].strip() for name, part in told.get('parts', {}).items()}
    for name, part in told.get('parts', {}).items():
        if part.get('file'):
            graph.files.setdefault((lanes[name], name), {}).setdefault(part['file'], []).append(flow['title'])
    entries, strays = matched(told.get('steps', []), flow['steps'])
    graph.recorded += sum(len(step.get('requests', [])) for step in flow['steps'])
    unknown, unmatched = [], []
    for place in sorted(entries):
        chains = [[graph.part(lanes.get(name, UNKNOWN), name) for name in chain]
                  for chain in entries[place].get('calls', [])]
        for chain in chains:
            unknown += [name for name in dict.fromkeys(part.name for part in chain)
                        if name not in lanes and name not in unknown]
            graph.walk(uses[place], chain)
        calls = list(dict.fromkeys(call for chain in chains for call in zip(chain, chain[1:])))
        graph.carry(uses[place], calls, entries[place], flow['steps'][place])
        unmatched += [(entries[place]['step'], item) for item in stray_data(calls, entries[place])]
    return ([f'{file}: "{name}" is no step of {flow["title"]}.' for name in strays]
            + [f'{file}: "{name}" is called, but isn\'t among its parts.' for name in unknown]
            + [f'{file}: "{step}" says what "{item["from"]}" sends to "{item["to"]}", '
               'but none of its chains has that call.' for step, item in unmatched])


def matched(entries, steps):
    """Each step's entry, by the step's place in its flow, and the names of the entries that match no step.

    An entry goes to the step of its name. Where a flow walks a name twice, the n-th entry goes to the n-th step.
    """
    places = {}
    for place, step in enumerate(steps):
        places.setdefault(step['name'], []).append(place)
    found, strays = {}, []
    for entry in entries:
        if places.get(entry['step']):
            found[places[entry['step']].pop(0)] = entry
        else:
            strays.append(entry['step'])
    return found, strays


def summary(graph, flows):
    """How much of the map has calls, such as `Calls: 5 of 14 flows have calls, on 42 parts in 4 lanes.`"""
    parts = graph.parts.values()
    with_calls = len({flow for part in parts for flow, _ in part.uses})
    lanes = len({part.lane for part in parts})
    return (f'Calls: {with_calls} of {counted(flows, "flow")} {"has" if with_calls == 1 else "have"} calls, '
            f'on {counted(len(parts), "part")} in {counted(lanes, "lane")}.')


def data_summary(graph):
    """How much the calls carry, such as `Data: 3 calls show what was seen, and 2 their shape. 5 of the 48
    requests that the flows with calls recorded land on a call.` No line when nothing is carried or recorded.
    """
    labels = [label for flows in graph.carried.values() for each_flow in flows.values() for label in each_flow]
    seen = len({label['call'] for label in labels if label['kind'] == 'seen'})
    shaped = len({label['call'] for label in labels if label['kind'] == 'shape'})
    if not (labels or graph.recorded):
        return []
    line = f'Data: {counted(seen, "call")} {"shows" if seen == 1 else "show"} what was seen, and {shaped} their shape.'
    if graph.recorded:
        line += (f' {graph.landed} of the {counted(graph.recorded, "request")} that the flows with calls recorded '
                 f'{"lands" if graph.landed == 1 else "land"} on a call.')
    return [line]


def clashes(graph):
    """One line for each part that the flows put in different files."""
    return [clash(lane, name, files) for (lane, name), files in graph.files.items() if len(files) > 1]


def clash(lane, name, files):
    """The part's files, each with the flows that give it, so the one to change is quick to find."""
    each_file = [f'{file} ({", ".join(dict.fromkeys(titles))})' for file, titles in files.items()]
    return (f'{SPELLED.get(len(each_file), len(each_file))} files for {lane} {name}: '
            f'{", ".join(each_file[:-1])} and {each_file[-1]}.')
