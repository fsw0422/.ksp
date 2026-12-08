"""Check the pages of a map folder that were read from the code, against that code.

  python3 -I check_pages.py <map folder> --code <repository>=<checkout> [--code <repository>=<checkout>]... [--lines]

It checks `pages/architecture.md`, and each sequence page: a page whose title starts with spec IDs, such as
`# PAUSE-004, PAUSE-005: Pausing a Class`. Each diagram is followed by a "Read from" table with a row for each of
its parts, as Mermaid itself reads them, each place such as `backend/src/Main.ts:41` is a line of a file in one of
the checkouts, each rule's test has the title that the page gives, and each page names the commit that each checkout
is at, or a commit with the same files. When a checkout moved on, it names the files of the page that changed since.
It proves that each line is there, not what it says: `--lines` prints each one, to read beside its row.
It changes nothing.
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the modules beside this file

from mermaid_parts import read_diagrams  # noqa: E402
from page_check import Check  # noqa: E402
from page_parts import Diagram, read_page, spec_ids  # noqa: E402

FOLDER, ARCHITECTURE = 'pages', 'architecture'


def checked_pages(folder):
    """The Architecture page and each sequence page, by its place in the map folder, such as `pages/pause.md`."""
    found = {}
    for file in sorted((folder / FOLDER).glob('*.md'), key=lambda file: (file.stem != ARCHITECTURE, file.name)):
        page = read_page(file.read_text(encoding='utf-8'))
        if file.stem == ARCHITECTURE or spec_ids(page.title):
            found[f'{FOLDER}/{file.name}'] = page
    return found


def shared(pages):
    """One line for each spec ID that two sequence pages name: a rule has one path, so one page."""
    named = {}
    for at, page in pages.items():
        for rule in spec_ids(page.title):
            named.setdefault(rule, []).append(at)
    return [f'{rule} has {len(places)} sequence pages: {", ".join(places)}. Give one ID one page.'
            for rule, places in sorted(named.items()) if len(places) > 1]


def checkout(text):
    """`backend=../shop-backend`: a checkout, by the repository that the page's paths start with."""
    repository, sign, path = text.partition('=')
    if not (sign and repository and path):
        raise argparse.ArgumentTypeError(f'give it as <repository>=<checkout>, such as backend=../shop-backend, '
                                         f'not {text}')
    return repository, Path(path).resolve()


def cited(read):
    """Each place that the pages name, under its page and after its row, with the text of its line."""
    page = None
    for at, row, place, text in read:
        if at != page:
            page = at
            print(at)
        print(f'  {place}' if row == place else f'  {row}: {place}')
        print(f'      {text}')


def counted(number, word):
    return f'{number} {word}{"" if number == 1 else "s"}'


def main():
    parser = argparse.ArgumentParser(description='Check the architecture page and the sequence pages of a map '
                                                 'folder against the code they were read from.')
    parser.add_argument('map', help='the map folder, which holds pages/architecture.md and the sequence pages')
    parser.add_argument('--code', action='append', default=[], type=checkout, metavar='REPOSITORY=CHECKOUT',
                        help='a checkout that the pages were read from, by the repository that their paths start '
                             'with, such as backend=../shop-backend; once for each')
    parser.add_argument('--lines', action='store_true',
                        help='also print each place that the pages name, with the text of its line')
    args = parser.parse_args()
    folder, check = Path(args.map).resolve(), Check(dict(args.code))
    pages = checked_pages(folder)
    read = read_diagrams([item.source for page in pages.values() for item in page.items if isinstance(item, Diagram)])
    parts = iter(read) if isinstance(read, list) else None
    for at, page in pages.items():
        diagrams = [item for item in page.items if isinstance(item, Diagram)]
        check.page(at, page, [next(parts) for _ in diagrams] if parts else None)
    if not pages:
        check.wrong.append(f"{folder / FOLDER / ARCHITECTURE}.md is missing, and no other page's title starts with "
                           'a spec ID.')
    check.wrong += shared(pages)
    if args.lines:
        cited(check.read)
    for line in check.wrong:
        print(line)
    print(f'Checked: {counted(check.pages, "page")} with {counted(check.diagrams, "diagram")}, and '
          f'{counted(check.parts, "row")} read from {counted(len(check.files), "file")}.')
    if check.outside:
        print(f'Not in the code, by the pages\' own words: {", ".join(sorted(set(check.outside)))}.')
    if isinstance(read, str):
        print(f"{read}, so no diagram's parts were checked against its table. The mermaid-image skill sets it up.")
    if not args.code:
        print('No --code was given, so no place and no commit was checked against the code.')
    sys.exit(1 if check.wrong else 0)


if __name__ == '__main__':
    main()
