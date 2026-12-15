#!/usr/bin/env python3
"""Pin a copy of a flow map at commits that you pick, such as the ones that an environment runs in an incident.

  python3 -I pin_map.py <map folder> --at <repository>=<commit or tag>... [--environment <name>] [--name <point>]
  python3 -I pin_map.py --remove <pinned map folder>

The copy goes beside the other maps, as <folder of all maps>/<point>/<platform>, such as
flow-map/production-eu01-2026-12-12-0152/web. Its pages name the given commits, and each place in the code moves to
its line there, so its code links open the code that runs at those commits. Its screens stay the ones that the map was
walked with. The report says how far each commit is from the one that the pages were read at, and what the default
branch has that it doesn't, such as a fix that's merged but doesn't run there yet. It lists each place whose lines
changed in between, which is what to read again.

A pinned map never lands, and stays until it's removed with --remove, which also removes the checkout of each commit
that only it named.
"""
import argparse
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the modules beside this file

import commit_checkouts  # noqa: E402
from map_folder import load, save  # noqa: E402
from map_page import counted  # noqa: E402
from page_code import default_branch, git  # noqa: E402
from page_files import sources  # noqa: E402
from page_places import commits_of  # noqa: E402
from pinned_pages import Pin  # noqa: E402
import snapshots  # noqa: E402
import stale_maps  # noqa: E402

NAME = re.compile(r'[\w][\w.-]*')
NAMED = re.compile(r'\w[\w.+/-]*')  # a commit's hash, or a tag such as v1.4.0: nothing that Git reads as an option
SHOWN = 30  # the places whose lines changed that the report names; flows.json keeps them all


def pin(source, commits, environment=None, name=None, draw=None):
    """Copy the map at source, pinned at the commits, such as {'server': '41593b6d445c'}. Return the lines of the
    report."""
    mains = commit_checkouts.mains_of(source)
    known = {repository: commit for repository, commit in commits.items() if repository in mains}
    if not known:
        raise SystemExit(f'None of {", ".join(sorted(commits))} is a repository that the pages of {source} read. '
                         f'They read {", ".join(sorted(mains)) or "none"}.')
    full = {repository: resolved(mains[repository], repository, commit) for repository, commit in known.items()}
    now = datetime.now()
    point = name or f'{environment or "pinned"}-{now:%Y-%m-%d-%H%M}'
    if not NAME.fullmatch(point):
        raise SystemExit(f'{point} is no folder name. Give --name a name such as production-eu01-incident.')
    target = commit_checkouts.root_of(source) / point / commit_checkouts.kept_map(source).name
    if target.exists():
        raise SystemExit(f'{target} exists already. Give --name another name, or remove it with --remove.')

    snapshots.copy(source, target)
    read_at = {}
    pinner = Pin(mains, full)
    for page, file in sources(target).items():
        text = file.read_text(encoding='utf-8')
        for repository, commit in commits_of(text).items():
            read_at.setdefault(repository, set()).add(commit)
        file.write_text(pinner.page(page, text), encoding='utf-8')
    saved = load(source)
    what = f"{environment}'s commits" if environment else f'the commits of {point}'
    pinned = {'environment': environment, 'commits': full,
              'changed': [f'{page}: {place}, {why}' for page, place, why in pinner.changed]}
    frozen = {key: value for key, value in saved.items() if key not in snapshots.FAMILY + ('snapshot',)}
    save(target, {**frozen, 'title': f"{saved.get('title') or 'Flow Map'}, pinned at {what} of {now:%Y-%m-%d %H:%M}",
                  'snapshot': {'of': os.path.relpath(source, target), 'name': f'pinned at {what}',
                               'at': f'{now:%Y-%m-%d %H:%M}', 'commits': {key: value[:12] for key, value in full.items()},
                               'pinned': pinned}})

    lines = [f'Pinned {target}: a copy of {source}, whose pages name {what}. Its screens are the ones that the map '
             'was walked with, so walk again to see them as they run.']
    lines += [distance(mains[repository], repository, read_at.get(repository, set()), commit, known[repository])
              for repository, commit in sorted(full.items())]
    lines += places(pinner)
    if skipped := sorted(set(commits) - set(known)):
        lines.append(f"Not pinned, since the map's pages read no code of them: {', '.join(skipped)}.")
    lines += (draw or drawn)(target)
    lines.append(f'To remove it, and the checkout of each commit that only it names: '
                 f'python3 -I {Path(__file__).resolve()} --remove {target}')
    return lines


