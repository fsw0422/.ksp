"""The Git history of the repository that holds the flow tests, which the comparison draws as its log.

A map keeps that repository's checkout, from --tests, and the commit that its last run walked, with its tree. An
amend that only adds a walk's lines to the message, or a squash merge, makes a new commit with the same tree, so
the log finds the map's commit by its tree too. Each draw writes the
repository's log into tests-log.json: the commits of every branch and tag, the newest first, each with its parents, its
branches, and what its message says it walked, in lines such as these at its end:

    Walked-on: staging-eu02
    Walked-code: client 922e4031edb4, server f44912f8933d
    Walked-flows: 28 passed
"""
import json
import re
from datetime import datetime
from pathlib import Path

from map_log import git, repository_of

FILE = 'tests-log.json'
LIMIT = 300  # the newest commits that the log shows
FIELDS = '%H%x1f%T%x1f%P%x1f%s%x1f%an%x1f%ad%x1f%D%x1f%B%x1e'
TRAILER = re.compile(r'^Walked-(on|code|flows):[ \t]*(.+)$', re.M)
OLD_LINE = re.compile(r'^Walked:[ \t]*(.+(?:\n(?!\n).+)*)', re.M)  # a message from before the fixed lines


def remember(saved, given):
    """Keep the checkout of the flow tests that a run gave, with its repository's main checkout."""
    if given:
        common = git(given, 'rev-parse', '--path-format=absolute', '--git-common-dir')
        saved['tests'] = {'checkout': str(given), 'main': str(Path(common).parent if common else given)}


def checkout_of(saved):
    """The kept checkout while its folder is there, or else the main checkout, or None."""
    entry = saved.get('tests') or {}
    for path in (entry.get('checkout'), entry.get('main')):
        if path and Path(path).is_dir():
            return Path(path)
    return None


def walked_at(saved):
    """The commit that the flow tests' checkout is on, its tree, and whether the checkout has changes not
    committed. None without one."""
    checkout = checkout_of(saved)
    commit = checkout and git(checkout, 'rev-parse', 'HEAD')
    if not commit:
        return None
    return {'commit': commit, 'tree': git(checkout, 'rev-parse', 'HEAD^{tree}'),
            'dirty': bool(git(checkout, 'status', '--porcelain'))}


def write(folder, saved):
    """Write the repository's log beside the map, as it is now."""
    checkout = checkout_of(saved)
    shown = checkout and git(checkout, 'log', '--branches', '--tags', '--remotes', '--topo-order', f'-n{LIMIT}',
                             f'--format={FIELDS}',
                             '--date=format:%Y-%m-%d %H:%M')
    if not shown:
        return
    remotes = tuple(f'{name}/' for name in (git(checkout, 'remote') or '').split())
    commits = [commit_of(entry.lstrip('\n'), remotes) for entry in shown.split('\x1e') if entry.strip()]
    log = {'drawn': f'{datetime.now():%Y-%m-%d %H:%M:%S}', 'repository': repository_of(checkout), 'commits': commits}
    (folder / FILE).write_text(json.dumps(log, indent=1) + '\n', encoding='utf-8')


def commit_of(entry, remotes):
    commit, tree, parents, subject, author, at, refs, body = entry.split('\x1f', 7)
    walked = {key: value.strip() for key, value in TRAILER.findall(body)}
    if not walked and (old := OLD_LINE.search(body)):
        walked = {'text': ' '.join(old.group(1).split())}
    branches = [name.removeprefix('HEAD -> ').removeprefix('tag: ') for name in refs.split(', ') if name]
    return {'commit': commit, 'tree': tree, 'parents': parents.split(), 'subject': subject, 'author': author, 'at': at,
            'branches': [name for name in branches if name != 'HEAD' and not name.startswith(remotes)],
            'walked': walked}


def fill(saved):
    """Tie each snapshot from before maps kept their commit to one: the flow tests' commit that it names, or, for
    the map from before a landing, the first parent of the landing's commit."""
    checkout = checkout_of(saved)
    if not checkout:
        return
    name, shots = repository_of(checkout), saved.get('snapshots', [])
    for shot in shots:
        if not shot.get('tests') and (named := shot.get('commits', {}).get(name)):
            shot['tests'] = git(checkout, 'rev-parse', '--verify', '--quiet', f'{named}^{{commit}}') or None
    for newer, shot in zip(shots, shots[1:]):
        if (not shot.get('tests') and newer.get('tests') and shot['name'].startswith('before ')
                and newer['name'] == 'after ' + shot['name'].removeprefix('before ')):
            shot['tests'] = git(checkout, 'rev-parse', '--verify', '--quiet', f'{newer["tests"]}^') or None
    for shot in shots:
        if shot.get('tests') is None:
            shot.pop('tests', None)
        elif not shot.get('tests_tree'):
            shot['tests_tree'] = git(checkout, 'rev-parse', f'{shot["tests"]}^{{tree}}') or ''
