"""Where a page's places in the code open: links to VS Code and IntelliJ IDEA, made each time the map is drawn.

`map_pages.py --code client=<checkout>` keeps, in the map folder's page-code.json, the checkout that the pages were
read from for each repository, and that repository's main checkout. A map that keeps none for a repository, such as
a change's map that shows its parent's pages, takes its parent's, and a snapshot those of the map that it was kept
from.

A place opens in the checkout of the map's own branch, whichever checkout the pages were read from: the worktree on
the branch that the map folder is named after, such as client-pause-limit for flow-map/pause-limit/web. A repository
that the branch has no worktree of opens in its parent map's branch's, and so on, and at the top in the checkout of
its default branch, such as the main checkout on master. So the default branch's map never opens a change's
worktree, and a change's map opens its own. The line moves from the commit that the page names to the file as it is
now, so it points at the same code after lines above it changed. Where the editor-links server listens on this
machine, the links go through it, since the Claude desktop app opens only http links. Otherwise they use the editors'
own links. Through the server, every place opens as the page's commit has it instead: at the page's own line, in a
checkout of that commit beside the repository's main checkout, such as server-at-f44912f8933d, which the server makes
at its first click, and which the workspaces list, where the editor indexes it. Only a checkout that lacks the commit opens its file as it is now.
"""
import html
import json
import os
import re
import subprocess
import urllib.request
from pathlib import Path
from urllib.parse import quote

from family import parent_of
from map_folder import load