def resolved(main, repository, named):
    """The whole hash of the commit that a hash or a tag names. When the main checkout lacks it, it's fetched first:
    as a tag, as a commit, and at last with all the rest."""
    for fetch in (None, ('tag', named), (named,), ()):
        if fetch is not None:
            git(main, 'fetch', '-q', 'origin', *fetch)
        if found := git(main, 'rev-parse', '--verify', '--quiet', f'{named}^{{commit}}'):
            return found.strip()
    raise SystemExit(f'{repository} has no commit or tag {named}, even after a fetch in {main}.')


def distance(main, repository, read_at, commit, named):
    """How far the commit is from the one that the pages were read at, and what the default branch has that it
    doesn't."""
    git(main, 'fetch', '-q', 'origin')  # a failed fetch leaves the last one
    parts = [f'{repository}: {commit[:12]}' + ('' if commit.startswith(named) else f', which {named} names')]
    for old in sorted(read_at):
        after, before = count(main, old, commit), count(main, commit, old)
        parts.append(f'the pages were read at {old}, {apart(after, before)}')
    branch = default_branch(main)
    behind = branch and count(main, commit, f'origin/{branch}')
    if behind:
        parts.append(f'origin/{branch} has {counted(behind, "commit")} that it lacks, so a fix merged there may not '
                     'run here yet')
    elif branch and behind == 0:
        parts.append(f'it holds all of origin/{branch}')
    return '; '.join(parts) + '.'


def apart(after, before):
    if after is None or before is None:
        return "and Git can't compare the two"
    if not after and not before:
        return 'which is the same commit'
    if after and before:
        return f'on another line of history: {after} ahead of it, and {before} behind'
    if after:
        return f'{counted(after, "commit")} before it'
    return f'{counted(before, "commit")} after it'


def count(main, since, until):
    """The commits that until has and since doesn't, or None when Git doesn't know one of them."""
    found = git(main, 'rev-list', '--count', f'{since}..{until}')
    return int(found) if found else None


def places(pinner):
    if not pinner.places:
        return []
    lines = [f'Places in the code at the new commits: {pinner.places}, {pinner.moved} of them moved to another line, '
             f'and {len(pinner.changed)} whose lines changed, which the pages may say out of date.']
    if pinner.changed:
        lines.append('Read these again with the architecture-map skill, then draw the map again with map_pages.py:')
        lines += [f'  {page}: {place}, {why}' for page, place, why in pinner.changed[:SHOWN]]
        if len(pinner.changed) > SHOWN:
            lines.append(f"  and {len(pinner.changed) - SHOWN} more, listed in flows.json's snapshot.pinned.changed")
    return lines


def drawn(target):
    """Draw the copy, as stale_maps.py would, and return what it said."""
    done = subprocess.run(stale_maps.command(target), capture_output=True, text=True)
    said = (done.stdout + done.stderr).strip().splitlines()
    return said if done.returncode == 0 else said + [f'Drawing {target} failed. Run: {" ".join(stale_maps.command(target))}']


def remove(folder):
    """Remove a pinned map, and the checkouts that only it named."""
    if not (load(folder).get('snapshot') or {}).get('pinned'):
        raise SystemExit(f'{folder} is no pinned map, so pin_map.py leaves it.')
    return commit_checkouts.let_go_of(folder)


def commit_of(text):
    """`server=41593b6d445c` or `server=v1.4.0`: a commit, by its hash or a tag, by the repository that the pages'
    places start with."""
    repository, sign, commit = text.partition('=')
    if not (sign and NAME.fullmatch(repository) and NAMED.fullmatch(commit)):
        raise argparse.ArgumentTypeError(f'give a commit as <repository>=<commit or tag>, such as '
                                         f'server=41593b6d445c or server=v1.4.0, not {text}')
    return repository, commit


def main():
    parser = argparse.ArgumentParser(description='Pin a copy of a flow map at commits, or remove a pinned one.')
    parser.add_argument('map', help='the map to copy, such as flow-map/main/web, or with --remove, the pinned map')
    parser.add_argument('--at', action='append', default=[], type=commit_of, metavar='REPOSITORY=COMMIT',
                        help='a commit to pin a repository at, by its hash or a tag, such as server=41593b6d445c '
                             'or server=v1.4.0; once for each')
    parser.add_argument('--environment', help='the environment that runs the commits, such as production-eu01')
    parser.add_argument('--name', help='the copy\'s folder, beside the branches\' folders; by default '
                                       '<environment>-<date>-<time>')
    parser.add_argument('--remove', action='store_true', help='remove the pinned map, and its commits\' checkouts')
    args = parser.parse_args()
    folder = Path(args.map).resolve()
    if args.remove:
        lines = remove(folder)
    elif not args.at:
        parser.error('give at least one --at <repository>=<commit>')
    elif not (folder / 'flows.json').is_file():
        parser.error(f'{folder} has no flows.json, so it is no map')
    else:
        lines = pin(folder, dict(args.at), args.environment, args.name)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
