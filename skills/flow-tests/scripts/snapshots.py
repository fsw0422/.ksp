"""Snapshots of a map: how it looked right after each landing, kept in `landed/` inside it, so the page can compare
a branch with one of its landed commits.

A snapshot is a map folder of its own, frozen: its page, its flows and its pages, with no family. Its pictures are
hard links to the map's, which costs nothing until the next run replaces them. A run never writes a picture in
place: it replaces a flow's folder whole, and a page's diagram is a new file, named after its text.
"""
import os
import re
import shutil
from datetime import datetime

from map_folder import SCREENS, load, save
import map_log
from walked_code import git

FOLDER = 'landed'
KEEP = 5  # the newest snapshots that a map keeps
FAMILY = ('parent', 'since', 'children', 'snapshots', 'own', 'gone', 'pages_brought', 'pages_own',
          'pages_gone')  # what ties a map to others, which a frozen copy doesn't have
LEFT_OUT = {FOLDER, 'link.txt'}


def before_first(parent, change):
    """Before a map's first landing, keep it as it was, so that landing can be compared too."""
    up = load(parent)
    if not up.get('snapshots'):
        keep(parent, up, f'before {name_of(change)} landed', {}, up.get('log', {}))
        save(parent, up)


def after(parent, change, checkouts):
    """Keep the map as it is right after a change landed, named by the commits it landed on. Return its folder, and
    whether it is new: a landing that changed nothing, such as the same change landed again, keeps no second copy."""
    up = load(parent)
    newest = (up.get('snapshots') or [{}])[0].get('folder')
    if is_snapshot(newest) and same(parent / 'digests.json', parent / newest / 'digests.json'):
        return parent / newest, False
    up['log'] = map_log.log_of(checkouts)  # the parent's map is on the landed commits now
    where = keep(parent, up, f'after {name_of(change)} landed', commits_of(checkouts), up['log'])
    save(parent, up)
    return parent / where, True


def keep(folder, saved, name, commits, log):
    """Copy the map into a snapshot, list it in `saved`, and let the oldest go past KEEP. Return its place."""
    now = datetime.now()
    stamp, number = f'{FOLDER}/{now:%Y-%m-%d-%H%M%S}-{slug(name)}', 1
    where = stamp
    while (folder / where).exists():  # two landings in one second
        number += 1
        where = f'{stamp}-{number}'
    copy(folder, folder / where)
    told = {'name': name, 'at': f'{now:%Y-%m-%d %H:%M}', 'commits': commits, 'log': log}
    frozen = {key: value for key, value in saved.items() if key not in FAMILY}
    save(folder / where, {**frozen, 'snapshot': {'of': os.path.relpath(folder, folder / where), **told}})
    saved['snapshots'] = [{'folder': where, **told}] + saved.get('snapshots', [])
    for old in saved['snapshots'][KEEP:]:
        if is_snapshot(old.get('folder')):
            shutil.rmtree(folder / old['folder'], ignore_errors=True)
    saved['snapshots'] = saved['snapshots'][:KEEP]
    return where


def copy(source, target):
    """The map's files, without its snapshots: each picture as a hard link, and every other file as a copy."""
    def link_or_copy(from_path, to_path):
        if is_picture(os.path.relpath(from_path, source)):
            try:
                return os.link(from_path, to_path)
            except OSError:
                pass  # another disk, or a file system without links
        return shutil.copy2(from_path, to_path)

    shutil.copytree(source, target, copy_function=link_or_copy,
                    ignore=lambda where, names: LEFT_OUT & set(names) if os.path.samefile(where, source) else set())


def same(one, other):
    """Whether two maps hold the same flows, pictures and pages, by their digests."""
    return one.is_file() and other.is_file() and one.read_bytes() == other.read_bytes()


def is_picture(path):
    parts = path.split(os.sep)
    return parts[0] == SCREENS or (parts[0] == 'pages' and path.endswith('.png'))


def is_snapshot(where):
    return isinstance(where, str) and re.fullmatch(rf'{FOLDER}/\w[\w.-]*', where) is not None


def commits_of(checkouts):
    """Each checkout's commit, by its folder's name, such as {'shop-frontend': '8d41e07'}."""
    return {checkout.name: git(checkout, 'rev-parse', '--short', 'HEAD') for checkout in checkouts}


def name_of(change):
    """A change's name: its branch's folder, as in <workspace>/flow-map/<branch>/<platform>."""
    return change.parent.name


def slug(name):
    return re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
