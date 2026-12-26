"""Where a line that a page read at one commit is as another commit has it.

A flow map's run can show a page that it borrows from another run, such as a rule's sequence, whose places name the
other run's commit. Its link then asks for the file as this run's commit has it, with ?at=<commit>&from=<the page's
commit>, and the line moves to where it is there: down by the lines that the commit has more above it, and up by those
that it lacks.
"""
import os
import re
from typing import List, NamedTuple, Tuple

from at_commit import COMMIT, Checkout, Lacks, NotAtCommit, find, git

HUNK = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', re.M)


class Place(NamedTuple):
    checkout: Checkout  # the checkout of the commit that the file opens in
    line: str           # the line to open there
    note: str = ''      # what to tell the user, when that isn't simply the line that the page names


def place(path: str, commit: str, line: str, origin: str = '') -> Place:
    """Where the page's line opens as the commit has it. `origin` is the commit that the page read the line at, when
    that is another one. A file that the commit lacks opens as `origin` has it instead."""
    if not origin:
        return Place(find(path, commit), line)
    if not COMMIT.fullmatch(origin):
        raise NotAtCommit(f'{origin} is no commit: give its hash, such as 0899852d9046.')
    try:
        checkout = find(path, commit)
    except Lacks as reason:
        return Place(as_read(path, origin, reason), line, f'{reason} So it opens as {origin} has it.')
    name = os.path.basename(path)
    diff = git(checkout.top, 'diff', '-U0', '--no-color', '--no-ext-diff', '--no-renames', origin, checkout.commit,
               '--', os.path.relpath(checkout.file, checkout.folder))
    if diff is None:
        return Place(checkout, line, f"{os.path.basename(checkout.top)} doesn't have commit {origin}, so line {line} "
                                     f'of {name} may have moved.')
    now, changed = moved(hunks_of(diff), int(line))
    note = f'Line {line} of {name} changed between {origin} and {commit}, so it opens at line {now}, the nearest.'
    return Place(checkout, str(now), note if changed else '')


def as_read(path: str, origin: str, reason: Lacks) -> Checkout:
    """The checkout of the commit that the page read the file at. When that can't open it either, the first reason
    stands."""
    try:
        return find(path, origin)
    except NotAtCommit:
        raise reason from None


def moved(hunks: List[Tuple[int, int, int, int]], line: int) -> Tuple[int, bool]:
    """Where a line is after the changes, each (old start, old count, new start, new count), and whether its own
    text changed. The flow-tests skill's page_code.py moves a line by the same rule."""
    shift = 0
    for old, old_count, new, new_count in hunks:
        if old_count == 0:
            if old >= line:
                break
            shift += new_count  # lines added above it
        elif old + old_count <= line:
            shift += new_count - old_count  # lines changed or taken out above it
        elif old <= line:
            return max(new, 1), True
        else:
            break
    return line + shift, False


def hunks_of(diff: str) -> List[Tuple[int, int, int, int]]:
    """The changes of a `git diff -U0`, each (old start, old count, new start, new count)."""
    return [(int(old), int(old_count or 1), int(new), int(new_count or 1))
            for old, old_count, new, new_count in HUNK.findall(diff)]
