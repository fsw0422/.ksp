"""Where a part of the calls is in the code: its file in the checkout that its flow was walked on, at its line.

A draw with `--code` remembers, for each flow that the run walked, each checkout's folder and commit. A flow that a
change's map takes from its parent's map keeps the parent's. A part's file, such as `backend/src/AuthService.ts`,
starts with the name of its repository, so it is looked for in each of those checkouts, at the walked commit. Its
line is where the method in the part's name is defined, such as `verifyRecoveryToken` for
`AuthService.verifyRecoveryToken`, in that commit, so it matches the code that was walked.

The links open the file at that line in VS Code or IntelliJ IDEA. Where the editor-links server listens on this
machine, they go through it, since the Claude desktop app opens only http links. Otherwise they use the editors' own
links. A checkout on GitHub also gets a permalink at the commit, which a published map can open too.
"""
import re
import subprocess
import urllib.request
from pathlib import Path

from map_folder import load

EDITOR_LINKS = 'http://127.0.0.1:8770'
ROUTE = re.compile(r'(GET|POST|PUT|PATCH|DELETE|HEAD|OPTIONS) (/\S*)')
GITHUB = re.compile(r'github\.com[:/](?P<repo>[^/]+/[^/]+?)(?:\.git)?$')


def checkouts_of(paths):
    """What to remember of a run's checkouts: each one's folder and the commit it was on."""
    return [{'path': str(path), 'commit': git(path, 'rev-parse', 'HEAD')} for path in paths]


def remember(saved, run, checkouts):
    """The checkouts that the run's flows were walked on, by each flow's name."""
    if checkouts:
        for name in run:
            saved.setdefault('checkouts', {})[name] = checkouts


def walked_on(folder, saved, name):
    """The checkouts that a flow was walked on: this map's, or else those of the map it came from."""
    while True:
        if name in saved.get('checkouts', {}):
            return saved['checkouts'][name]
        parent = saved.get('parent')
        if not parent or name in saved.get('own', {}):
            return []
        folder = (folder / parent).resolve()
        saved = load(folder)


class Places:
    """Finds each part's place in the code, and asks Git about each commit and file only once."""

    def __init__(self):
        self.server = listening()
        self.found = {}

    def of(self, file, name, checkouts):
        """The part's place, as the page shows it, or None when no checkout holds its file."""
        repository, _, inside = file.partition('/')
        holders = [checkout for checkout in checkouts if self.holds(checkout, inside)]
        if not holders:
            return None
        checkout = next((one for one in holders if repository in Path(one['path']).name), holders[0])
        path = str(Path(checkout['path']) / inside)
        line = self.line(checkout, inside, name)
        place = {'file': f'{file}:{line}', 'commit': checkout['commit'][:7], 'links': self.links(path, line)}
        if github := self.github(checkout, inside, line):
            place['links'].append(['GitHub', github])
        if (now := self.head(checkout)) and now != checkout['commit']:
            place['moved'] = now[:7]
        return place

    def holds(self, checkout, inside):
        return self.ask(checkout, 'cat-file', '-e', f'{checkout["commit"]}:{inside}') is not None

    def line(self, checkout, inside, name):
        """The line that the part's name points at in the file, as `looks_for` says, or else 1."""
        text = (self.ask(checkout, 'show', f'{checkout["commit"]}:{inside}') or '').splitlines()
        for wanted in looks_for(name):
            if found := next((number for number, line in enumerate(text, 1) if wanted.search(line)), None):
                return found
        return 1

    def head(self, checkout):
        return (self.ask(checkout, 'rev-parse', 'HEAD') or '').strip()

    def github(self, checkout, inside, line):
        remote = (self.ask(checkout, 'remote', 'get-url', 'origin') or '').strip()
        if found := GITHUB.search(remote):
            return f'https://github.com/{found["repo"]}/blob/{checkout["commit"][:7]}/{inside}#L{line}'
        return None

    def links(self, path, line):
        if self.server:
            return [['VS Code', f'{EDITOR_LINKS}/vscode{path}:{line}'], ['IDEA', f'{EDITOR_LINKS}/idea{path}:{line}']]
        return [['VS Code', f'vscode://file{path}:{line}'], ['IDEA', f'idea://open?file={path}&line={line}']]

    def ask(self, checkout, *command):
        key = (checkout['path'], *command)
        if key not in self.found:
            done = subprocess.run(['git', '-C', checkout['path'], *command], capture_output=True, text=True)
            self.found[key] = done.stdout if done.returncode == 0 else None  # as it is: a file's first lines count
        return self.found[key]


def looks_for(name):
    """What to look for in a part's file, the best first.

    - A route, such as `POST /api/v1/auth/passkeys/verify-recovery`: its decorator, such as
      `@Post('verify-recovery')`, with as much of the path's end as the decorator names. `{id}` is written `:id`.
    - A method, such as `AuthService.verifyRecoveryToken`, or a function or a component, such as `AppLayout`: where
      it's defined, or else where its name first shows.
    - Anything else, such as `Recovery screen`, and whatever finds nothing: the file's `export default`.
    """
    if route := ROUTE.fullmatch(name):
        verb, pieces = route[1].capitalize(), [re.sub(r'\{(\w+)\}', r':\1', piece) for piece in route[2].split('/') if piece]
        for size in range(len(pieces), 0, -1):
            end = re.escape('/'.join(pieces[-size:]))
            yield re.compile(rf'@{verb}\(\s*([\'"`])/?{end}/?\1')
    called = name.rsplit('.', 1)[1] if '.' in name else name
    if re.fullmatch(r'[A-Za-z_$][\w$]*', called):
        yield definition(called)
        yield re.compile(rf'(?<![\w$]){re.escape(called)}(?![\w$])')
    yield re.compile(r'^export\s+default\b')


def definition(called):
    """A line that defines `called`: a method, a function, or a name given a function or an object."""
    name = re.escape(called)
    return re.compile(rf'^\s*(?:export\s+)?(?:default\s+)?(?:(?:public|private|protected|static|readonly|async|'
                      rf'override|get|set)\s+)*(?:function\s*\*?\s*)?{name}\s*[(<]'
                      rf'|^\s*(?:export\s+)?(?:const|let|var)\s+{name}\s*[=:]'
                      rf'|^\s*{name}\s*[:=]\s*(?:async\s*)?(?:\(|function|[\w$]+\s*=>)')


def git(path, *command):
    return subprocess.run(['git', '-C', str(path), *command], capture_output=True, text=True, check=True).stdout.strip()


def listening():
    """Whether the editor-links server answers on this machine. Its /opened page opens nothing."""
    try:
        with urllib.request.urlopen(f'{EDITOR_LINKS}/opened?editor=vscode&file=x&line=1', timeout=1) as answer:
            return b'Opened' in answer.read()
    except OSError:
        return False
