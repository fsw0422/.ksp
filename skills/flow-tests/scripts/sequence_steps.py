"""A sequence diagram's steps: what a click on its numbers and boxes opens, in place of the table under it.

The architecture-map skill writes a table under each sequence diagram, with a row for each participant and each
numbered message:

  | Part | Data | Read from |
  | --- | --- | --- |
  | Web client | | `client/web/package.json:2` |
  | 1 | The company's id | `client/src/Loader.ts:59` and `client/src/Api.ts:74` send it |

The page doesn't show that table. Each row becomes a step that opens from the diagram: a click on the number 1
opens row 1, and a click on the box "Web client" opens its row. Each place of a row's "Read from" gets a line of
its own, such as `Loader.ts:59` and then `Api.ts:74 send it`.
"""
import html
import json
import re

HEAD = ['Part', 'Data', 'Read from']
ARROW = r'<<-{1,2}>>|-{1,2}>>|-{1,2}>|-{1,2}x|-{1,2}\)'
MESSAGE = re.compile(rf'^\s*([^:;]+?)\s*({ARROW})\s*[+-]?\s*([^:;]+?)\s*:\s*(.*?)\s*$')
PARTICIPANT = re.compile(r'^\s*(?:participant|actor)\s+(\S+?)(?:\s+as\s+(.+?))?\s*$')
AUTONUMBER = re.compile(r'^\s*autonumber(?:\s+(\d+))?(?:\s+(\d+))?\s*$')
JOINS = re.compile(r'^(?:\s*(?:,|\band\b)\s*)+|(?:\s*(?:,|\band\b)\s*)+$')  # the commas and "and"s between places
SENTENCE = re.compile(r'(?<=\.)\s+')
AFTER_BLOCK = re.compile(r'^(?:\s*(?:[,.;]|\band\b)\s*)+')  # what joined a JSON block to the words after it
BEFORE_BLOCK = re.compile(r'(?:\s*(?:,|\band\b)\s*)+$')  # and to the words before it
LIST = '<ul class="steps{loose}"{hidden}>\n{items}</ul>\n'
ITEM = '<li data-part="{part}"><p class="step">{head}</p>{data}<div class="read">{lines}</div></li>\n'


def inlined(svg, prefix):
    """The SVG with each of its IDs, and each reference to one, starting with `prefix`. Mermaid gives every diagram
    the same IDs, such as `diagram-arrowhead`, and a hidden page's arrowheads would hide another page's."""
    ids = set(re.findall(r'\bid="([^"]+)"', svg))
    svg = re.sub(r'(\bid="|url\(#|href="#)([^")]+)',
                 lambda found: found.group(1) + (f'{prefix}-' if found.group(2) in ids else '') + found.group(2), svg)
    return re.sub(r'#diagram(?![\w-])', f'#{prefix}-diagram', svg)  # its style's selectors


def is_sequence(source):
    """Whether a Mermaid diagram is a sequence diagram."""
    for line in source.splitlines():
        if line.strip() and not line.strip().startswith('%%'):
            return line.strip().startswith('sequenceDiagram')
    return False


def fold(tokens):
    """The page's tokens without the steps table under each sequence diagram. Each such diagram keeps its table's
    rows, as (part, data, read from) inline tokens, in its token's meta."""
    kept, at = [], 0
    while at < len(tokens):
        token = tokens[at]
        kept.append(token)
        at += 1
        if token.type == 'fence' and token.info.strip() == 'mermaid' and is_sequence(token.content):
            rows, end = table_at(tokens, at)
            if rows:
                token.meta = {**(token.meta or {}), 'steps': rows}
                at = end
    return kept


def table_at(tokens, at):
    """The rows of the steps table that starts at `at`, and where it ends, or no rows."""
    if at >= len(tokens) or tokens[at].type != 'table_open':
        return [], at
    rows, row, end = [], None, at
    while tokens[end].type != 'table_close':
        kind = tokens[end].type
        if kind == 'tr_open':
            row = []
        elif kind == 'inline' and row is not None:
            row.append(tokens[end])
        elif kind == 'tr_close':
            rows.append(row)
        end += 1
    head, body = rows[0], rows[1:]
    if [cell.content.strip() for cell in head] != HEAD or any(len(row) != 3 for row in body):
        return [], at
    return body, end + 1


