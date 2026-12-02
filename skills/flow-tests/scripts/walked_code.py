"""The code that a run walked: the tree of each checkout's last commit.

A tree is the same after a squash merge that keeps the reviewed files, so a walk of a change's branch still counts
once its parent holds the merged code.
"""
import subprocess


def code_of(checkouts):
    """The checkouts' trees, sorted, and the checkouts that have changes not committed."""
    trees, dirty = [], []
    for checkout in checkouts:
        trees.append(git(checkout, 'rev-parse', 'HEAD^{tree}'))
        if git(checkout, 'status', '--porcelain'):
            dirty.append(checkout)
    return sorted(trees), dirty


def git(checkout, *command):
    done = subprocess.run(['git', '-C', str(checkout), *command], capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit(f'{checkout} is no Git checkout with a commit: {done.stderr.strip()}')
    return done.stdout.strip()


def walked_on(checkouts):
    """What to remember of a run's code: its trees, or None when it can't count, with the reason to tell."""
    if not checkouts:
        return None, []
    trees, dirty = code_of(checkouts)
    if dirty:
        return None, [f"Changes in {', '.join(map(str, dirty))} aren't committed, so this run can't land. "
                      'Commit them, then walk again.']
    return trees, []
