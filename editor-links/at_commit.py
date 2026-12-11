"""A read-only copy of a file as one commit of its checkout has it, for the editor to open.

A link with ?at=<commit> asks for the file as that commit has it, such as the code that a flow map's run used, after
the checkout has moved on. The copy goes in ~/Library/Caches/editor-links/<checkout>@<commit>/<path in it>, so the
editor's tab shows the file's own name, and its folders show where it lives. A commit never changes, so a copy made
once is used again.
"""
import os
import re
import subprocess
import tempfile
from typing import Optional

CACHE = os.path.join(os.path.expanduser('~'), 'Library/Caches/editor-links')
COMMIT = re.compile(r'[0-9a-f]{4,40}')


class NotAtCommit(Exception):
    """Why the file can't be copied as the commit has it, in words for the page."""


def copy_at(path: str, commit: str) -> str:
    """The path of the copy of the checkout's file as the commit has it. The file may be gone from the checkout."""
    if not COMMIT.fullmatch(commit):
        raise NotAtCommit(f'{commit} is no commit: give its hash, such as 0899852d9046.')
    top = checkout_of(path)
    if top is None:
        raise NotAtCommit(f'{path} is in no Git checkout.')
    full = git(top, 'rev-parse', '--verify', '--quiet', f'{commit}^{{commit}}')
    if full is None:
        raise NotAtCommit(f"{top} doesn't have commit {commit}. Fetch it with: git -C {top} fetch")
    full = full.decode().strip()
    inside = os.path.relpath(path, top)
    copy = os.path.join(CACHE, f'{os.path.basename(top)}@{full[:12]}', inside)
    if not os.path.isfile(copy):
        content = git(top, 'cat-file', 'blob', f'{full}:{inside}')
        if content is None:
            raise NotAtCommit(f"{inside} isn't in {os.path.basename(top)} at {commit}.")
        write_read_only(copy, content)
    return copy


def checkout_of(path: str) -> Optional[str]:
    """The top folder of the Git checkout that holds the path, from its nearest folder that still exists."""
    folder = os.path.dirname(path)
    while not os.path.isdir(folder):
        folder = os.path.dirname(folder)
    top = git(folder, 'rev-parse', '--show-toplevel')
    return os.path.realpath(top.decode().strip()) if top else None


def write_read_only(copy: str, content: bytes) -> None:
    """Writes the copy in one step, so the editor never opens half of it, and takes away its write permission."""
    os.makedirs(os.path.dirname(copy), exist_ok=True)
    handle, part = tempfile.mkstemp(dir=os.path.dirname(copy), suffix='.part')  # its own, should two clicks race
    with os.fdopen(handle, 'wb') as file:
        file.write(content)
    os.chmod(part, 0o444)
    os.replace(part, copy)


def git(folder: str, *command: str) -> Optional[bytes]:
    done = subprocess.run(['git', '-C', folder, *command], capture_output=True)
    return done.stdout if done.returncode == 0 else None
