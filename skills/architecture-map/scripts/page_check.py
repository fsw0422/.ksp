"""Check pages against the code they were read from: the Architecture page, and each sequence page."""
import re
from pathlib import Path

from code_commits import changed_since, git, same_code
from page_parts import ARROW_SIGN, NOT_IN_CODE, QUOTED, REFERENCE, Diagram, Table, named_files, spec_ids

SECTIONS = ['System context', 'Containers', 'Component views', 'Contract boundaries']
PART, READ_FROM, PROVEN_BY = 'Part', 'Read from', 'Proven by'
PROVEN = '`backend/test/a.spec.ts:12` "keeps the audio private"'  # how a cell under "Proven by" looks
REPOSITORY, COMMIT = 'Repository', 'Commit'
AUTONUMBER = re.compile(r'^\s*autonumber\b(.*)$', re.MULTILINE)


class Check:
    """The pages' check: what is wrong with them, and what it counted on the way."""

    def __init__(self, checkouts):
        self.checkouts = checkouts
        self.wrong, self.files, self.outside = [], set(), []
        self.read = []  # each place that a page names, with its line: (page, row, place, text)
        self.pages = self.diagrams = self.parts = 0
        self.at, self.rules, self.repositories = '', [], set()

    def say(self, line, what):
        self.wrong.append(f'{self.at}, line {line}: {what}')

    def page(self, at, page, parts):
        """Check the page that read_page read, such as `pages/architecture.md`. `parts` holds what Mermaid read of
        each of its diagrams, or is None."""
        self.at, self.rules, self.pages = at, spec_ids(page.title), self.pages + 1
        diagrams = iter(parts or [])
        if not self.rules:
            for section in SECTIONS:
                if section not in page.headings:
                    self.wrong.append(f'{at} has no "## {section}" section.')
        elif parts is not None and not any(read['kind'] == 'participants' for read in parts):
            self.wrong.append(f'{at} has no sequence diagram, and its title names {", ".join(self.rules)}. '
                              'A page whose title starts with spec IDs shows their sequence.')
        self.commits(page)
        for number, item in enumerate(page.items):
            if isinstance(item, Diagram):
                after = page.items[number + 1] if number + 1 < len(page.items) else None
                self.diagram(item, after, next(diagrams, None))
            else:
                self.places(item)
        for line, path, number in page.loose:
            self.place(line, f'{path}:{number}', path, number, [])

    def commits(self, page):
        """The page's first table names the commit of each repository it was read from."""
        table = next((table for table in page.items
                      if isinstance(table, Table) and table.column(COMMIT) is not None), None)
        if table is None:
            self.repositories = set()
            self.wrong.append(f'{self.at} has no table that names each repository and its "{COMMIT}".')
            return
        self.repositories = {cell.strip('`') for cell in table.column(REPOSITORY) or []}
        commits = {repository.strip('`'): commit.strip('`')
                   for repository, commit in zip(table.column(REPOSITORY) or [], table.column(COMMIT))}
        for repository, named in commits.items():
            if repository not in self.checkouts:
                continue  # a place that starts with it is told, in place()
            head = git(self.checkouts[repository], 'rev-parse', 'HEAD')
            if not same_code(self.checkouts[repository], named, head):
                self.wrong.append(self.moved(page, repository, named, head))

    def moved(self, page, repository, named, head):
        """The checkout is at another commit than the page names: which of the page's files changed in between."""
        checkout = self.checkouts[repository]
        told = (f"{self.at} doesn't name {head[:7]} for {repository}, the commit that {checkout} is at, "
                'or a commit with the same files.')
        changed = changed_since(checkout, named)
        if changed is None:
            return f'{told} Read the page from the code at one commit, and name it.'
        mine = sorted(path for path in named_files(page)
                      if Path(path).parts[0] == repository and str(Path(*Path(path).parts[1:])) in changed)
        if not mine:
            return f'{told} None of the files it names changed since {named[:7]}.'
        path = f' They are on the path of {", ".join(self.rules)}.' if self.rules else ''
        return f'{told} Of the files it names, {len(mine)} changed since {named[:7]}: {", ".join(mine)}.{path}'

    def diagram(self, diagram, table, parts):
        """A diagram is followed by its table, which has a row for each of the diagram's parts."""
        self.diagrams += 1
        rows = table.column(PART) if isinstance(table, Table) and table.column(READ_FROM) is not None else None
        if rows is None or table.under != diagram.under:
            self.say(diagram.line, f'the diagram has no table with "{PART}" and "{READ_FROM}" right after it.')
            return
        if parts is None:
            return
        if parts['kind'] == 'error':
            self.say(diagram.line, f"Mermaid can't read the diagram: {parts['error']}")
        elif parts['kind'] == 'other' and not rows:
            self.say(table.line, f"the {parts['type']} diagram has no row that says where it was read from.")
        elif parts['kind'] == 'participants':
            for name in parts['participants']:
                if name not in rows:
                    self.say(table.line, f'the participant "{name}" has no row.')
            if self.rules:
                self.messages(diagram, table, rows, parts)
        elif parts['kind'] == 'boxes':
            self.boxes(table, rows, parts['boxes'], [arrow_names(*arrow) for arrow in parts['arrows']])

    def messages(self, diagram, table, rows, parts):
        """On a sequence page: a row for each message, named by the number that the picture shows on it, and no row
        for anything else."""
        if [given.strip() for given in AUTONUMBER.findall(diagram.source)] != ['']:
            self.say(diagram.line, "the sequence diagram doesn't number its messages from 1. Give it one line "
                     '`autonumber`, so each row names its message by the number on the picture.')
            return
        numbers = [str(number + 1) for number in range(len(parts['messages']))]
        for number, (start, end, text) in zip(numbers, parts['messages']):
            if number not in rows:
                self.say(table.line, f'message {number}, "{start} {ARROW_SIGN} {end}: {text}", has no row.')
        for row in rows:
            if row not in numbers and row not in parts['participants']:
                self.say(table.line, f'"{row}" is no participant and no message number of the diagram.')

    def boxes(self, table, rows, boxes, arrows):
        """A row for each box and each arrow, and no row for anything else."""
        for box in boxes:
            if box not in rows:
                self.say(table.line, f'the box "{box}" has no row.')
        for names in arrows:
            if not names & set(rows):
                self.say(table.line, f'the arrow "{sorted(names)[0]}" has no row.')
        known = set(boxes).union(*arrows)
        for row in rows:
            if row not in known:
                self.say(table.line, f'"{row}" is no box and no arrow of the diagram.')

    def places(self, table):
        """Each cell under "Read from" names a line of the code, or says why it can't. Each cell under "Proven by"
        names a line, and the test title in quotes that the line holds."""
        for column in (READ_FROM, PROVEN_BY):
            proven = column == PROVEN_BY
            for cell, first in zip(table.column(column) or [], (row[0] for row in table.rows)):
                self.parts += 1
                places = REFERENCE.findall(cell)
                if not places and not proven and cell.startswith(NOT_IN_CODE) and cell[len(NOT_IN_CODE):].strip():
                    self.outside.append(first)
                elif not places:
                    self.say(table.line, f'"{first}" names no place in the code, such as `backend/src/Main.ts:41`'
                             + ('.' if proven else f', and no reason after "{NOT_IN_CODE}".'))
                elif proven and not QUOTED.findall(cell):
                    self.say(table.line, f'"{first}" names no test title in quotes after its place, such as {PROVEN}.')
                for path, line in places:
                    self.place(table.line, first, path, int(line), QUOTED.findall(cell) if proven else [])

    def place(self, at, first, path, line, titles):
        """A place is a line of a file in its repository's checkout. `at` is the page's line that names it, and
        `first` the row that does, or the place itself outside a table."""
        self.files.add(path)
        if Path(path).parts[0] not in self.repositories:
            self.say(at, f'"{first}": {path} starts with no repository that the commit table names.')
        if not self.checkouts:
            return
        repository, rest = Path(path).parts[0], Path(*Path(path).parts[1:])
        if repository not in self.checkouts:
            self.say(at, f'"{first}": {path} starts with {repository}, which no --code names.')
            return
        file = self.checkouts[repository] / rest
        if not file.is_file():
            self.say(at, f'"{first}": {rest} is not in the {repository} checkout.')
            return
        lines = file.read_text(encoding='utf-8', errors='replace').splitlines()
        if not 1 <= line <= len(lines):
            self.say(at, f'"{first}": {path} has no line {line}.')
            return
        self.read.append((self.at, first, f'{path}:{line}', lines[line - 1].strip()))
        if titles and not any(title in lines[line - 1] for title in titles):
            self.say(at, f'"{first}": line {line} of {path} doesn\'t hold the title "{titles[0]}".')


def arrow_names(start, end, both):
    """An arrow is named `From → To`, and one with two heads may be named either way."""
    return {f'{start} {ARROW_SIGN} {end}'} | ({f'{end} {ARROW_SIGN} {start}'} if both else set())
