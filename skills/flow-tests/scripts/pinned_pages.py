"""A map's pages pinned at other commits: each page's "Repository | Commit" table names the new commit, and each of
its places in the code moves to its line there, as Git's changes between the two commits say. So `server/Api.java:40`
becomes `server/Api.java:52` when 12 lines were added above it.

A place whose own lines changed between the commits, or whose file is gone at the new commit, is listed, since what
the page says about it was read at the old commit. One whose lines changed still moves to where its code went. A
place of a repository that isn't pinned stays as it is.
"""
import re

from page_code import git, hunks_of, moved
from page_places import HEADER, PLACE, ROW, RULE, commits_of

SPAN = re.compile(r'`([^`\n]+)`')


class Pin:
    """Pins pages at commits, such as {'server': <commit>}, read in each repository's main checkout, and asks Git
    about each file only once."""

    def __init__(self, mains, commits):
        self.mains, self.commits = mains, commits
        self.files = {}
        self.places = self.moved = 0
        self.changed = []  # (page, place, why)

    def page(self, name, text):
        """The page's text at the commits."""
        named = commits_of(text)
        moving = {repository: (named[repository], commit) for repository, commit in self.commits.items()
                  if repository in named and not same(named[repository], commit)}
        if not moving:
            return text
        text = SPAN.sub(lambda found: self.place(name, found, moving), text)
        return table(text, {repository: commit for repository, (_, commit) in moving.items()})

    def place(self, name, found, moving):
        place = PLACE.fullmatch(found[1])
        if not place or place['repository'] not in moving:
            return found[0]
        self.places += 1
        old, new = moving[place['repository']]
        line = int(place['line'])
        hunks, why = self.hunks(place['repository'], old, new, place['inside'])
        if hunks is None:
            self.changed.append((name, found[1], why))
            return found[0]
        now, changed = moved(hunks, line)
        if changed:
            self.changed.append((name, found[1], f'its lines changed, so it is at line {now} now'))
        self.moved += now != line
        return f"`{place['repository']}/{place['inside']}:{now}`"

    def hunks(self, repository, old, new, inside):
        """The file's changes from the old commit to the new one, or None and why."""
        key = (repository, old, new, inside)
        if key not in self.files:
            main = self.mains[repository]
            if git(main, 'cat-file', '-e', f'{new}:{inside}') is None:
                self.files[key] = None, f'its file is gone at {new[:12]}'
            else:
                found = git(main, 'diff', '-U0', '--no-color', '--no-ext-diff', '--no-renames', old, new, '--', inside)
                self.files[key] = (None, f"{main} doesn't have the page's commit {old}") if found is None else (
                    hunks_of(found), '')
        return self.files[key]


def table(text, commits):
    """The text, with each repository's row of the "Repository | Commit" table naming its new commit."""
    lines, inside = text.split('\n'), False
    for at, line in enumerate(lines):
        stripped = line.strip()
        if HEADER.fullmatch(stripped):
            inside = True
        elif inside and (row := ROW.fullmatch(stripped)):
            if row[1] in commits:
                lines[at] = line.replace(row[2], commits[row[1]][:12], 1)
        elif not (inside and RULE.fullmatch(stripped)):
            inside = False
    return '\n'.join(lines)


def same(one, other):
    """Whether two hashes name the same commit, one perhaps shorter than the other."""
    return one.startswith(other) or other.startswith(one)
