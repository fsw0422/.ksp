"""What the comparison's table says of each run: a map as one run left it, which is a branch's map now, or one of
its snapshots.

A run's row says when it walked, in which environments, how its flows ended, and each repository that was involved,
with its commit:

- the flow tests', from --tests: the commit that the run walked
- the code that the run walked, from --code
- the code that the map's pages were read from, as each page's "Repository | Commit" table names it

An amend that only adds a walk's lines to the message makes a new commit with the same tree. So a run whose commit
its repository's branches no longer hold is on their newest commit with its tree.
"""
import json
from collections import Counter
from functools import lru_cache
from pathlib import Path

from map_folder import load
from map_log import git
import tests_log

PAGE_CODE = 'page-code.json'
LIMIT = 300  # the newest commits of the flow tests' repository that a run's commit is looked for in


def fill(folder, saved):
    """Say what the map's run involved, and each of its snapshots' runs."""
    tests = Tests(saved)
    checkouts = checkouts_of(folder, tests)
    saved['run'] = of(folder, saved, tests.at(saved.get('walked_at')), checkouts)
    for shot in saved.get('snapshots', []):
        where = folder / str(shot.get('folder'))
        if not (where / 'flows.json').is_file():
            continue
        kept = load(where)
        at = {'commit': shot['tests'], 'tree': shot.get('tests_tree')} if shot.get('tests') else kept.get('walked_at')
        shot['run'] = of(where, kept, tests.at(at), checkouts)


def of(folder, saved, tests, checkouts):
    """One map's run. `tests` is the flow tests' repository with the commit that the run walked, or None."""
    flows = list(saved.get('flows', {}).values())
    return {'walked': max((flow.get('walked') or '' for flow in flows), default=''),
            'environments': environments(flows),
            'flows': dict(Counter(flow.get('outcome') or 'walked' for flow in flows)),
            'repositories': repositories(folder, saved, tests, checkouts)}


def environments(flows):
    """Where the map's flows were walked, the newest walk's first, such as ['production', 'staging']. A flow that
    doesn't say, such as one walked on a mock, names none."""
    newest = {}
    for flow in flows:
        if where := flow.get('environment'):
            newest[where] = max(newest.get(where, ''), flow.get('walked') or '')
    return sorted(sorted(newest), key=newest.get, reverse=True)


def repositories(folder, saved, tests, checkouts):
    found = {name: {'name': name, 'commit': commit, 'role': 'pages'} for name, commit in pages_code(folder).items()}
    for name, commit in (saved.get('log') or {}).items():
        found[name] = {'name': name, 'commit': commit['commit'], 'role': 'code', 'subject': commit.get('subject', '')}
    if tests:
        found[tests['name']] = tests
    for entry in found.values():
        if not entry.get('subject') and (where := checkouts.get(entry['name'])):
            entry['subject'] = subject(where, entry['commit'])
    return sorted(found.values(), key=lambda entry: (entry['role'] != 'tests', entry['name']))


@lru_cache(maxsize=None)
def subject(checkout, commit):
    return git(checkout, 'log', '-1', '--format=%s', commit) or ''


def pages_code(folder):
    """For each repository, the commit that most of the map's pages name."""
    named = {}
    for page in sorted((folder / 'pages').glob('*/page.json')):
        for name, commit in json.loads(page.read_text(encoding='utf-8')).get('commits', {}).items():
            named.setdefault(name, Counter())[commit] += 1
    return {name: commits.most_common(1)[0][0] for name, commits in named.items()}


def checkouts_of(folder, tests):
    """A checkout of each repository that the map knows, to ask Git for a commit's subject."""
    kept = folder / PAGE_CODE
    entries = json.loads(kept.read_text(encoding='utf-8')) if kept.is_file() else {}
    found = {name: Path(path) for name, entry in entries.items()
             for path in (entry.get('checkout'), entry.get('main')) if path and Path(path).is_dir()}
    if tests.checkout:
        found[tests.name] = tests.checkout
    return found


class Tests:
    """The repository of the flow tests, and the commits that its branches hold now."""

    def __init__(self, saved):
        self.checkout = tests_log.checkout_of(saved)
        self.name = tests_log.name_of(saved)
        shown = self.checkout and git(self.checkout, 'log', '--branches', '--tags', '--remotes', f'-n{LIMIT}',
                                      '--format=%H %T')
        self.held = [line.split() for line in (shown or '').splitlines()]

    def at(self, walked):
        """The repository's entry for a run that walked this commit, or None for a run that names none."""
        if not walked or not self.name:
            return None
        commit = walked['commit']
        if self.held and commit not in {held for held, _ in self.held}:
            commit = next((held for held, tree in self.held if tree == walked.get('tree')), commit)
        return {'name': self.name, 'commit': commit, 'role': 'tests', **({'dirty': True} if walked.get('dirty') else {})}
