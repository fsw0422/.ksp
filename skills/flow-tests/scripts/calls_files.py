"""Read the calls files of a map folder: `calls/<flow name>.json`, one for each flow.

A file names the parts of the code that its flow passes through, each with its lane and, when known, its file.
And it gives a step its chains of calls: in the chain `[A, B, C]`, A calls B, and B calls C. A step can also say
what a call carries, from one part to the next: what a trace of it saw, or the shape that the code gives it.

  {"parts": {"Player screen": {"in": "frontend", "file": "frontend/src/screens/Player.tsx"},
             "loadAudio": {"in": "frontend"},
             "GET /classes/{id}/audio": {"in": "backend"}},
   "steps": [{"step": "AUDIO-001: Player, loading",
              "calls": [["Player screen", "loadAudio", "GET /classes/{id}/audio"]],
              "data": [{"from": "Player screen", "to": "loadAudio", "shape": "the Class's id"}]}]}

A calls file never stops the map. One that is wrong is left out, with a line for the report that says why.
"""
import json

FOLDER = 'calls'
KINDS = ('seen', 'shape')  # what a call carried as it was seen, or the shape of what it carries


def read_files(folder, names):
    """What each flow's calls file says, by the flow's name, and a line for each file that is left out."""
    told, left_out = {}, []
    for file in files_in(folder):
        name, shown = file.name[:-len('.json')], f'{FOLDER}/{file.name}'
        if name not in names:
            left_out.append(f'{shown} names no flow on the map.')
            continue
        try:
            told[name] = in_shape(read(file))
        except ValueError as error:
            left_out.append(f"{shown} can't be read: {error}.")
    return told, left_out


def files_in(folder):
    """The calls files, in the order of their names. A hidden file, such as one that an editor leaves, isn't one."""
    found = (folder / FOLDER).glob('*.json')
    return sorted(file for file in found if file.is_file() and not file.name.startswith('.'))


def read(file):
    """The file's JSON. A ValueError says why it can't be read: Python's own words for a text that isn't JSON."""
    try:
        return json.loads(file.read_text(encoding='utf-8'))
    except OSError as error:
        raise ValueError(error.strerror or str(error)) from error
    except RecursionError as error:
        raise ValueError('it is nested too deep') from error


def in_shape(told):
    """What the file says, when it has the shape that the map reads. A ValueError says what is wrong otherwise."""
    if not isinstance(told, dict):
        raise ValueError('it must be an object with "parts" and "steps"')
    parts, steps = told.get('parts', {}), told.get('steps', [])
    if not isinstance(parts, dict):
        raise ValueError('its "parts" must be an object, with each part under its name')
    for name, part in parts.items():
        if not isinstance(part, dict) or not is_text(part.get('in')):
            raise ValueError(f'its part "{name}" must name its lane, such as {{"in": "backend"}}')
        if not isinstance(part.get('file') or '', str):
            raise ValueError(f'the "file" of its part "{name}" must be a path')
    if not isinstance(steps, list):
        raise ValueError('its "steps" must be a list')
    for entry in steps:
        if not isinstance(entry, dict) or not is_text(entry.get('step')):
            raise ValueError('each of its steps must name its "step"')
        calls = entry.get('calls', [])
        if not isinstance(calls, list) or not all(is_chain(chain) for chain in calls):
            raise ValueError(f'the "calls" of "{entry["step"]}" must be a list of chains, each a list of part names')
        data = entry.get('data', [])
        if not isinstance(data, list) or not all(is_carried(item) for item in data):
            raise ValueError(f'the "data" of "{entry["step"]}" must be a list, each with its "from" and its "to", '
                             'and with "seen" or "shape"')
    return told


def is_carried(item):
    """What one call carries: from which part to which, and either what was seen or the shape, never both."""
    if not isinstance(item, dict) or not (is_text(item.get('from')) and is_text(item.get('to'))):
        return False
    kinds = [kind for kind in KINDS if kind in item]
    return len(kinds) == 1 and is_text(item[kinds[0]])


def is_chain(chain):
    return isinstance(chain, list) and all(is_text(name) for name in chain)


def is_text(value):
    return isinstance(value, str) and bool(value.strip())