FILE = 'page-code.json'
# The editor-links server. Its tests point it at an address where nothing listens.
EDITOR_LINKS = os.environ.get('EDITOR_LINKS', 'http://127.0.0.1:8770')
SHOWN = re.compile(r'<code class="place" data-place="(?P<place>[^"]+)" title="[^"]*">(?P<text>[^<]*)</code>')
HUNK = re.compile(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@', re.M)
LINKED = ('<code class="place" data-place="{place}" title="{title}">{text}</code> <span class="editors">'
          '(<a href="{vscode}">VS Code</a> · <a href="{idea}">IDEA</a>)</span>')


def record(folder, given):
    """Keep each given checkout, by its repository, with its repository's main checkout."""
    kept = own(folder)
    for repository, checkout in given:
        kept[repository] = {'checkout': str(checkout), 'main': str(main_checkout(checkout))}
    write(folder, kept)


def land_code(folder, parent):
    """Give the parent's map the checkouts that it lacks: for each, the checkout of its branch's parent branch, as
    the git-worktrees skill records it, or else the main checkout."""
    theirs = own(parent)
    for repository, entry in own(folder).items():
        theirs.setdefault(repository, {'checkout': str(parent_checkout(entry)), 'main': entry['main']})
    if theirs != own(parent):
        write(parent, theirs)


class Code:
    """Makes the links of every page of one draw, and asks Git about each file only once."""

    def __init__(self, folder):
        self.kept = kept_by(folder)
        branches = branches_of(folder)
        self.checkouts = {repository: where for repository, entry in self.kept.items()
                          if (where := checkout_on(entry, branches))}
        self.server = bool(self.checkouts) and listening()
        self.changes = {}
        self.at_commit = self.changed = 0
        self.at_folders = {}

    def notes(self):
        """A line for the report: where the places open."""
        if not self.kept:
            return []
        shown = [f'{repository} in {where}' if (where := self.checkouts.get(repository))
                 else f'{repository} nowhere: its checkouts are gone' for repository in sorted(self.kept)]
        notes = [f'Code links open {"; ".join(shown)}.']
        if self.at_commit:
            folders = ', '.join(sorted(folder.name for folder in self.at_folders.values()))
            notes.append(f"Places that open in a checkout of their page's commit: {self.at_commit}, {self.changed} of "
                         f'them in files that changed since. The editor-links server makes each checkout at its first '
                         f'click: {folders}.')
        return notes

    def linked(self, page):
        """The page's text, with links after each place whose file a checkout holds."""
        if not self.checkouts:
            return page['html']
        return SHOWN.sub(lambda found: self.place(found, page.get('commits', {})), page['html'])

    def place(self, found, commits):
        place = html.unescape(found['place'])
        repository, _, rest = place.partition('/')
        inside, _, named = rest.rpartition(':')
        checkout = self.checkouts.get(repository)
        opens = checkout and self.opens(checkout, commits.get(repository), inside, int(named))
        if not opens:
            return found[0]
        line, at, note = opens
        path = checkout / inside
        shown = self.at_folder(checkout, at) / inside if at else path
        title = f'{place}\nOpens {shown}:{line}' + (f' as of {at}' if at else '') + (f' ({note})' if note else '')
        return LINKED.format(place=found['place'], title=html.escape(title), text=found['text'],
                             vscode=html.escape(self.link('vscode', path, line, at)),
                             idea=html.escape(self.link('idea', path, line, at)))

    def opens(self, checkout, commit, inside, line):
        """Where a place opens: its line, the commit that its file opens at, or None for the file as it is now, and a
        note for the hover. None when nothing holds the file. Through the editor-links server, every place opens as
        the page's commit has it, at the page's own line, even when the checkout changed or lost the file since."""
        hunks = self.hunks(checkout, commit, inside)
        if self.server and hunks is not None and (hunks or (checkout / inside).is_file()):
            self.at_commit += 1
            self.changed += bool(hunks)
            return line, commit, 'a checkout of that commit, made at its first click' + (
                ', and the file changed after it' if hunks else '')
        if not (checkout / inside).is_file():
            return None
        if not commit:
            return line, None, ''
        if hunks is None:
            return line, None, f"{commit} isn't in this checkout, so the line may have moved"
        now, changed = moved(hunks, line)
        if changed:
            return now, None, f'line {line} changed since {commit}'
        return now, None, '' if now == line else f'line {line} at {commit}'

    def at_folder(self, checkout, commit):
        """The checkout of the commit that the editor-links server opens, beside the repository's main checkout."""
        key = (checkout, commit)
        if key not in self.at_folders:
            main = main_checkout(checkout)
            full = (git(checkout, 'rev-parse', '--verify', f'{commit}^{{commit}}') or commit).strip()
            self.at_folders[key] = main.parent / f'{main.name}-at-{full[:12]}'
        return self.at_folders[key]

    def hunks(self, checkout, commit, inside):
        """The file's changes from the page's commit to the checkout as it is now, or None without the commit."""
        if not commit:
            return None
        key = (checkout, commit, inside)
        if key not in self.changes:
            self.changes[key] = changes(checkout, commit, inside)
        return self.changes[key]

    def link(self, editor, path, line, at=None):
        if self.server:
            return f'{EDITOR_LINKS}/{editor}{quote(str(path))}:{line}' + (f'?at={at}' if at else '')
        if editor == 'vscode':
            return f'vscode://file{quote(str(path))}:{line}'
        return f'idea://open?file={quote(str(path), safe="/")}&line={line}'


def moved(hunks, line):
    """Where a line is after the changes, each (old start, old count, new start, new count), and whether its own
    text changed."""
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


def changes(checkout, commit, inside):
    """The changes of one file from the commit to the checkout as it is now, committed or not, or None when Git
    doesn't have the commit."""
    found = git(checkout, 'diff', '-U0', '--no-color', '--no-ext-diff', '--no-renames', commit, '--', inside)
    return None if found is None else hunks_of(found)


def hunks_of(diff):
    """The changes of a `git diff -U0`, each (old start, old count, new start, new count)."""
    return [(int(old), int(old_count or 1), int(new), int(new_count or 1))
            for old, old_count, new, new_count in HUNK.findall(diff)]


def kept_by(folder):
    """The map's own checkouts, and for each repository that it keeps none of, its parent's, and so on. A snapshot
    takes those of the map that it was kept from."""
    kept, seen = {}, set()
    while folder and folder not in seen:
        seen.add(folder)
        for repository, entry in own(folder).items():
            kept.setdefault(repository, entry)
        saved = load(folder)
        folder = parent_of(folder, saved) or kept_from(folder, saved)
    return kept


def kept_from(folder, saved):
    """The map that a snapshot was kept from, or None for a map that is no snapshot."""
    of = (saved.get('snapshot') or {}).get('of')
    return (folder / of).resolve() if of else None


def branches_of(folder):
    """The branch that the map is of, as its folder's parent is named, then its parent map's, and so on to the top.
    A snapshot is of the branch of the map that it was kept from."""
    branches, seen = [], set()
    folder = kept_from(folder, load(folder)) or folder
    while folder and folder not in seen:
        seen.add(folder)
        branches.append(folder.parent.name)
        folder = parent_of(folder, load(folder))
    return branches


def checkout_on(entry, branches):
    """The repository's checkout of the first of the branches that has a worktree, or else of its default branch, or
    else its main checkout. None once even the main checkout is gone."""
    main = Path(entry['main'])
    if not main.is_dir():
        return None
    worktrees = worktrees_of(main)
    for branch in branches + [default_branch(main)]:
        if (where := worktrees.get(branch)) and where.is_dir():
            return where
    return main


def worktrees_of(main):
    """Each worktree of the repository, by its branch, and by its branch as a folder names it, with "/" as "-"."""
    found = {}
    for block in (git(main, 'worktree', 'list', '--porcelain') or '').split('\n\n'):
        lines = dict(line.split(' ', 1) for line in block.splitlines() if ' ' in line)
        branch = lines.get('branch', '').removeprefix('refs/heads/')
        if branch and 'worktree' in lines:
            found.setdefault(branch, Path(lines['worktree']))
            found.setdefault(branch.replace('/', '-'), Path(lines['worktree']))
    return found


def default_branch(main):
    """The branch that the remote names as its default, such as master, or None."""
    named = (git(main, 'symbolic-ref', '--short', 'refs/remotes/origin/HEAD') or '').strip()
    return named.partition('/')[2] or None


def main_checkout(checkout):
    common = git(checkout, 'rev-parse', '--path-format=absolute', '--git-common-dir')
    return Path(common.strip()).parent if common else Path(checkout)


def parent_checkout(entry):
    """The checkout of the branch that the kept checkout's branch was made from, or else the main checkout."""
    checkout = entry['checkout']
    branch = (git(checkout, 'branch', '--show-current') or '').strip()
    above = branch and (git(checkout, 'config', f'branch.{branch}.worktreeParent') or '').strip()
    listed = (git(checkout, 'worktree', 'list', '--porcelain') or '') if above else ''
    for block in listed.split('\n\n'):
        lines = dict(line.split(' ', 1) for line in block.splitlines() if ' ' in line)
        if lines.get('branch') == f'refs/heads/{above}':
            return lines['worktree']
    return entry['main']


def own(folder):
    try:
        return json.loads((folder / FILE).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def write(folder, kept):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / FILE).write_text(json.dumps(kept, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def git(checkout, *command):
    done = subprocess.run(['git', '-C', str(checkout), *command], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else None


def listening():
    """Whether the editor-links server answers on this machine, and opens a file as a commit has it, which it says on
    its /opened page with "as of". That page opens nothing. An older server answers without it, and refuses a click
    on the map's links, so the links then don't go through it."""
    try:
        with urllib.request.urlopen(f'{EDITOR_LINKS}/opened?editor=vscode&file=x&line=1&at=0', timeout=1) as answer:
            return b' as of 0 ' in answer.read()
    except OSError:
        return False