def parts_of(source):
    """The diagram's participants, by the name each box shows, and its messages' text, by the number each shows."""
    names, declared, messages, number, step = set(), set(), {}, None, 1
    for line in source.splitlines():
        if found := AUTONUMBER.match(line):
            number, step = int(found.group(1) or 1), int(found.group(2) or 1)
        elif found := PARTICIPANT.match(line):
            declared.add(found.group(1))
            names.add(found.group(2) or found.group(1))
        elif found := MESSAGE.match(line):
            names.update({found.group(1), found.group(3)} - declared)  # a participant named only by its messages
            if number is not None:
                messages[str(number)] = found.group(4)
                number += step
    return names, messages


def steps(rows, source, inline):
    """The steps' HTML: those the diagram shows, which open from it, then those it doesn't, which show as a list.

    `inline` renders a cell's tokens. Returns the HTML and the parts that the diagram doesn't show.
    """
    names, messages = parts_of(source)
    shown, loose = [], []
    for part, data, read in rows:
        name = part.content.strip()
        item = ITEM.format(part=html.escape(name), head=head(name, messages), data=data_of(data, inline),
                           lines=''.join(f'<div>{line}</div>' for line in lines_of(read, inline)))
        (shown if name in messages or name in names else loose).append((name, item))
    text = LIST.format(loose='', hidden=' hidden', items=''.join(item for _, item in shown)) if shown else ''
    if loose:
        text += LIST.format(loose=' loose', hidden='', items=''.join(item for _, item in loose))
    return text, [name for name, _ in loose]


def head(name, messages):
    if name in messages:
        return f'<b>{html.escape(name)}</b> {html.escape(messages[name])}'
    return f'<b>{html.escape(name)}</b>'


def data_of(data, inline):
    """A "Data" cell: its words, and each JSON object or array in it, such as a walked answer, as a block of its
    own, pretty-printed. The commas, stops and "and"s that joined words to such a block go."""
    pieces = []  # each a JSON block's text, or a run of the cell's other tokens
    for child in data.children or []:
        pretty = child.type == 'code_inline' and pretty_json(child.content)
        if pretty:
            pieces.append(pretty)
        elif pieces and isinstance(pieces[-1], list):
            pieces[-1].append(child)
        else:
            pieces.append([child])
    blocks = []
    for at, piece in enumerate(pieces):
        if isinstance(piece, str):
            blocks.append(f'<pre class="data"><code>{html.escape(piece, quote=False)}</code></pre>')
            continue
        text = inline(piece)
        if at > 0:
            text = AFTER_BLOCK.sub('', text)
        if at < len(pieces) - 1:
            text = BEFORE_BLOCK.sub('', text)
        if text.strip():
            blocks.append(f'<p class="data">{text.strip()}</p>')
    return ''.join(blocks)


def pretty_json(text):
    """A JSON object or array, two spaces to a level, in its own order. None for anything else."""
    if not text.strip().startswith(('{', '[')):
        return None
    try:
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        return None


def lines_of(read, inline):
    """A "Read from" cell as lines: each place starts one, and the words after it, such as "send it", stay on its
    line. A new sentence that starts before a place, such as "The fields:", starts the place's line."""
    from page_places import PLACE
    lines, has_place = [''], False
    for child in read.children or []:
        if child.type == 'code_inline' and PLACE.fullmatch(child.content):
            if has_place:
                lines.append('')
            lines[-1] += inline([child])
            has_place = True
        elif child.type == 'text':
            pieces = SENTENCE.split(child.content)
            for at, piece in enumerate(pieces):
                if at:
                    lines.append('')
                    has_place = False
                lines[-1] += html.escape(piece, quote=False)
        else:
            lines[-1] += ' ' if child.type == 'softbreak' else inline([child])
    return [line for line in (JOINS.sub('', line).strip() for line in lines) if line]
