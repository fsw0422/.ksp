"""Check the architecture page of a map folder against the code it was read from.

  python3 -I check_pages.py <map folder> --code <repository>=<checkout> [--code <repository>=<checkout>]...

It checks `pages/architecture.md`: it has its sections, each diagram is followed by a "Read from" table with a row
for each of its parts, as Mermaid itself reads them, each place such as `backend/src/Main.ts:41` is a line of a file
in one of the checkouts, each rule's test has the title that the page gives, and the page names the commit that each
checkout is at, or a commit with the same files. It changes nothing.
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the module beside this file

from mermaid_parts import read_diagrams  # noqa: E402
from page_parts import ARROW_SIGN, NOT_IN_CODE, QUOTED, REFERENCE, Diagram, Table, read_page  # noqa: E402

PAGE = 'pages/architecture.md'
SECTIONS = ['System context', 'Containers', 'Component views', 'Contract boundaries']
PART, READ_FROM, PROVEN_BY = 'Part', 'Read from', 'Proven by'
PROVEN = '`backend/test/a.spec.ts:12` "keeps the audio private"'  # how a cell under "Proven by" looks
REPOSITORY, COMMIT = 'Repository', 'Commit'


class Check:
    """The page's check: what is wrong with it, and what it counted on the way."""

    def __init__(self, checkouts):
        self.checkouts = checkouts
        self.wrong, self.files, self.outside, self.diagrams, self.parts = [], set(), [], 0, 0
        self.repositories = set()

    def say(self, line, what):
        self.wrong.append(f'{PAGE}, line {line}: {what}')

    def page(self, page, parts):
        """Check the page that read_page read. `parts` holds what Mermaid read of each diagram, or is None."""
        diagrams = iter(parts or [])
        for section in SECTIONS:
            if section not in page.headings:
                self.wrong.append(f'{PAGE} has no "## {section}" section.')
        self.commits(page)
        for at, item in enumerate(page.items):
            if isinstance(item, Diagram):
                self.diagram(item, page.items[at + 1] if at + 1 < len(page.items) else None, next(diagrams, None))
            else:
                self.places(item)

    def commits(self, page):
        """The page's first table names the commit of each repository it was read from."""
        table = next((table for table in page.items
                      if isinstance(table, Table) and table.column(COMMIT) is not None), None)
        if table is None:
            self.wrong.append(f'{PAGE} has no table that names each repository and its "{COMMIT}".')
            return
        self.repositories = {cell.strip('`') for cell in table.column(REPOSITORY) or []}
        commits = {repository.strip('`'): commit.strip('`')
                   for repository, commit in zip(table.column(REPOSITORY) or [], table.column(COMMIT))}
        for repository, named in commits.items():
            if repository not in self.checkouts:
                continue  # a place that starts with it is told, in place()
            checkout = self.checkouts[repository]
            head = git(checkout, 'rev-parse', 'HEAD')
            if not same_code(checkout, named, head):
                self.wrong.append(f"{PAGE} doesn't name {head[:7]} for {repository}, the commit that "
                                  f'{checkout} is at, or a commit with the same files. Read the page from the '
                                  'code at one commit, and name it.')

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
        elif parts['kind'] == 'boxes':
            self.boxes(table, rows, parts['boxes'], [arrow_names(*arrow) for arrow in parts['arrows']])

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
                    self.place(table, first, path, int(line), QUOTED.findall(cell) if proven else [])

    def place(self, table, first, path, line, titles):
        self.files.add(path)
        if Path(path).parts[0] not in self.repositories:
            self.say(table.line, f'"{first}": {path} starts with no repository that the commit table names.')
        if not self.checkouts:
            return
        repository, rest = Path(path).parts[0], Path(*Path(path).parts[1:])
        if repository not in self.checkouts:
            self.say(table.line, f'"{first}": {path} starts with {repository}, which no --code names.')
            return
        file = self.checkouts[repository] / rest
        if not file.is_file():
            self.say(table.line, f'"{first}": {rest} is not in the {repository} checkout.')
            return
        lines = file.read_text(encoding='utf-8', errors='replace').splitlines()
        if not 1 <= line <= len(lines):
            self.say(table.line, f'"{first}": {path} has no line {line}.')
        elif titles and not any(title in lines[line - 1] for title in titles):
            self.say(table.line, f'"{first}": line {line} of {path} doesn\'t hold the title "{titles[0]}".')


def arrow_names(start, end, both):
    """An arrow is named `From → To`, and one with two heads may be named either way."""
    return {f'{start} {ARROW_SIGN} {end}'} | ({f'{end} {ARROW_SIGN} {start}'} if both else set())


def checkout(text):
    """`backend=../shop-backend`: a checkout, by the repository that the page's paths start with."""
    repository, sign, path = text.partition('=')
    if not (sign and repository and path):
        raise argparse.ArgumentTypeError(f'give it as <repository>=<checkout>, such as backend=../shop-backend, '
                                         f'not {text}')
    return repository, Path(path).resolve()


def git(checkout, *command):
    done = subprocess.run(['git', '-C', str(checkout), *command], capture_output=True, text=True)
    if done.returncode != 0:
        raise SystemExit(f'{checkout} is no Git checkout with a commit: {done.stderr.strip()}')
    return done.stdout.strip()


def same_code(checkout, named, head):
    """The page names the head, or a commit with the same files, such as the change's commit that a squash merged."""
    if len(named) < 7:
        return False
    if head.startswith(named):
        return True
    found = subprocess.run(['git', '-C', str(checkout), 'rev-parse', '--verify', '--quiet', f'{named}^{{tree}}'],
                           capture_output=True, text=True, check=False)
    return found.stdout.strip() == git(checkout, 'rev-parse', 'HEAD^{tree}')


def counted(number, word):
    return f'{number} {word}{"" if number == 1 else "s"}'


def main():
    parser = argparse.ArgumentParser(description='Check the architecture page of a map folder against the code it '
                                                 'was read from.')
    parser.add_argument('map', help='the map folder, which holds pages/architecture.md')
    parser.add_argument('--code', action='append', default=[], type=checkout, metavar='REPOSITORY=CHECKOUT',
                        help='a checkout that the page was read from, by the repository that its paths start '
                             'with, such as backend=../shop-backend; once for each')
    args = parser.parse_args()
    source, check, read = Path(args.map).resolve() / PAGE, Check(dict(args.code)), None
    if source.is_file():
        page = read_page(source.read_text(encoding='utf-8'))
        read = read_diagrams([item.source for item in page.items if isinstance(item, Diagram)])
        check.page(page, read if isinstance(read, list) else None)
    else:
        check.wrong.append(f'{source} is missing.')
    for line in check.wrong:
        print(line)
    print(f'Checked: {counted(check.diagrams, "diagram")}, and {counted(check.parts, "row")} read from '
          f'{counted(len(check.files), "file")}.')
    if check.outside:
        print(f'Not in the code, by the page\'s own words: {", ".join(sorted(set(check.outside)))}.')
    if isinstance(read, str):
        print(f"{read}, so no diagram's parts were checked against its table. The mermaid-image skill sets it up.")
    if not args.code:
        print('No --code was given, so no place and no commit was checked against the code.')
    sys.exit(1 if check.wrong else 0)


if __name__ == '__main__':
    main()
