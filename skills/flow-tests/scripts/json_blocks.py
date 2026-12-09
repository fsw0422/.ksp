"""A JSON object or array that a page writes as inline code, such as a walked answer, drawn as a block of its own.

A Markdown table cell or list item can hold only inline code, so a page writes an answer on one line:

  - After both refused calls, the flows read `{"enabled": true, "duration": 86400000}`.

The page shows it pretty-printed instead, two spaces to a level, in its own key order, as a block under the words
before it. The comma, stop or "and" that joined it to the words beside it goes, and so does the line break that
note_lines.py put beside it. Any other code, such as `{paid}` or `true`, stays in its line.
"""
import html
import json
import re

AFTER_BLOCK = re.compile(r'^(?:\s*(?:[,.;]|\band\b)\s*)+')  # what joined a block to the words after it
BEFORE_BLOCK = re.compile(r'(?:\s*(?:,|\band\b)\s*)+$')  # and to the words before it


def pretty_json(text):
    """A JSON object or array, two spaces to a level, in its own order. None for anything else."""
    if not text.strip().startswith(('{', '[')):
        return None
    try:
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        return None


def block(pretty):
    return f'<pre class="json"><code>{html.escape(pretty, quote=False)}</code></pre>'


def in_lists(tokens):
    """The page's tokens, with each JSON object or array in a tight list's item drawn as a block. A loose list's
    item is a paragraph, which can't hold a block, so it stays as it is."""
    depth = 0
    for at, token in enumerate(tokens):
        if token.type == 'list_item_open':
            depth += 1
        elif token.type == 'list_item_close':
            depth -= 1
        elif (token.type == 'inline' and depth and token.children and at and tokens[at - 1].type == 'paragraph_open'
              and tokens[at - 1].hidden):
            token.children = with_blocks(token.children)
    return tokens


def with_blocks(children):
    """An item's inline tokens, with each JSON code token as a block, and what joined it to its words gone."""
    out = []
    for child in children:
        pretty = child.type == 'code_inline' and pretty_json(child.content)
        if not pretty:
            if out and is_block(out[-1]) and child.type == 'text':
                child.content = AFTER_BLOCK.sub('', child.content)
                if not child.content:
                    continue
            if out and is_block(out[-1]) and is_break(child):
                continue
            out.append(child)
            continue
        while out and (is_break(out[-1]) or (out[-1].type == 'text' and not out[-1].content.strip())):
            out.pop()
        if out and out[-1].type == 'text':
            out[-1].content = BEFORE_BLOCK.sub('', out[-1].content).rstrip()
        out.append(html_token(block(pretty)))
    return out


def is_block(token):
    return token.type == 'html_inline' and token.content.startswith('<pre class="json">')


def is_break(token):
    return token.type == 'html_inline' and token.content == '<br>' or token.type == 'softbreak'


def html_token(content):
    from markdown_it.token import Token
    token = Token('html_inline', '', 0)
    token.content = content
    return token
