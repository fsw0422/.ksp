"""A sequence page's notes, such as the "Not drawn:" lines under a diagram, with one sentence on each line.

Each list item that starts in bold gets its bold lead on a line of its own, with the rest under it. Each sentence
then starts a line, after a `.`, `?` or `!` that a word in capitals, a number, or a place in the code follows:

  **Message 7 is sent only for a company on an Enterprise plan,**
  and only while the producer's setting is on: AuditLogsPubSubProducerService.kt:38.
  What becomes of it is the path of IDLESET-011.

A quote that a small letter follows, such as `"... on Enterprise Plan." is a fixed text`, ends no sentence.
"""
import re

END = re.compile(r'[.?!]["\')\]]*\s+(?=[^\sa-z])')
END_OF_TEXT = re.compile(r'[.?!]["\')\]]*\s+$')


def one_per_line(tokens):
    """The page's tokens, with each list item's lead and each of its sentences on a line of its own."""
    depth = 0
    for token in tokens:
        if token.type == 'list_item_open':
            depth += 1
        elif token.type == 'list_item_close':
            depth -= 1
        elif token.type == 'inline' and depth and token.children:
            token.children = broken(token.children)
    return tokens


def broken(children):
    """An item's inline tokens, with a line break after its bold lead and after each sentence outside bold."""
    first = next((child for child in children if not (child.type == 'text' and not child.content.strip())), None)
    out, bold, lead = [], 0, bool(first) and first.type == 'strong_open'
    for at, child in enumerate(children):
        bold += {'strong_open': 1, 'strong_close': -1}.get(child.type, 0)
        if child.type == 'text' and not bold:
            out += sentences(child.content, more=at + 1 < len(children))
        else:
            out.append(child)
        if lead and child.type == 'strong_close' and not bold:
            out.append(line_break())
            lead = False
    return out


def sentences(text, more):
    """A text as text tokens with a line break after each sentence. A sentence that ends the text breaks the line
    too, when more of the item follows it, such as a place in the code."""
    out, start = [], 0
    for found in END.finditer(text):
        out += [plain(text[start:found.end()]), line_break()]
        start = found.end()
    rest = text[start:]
    if rest:
        out.append(plain(rest))
        if more and END_OF_TEXT.search(rest):
            out.append(line_break())
    return out


def plain(text):
    from markdown_it.token import Token
    token = Token('text', '', 0)
    token.content = text
    return token


def line_break():
    """A line break. It stays after the sentence's space, so the item's text still reads "saved. The"."""
    from markdown_it.token import Token
    token = Token('html_inline', '', 0)
    token.content = '<br>'
    return token
