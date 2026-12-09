"""The repository that holds the flow tests, and the commit that a run walked.

A map keeps that repository's checkout, from --tests, and the commit that its last run walked, with its tree. The
comparison's table names that commit on the run's row, as runs.py says.
"""
from pathlib import Path

from map_log import git, repository_of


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


def name_of(saved):
    """The repository's name: its main checkout's folder, such as "shop-e2e". None without one."""
    main = (saved.get('tests') or {}).get('main')
    return Path(main).name if main else None


def fill(saved):
    """Tie each snapshot from before maps kept their commit to one: the flow tests' commit that it names, or, for
    the map from before a landing, the first parent of the landing's commit."""
    checkout = checkout_of(saved)
    if not checkout:
        return
    name, shots = repository_of(checkout), saved.get('snapshots', [])
    for shot in shots:
        # A landing names each checkout by its folder: the repository's name, or a worktree's, such as shop-e2e-main.
        commits = shot.get('commits', {})
        if not shot.get('tests') and (named := commits.get(name) or commits.get(checkout.name)):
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
