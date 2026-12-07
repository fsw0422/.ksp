"""A change's map builds on its parent's map.

It keeps the flows that this change walked or removed, its own, and takes every other flow from the parent's map,
each time it is drawn. flows.json remembers which flows are its own, and what the parent's version of each looked
like when this change walked it, so a later change to the parent's version shows up as a clash.
"""
import hashlib
import json
import os
import shutil

from map_folder import load, pictures_of
from page_family import bring_pages


def parent_of(folder, saved):
    return (folder / saved['parent']).resolve() if saved.get('parent') else None


def set_parent(folder, saved, parent):
    """Make the parent's map the one that this map builds on. Only a new map, or one that has a parent, takes one."""
    if not (parent / 'flows.json').is_file():
        raise SystemExit(f'{parent} has no flows.json, so it is no map to build on.')
    if parent == folder or folder in ancestors(parent):
        raise SystemExit(f'{parent} builds on {folder}, so it cannot be its parent.')
    if saved['flows'] and not saved.get('parent'):
        raise SystemExit(f'{folder} already keeps flows of its own, so it cannot take a parent. '
                         "Give the change's map a new folder.")
    saved['parent'] = os.path.relpath(parent, folder)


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
        drop_brought_calls(folder, saved, name)
    for name, flow in above.items():
        if name not in own and name not in gone:
            saved['flows'][name] = flow
            copy_pictures(parent, folder, name)
            bring_calls(parent, folder, saved, name)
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
        drop_brought_calls(folder, saved, name)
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
    """A fingerprint of how a flow looks in a map: its steps, its pictures and its calls. None if it isn't there."""
    if name not in flows:
        return None
    seen = hashlib.sha256(json.dumps(flows[name], sort_keys=True).encode())
    pictures = pictures_of(folder, name)
    for file in sorted(pictures.iterdir()) if pictures.is_dir() else []:
        seen.update(file.name.encode() + file.read_bytes())
    calls = calls_file(folder, name)
    seen.update(calls.read_bytes() if calls.is_file() else b'')
    return seen.hexdigest()


def copy_pictures(source, target, name):
    shutil.rmtree(pictures_of(target, name), ignore_errors=True)
    if pictures_of(source, name).is_dir():
        shutil.copytree(pictures_of(source, name), pictures_of(target, name))


def copy_calls(source, target, name):
    """Give the target the source's calls file for the flow, or none if the source has none."""
    theirs, mine = calls_file(source, name), calls_file(target, name)
    if theirs.is_file():
        mine.parent.mkdir(exist_ok=True)
        shutil.copy2(theirs, mine)
    else:
        mine.unlink(missing_ok=True)


def bring_calls(parent, folder, saved, name):
    """Take the parent's calls for a flow, unless this change read the code again for it and wrote its own."""
    brought, mine = saved.setdefault('calls_brought', {}), calls_file(folder, name)
    if mine.is_file() and digest(mine) != brought.get(name):
        return
    copy_calls(parent, folder, name)
    if mine.is_file():
        brought[name] = digest(mine)
    else:
        brought.pop(name, None)


def drop_brought_calls(folder, saved, name):
    """Delete a calls file that came from the parent. One that this change wrote stays, as any calls file does."""
    mine = calls_file(folder, name)
    if mine.is_file() and digest(mine) == saved.get('calls_brought', {}).get(name):
        mine.unlink()
    saved.get('calls_brought', {}).pop(name, None)


def calls_file(folder, name):
    return folder / 'calls' / f'{name}.json'


def digest(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()
