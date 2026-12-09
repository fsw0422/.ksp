"""A change's map builds on its parent's map.

It keeps the flows that this change walked or removed, its own, and takes every other flow from the parent's map,
each time it is drawn. flows.json remembers which flows are its own, and what the parent's version of each looked
like when this change walked it, so a later change to the parent's version shows up as a clash.
"""
import hashlib
import json
import os
import shutil
from datetime import datetime

from map_folder import load, pictures_of
from page_family import bring_pages


def parent_of(folder, saved):
    return (folder / saved['parent']).resolve() if saved.get('parent') else None


def set_parent(folder, saved, parent):
    """Make the parent's map the one that this map builds on. Only a new map, or one that has a parent, takes one.

    A new parent also sets `since`, the time the map started on it.
    """
    if not (parent / 'flows.json').is_file():
        raise SystemExit(f'{parent} has no flows.json, so it is no map to build on.')
    if parent == folder or folder in ancestors(parent):
        raise SystemExit(f'{parent} builds on {folder}, so it cannot be its parent.')
    if saved['flows'] and not saved.get('parent'):
        raise SystemExit(f'{folder} already keeps flows of its own, so it cannot take a parent. '
                         "Give the change's map a new folder.")
    place = os.path.relpath(parent, folder)
    if saved.get('parent') != place:  # when it started on this parent, so the compare graph can draw where it forks
        saved['since'] = f'{datetime.now():%Y-%m-%d %H:%M}'
    saved['parent'] = place


def ancestors(folder):
    up = parent_of(folder, load(folder))
    return [up] + ancestors(up) if up else []


def refresh(folder, saved):
    """Take in the parent's flows, except the ones that this change walked or removed, and its pages."""
    parent = parent_of(folder, saved)
    if not parent:
        return
    if not (parent / 'flows.json').is_file():
        raise SystemExit(f'The parent map {parent} is gone, so nothing was drawn.')
    above, own, gone = load(parent)['flows'], saved.setdefault('own', {}), saved.setdefault('gone', {})
    for name in sorted(set(saved['flows']) - set(own) - set(above)):
        saved['flows'].pop(name)
        shutil.rmtree(pictures_of(folder, name), ignore_errors=True)
    for name, flow in above.items():
        if name not in own and name not in gone:
            saved['flows'][name] = flow
            copy_pictures(parent, folder, name)
    bring_pages(parent, folder, saved)


def remember(folder, saved, run, every, code):
    """After a run: the flows it walked are this change's own, each with the parent's version it was walked beside.

    With `every`, a flow that the run didn't walk is removed by this change.
    """
    parent = parent_of(folder, saved)
    if not parent:
        return
    above, own, gone = load(parent)['flows'], saved.setdefault('own', {}), saved.setdefault('gone', {})
    for name in run:
        own[name] = {'beside': mark(parent, name, above), 'code': code}
        gone.pop(name, None)
    for name in sorted((set(own) | set(above)) - set(run)) if every else []:
        own.pop(name, None)
        if name in above:
            gone[name] = mark(parent, name, above)


def clashes(folder, saved):
    """The flows that this change walked, and that the parent's map changed since."""
    parent = parent_of(folder, saved)
    if not parent:
        return []
    above = load(parent)['flows']
    return sorted(name for name, own in saved.get('own', {}).items()
                  if name in saved['flows'] and mark(parent, name, above) not in (own['beside'],
                                                                                   mark(folder, name, saved['flows'])))


def mark(folder, name, flows):
    """A fingerprint of how a flow looks in a map: its steps and its pictures. None if it isn't there."""
    if name not in flows:
        return None
    seen = hashlib.sha256(json.dumps(flows[name], sort_keys=True).encode())
    pictures = pictures_of(folder, name)
    for file in sorted(pictures.iterdir()) if pictures.is_dir() else []:
        seen.update(file.name.encode() + file.read_bytes())
    return seen.hexdigest()


def copy_pictures(source, target, name):
    shutil.rmtree(pictures_of(target, name), ignore_errors=True)
    if pictures_of(source, name).is_dir():
        shutil.copytree(pictures_of(source, name), pictures_of(target, name))
