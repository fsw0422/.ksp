"""Read a page's Markdown: its title, its headings, its diagrams, and its tables, in the order they stand on the
page, and each place in the code that its other lines name."""
import re
from dataclasses import dataclass, field

HEADING = re.compile(r'^(#{1,6})\s+(.*?)\s*$')
REFERENCE = re.compile(r'`([^`\s:]+):(\d+)`')      # a place in the code, such as `backend/src/Main.ts:41`
QUOTED = re.compile(r'"([^"]+)"')                  # a test's title, after the place that holds it
PIPE = re.compile(r'(?<!\\)\|')                    # a pipe between two cells, not an escaped one: \|
NOT_IN_CODE = 'Not in the code:'
ARROW_SIGN = '→'
# A title that starts with spec IDs, as a step's name on the map does: `PAUSE-004, PAUSE-005: Pausing a Class`
SPEC_IDS = re.compile(r'^((?:[A-Z][A-Z0-9]*-\d+)(?:, ?[A-Z][A-Z0-9]*-\d+)*): \S')


@dataclass
class Diagram:
    source: str
    line: int       # where its block starts on the page
    under: str      # the heading it stands under


@dataclass
class Table:
    header: list
    rows: list
    line: int
    under: str

    def column(self, name):
        """The cells of the column of this name, or None when the table has no such column."""
        if name not in self.header:
            return None
        at = self.header.index(name)
        return [row[at] if at < len(row) else '' for row in self.rows]


@dataclass
class Page:
    title: str = ''                                # its first heading
    headings: list = field(default_factory=list)   # the titles of the `##` headings
    items: list = field(default_factory=list)      # the diagrams and the tables, in order
    loose: list = field(default_factory=list)      # each place outside a table: (the page's line, path, line)


def read_page(text):
    page, under, lines, at = Page(), '', text.splitlines(), 0
    while at < len(lines):
        line = lines[at].strip()
        heading = HEADING.match(line)
        if heading:
            under = heading[2]
            page.title = page.title or under.replace('`', '')
            if len(heading[1]) == 2:
                page.headings.append(under)
        elif line.startswith('```'):
            end = next((n for n in range(at + 1, len(lines)) if lines[n].strip().startswith('```')), len(lines))
            if line[3:].strip() == 'mermaid':
                page.items.append(Diagram('\n'.join(lines[at + 1:end]), at + 1, under))
            at = end
        elif line.startswith('|'):
            end = next((n for n in range(at, len(lines)) if not lines[n].strip().startswith('|')), len(lines))
            rows = [cells(row) for row in lines[at:end]]
            page.items.append(Table(rows[0], rows[2:], at + 1, under))
            at = end - 1
        else:
            page.loose += [(at + 1, path, int(number)) for path, number in REFERENCE.findall(line)]
        at += 1
    return page


def spec_ids(title):
    """The spec IDs that a page's title starts with. A page that names some is the sequence page of those rules."""
    named = SPEC_IDS.match(title)
    return [rule.strip() for rule in named[1].split(',')] if named else []


def named_files(page):
    """Every file that the page names a line of, in a row or in its other text."""
    return {path for table in page.items if isinstance(table, Table)
            for row in table.rows for cell in row for path, _ in REFERENCE.findall(cell)
            } | {path for _, path, _ in page.loose}


def cells(row):
    inner = row.strip().removeprefix('|').removesuffix('|')
    return [cell.strip().replace('\\|', '|') for cell in PIPE.split(inner)]
