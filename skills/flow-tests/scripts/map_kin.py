"""The maps that build on a map: its children. The page finds every map of a family through them, and a landing
draws each other child's map again.

A change's map tells its parent's map that it builds on it, as `children` in the parent's flows.json, each time it
is drawn. A child whose folder is gone, such as one moved to the Trash after its branch was removed, leaves the list
at the parent's next draw. So does a child that now builds on another map.
"""
import os

from family import parent_of
from map_folder import load, save


def adopt(parent, folder):
    """List the map among its parent's children, once."""
    up = load(parent)
    name = os.path.relpath(folder, parent)
    if name not in up.setdefault('children', []):
        up['children'].append(name)
        save(parent, up)


def children(folder, saved):
    """The maps that build on this one now, as folders."""
    return [(folder / name).resolve() for name in saved.get('children', []) if builds_on(folder, name)]


def forget_gone(folder, saved):
    """Take out of the list each child that no longer builds on this map."""
    if 'children' in saved:
        saved['children'] = [name for name in saved['children'] if builds_on(folder, name)]


def builds_on(folder, name):
    """A child whose flows.json can't be read leaves the list, and is listed again at its own next draw."""
    child = (folder / name).resolve()
    try:
        return (child / 'flows.json').is_file() and parent_of(child, load(child)) == folder.resolve()
    except (OSError, ValueError, TypeError, AttributeError):  # half written, or not a map's flows.json
        return False
