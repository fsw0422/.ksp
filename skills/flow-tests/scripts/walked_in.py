"""Say where a map's earlier runs walked, for runs that were taken in before a walk noted it in walk.json.

A run that names its environment keeps it. Only a flow that names none gets the one given, in the map and in each of
its snapshots, since a snapshot keeps its own copy of the flows.
"""
from map_folder import load, save


def note(folder, saved, where):
    """Set `where` on each flow that names no environment, in the map and in its snapshots. How many it set."""
    count = mark(saved, where)
    for shot in saved.get('snapshots', []):
        kept_in = folder / str(shot.get('folder'))
        if not (kept_in / 'flows.json').is_file():
            continue
        kept = load(kept_in)
        if marked := mark(kept, where):
            save(kept_in, kept)
            count += marked
    return count


def mark(saved, where):
    bare = [flow for flow in saved.get('flows', {}).values() if not flow.get('environment')]
    for flow in bare:
        flow['environment'] = where
    return len(bare)
