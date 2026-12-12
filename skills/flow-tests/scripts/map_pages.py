"""Draw the pages of a map folder, then the map again: each `pages/<name>.md` gets a tab on the map's page, or, when
its title starts with spec IDs, opens from the screens that name them.

  uv run --no-project --with markdown-it-py python -I map_pages.py <map folder> [--code <repository>=<checkout>]...

A page is Markdown: headings, text, lists, tables, and Mermaid diagrams in ```mermaid blocks. Its first heading is
its tab's title. Each diagram is drawn as a picture, by the mermaid-image skill's script, so the map's page still
loads nothing from the network. HTML inside a page is shown as text.

A sequence diagram with a table of its steps under it shows as its SVG, without the table: a click on a number or a
box opens that row, as sequence_steps.py describes.

A place in the code, such as `client/src/api/Main.ts:41`, shows as `Main.ts:41`. With --code, the map keeps the
checkout of each repository, and each place opens there in VS Code or IntelliJ IDEA, as page_code.py describes.
"""
import argparse
import hashlib
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # so `python3 -I` finds the modules beside this file

import commit_checkouts  # noqa: E402
from descriptions import rules_of  # noqa: E402
import drawn_with  # noqa: E402
from diagram_parts import FILE as PARTS, keep_parts, read_with_mermaid  # noqa: E402
from json_blocks import in_lists  # noqa: E402
from place_lines import one_place_per_line, out_of_paragraphs  # noqa: E402
from map_folder import one_at_a_time  # noqa: E402
from map_page import counted, picture_size  # noqa: E402
from page_code import record  # noqa: E402
from page_files import FLOWS, FOLDER, NAME, digest, drawn, sources  # noqa: E402
from note_lines import one_per_line  # noqa: E402
from page_places import commits_of, shown  # noqa: E402
from sequence_steps import fold, inlined, steps  # noqa: E402

MERMAID = Path(__file__).resolve().parents[2] / 'mermaid-image' / 'scripts' / 'render.py'
IMAGE = re.compile(r'!\[[^\]]*\]\(')  # Markdown's image form, which a page shows as a link
SCALE = 2  # mermaid-image saves two picture pixels for each pixel on the page
DIAGRAM = ('<figure class="diagram"><img src="{src}" alt="Diagram {number}" width="{width}" height="{height}">'
           '</figure>\n')
SEQUENCE = ('<figure class="diagram sequence" data-picture="{src}" aria-label="Diagram {number}">{svg}</figure>\n'
            '<p class="steps-hint">Click a number to see what its message sends and where it was read, or a box to '
            'see where it was read.</p>\n')
NOT_DRAWN = ('<figure class="diagram"><pre><code>{source}</code></pre>'
             "<figcaption>This diagram can't be drawn: {why}</figcaption></figure>\n")


