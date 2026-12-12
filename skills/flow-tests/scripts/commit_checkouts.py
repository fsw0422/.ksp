"""The checkouts of the commits that a map's code links open, such as server-at-f44912f8933d, which the editor-links
server makes at the first click on a link.

When a map stops naming a commit, because the snapshot that named it went past the newest that a map keeps, its
pages were drawn again at another commit, or the map itself was removed, such as a pinned one, that commit's checkout
goes too, once no map or snapshot in the folder of all maps names it. The git-worktrees skill removes it, and keeps one that has changes.
"""
import contextlib
import shutil
import subprocess
import sys
from pathlib import Path

from map_folder import load
from page_code import git, kept_by, kept_from
from page_files import read_drawn, sources

WORKTREE = Path(__file__).resolve().parents[2] / 'git-worktrees' / 'scripts' / 'worktree.py'
SNAPSHOTS = 'landed'


def named(folder):
    """Each repository's commits that the map's drawn pages name, such as {'server': {'f44912f8933d'}}."""
    found = {}
    for name in sources(folder):
        for repository, commit in ((read_drawn(folder, name) or {}).get('commits') or {}).items():
            found.setdefault(repository, set()).add(commit)
    return found


def joined(*namings):
    """The commits of several maps together, by repository."""
    found = {}
    for naming in namings:
        for repository, commits in naming.items():
            found.setdefault(repository, set()).update(commits)
    return found


def let_go(folder, gone):
    """Remove the checkout of each commit in gone, which the map or snapshot in folder stopped naming, once no map or
    snapshot names it. Return a line for each checkout."""
    return let_go_with(mains_of(folder), root_of(folder), gone)


def let_go_of(folder):
    """Remove a whole map, such as a pinned one, and the checkout of each commit that only it named. Return a line
    for the map and for each checkout."""
    gone, mains, root = named(folder), mains_of(folder), root_of(folder)
    shutil.rmtree(folder)
    with contextlib.suppress(OSError):
        folder.parent.rmdir()  # its <point> folder, once it holds no other map
    return [f'Removed {folder}.'] + let_go_with(mains, root, gone)


def let_go_with(mains, root, gone):
    found = [(repository, commit, where) for repository, commits in gone.items() if repository in mains
             for commit in sorted(commits) if (where := checkout_at(mains[repository], commit))]
    if not found:
        return []
    still = joined(*(named(each) for each in maps_under(root)))
    return [remove(where) for repository, commit, where in found
            if not any(same(commit, other) for other in still.get(repository, ()))]


def mains_of(folder):
    """Each repository's main checkout, of the checkouts that the map keeps or takes from the maps above it."""
    return {repository: Path(entry['main']) for repository, entry in kept_by(folder).items()}


def checkout_at(main, commit):
    """The checkout of the commit beside the repository's main checkout, such as server-at-f44912f8933d, or None."""
    full = commit if len(commit) >= 12 else (git(main, 'rev-parse', '--verify', f'{commit}^{{commit}}') or commit)
    where = main.parent / f'{main.name}-at-{full.strip()[:12]}'
    return where if where.is_dir() else None


def root_of(folder):
    """The folder of all maps, such as <workspace>/flow-map, which holds <branch>/<platform> for each map."""
    return kept_map(folder).parent.parent


def kept_map(folder):
    """The map that a snapshot or a pinned map was kept from, and so on up, or the folder itself."""
    seen = set()
    while folder not in seen and (up := kept_from(folder, load(folder))):
        seen.add(folder)
        folder = up
    return folder


def maps_under(root):
    """Every map in the folder of all maps, and every snapshot that it keeps."""
    for flows in sorted(root.glob('*/*/flows.json')):
        yield flows.parent
        yield from (each for each in sorted((flows.parent / SNAPSHOTS).glob('*')) if (each / 'flows.json').is_file())


def same(one, other):
    """Whether two hashes name the same commit, one perhaps shorter than the other."""
    return one.startswith(other) or other.startswith(one)


def remove(where):
    done = subprocess.run([sys.executable, '-I', str(WORKTREE), 'remove', str(where)], capture_output=True, text=True)
    if not where.exists():  # gone, even when a workspace file is left for a hand edit
        return f'Removed {where}, since no map or snapshot names its commit any more.'
    reason = (done.stderr.strip() or done.stdout.strip()).splitlines()[-1:] or ['git-worktrees refused']
    return f'Kept {where}, which no map or snapshot names any more: {reason[0]}'
