"""The checkout of a file's commit, so that the editor opens and indexes the file as that commit has it.

A link with ?at=<commit> asks for the file as that commit has it, such as the code that a flow map's run used, after
the checkout has moved on. It opens in <main checkout>-at-<commit>, a worktree of the commit with no branch, beside the
repository's main checkout. The git-worktrees skill makes it at the first click, and later clicks use it again.
"""
import os
import re
import subprocess
import sys
import threading
from typing import NamedTuple, Optional

COMMIT = re.compile(r'[0-9a-f]{4,40}')
WORKTREE = os.path.join(os.path.dirname(os.path.abspath(__file__)), os.pardir, 'skills', 'git-worktrees', 'scripts',
                        'worktree.py')
MAKING = threading.Lock()  # one checkout made at a time, so two clicks never make the same one


class NotAtCommit(Exception):
    """Why the file can't open as the commit has it, in words for the page."""


class Lacks(NotAtCommit):
    """The checkout doesn't have the commit, or the commit doesn't have the file."""


class Checkout(NamedTuple):
    top: str     # the checkout that the link names
    commit: str  # the whole commit
    folder: str  # the checkout of the commit, which may not exist yet
    file: str    # the file in it


def find(path: str, commit: str) -> Checkout:
    """Where the checkout's file opens as the commit has it. The file may be gone from the checkout."""
    if not COMMIT.fullmatch(commit):
        raise NotAtCommit(f'{commit} is no commit: give its hash, such as 0899852d9046.')
    top = checkout_of(path)
    if top is None:
        raise NotAtCommit(f'{path} is in no Git checkout.')
    full = git(top, 'rev-parse', '--verify', '--quiet', f'{commit}^{{commit}}')
    if full is None:
        raise Lacks(f"{top} doesn't have commit {commit}. Fetch it with: git -C {top} fetch")
    inside = os.path.relpath(path, top)
    if git(top, 'cat-file', '-e', f'{full}:{inside}') is None:
        raise Lacks(f"{inside} isn't in {os.path.basename(top)} at {commit}.")
    common = git(top, 'rev-parse', '--path-format=absolute', '--git-common-dir')
    folder = f'{os.path.dirname(common)}-at-{full[:12]}'
    return Checkout(top, full, folder, os.path.join(folder, inside))


def make(checkout: Checkout) -> None:
    """Makes the checkout of the commit with the git-worktrees skill, unless it's there already."""
    with MAKING:
        if os.path.isdir(checkout.folder):
            return
        done = subprocess.run([sys.executable, '-I', WORKTREE, 'add', checkout.top, '--at', checkout.commit],
                              capture_output=True, text=True)
    if not os.path.isdir(checkout.folder):
        raise NotAtCommit(f"couldn't make {checkout.folder}: {(done.stderr or done.stdout).strip()}")


def checkout_of(path: str) -> Optional[str]:
    """The top folder of the Git checkout that holds the path, from its nearest folder that still exists."""
    folder = os.path.dirname(path)
    while not os.path.isdir(folder):
        folder = os.path.dirname(folder)
    top = git(folder, 'rev-parse', '--show-toplevel')
    return os.path.realpath(top) if top else None


def git(folder: str, *command: str) -> Optional[str]:
    done = subprocess.run(['git', '-C', folder, *command], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None