def mermaid(source, picture):
    """Draw one diagram as a PNG, and as the SVG beside it, with the mermaid-image skill. A ValueError says why it
    can't be drawn."""
    text = picture.with_suffix('.mmd')
    text.write_text(source, encoding='utf-8')
    try:
        done = subprocess.run([sys.executable, '-I', str(MERMAID), str(text), str(picture),
                               str(picture.with_suffix('.svg'))],
                              capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError(str(error)) from error
    finally:
        text.unlink(missing_ok=True)
    if done.returncode != 0 or not picture.is_file():
        raise ValueError((done.stderr or done.stdout).strip() or 'the script drew nothing')


class Page:
    """One page while it is drawn: its diagrams become pictures in its folder, and what goes wrong is noted."""

    def __init__(self, folder, name, draw_diagram):
        self.into, self.address, self.draw_diagram = drawn(folder, name), f'{FOLDER}/{name}', draw_diagram
        self.pictures, self.notes, self.diagrams = [], [], 0
        self.sources = {}  # each drawn diagram's Mermaid text, by its picture's name
        self.vectors = []  # the SVGs that the page shows

    def diagram(self, source, rows=None, inline=None):
        """The picture of a diagram, named after its text, so a diagram that didn't change isn't drawn again.

        With `rows`, the steps of a sequence diagram, it shows the diagram's SVG with its steps, rendered by `inline`.
        """
        self.diagrams += 1
        picture = self.into / f'{hashlib.sha256(source.encode()).hexdigest()[:16]}.png'
        vector = picture.with_suffix('.svg')
        try:
            if not picture.is_file() or (rows and not vector.is_file()):
                self.draw_diagram(source, picture)
            width, height = picture_size(picture) or (0, 0)
            if not (width and height):
                raise ValueError('its picture is no PNG')
        except ValueError as error:
            picture.unlink(missing_ok=True)
            self.notes.append(f"{self.address}.md: diagram {self.diagrams} can't be drawn: {first_line(error)}")
            return NOT_DRAWN.format(source=html.escape(source), why=html.escape(first_line(error)))
        self.pictures.append(f'{self.address}/{picture.name}')
        self.sources[picture.name] = source
        shown = DIAGRAM.format(src=f'{self.address}/{picture.name}', number=self.diagrams,
                               width=width // SCALE, height=height // SCALE)
        return self.with_steps(source, rows, inline, picture, shown) if rows else shown

    def with_steps(self, source, rows, inline, picture, shown):
        """A sequence diagram as its SVG, with the steps that a click on it opens. Without its SVG, it shows as its
        picture, with its steps listed under it."""
        listed, loose = steps(rows, source, inline)
        if loose:
            self.notes.append(f"{self.address}.md: diagram {self.diagrams} shows no {', '.join(loose)}, so "
                              f"{'that row shows' if len(loose) == 1 else 'those rows show'} under it. Name each row "
                              'as a box or a message number of the diagram.')
        vector = picture.with_suffix('.svg')
        svg = vector.read_text(encoding='utf-8') if vector.is_file() else ''
        if '<svg' not in svg:
            return shown + listed.replace(' hidden>', '>')
        self.vectors.append(vector.name)
        return SEQUENCE.format(src=f'{self.address}/{picture.name}', number=self.diagrams,
                               svg=inlined(svg, f'p-{self.address.rsplit("/", 1)[1]}-{self.diagrams}')) + listed


def first_line(error):
    return (str(error).strip().splitlines() or ['no reason was given'])[0]


def reader(page):
    """A Markdown reader that draws the page's Mermaid blocks, and lets a wide table scroll sideways."""
    from markdown_it import MarkdownIt
    markdown = MarkdownIt('commonmark', {'html': False}).enable('table').disable('image')
    plain_block = markdown.renderer.rules['fence']

    def fence(_renderer, tokens, at, options, env):
        if tokens[at].info.strip() == 'mermaid':
            return page.diagram(tokens[at].content, (tokens[at].meta or {}).get('steps'),
                                lambda children: markdown.renderer.renderInline(children, options, env))
        return plain_block(tokens, at, options, env)
    markdown.add_render_rule('fence', fence)
    plain_code = markdown.renderer.rules['code_inline']

    def code(_renderer, tokens, at, options, env):
        return shown(tokens[at].content) or plain_code(tokens, at, options, env)
    markdown.add_render_rule('code_inline', code)
    markdown.add_render_rule('table_open', lambda *_: '<div class="table"><table>\n')
    markdown.add_render_rule('table_close', lambda *_: '</table></div>\n')
    return markdown


def title_of(tokens, name):
    """The text of the page's first heading, or its name when it has none."""
    for at, token in enumerate(tokens):
        if token.type == 'heading_open':
            return ''.join(piece.content for piece in tokens[at + 1].children or []
                           if piece.type in ('text', 'code_inline')) or name
    return name


def draw_page(folder, name, source, draw_diagram=mermaid, read_parts=None):
    """Draw one page into its folder, and return its title, how many diagrams it has, and its notes.

    With `read_parts`, the boxes and arrows of its diagrams are kept too, for the map's comparison.
    """
    page = Page(folder, name, draw_diagram)
    page.into.mkdir(parents=True, exist_ok=True)
    markdown = reader(page)
    text = source.read_text(encoding='utf-8')
    if IMAGE.search(text):
        page.notes.append(f'{page.address}.md: an image is shown as a link. A page draws only Mermaid diagrams.')
    tokens = fold(markdown.parse(text))
    title = title_of(tokens, name)
    if rules_of(title):  # a sequence page: its notes, one sentence on each line
        one_per_line(tokens)
    in_lists(tokens)  # a JSON answer in a list item, as a block of its own
    one_place_per_line(tokens)  # a list of places in the code, as a bulleted list
    text = markdown.renderer.render(tokens, markdown.options, {})
    text = out_of_paragraphs(text)  # a paragraph can't hold a list of places
    if read_parts and (reason := keep_parts(page.into, page.sources, read_parts)):
        page.notes.append(f"{page.address}.md: the boxes and arrows of its diagrams can't be read: {reason}. "
                          'A comparison of two maps shows their pictures only.')
    kept = {picture.rsplit('/', 1)[1] for picture in page.pictures} | set(page.vectors) | {
        'page.html', 'page.json', PARTS}
    for file in page.into.iterdir():
        if file.name not in kept:
            file.unlink()
    (page.into / 'page.html').write_text(text, encoding='utf-8')
    (page.into / 'page.json').write_text(json.dumps({'title': title, 'rules': rules_of(title),
                                                     'pictures': page.pictures, 'source': digest(source),
                                                     'commits': commits_of(source.read_text(encoding='utf-8'))},
                                                    indent=2) + '\n', encoding='utf-8')
    return title, page.diagrams, page.notes


def draw_pages(folder, draw_diagram=mermaid, read_parts=None):
    """Draw every page, take away what was drawn of a page that is gone, and return the lines for the report."""
    pages = {name: source for name, source in sources(folder).items() if NAME.fullmatch(name) and name != FLOWS}
    before = commit_checkouts.named(folder)
    for old in (folder / FOLDER).iterdir() if (folder / FOLDER).is_dir() else []:
        if old.is_dir() and old.name not in pages:
            shutil.rmtree(old)
    titles, sequences, diagrams, notes = [], 0, 0, []
    for name, source in pages.items():
        title, count, page_notes = draw_page(folder, name, source, draw_diagram, read_parts)
        if rules_of(title):
            sequences += 1
        else:
            titles.append(title)
        diagrams += count
        notes += page_notes
    if not pages:
        return [f'{folder / FOLDER} holds no page, so nothing was drawn. A page is a file such as '
                f'{FOLDER}/architecture.md.']
    drawn = ([f'{counted(len(titles), "page")} ({", ".join(titles)})'] if titles else []) + (
        [counted(sequences, 'sequence page')] if sequences else [])
    now = commit_checkouts.named(folder)
    gone = {repository: commits - now.get(repository, set()) for repository, commits in before.items()}
    return [f'Drawn: {" and ".join(drawn)}, with {counted(diagrams, "diagram")}.'] + notes + (
        commit_checkouts.let_go(folder, gone))


def checkout(text):
    """`client=../shop-client`: a checkout, by the repository that the pages' places start with."""
    repository, sign, path = text.partition('=')
    if not (sign and repository and path and Path(path).is_dir()):
        raise argparse.ArgumentTypeError(f'give an existing checkout as <repository>=<checkout>, such as '
                                         f'client=../shop-client, not {text}')
    return repository, Path(path).resolve()


def main():
    parser = argparse.ArgumentParser(description='Draw the pages of a map folder, then the map again.')
    parser.add_argument('map', help='the map folder, which holds pages/<name>.md')
    parser.add_argument('--code', action='append', default=[], type=checkout, metavar='REPOSITORY=CHECKOUT',
                        help='a checkout that the pages were read from, by the repository that their places start '
                             'with, such as client=../shop-client; once for each. The map keeps it, so each place '
                             'opens in it')
    args = parser.parse_args()
    folder = Path(args.map).resolve()
    try:
        import markdown_it  # noqa: F401
    except ImportError:
        sys.exit('The pages are Markdown, which needs markdown-it-py. Run this script as:\n'
                 f'  uv run --no-project --with markdown-it-py python -I {Path(__file__).resolve()} {folder}')
    with one_at_a_time(folder):
        if args.code:
            record(folder, args.code)
        for line in draw_pages(folder, read_parts=read_with_mermaid):
            print(line)
        if (folder / FOLDER).is_dir():
            drawn_with.drew_pages(folder)
        if (folder / 'flows.json').is_file():
            from flow_map import draw_again
            draw_again(folder, None)
        else:
            print(f'{folder} has no map yet. Its next map shows the pages.')


if __name__ == '__main__':
    main()
